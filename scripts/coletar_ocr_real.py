"""Coleta a saída crua do OCR de página inteira, rodado na máquina canônica,
para os PDFs do corpus — uma vez, para várias validações a reaproveitarem
sem o servidor.

Artefato de inspeção, não código de produção. A máquina canônica é
alcançável só de vez em quando (fora de alcance em 2026-10-21 e 2026-10-27),
e cada validação que precisava do OCR real rodava o seu (o modo `do` de
`validar_ordem_leitura.py`, as páginas 43–44 do manual do item 6 da Fase 3,
o HTML real do `<table>` da frente A1). Aqui o OCR roda uma vez por página,
com a configuração de produção (`configurar_ambiente_ocr`: regeneração
ligada, duas rodadas), e a saída do Surya **antes** da tradução de
`ocr_pagina` vai para `docs/validacao/ocr_real/<nome>.json` — no
repositório, porque o diretório temporário da sessão evapora.

    uv run scripts/maquina_canonica/alternar.py ocr
    uv run scripts/coletar_ocr_real.py do manual cinco
    uv run scripts/coletar_ocr_real.py manual:43,44      # páginas como no PDF (de 1)
    uv run scripts/maquina_canonica/alternar.py padrao

Por página: os blocos do `PageOCRResult` (`model_dump` do Surya — polígono e
caixa em pixels, rótulo, HTML, `skipped`, `error`), o tamanho da imagem, o
DPI, se a página está em branco pelo critério do próprio Surya
(`is_blank_region`), as mensagens do logger `surya` durante a página
(regeneração, fallback a modo bloco, erro de inferência) e o tempo.
Incremental: página já gravada não roda de novo (apague o arquivo, ou a
chave, para forçar). `carregar_pagina_ocr` reconstrói o `PageOCRResult` para
quem quiser passar pela tradução de produção (`ocr_pagina` com um preditor
falso que devolve a saída gravada).
"""

from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts" / "maquina_canonica"))
sys.stdout.reconfigure(encoding="utf-8")

import fitz  # noqa: E402
from PIL import Image  # noqa: E402
from surya.common.blank import is_blank_region  # noqa: E402
from surya.recognition.schema import BlockOCRResult, PageOCRResult  # noqa: E402

PDFS = {
    "do": RAIZ / "docs" / "Testes_PDF" / "DO_paginas_teste.pdf",
    "manual": RAIZ / "docs" / "Testes_PDF" / "Manual CGM - Gestão e Fisc de Contratos 2023.pdf",
    "cinco": RAIZ / "docs" / "Testes_PDF" / "Cinco_Pag_teste_inicial..pdf",
}
DESTINO = RAIZ / "docs" / "validacao" / "ocr_real"


def caminho_da_coleta(nome: str) -> Path:
    return DESTINO / f"{nome}.json"


def carregar_coleta(nome: str) -> dict[str, dict]:
    """Páginas gravadas de um PDF, por índice (de 0, como no código) em texto."""
    caminho = caminho_da_coleta(nome)
    if not caminho.exists():
        return {}
    return json.loads(caminho.read_text(encoding="utf-8"))["paginas"]


def carregar_pagina_ocr(registro: dict) -> PageOCRResult:
    """O `PageOCRResult` que o Surya devolveu para a página gravada."""
    return PageOCRResult(
        blocks=[BlockOCRResult.model_validate(bloco) for bloco in registro["blocos"]],
        image_bbox=registro["image_bbox"],
    )


class PreditorGravado:
    """Faz as vezes do `RecognitionPredictor` para uma página: devolve a
    saída gravada, para `ocr_pagina` traduzi-la como em produção sem o
    servidor."""

    def __init__(self, registro: dict) -> None:
        self._pagina = carregar_pagina_ocr(registro)

    def __call__(self, imagens, full_page: bool = True) -> list[PageOCRResult]:
        assert len(imagens) == 1 and full_page
        return [self._pagina]


