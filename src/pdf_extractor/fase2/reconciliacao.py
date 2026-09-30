"""Reconciliação híbrida da Fase 2 (item 5): funde a saída do OCR (item 4)
e do parser de tabela (item 3) de volta no mapa geométrico da Fase 1.

Princípio único, aplicado a três tipos de "vaga" que precisam de conteúdo:
**preferir texto nativo já existente (exato, gratuito) e só usar o bloco do
OCR quando não houver nativo por baixo.**

1. Objeto roteado a `ABSORVIDO_OCR` (glifo vetorial, ou texto nativo/visual
   sem conteúdo): casa contra os blocos do OCR de página inteira. A bbox
   final é a união exata dos objetos da Fase 1 contidos no bloco — nunca a
   estimativa do VLM — porque é isso que a Fase 1 inteira existe para
   fornecer. Sem nenhum objeto da Fase 1 por baixo (texto que só o OCR
   viu), usa a bbox do próprio bloco: por fidelidade, não descarta.
2. Célula de tabela (objeto roteado a `PARSER_TABELA`): conteúdo só de
   texto nativo — nunca do bloco `Table` do OCR de página inteira. Ver
   DAN-0006 para o porquê (o bloco `Table` traz uma segmentação de
   linha/coluna própria do VLM, que pode discordar da grade geométrica
   exata do item 3, sobretudo em mescla — sem evidência no corpus de que
   vale a pena resolver esse alinhamento agora).
3. Região órfã de uma tabela (`EstruturaTabela.orfaos`, item 3): casa
   contra blocos do OCR; se achar, vira `ObjetoGeometrico` **independente**
   — não uma célula — mesmo padrão que a Fase 1 já usa para detecção
   visual sem sobreposição.

Um objeto nativo grande demais para caber numa única célula (mais comum do
que parece: DAN-0002 documenta que a introspecção nativa já funde texto
sobreposto num único bloco, e um cabeçalho de tabela inteiro — "Responsável
Tarefas Janeiro Fevereiro..." — pode sair como um bloco só, mais largo que
qualquer célula) não é forçado para dentro de célula nenhuma: fica de fora
da tabela, como objeto próprio. Ver `COBERTURA_MINIMA_CELULA`.
"""

from __future__ import annotations

import dataclasses

from pdf_extractor.fase1.geometria import uniao_bbox
from pdf_extractor.fase1.modelos import BoundingBox, ObjetoGeometrico, Origem, TipoObjeto
from pdf_extractor.fase2.classificacao import ObjetoRoteado, Roteamento
from pdf_extractor.fase2.modelos import CelulaTabela, EstruturaTabela, FalhaRegistrada, Proveniencia, TipoFalha
from pdf_extractor.fase2.ocr import BlocoOCR, ResultadoOCRPagina

# Fração da área do objeto nativo que precisa cair dentro de uma célula para
# contar como conteúdo dela. Critério deliberadamente sobre a área do
# OBJETO, não sobre a área da célula: um objeto largo demais (cabeçalho
# inteiro fundido pela introspecção nativa, DAN-0002) tem baixa cobertura
# em qualquer célula individual que cruze, então não "vence" célula nenhuma
# por acidente de ser grande — fica de fora, preservado como objeto próprio.
COBERTURA_MINIMA_CELULA = 0.6

# Rótulos de bloco do OCR de página inteira que nunca viram conteúdo de
# objeto na reconciliação — nem por absorção, nem por casamento de órfão.
# "Table" é o único hoje: DAN-0006 já decidiu que seu HTML é descartado
# (a grade geométrica do item 3 é a fonte de verdade), mas a bbox do bloco
# cobre a tabela inteira — qualquer objeto ou região órfã que caia dentro
# dela "casaria" por sobreposição trivial e herdaria o HTML da tabela
# inteira como conteúdo, em vez de ficar sem conteúdo (perda já aceita) ou
# do fragmento específico daquela região (não extraível do HTML sem
# resolver o alinhamento que o DAN-0006 já rejeitou). Achado empírico:
# validado contra a página 47 do manual — sem este filtro, o bloco Table
# aparecia duplicado como conteúdo de um objeto ABSORVIDO_OCR e, de novo,
# como conteúdo da região órfã do 'D' truncado de "Dezembro".
ROTULOS_IGNORADOS_NA_RECONCILIACAO = {"Table"}


