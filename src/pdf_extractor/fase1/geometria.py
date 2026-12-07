"""Utilitários de geometria pura usados pela Fase 1.

Não depende de PDF nem de PyMuPDF — opera só sobre `BoundingBox`. Extraído
como módulo separado da introspecção nativa porque o agrupamento por
conectividade é um algoritmo genérico, testável isoladamente com
retângulos simples, sem precisar de nenhum PDF real.
"""

from __future__ import annotations

from collections.abc import Sequence

import shapely
from shapely.geometry.base import BaseGeometry

from pdf_extractor.modelos import BoundingBox

# Ruído de representação de uma coordenada que o PyMuPDF dá em pontos — o
# que sobra de erro de ponto flutuante na conversão de matrizes, nunca um
# limiar de leiaute. 0,1 pt, o mesmo valor de `margem_degenerado` abaixo.
# Nasceu na Fase 3 (`fase3/geometria.py`, item 3), que compara coordenadas
# entre páginas e entre objetos; foi promovido para cá na frente A2 da
# reabertura da Fase 2 (2026-11-30), quando a reconciliação da Fase 2
# passou a precisar dele para decidir se uma linha de texto atravessa a
# divisória de uma célula. A Fase 3 o importa daqui.
PISO_RUIDO_EXTRACAO = 0.1


def sobrepoe_na_horizontal(a: BoundingBox, b: BoundingBox) -> bool:
    """Faixas horizontais com sobreposição além do piso de ruído.

    Caixas que só encostam, ou que se sobrepõem menos que o piso ou
    exatamente o piso, não se sobrepõem. A ordem de leitura (item 5 da Fase
    3) usa para decidir se um par cai na regra vertical, a continuidade de
    tabela (item 6 da Fase 3) para saber se um texto está na mesma coluna
    que uma tabela, e a reconciliação da Fase 2 para saber se uma linha de
    texto atravessa a divisória de uma célula (frente A2). Promovida da
    Fase 3 junto com o piso."""
    return a.x0 < b.x1 - PISO_RUIDO_EXTRACAO and b.x0 < a.x1 - PISO_RUIDO_EXTRACAO


def _proximos(a: BoundingBox, b: BoundingBox, tolerancia: float) -> bool:
    """True se `a` (expandida por `tolerancia` em todas as direções) toca
    ou se sobrepõe a `b`.

    Teste padrão de não-separação por eixo: duas caixas NÃO se tocam se
    uma está inteiramente à esquerda, direita, acima ou abaixo da outra
    (com a margem de tolerância já somada); qualquer outro caso implica
    interseção ou proximidade suficiente.
    """
    return not (
        a.x1 + tolerancia < b.x0
        or b.x1 + tolerancia < a.x0
        or a.y1 + tolerancia < b.y0
        or b.y1 + tolerancia < a.y0
    )


def agrupar_por_conectividade(
    caixas: Sequence[BoundingBox], 
    tolerancia: float = 2.0
) -> list[list[int]]:
    """Agrupa índices de `caixas` em componentes conectados.

    Duas caixas pertencem ao mesmo grupo se se tocam, se sobrepõem, ou
    ficam a uma distância menor ou igual a `tolerancia` uma da outra —
    aplicado transitivamente (via union-find), então duas caixas que nunca
    se tocam diretamente ainda acabam no mesmo grupo se uma terceira caixa
    faz ponte entre elas.

    Retorna os grupos como listas de ÍNDICES em `caixas` (não bboxes já
    unidas), para que o resultado seja verificável com precisão em teste
    ("as caixas 0, 1 e 2 formaram um grupo") sem depender de reconstruir
    isso a partir de uma união geométrica.

    Comparação par-a-par, O(n²) — aceitável para a quantidade de desenhos
    vetoriais típica de uma página (dezenas, não milhares); não há
    necessidade de índice espacial (R-tree) nesta escala.
    """
    n = len(caixas)
    pai = list(range(n))

    def encontrar(indice: int) -> int:
        while pai[indice] != indice:
            pai[indice] = pai[pai[indice]]  # compressão de caminho
            indice = pai[indice]
        return indice

    def unir(indice_a: int, indice_b: int) -> None:
        raiz_a, raiz_b = encontrar(indice_a), encontrar(indice_b)
        if raiz_a != raiz_b:
            pai[raiz_b] = raiz_a

    for i in range(n):
        for j in range(i + 1, n):
            if _proximos(caixas[i], caixas[j], tolerancia):
                unir(i, j)

    grupos: dict[int, list[int]] = {}
    for i in range(n):
        grupos.setdefault(encontrar(i), []).append(i)

    return list(grupos.values())


def calcular_cobertura_nativa(
    caixas: Sequence[BoundingBox], margem_degenerado: float = 0.1
) -> BaseGeometry:
    """União geométrica exata das caixas fornecidas — representa a área da
    página já coberta por objetos nativos (Fase 1, item 5).

    Cada caixa recebe um buffer pequeno (`margem_degenerado`) antes de
    entrar na união. Necessário: uma caixa degenerada (largura ou altura
    zero — ex. uma linha vetorial isolada, não agrupada com nada por
    `agrupar_por_conectividade`) desaparece silenciosamente do resultado
    de `shapely.unary_union` sem esse buffer, porque tem área zero — o que
    faria a cobertura "esquecer" que um objeto nativo existe ali. Efeito
    colateral aceitável: caixas normais também crescem `margem_degenerado`
    em cada direção, uma fração de ponto, irrelevante na escala de
    conteúdo real de página.

    Lista vazia retorna um polígono vazio (`is_empty` True) — cobertura
    nula, não um erro, diferente de `uniao_bbox`.
    """
    if not caixas:
        return shapely.Polygon()

    poligonos = [
        shapely.box(c.x0, c.y0, c.x1, c.y1).buffer(margem_degenerado) for c in caixas
    ]
    return shapely.unary_union(poligonos)


def uniao_bbox(caixas: Sequence[BoundingBox]) -> BoundingBox:
    """Bbox mínima que contém todas as caixas fornecidas.

    Levanta ValueError para entrada vazia — não existe união geométrica
    significativa de um conjunto vazio de caixas.
    """
    if not caixas:
        raise ValueError("uniao_bbox requer ao menos uma caixa")

    return BoundingBox(
        x0=min(c.x0 for c in caixas),
        y0=min(c.y0 for c in caixas),
        x1=max(c.x1 for c in caixas),
        y1=max(c.y1 for c in caixas),
    )
