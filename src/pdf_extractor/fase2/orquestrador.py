"""Orquestrador da Fase 2 (item 7): interface pública da fase.

Liga classificação (item 2), reconstrução de tabela (item 3), OCR de página
inteira (item 4), reconciliação híbrida (item 5) e descrição via VLM (item
6) numa sequência só, para o documento inteiro — mesmo papel que
`fase1.orquestrador.mapear_geometria` cumpre para a Fase 1.

Execução agrupada por ferramenta (decisão já fechada na Anatomia da Fase 2,
"um modelo na memória por vez"): classificação e tabela primeiro (geometria
pura, sem modelo), depois uma passada de OCR cobrindo todas as páginas,
depois reconciliação, depois uma passada de descrição cobrindo todas as
páginas. Cada passada carrega seu modelo uma vez só e o reaproveita —
mesmo padrão de `mapear_geometria` com `det_predictor`.
"""

from __future__ import annotations

from pathlib import Path

import fitz
from PIL import Image
from surya.inference.backends.llamacpp import LlamaCppBackend
from surya.inference.backends.spawn import SpawnError
from surya.recognition import RecognitionPredictor

from pdf_extractor.fase1.modelos import BoundingBox, ObjetoGeometrico, TipoObjeto
from pdf_extractor.fase2.classificacao import ObjetoRoteado, Roteamento, classificar_pagina
from pdf_extractor.fase2.descricao import DPI_DESCRICAO, descrever_pagina
from pdf_extractor.fase2.modelos import FalhaRegistrada, Proveniencia, TipoFalha
from pdf_extractor.fase2.ocr import DPI_OCR, ResultadoOCRPagina, configurar_ambiente_ocr, ocr_pagina
from pdf_extractor.fase2.reconciliacao import reconciliar_pagina
from pdf_extractor.fase2.tabela import reconstruir_tabela


def _rasterizar(pagina: fitz.Page, dpi: int) -> Image.Image:
    pm = pagina.get_pixmap(dpi=dpi)
    return Image.frombytes("RGB", (pm.width, pm.height), pm.samples)


def _falha_servidor_indisponivel(
    objeto: ObjetoGeometrico, proveniencia: Proveniencia, numero_pagina: int
) -> FalhaRegistrada:
    """Marca `objeto` como não processado por indisponibilidade de servidor
    (ver `TipoFalha.SERVIDOR_INDISPONIVEL`) — muta `objeto` em vista, mesmo
    padrão já usado no ramo `NENHUMA` de `reconciliacao.py`."""
    falha = FalhaRegistrada(
        tipo=TipoFalha.SERVIDOR_INDISPONIVEL,
        tentativas=1,
        pagina=numero_pagina,
        bbox=objeto.bbox,
        mensagem=f"servidor de {proveniencia.value} inacessível",
    )
    objeto.proveniencia = proveniencia
    objeto.falhas = [falha]
    return falha


def _classificar_e_reconstruir_tabelas(
    paginas: list[list[ObjetoGeometrico]], documento: fitz.Document
) -> list[list[ObjetoRoteado]]:
    roteados_por_pagina = []
    for objetos, pagina in zip(paginas, documento):
        caixas_vetoriais = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
        roteados = classificar_pagina(objetos, caixas_vetoriais)
        for roteado in roteados:
            if roteado.roteamento is Roteamento.PARSER_TABELA:
                roteado.objeto.estrutura_tabela = reconstruir_tabela(
                    roteado.retas, roteado.objeto.bbox
                )
        roteados_por_pagina.append(roteados)
    return roteados_por_pagina