def _area(bbox: BoundingBox) -> float:
    return max(0.0, bbox.x1 - bbox.x0) * max(0.0, bbox.y1 - bbox.y0)


def _area_de_sobreposicao(a: BoundingBox, b: BoundingBox) -> float:
    x0, y0 = max(a.x0, b.x0), max(a.y0, b.y0)
    x1, y1 = min(a.x1, b.x1), min(a.y1, b.y1)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0)


def _sobrepoe(a: BoundingBox, b: BoundingBox) -> bool:
    return _area_de_sobreposicao(a, b) > 0.0


def _fracao_contida(objeto: BoundingBox, alvo: BoundingBox) -> float:
    """Fração da área de `objeto` que cai dentro de `alvo`."""
    area_objeto = _area(objeto)
    if area_objeto <= 0.0:
        return 0.0
    return _area_de_sobreposicao(objeto, alvo) / area_objeto


def _normalizar_para_html(texto: str) -> str:
    """Embrulha texto nativo puro em `<p>`, se ainda não for HTML.

    Decisão do contrato de saída (item 1): `conteudo` é sempre HTML — texto
    nativo da Fase 1 (que sai como string pura de `introspeccao_nativa.py`)
    precisa ser normalizado aqui, na Fase 2, sem reabrir a Fase 1.
    """
    texto = texto.strip()
    return texto if texto.startswith("<") else f"<p>{texto}</p>"


def _consolidar_absorvidos(
    absorvidos: list[ObjetoRoteado],
    blocos: tuple[BlocoOCR, ...],
    numero_pagina: int,
) -> tuple[list[ObjetoGeometrico], list[FalhaRegistrada]]:
    """Casa objetos roteados a ABSORVIDO_OCR contra os blocos do OCR.

    Casamento por sobreposição (não contenção estrita): um glifo cuja bbox
    escape por uma fração de ponto da bbox estimada pelo bloco ainda deve
    contar como coberto — contenção estrita arriscaria falsos "vazio" só
    por imprecisão de borda.

    Um objeto pode, em tese, se sobrepor a mais de um bloco (glifo bem na
    fronteira entre dois blocos do VLM); fica com o primeiro bloco que o
    reivindicar, na ordem de leitura devolvida pelo OCR — comportamento
    determinístico, sem heurística de "melhor" bloco, porque não há
    evidência no corpus de que isso ocorre na prática.
    """
    pendentes = list(absorvidos)
    resultado: list[ObjetoGeometrico] = []
    falhas: list[FalhaRegistrada] = []

    for bloco in blocos:
        if bloco.skipped or not bloco.conteudo or bloco.rotulo in ROTULOS_IGNORADOS_NA_RECONCILIACAO:
            continue

        contidos = [r for r in pendentes if _sobrepoe(r.objeto.bbox, bloco.bbox)]
        for r in contidos:
            pendentes.remove(r)

        if contidos:
            bbox_final = uniao_bbox([r.objeto.bbox for r in contidos])
            origem_final = (
                Origem.NATIVO
                if any(r.objeto.origem is Origem.NATIVO for r in contidos)
                else Origem.VISUAL
            )
        else:
            # OCR achou texto que nem a introspecção nativa nem a detecção
            # visual da Fase 1 mapearam. Por fidelidade, ainda vira objeto —
            # único caso em que a geometria vem da estimativa do bloco, não
            # de um objeto da Fase 1.
            bbox_final = bloco.bbox
            origem_final = Origem.VISUAL

        resultado.append(
            ObjetoGeometrico(
                bbox=bbox_final,
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=origem_final,
                conteudo=bloco.conteudo,
                proveniencia=Proveniencia.OCR,
                rotulo_semantico=bloco.rotulo,
                glifos_absorvidos=len(contidos),
            )
        )

    for r in pendentes:
        falha = FalhaRegistrada(
            tipo=TipoFalha.VAZIO,
            tentativas=1,
            pagina=numero_pagina,
            bbox=r.objeto.bbox,
            mensagem=(
                "roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de "
                "página inteira cobriu esta região"
            ),
        )
        falhas.append(falha)
        resultado.append(
            ObjetoGeometrico(
                bbox=r.objeto.bbox,
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=r.objeto.origem,
                proveniencia=Proveniencia.OCR,
                falhas=[falha],
            )
        )

    return resultado, falhas


