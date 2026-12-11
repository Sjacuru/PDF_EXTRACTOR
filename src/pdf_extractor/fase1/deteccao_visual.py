"""Detecção visual da Fase 1 (item 6): acha linhas de texto que a
introspecção nativa não capturou, rodando o detector leve do Surya
(`surya.detection.DetectionPredictor`) sobre a página rasterizada.

Deliberadamente não usa o restante do Surya (layout, OCR, reconhecimento
de tabela) — essa parte completa exige um servidor de inferência local
(vllm ou llama.cpp) rodando à parte, fora do escopo desta versão. Só o
detector de linha de texto é usado: é um modelo torch pequeno e autônomo,
sem essa exigência (ver `docs/fases/fase1.md > "Implementação da Fase 1"`,
item 6, para o raciocínio completo).

Por isso `conteudo` nunca é "preenchido" aqui: o detector acha ONDE há
texto, não O QUE o texto diz — isso permanece tarefa de OCR completo,
fora de escopo desta função.
"""

from __future__ import annotations

import fitz
from PIL import Image 
from surya.detection import DetectionPredictor

from pdf_extractor.modelos import BoundingBox, ObjetoGeometrico, Origem, TipoObjeto


def _rasterizar_pagina(pagina: fitz.Page, dpi: int) -> Image.Image:
    """Renderiza a página inteira como imagem RGB, no DPI escolhido."""
    pixmap = pagina.get_pixmap(dpi=dpi)
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def detectar_texto_visual(
    pagina: fitz.Page,
    det_predictor: DetectionPredictor,
    dpi: int = 150,
    limiar_confianca: float = 0.5,
) -> list[ObjetoGeometrico]:
    """Detecta linhas de texto na página via visão computacional (Surya).

    `det_predictor` é recebido já instanciado, não criado aqui — carregar
    o modelo é a parte mais lenta desta operação (sobretudo em CPU); quem
    processa várias páginas cria o predictor uma vez e reaproveita entre
    chamadas.

    Cada detecção é convertida de pixels (espaço do Surya) para pontos
    (espaço do PDF nativo) via `fator = 72/DPI`, aplicada logo aqui —
    decisão já fechada de que Fases 2 e 3 nunca lidam com pixels.

    Detecções abaixo de `limiar_confianca` são descartadas. Resultado tem
    sempre `tipo_preliminar=TEXTO_CORRIDO`, `origem=VISUAL`,
    `conteudo=None`.
    """
    imagem = _rasterizar_pagina(pagina, dpi)
    resultado = det_predictor([imagem])[0]

    fator_pixel_para_ponto = 72.0 / dpi

    objetos = []
    for deteccao in resultado.bboxes:
        if deteccao.confidence < limiar_confianca:
            continue

        x0, y0, x1, y1 = deteccao.bbox
        objetos.append(
            ObjetoGeometrico(
                bbox=BoundingBox(
                    x0=x0 * fator_pixel_para_ponto,
                    y0=y0 * fator_pixel_para_ponto,
                    x1=x1 * fator_pixel_para_ponto,
                    y1=y1 * fator_pixel_para_ponto,
                ),
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=Origem.VISUAL,
            )
        )
    return objetos
