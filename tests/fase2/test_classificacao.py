"""Testes da classificação da Fase 2 (item 2).

Sem PDF e sem modelo: todos os objetos são construídos à mão, e os traços
vetoriais entram como lista de BoundingBox. A suíte inteira roda em
milissegundos, o que importa numa fase cujas outras etapas custam minutos.

O teste central é `test_tabela_com_texto_dentro_vai_para_o_parser`: ele fixa
a correção da ordem da cascata. Com a ordem originalmente aprovada (conflito
antes de grade) ele falha, porque toda tabela tem texto dentro e seria
classificada como glifo.
"""

import pytest

from pdf_extractor.fase1.modelos import (
    BoundingBox,
    ConflitoRegistrado,
    ObjetoGeometrico,
    Origem,
    TipoObjeto,
)
from pdf_extractor.fase2.classificacao import (
    ObjetoRoteado,
    Roteamento,
    agrupar_por_ferramenta,
    classificar_pagina,
)


def grade_de_traços(
    x0: float, y0: float, largura: float, altura: float, linhas: int, colunas: int
) -> list[BoundingBox]:
    """Gera os traços de uma grade: `linhas+1` horizontais e `colunas+1` verticais.

    Traços degenerados (espessura zero), como o PyMuPDF devolve para linhas
    retas puras em `get_drawings()`.
    """
    horizontais = [
        BoundingBox(x0, y0 + i * altura / linhas, x0 + largura, y0 + i * altura / linhas)
        for i in range(linhas + 1)
    ]
    verticais = [
        BoundingBox(x0 + j * largura / colunas, y0, x0 + j * largura / colunas, y0 + altura)
        for j in range(colunas + 1)
    ]
    return horizontais + verticais


def conflito_de_texto(bbox: BoundingBox) -> ConflitoRegistrado:
    return ConflitoRegistrado(
        bbox_alternativo=bbox,
        origem_alternativa=Origem.VISUAL,
        tipo_alternativo=TipoObjeto.TEXTO_CORRIDO,
    )


# --- Cascata do VETOR_GRAFICO ---------------------------------------------
#
# A definição de "isto é uma grade" (forma_grade) foi extraída para
# fase2/tabela.py, junto com seus próprios testes — inclusive os dois falsos
# positivos reais que motivaram a heurística de cruzamento. Os testes aqui
# ficam só com a decisão de roteamento em si.


def test_tabela_com_texto_dentro_vai_para_o_parser() -> None:
    """FIXA A CORREÇÃO DA ORDEM DA CASCATA.

    Uma tabela nativa tem texto dentro dela, então o detector visual gera
    conflito sobre ela. Na ordem originalmente aprovada (conflito antes de
    grade) este objeto seria classificado como glifo e o parser de tabela
    nunca receberia nada.
    """
    bbox = BoundingBox(0, 0, 100, 60)
    tabela = ObjetoGeometrico(
        bbox=bbox,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        conflitos=[conflito_de_texto(BoundingBox(10, 10, 90, 20))],
    )
    traços = grade_de_traços(0, 0, 100, 60, linhas=2, colunas=2)

    [roteado] = classificar_pagina([tabela], traços)

    assert roteado.roteamento is Roteamento.PARSER_TABELA
    assert len(roteado.retas) == len(traços)


def test_glifo_sem_grade_mas_com_conflito_e_absorvido_pelo_ocr() -> None:
    bbox = BoundingBox(10, 10, 18, 22)
    glifo = ObjetoGeometrico(
        bbox=bbox,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        conflitos=[conflito_de_texto(bbox)],
    )

    [roteado] = classificar_pagina([glifo], [])

    assert roteado.roteamento is Roteamento.ABSORVIDO_OCR
    assert roteado.retas == ()


def test_vetor_sem_grade_e_sem_conflito_e_decorativo() -> None:
    decorativo = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 40, 40),
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
    )

    [roteado] = classificar_pagina([decorativo], [])

    assert roteado.roteamento is Roteamento.NENHUMA


