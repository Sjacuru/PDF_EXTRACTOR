"""Testes de pdf_extractor.fase3.geometria.

Só geometria pura, sem PDF. O que importa aqui é a semântica de "mesma
posição entre páginas": faixa vertical igual e uma das três âncoras de
alinhamento igual — e nada além do piso de ruído como tolerância.
"""

import pytest

from pdf_extractor.fase3.geometria import (
    PISO_RUIDO_EXTRACAO,
    mesma_coordenada,
    mesma_posicao_entre_paginas,
    sobrepoe_na_horizontal,
)
from pdf_extractor.modelos import BoundingBox


def test_piso_de_ruido_e_o_mesmo_valor_da_margem_degenerada_da_fase_1() -> None:
    """Um único número para o ruído de coordenada no projeto inteiro."""
    assert PISO_RUIDO_EXTRACAO == 0.1


def test_mesma_coordenada_tolera_so_o_piso_de_ruido() -> None:
    assert mesma_coordenada(100.0, 100.0 + PISO_RUIDO_EXTRACAO)
    assert not mesma_coordenada(100.0, 100.0 + 2 * PISO_RUIDO_EXTRACAO)


def test_caixas_identicas_estao_na_mesma_posicao() -> None:
    a = BoundingBox(50.0, 20.0, 300.0, 32.0)
    assert mesma_posicao_entre_paginas(a, BoundingBox(50.0, 20.0, 300.0, 32.0))


@pytest.mark.parametrize(
    ("b", "ancora"),
    [
        (BoundingBox(50.0, 20.0, 310.0, 32.0), "esquerda: x0 igual, x1 cresce"),
        (BoundingBox(40.0, 20.0, 300.0, 32.0), "direita: x1 igual, x0 recua"),
        (BoundingBox(45.0, 20.0, 305.0, 32.0), "centro: os dois lados crescem igual"),
    ],
)
def test_token_que_muda_de_largura_mantem_a_ancora_do_alinhamento(b: BoundingBox, ancora: str) -> None:
    a = BoundingBox(50.0, 20.0, 300.0, 32.0)
    assert mesma_posicao_entre_paginas(a, b), ancora


def test_faixa_vertical_diferente_nao_e_a_mesma_posicao() -> None:
    a = BoundingBox(50.0, 20.0, 300.0, 32.0)
    assert not mesma_posicao_entre_paginas(a, BoundingBox(50.0, 21.0, 300.0, 33.0))


def test_deslocamento_horizontal_sem_ancora_comum_nao_e_a_mesma_posicao() -> None:
    """Mesma largura, deslocada 5pt: nem x0, nem x1, nem centro batem."""
    a = BoundingBox(50.0, 20.0, 300.0, 32.0)
    assert not mesma_posicao_entre_paginas(a, BoundingBox(55.0, 20.0, 305.0, 32.0))


def test_sobrepoe_na_horizontal_exige_sobreposicao_alem_do_piso() -> None:
    a = BoundingBox(0.0, 0.0, 100.0, 10.0)
    assert sobrepoe_na_horizontal(a, BoundingBox(50.0, 20.0, 150.0, 30.0))
    assert sobrepoe_na_horizontal(a, BoundingBox(100.0 - 2 * PISO_RUIDO_EXTRACAO, 20.0, 150.0, 30.0))
    # Encostar, ou entrar só o piso de ruído, não é sobrepor.
    assert not sobrepoe_na_horizontal(a, BoundingBox(100.0, 20.0, 150.0, 30.0))
    assert not sobrepoe_na_horizontal(a, BoundingBox(100.0 - PISO_RUIDO_EXTRACAO, 20.0, 150.0, 30.0))
    assert not sobrepoe_na_horizontal(a, BoundingBox(120.0, 0.0, 150.0, 10.0))


def test_sobrepoe_na_horizontal_e_simetrica_e_ignora_a_vertical() -> None:
    a = BoundingBox(0.0, 0.0, 100.0, 10.0)
    b = BoundingBox(50.0, 500.0, 150.0, 510.0)
    assert sobrepoe_na_horizontal(a, b) and sobrepoe_na_horizontal(b, a)
