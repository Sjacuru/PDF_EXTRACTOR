"""Testes do adaptador de OCR da Fase 2 (item 4).

Nenhum destes testes sobe um servidor real nem carrega o modelo GGUF (~1,2
GB) — isso já é coberto por `scripts/validar_ocr_local.py`, que é o
instrumento de medição para o gate do Ramo 3, não parte da suíte automática.
Aqui o `RecognitionPredictor` é substituído por um objeto falso que devolve
um `PageOCRResult` construído à mão, e o que se testa é só a tradução:
conversão pixel→ponto, distinção loop/erro/conteúdo válido, e a configuração
do ambiente do Surya (que mexe em estado global do pacote — daí o fixture de
isolamento abaixo).
"""

from __future__ import annotations

import os

import pytest
import surya.recognition as _surya_recognition_module
from PIL import Image
from surya.recognition.schema import BlockOCRResult, PageOCRResult
from surya.settings import settings

import pdf_extractor.fase2.ocr as ocr_module
from pdf_extractor.fase1.modelos import BoundingBox
from pdf_extractor.fase2.modelos import TipoFalha
from pdf_extractor.fase2.ocr import (
    RODADAS_DE_REGENERACAO,
    BlocoOCR,
    _capar_rodadas_de_regeneracao,
    _pixels_para_pontos,
    configurar_ambiente_ocr,
    ocr_pagina,
)

TEXTO_EM_LOOP = "17" * 500  # mesmo padrão observado na validação empírica


class FalsoRecognitionPredictor:
    """Substitui `RecognitionPredictor` nos testes: devolve um resultado
    pré-fabricado em vez de chamar um servidor de verdade."""

    def __init__(self, resultado: PageOCRResult) -> None:
        self._resultado = resultado
        self.chamadas: list[tuple] = []

    def __call__(self, images, full_page=None):
        self.chamadas.append((images, full_page))
        return [self._resultado]


def bloco(
    bbox_pixels: list[float],
    label: str = "Text",
    html: str = "<p>ola</p>",
    skipped: bool = False,
    error: bool = False,
    reading_order: int = 0,
) -> BlockOCRResult:
    return BlockOCRResult(
        polygon=bbox_pixels,
        label=label,
        reading_order=reading_order,
        html=html,
        skipped=skipped,
        error=error,
    )


@pytest.fixture(autouse=True)
def isolar_ambiente_surya():
    """Salva e restaura tudo que `configurar_ambiente_ocr` mexe: é estado
    global do pacote (singleton `settings` + constante de módulo
    `_REGEN_ROUNDS`), então um teste que o altera vazaria para os seguintes
    sem isto — inclusive para testes de outros arquivos na mesma sessão."""
    campos = [
        "LLAMA_CPP_NGL",
        "LLAMA_CPP_NO_MMPROJ_OFFLOAD",
        "LLAMA_CPP_EXTRA_ARGS",
        "SURYA_INFERENCE_PARALLEL",
        "SURYA_INFERENCE_BACKEND",
        "SURYA_INFERENCE_KEEP_ALIVE",
        "SURYA_FULLPAGE_REGEN",
    ]
    valores_originais = {campo: getattr(settings, campo) for campo in campos}
    rodadas_originais = _surya_recognition_module._REGEN_ROUNDS
    ambiente_configurado_original = ocr_module._ambiente_configurado
    ngl_env_original = os.environ.get("PDF_EXTRACTOR_LLAMA_NGL")

    ocr_module._ambiente_configurado = False
    os.environ.pop("PDF_EXTRACTOR_LLAMA_NGL", None)

    yield

    for campo, valor in valores_originais.items():
        setattr(settings, campo, valor)
    _surya_recognition_module._REGEN_ROUNDS = rodadas_originais
    ocr_module._ambiente_configurado = ambiente_configurado_original
    if ngl_env_original is None:
        os.environ.pop("PDF_EXTRACTOR_LLAMA_NGL", None)
    else:
        os.environ["PDF_EXTRACTOR_LLAMA_NGL"] = ngl_env_original


# --- _pixels_para_pontos ----------------------------------------------------


