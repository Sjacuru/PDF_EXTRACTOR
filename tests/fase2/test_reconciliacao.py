"""Testes da reconciliação híbrida da Fase 2 (item 5).

Sem OCR real, sem PDF: `BlocoOCR` e `ObjetoGeometrico` são construídos à
mão. O que se testa é a lógica de casamento (sobreposição, não contenção
estrita), a regra de ouro "nativo antes de OCR" e os dois casos que a
motivaram — DAN-0006 (célula só de texto nativo) e o objeto grande demais
para caber numa célula (interação com DAN-0002).
"""

from __future__ import annotations

import pytest

from pdf_extractor.fase2.classificacao import ObjetoRoteado, Roteamento
from pdf_extractor.modelos import (
    BoundingBox,
    CelulaTabela,
    EstruturaTabela,
    ObjetoGeometrico,
    Origem,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)
from pdf_extractor.fase2.ocr import BlocoOCR, ResultadoOCRPagina
from pdf_extractor.fase2.reconciliacao import (
    COBERTURA_MINIMA_CELULA,
    _area_de_sobreposicao,
    _consolidar_absorvidos,
    _finalizar_sem_ferramenta,
    _fracao_contida,
    _normalizar_para_html,
    _orfaos_para_objetos,
    _preencher_tabela_com_texto_nativo,
    reconciliar_pagina,
)


def objeto(
    bbox: BoundingBox,
    tipo: TipoObjeto = TipoObjeto.VETOR_GRAFICO,
    origem: Origem = Origem.NATIVO,
    conteudo: str | None = None,
) -> ObjetoGeometrico:
    return ObjetoGeometrico(bbox=bbox, tipo_preliminar=tipo, origem=origem, conteudo=conteudo)


def bloco(bbox: BoundingBox, conteudo: str = "<p>texto</p>", rotulo: str = "Text", skipped: bool = False) -> BlocoOCR:
    return BlocoOCR(bbox=bbox, rotulo=rotulo, conteudo=None if skipped else conteudo, skipped=skipped)


def resultado_ocr(blocos: list[BlocoOCR], falhas: list = None) -> ResultadoOCRPagina:
    return ResultadoOCRPagina(blocos=tuple(blocos), falhas=tuple(falhas or []))


# --- geometria pura ----------------------------------------------------------


def test_area_de_sobreposicao_de_caixas_disjuntas_e_zero() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(20, 20, 30, 30)
    assert _area_de_sobreposicao(a, b) == 0.0


def test_fracao_contida_totalmente_dentro_e_um() -> None:
    pequena = BoundingBox(10, 10, 20, 20)
    grande = BoundingBox(0, 0, 100, 100)
    assert _fracao_contida(pequena, grande) == pytest.approx(1.0)


def test_fracao_contida_objeto_maior_que_alvo_e_pequena() -> None:
    """O caso que motiva COBERTURA_MINIMA_CELULA: um objeto bem maior que
    a célula tem fração de cobertura baixa, mesmo cruzando por cima dela."""
    largo = BoundingBox(0, 0, 1000, 10)
    celula_estreita = BoundingBox(400, 0, 450, 10)
    assert _fracao_contida(largo, celula_estreita) < 0.1


def test_normalizar_para_html_embrulha_texto_puro() -> None:
    assert _normalizar_para_html("olá mundo") == "<p>olá mundo</p>"


def test_normalizar_para_html_nao_reembrulha_ja_formatado() -> None:
    assert _normalizar_para_html("<h2>Título</h2>") == "<h2>Título</h2>"


# --- _consolidar_absorvidos ---------------------------------------------------


def test_glifos_sob_um_bloco_sao_unidos_e_consolidados() -> None:
    g1 = objeto(BoundingBox(10, 10, 15, 20))
    g2 = objeto(BoundingBox(16, 10, 20, 20))
    roteados = [ObjetoRoteado(g1, Roteamento.ABSORVIDO_OCR), ObjetoRoteado(g2, Roteamento.ABSORVIDO_OCR)]
    blocos = (bloco(BoundingBox(0, 0, 100, 30), conteudo="<p>ola</p>"),)

    consolidados, falhas = _consolidar_absorvidos(roteados, blocos, numero_pagina=1)

    assert len(consolidados) == 1
    c = consolidados[0]
    assert c.bbox == BoundingBox(10, 10, 20, 20)  # união exata dos glifos
    assert c.conteudo == "<p>ola</p>"
    assert c.proveniencia is Proveniencia.OCR
    assert c.glifos_absorvidos == 2
    assert c.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO
    assert falhas == []