def test_conflito_que_nao_e_de_texto_nao_conta_como_glifo() -> None:
    """Só detecção classificada como texto pelo motor visual vale como sinal."""
    bbox = BoundingBox(0, 0, 40, 40)
    objeto = ObjetoGeometrico(
        bbox=bbox,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        conflitos=[
            ConflitoRegistrado(
                bbox_alternativo=bbox,
                origem_alternativa=Origem.VISUAL,
                tipo_alternativo=TipoObjeto.IMAGEM,
            )
        ],
    )

    [roteado] = classificar_pagina([objeto], [])

    assert roteado.roteamento is Roteamento.NENHUMA


def test_traços_fora_da_bbox_do_objeto_nao_sao_atribuidos_a_ele() -> None:
    """Casamento é por contenção geométrica, não por ordem da lista."""
    objeto = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 50, 50),
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
    )
    traços_de_outro_lugar = grade_de_traços(500, 500, 100, 60, linhas=2, colunas=2)

    [roteado] = classificar_pagina([objeto], traços_de_outro_lugar)

    assert roteado.roteamento is Roteamento.NENHUMA
    assert roteado.retas == ()


# --- Imagens ---------------------------------------------------------------


def test_imagem_com_texto_e_absorvida_pelo_ocr() -> None:
    imagem = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 100, 100),
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=True,
    )

    [roteado] = classificar_pagina([imagem], [])

    assert roteado.roteamento is Roteamento.ABSORVIDO_OCR


def test_imagem_sem_texto_vai_para_descricao_do_vlm() -> None:
    """Decisão fechada na Fase 1: imagem sem texto recebe descrição
    contextual breve, não elisão."""
    imagem = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 100, 100),
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=False,
    )

    [roteado] = classificar_pagina([imagem], [])

    assert roteado.roteamento is Roteamento.DESCRICAO_VLM


def test_imagem_com_contem_texto_indefinido_falha_alto() -> None:
    """A fusão da Fase 1 garante o campo decidido; None significa mapa sem
    fusão — falhar é melhor que escolher um default e mascarar."""
    imagem = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 100, 100),
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
    )

    with pytest.raises(ValueError, match="contem_texto=None"):
        classificar_pagina([imagem], [])


# --- Texto -----------------------------------------------------------------


def test_texto_nativo_com_conteudo_nao_precisa_de_ferramenta() -> None:
    texto = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 100, 20),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
        conteudo="já extraído pela introspecção nativa",
    )

    [roteado] = classificar_pagina([texto], [])

    assert roteado.roteamento is Roteamento.NENHUMA


def test_texto_visual_sem_conteudo_e_absorvido_pelo_ocr() -> None:
    texto = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 100, 20),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.VISUAL,
    )

    [roteado] = classificar_pagina([texto], [])

    assert roteado.roteamento is Roteamento.ABSORVIDO_OCR


# --- Agrupamento por ferramenta -------------------------------------------


def test_agrupamento_traz_todas_as_chaves_mesmo_vazias() -> None:
    agrupado = agrupar_por_ferramenta([])

    assert set(agrupado) == set(Roteamento)
    assert all(lista == [] for lista in agrupado.values())


def test_agrupamento_separa_por_ferramenta_preservando_ordem() -> None:
    def vetor(x: float) -> ObjetoGeometrico:
        bbox = BoundingBox(x, 0, x + 5, 10)
        return ObjetoGeometrico(
            bbox=bbox,
            tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
            origem=Origem.NATIVO,
            conflitos=[conflito_de_texto(bbox)],
        )

    roteados = [
        ObjetoRoteado(vetor(0), Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(vetor(10), Roteamento.DESCRICAO_VLM),
        ObjetoRoteado(vetor(20), Roteamento.ABSORVIDO_OCR),
    ]

    agrupado = agrupar_por_ferramenta(roteados)

    assert len(agrupado[Roteamento.ABSORVIDO_OCR]) == 2
    assert len(agrupado[Roteamento.DESCRICAO_VLM]) == 1
    assert agrupado[Roteamento.ABSORVIDO_OCR][0].objeto.bbox.x0 == 0
    assert agrupado[Roteamento.ABSORVIDO_OCR][1].objeto.bbox.x0 == 20
