"""Testes do modelo de dados central da Fase 1 (pdf_extractor.fase1.modelos).

Cobre as invariantes aplicadas em __post_init__: um BoundingBox precisa ter
área positiva, e contem_texto só faz sentido para objetos do tipo IMAGEM.
Não é teste de fidelidade de extração (isso é papel dos golden-files,
quando a Fase 1 estiver completa) — é validação da estrutura de dados em
si, isolada de qualquer PDF real.
"""

import pytest

from pdf_extractor.fase1.modelos import (
    BoundingBox,
    ConflitoRegistrado,
    ObjetoGeometrico,
    Origem,
    TipoObjeto,
)


def test_bounding_box_valido_e_aceito() -> None:
    caixa = BoundingBox(x0=10.0, y0=20.0, x1=110.0, y1=220.0)
    assert (caixa.x0, caixa.y0, caixa.x1, caixa.y1) == (10.0, 20.0, 110.0, 220.0)


@pytest.mark.parametrize(
    ("x0", "y0", "x1", "y1"),
    [
        (10.0, 20.0, 10.0, 220.0),  # x1 == x0: linha vertical pura
        (10.0, 20.0, 110.0, 20.0),  # y1 == y0: linha horizontal pura
    ],
)
def test_bounding_box_degenerado_e_aceito(x0: float, y0: float, x1: float, y1: float) -> None:
    caixa = BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1)
    assert (caixa.x0, caixa.y0, caixa.x1, caixa.y1) == (x0, y0, x1, y1)


@pytest.mark.parametrize(
    ("x0", "y0", "x1", "y1"),
    [
        (110.0, 20.0, 10.0, 220.0),  # x1 < x0
        (10.0, 220.0, 110.0, 20.0),  # y1 < y0
    ],
)
def test_bounding_box_invalido_rejeitado(x0: float, y0: float, x1: float, y1: float) -> None:
    with pytest.raises(ValueError):
        BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1)


def test_objeto_geometrico_texto_sem_contem_texto_e_valido() -> None:
    objeto = ObjetoGeometrico(
        bbox=BoundingBox(0.0, 0.0, 100.0, 20.0),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
    )
    assert objeto.contem_texto is None
    assert objeto.conflitos == []


def test_objeto_geometrico_imagem_aceita_contem_texto() -> None:
    objeto = ObjetoGeometrico(
        bbox=BoundingBox(0.0, 0.0, 200.0, 150.0),
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=True,
    )
    assert objeto.contem_texto is True


def test_objeto_geometrico_nao_imagem_rejeita_contem_texto() -> None:
    with pytest.raises(ValueError):
        ObjetoGeometrico(
            bbox=BoundingBox(0.0, 0.0, 100.0, 20.0),
            tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
            origem=Origem.NATIVO,
            contem_texto=False,
        )


def test_conflito_pode_ser_anexado_apos_criacao_do_objeto() -> None:
    objeto = ObjetoGeometrico(
        bbox=BoundingBox(0.0, 0.0, 100.0, 20.0),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
    )
    conflito = ConflitoRegistrado(
        bbox_alternativo=BoundingBox(5.0, 0.0, 105.0, 22.0),
        origem_alternativa=Origem.VISUAL,
        tipo_alternativo=TipoObjeto.TABELA_NATIVA,
    )

    objeto.conflitos.append(conflito)

    assert objeto.conflitos == [conflito]