def test_origem_nativo_vence_quando_algum_absorvido_e_nativo() -> None:
    nativo = objeto(BoundingBox(10, 10, 15, 20), origem=Origem.NATIVO)
    visual = objeto(BoundingBox(16, 10, 20, 20), origem=Origem.VISUAL)
    roteados = [ObjetoRoteado(nativo, Roteamento.ABSORVIDO_OCR), ObjetoRoteado(visual, Roteamento.ABSORVIDO_OCR)]
    blocos = (bloco(BoundingBox(0, 0, 100, 30)),)

    [c], _ = _consolidar_absorvidos(roteados, blocos, numero_pagina=1)

    assert c.origem is Origem.NATIVO


def test_bloco_sem_nenhum_absorvido_ainda_vira_objeto() -> None:
    """OCR achou texto que a Fase 1 não mapeou — por fidelidade, não descarta."""
    blocos = (bloco(BoundingBox(5, 5, 50, 15), conteudo="<p>surpresa</p>"),)

    consolidados, falhas = _consolidar_absorvidos([], blocos, numero_pagina=1)

    assert len(consolidados) == 1
    assert consolidados[0].bbox == BoundingBox(5, 5, 50, 15)
    assert consolidados[0].glifos_absorvidos == 0
    assert consolidados[0].origem is Origem.VISUAL
    assert falhas == []


def test_absorvido_sem_bloco_correspondente_vira_falha_vazio() -> None:
    orfao = objeto(BoundingBox(500, 500, 510, 510))
    roteados = [ObjetoRoteado(orfao, Roteamento.ABSORVIDO_OCR)]

    consolidados, falhas = _consolidar_absorvidos(roteados, (), numero_pagina=4)

    assert len(consolidados) == 1
    assert consolidados[0].conteudo is None
    assert consolidados[0].proveniencia is Proveniencia.OCR
    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO
    assert falha.pagina == 4


def test_bloco_pulado_ou_vazio_nao_consolida_nada() -> None:
    g = objeto(BoundingBox(10, 10, 15, 20))
    roteados = [ObjetoRoteado(g, Roteamento.ABSORVIDO_OCR)]
    blocos = (bloco(BoundingBox(0, 0, 100, 30), skipped=True),)

    consolidados, falhas = _consolidar_absorvidos(roteados, blocos, numero_pagina=1)

    assert len(consolidados) == 1
    assert consolidados[0].conteudo is None  # o glifo ficou orfao -> VAZIO
    assert len(falhas) == 1


def test_bloco_table_nao_absorve_objeto_que_cai_dentro_dele() -> None:
    """Regressão: achado real na página 47 do manual — um objeto ABSORVIDO_OCR
    cuja bbox caía dentro do bloco Table (que cobre a tabela inteira) herdava
    o HTML da tabela inteira como conteúdo consolidado. Bloco Table nunca é
    fonte de conteúdo na reconciliação (DAN-0006); o objeto deve ficar sem
    bloco correspondente (VAZIO), não com o HTML da tabela inteira."""
    g = objeto(BoundingBox(10, 10, 15, 20))
    roteados = [ObjetoRoteado(g, Roteamento.ABSORVIDO_OCR)]
    blocos = (bloco(BoundingBox(0, 0, 1000, 1000), conteudo="<table>...tabela inteira...</table>", rotulo="Table"),)

    consolidados, falhas = _consolidar_absorvidos(roteados, blocos, numero_pagina=1)

    assert len(consolidados) == 1
    assert consolidados[0].conteudo is None
    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO


# --- _preencher_tabela_com_texto_nativo --------------------------------------


