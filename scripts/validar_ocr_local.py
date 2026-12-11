"""Spike de validação do motor de OCR — NÃO é código de produção.

Fora de `src/` pelo mesmo motivo de `esqueleto_md_provisorio.py`: é instrumento
de medição, não parte do pipeline.

Existe porque o gate do Ramo 3 (motor de OCR local) **não é decidível na máquina
de desenvolvimento**. Aqui, sem CUDA, uma página levou ~185s — contra tolerância
de 1,8 a 5,4 s/página. O número que decide só sai na máquina canônica (RTX 5070
Ti, ADR-0002), e o acesso remoto entre as duas nunca foi configurado (DAN-0001).
Este script é o que se roda lá para fechar o gate.

Uso:
    python scripts/validar_ocr_local.py [caminho_pdf] [numero_pagina]

Pré-requisito de ambiente, por máquina (não é ajuste de código): o binário
`llama-server` precisa estar resolvível — no PATH, ou via a variável
LLAMA_CPP_BINARY apontando pro executável direto. Achado nesta máquina: o
`winget install ggml.llamacpp` não deixa o binário numa PATH persistente
entre sessões de shell novas — `shutil.which("llama-server")` falha mesmo
depois da instalação. Contorno usado durante a validação:
    set LLAMA_CPP_BINARY=C:\...\WinGet\Packages\ggml.llamacpp_...\llama-server.exe
Não hardcoded neste script nem em fase2/ocr.py de propósito: é caminho de
instalação específico desta máquina, não algo que o adaptador deva assumir
— a máquina canônica terá o seu próprio.

Os quatro ajustes abaixo foram descobertos empiricamente; três não são óbvios e
sem eles o OCR não funciona (ver `docs/fases/fase2.md`, "Validação do gate do Ramo 3").
"""

import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

# --- Ajustes obrigatórios, descobertos na validação -------------------------

# O padrão do Surya é NGL=99 ("todas as camadas na GPU"), que assume CUDA ou
# Metal. Numa GPU integrada Intel via Vulkan ele NÃO cai para CPU — trava com
# "ggml_vulkan: device lost" no encode multimodal. Em máquina com CUDA, subir
# este valor é o que dá a aceleração; aqui fica 0 de propósito.
os.environ.setdefault("LLAMA_CPP_NGL", "0")
os.environ.setdefault("LLAMA_CPP_NO_MMPROJ_OFFLOAD", "true")

# O llama.cpp avisa no load que modelos Qwen-VL exigem >= 1024 tokens de imagem.
# Sem isto o modelo não enxerga o recorte e degenera em loop de repetição.
os.environ.setdefault("LLAMA_CPP_EXTRA_ARGS", "--image-min-tokens 1024")

# CRÍTICO: com parallel > 1 o KV-cache de slot é reusado sujo entre requisições
# e a saída vira lixo ("171717...") a partir da segunda. Foi a causa raiz de
# todas as falhas da validação. Só descubra que mudou isto com medição.
os.environ.setdefault("SURYA_INFERENCE_PARALLEL", "1")

os.environ.setdefault("SURYA_INFERENCE_BACKEND", "llamacpp")
os.environ.setdefault("SURYA_INFERENCE_KEEP_ALIVE", "true")

import fitz  # noqa: E402
from PIL import Image  # noqa: E402
from surya.recognition import RecognitionPredictor  # noqa: E402

# DPI de OCR. A Fase 1 rasteriza a 150 DPI para *detectar* onde há texto; ler é
# outro requisito e ganha parâmetro próprio. Testado: 150 e 300 dão o mesmo
# resultado depois que o bug de slot foi corrigido — a resolução não era o
# problema, ao contrário do que se supôs.
DPI_OCR = 300

PDF_PADRAO = RAIZ / "docs" / "Testes_PDF" / "Cinco_Pag_teste_inicial..pdf"


def main() -> None:
    caminho = Path(sys.argv[1]) if len(sys.argv) > 1 else PDF_PADRAO
    numero_pagina = int(sys.argv[2]) if len(sys.argv) > 2 else 1

    doc = fitz.open(caminho)
    pm = doc[numero_pagina - 1].get_pixmap(dpi=DPI_OCR)
    imagem = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
    print(f"{caminho.name}, página {numero_pagina} @ {DPI_OCR} DPI: {imagem.size} px")

    rec = RecognitionPredictor()

    print("\nOCR de página inteira (1 requisição)...")
    inicio = time.perf_counter()
    resultado = rec([imagem], full_page=True)[0]
    decorrido = time.perf_counter() - inicio

    texto = " ".join(b.html for b in resultado.blocks if b.html)
    print(f"\n  tempo ..........: {decorrido:.1f}s")
    print(f"  blocos .........: {len(resultado.blocks)}")
    print(f"  caracteres .....: {len(texto)}")
    print("  tolerância alvo : 1,8 a 5,4 s/página")
    print(f"\n  VEREDITO: {'DENTRO' if decorrido <= 5.4 else 'ACIMA'} da tolerância por página")

    print("\n  --- blocos ---")
    for b in resultado.blocks:
        marca = " (skipped)" if b.skipped else ""
        print(f"  [{b.reading_order}] {b.label}{marca}: {b.html[:110]!r}")

    doc.close()


if __name__ == "__main__":
    main()
