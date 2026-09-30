"""Orquestrador da Fase 1 (item 8): interface pública da fase.

Liga introspecção nativa (item 3), detecção visual (item 6) e fusão
espacial (item 7) numa sequência só, para o documento inteiro. Único
ponto de entrada que o resto do sistema (Fase 2, e futuramente o
orquestrador do Módulo Piloto) deveria precisar conhecer desta fase —
o resto (geometria.py, introspeccao_nativa.py, deteccao_visual.py,
fusao.py) é detalhe de implementação.
"""

from __future__ import annotations

from pathlib import Path

import fitz
from surya.detection import DetectionPredictor

from pdf_extractor.fase1.deteccao_visual import detectar_texto_visual
from pdf_extractor.fase1.fusao import fundir_nativo_e_visual
from pdf_extractor.fase1.introspeccao_nativa import introspectar_pagina_nativa
from pdf_extractor.fase1.modelos import ObjetoGeometrico


def mapear_geometria(
    caminho_pdf: str | Path, det_predictor: DetectionPredictor | None = None
) -> list[list[ObjetoGeometrico]]:
    """Mapeia a geometria de um PDF inteiro, página por página.

    Devolve uma lista por página, cada uma com os `ObjetoGeometrico`
    daquela página já fundidos (nativo + visual, conforme `fusao.py`).

    `det_predictor` pode ser passado já carregado — útil para reaproveitar
    entre documentos de um mesmo lote, já que carregar o modelo é a parte
    mais lenta desta função. Se omitido, um novo é criado aqui.
    """
    if det_predictor is None:
        det_predictor = DetectionPredictor()

    documento = fitz.open(caminho_pdf)
    try:
        paginas: list[list[ObjetoGeometrico]] = []
        for pagina in documento:
            objetos_nativos = introspectar_pagina_nativa(pagina)
            deteccoes_visuais = detectar_texto_visual(pagina, det_predictor)
            objetos_pagina = fundir_nativo_e_visual(objetos_nativos, deteccoes_visuais)
            paginas.append(objetos_pagina)
        return paginas
    finally:
        documento.close()