def test_celula_recebe_conteudo_do_nativo_que_esta_dentro() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))
    nativo = objeto(BoundingBox(5, 5, 45, 15), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="dado da célula")

    resultado = _preencher_tabela_com_texto_nativo(estrutura, [nativo], set())

    assert resultado.celulas[0].conteudo == "<p>dado da célula</p>"


def test_celula_sem_nativo_por_baixo_fica_vazia() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))

    resultado = _preencher_tabela_com_texto_nativo(estrutura, [], set())

    assert resultado.celulas[0].conteudo is None


def test_multiplas_linhas_nativas_na_mesma_celula_sao_concatenadas_em_ordem() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 100, 100))
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))
    linha1 = objeto(BoundingBox(5, 5, 90, 15), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="primeira")
    linha2 = objeto(BoundingBox(5, 20, 90, 30), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="segunda")

    # ordem de entrada invertida de propósito -- o resultado deve reordenar por y0
    resultado = _preencher_tabela_com_texto_nativo(estrutura, [linha2, linha1], set())

    assert resultado.celulas[0].conteudo == "<p>primeira</p><p>segunda</p>"


def test_objeto_maior_que_qualquer_celula_nao_e_atribuido_a_nenhuma() -> None:
    """FIXA A INTERAÇÃO COM O DAN-0002: um cabeçalho fundido pela
    introspecção nativa (bloco só, largo demais) não deve ser injetado
    dentro de uma célula estreita que ele apenas cruza por cima."""
    celulas = tuple(
        CelulaTabela(linha=0, coluna=j, bbox=BoundingBox(j * 50, 0, (j + 1) * 50, 20))
        for j in range(7)
    )
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=7, celulas=celulas)
    cabecalho_fundido = objeto(
        BoundingBox(0, 0, 350, 20),
        tipo=TipoObjeto.TEXTO_CORRIDO,
        conteudo="Responsável Tarefas Janeiro Fevereiro Março Abril Maio",
    )

    resultado = _preencher_tabela_com_texto_nativo(estrutura, [cabecalho_fundido], set())

    assert all(c.conteudo is None for c in resultado.celulas)


def test_indices_consumidos_sao_registrados_para_nao_duplicar() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))
    nativo = objeto(BoundingBox(5, 5, 45, 15), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="x")

    consumidos: set[int] = set()
    _preencher_tabela_com_texto_nativo(estrutura, [nativo], consumidos)

    assert consumidos == {0}


# --- _orfaos_para_objetos -----------------------------------------------------


def test_bloco_do_ocr_em_regiao_orfa_vira_objeto_independente() -> None:
    orfaos = (BoundingBox(700, 0, 750, 50),)
    blocos = (bloco(BoundingBox(710, 10, 745, 30), conteudo="<p>D</p>"),)

    [obj] = _orfaos_para_objetos(orfaos, blocos)

    assert obj.conteudo == "<p>D</p>"
    assert obj.proveniencia is Proveniencia.OCR
    assert obj.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO


def test_regiao_orfa_sem_bloco_correspondente_nao_gera_objeto() -> None:
    orfaos = (BoundingBox(700, 0, 750, 50),)
    assert _orfaos_para_objetos(orfaos, ()) == []


def test_regiao_orfa_nao_herda_bloco_table_inteiro() -> None:
    """Regressão: achado real na página 47 — a fatia órfã do 'D' truncado de
    "Dezembro" (bbox ~16pt de largura) fica contida na bbox do bloco Table
    (a tabela inteira), então qualquer sobreposição trivial a "casava" com
    o HTML da tabela inteira. Sem bloco Table como candidato, a região órfã
    fica sem objeto — perda já aceita pelo DAN-0006, e bem melhor que
    conteúdo errado."""
    orfaos = (BoundingBox(700, 0, 750, 50),)
    blocos = (bloco(BoundingBox(0, 0, 1000, 1000), conteudo="<table>...tabela inteira...</table>", rotulo="Table"),)

    assert _orfaos_para_objetos(orfaos, blocos) == []


# --- _finalizar_sem_ferramenta -------------------------------------------------


