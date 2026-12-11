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

Um documento por processo quando a passada de descrição roda: ela para o
servidor de OCR e troca o ambiente do Surya para o modelo do VLM, e o OCR de
um documento seguinte no mesmo processo é recusado com `RuntimeError`
(`ocr.configurar_ambiente_ocr`; decisão do usuário, 2026-12-08, achado da
revisão do item 11 da Fase 3). Voltar ao OCR no mesmo processo é pendência
da camada de lote.
"""

from __future__ import annotations

from pathlib import Path

import fitz
from PIL import Image
from surya.inference.backends.llamacpp import LlamaCppBackend
from surya.inference.backends.spawn import SpawnError
from surya.recognition import RecognitionPredictor

from pdf_extractor.fase2.classificacao import ObjetoRoteado, Roteamento, classificar_pagina
from pdf_extractor.fase2.descricao import DPI_DESCRICAO, descrever_pagina
from pdf_extractor.modelos import (
    BoundingBox,
    FalhaRegistrada,
    ObjetoGeometrico,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)
from pdf_extractor.fase2.ocr import (
    DPI_OCR,
    ResultadoOCRPagina,
    configurar_ambiente_ocr,
    ocr_pagina,
    verificar_ambiente_do_ocr,
)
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
    padrão já usado no ramo `NENHUMA` de `reconciliacao.py`. O servidor não
    subiu, então nenhuma geração foi pedida: `tentativas=None` (frente E,
    2026-11-13; até ali gravava 1)."""
    falha = FalhaRegistrada(
        tipo=TipoFalha.SERVIDOR_INDISPONIVEL,
        tentativas=None,
        pagina=numero_pagina,
        bbox=objeto.bbox,
        mensagem=f"servidor de {proveniencia.value} inacessível",
    )
    objeto.proveniencia = proveniencia
    objeto.falhas = [falha]
    return falha


MENSAGEM_GRADE_NAO_RECONSTRUIVEL = "grade de tabela não reconstruível a partir dos traços vetoriais"


