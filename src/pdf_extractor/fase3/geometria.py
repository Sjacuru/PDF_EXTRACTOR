"""Predicados geométricos da Fase 3 e o piso de ruído que todos compartilham.

A Fase 3 decide ordem de leitura, repetição entre páginas e continuidade de
tabela comparando coordenadas que a Fase 1 produziu em pontos, exatas até
onde o PDF permite. A única tolerância admitida nessas comparações é o
ruído de representação da própria coordenada — o que sobra de erro de
ponto flutuante quando o PyMuPDF converte matrizes e a fusão expande caixas
degeneradas —, nunca um "vão mínimo" entre colunas ou um limiar de leiaute
(decisão do Ramo 1 do grill-me da Fase 3: nenhuma constante de leiaute).

`PISO_RUIDO_EXTRACAO` é esse piso: 0,1 pt, o mesmo valor que
`fase1/geometria.py` já usa como `margem_degenerado` ao calcular a
cobertura nativa. Nasceu aqui (item 3) e foi promovido para
`fase1/geometria.py` na frente A2 da reabertura da Fase 2 (2026-11-30),
quando a reconciliação da Fase 2 passou a precisar dele, junto com
`sobrepoe_na_horizontal`; os dois continuam importáveis daqui, para os
usos da Fase 3 não mudarem.
"""

from __future__ import annotations

from pdf_extractor.fase1.geometria import PISO_RUIDO_EXTRACAO, sobrepoe_na_horizontal
from pdf_extractor.modelos import BoundingBox

__all__ = ["PISO_RUIDO_EXTRACAO", "mesma_coordenada", "mesma_posicao_entre_paginas", "sobrepoe_na_horizontal"]


def mesma_coordenada(a: float, b: float) -> bool:
    """Duas coordenadas são a mesma quando diferem menos que o piso de ruído."""
    return abs(a - b) <= PISO_RUIDO_EXTRACAO


def mesma_posicao_entre_paginas(a: BoundingBox, b: BoundingBox) -> bool:
    """Decide se duas caixas, em páginas diferentes, ocupam o mesmo lugar.

    Exige a mesma faixa vertical (`y0` e `y1`) e a mesma âncora de
    alinhamento — `x0` (alinhado à esquerda), `x1` (à direita) ou o centro
    (centralizado). Comparar a caixa inteira falharia justamente no caso
    que o Ramo 2 quer tolerar: um rodapé "Página 9"/"Página 12" alinhado à
    esquerda mantém `x0`, mas `x1` cresce um dígito. Um token que muda de
    largura nunca desloca a âncora do próprio alinhamento.
    """
    if not (mesma_coordenada(a.y0, b.y0) and mesma_coordenada(a.y1, b.y1)):
        return False
    centro_a = (a.x0 + a.x1) / 2
    centro_b = (b.x0 + b.x1) / 2
    return (
        mesma_coordenada(a.x0, b.x0)
        or mesma_coordenada(a.x1, b.x1)
        or mesma_coordenada(centro_a, centro_b)
    )