def test_objeto_com_conteudo_nativo_vira_proveniencia_nativa() -> None:
    obj = objeto(BoundingBox(0, 0, 10, 10), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="texto")

    resultado = _finalizar_sem_ferramenta(obj)

    assert resultado.proveniencia is Proveniencia.NATIVA
    assert resultado.conteudo == "<p>texto</p>"


def test_objeto_sem_conteudo_vira_proveniencia_nenhuma() -> None:
    obj = objeto(BoundingBox(0, 0, 10, 10))  # decorativo, sem conteudo

    resultado = _finalizar_sem_ferramenta(obj)

    assert resultado.proveniencia is Proveniencia.NENHUMA


# --- reconciliar_pagina: integração -------------------------------------------


def test_reconciliar_pagina_combina_absorvido_tabela_e_sem_ferramenta() -> None:
    glifo = objeto(BoundingBox(10, 10, 15, 20))
    decorativo = objeto(BoundingBox(200, 200, 210, 210))
    texto_nativo = objeto(
        BoundingBox(300, 300, 400, 320), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="paragrafo nativo"
    )

    roteados = [
        ObjetoRoteado(glifo, Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(decorativo, Roteamento.NENHUMA),
        ObjetoRoteado(texto_nativo, Roteamento.NENHUMA),
    ]
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 100, 30), conteudo="<p>lido</p>")])

    finais, falhas = reconciliar_pagina(1, roteados, ocr)

    rotulos = {(f.tipo_preliminar, f.proveniencia) for f in finais}
    assert (TipoObjeto.TEXTO_CORRIDO, Proveniencia.OCR) in rotulos
    assert (TipoObjeto.VETOR_GRAFICO, Proveniencia.NENHUMA) in rotulos
    assert (TipoObjeto.TEXTO_CORRIDO, Proveniencia.NATIVA) in rotulos
    assert falhas == []


def test_reconciliar_pagina_com_tabela_sem_estrutura_nao_quebra() -> None:
    """reconstruir_tabela() pode devolver None (grade insuficiente); o
    orquestrador já teria registrado a falha, mas o objeto ainda aparece."""
    vetor = objeto(BoundingBox(0, 0, 100, 100))
    roteado = ObjetoRoteado(vetor, Roteamento.PARSER_TABELA)  # sem retas/estrutura

    finais, _ = reconciliar_pagina(1, [roteado], resultado_ocr([]))

    assert len(finais) == 1
    assert finais[0].proveniencia is Proveniencia.PARSER_TABELA
    assert finais[0].estrutura_tabela is None


def test_reconciliar_pagina_com_tabela_preenche_celulas_e_gera_orfaos() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    estrutura = EstruturaTabela(
        n_linhas=1, n_colunas=1, celulas=(celula,), orfaos=(BoundingBox(60, 0, 80, 20),)
    )
    vetor = objeto(BoundingBox(0, 0, 50, 20))
    vetor.estrutura_tabela = estrutura
    nativo = objeto(BoundingBox(5, 5, 45, 15), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="cabeçalho")

    roteados = [
        ObjetoRoteado(vetor, Roteamento.PARSER_TABELA),
        ObjetoRoteado(nativo, Roteamento.NENHUMA),
    ]
    ocr = resultado_ocr([bloco(BoundingBox(62, 2, 78, 18), conteudo="<p>orfao</p>")])

    finais, _ = reconciliar_pagina(1, roteados, ocr)

    tabela_final = next(f for f in finais if f.estrutura_tabela is not None)
    assert tabela_final.estrutura_tabela.celulas[0].conteudo == "<p>cabeçalho</p>"

    orfao_final = next(f for f in finais if f.rotulo_semantico == "Text" and f.conteudo == "<p>orfao</p>")
    assert orfao_final.estrutura_tabela is None  # objeto independente, nao celula

    # o nativo usado na celula nao aparece de novo como objeto solto
    assert nativo not in finais