def _candidatos_nativos_para_celula(
    roteados: list[ObjetoRoteado],
) -> list[ObjetoGeometrico]:
    """Objetos com texto nativo já extraído, disponíveis para preencher
    célula de tabela — só os roteados a NENHUMA (os únicos que chegam à
    reconciliação já com conteúdo nativo pronto, sem passar por ferramenta
    nenhuma)."""
    return [
        r.objeto
        for r in roteados
        if r.roteamento is Roteamento.NENHUMA
        and r.objeto.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO
        and r.objeto.conteudo
    ]


def _preencher_tabela_com_texto_nativo(
    estrutura: EstruturaTabela,
    candidatos: list[ObjetoGeometrico],
    ja_consumidos: set[int],
) -> EstruturaTabela:
    """Devolve uma nova `EstruturaTabela` com o conteúdo das células
    preenchido a partir de `candidatos` (ver DAN-0006: nunca do OCR).

    `ja_consumidos` é compartilhado entre todas as tabelas da página — os
    índices que este preenchimento usa são adicionados a ele, para que o
    mesmo texto nativo não seja atribuído a duas tabelas nem apareça de
    novo como objeto solto no final da reconciliação.
    """
    novas_celulas: list[CelulaTabela] = []

    for celula in estrutura.celulas:
        pertencentes = [
            (i, candidato)
            for i, candidato in enumerate(candidatos)
            if i not in ja_consumidos
            and _fracao_contida(candidato.bbox, celula.bbox) >= COBERTURA_MINIMA_CELULA
        ]
        pertencentes.sort(key=lambda item: (item[1].bbox.y0, item[1].bbox.x0))

        if not pertencentes:
            novas_celulas.append(celula)
            continue

        for indice, _ in pertencentes:
            ja_consumidos.add(indice)

        html = "".join(_normalizar_para_html(c.conteudo) for _, c in pertencentes)
        novas_celulas.append(dataclasses.replace(celula, conteudo=html))

    return EstruturaTabela(
        n_linhas=estrutura.n_linhas,
        n_colunas=estrutura.n_colunas,
        celulas=tuple(novas_celulas),
        orfaos=estrutura.orfaos,
    )


def _orfaos_para_objetos(
    orfaos: tuple[BoundingBox, ...], blocos: tuple[BlocoOCR, ...]
) -> list[ObjetoGeometrico]:
    """Blocos do OCR que caem em região órfã de uma tabela viram objetos
    independentes — nunca célula (ver docstring do módulo, vaga 3)."""
    objetos: list[ObjetoGeometrico] = []
    for orfao in orfaos:
        for bloco in blocos:
            if bloco.skipped or not bloco.conteudo or bloco.rotulo in ROTULOS_IGNORADOS_NA_RECONCILIACAO:
                continue
            if not _sobrepoe(bloco.bbox, orfao):
                continue
            objetos.append(
                ObjetoGeometrico(
                    bbox=bloco.bbox,
                    tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                    origem=Origem.VISUAL,
                    conteudo=bloco.conteudo,
                    proveniencia=Proveniencia.OCR,
                    rotulo_semantico=bloco.rotulo,
                )
            )
    return objetos


