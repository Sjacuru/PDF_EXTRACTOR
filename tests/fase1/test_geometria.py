"""Testes de pdf_extractor.fase1.geometria.

Só retângulos sintéticos — nenhum PDF envolvido. Cobre agrupamento por
conectividade (toque, sobreposição, vão dentro/fora da tolerância,
transitividade em cadeia), união de bbox, e cálculo de cobertura nativa
via Shapely (incluindo o caso de caixa degenerada isolada, que revelou um
bug real de `unary_union` antes desta função ser escrita).
"""

import shapely
import pytest

from pdf_extractor.fase1.geometria import (
    agrupar_por_conectividade,
    calcular_cobertura_nativa,
    uniao_bbox,
)
from pdf_extractor.fase1.modelos import BoundingBox


def test_caixas_tocando_ficam_no_mesmo_grupo() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(10, 0, 20, 10)  # compartilha a aresta x=10

    grupos = agrupar_por_conectividade([a, b], tolerancia=0.0)

    assert grupos == [[0, 1]]


def test_caixas_sobrepostas_ficam_no_mesmo_grupo() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(5, 5, 15, 15)  # sobreposição parcial

    grupos = agrupar_por_conectividade([a, b], tolerancia=0.0)

    assert grupos == [[0, 1]]


def test_caixas_com_vao_dentro_da_tolerancia_ficam_no_mesmo_grupo() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(11.5, 0, 20, 10)  # vão de 1.5pt

    grupos = agrupar_por_conectividade([a, b], tolerancia=2.0)

    assert grupos == [[0, 1]]


def test_caixas_com_vao_maior_que_tolerancia_ficam_em_grupos_separados() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(13, 0, 20, 10)  # vão de 3.0pt

    grupos = agrupar_por_conectividade([a, b], tolerancia=2.0)

    assert sorted(grupos) == [[0], [1]]


def test_transitividade_agrupa_cadeia_em_um_unico_grupo() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(10, 0, 20, 10)  # toca A
    c = BoundingBox(20, 0, 30, 10)  # toca B, mas não toca A diretamente

    grupos = agrupar_por_conectividade([a, b, c], tolerancia=0.0)

    assert grupos == [[0, 1, 2]]


def test_caixa_isolada_fica_em_grupo_proprio() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(10, 0, 20, 10)  # toca A
    isolada = BoundingBox(1000, 1000, 1010, 1010)  # longe de tudo

    grupos = agrupar_por_conectividade([a, b, isolada], tolerancia=2.0)

    assert sorted(grupos) == [[0, 1], [2]]


def test_lista_vazia_retorna_lista_vazia() -> None:
    assert agrupar_por_conectividade([]) == []


def test_uniao_bbox_computa_envolvente_minima() -> None:
    caixas = [
        BoundingBox(10, 20, 30, 40),
        BoundingBox(0, 50, 15, 60),
        BoundingBox(25, 5, 35, 25),
    ]

    resultado = uniao_bbox(caixas)

    assert resultado == BoundingBox(x0=0, y0=5, x1=35, y1=60)


def test_uniao_bbox_lista_vazia_levanta_valueerror() -> None:
    with pytest.raises(ValueError):
        uniao_bbox([])


def test_cobertura_de_lista_vazia_e_geometria_vazia() -> None:
    cobertura = calcular_cobertura_nativa([])

    assert cobertura.is_empty


def test_cobertura_de_uma_caixa_normal_tem_area_proxima_da_caixa() -> None:
    caixa = BoundingBox(0, 0, 10, 10)
    area_sem_buffer = 100.0

    cobertura = calcular_cobertura_nativa([caixa], margem_degenerado=0.1)

    # o buffer infla a área (margem em volta de todo o perímetro, não é
    # aditivo simples) — deve crescer uma fração pequena, nunca dobrar
    assert area_sem_buffer < cobertura.area < area_sem_buffer * 1.1


def test_cobertura_de_caixas_sobrepostas_nao_conta_area_duas_vezes() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(5, 5, 15, 15)  # sobrepõe A em 5x5 = 25
    area_uniao_sem_buffer = 100.0 + 100.0 - 25.0  # 175, sobreposição descontada uma vez

    cobertura = calcular_cobertura_nativa([a, b], margem_degenerado=0.1)

    # perto de 175 (um pouco mais, por causa do buffer) — sempre bem abaixo
    # de 200, que seria o sinal de a sobreposição ter sido contada 2x
    assert area_uniao_sem_buffer < cobertura.area < 190.0


def test_caixa_degenerada_isolada_nao_desaparece_da_cobertura() -> None:
    """Reproduz o bug encontrado antes de escrever esta função: sem o
    buffer em cada caixa, uma linha isolada (área zero) some do resultado
    de unary_union, e uma detecção que a cruza não encontra nada ali."""
    caixa_normal = BoundingBox(0, 0, 10, 10)
    linha_isolada = BoundingBox(500, 500, 600, 500)  # altura zero, longe da caixa normal

    cobertura = calcular_cobertura_nativa([caixa_normal, linha_isolada])

    deteccao_sobre_a_linha = shapely.box(550, 490, 560, 510)
    intersecao = cobertura.intersection(deteccao_sobre_a_linha)

    assert not intersecao.is_empty