def test_reconciliar_pagina_nao_toca_objetos_roteados_a_vlm() -> None:
    imagem = objeto(BoundingBox(0, 0, 100, 100), tipo=TipoObjeto.IMAGEM)
    roteado = ObjetoRoteado(imagem, Roteamento.DESCRICAO_VLM)

    finais, _ = reconciliar_pagina(1, [roteado], resultado_ocr([]))

    assert finais == [imagem]
    assert finais[0].proveniencia is None  # item 6 ainda vai decidir


def test_reconciliar_pagina_agrega_falhas_do_item_4() -> None:
    from pdf_extractor.modelos import FalhaRegistrada

    falha_loop = FalhaRegistrada(
        tipo=TipoFalha.LOOP, tentativas=2, pagina=1, bbox=BoundingBox(0, 0, 1, 1), mensagem="loop"
    )
    ocr = resultado_ocr([], falhas=[falha_loop])

    _, falhas = reconciliar_pagina(1, [], ocr)

    assert falha_loop in falhas


# --- texto nativo sob o bloco do OCR (reabertura do item 5) --------------------


def texto_nativo(bbox: BoundingBox, conteudo: str) -> ObjetoGeometrico:
    return objeto(bbox, tipo=TipoObjeto.TEXTO_CORRIDO, conteudo=conteudo)


def test_bloco_heading_sobre_texto_nativo_transfere_rotulo_e_nivel_sem_duplicar() -> None:
    """O bug que reabriu o item: um bloco do OCR sobre um parágrafo nativo
    virava um segundo objeto com o mesmo texto. Agora só o nativo fica —
    texto exato da Fase 1, rótulo e nível do bloco."""
    titulo = texto_nativo(BoundingBox(50, 100, 500, 130), "1. APRESENTAÇÃO")
    ocr = resultado_ocr(
        [bloco(BoundingBox(48, 98, 502, 132), conteudo="<h2>1. APRESENTAÇÃO</h2>", rotulo="SectionHeader")]
    )

    finais, falhas = reconciliar_pagina(1, [ObjetoRoteado(titulo, Roteamento.NENHUMA)], ocr)

    [final] = finais
    assert final is titulo
    assert final.proveniencia is Proveniencia.NATIVA
    assert final.rotulo_semantico == "SectionHeader"
    assert final.conteudo == "<h2>1. APRESENTAÇÃO</h2>"
    assert falhas == []


def test_bloco_paragrafo_sobre_nativo_transfere_so_o_rotulo() -> None:
    paragrafo = texto_nativo(BoundingBox(50, 100, 500, 130), "Texto do parágrafo.")
    ocr = resultado_ocr([bloco(BoundingBox(48, 98, 502, 132), conteudo="<p>Texto do parágrafo.</p>", rotulo="Text")])

    [final], _ = reconciliar_pagina(1, [ObjetoRoteado(paragrafo, Roteamento.NENHUMA)], ocr)

    assert final.rotulo_semantico == "Text"
    assert final.conteudo == "<p>Texto do parágrafo.</p>"


def test_bloco_listgroup_rotula_mas_nao_transfere_estrutura_de_lista() -> None:
    """A estrutura da lista está distribuída pelo HTML do bloco; reparti-la
    entre objetos nativos é o alinhamento que o DAN-0006 recusou."""
    item = texto_nativo(BoundingBox(50, 100, 500, 130), "primeiro item")
    ocr = resultado_ocr(
        [bloco(BoundingBox(48, 98, 502, 132), conteudo="<ul><li>primeiro item</li></ul>", rotulo="ListGroup")]
    )

    [final], _ = reconciliar_pagina(1, [ObjetoRoteado(item, Roteamento.NENHUMA)], ocr)

    assert final.rotulo_semantico == "ListGroup"
    assert final.conteudo == "<p>primeiro item</p>"