def _executar_ocr(
    roteados_por_pagina: list[list[ObjetoRoteado]],
    documento: fitz.Document,
    recognition_predictor: RecognitionPredictor | None,
) -> tuple[list[list[ObjetoRoteado]], list[ResultadoOCRPagina], list[list[ObjetoGeometrico]], list[FalhaRegistrada]]:
    """Roda OCR de página inteira em todas as páginas; devolve os roteados
    (com os `ABSORVIDO_OCR` afetados por indisponibilidade já removidos),
    os resultados de OCR por página, e os objetos já marcados como
    indisponíveis por página — o chamador precisa emendar esses de volta na
    lista final depois da reconciliação, já que eles saem de `roteados` e
    portanto `reconciliar_pagina` nunca os veria.

    Um `SpawnError` é tratado como indisponibilidade da passada inteira, não
    só daquela página — um servidor que não sobe para a primeira chamada
    não vai subir sozinho para a próxima (ver `TipoFalha.SERVIDOR_INDISPONIVEL`).
    Páginas restantes não tentam mais o OCR; seus objetos `ABSORVIDO_OCR`
    são marcados diretamente, sem passar pela reconciliação (que não
    distinguiria isso de "OCR rodou e não achou nada").

    `recognition_predictor` pode ser passado já carregado (mesmo padrão de
    `fase1.orquestrador.mapear_geometria` com `det_predictor`) — útil para
    reaproveitar entre documentos de um lote e para testes com um objeto
    falso. Se omitido, um `RecognitionPredictor` real é criado aqui.
    """
    configurar_ambiente_ocr()
    if recognition_predictor is None:
        recognition_predictor = RecognitionPredictor()

    roteados_filtrados: list[list[ObjetoRoteado]] = []
    resultados_ocr = []
    objetos_indisponiveis_por_pagina: list[list[ObjetoGeometrico]] = []
    todas_falhas: list[FalhaRegistrada] = []
    servidor_indisponivel = False

    for numero_pagina, (roteados, pagina) in enumerate(zip(roteados_por_pagina, documento)):
        if not servidor_indisponivel:
            imagem = _rasterizar(pagina, DPI_OCR)
            try:
                resultado = ocr_pagina(imagem, numero_pagina, recognition_predictor, dpi=DPI_OCR)
                resultados_ocr.append(resultado)
                roteados_filtrados.append(roteados)
                objetos_indisponiveis_por_pagina.append([])
                continue
            except SpawnError:
                servidor_indisponivel = True

        pendentes = [r for r in roteados if r.roteamento is Roteamento.ABSORVIDO_OCR]
        restantes = [r for r in roteados if r.roteamento is not Roteamento.ABSORVIDO_OCR]
        for roteado in pendentes:
            falha = _falha_servidor_indisponivel(roteado.objeto, Proveniencia.OCR, numero_pagina)
            todas_falhas.append(falha)

        resultados_ocr.append(ResultadoOCRPagina(blocos=(), falhas=()))
        roteados_filtrados.append(restantes)
        objetos_indisponiveis_por_pagina.append([r.objeto for r in pendentes])

    return roteados_filtrados, resultados_ocr, objetos_indisponiveis_por_pagina, todas_falhas