def test_conversao_pixel_para_ponto_usa_fator_72_sobre_dpi() -> None:
    resultado = _pixels_para_pontos([300.0, 600.0, 900.0, 1200.0], dpi=300)

    assert resultado == BoundingBox(72.0, 144.0, 216.0, 288.0)


def test_conversao_respeita_dpi_diferente() -> None:
    resultado = _pixels_para_pontos([150.0, 150.0, 300.0, 300.0], dpi=150)

    assert resultado == BoundingBox(72.0, 72.0, 144.0, 144.0)


# --- _capar_rodadas_de_regeneracao ------------------------------------------


def test_capar_rodadas_produz_lista_do_tamanho_pedido() -> None:
    _capar_rodadas_de_regeneracao(3)

    assert len(_surya_recognition_module._REGEN_ROUNDS) == 3
    assert _surya_recognition_module._REGEN_ROUNDS[0] == (0.0, None)


def test_capar_em_uma_rodada_e_so_a_gulosa() -> None:
    _capar_rodadas_de_regeneracao(1)

    assert _surya_recognition_module._REGEN_ROUNDS == [(0.0, None)]


def test_capar_rodadas_rejeita_valor_menor_que_um() -> None:
    with pytest.raises(ValueError, match=">= 1"):
        _capar_rodadas_de_regeneracao(0)


def test_capar_rodadas_verifica_dependencia_no_bytecode_do_metodo() -> None:
    """Garante que a checagem é contra o método consumidor, não contra o
    resultado da própria atribuição (que nunca falharia sozinha)."""
    metodo = _surya_recognition_module.RecognitionPredictor._full_page_ocr
    assert "_REGEN_ROUNDS" in metodo.__code__.co_names, (
        "Se este teste falhar, o surya-ocr instalado mudou de versão e o "
        "patch de rodadas de regeneração pode ter parado de funcionar — "
        "revise fase2/ocr.py."
    )


# --- configurar_ambiente_ocr -------------------------------------------------


def test_configura_ngl_com_default_seguro_sem_variavel_de_ambiente() -> None:
    configurar_ambiente_ocr()

    assert settings.LLAMA_CPP_NGL == 0


def test_configura_ngl_respeita_variavel_propria_do_projeto() -> None:
    os.environ["PDF_EXTRACTOR_LLAMA_NGL"] = "99"

    configurar_ambiente_ocr()

    assert settings.LLAMA_CPP_NGL == 99


def test_nao_sobrescreve_parallel_ja_configurado_explicitamente() -> None:
    """Simula alguém (ex.: a máquina canônica) já tendo configurado
    paralelismo maior antes de chamar o adaptador."""
    settings.SURYA_INFERENCE_PARALLEL = 4

    configurar_ambiente_ocr()

    assert settings.SURYA_INFERENCE_PARALLEL == 4


def test_usa_parallel_1_quando_nao_configurado() -> None:
    settings.SURYA_INFERENCE_PARALLEL = None

    configurar_ambiente_ocr()

    assert settings.SURYA_INFERENCE_PARALLEL == 1


def test_extra_args_ganha_image_min_tokens_sem_apagar_o_que_ja_existia() -> None:
    settings.LLAMA_CPP_EXTRA_ARGS = "--outro-flag valor"

    configurar_ambiente_ocr()

    assert "--outro-flag valor" in settings.LLAMA_CPP_EXTRA_ARGS
    assert "--image-min-tokens 1024" in settings.LLAMA_CPP_EXTRA_ARGS


def test_extra_args_nao_duplica_image_min_tokens_se_ja_presente() -> None:
    settings.LLAMA_CPP_EXTRA_ARGS = "--image-min-tokens 1024"

    configurar_ambiente_ocr()

    assert settings.LLAMA_CPP_EXTRA_ARGS.count("--image-min-tokens") == 1


def test_liga_fullpage_regen_e_capa_rodadas() -> None:
    configurar_ambiente_ocr()

    assert settings.SURYA_FULLPAGE_REGEN is True
    assert len(_surya_recognition_module._REGEN_ROUNDS) == RODADAS_DE_REGENERACAO