def test_bloco_de_titulo_que_invade_o_paragrafo_de_baixo_rotula_so_o_titulo() -> None:
    """A bbox do bloco é estimativa do VLM: o bloco do título toca o
    parágrafo seguinte, mas o texto do bloco só explica o título — o
    parágrafo não vira heading, e o bloco não vira objeto novo."""
    titulo = texto_nativo(BoundingBox(50, 100, 500, 112), "Título da seção")
    paragrafo = texto_nativo(BoundingBox(50, 116, 500, 200), "Texto do parágrafo nativo, logo abaixo do título.")
    invasor = bloco(BoundingBox(48, 96, 502, 124), conteudo="<h2>Título da seção</h2>", rotulo="SectionHeader")
    roteados = [ObjetoRoteado(titulo, Roteamento.NENHUMA), ObjetoRoteado(paragrafo, Roteamento.NENHUMA)]

    finais, _ = reconciliar_pagina(1, roteados, resultado_ocr([invasor]))

    assert finais == [titulo, paragrafo]
    assert titulo.conteudo == "<h2>Título da seção</h2>"
    assert paragrafo.rotulo_semantico is None
    assert paragrafo.conteudo == "<p>Texto do parágrafo nativo, logo abaixo do título.</p>"


def test_bbox_do_bloco_deslocada_nao_impede_o_rotulo_quando_o_texto_bate() -> None:
    """Regressão da validação contra o manual real (página 4): o bloco
    `SectionHeader` veio deslocado ~8 pt para cima, cobrindo só 54% da
    área do título de 12 pt de altura — fração de área recusava o rótulo.
    O critério é de texto: o bloco explica todas as palavras do nativo."""
    titulo = texto_nativo(BoundingBox(106, 56, 209, 68), "1. APRESENTAÇÃO")
    deslocado = bloco(BoundingBox(100, 48, 206, 63), conteudo="<h2>1. APRESENTAÇÃO</h2>", rotulo="SectionHeader")

    [final], _ = reconciliar_pagina(1, [ObjetoRoteado(titulo, Roteamento.NENHUMA)], resultado_ocr([deslocado]))

    assert final is titulo
    assert final.rotulo_semantico == "SectionHeader"
    assert final.conteudo == "<h2>1. APRESENTAÇÃO</h2>"


def test_bloco_que_le_so_parte_do_nativo_nao_o_rotula() -> None:
    """Título fundido ao parágrafo num bloco nativo só (DAN-0002): o bloco
    `SectionHeader` explica o título, não o parágrafo — sem rótulo, texto
    preservado como <p>."""
    fundido = texto_nativo(BoundingBox(50, 100, 500, 200), "Título da seção Texto do parágrafo que o PyMuPDF fundiu ao título.")
    cabecalho = bloco(BoundingBox(48, 98, 502, 114), conteudo="<h2>Título da seção</h2>", rotulo="SectionHeader")

    [final], _ = reconciliar_pagina(1, [ObjetoRoteado(fundido, Roteamento.NENHUMA)], resultado_ocr([cabecalho]))

    assert final.rotulo_semantico is None
    assert final.conteudo.startswith("<p>Título da seção")


def test_bloco_misto_sem_sobra_conta_o_glifo_no_nativo_e_nao_cria_objeto_de_ocr() -> None:
    """Marcador de lista desenhado como vetor dentro de um parágrafo nativo:
    o OCR lê "• Fiscalização do contrato", o nativo já diz "Fiscalização do
    contrato" — o bloco não acrescenta nada."""
    paragrafo = texto_nativo(BoundingBox(60, 100, 500, 130), "Fiscalização do contrato")
    marcador = objeto(BoundingBox(50, 110, 56, 120))  # vetor, roteado a OCR
    ocr = resultado_ocr([bloco(BoundingBox(48, 98, 502, 132), conteudo="<p>• Fiscalização do contrato</p>")])
    roteados = [ObjetoRoteado(marcador, Roteamento.ABSORVIDO_OCR), ObjetoRoteado(paragrafo, Roteamento.NENHUMA)]

    finais, falhas = reconciliar_pagina(1, roteados, ocr)

    [final] = finais
    assert final is paragrafo
    assert final.glifos_absorvidos == 1
    assert falhas == []