def sem_servidor_local() -> None:
    """Para as validações que rodam a Fase 2 sem servidor (o OCR gravado
    aqui, ou um cliente roteirizado): aponta a sentinela do llama.cpp que a
    Fase 2 lê para um arquivo que não existe. A configuração do OCR para o
    servidor `llamacpp` de pé com outro modelo
    (`fase2.descricao.parar_servidor_llamacpp_de_outro_modelo`, item 11 da
    Fase 3, 2026-12-10), e uma validação sem servidor não deve parar um
    servidor de verdade desta máquina. O resto da configuração roda como em
    produção."""
    import tempfile

    import pdf_extractor.fase2.descricao as descricao

    descricao._SENTINELA_LLAMACPP = Path(tempfile.gettempdir()) / "pdf_extractor_validacao_sem_servidor" / "llamacpp_server.json"


class _GuardaMensagens(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.mensagens: list[str] = []

    def emit(self, registro: logging.LogRecord) -> None:
        self.mensagens.append(f"{registro.levelname}: {registro.getMessage()}")


def _alvos(argumentos: list[str]) -> list[tuple[str, list[int] | None]]:
    alvos = []
    for argumento in argumentos:
        nome, _, paginas = argumento.partition(":")
        if nome not in PDFS:
            raise SystemExit(f"PDF desconhecido: {nome} (opções: {', '.join(PDFS)})")
        alvos.append((nome, [int(p) - 1 for p in paginas.split(",")] if paginas else None))
    return alvos


def main() -> None:
    import conexao
    from surya.recognition import RecognitionPredictor
    from surya.settings import settings

    from pdf_extractor.fase2.ocr import DPI_OCR, configurar_ambiente_ocr

    alvos = _alvos(sys.argv[1:] or ["do", "manual", "cinco"])

    # Configuração de produção primeiro (regeneração ligada, duas rodadas,
    # paralelismo 1); depois o servidor externo, que `configurar_ambiente_ocr`
    # não toca.
    configurar_ambiente_ocr()
    ip = conexao.escolher_ip(conexao.carregar_env())
    settings.SURYA_INFERENCE_URL = f"http://{ip}:8082"
    settings.SURYA_MODEL_CHECKPOINT = "datalab-to/surya-ocr-2"
    print(f"OCR em {settings.SURYA_INFERENCE_URL}; timeout {settings.SURYA_INFERENCE_TIMEOUT_SECONDS} s", flush=True)

    guarda = _GuardaMensagens()
    logging.getLogger("surya").addHandler(guarda)
    logging.getLogger("surya").setLevel(logging.INFO)

    predictor = RecognitionPredictor()
    DESTINO.mkdir(parents=True, exist_ok=True)

    for nome, paginas in alvos:
        caminho = caminho_da_coleta(nome)
        gravado = (
            json.loads(caminho.read_text(encoding="utf-8"))
            if caminho.exists()
            else {"pdf": PDFS[nome].name, "dpi": DPI_OCR, "paginas": {}}
        )
        documento = fitz.open(PDFS[nome])
        indices = paginas if paginas is not None else list(range(documento.page_count))
        for indice in indices:
            if str(indice) in gravado["paginas"]:
                continue
            pixmap = documento[indice].get_pixmap(dpi=DPI_OCR)
            imagem = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            guarda.mensagens.clear()
            inicio = time.perf_counter()
            resultado = predictor([imagem], full_page=True)[0]
            segundos = time.perf_counter() - inicio
            gravado["paginas"][str(indice)] = {
                "blocos": [bloco.model_dump() for bloco in resultado.blocks],
                "image_bbox": resultado.image_bbox,
                "tamanho": [imagem.width, imagem.height],
                "em_branco": is_blank_region(imagem),
                "mensagens": list(guarda.mensagens),
                "segundos": round(segundos, 1),
            }
            caminho.write_text(json.dumps(gravado, ensure_ascii=False, indent=1), encoding="utf-8")
            erros = sum(bloco.error for bloco in resultado.blocks)
            print(
                f"{nome} p.{indice + 1}: {segundos:.1f} s, {len(resultado.blocks)} blocos, "
                f"{erros} com erro; mensagens: {len(guarda.mensagens)}",
                flush=True,
            )
        documento.close()


if __name__ == "__main__":
    main()