def _executar_descricao(
    objetos_finais_por_pagina: list[list[ObjetoGeometrico]],
    documento: fitz.Document,
    backend: LlamaCppBackend | None,
) -> list[FalhaRegistrada]:
    """Consolida e descreve, via VLM, os objetos `IMAGEM` ainda pendentes
    (`proveniencia is None`) em cada página — muta `objetos_finais_por_pagina`
    em vista, substituindo fragmentos pendentes pelos objetos consolidados
    que `descrever_pagina` devolve (item 6: a função não muta mais em vista
    quando há consolidação).

    Mesma política de indisponibilidade de servidor do OCR: um `SpawnError`
    marca a passada inteira como indisponível, sem tentar de novo por
    página. `backend` opcional pelo mesmo motivo de `recognition_predictor`
    em `_executar_ocr`.
    """
    if backend is None:
        backend = LlamaCppBackend()
    todas_falhas: list[FalhaRegistrada] = []
    servidor_indisponivel = False

    for numero_pagina, pagina in enumerate(documento):
        finais = objetos_finais_por_pagina[numero_pagina]
        pendentes = [
            o for o in finais if o.tipo_preliminar is TipoObjeto.IMAGEM and o.proveniencia is None
        ]
        if not pendentes:
            continue

        if servidor_indisponivel:
            for objeto in pendentes:
                todas_falhas.append(_falha_servidor_indisponivel(objeto, Proveniencia.VLM, numero_pagina))
            continue

        imagem_pagina = _rasterizar(pagina, DPI_DESCRICAO)
        try:
            consolidados, falhas = descrever_pagina(imagem_pagina, pendentes, backend, numero_pagina)
        except SpawnError:
            servidor_indisponivel = True
            for objeto in pendentes:
                todas_falhas.append(_falha_servidor_indisponivel(objeto, Proveniencia.VLM, numero_pagina))
            continue

        ids_pendentes = {id(o) for o in pendentes}
        objetos_finais_por_pagina[numero_pagina] = [
            o for o in finais if id(o) not in ids_pendentes
        ] + consolidados
        todas_falhas.extend(falhas)

    return todas_falhas


def classificar_e_extrair(
    paginas: list[list[ObjetoGeometrico]],
    caminho_pdf: str | Path,
    recognition_predictor: RecognitionPredictor | None = None,
    backend: LlamaCppBackend | None = None,
) -> tuple[list[list[ObjetoGeometrico]], list[FalhaRegistrada]]:
    """Executa a Fase 2 inteira sobre o mapa geométrico da Fase 1.

    `paginas` é a saída de `fase1.orquestrador.mapear_geometria` — uma
    lista por página de `ObjetoGeometrico` já fundidos. `caminho_pdf`
    precisa apontar para o mesmo PDF: a Fase 2 reabre o documento para
    obter os traços vetoriais brutos (`page.get_drawings()`, exigidos por
    `classificar_pagina`) e para rasterizar páginas (OCR e descrição) —
    informação que não sobrevive no mapa da Fase 1.

    `recognition_predictor` e `backend` podem ser passados já carregados
    (mesmo padrão de `det_predictor` em `mapear_geometria`) — para
    reaproveitar entre documentos de um lote, ou para testes com objetos
    falsos. Se omitidos, são criados aqui.

    Devolve `(paginas_finais, falhas)`: `paginas_finais` no mesmo formato
    de entrada, com todo objeto terminando com `proveniencia` decidida
    (nunca `None` — ver "Regra dos defaults" no CLAUDE.md); `falhas` é o
    agregado de toda falha registrada no documento, para relatório de
    auditoria por lote sem precisar vasculhar cada objeto de novo (mesmo
    padrão já usado por `reconciliar_pagina`).
    """
    documento = fitz.open(caminho_pdf)
    try:
        roteados_por_pagina = _classificar_e_reconstruir_tabelas(paginas, documento)

        roteados_por_pagina, resultados_ocr, objetos_indisponiveis_por_pagina, falhas_ocr = (
            _executar_ocr(roteados_por_pagina, documento, recognition_predictor)
        )

        objetos_finais_por_pagina: list[list[ObjetoGeometrico]] = []
        todas_falhas: list[FalhaRegistrada] = list(falhas_ocr)
        for numero_pagina, (roteados, resultado_ocr) in enumerate(
            zip(roteados_por_pagina, resultados_ocr)
        ):
            finais, falhas = reconciliar_pagina(numero_pagina, roteados, resultado_ocr)
            finais.extend(objetos_indisponiveis_por_pagina[numero_pagina])
            objetos_finais_por_pagina.append(finais)
            todas_falhas.extend(falhas)

        falhas_descricao = _executar_descricao(objetos_finais_por_pagina, documento, backend)
        todas_falhas.extend(falhas_descricao)

        return objetos_finais_por_pagina, todas_falhas
    finally:
        documento.close()