def reconstruir_ou_registrar_falha(roteado: ObjetoRoteado, numero_pagina: int) -> FalhaRegistrada | None:
    """Reconstrói a grade de um objeto roteado a tabela; quando ela não sai,
    registra a falha no próprio objeto em vez de deixá-lo sem estrutura e
    sem aviso (frente C da reabertura da Fase 2, 2026-11-30).

    Com grade: grava `estrutura_tabela` no objeto e devolve `None` — a
    proveniência fica para a reconciliação, que preenche as células.
    Sem grade (`reconstruir_tabela` devolve `None`: menos de duas fronteiras
    numa direção — nenhum traço, ou fronteiras colapsadas numa só): grava
    no objeto a proveniência `PARSER_TABELA`, que é a ferramenta que de
    fato rodou, e uma `FalhaRegistrada(ERRO_FERRAMENTA)` com a bbox do
    objeto, e a devolve. A falha entra na lista do documento pela
    reconciliação, que lista toda falha que os objetos devolvidos trazem.
    `tentativas=1`: o parser é geometria determinística e roda uma vez
    (anatomia da frente E). Muta o objeto em vista, mesmo padrão de
    `_falha_servidor_indisponivel`; chamada duas vezes no mesmo objeto,
    troca a falha — nenhum chamador faz isso.

    Num documento com texto nativo, o texto da região não vai para célula
    nenhuma (não há célula) e sai como parágrafo depois do marcador: só a
    estrutura se perdeu, e o marcador diz "conteúdo não extraído" ao lado
    de texto que está lá. Aceito porque o caso só ocorre hoje com mapa
    montado à mão (achado da revisão da frente C).

    Por que existe: antes, o objeto chegava à Fase 3 sem estrutura, sem
    conteúdo e sem falha — não é nó de leitura (`fase3.ordem_leitura.
    e_no_de_leitura`) e sumia do Markdown em silêncio, ao contrário do que
    as docstrings de `tabela.py` e `reconciliacao.py` afirmavam (DAN-0006,
    achado vizinho 2; decisão do usuário em 2026-10-30). Pela rota normal o
    caso não acontece: `forma_grade` e `reconstruir_tabela` usam o mesmo
    `_calcular_grade` sobre os mesmos traços, e grade aceita tem ao menos
    três fronteiras em cada direção, isto é, ao menos 2×2 — nenhuma das 38
    tabelas do corpus sai sem estrutura, medidas com a Fase 1 sem modelo e
    com a de produção (2026-11-30), e a revisão adversarial não achou, em
    150 mil conjuntos de traços aleatórios e 60 mil grades perturbadas,
    grade aceita que não se reconstruísse. Alcançável
    pela rota `TipoObjeto.TABELA_NATIVA`, que a classificação manda ao
    parser sem checar grade e que a Fase 1 nunca emite, mas que
    `classificar_e_extrair` aceita num mapa montado à mão; e por qualquer
    mudança futura que separe as duas contas (DAN-0004, tabela sem bordas).

    Pública porque os scripts de validação que montam a Fase 2 sem o
    orquestrador também a usam: a reconciliação recusa tabela sem estrutura
    e sem falha (`ValueError`), e chamar `reconstruir_tabela` direto voltaria
    a abrir o buraco.
    """
    if roteado.roteamento is not Roteamento.PARSER_TABELA:
        raise ValueError(f"objeto não roteado a tabela (roteamento {roteado.roteamento.name})")
    objeto = roteado.objeto
    objeto.estrutura_tabela = reconstruir_tabela(roteado.retas, objeto.bbox)
    if objeto.estrutura_tabela is not None:
        return None
    falha = FalhaRegistrada(
        tipo=TipoFalha.ERRO_FERRAMENTA,
        tentativas=1,
        pagina=numero_pagina,
        bbox=objeto.bbox,
        mensagem=MENSAGEM_GRADE_NAO_RECONSTRUIVEL,
    )
    objeto.proveniencia = Proveniencia.PARSER_TABELA
    objeto.falhas = [falha]
    return falha


def _classificar_e_reconstruir_tabelas(
    paginas: list[list[ObjetoGeometrico]], documento: fitz.Document
) -> list[list[ObjetoRoteado]]:
    roteados_por_pagina = []
    for numero_pagina, (objetos, pagina) in enumerate(zip(paginas, documento)):
        caixas_vetoriais = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
        roteados = classificar_pagina(objetos, caixas_vetoriais)
        for roteado in roteados:
            if roteado.roteamento is Roteamento.PARSER_TABELA:
                reconstruir_ou_registrar_falha(roteado, numero_pagina)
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
    testes com um objeto falso. Se omitido, um `RecognitionPredictor` real é
    criado aqui. Reaproveitá-lo num segundo documento do mesmo processo só
    funciona se o primeiro não passou pela descrição de imagem; se passou,
    `configurar_ambiente_ocr` recusa (ver a docstring do módulo).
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

        resultados_ocr.append(ResultadoOCRPagina(blocos=()))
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
    (mesmo padrão de `det_predictor` em `mapear_geometria`) — para testes
    com objetos falsos. Se omitidos, são criados aqui. Um documento por
    processo quando a passada de descrição roda: o OCR de um segundo
    documento é recusado com `RuntimeError` (ver a docstring do módulo).

    Devolve `(paginas_finais, falhas)`: `paginas_finais` no mesmo formato
    de entrada, com todo objeto terminando com `proveniencia` decidida
    (nunca `None` — ver `docs/fases/fase2.md` > "Regra dos defaults"); `falhas` é o
    agregado de toda falha registrada no documento, para relatório de
    auditoria por lote sem precisar vasculhar cada objeto de novo (mesmo
    padrão já usado por `reconciliar_pagina`).
    """
    # Antes de tocar nos objetos: a classificação grava a estrutura das
    # tabelas neles, e o OCR recusaria só depois (revisão das decisões de
    # 2026-12-08).
    verificar_ambiente_do_ocr()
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
