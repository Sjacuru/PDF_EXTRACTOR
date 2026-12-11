"""Fusão espacial da Fase 1 (item 7): reconcilia o que a introspecção
nativa (item 3) achou com o que a detecção visual do Surya (item 6) achou.

Regra central, já decidida: nativo sempre vence como leitura primária onde
há sobreposição. A leitura do Surya que perde não é descartada — fica
anexada ao objeto nativo correspondente como um `ConflitoRegistrado`.
Detecções do Surya sem nenhuma sobreposição entram no mapa como objetos
primários próprios, origem=VISUAL.

Também decide `contem_texto` de toda imagem nativa (papel que seria do
item 4, absorvido aqui — ver `docs/fases/fase1.md > "Implementação da
Fase 1"`): uma imagem que recebeu ao menos
uma detecção de texto sobreposta vira `contem_texto=True`; uma imagem que
não recebeu nenhuma vira `contem_texto=False` — nunca fica em branco.
"""

from __future__ import annotations

import shapely

from pdf_extractor.fase1.geometria import calcular_cobertura_nativa
from pdf_extractor.modelos import (
    BoundingBox,
    ConflitoRegistrado,
    ObjetoGeometrico,
    TipoObjeto,
)

LIMIAR_AREA_SOBREPOSICAO_DESPREZIVEL = 1.0  # pontos²


def _para_shapely(bbox: BoundingBox, margem: float) -> shapely.Polygon:
    return shapely.box(bbox.x0, bbox.y0, bbox.x1, bbox.y1).buffer(margem)


def fundir_nativo_e_visual(
    objetos_nativos: list[ObjetoGeometrico],
    deteccoes_visuais: list[ObjetoGeometrico],
    margem_degenerado: float = 0.1,
) -> list[ObjetoGeometrico]:
    """Combina objetos nativos e detecções visuais num único mapa da página.

    Não muta `objetos_nativos` nem `deteccoes_visuais` na entrada — os
    objetos nativos que ganham conflito/`contem_texto` são os mesmos
    objetos (mutáveis) que aparecem na lista retornada, então mutá-los é
    intencional; só não alteramos as listas originais em si.
    """
    cobertura = calcular_cobertura_nativa(
        [o.bbox for o in objetos_nativos], margem_degenerado=margem_degenerado
    )
    poligonos_nativos = [
        (objeto, _para_shapely(objeto.bbox, margem_degenerado)) for objeto in objetos_nativos
    ]

    resultado: list[ObjetoGeometrico] = list(objetos_nativos)

    for deteccao in deteccoes_visuais:
        poligono_deteccao = _para_shapely(deteccao.bbox, margem_degenerado)

        sobrepoe_cobertura = (
            not cobertura.is_empty
            and poligono_deteccao.intersection(cobertura).area
            >= LIMIAR_AREA_SOBREPOSICAO_DESPREZIVEL
        )
        if not sobrepoe_cobertura:
            resultado.append(deteccao)
            continue

        objetos_sobrepostos = [
            objeto
            for objeto, poligono_nativo in poligonos_nativos
            if poligono_deteccao.intersection(poligono_nativo).area
            >= LIMIAR_AREA_SOBREPOSICAO_DESPREZIVEL
        ]

        if not objetos_sobrepostos:
            # a cobertura geral acusou sobreposição, mas nenhum objeto
            # individual bateu (caso raro de borda) — trata como território
            # novo, por segurança, em vez de descartar a detecção
            resultado.append(deteccao)
            continue

        for objeto_nativo in objetos_sobrepostos:
            objeto_nativo.conflitos.append(
                ConflitoRegistrado(
                    bbox_alternativo=deteccao.bbox,
                    origem_alternativa=deteccao.origem,
                    tipo_alternativo=deteccao.tipo_preliminar,
                )
            )
            if objeto_nativo.tipo_preliminar is TipoObjeto.IMAGEM:
                objeto_nativo.contem_texto = True

    for objeto in resultado:
        if objeto.tipo_preliminar is TipoObjeto.IMAGEM and objeto.contem_texto is None:
            objeto.contem_texto = False

    return resultado