def _finalizar_sem_ferramenta(objeto: ObjetoGeometrico) -> ObjetoGeometrico:
    """Fecha a proveniência de um objeto roteado a NENHUMA.

    Duas leituras bem distintas escondidas atrás do mesmo `Roteamento.NENHUMA`
    (que só diz "nenhuma ferramenta processa isto"): o objeto já tem
    conteúdo nativo (`Proveniencia.NATIVA` — texto que a Fase 1 já extraiu
    de graça) ou nunca teve conteúdo algum (`Proveniencia.NENHUMA` — vetor
    decorativo, por exemplo). Não confundir os dois enums de mesmo nome:
    este é `Proveniencia` (o que produziu o *conteúdo*), não `Roteamento`
    (qual ferramenta processa).
    """
    if objeto.conteudo:
        objeto.conteudo = _normalizar_para_html(objeto.conteudo)
        objeto.proveniencia = Proveniencia.NATIVA
    else:
        objeto.proveniencia = Proveniencia.NENHUMA
    return objeto


def reconciliar_pagina(
    numero_pagina: int,
    roteados: list[ObjetoRoteado],
    resultado_ocr: ResultadoOCRPagina,
) -> tuple[list[ObjetoGeometrico], list[FalhaRegistrada]]:
    """Funde items 2 (classificação), 3 (tabela) e 4 (OCR) num único mapa
    final de objetos para a página.

    Espera que qualquer `ObjetoRoteado` com `roteamento is PARSER_TABELA` já
    tenha `objeto.estrutura_tabela` preenchido pelo orquestrador (item 7) —
    `reconstruir_tabela()` é geometria pura, não depende do OCR, então roda
    antes desta função ser chamada. `estrutura_tabela is None` nesse
    roteamento significa que a reconstrução falhou (grade insuficiente); o
    orquestrador já deve ter registrado essa falha separadamente.

    Objetos roteados a `DESCRICAO_VLM` atravessam sem alteração — é
    trabalho do item 6, que ainda não rodou quando esta função é chamada.

    Devolve `(objetos_finais_da_pagina, falhas_novas)` — falhas separadas
    para o chamador poder agregar num relatório de auditoria por documento,
    sem precisar vasculhar `falhas` de cada objeto de novo.
    """
    absorvidos = [r for r in roteados if r.roteamento is Roteamento.ABSORVIDO_OCR]
    tabelas = [r for r in roteados if r.roteamento is Roteamento.PARSER_TABELA]
    vlm_pendentes = [r for r in roteados if r.roteamento is Roteamento.DESCRICAO_VLM]
    sem_ferramenta = [r for r in roteados if r.roteamento is Roteamento.NENHUMA]

    resultado: list[ObjetoGeometrico] = []
    todas_falhas: list[FalhaRegistrada] = []

    consolidados, falhas_absorvidos = _consolidar_absorvidos(
        absorvidos, resultado_ocr.blocos, numero_pagina
    )
    resultado.extend(consolidados)
    todas_falhas.extend(falhas_absorvidos)
    todas_falhas.extend(resultado_ocr.falhas)

    candidatos_nativos = _candidatos_nativos_para_celula(roteados)
    consumidos_por_tabela: set[int] = set()

    for roteado in tabelas:
        estrutura = roteado.objeto.estrutura_tabela
        if estrutura is None:
            # Reconstrução falhou no item 3; falha já registrada pelo
            # orquestrador. O objeto ainda aparece — sem estrutura, mas
            # com a proveniência que foi de fato tentada.
            roteado.objeto.proveniencia = Proveniencia.PARSER_TABELA
            resultado.append(roteado.objeto)
            continue

        estrutura_preenchida = _preencher_tabela_com_texto_nativo(
            estrutura, candidatos_nativos, consumidos_por_tabela
        )
        roteado.objeto.estrutura_tabela = estrutura_preenchida
        roteado.objeto.proveniencia = Proveniencia.PARSER_TABELA
        resultado.append(roteado.objeto)

        resultado.extend(_orfaos_para_objetos(estrutura.orfaos, resultado_ocr.blocos))

    ids_consumidos_por_tabela = {id(candidatos_nativos[i]) for i in consumidos_por_tabela}
    for r in sem_ferramenta:
        if id(r.objeto) in ids_consumidos_por_tabela:
            # Conteúdo já apareceu dentro de uma célula — não duplica como
            # objeto solto também.
            continue
        resultado.append(_finalizar_sem_ferramenta(r.objeto))

    for r in vlm_pendentes:
        resultado.append(r.objeto)  # intocado; item 6 finaliza

    return resultado, todas_falhas
