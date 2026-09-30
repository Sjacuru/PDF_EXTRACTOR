"""Testes de pdf_extractor.fase1.deteccao_visual.

Usa o modelo real do Surya (via fixture de sessão `det_predictor`, em
conftest.py) contra o PDF sintético — não há como testar isso com mocks
sem perder o valor do teste, já que o objetivo é validar a integração de
verdade (rasterização, inferência, conversão de coordenadas).
"""

from pathlib import Path

import fitz
import pytest
from surya.detection import DetectionPredictor

from pdf_extractor.fase1.deteccao_visual import detectar_texto_visual
from pdf_extractor.fase1.modelos import Origem, TipoObjeto
from tests.fixtures.gerar_pdf_sintetico import gerar_pdf_sintetico


@pytest.fixture
def pagina_1_sintetica(tmp_path: Path) -> fitz.Page:
    caminho = gerar_pdf_sintetico(tmp_path / "sintetico.pdf")
    documento = fitz.open(caminho)
    yield documento[0]
    documento.close()


def test_encontra_o_titulo_da_pagina_1(
    pagina_1_sintetica: fitz.Page, det_predictor: DetectionPredictor
) -> None:
    objetos = detectar_texto_visual(pagina_1_sintetica, det_predictor)

    # título nativo real: bbox (50.0, 42.8, 258.1, 64.8) — pelo menos uma
    # detecção visual deve cair nessa vizinhança (não precisa bater exato,
    # é outro motor, medindo por heatmap, não por glifo)
    bbox_titulo_aproximado = (40, 35, 270, 75)
    assert any(
        o.bbox.x0 >= bbox_titulo_aproximado[0] - 10
        and o.bbox.y0 >= bbox_titulo_aproximado[1] - 10
        and o.bbox.x1 <= bbox_titulo_aproximado[2] + 10
        and o.bbox.y1 <= bbox_titulo_aproximado[3] + 10
        for o in objetos
    )


def test_coordenadas_ficam_em_espaco_de_pontos_nao_pixels(
    pagina_1_sintetica: fitz.Page, det_predictor: DetectionPredictor
) -> None:
    objetos = detectar_texto_visual(pagina_1_sintetica, det_predictor)

    largura_pagina_pt, altura_pagina_pt = pagina_1_sintetica.rect.width, pagina_1_sintetica.rect.height
    assert objetos  # a página tem texto, algo deveria ter sido detectado
    for o in objetos:
        assert 0 <= o.bbox.x0 < o.bbox.x1 <= largura_pagina_pt + 1
        assert 0 <= o.bbox.y0 < o.bbox.y1 <= altura_pagina_pt + 1


def test_limiar_de_confianca_mais_alto_produz_menos_ou_igual_deteccoes(
    pagina_1_sintetica: fitz.Page, det_predictor: DetectionPredictor
) -> None:
    permissivo = detectar_texto_visual(pagina_1_sintetica, det_predictor, limiar_confianca=0.0)
    rigoroso = detectar_texto_visual(pagina_1_sintetica, det_predictor, limiar_confianca=0.99)

    assert len(rigoroso) <= len(permissivo)


def test_objetos_retornados_sao_visual_texto_corrido_sem_conteudo(
    pagina_1_sintetica: fitz.Page, det_predictor: DetectionPredictor
) -> None:
    objetos = detectar_texto_visual(pagina_1_sintetica, det_predictor)

    assert objetos
    for o in objetos:
        assert o.origem is Origem.VISUAL
        assert o.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO
        assert o.conteudo is None
