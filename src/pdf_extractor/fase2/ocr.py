"""Adaptador de OCR da Fase 2 (item 4): motor de página inteira do Surya via
backend llamacpp local.

Encapsula o que a validação empírica do gate do Ramo 3 descobriu (ver
CLAUDE.md > "Validação do gate do Ramo 3"): quatro ajustes obrigatórios ao
ambiente do Surya, nenhum deles o padrão de fábrica do pacote, sem os quais
o motor trava (`device lost` na GPU integrada), degenera em loop de
repetição, ou silenciosamente devolve lixo a partir da segunda requisição.

**Sem laço de retry próprio.** Timeout de transporte e loop de repetição já
são reexecutados em duas camadas dentro do próprio Surya —
`chat_completions_batch` (`max_retries=3`, interno, não configurável) e
`RecognitionPredictor._full_page_ocr` (rodadas de regeneração em temperatura
escalonada, aqui capadas em `RODADAS_DE_REGENERACAO`). Escrever uma terceira
camada de retry por cima duplicaria lógica já testada dentro da dependência
e arriscaria divergir dela. Ver CLAUDE.md > "Achado ao desenhar o item 4".
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import surya.recognition as _surya_recognition_module
from PIL import Image
from surya.inference.util import detect_repeat_token
from surya.recognition import RecognitionPredictor
from surya.settings import settings

from pdf_extractor.fase1.modelos import BoundingBox
from pdf_extractor.fase2.modelos import FalhaRegistrada, TipoFalha

# DPI de OCR. A Fase 1 rasteriza a 150 DPI para *detectar* onde há texto;
# ler é outro requisito e ganha parâmetro próprio (testado: 150 e 300 deram
# o mesmo resultado depois que o bug real — contaminação de slot com
# parallel>1 — foi corrigido; a resolução nunca foi o problema).
DPI_OCR = 300

# Rodadas totais do modo página inteira: 1 gulosa + (N-1) de regeneração em
# temperatura escalonada. Padrão do Surya é 7; capado aqui por decisão do
# usuário. "2" == 1 gulosa + 1 regeneração antes do fallback a modo bloco.
RODADAS_DE_REGENERACAO = 2

_ambiente_configurado = False


def _capar_rodadas_de_regeneracao(total_de_rodadas: int) -> None:
    """Substitui `_REGEN_ROUNDS` (constante privada do Surya) por uma lista
    com `total_de_rodadas` entradas, mantendo a mesma fórmula de
    escalonamento de temperatura do pacote — só truncada em tamanho.

    `_REGEN_ROUNDS` não é configuração pública: é um atributo de módulo
    prefixado com `_`, sem garantia de compatibilidade entre versões.
    Verificado empiricamente (não assumido) que `_full_page_ocr` o lê via
    `LOAD_GLOBAL` em tempo de chamada — um `import surya.recognition as m;
    m._REGEN_ROUNDS = ...` feito antes da chamada é visto normalmente,
    porque Python resolve nomes globais no namespace do módulo, não por
    valor capturado no bind do método.

    Antes de aplicar, confere se a versão instalada do pacote ainda
    referencia esse nome exatamente — se uma atualização do surya-ocr tiver
    renomeado ou removido o atributo, um `m._REGEN_ROUNDS = ...` não geraria
    erro nenhum (módulo aceita atributo novo silenciosamente), só deixaria
    de ter qualquer efeito, e o motor voltaria ao padrão de 7 rodadas sem
    aviso. Por isso a checagem é no bytecode do método consumidor, não no
    resultado da própria atribuição.
    """
    if total_de_rodadas < 1:
        raise ValueError(f"total_de_rodadas deve ser >= 1 (recebido {total_de_rodadas})")

    metodo = _surya_recognition_module.RecognitionPredictor._full_page_ocr
    if "_REGEN_ROUNDS" not in metodo.__code__.co_names:
        raise RuntimeError(
            "surya.recognition.RecognitionPredictor._full_page_ocr não referencia "
            "mais _REGEN_ROUNDS como global — a versão instalada do surya-ocr "
            "provavelmente mudou. O patch de rodadas de regeneração não tem "
            "efeito garantido; revise fase2/ocr.py contra o pacote instalado "
            "antes de confiar no resultado do OCR."
        )

    _surya_recognition_module._REGEN_ROUNDS = [(0.0, None)] + [
        (min(0.2 * (n + 1), 0.8), 0.95) for n in range(total_de_rodadas - 1)
    ]


def configurar_ambiente_ocr() -> None:
    """Aplica ao `settings` do Surya os ajustes que a validação exigiu.

    Idempotente (guarda `_ambiente_configurado`) e feita por **mutação
    direta do singleton já construído**, não por `os.environ.setdefault`:
    verificado empiricamente que qualquer módulo do Surya importado antes
    deste (o detector da Fase 1, por exemplo) já instancia
    `surya.settings.settings` na primeira importação transitiva —
    `os.environ` definido depois chega tarde demais, porque pydantic-settings
    lê o ambiente na construção, não a cada acesso. A mutação funciona
    porque `Settings` é um `BaseModel` mutável comum, e todo módulo do Surya
    faz `from surya.settings import settings`, vinculando o mesmo objeto —
    alterar um atributo aqui é visto por todos eles.

    `LLAMA_CPP_NGL` é o único ajuste que depende do perfil de hardware
    (ADR-0002): o próprio default do Surya (99, "tudo na GPU") é exatamente
    o que a máquina canônica (RTX 5070 Ti, CUDA real) quer, então "ainda no
    default" não serve para distinguir "ninguém configurou" de "a máquina
    canônica quer isto mesmo". Por isso usa uma variável de ambiente própria
    do projeto (`PDF_EXTRACTOR_LLAMA_NGL`, default "0" — seguro para GPU
    integrada via Vulkan ou para CPU pura), não a leitura nativa do Surya.
    """
    global _ambiente_configurado
    if _ambiente_configurado:
        return

    settings.LLAMA_CPP_NGL = int(os.environ.get("PDF_EXTRACTOR_LLAMA_NGL", "0"))

    # Não depende de perfil de hardware — corrige um comportamento do
    # modelo/servidor, não da GPU. Sempre aplicado.
    settings.LLAMA_CPP_NO_MMPROJ_OFFLOAD = True

    extra_args_existentes = settings.LLAMA_CPP_EXTRA_ARGS or ""
    if "--image-min-tokens" not in extra_args_existentes:
        settings.LLAMA_CPP_EXTRA_ARGS = (
            f"{extra_args_existentes} --image-min-tokens 1024".strip()
        )

    # CRÍTICO: >1 contaminou o KV-cache entre requisições e devolveu lixo a
    # partir da segunda chamada, silenciosamente (sem erro). Só suba isto
    # depois de revalidar — o bug pode não ser específico desta máquina.
    if settings.SURYA_INFERENCE_PARALLEL is None:
        settings.SURYA_INFERENCE_PARALLEL = 1

    if settings.SURYA_INFERENCE_BACKEND is None:
        settings.SURYA_INFERENCE_BACKEND = "llamacpp"

    # Evita recarregar ~1,2 GB de modelo a cada página de um lote.
    settings.SURYA_INFERENCE_KEEP_ALIVE = True

    settings.SURYA_FULLPAGE_REGEN = True
    _capar_rodadas_de_regeneracao(RODADAS_DE_REGENERACAO)

    _ambiente_configurado = True


@dataclass(frozen=True)
class BlocoOCR:
    """Um bloco do OCR de página inteira, já em pontos.

    Nunca pixels: mesma decisão já fechada na Fase 1 (`deteccao_visual.py`)
    de que a conversão pixel→ponto acontece na borda onde a leitura de um
    motor entra no sistema — Fases 2 e 3 nunca lidam com pixel.

    `conteudo` é HTML (`<h2>`, `<ul>`, `<b>`...), como todo texto da Fase 2;
    `None` para bloco sem conteúdo — pulado (`skipped=True`, ex. `Picture`,
    que segue para o VLM de descrição no item 6) ou que voltou vazio.
    """

    bbox: BoundingBox
    rotulo: str
    conteudo: str | None
    skipped: bool


@dataclass(frozen=True)
class ResultadoOCRPagina:
    """Saída de `ocr_pagina`: os blocos lidos e as falhas que sobraram
    depois de todo o retry interno do Surya já ter sido tentado."""

    blocos: tuple[BlocoOCR, ...]
    falhas: tuple[FalhaRegistrada, ...]


def _pixels_para_pontos(bbox_pixels: list[float], dpi: int) -> BoundingBox:
    fator = 72.0 / dpi
    x0, y0, x1, y1 = bbox_pixels
    return BoundingBox(x0 * fator, y0 * fator, x1 * fator, y1 * fator)


def ocr_pagina(
    imagem: Image.Image,
    numero_pagina: int,
    recognition_predictor: RecognitionPredictor,
    dpi: int = DPI_OCR,
) -> ResultadoOCRPagina:
    """Roda o OCR de página inteira sobre uma página já rasterizada a `dpi`.

    `recognition_predictor` é recebido já instanciado, não criado aqui —
    mesmo padrão de `detectar_texto_visual` na Fase 1: carregar o modelo é
    a parte mais lenta, então quem processa várias páginas cria o
    predictor uma vez e reaproveita entre chamadas.

    Não há retry aqui (ver docstring do módulo). O que resta depois de todo
    o retry interno do Surya é tratado como estado final: bloco com
    `error=True` vira `FalhaRegistrada(ERRO_FERRAMENTA)`; bloco cujo texto
    ainda está em loop de repetição (checagem final, cinto e suspensório —
    o Surya já filtra isso internamente antes de devolver) vira
    `FalhaRegistrada(LOOP)` e seu conteúdo não é propagado como válido.
    `VAZIO` não nasce aqui: página genuinamente em branco não é falha, e
    "este objeto devia ter tido conteúdo e não teve" só é decidível no item
    5, que sabe o que a classificação esperava.
    """
    configurar_ambiente_ocr()

    resultado = recognition_predictor([imagem], full_page=True)[0]

    blocos: list[BlocoOCR] = []
    falhas: list[FalhaRegistrada] = []

    for bloco in resultado.blocks:
        bbox = _pixels_para_pontos(bloco.bbox, dpi)
        conteudo = bloco.html if bloco.html else None

        if bloco.error:
            falhas.append(
                FalhaRegistrada(
                    tipo=TipoFalha.ERRO_FERRAMENTA,
                    tentativas=RODADAS_DE_REGENERACAO,
                    pagina=numero_pagina,
                    bbox=bbox,
                    mensagem=f"bloco '{bloco.label}' retornou com error=True",
                )
            )
            conteudo = None
        elif conteudo and detect_repeat_token(conteudo):
            falhas.append(
                FalhaRegistrada(
                    tipo=TipoFalha.LOOP,
                    tentativas=RODADAS_DE_REGENERACAO,
                    pagina=numero_pagina,
                    bbox=bbox,
                    mensagem=(
                        f"bloco '{bloco.label}' ainda em loop de repetição após "
                        f"{RODADAS_DE_REGENERACAO} rodadas de regeneração + "
                        "fallback a modo bloco"
                    ),
                )
            )
            conteudo = None

        blocos.append(
            BlocoOCR(bbox=bbox, rotulo=bloco.label, conteudo=conteudo, skipped=bloco.skipped)
        )

    return ResultadoOCRPagina(blocos=tuple(blocos), falhas=tuple(falhas))