def test_idempotente_segunda_chamada_nao_refaz_trabalho() -> None:
    configurar_ambiente_ocr()
    settings.SURYA_INFERENCE_PARALLEL = 7  # simula algo mudando o valor depois

    configurar_ambiente_ocr()  # guard deve pular tudo, inclusive o "if None"

    assert settings.SURYA_INFERENCE_PARALLEL == 7


# --- ocr_pagina: tradução de resultado --------------------------------------


def test_bloco_normal_vira_blocoocr_com_conteudo() -> None:
    resultado = PageOCRResult(
        blocks=[bloco([100, 200, 500, 300], html="<p>texto lido</p>")],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    [b] = saida.blocos
    assert b.conteudo == "<p>texto lido</p>"
    assert b.rotulo == "Text"
    assert b.skipped is False
    assert saida.falhas == ()


def test_chama_predictor_em_modo_pagina_inteira() -> None:
    resultado = PageOCRResult(blocks=[], image_bbox=[0, 0, 10, 10])
    predictor = FalsoRecognitionPredictor(resultado)

    ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    [(_, full_page)] = predictor.chamadas
    assert full_page is True


def test_bloco_pulado_fica_sem_conteudo_mas_sem_falha() -> None:
    """Picture (roteado para o VLM de descrição no item 6) não é falha."""
    resultado = PageOCRResult(
        blocks=[bloco([0, 0, 100, 100], label="Picture", html="", skipped=True)],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    [b] = saida.blocos
    assert b.conteudo is None
    assert b.skipped is True
    assert saida.falhas == ()


def test_bloco_com_erro_vira_falha_erro_ferramenta() -> None:
    resultado = PageOCRResult(
        blocks=[bloco([10, 20, 110, 220], html="", error=True)],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=7, recognition_predictor=predictor)

    assert saida.blocos[0].conteudo is None
    [falha] = saida.falhas
    assert falha.tipo is TipoFalha.ERRO_FERRAMENTA
    assert falha.pagina == 7
    assert falha.tentativas == RODADAS_DE_REGENERACAO


def test_bloco_em_loop_vira_falha_loop_e_conteudo_nao_e_propagado() -> None:
    resultado = PageOCRResult(
        blocks=[bloco([10, 20, 110, 220], html=TEXTO_EM_LOOP)],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=3, recognition_predictor=predictor)

    assert saida.blocos[0].conteudo is None, "lixo em loop não pode virar conteúdo válido"
    [falha] = saida.falhas
    assert falha.tipo is TipoFalha.LOOP
    assert falha.pagina == 3


def test_bbox_do_bloco_e_convertida_para_pontos() -> None:
    resultado = PageOCRResult(
        blocks=[bloco([300, 600, 900, 1200])], image_bbox=[0, 0, 2550, 3300]
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(
        Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor, dpi=300
    )

    assert saida.blocos[0].bbox == BoundingBox(72.0, 144.0, 216.0, 288.0)


def test_multiplos_blocos_mantem_ordem_de_leitura() -> None:
    resultado = PageOCRResult(
        blocks=[
            bloco([0, 0, 100, 20], html="<p>um</p>", reading_order=0),
            bloco([0, 20, 100, 40], html="<p>dois</p>", reading_order=1),
        ],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    assert [b.conteudo for b in saida.blocos] == ["<p>um</p>", "<p>dois</p>"]


def test_ocr_pagina_configura_o_ambiente_automaticamente() -> None:
    """Não deveria ser preciso chamar configurar_ambiente_ocr() à parte."""
    assert ocr_module._ambiente_configurado is False
    resultado = PageOCRResult(blocks=[], image_bbox=[0, 0, 10, 10])
    predictor = FalsoRecognitionPredictor(resultado)

    ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    assert ocr_module._ambiente_configurado is True


def test_blocoocr_e_imutavel() -> None:
    b = BlocoOCR(bbox=BoundingBox(0, 0, 1, 1), rotulo="Text", conteudo=None, skipped=False)
    with pytest.raises(AttributeError):
        b.conteudo = "outro"  # type: ignore[misc]