def test_bloco_misto_com_sobra_gera_objeto_de_ocr_so_com_a_sobra() -> None:
    """Imagem com texto segmentada junto com a legenda nativa: o objeto de
    OCR fica com o que o nativo não explica, na bbox exata da imagem."""
    legenda = texto_nativo(BoundingBox(50, 300, 500, 320), "Figura 3 – Fluxo de fiscalização")
    imagem = ObjetoGeometrico(
        bbox=BoundingBox(50, 100, 500, 290), tipo_preliminar=TipoObjeto.IMAGEM, origem=Origem.NATIVO, contem_texto=True
    )
    ocr = resultado_ocr(
        [
            bloco(
                BoundingBox(48, 98, 502, 322),
                conteudo="<p>ETAPAS DO FLUXO: planejar, executar, medir Figura 3 – Fluxo de fiscalização</p>",
            )
        ]
    )
    roteados = [ObjetoRoteado(imagem, Roteamento.ABSORVIDO_OCR), ObjetoRoteado(legenda, Roteamento.NENHUMA)]

    finais, _ = reconciliar_pagina(1, roteados, ocr)

    de_ocr = next(f for f in finais if f.proveniencia is Proveniencia.OCR)
    assert de_ocr.conteudo == "<p>ETAPAS DO FLUXO: planejar, executar, medir</p>"
    assert de_ocr.bbox == imagem.bbox
    assert de_ocr.glifos_absorvidos == 1
    assert legenda in finais
    assert legenda.conteudo == "<p>Figura 3 – Fluxo de fiscalização</p>"


def test_bloco_sobre_nativo_com_texto_a_mais_e_sem_absorvido_vira_objeto_so_com_a_sobra() -> None:
    """O antigo "fantasma" (bloco sem absorvido vira objeto com a bbox do
    bloco) continua existindo, restrito ao que o nativo não explica."""
    paragrafo = texto_nativo(BoundingBox(50, 100, 500, 130), "Texto nativo do parágrafo.")
    carimbado = bloco(BoundingBox(48, 98, 502, 160), conteudo="<p>Texto nativo do parágrafo. CONFIDENCIAL</p>")

    finais, _ = reconciliar_pagina(1, [ObjetoRoteado(paragrafo, Roteamento.NENHUMA)], resultado_ocr([carimbado]))

    de_ocr = next(f for f in finais if f.proveniencia is Proveniencia.OCR)
    assert de_ocr.conteudo == "<p>CONFIDENCIAL</p>"
    assert de_ocr.bbox == carimbado.bbox
    assert de_ocr.origem is Origem.VISUAL
    assert de_ocr.glifos_absorvidos == 0
    assert paragrafo in finais


def test_dois_blocos_sobre_o_mesmo_nativo_o_primeiro_na_ordem_do_ocr_rotula() -> None:
    titulo = texto_nativo(BoundingBox(50, 100, 500, 130), "Título")
    blocos = [
        bloco(BoundingBox(48, 98, 502, 132), conteudo="<h2>Título</h2>", rotulo="SectionHeader"),
        bloco(BoundingBox(48, 98, 502, 132), conteudo="<p>Título</p>", rotulo="Text"),
    ]

    [final], _ = reconciliar_pagina(1, [ObjetoRoteado(titulo, Roteamento.NENHUMA)], resultado_ocr(blocos))

    assert final.rotulo_semantico == "SectionHeader"
    assert final.conteudo == "<h2>Título</h2>"


def test_nativo_consumido_por_celula_nao_e_rotulado_e_bloco_sobre_ele_nao_vira_fantasma() -> None:
    """Célula não é heading; mas o texto da célula ainda explica o bloco do
    OCR que a cobre, então o bloco não vira objeto."""
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    vetor = objeto(BoundingBox(0, 0, 50, 20))
    vetor.estrutura_tabela = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))
    nativo = texto_nativo(BoundingBox(5, 5, 45, 15), "cabeçalho")
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 50, 20), conteudo="<p>cabeçalho</p>", rotulo="SectionHeader")])
    roteados = [ObjetoRoteado(vetor, Roteamento.PARSER_TABELA), ObjetoRoteado(nativo, Roteamento.NENHUMA)]

    finais, _ = reconciliar_pagina(1, roteados, ocr)

    [tabela] = finais
    assert tabela.estrutura_tabela.celulas[0].conteudo == "<p>cabeçalho</p>"
    assert nativo.rotulo_semantico is None
