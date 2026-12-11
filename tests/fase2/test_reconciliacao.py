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
    ConflitoRegistrado,
    EstruturaTabela,
    FalhaRegistrada,
    LinhaNativa,
    ObjetoGeometrico,
    Origem,
    PalavraNativa,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)
from pdf_extractor.fase2.ocr import BlocoOCR, ResultadoOCRPagina
from pdf_extractor.fase2.orquestrador import reconstruir_ou_registrar_falha
from pdf_extractor.fase2.reconciliacao import (
    _area_de_sobreposicao,
    _consolidar_absorvidos,
    _corresponde,
    _destino_dos_blocos_table,
    _DestinoDosBlocosDeTabela,
    _e_bloco_de_tabela,
    _escapar_texto_nativo,
    _estrutura_preenchida,
    _finalizar_sem_ferramenta,
    _normalizar_para_html,
    _repartir_texto_nativo,
    reconciliar_pagina,
)


def objeto(
    bbox: BoundingBox,
    tipo: TipoObjeto = TipoObjeto.VETOR_GRAFICO,
    origem: Origem = Origem.NATIVO,
    conteudo: str | None = None,
) -> ObjetoGeometrico:
    return ObjetoGeometrico(bbox=bbox, tipo_preliminar=tipo, origem=origem, conteudo=conteudo)


def bloco(
    bbox: BoundingBox,
    conteudo: str | None = "<p>texto</p>",
    rotulo: str = "Text",
    skipped: bool = False,
    falha: FalhaRegistrada | None = None,
) -> BlocoOCR:
    return BlocoOCR(
        bbox=bbox,
        rotulo=rotulo,
        conteudo=None if skipped or falha is not None else conteudo,
        skipped=skipped,
        falha=falha,
    )


def resultado_ocr(blocos: list[BlocoOCR], falha_da_pagina: FalhaRegistrada | None = None) -> ResultadoOCRPagina:
    return ResultadoOCRPagina(blocos=tuple(blocos), falha_da_pagina=falha_da_pagina)


def falha_de_bloco(bbox: BoundingBox, tipo: TipoFalha = TipoFalha.ERRO_FERRAMENTA, rotulo: str = "Text") -> FalhaRegistrada:
    """A falha que `ocr_pagina` grava num bloco (frente A4): erro, com as
    quatro gerações do pedido do bloco, ou loop, sem número."""
    if tipo is TipoFalha.ERRO_FERRAMENTA:
        return FalhaRegistrada(tipo, 4, 1, bbox, f"bloco '{rotulo}' retornou com error=True")
    return FalhaRegistrada(tipo, None, 1, bbox, f"HTML do bloco '{rotulo}' em loop de repetição")


MENSAGEM_NENHUM_BLOCO = (
    "roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região"
)


# --- geometria pura ----------------------------------------------------------


def test_area_de_sobreposicao_de_caixas_disjuntas_e_zero() -> None:
    a = BoundingBox(0, 0, 10, 10)
    b = BoundingBox(20, 20, 30, 30)
    assert _area_de_sobreposicao(a, b) == 0.0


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
    """Numa página com bloco do OCR em outro lugar: sem bloco nenhum, a
    página inteira é que não foi lida (ver os testes de página sem bloco)."""
    orfao = objeto(BoundingBox(500, 500, 510, 510))
    roteados = [ObjetoRoteado(orfao, Roteamento.ABSORVIDO_OCR)]
    em_outro_lugar = bloco(BoundingBox(0, 0, 50, 20), conteudo="<p>outra região</p>")

    consolidados, falhas = _consolidar_absorvidos(roteados, (em_outro_lugar,), numero_pagina=4)

    [sem_leitura] = [c for c in consolidados if c.conteudo is None]
    assert sem_leitura.bbox == orfao.bbox
    assert sem_leitura.proveniencia is Proveniencia.OCR
    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO
    assert falha.pagina == 4
    assert falha.tentativas is None  # nenhuma geração pedida para este objeto (frente E)
    assert falha.mensagem == MENSAGEM_NENHUM_BLOCO


@pytest.mark.parametrize(
    ("blocos", "mensagem"),
    [
        pytest.param(
            [bloco(BoundingBox(0, 0, 100, 30), rotulo="Picture", skipped=True)],
            "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('Picture')",
            id="pulado",
        ),
        pytest.param(
            [bloco(BoundingBox(0, 0, 100, 30), conteudo=None)],
            "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco do OCR que voltou sem texto ('Text')",
            id="vazio-sem-falha",
        ),
        pytest.param(
            # `Table` que voltou vazio não foi descartado por nós: voltou vazio
            # (mutante sobrevivente da revisão da frente A4).
            [bloco(BoundingBox(0, 0, 100, 30), conteudo=None, rotulo="Table")],
            "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco do OCR que voltou sem texto ('Table')",
            id="table-vazio",
        ),
        pytest.param(
            # O cabeçalho do Diário Oficial no OCR real: só `<img/>`, nenhuma
            # palavra (decisão do usuário, 2026-12-08). Antes virava um objeto
            # de OCR que a Fase 3 escrevia `![]()`.
            [bloco(BoundingBox(0, 0, 100, 30), conteudo="<img/>", rotulo="PageHeader")],
            "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco do OCR que voltou sem texto ('PageHeader')",
            id="so-img",
        ),
        pytest.param(
            [bloco(BoundingBox(0, 0, 100, 30), conteudo="<p>* * *</p>")],
            "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco do OCR que voltou sem texto ('Text')",
            id="so-pontuacao",
        ),
        pytest.param(
            [
                bloco(BoundingBox(0, 0, 100, 30), rotulo="Diagram", skipped=True),
                bloco(BoundingBox(0, 0, 100, 30), rotulo="Picture", skipped=True),
                bloco(BoundingBox(0, 0, 1000, 1000), conteudo="<table>…</table>", rotulo="Table"),
            ],
            "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('Diagram', 'Picture') "
            "e por bloco 'Table' do OCR, descartado na reconciliação (DAN-0006)",
            id="pulados-e-table",
        ),
    ],
)
def test_bloco_pulado_ou_vazio_nao_consolida_nada(blocos, mensagem) -> None:
    """O glifo fica sem leitura e vira `VAZIO`, com a mensagem pelo que o
    cobre (frente A4) — até então todos diziam "nenhum bloco cobriu", e no
    corpus real 30 dos 66 estavam sob `Picture`/`Diagram` e 21 sob `Table`.
    O `Table` com conteúdo aqui é o que a página descartou (sobre uma grade
    com texto nativo; frente A1): passado como descartado."""
    g = objeto(BoundingBox(10, 10, 15, 20))
    roteados = [ObjetoRoteado(g, Roteamento.ABSORVIDO_OCR)]
    descartados = {id(b) for b in blocos if b.rotulo == "Table" and b.conteudo}

    consolidados, falhas = _consolidar_absorvidos(
        roteados, tuple(blocos), numero_pagina=1, descartados=descartados
    )

    assert len(consolidados) == 1
    assert consolidados[0].conteudo is None  # o glifo ficou orfao -> VAZIO
    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO
    assert falha.mensagem == mensagem


# --- bloco Table do OCR (frente A1) ---------------------------------------------

MENSAGEM_TABLE_DESCARTADO = (
    "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco 'Table' do OCR, "
    "descartado na reconciliação (DAN-0006)"
)  # frase aprovada pelo usuário em 2026-11-16

TABELA_DO_OCR = "<table><tr><td>Programa</td><td>Valor</td></tr><tr><td>10.3001</td><td>666.132,25</td></tr></table>"


def tabela_roteada(estrutura: EstruturaTabela) -> ObjetoRoteado:
    """Objeto de tabela com a grade já reconstruída, como o orquestrador o
    entrega à reconciliação; a caixa do objeto é a das células."""
    caixas = [c.bbox for c in estrutura.celulas]
    vetor = objeto(BoundingBox(min(c.x0 for c in caixas), min(c.y0 for c in caixas),
                               max(c.x1 for c in caixas), max(c.y1 for c in caixas)))
    vetor.estrutura_tabela = estrutura
    return ObjetoRoteado(vetor, Roteamento.PARSER_TABELA)


def nativo(bbox: BoundingBox, texto: str) -> ObjetoRoteado:
    return ObjetoRoteado(objeto(bbox, tipo=TipoObjeto.TEXTO_CORRIDO, conteudo=texto), Roteamento.NENHUMA)


def glifo(bbox: BoundingBox) -> ObjetoRoteado:
    return ObjetoRoteado(objeto(bbox), Roteamento.ABSORVIDO_OCR)


def com_tabela_do_ocr(finais: list[ObjetoGeometrico]) -> list[ObjetoGeometrico]:
    return [o for o in finais if o.proveniencia is Proveniencia.OCR and o.conteudo and "<table" in o.conteudo]


def test_table_sobre_grade_com_texto_nativo_e_descartado_e_a_sobra_sai() -> None:
    """DAN-0006: a grade com texto nativo é a leitura exata, e o bloco é
    descartado. Regressão do achado real da p.47 do manual (validação do
    item 5 da Fase 2): a caixa do bloco `Table` cobre a tabela inteira, e o
    absorvido que caísse dentro herdava o HTML dela. O que só o bloco leu
    — a sobra contra o texto nativo — sai como texto de OCR, num `<p>`,
    e reivindica o absorvido; nunca o `<table>` inteiro (decisão do
    usuário em 2026-12-07: ruído visível no lugar da perda silenciosa)."""
    tabela = tabela_roteada(grade([0, 100, 200], [0, 20, 40]))
    item = nativo(BoundingBox(5, 5, 40, 15), "Item")
    dentro = glifo(BoundingBox(110, 25, 115, 35))
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 200, 40), conteudo=TABELA_DO_OCR, rotulo="Table")])

    finais, falhas = reconciliar_pagina(1, [tabela, item, dentro], ocr)

    assert tabela.objeto in finais
    assert tabela.objeto.estrutura_tabela.celulas[0].conteudo == "<p>Item</p>"
    assert com_tabela_do_ocr(finais) == []
    [sobra] = [o for o in finais if o.proveniencia is Proveniencia.OCR]
    assert sobra.conteudo == "<p>Programa Valor 10.3001 666.132,25</p>"
    assert (sobra.bbox, sobra.glifos_absorvidos, sobra.rotulo_semantico) == (dentro.objeto.bbox, 1, "Table")
    assert falhas == []


def test_table_sem_grade_vira_conteudo_e_le_o_grupo_vetorial() -> None:
    """O caso do organograma e do sumário da p.2 do Diário Oficial: a Fase
    1 funde as letras de cada quadro num grupo vetorial que não forma
    grade; o bloco `Table` era descartado e o quadro sumia sem falha. Aqui
    o `Table` é o único bloco. Na página real, o `SectionHeader` acima de
    cada quadro vem antes na ordem do OCR e toca o grupo (0,3% e 0,4%):
    fica com ele, e o `<table>` sai com a caixa estimada pelo VLM e zero
    glifos (DAN-0003)."""
    letras = glifo(BoundingBox(22, 141, 564, 535))
    ocr = resultado_ocr([bloco(BoundingBox(20, 148, 569, 535), conteudo=TABELA_DO_OCR, rotulo="Table")])

    finais, falhas = reconciliar_pagina(1, [letras], ocr)

    [quadro] = finais
    assert quadro.conteudo == TABELA_DO_OCR
    assert quadro.rotulo_semantico == "Table"
    assert quadro.proveniencia is Proveniencia.OCR
    assert quadro.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO
    assert quadro.bbox == letras.objeto.bbox
    assert quadro.glifos_absorvidos == 1
    assert falhas == []


def test_table_sobre_grade_sem_texto_substitui_a_grade() -> None:
    """As três tabelas da p.3 do Diário Oficial: grade nossa, nenhum texto
    nativo (as letras são contorno vetorial fundido à grade), e o bloco
    `Table` descartado — saíam vazias, sem falha (decisão do usuário em
    2026-11-07). A grade sai; o objeto do bloco tem a caixa dela, unida à
    dos glifos que ele lê: a geometria continua a da Fase 1."""
    tabela = tabela_roteada(grade([33, 150, 298], [360, 430, 504]))
    solto = glifo(BoundingBox(40, 500, 60, 508))
    ocr = resultado_ocr([bloco(BoundingBox(29, 357, 298, 505), conteudo=TABELA_DO_OCR, rotulo="Table")])

    finais, falhas = reconciliar_pagina(1, [tabela, solto], ocr)

    assert all(o.estrutura_tabela is None for o in finais)
    [substituta] = finais
    assert substituta.conteudo == TABELA_DO_OCR
    assert substituta.rotulo_semantico == "Table"
    assert substituta.proveniencia is Proveniencia.OCR
    assert substituta.bbox == BoundingBox(33, 360, 298, 508)
    assert substituta.origem is Origem.NATIVO
    assert substituta.glifos_absorvidos == 1
    assert falhas == []


def deteccao_de_texto(caixa: BoundingBox) -> ConflitoRegistrado:
    """A detecção de linha de texto do Surya que a fusão da Fase 1 registra
    no objeto nativo sob ela — o que o manda ao OCR."""
    return ConflitoRegistrado(caixa, Origem.VISUAL, TipoObjeto.TEXTO_CORRIDO)


def absorvido_com_deteccao(caixa: BoundingBox, *deteccoes: BoundingBox, tipo: TipoObjeto = TipoObjeto.IMAGEM) -> ObjetoRoteado:
    obj = objeto(caixa, tipo=tipo)
    obj.conflitos = [deteccao_de_texto(d) for d in deteccoes]
    return ObjetoRoteado(obj, Roteamento.ABSORVIDO_OCR)


def pagina_com_tabela_preenchida():
    """Grade 2×2 com o texto nativo nas quatro células e um bloco de tabela
    do OCR que lê exatamente esse texto (a página-base da segunda revisão
    adversarial da frente A1)."""
    tabela = tabela_roteada(grade([0, 100, 200], [100, 120, 140]))
    textos = [
        nativo(BoundingBox(5, 105, 40, 115), "Item"),
        nativo(BoundingBox(105, 105, 140, 115), "Valor"),
        nativo(BoundingBox(5, 125, 40, 135), "Total"),
        nativo(BoundingBox(105, 125, 160, 135), "1.000,00"),
    ]
    html = "<table><tr><td>Item</td><td>Valor</td></tr><tr><td>Total</td><td>1.000,00</td></tr></table>"
    return tabela, textos, bloco(BoundingBox(0, 96, 200, 140), conteudo=html, rotulo="Table")


def test_table_descartado_que_o_nativo_explica_verifica_o_que_esta_por_baixo() -> None:
    """As faixas de imagem de fundo sob as tabelas do manual (565 pt de
    largura, com o texto nativo impresso por cima, que o detector viu como
    texto): o bloco de tabela descartado não vira conteúdo, mas, com a
    leitura toda explicada pelo texto nativo e com a detecção de texto da
    faixa sobre esse texto nativo, a faixa é contada no nativo, sem
    marcador. Com texto que o nativo não tem, o `VAZIO` fica
    (`test_table_sobre_grade_com_texto_nativo_e_descartado`). Decisão do
    usuário em 2026-12-07; a guarda da detecção, da segunda revisão."""
    tabela, textos, table = pagina_com_tabela_preenchida()
    faixa = absorvido_com_deteccao(BoundingBox(-10, 100, 210, 113), BoundingBox(4, 104, 141, 116))

    finais, falhas = reconciliar_pagina(1, [tabela, *textos, faixa], resultado_ocr([table]))

    assert falhas == []
    assert [o for o in finais if o.proveniencia is Proveniencia.OCR] == []
    assert sum(t.objeto.glifos_absorvidos for t in textos) == 1


@pytest.mark.parametrize(
    "deteccoes",
    [
        pytest.param((BoundingBox(165, 122, 195, 138),), id="detecção só do carimbo"),
        pytest.param((), id="sem detecção registrada"),
        pytest.param((BoundingBox(105, 124, 160, 136), BoundingBox(165, 122, 195, 138)), id="uma detecção no nativo e outra só do carimbo"),
    ],
)
def test_carimbo_que_ninguem_leu_sob_table_descartado_continua_vazio(deteccoes) -> None:
    """Segunda revisão da frente A1: a leitura do bloco explicada pelo
    nativo não prova que o carimbo sob ele foi lido — a tabela do OCR pode
    não o ter. Só conta o absorvido cuja detecção de texto é toda sobre o
    texto nativo."""
    tabela, textos, table = pagina_com_tabela_preenchida()
    carimbo = absorvido_com_deteccao(BoundingBox(165, 122, 195, 138), *deteccoes, tipo=TipoObjeto.VETOR_GRAFICO)

    finais, falhas = reconciliar_pagina(1, [tabela, *textos, carimbo], resultado_ocr([table]))

    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO and falha.bbox == carimbo.objeto.bbox
    assert falha.mensagem == MENSAGEM_TABLE_DESCARTADO


def test_glifo_sob_bloco_em_loop_e_table_descartado_sai_com_a_falha_do_bloco() -> None:
    """A verificação pela leitura do bloco descartado vem depois da passada
    dos blocos com falha: com texto nativo e absorvidos por baixo, o objeto
    de falha sai (decisão da frente A4, 2026-11-24; segunda revisão da
    frente A1)."""
    tabela, textos, table = pagina_com_tabela_preenchida()
    carimbo = absorvido_com_deteccao(BoundingBox(150, 122, 195, 138), BoundingBox(105, 124, 160, 136), tipo=TipoObjeto.VETOR_GRAFICO)
    em_loop = bloco(BoundingBox(148, 120, 198, 139), falha=falha_de_bloco(BoundingBox(148, 120, 198, 139), TipoFalha.LOOP))

    finais, falhas = reconciliar_pagina(1, [tabela, *textos, carimbo], resultado_ocr([table, em_loop]))

    [marcador] = [o for o in finais if o.falhas]
    assert marcador.falhas[0].tipo is TipoFalha.LOOP
    assert marcador.glifos_absorvidos == 1


def test_table_descartado_sem_palavra_nao_verifica_nada() -> None:
    """A sobra de um bloco sem palavra é vazia por definição: ele não
    verifica o que está por baixo, e o absorvido continua `VAZIO`."""
    tabela, textos, _ = pagina_com_tabela_preenchida()
    faixa = absorvido_com_deteccao(BoundingBox(-10, 100, 210, 113), BoundingBox(4, 104, 141, 116))
    sem_palavra = bloco(BoundingBox(0, 96, 200, 140), conteudo="<table><tr><td>-</td><td></td></tr></table>", rotulo="Table")

    _, falhas = reconciliar_pagina(1, [tabela, *textos, faixa], resultado_ocr([sem_palavra]))

    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO


def test_verificacao_conta_no_nativo_que_sai() -> None:
    """O absorvido verificado é contado no primeiro texto nativo sob o
    bloco que não foi para célula (o que sai como objeto), como na sobra
    vazia de qualquer bloco."""
    tabela, textos, _ = pagina_com_tabela_preenchida()
    preenchido = nativo(BoundingBox(5, 142, 80, 150), "Preenchido por:")
    html = "<table><tr><td>Item</td><td>Valor</td></tr><tr><td>Total</td><td>1.000,00</td></tr></table><p>Preenchido por:</p>"
    table = bloco(BoundingBox(0, 96, 200, 152), conteudo=html, rotulo="Table")
    faixa = absorvido_com_deteccao(BoundingBox(-10, 100, 210, 113), BoundingBox(4, 104, 141, 116))

    _, falhas = reconciliar_pagina(1, [tabela, *textos, preenchido, faixa], resultado_ocr([table]))

    assert falhas == []
    assert preenchido.objeto.glifos_absorvidos == 1


def test_grupo_que_so_tem_o_centro_na_grade_nao_vai_para_a_tabela() -> None:
    """A reivindicação prévia do bloco que substitui a grade é do que está
    contido nela, não do que tem só o centro nela: um grupo vetorial que
    cobre a página iria para a tabela, que herdaria a caixa dele (segunda
    revisão da frente A1)."""
    tabela = tabela_roteada(grade([200, 300, 400], [300, 350, 400]))
    grupo = glifo(BoundingBox(20, 100, 580, 600))
    titulo = bloco(BoundingBox(20, 90, 580, 110), conteudo="<h2>Título</h2>", rotulo="SectionHeader")
    table = bloco(BoundingBox(200, 296, 400, 398), conteudo=TABELA_DO_OCR, rotulo="Table")

    finais, _ = reconciliar_pagina(1, [tabela, grupo], resultado_ocr([titulo, table]))

    [lida] = com_tabela_do_ocr(finais)
    assert (lida.bbox, lida.glifos_absorvidos) == (BoundingBox(200, 300, 400, 400), 0)


def test_formulario_em_branco_ao_lado_de_grade_preenchida_nao_duplica() -> None:
    """Grades mistas, mas o bloco não leu nada além do texto das células:
    não há o que perder, e sair ao lado só duplicaria a tabela (segunda
    revisão da frente A1)."""
    tabela, textos, table = pagina_com_tabela_preenchida()
    em_branco = tabela_roteada(grade([0, 100, 200], [145, 160, 175]))
    table = bloco(BoundingBox(0, 96, 200, 176), conteudo=table.conteudo, rotulo="Table")

    finais, falhas = reconciliar_pagina(1, [tabela, em_branco, *textos], resultado_ocr([table]))

    assert tabela.objeto in finais and em_branco.objeto in finais
    assert com_tabela_do_ocr(finais) == []
    assert falhas == []


def test_grade_so_com_pontuacao_conta_como_vazia() -> None:
    """Uma grade cujo único texto nativo é "–" não tem texto: descartar o
    bloco perderia a tabela inteira (segunda revisão da frente A1)."""
    tabela = tabela_roteada(grade([0, 100, 200], [0, 20, 40]))
    traco = nativo(BoundingBox(150, 25, 156, 35), "–")
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 200, 40), conteudo=TABELA_DO_OCR, rotulo="Table")])

    finais, _ = reconciliar_pagina(1, [tabela, traco], ocr)

    assert tabela.objeto not in finais
    [lida] = com_tabela_do_ocr(finais)
    assert lida.conteudo == TABELA_DO_OCR


def test_table_sem_palavra_sobre_grade_sem_texto_deixa_a_grade() -> None:
    """Formulário em branco: a leitura do OCR de uma grade vazia não diz
    mais que a grade, que é geometria exata."""
    tabela = tabela_roteada(grade([0, 100, 200], [0, 20, 40]))
    dentro = glifo(BoundingBox(110, 25, 115, 35))
    vazia = "<table><tr><td></td><td>-</td></tr><tr><td>...</td><td></td></tr></table>"
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 200, 40), conteudo=vazia, rotulo="Table")])

    finais, falhas = reconciliar_pagina(1, [tabela, dentro], ocr)

    assert tabela.objeto in finais
    assert com_tabela_do_ocr(finais) == []
    [falha] = falhas
    assert falha.mensagem == MENSAGEM_TABLE_DESCARTADO


def test_table_sobre_grade_com_texto_e_grade_vazia_sai_inteiro_ao_lado() -> None:
    """O bloco lê duas grades (o centro dele numa, o centro da outra nele),
    uma com texto nativo e outra sem. Descartado, perderia em silêncio o
    que só ele leu da vazia; sai inteiro, ao lado das duas, sem subtrair o
    texto da grade preenchida, que aparece duas vezes (achado da revisão da
    frente A1; decisão do usuário em 2026-12-07, a opção sem perder texto)."""
    com_texto = tabela_roteada(grade([0, 100, 200], [0, 20, 40]))
    vazia = tabela_roteada(grade([0, 100, 200], [50, 60, 70]))
    item = nativo(BoundingBox(5, 5, 40, 15), "Programa")
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 200, 70), conteudo=TABELA_DO_OCR, rotulo="Table")])

    finais, falhas = reconciliar_pagina(1, [com_texto, vazia, item], ocr)

    assert com_texto.objeto in finais and vazia.objeto in finais
    assert com_texto.objeto.estrutura_tabela.celulas[0].conteudo == "<p>Programa</p>"
    [lida] = com_tabela_do_ocr(finais)
    assert lida.conteudo == TABELA_DO_OCR
    assert lida.bbox == BoundingBox(0, 0, 200, 70)
    assert falhas == []


def test_dois_table_sobre_a_mesma_grade_vazia() -> None:
    """A grade vai para o primeiro na ordem do OCR (a regra dos absorvidos);
    o segundo sai como bloco sem grade, com a caixa dele."""
    tabela = tabela_roteada(grade([0, 100, 200], [0, 50, 100]))
    primeiro = bloco(BoundingBox(0, 0, 200, 60), conteudo=TABELA_DO_OCR, rotulo="Table")
    segundo = bloco(BoundingBox(0, 40, 200, 100), conteudo="<table><tr><td>Total</td></tr></table>", rotulo="Table")

    finais, _ = reconciliar_pagina(1, [tabela], resultado_ocr([primeiro, segundo]))

    assert tabela.objeto not in finais
    a, b = com_tabela_do_ocr(finais)
    assert (a.conteudo, a.bbox) == (TABELA_DO_OCR, BoundingBox(0, 0, 200, 100))
    assert (b.conteudo, b.bbox) == ("<table><tr><td>Total</td></tr></table>", segundo.bbox)


def test_table_que_substitui_a_grade_nao_subtrai_a_legenda_de_fora() -> None:
    """Achado da revisão da frente A1, com as medidas do Anexo I da p.3 do
    Diário Oficial: a caixa do bloco, deslocada para cima (DAN-0011),
    encosta numa legenda nativa acima da tabela, com palavras em comum com
    o cabeçalho. A subtração tirava "Programa de Trabalho" da tabela, que
    saía achatada num `<p>` no lugar da grade. O bloco que substitui uma
    grade sai inteiro e não rotula a legenda (decisão do usuário em
    2026-12-07); no pior caso, uma legenda que o OCR pôs dentro da tabela
    sai duas vezes."""
    anexo = (
        "<table><tr><th>Programa de Trabalho</th><th>Esfera</th><th>Acréscimo</th></tr>"
        "<tr><td>10.3001.30001.13.392.0631.2961</td><td>F</td><td>666.132,25</td></tr></table>"
    )
    tabela = tabela_roteada(grade([33, 150, 220, 298], [360, 430, 504]))
    legenda = nativo(BoundingBox(120, 352.5, 210, 358.5), "Crédito suplementar por Programa de Trabalho")
    ocr = resultado_ocr([bloco(BoundingBox(28.6, 357.0, 298.3, 505.2), conteudo=anexo, rotulo="Table")])

    finais, falhas = reconciliar_pagina(1, [tabela, legenda], ocr)

    assert tabela.objeto not in finais
    [lida] = com_tabela_do_ocr(finais)
    assert lida.conteudo == anexo
    assert lida.bbox == BoundingBox(33, 360, 298, 504)
    assert legenda.objeto in finais and legenda.objeto.rotulo_semantico is None
    assert legenda.objeto.conteudo == "<p>Crédito suplementar por Programa de Trabalho</p>"
    assert falhas == []


def test_table_que_substitui_a_grade_le_o_glifo_da_ultima_linha() -> None:
    """A caixa do bloco, deslocada para cima, não toca a última linha da
    grade; o glifo de lá iria para o bloco seguinte na ordem do OCR que o
    tocasse, ou viraria `VAZIO`. O bloco que substitui a grade reivindica
    antes de todos os outros o que está contido nela (revisão da
    frente A1)."""
    tabela = tabela_roteada(grade([0, 100, 200], [0, 50, 100]))
    ultima_linha = glifo(BoundingBox(10, 92, 40, 99))
    antes = bloco(BoundingBox(0, 90, 200, 120), conteudo="<p>Rodapé lido antes</p>")
    tabela_ocr = bloco(BoundingBox(0, -6, 200, 88), conteudo=TABELA_DO_OCR, rotulo="Table")

    finais, falhas = reconciliar_pagina(1, [tabela, ultima_linha], resultado_ocr([antes, tabela_ocr]))

    [lida] = com_tabela_do_ocr(finais)
    assert lida.glifos_absorvidos == 1
    [rodape] = [o for o in finais if o.conteudo == "<p>Rodapé lido antes</p>"]
    assert rodape.glifos_absorvidos == 0
    assert falhas == []


def test_form_com_html_de_tabela_e_bloco_de_tabela() -> None:
    """O Surya devolve tabela também como `Form` e `TableOfContents`: o
    bloco de tabela é decidido pelo HTML (revisão da frente A1; decisão do
    usuário em 2026-12-07). Sobre a grade vazia, o `Form` a substitui;
    sobre grade com texto nativo, é descartado, como os quatro `Form` do
    manual. No corpus nada muda (os quatro não deixavam sobra nem
    transferiam rótulo); o risco é o da sobra: o que só o `Form` leu numa
    grade com texto nativo deixa de sair — a perda que o DAN-0006 aceita
    para `Table`, estendida (segunda revisão da frente A1)."""
    vazia = tabela_roteada(grade([0, 100, 200], [0, 20, 40]))
    com_texto = tabela_roteada(grade([0, 100, 200], [300, 320, 340]))
    item = nativo(BoundingBox(5, 305, 40, 315), "Item")
    dentro = glifo(BoundingBox(110, 325, 115, 335))
    ocr = resultado_ocr([
        bloco(BoundingBox(0, 0, 200, 40), conteudo=TABELA_DO_OCR, rotulo="Form"),
        bloco(BoundingBox(0, 300, 200, 340), conteudo=TABELA_DO_OCR, rotulo="Form"),
    ])

    finais, falhas = reconciliar_pagina(1, [vazia, com_texto, item, dentro], ocr)

    assert vazia.objeto not in finais and com_texto.objeto in finais
    [lida] = com_tabela_do_ocr(finais)
    assert (lida.rotulo_semantico, lida.bbox) == ("Form", BoundingBox(0, 0, 200, 40))
    [sobra] = [o for o in finais if o.proveniencia is Proveniencia.OCR and o is not lida]
    assert (sobra.conteudo, sobra.rotulo_semantico) == ("<p>Programa Valor 10.3001 666.132,25</p>", "Form")
    assert falhas == []


def test_o_que_so_o_form_leu_numa_grade_com_texto_sai_como_sobra() -> None:
    """Caso montado da segunda revisão da frente A1: o `Form` descartado
    lê, além da grade, a linha "Assinatura | Maria Souza", que só o OCR
    viu. Sem a sobra, o texto sumia sem falha; sai num `<p>` de OCR, com a
    caixa do bloco, porque nada da Fase 1 está sob ele."""
    tabela, textos, _ = pagina_com_tabela_preenchida()
    html = (
        "<table><tr><td>Item</td><td>Valor</td></tr><tr><td>Total</td><td>1.000,00</td></tr>"
        "<tr><td>Assinatura</td><td>Maria Souza</td></tr></table>"
    )
    form = bloco(BoundingBox(0, 96, 200, 160), conteudo=html, rotulo="Form")

    finais, falhas = reconciliar_pagina(1, [tabela, *textos], resultado_ocr([form]))

    assert tabela.objeto in finais
    [sobra] = [o for o in finais if o.proveniencia is Proveniencia.OCR]
    assert (sobra.conteudo, sobra.bbox) == ("<p>Assinatura Maria Souza</p>", form.bbox)
    assert all(t.objeto.rotulo_semantico is None for t in textos)
    assert falhas == []


def test_sobra_do_bloco_descartado_sai_escapada() -> None:
    """A sobra são palavras do OCR já sem entidades (o alinhamento as
    resolve para comparar): escapa de novo ao virar HTML, como a de
    qualquer bloco (frente A3; mutante sobrevivente da decisão 7)."""
    tabela, textos, _ = pagina_com_tabela_preenchida()
    html = "<table><tr><td>Item</td><td>Valor</td></tr><tr><td>Total</td><td>1.000,00</td></tr><tr><td>P&amp;D</td></tr></table>"
    form = bloco(BoundingBox(0, 96, 200, 160), conteudo=html, rotulo="Form")

    finais, _ = reconciliar_pagina(1, [tabela, *textos], resultado_ocr([form]))

    [sobra] = [o for o in finais if o.proveniencia is Proveniencia.OCR]
    assert sobra.conteudo == "<p>P&amp;D</p>"


def test_table_sobre_grade_falhada_vira_conteudo_ao_lado_do_marcador() -> None:
    """Grade não reconstruível (frente C): sem células, não há grade a que
    o bloco corresponda; ele sai como conteúdo, e a falha da grade fica."""
    vetor = ObjetoRoteado(objeto(BoundingBox(0, 0, 200, 100)), Roteamento.PARSER_TABELA)
    falha = reconstruir_ou_registrar_falha(vetor, 1)
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 200, 100), conteudo=TABELA_DO_OCR, rotulo="Table")])

    finais, falhas = reconciliar_pagina(1, [vetor], ocr)

    assert vetor.objeto in finais and vetor.objeto.falhas == [falha]
    [lida] = com_tabela_do_ocr(finais)
    assert lida.bbox == BoundingBox(0, 0, 200, 100)
    assert falhas == [falha]


def test_quadro_de_uma_coluna_da_p41_rotula_o_texto_nativo() -> None:
    """Manual p.41, coordenadas e HTML reais: o quadro "SOLICITAÇÃO DE
    ESCLARECIMENTOS E PROVIDÊNCIAS" tem moldura de duas verticais, que não
    é grade; o OCR o lê como tabela de uma coluna. O bloco lê os três
    textos nativos e os rotula `Table` (o sinal de auditoria do DAN-0004);
    as três faixas de fundo e a moldura, roteadas ao OCR, deixam de ser
    `VAZIO` "coberto só por bloco 'Table'"."""
    html = (
        '<table border="1" style="width: 100%; border-collapse: collapse;"><thead><tr><th style="text-align: center;">'
        "SOLICITAÇÃO DE ESCLARECIMENTOS E PROVIDÊNCIAS</th></tr></thead><tbody><tr><td>Contrato nº:</td></tr>"
        "<tr><td>Processo de contratação:</td></tr></tbody></table>"
    )
    titulo = nativo(BoundingBox(178.56, 75.93, 441.59, 85.40), "SOLICITAÇÃO DE ESCLARECIMENTOS E PROVIDÊNCIAS")
    contrato = nativo(BoundingBox(52.32, 90.33, 104.87, 99.80), "Contrato nº:")
    processo = nativo(BoundingBox(52.32, 104.97, 161.51, 114.44), "Processo de contratação:")
    fundo = [glifo(BoundingBox(25.92, y0, 591.36, y1)) for y0, y1 in ((66.0, 78.96), (78.96, 91.92), (91.92, 104.88))]
    moldura = glifo(BoundingBox(48.72, 74.40, 569.04, 118.32))
    ocr = resultado_ocr([bloco(BoundingBox(44, 67, 571, 113), conteudo=html, rotulo="Table")])

    finais, falhas = reconciliar_pagina(1, [titulo, contrato, processo, *fundo, moldura], ocr)

    assert [o.rotulo_semantico for o in (titulo.objeto, contrato.objeto, processo.objeto)] == ["Table"] * 3
    assert [o for o in finais if o.proveniencia is Proveniencia.OCR] == []
    assert titulo.objeto.glifos_absorvidos == 4
    assert falhas == []


@pytest.mark.parametrize(
    ("rotulo", "html"),
    [
        pytest.param("Table", TABELA_DO_OCR, id="table"),
        pytest.param("SectionHeader", "<h2>Título só do OCR</h2>", id="titulo"),
        pytest.param("ListGroup", "<ul><li>um <b>item</b></li><li>outro</li></ul>", id="lista"),
    ],
)
def test_bloco_que_nao_explica_palavra_do_nativo_sai_inteiro(rotulo, html) -> None:
    """A caixa estimada do bloco só encosta num parágrafo nativo vizinho,
    que ele não lê: o bloco sai com o HTML dele, não achatado num `<p>`
    (frente A1; para qualquer rótulo, decisão do usuário em 2026-12-01).
    Nenhum caso no corpus."""
    vizinho = nativo(BoundingBox(0, 90, 200, 110), "texto vizinho sem relação alguma")
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 200, 95), conteudo=html, rotulo=rotulo)])

    finais, _ = reconciliar_pagina(1, [vizinho], ocr)

    [lido] = [o for o in finais if o.proveniencia is Proveniencia.OCR]
    assert lido.conteudo == html
    assert lido.bbox == BoundingBox(0, 0, 200, 95)
    assert vizinho.objeto.rotulo_semantico is None
    assert vizinho.objeto in finais


def test_bloco_sem_palavra_sobre_nativo_nao_vira_objeto() -> None:
    """Bloco só `<img/>` encostado num parágrafo nativo (decisão do usuário,
    2026-12-08): antes, por não explicar palavra nenhuma do nativo, saía
    inteiro — um objeto de OCR com `<img/>`, que a Fase 3 escrevia `![]()`.
    Agora não é utilizável: o nativo fica, sem rótulo, e nada mais sai."""
    vizinho = nativo(BoundingBox(0, 90, 200, 110), "texto vizinho")
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 200, 95), conteudo="<img/>", rotulo="PageHeader")])

    finais, falhas = reconciliar_pagina(1, [vizinho], ocr)

    assert finais == [vizinho.objeto]
    assert vizinho.objeto.rotulo_semantico is None
    assert falhas == []


def test_absorvido_sob_bloco_sem_palavra_fica_com_o_bloco_seguinte_que_o_toca() -> None:
    """O bloco sem palavra não reivindica nada: o primeiro bloco utilizável
    na ordem do OCR que toca o objeto fica com ele, como se o `<img/>` não
    existisse."""
    imagem = glifo(BoundingBox(10, 10, 90, 40))
    ocr = resultado_ocr(
        [
            bloco(BoundingBox(0, 0, 100, 50), conteudo="<img/>", rotulo="PageHeader"),
            bloco(BoundingBox(0, 35, 100, 60), conteudo="<p>Data da edição</p>"),
        ]
    )

    finais, falhas = reconciliar_pagina(1, [imagem], ocr)

    [lido] = finais
    assert lido.conteudo == "<p>Data da edição</p>"
    assert lido.glifos_absorvidos == 1
    assert falhas == []


def test_table_sem_grade_que_le_parte_do_nativo_deixa_a_sobra_achatada() -> None:
    """O bloco explica parte das palavras: rotula o nativo que lê inteiro e
    emite só a sobra, num `<p>` — a estrutura do `<table>` não se reparte
    entre o nativo e a sobra (o alinhamento que o DAN-0006 recusou)."""
    cabecalho = nativo(BoundingBox(0, 0, 200, 15), "Programa Valor")
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 200, 40), conteudo=TABELA_DO_OCR, rotulo="Table")])

    finais, _ = reconciliar_pagina(1, [cabecalho], ocr)

    assert cabecalho.objeto.rotulo_semantico == "Table"
    [sobra] = [o for o in finais if o.proveniencia is Proveniencia.OCR]
    assert sobra.conteudo == "<p>10.3001 666.132,25</p>"


def test_glifos_do_titulo_ficam_com_o_titulo_na_ordem_do_ocr() -> None:
    """Diário Oficial p.4, coordenadas reais: a caixa do `SectionHeader`
    "PORTARIA…" está uma linha acima do título, e a do `Text` seguinte
    contém os glifos do título inteiros (DAN-0011). Pela ordem do OCR o
    título fica com eles; pela maior fração contida, regra que a anatomia
    previa e a medição da frente A1 recusou, iriam para o parágrafo."""
    titulo = [
        glifo(BoundingBox(x0, 145.2, x1, 149.1))
        for x0, x1 in ((128.6, 146.6), (149.3, 160.6), (162.7, 169.5), (171.5, 198.1), (200.1, 220.5))
    ]
    corpo = glifo(BoundingBox(22.0, 152.0, 280.0, 156.5))
    secao = bloco(BoundingBox(83.3616, 138.07488, 220.3128, 145.65216),
                  conteudo='<h2>PORTARIA "P" Nº 2971 DE 8 DE OUTUBRO DE 2026</h2>', rotulo="SectionHeader")
    paragrafo = bloco(BoundingBox(17.8632, 144.81024, 287.59752, 159.12288),
                      conteudo="<p>A SUBSECRETÁRIA DE GESTÃO, DA SECRETARIA MUNICIPAL DA CASA CIVIL</p>")

    finais, _ = reconciliar_pagina(1, [*titulo, corpo], resultado_ocr([secao, paragrafo]))

    [cabeca] = [o for o in finais if o.rotulo_semantico == "SectionHeader"]
    [texto] = [o for o in finais if o.rotulo_semantico == "Text"]
    assert cabeca.glifos_absorvidos == 5
    assert cabeca.bbox == BoundingBox(128.6, 145.2, 220.5, 149.1)
    assert texto.glifos_absorvidos == 1


def test_corresponde_pelas_duas_condicoes() -> None:
    """O centro do bloco na envoltória, ou o centro da envoltória no bloco.
    A segunda, sozinha, com as medidas da "Relação dos Produtos" da p.3 do
    Diário Oficial (casa por 0,7 pt; a caixa do OCR fica acima do texto)."""
    envoltoria = BoundingBox(309.6, 145.3, 574.9, 157.3)
    relacao = bloco(BoundingBox(341, 135, 573, 152), rotulo="Table")
    assert _corresponde(relacao, envoltoria)
    canto = bloco(BoundingBox(10, 10, 50, 50), rotulo="Table")
    assert _corresponde(canto, BoundingBox(0, 0, 200, 200))  # só a primeira: o centro da envoltória fica fora do bloco
    so_encosta = bloco(BoundingBox(309, 100, 575, 146), rotulo="Table")
    assert not _corresponde(so_encosta, envoltoria)


def test_grade_com_texto_sem_table_por_cima_nao_impede_a_substituicao_de_outra() -> None:
    """O texto que decide o descarte é o das grades que o bloco lê, não o de
    qualquer grade da página (mutante sobrevivente da revisão da frente A1)."""
    com_texto = tabela_roteada(grade([0, 100, 200], [0, 20, 40]))
    item = nativo(BoundingBox(5, 5, 40, 15), "Item")
    vazia = tabela_roteada(grade([0, 100, 200], [300, 320, 340]))
    ocr = resultado_ocr([bloco(BoundingBox(0, 298, 200, 342), conteudo=TABELA_DO_OCR, rotulo="Table")])

    finais, _ = reconciliar_pagina(1, [com_texto, item, vazia], ocr)

    assert com_texto.objeto in finais and vazia.objeto not in finais
    [substituta] = com_tabela_do_ocr(finais)
    assert substituta.bbox == BoundingBox(0, 300, 200, 340)


def test_corresponde_com_o_centro_na_borda() -> None:
    """Intervalos fechados: o centro do bloco exatamente no canto da
    envoltória casa (mutante sobrevivente da revisão da frente A1)."""
    assert _corresponde(bloco(BoundingBox(50, 30, 150, 50), rotulo="Table"), BoundingBox(0, 0, 100, 40))


def test_grade_dada_a_bloco_nao_utilizavel_nao_some() -> None:
    """`_destino_dos_blocos_table` só dá grade a bloco utilizável; dada por
    outro chamador a um bloco pulado, a grade volta no resultado (código
    defensivo; mutante sobrevivente da revisão da frente A1)."""
    vetor = tabela_roteada(grade([0, 100], [0, 40])).objeto
    pulado = bloco(BoundingBox(0, 0, 100, 40), rotulo="Table", skipped=True)

    consolidados, falhas = _consolidar_absorvidos([], (pulado,), numero_pagina=1, grades_do_bloco={0: [vetor]})

    assert consolidados == [vetor]
    assert falhas == []


def test_destino_ignora_table_pulado_vazio_ou_com_falha() -> None:
    tabela = tabela_roteada(grade([0, 100], [0, 40])).objeto
    caixa = BoundingBox(0, 0, 100, 40)
    blocos = (
        bloco(caixa, rotulo="Table", skipped=True),
        bloco(caixa, conteudo=None, rotulo="Table"),
        bloco(caixa, rotulo="Table", falha=falha_de_bloco(caixa, rotulo="Table")),
        bloco(caixa, conteudo="<p>Programa Valor</p>", rotulo="Text"),
    )
    assert _destino_dos_blocos_table(blocos, [tabela]) == _DestinoDosBlocosDeTabela()


@pytest.mark.parametrize(
    ("rotulo", "conteudo", "e_tabela"),
    [
        pytest.param("Table", "<p>texto</p>", True, id="rótulo Table"),
        pytest.param("Form", '  <TABLE border="1"><tr><td>a</td></tr></table>', True, id="Form com tabela"),
        pytest.param("TableOfContents", "<table><tr><td>Sumário</td></tr></table>", True, id="sumário"),
        pytest.param("Text", "<p>texto com <table> no meio</p>", False, id="tabela no meio do texto"),
        pytest.param("Form", "<p>Nome:</p>", False, id="Form sem tabela"),
    ],
)
def test_e_bloco_de_tabela(rotulo: str, conteudo: str, e_tabela: bool) -> None:
    assert _e_bloco_de_tabela(bloco(BoundingBox(0, 0, 10, 10), conteudo=conteudo, rotulo=rotulo)) is e_tabela


# --- repartição do texto nativo entre as células (frente A2) -----------------


def preencher(estrutura: EstruturaTabela, nativos: list[ObjetoGeometrico]):
    reparticao = _repartir_texto_nativo([estrutura], nativos)
    return _estrutura_preenchida(0, estrutura, reparticao), reparticao


def linha_nativa(*palavras: tuple[float, float, float, float, str]) -> LinhaNativa:
    """Uma linha com as palavras dadas como (x0, y0, x1, y1, texto)."""
    nativas = tuple(PalavraNativa(BoundingBox(*caixa), texto) for *caixa, texto in palavras)
    caixa = BoundingBox(
        min(p.bbox.x0 for p in nativas), min(p.bbox.y0 for p in nativas),
        max(p.bbox.x1 for p in nativas), max(p.bbox.y1 for p in nativas),
    )
    return LinhaNativa(caixa, " ".join(p.texto for p in nativas), nativas)


def texto_com_linhas(*linhas: LinhaNativa) -> ObjetoGeometrico:
    """Texto nativo como a Fase 1 o entrega: conteúdo e linhas."""
    caixa = BoundingBox(
        min(l.bbox.x0 for l in linhas), min(l.bbox.y0 for l in linhas),
        max(l.bbox.x1 for l in linhas), max(l.bbox.y1 for l in linhas),
    )
    return ObjetoGeometrico(
        bbox=caixa, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.NATIVO,
        conteudo=" ".join(l.texto for l in linhas), linhas=linhas,
    )


def grade(colunas: list[float], linhas: list[float]) -> EstruturaTabela:
    """Grade sem mescla com as fronteiras dadas."""
    celulas = tuple(
        CelulaTabela(linha=i, coluna=j, bbox=BoundingBox(colunas[j], linhas[i], colunas[j + 1], linhas[i + 1]))
        for i in range(len(linhas) - 1)
        for j in range(len(colunas) - 1)
    )
    return EstruturaTabela(n_linhas=len(linhas) - 1, n_colunas=len(colunas) - 1, celulas=celulas)


def test_celula_recebe_conteudo_do_nativo_que_esta_dentro() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))
    nativo = objeto(BoundingBox(5, 5, 45, 15), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="dado da célula")

    resultado, reparticao = preencher(estrutura, [nativo])

    assert resultado.celulas[0].conteudo == "<p>dado da célula</p>"
    assert reparticao.consumidos == {id(nativo)}


def test_celula_sem_nativo_por_baixo_fica_vazia() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))

    resultado, _ = preencher(estrutura, [])

    assert resultado.celulas[0].conteudo is None


def test_blocos_nativos_na_mesma_celula_sao_concatenados_em_ordem() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 100, 100))
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))
    linha1 = objeto(BoundingBox(5, 5, 90, 15), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="primeira")
    linha2 = objeto(BoundingBox(5, 20, 90, 30), tipo=TipoObjeto.TEXTO_CORRIDO, conteudo="segunda")

    # ordem de entrada invertida de propósito -- o resultado deve reordenar por y0
    resultado, _ = preencher(estrutura, [linha2, linha1])

    assert resultado.celulas[0].conteudo == "<p>primeira</p><p>segunda</p>"


def test_bloco_sem_linhas_que_atravessa_celulas_fica_de_fora() -> None:
    """Texto montado à mão, sem as linhas da Fase 1: o bloco inteiro é a
    unidade, e um bloco que atravessa células não é forçado para dentro de
    nenhuma (o caso do cabeçalho fundido do DAN-0002, quando não há
    linhas e palavras para repartir)."""
    estrutura = grade([j * 50 for j in range(8)], [0, 20])
    cabecalho_fundido = objeto(
        BoundingBox(0, 0, 350, 20),
        tipo=TipoObjeto.TEXTO_CORRIDO,
        conteudo="Responsável Tarefas Janeiro Fevereiro Março Abril Maio",
    )

    resultado, reparticao = preencher(estrutura, [cabecalho_fundido])

    assert all(c.conteudo is None for c in resultado.celulas)
    assert reparticao.consumidos == set()
    assert reparticao.remanescentes == {}


def test_linha_de_rotulos_fundida_e_repartida_pelas_palavras() -> None:
    """O achado do item 6 da Fase 3 (manual p.43): o PyMuPDF entrega os
    rótulos das quatro colunas numa linha só, que caía inteira numa
    célula. A linha atravessa as divisórias; as palavras vão cada uma para
    a célula do seu centro."""
    estrutura = grade([100, 128, 400, 462, 520], [300, 320])
    rotulos = texto_com_linhas(linha_nativa(
        (104, 305, 118, 315, "Item"),
        (140, 305, 205, 315, "Procedimento"), (208, 305, 218, 315, "de"), (221, 305, 270, 315, "verificação"),
        (405, 305, 458, 315, "Sim/Não/NA"),
        (465, 305, 518, 315, "Observação"),
    ))

    resultado, reparticao = preencher(estrutura, [rotulos])

    assert [c.conteudo for c in resultado.celulas] == [
        "<p>Item</p>", "<p>Procedimento de verificação</p>", "<p>Sim/Não/NA</p>", "<p>Observação</p>",
    ]
    assert reparticao.consumidos == {id(rotulos)}


def test_paragrafo_de_varias_linhas_fica_numa_celula_so() -> None:
    """Linha que não atravessa divisória é a unidade: o parágrafo quebrado
    dentro da célula volta a um `<p>`, na ordem do PDF."""
    estrutura = grade([100, 128, 400], [300, 340])
    item = texto_com_linhas(
        linha_nativa((109, 305, 122, 315, "1.1"), (132, 305, 140, 315, "A"), (143, 305, 200, 315, "contratada")),
        linha_nativa((132, 318, 170, 328, "iniciou"), (173, 318, 210, 328, "serviços?")),
    )

    resultado, _ = preencher(estrutura, [item])

    assert [c.conteudo for c in resultado.celulas] == ["<p>1.1</p>", "<p>A contratada iniciou serviços?</p>"]


def test_palavra_que_atravessa_divisoria_deixa_o_bloco_inteiro_de_fora() -> None:
    """Grade errada (duas tabelas sobrepostas fundidas, DAN-0003): a
    divisória cai dentro de uma palavra. Nada é repartido; o bloco fica
    solto, como antes da frente A2 — erro visível, não perda."""
    estrutura = grade([0, 50, 100], [0, 20])
    nativo = texto_com_linhas(linha_nativa((40, 5, 60, 15, "L1C1"), (70, 5, 90, 15, "L1C2")))

    resultado, reparticao = preencher(estrutura, [nativo])

    assert all(c.conteudo is None for c in resultado.celulas)
    assert reparticao.consumidos == set() and reparticao.remanescentes == {}


def test_texto_da_celula_e_escapado() -> None:
    """As linhas são texto cru da Fase 1; o `conteudo` já veio escapado,
    mas a célula é montada das linhas (frente A3)."""
    estrutura = grade([0, 100], [0, 20])
    nativo = texto_com_linhas(linha_nativa((5, 5, 30, 15, "a<b"), (35, 5, 45, 15, "&"), (50, 5, 60, 15, "c>d")))

    resultado, _ = preencher(estrutura, [nativo])

    assert resultado.celulas[0].conteudo == "<p>a&lt;b &amp; c&gt;d</p>"


def test_texto_que_toca_duas_tabelas_e_repartido_entre_elas() -> None:
    primeira = grade([0, 100], [0, 20])
    segunda = grade([0, 100], [40, 60])
    nativo = texto_com_linhas(linha_nativa((5, 5, 50, 15, "em_cima")), linha_nativa((5, 45, 50, 55, "em_baixo")))

    reparticao = _repartir_texto_nativo([primeira, segunda], [nativo])

    assert _estrutura_preenchida(0, primeira, reparticao).celulas[0].conteudo == "<p>em_cima</p>"
    assert _estrutura_preenchida(1, segunda, reparticao).celulas[0].conteudo == "<p>em_baixo</p>"
    assert reparticao.consumidos == {id(nativo)}


def test_bloco_com_parte_fora_da_grade_continua_so_com_essa_parte() -> None:
    """O caso real da p.44 do manual: o último item da tabela e o
    "Preenchido por:" de baixo saem num bloco só. O item vai para a
    célula; o mesmo objeto continua, com a bbox e o texto de fora, e as
    linhas remontadas com eles."""
    tabela = ObjetoGeometrico(bbox=BoundingBox(0, 0, 200, 20), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)
    tabela.estrutura_tabela = grade([0, 200], [0, 20])
    bloco_nativo = texto_com_linhas(
        linha_nativa((5, 5, 60, 15, "7.2"), (65, 5, 120, 15, "preposto")),
        linha_nativa((5, 40, 70, 50, "Preenchido"), (73, 40, 90, 50, "por:")),
    )

    finais, _ = reconciliar_pagina(
        1,
        [ObjetoRoteado(tabela, Roteamento.PARSER_TABELA), ObjetoRoteado(bloco_nativo, Roteamento.NENHUMA)],
        resultado_ocr([]),
    )

    assert tabela.estrutura_tabela.celulas[0].conteudo == "<p>7.2 preposto</p>"
    [resto] = [o for o in finais if o is bloco_nativo]
    assert resto.conteudo == "<p>Preenchido por:</p>"
    assert resto.bbox == BoundingBox(5, 40, 90, 50)
    assert [linha.texto for linha in resto.linhas] == ["Preenchido por:"]
    assert resto.proveniencia is Proveniencia.NATIVA


def test_remanescente_de_bloco_rotulado_como_titulo_continua_titulo() -> None:
    """O OCR rotula o bloco inteiro (o texto inteiro é o que ele lê); o que
    sobra fora das células volta ao mesmo `<hN>`."""
    tabela = ObjetoGeometrico(bbox=BoundingBox(0, 50, 200, 70), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)
    tabela.estrutura_tabela = grade([0, 200], [50, 70])
    bloco_nativo = texto_com_linhas(
        linha_nativa((5, 5, 60, 15, "ANEXO"), (65, 5, 75, 15, "G")),
        linha_nativa((5, 55, 60, 65, "Item")),
    )
    titulo = bloco(BoundingBox(0, 0, 200, 70), conteudo="<h2>ANEXO G Item</h2>", rotulo="SectionHeader")

    finais, _ = reconciliar_pagina(
        1,
        [ObjetoRoteado(tabela, Roteamento.PARSER_TABELA), ObjetoRoteado(bloco_nativo, Roteamento.NENHUMA)],
        resultado_ocr([titulo]),
    )

    [resto] = [o for o in finais if o is bloco_nativo]
    assert resto.conteudo == "<h2>ANEXO G</h2>"
    assert resto.rotulo_semantico == "SectionHeader"
    assert tabela.estrutura_tabela.celulas[0].conteudo == "<p>Item</p>"
    assert [o for o in finais if o.proveniencia is Proveniencia.OCR] == [], "o texto que foi para a célula não volta como sobra"


# --- região órfã de tabela -----------------------------------------------------


def test_bloco_sobre_regiao_orfa_com_texto_ja_na_celula_nao_duplica() -> None:
    """Regressão do achado da revisão da frente A2, com o OCR real da p.47
    do manual: o título e o "Processo:", blocos do OCR de largura total,
    cruzam a faixa órfã do "D" de "Dezembro"; uma passada própria das
    regiões órfãs os emitia inteiros, ao lado das células que já têm esse
    texto. Pelo caminho geral, o bloco não tem sobra e não sai."""
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(8, 214, 728, 230))
    estrutura = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,), orfaos=(BoundingBox(728.5, 195.8, 744.7, 427.7),))
    vetor = objeto(BoundingBox(8, 195.8, 744.7, 427.7))
    vetor.estrutura_tabela = estrutura
    processo = nativo(BoundingBox(12, 216, 60, 226), "Processo:")
    largura_total = bloco(BoundingBox(8, 214, 748, 230), conteudo="<p>Processo:</p>")

    finais, falhas = reconciliar_pagina(1, [ObjetoRoteado(vetor, Roteamento.PARSER_TABELA), processo], resultado_ocr([largura_total]))

    assert vetor.estrutura_tabela.celulas[0].conteudo == "<p>Processo:</p>"
    assert [o for o in finais if o.proveniencia is Proveniencia.OCR] == []
    assert falhas == []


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


def test_reconciliar_pagina_com_tabela_sem_estrutura_lista_a_falha_do_objeto() -> None:
    """A grade não reconstruível chega com a falha que o orquestrador
    registrou (`reconstruir_ou_registrar_falha`, frente C): o objeto aparece
    com ela, e ela entra na lista da página uma vez, como toda falha
    anexada a um objeto devolvido pela reconciliação (achado da revisão da
    frente C)."""
    vetor = objeto(BoundingBox(0, 0, 100, 100))
    roteado = ObjetoRoteado(vetor, Roteamento.PARSER_TABELA)  # sem retas
    falha = reconstruir_ou_registrar_falha(roteado, 1)

    finais, falhas = reconciliar_pagina(1, [roteado], resultado_ocr([]))

    [final] = finais
    assert final.proveniencia is Proveniencia.PARSER_TABELA
    assert final.estrutura_tabela is None
    assert final.falhas == [falha]
    assert [id(f) for f in falhas] == [id(falha)]


def test_reconciliar_pagina_recusa_tabela_sem_estrutura_e_sem_falha() -> None:
    """Sem falha, a tabela sumiria do Markdown sem aviso (não é nó de leitura
    na Fase 3): quem montou a página chamou `reconstruir_tabela` direto."""
    vetor = objeto(BoundingBox(0, 0, 100, 100))
    roteado = ObjetoRoteado(vetor, Roteamento.PARSER_TABELA)

    with pytest.raises(ValueError, match="sem estrutura e sem falha registrada"):
        reconciliar_pagina(1, [roteado], resultado_ocr([]))


def test_reconciliar_pagina_com_tabela_preenche_celulas_e_le_a_regiao_orfa_uma_vez() -> None:
    """O bloco do OCR sobre a região órfã (a parte da caixa do objeto fora
    da grade) sai como objeto independente, não célula, e uma vez só: pelo
    caminho geral, bloco sem nada da Fase 1 por baixo. Até a frente A1 uma
    passada própria das regiões órfãs o emitia de novo."""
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

    [orfao_final] = [f for f in finais if f.rotulo_semantico == "Text" and f.conteudo == "<p>orfao</p>"]
    assert orfao_final.estrutura_tabela is None  # objeto independente, nao celula
    assert orfao_final.bbox == BoundingBox(62, 2, 78, 18)

    # o nativo usado na celula nao aparece de novo como objeto solto
    assert nativo not in finais


def test_reconciliar_pagina_nao_toca_objetos_roteados_a_vlm() -> None:
    imagem = objeto(BoundingBox(0, 0, 100, 100), tipo=TipoObjeto.IMAGEM)
    roteado = ObjetoRoteado(imagem, Roteamento.DESCRICAO_VLM)

    finais, _ = reconciliar_pagina(1, [roteado], resultado_ocr([]))

    assert finais == [imagem]
    assert finais[0].proveniencia is None  # item 6 ainda vai decidir


def test_reconciliar_pagina_agrega_falhas_do_item_4() -> None:
    """A falha de um bloco do OCR (item 4) chega à lista do documento uma
    vez: aqui, sem nada da Fase 1 por baixo, no objeto que a carrega."""
    falha_loop = falha_de_bloco(BoundingBox(0, 0, 10, 10), TipoFalha.LOOP)
    ocr = resultado_ocr([bloco(BoundingBox(0, 0, 10, 10), falha=falha_loop)])

    finais, falhas = reconciliar_pagina(1, [], ocr)

    assert [id(f) for f in falhas] == [id(falha_loop)]
    [objeto_da_falha] = finais
    assert objeto_da_falha.falhas == [falha_loop]


# --- falha do bloco do OCR propagada (frente A4 da reabertura) -------------------


@pytest.mark.parametrize("tipo", [TipoFalha.ERRO_FERRAMENTA, TipoFalha.LOOP])
def test_objetos_sob_bloco_com_falha_viram_um_objeto_com_a_falha_do_bloco(tipo) -> None:
    """Antes da frente A4: dois `VAZIO` com "nenhum bloco cobriu" (falso) e
    a falha do bloco solta na lista. Agora um objeto só, como os glifos de
    um bloco bom viram um objeto só (decisão do usuário, 2026-11-16)."""
    g1 = objeto(BoundingBox(10, 10, 15, 20))
    g2 = objeto(BoundingBox(16, 10, 20, 20), origem=Origem.VISUAL)
    roteados = [ObjetoRoteado(g1, Roteamento.ABSORVIDO_OCR), ObjetoRoteado(g2, Roteamento.ABSORVIDO_OCR)]
    caixa_do_bloco = BoundingBox(0, 0, 100, 30)
    falha_do_bloco = falha_de_bloco(caixa_do_bloco, tipo, rotulo="SectionHeader")

    consolidados, falhas = _consolidar_absorvidos(
        roteados, (bloco(caixa_do_bloco, rotulo="SectionHeader", falha=falha_do_bloco),), numero_pagina=1
    )

    [c] = consolidados
    assert c.bbox == BoundingBox(10, 10, 20, 20)  # união dos glifos, não a bbox estimada do bloco
    assert c.conteudo is None
    assert c.proveniencia is Proveniencia.OCR
    assert c.origem is Origem.NATIVO
    assert c.glifos_absorvidos == 2
    assert c.rotulo_semantico == "SectionHeader"
    [falha] = c.falhas
    assert falhas == [falha]
    assert falha.tipo is tipo
    assert falha.tentativas == falha_do_bloco.tentativas
    assert falha.mensagem == falha_do_bloco.mensagem
    assert falha.bbox == c.bbox
    assert falha.pagina == 1


@pytest.mark.parametrize("bom_primeiro", [True, False], ids=["bom-antes", "falha-antes"])
def test_bloco_bom_le_o_glifo_qualquer_que_seja_a_ordem(bom_primeiro) -> None:
    """Glifo sob um bloco bom e sob um bloco com falha é lido pelo bom: a
    passada dos blocos com falha vem depois de todos os utilizáveis. O
    bloco com falha, cujos glifos já foram lidos, não vira marcador — a
    falha fica só na lista."""
    g = objeto(BoundingBox(10, 10, 15, 20))
    bom = bloco(BoundingBox(0, 0, 100, 30), conteudo="<p>palavra</p>")
    caixa_com_falha = BoundingBox(5, 5, 60, 25)
    com_falha = bloco(caixa_com_falha, falha=falha_de_bloco(caixa_com_falha))
    blocos = (bom, com_falha) if bom_primeiro else (com_falha, bom)

    consolidados, falhas = _consolidar_absorvidos([ObjetoRoteado(g, Roteamento.ABSORVIDO_OCR)], blocos, numero_pagina=1)

    [c] = consolidados
    assert c.conteudo == "<p>palavra</p>"
    assert c.falhas == []
    assert [id(f) for f in falhas] == [id(com_falha.falha)]


def test_bloco_com_falha_sem_nada_por_baixo_vira_objeto_com_a_propria_falha() -> None:
    caixa = BoundingBox(5, 5, 50, 15)
    falha = falha_de_bloco(caixa)

    consolidados, falhas = _consolidar_absorvidos([], (bloco(caixa, falha=falha),), numero_pagina=1)

    [c] = consolidados
    assert c.bbox == caixa
    assert c.origem is Origem.VISUAL
    assert c.glifos_absorvidos == 0
    assert c.falhas[0] is falha
    assert [id(f) for f in falhas] == [id(falha)]


def test_bloco_com_falha_so_sobre_texto_nativo_fica_so_na_lista() -> None:
    """O parágrafo nativo está lá; perdem-se o rótulo e uma eventual sobra.
    Um marcador de "conteúdo não extraído" ao lado dele seria alarme falso
    (decisão do usuário, 2026-11-16)."""
    paragrafo = texto_nativo(BoundingBox(50, 100, 500, 130), "Texto do parágrafo.")
    caixa = BoundingBox(48, 98, 502, 132)
    falha = falha_de_bloco(caixa, rotulo="SectionHeader")

    finais, falhas = reconciliar_pagina(
        1, [ObjetoRoteado(paragrafo, Roteamento.NENHUMA)], resultado_ocr([bloco(caixa, rotulo="SectionHeader", falha=falha)])
    )

    [final] = finais
    assert final is paragrafo
    assert final.conteudo == "<p>Texto do parágrafo.</p>"
    assert final.rotulo_semantico is None
    assert final.falhas == []
    assert [id(f) for f in falhas] == [id(falha)]


FALHA_DA_PAGINA = FalhaRegistrada(
    TipoFalha.ERRO_FERRAMENTA,
    None,
    1,
    BoundingBox(0, 0, 612, 792),
    "o OCR devolveu a página sem nenhum bloco, e ela não está em branco",
)


def test_falha_da_pagina_vira_um_objeto_com_os_absorvidos() -> None:
    """Página que o OCR devolveu sem bloco nenhum sem estar em branco
    (servidor em erro persistente; achado da frente D): os objetos que
    dependiam do OCR viram um objeto de falha só, como os de um bloco com
    falha — uma cópia por objeto daria 886 objetos na p.4 do DO (decisão do
    usuário, 2026-11-24)."""
    g1 = objeto(BoundingBox(10, 10, 15, 20))
    g2 = objeto(BoundingBox(300, 400, 310, 410), origem=Origem.VISUAL)

    finais, falhas = reconciliar_pagina(
        1,
        [ObjetoRoteado(g1, Roteamento.ABSORVIDO_OCR), ObjetoRoteado(g2, Roteamento.ABSORVIDO_OCR)],
        resultado_ocr([], falha_da_pagina=FALHA_DA_PAGINA),
    )

    [objeto_da_falha] = finais
    [falha] = falhas
    assert objeto_da_falha.falhas == [falha]
    assert falha is not FALHA_DA_PAGINA
    assert objeto_da_falha.bbox == falha.bbox == BoundingBox(10, 10, 310, 410)
    assert objeto_da_falha.glifos_absorvidos == 2
    assert objeto_da_falha.origem is Origem.NATIVO
    assert objeto_da_falha.conteudo is None
    assert falha.tipo is TipoFalha.ERRO_FERRAMENTA
    assert falha.tentativas is None
    assert falha.mensagem == FALHA_DA_PAGINA.mensagem


def test_pagina_rala_sem_bloco_com_absorvidos_tambem_e_falha_de_pagina() -> None:
    """O critério do Surya (`is_blank_region`, mais de 99% dos pixels quase
    brancos) dá como em branco uma página com um título ou três linhas, e
    `ocr_pagina` não registra falha de página. A Fase 1 ter mandado objetos
    dela ao OCR prova que não está em branco (achado da revisão da frente
    A4, decisão do usuário em 2026-11-24)."""
    g = objeto(BoundingBox(10, 10, 15, 20))

    finais, falhas = reconciliar_pagina(1, [ObjetoRoteado(g, Roteamento.ABSORVIDO_OCR)], resultado_ocr([]))

    [objeto_da_falha] = finais
    [falha] = falhas
    assert objeto_da_falha.falhas == [falha]
    assert falha.tipo is TipoFalha.ERRO_FERRAMENTA
    assert falha.tentativas is None
    assert falha.bbox == g.bbox
    assert falha.mensagem == "o OCR devolveu a página sem nenhum bloco, e ela tem objetos roteados ao OCR"


def test_pagina_sem_bloco_e_sem_absorvido_nao_tem_falha() -> None:
    paragrafo = texto_nativo(BoundingBox(50, 100, 500, 130), "Texto do parágrafo.")

    finais, falhas = reconciliar_pagina(1, [ObjetoRoteado(paragrafo, Roteamento.NENHUMA)], resultado_ocr([]))

    assert [o.falhas for o in finais] == [[]]
    assert falhas == []


def test_falha_da_pagina_sem_absorvido_fica_so_na_lista() -> None:
    paragrafo = texto_nativo(BoundingBox(50, 100, 500, 130), "Texto do parágrafo.")

    finais, falhas = reconciliar_pagina(
        1, [ObjetoRoteado(paragrafo, Roteamento.NENHUMA)], resultado_ocr([], falha_da_pagina=FALHA_DA_PAGINA)
    )

    assert [o.falhas for o in finais] == [[]]
    assert [id(f) for f in falhas] == [id(FALHA_DA_PAGINA)]


def test_cada_falha_aparece_uma_vez_na_lista() -> None:
    """A lista do documento é a soma das falhas anexadas a objetos e das
    falhas do OCR que não chegaram a objeto nenhum, sem repetição — até a
    frente A4 a lista do OCR era copiada inteira, e um bloco com erro
    aparecia como `ERRO_FERRAMENTA` e de novo como `VAZIO` em cada objeto
    sob ele."""
    sob_erro = objeto(BoundingBox(10, 10, 15, 20))
    sob_picture = objeto(BoundingBox(210, 10, 215, 20))
    sem_bloco = objeto(BoundingBox(500, 500, 510, 510))
    paragrafo = texto_nativo(BoundingBox(50, 300, 500, 330), "Texto do parágrafo.")
    caixa_erro = BoundingBox(0, 0, 100, 30)
    caixa_sobre_nativo = BoundingBox(48, 298, 502, 332)
    blocos = [
        bloco(caixa_erro, falha=falha_de_bloco(caixa_erro)),
        bloco(BoundingBox(200, 0, 300, 30), rotulo="Picture", skipped=True),
        bloco(caixa_sobre_nativo, falha=falha_de_bloco(caixa_sobre_nativo, TipoFalha.LOOP)),
    ]
    roteados = [
        ObjetoRoteado(sob_erro, Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(sob_picture, Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(sem_bloco, Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(paragrafo, Roteamento.NENHUMA),
    ]

    finais, falhas = reconciliar_pagina(1, roteados, resultado_ocr(blocos))

    anexadas = [f for o in finais for f in o.falhas]
    assert len({id(f) for f in falhas}) == len(falhas) == 4
    assert {id(f) for f in anexadas} | {id(blocos[2].falha)} == {id(f) for f in falhas}
    assert sorted(f.tipo.name for f in falhas) == ["ERRO_FERRAMENTA", "LOOP", "VAZIO", "VAZIO"]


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


# --- escape de <, > e & do texto nativo (reabertura da Fase 2, frente A3) -----


@pytest.mark.parametrize(
    ("texto", "html"),
    [
        ("Se a<b então c", "<p>Se a&lt;b então c</p>"),
        ("Valor <5 e Tom & Jerry > zero", "<p>Valor &lt;5 e Tom &amp; Jerry &gt; zero</p>"),
        ("<5 itens no estoque", "<p>&lt;5 itens no estoque</p>"),
        ('Aspas "duplas" ficam como estão', '<p>Aspas "duplas" ficam como estão</p>'),
    ],
)
def test_texto_nativo_e_escapado_antes_de_virar_html(texto: str, html: str) -> None:
    """Antes da frente A3, `<` seguido de letra era lido como tag e o resto
    do parágrafo sumia na serialização ("Se a<b então c" virava "Se a"), e
    texto que começava por `<` saía sem `<p>`, tomado por HTML."""
    nativo = texto_nativo(BoundingBox(50, 100, 500, 130), texto)

    finais, _ = reconciliar_pagina(1, [ObjetoRoteado(nativo, Roteamento.NENHUMA)], resultado_ocr([]))

    [final] = finais
    assert final.conteudo == html


def test_titulo_nativo_com_menor_que_sob_heading_do_ocr_nao_sai_duplicado() -> None:
    """O `<` cru dentro do `<h2>` que a reconciliação escreve era lido como
    tag pelo alinhamento, que devolvia "Receita" como sobra: a palavra saía
    de novo, num segundo objeto marcado como OCR."""
    titulo = texto_nativo(BoundingBox(50, 100, 500, 130), "Custo < Receita")
    ocr = resultado_ocr(
        [bloco(BoundingBox(48, 98, 502, 132), conteudo="<h2>Custo &lt; Receita</h2>", rotulo="SectionHeader")]
    )

    finais, _ = reconciliar_pagina(1, [ObjetoRoteado(titulo, Roteamento.NENHUMA)], ocr)

    [final] = finais
    assert final is titulo
    assert final.rotulo_semantico == "SectionHeader"
    assert final.conteudo == "<h2>Custo &lt; Receita</h2>"


def test_paragrafo_nativo_com_menor_que_e_lido_pelo_bloco_que_o_cobre() -> None:
    """Com o texto cru, o alinhamento tomava "<b então c, e Tom & Jerry >"
    por tag: o bloco não explicava o nativo (sem rótulo) e quase todo o
    parágrafo voltava como sobra ("a<b então c, e Tom Jerry"), duplicado."""
    paragrafo = texto_nativo(BoundingBox(50, 100, 500, 130), "Se a<b então c, e Tom & Jerry > zero.")
    ocr = resultado_ocr(
        [
            bloco(
                BoundingBox(48, 98, 502, 132),
                conteudo="<p>Se a&lt;b então c, e Tom &amp; Jerry &gt; zero.</p>",
                rotulo="Text",
            )
        ]
    )

    finais, _ = reconciliar_pagina(1, [ObjetoRoteado(paragrafo, Roteamento.NENHUMA)], ocr)

    [final] = finais
    assert final.rotulo_semantico == "Text"
    assert final.conteudo == "<p>Se a&lt;b então c, e Tom &amp; Jerry &gt; zero.</p>"


def test_sobra_do_ocr_e_escapada_ao_virar_html() -> None:
    """O alinhamento devolve a sobra como palavras sem entidades; embrulhada
    em `<p>` sem escape, "x<y" voltaria a ser tag."""
    paragrafo = texto_nativo(BoundingBox(50, 100, 500, 130), "Se a<b então c.")
    ocr = resultado_ocr(
        [bloco(BoundingBox(48, 98, 502, 132), conteudo="<p>Se a&lt;b então c. Nota: x&lt;y vale.</p>", rotulo="Text")]
    )

    finais, _ = reconciliar_pagina(1, [ObjetoRoteado(paragrafo, Roteamento.NENHUMA)], ocr)

    sobra = next(f for f in finais if f.proveniencia is Proveniencia.OCR)
    assert sobra.conteudo == "<p>Nota: x&lt;y vale.</p>"
    assert paragrafo.conteudo == "<p>Se a&lt;b então c.</p>"


def test_texto_nativo_em_celula_e_escapado() -> None:
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    vetor = objeto(BoundingBox(0, 0, 50, 20))
    vetor.estrutura_tabela = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))
    nativo = texto_nativo(BoundingBox(5, 5, 45, 15), "Valor < 5")
    roteados = [ObjetoRoteado(vetor, Roteamento.PARSER_TABELA), ObjetoRoteado(nativo, Roteamento.NENHUMA)]

    finais, _ = reconciliar_pagina(1, roteados, resultado_ocr([]))

    [tabela] = finais
    assert tabela.estrutura_tabela.celulas[0].conteudo == "<p>Valor &lt; 5</p>"
    assert nativo.proveniencia is Proveniencia.NATIVA


def test_reconciliar_a_mesma_pagina_duas_vezes_nao_escapa_duas_vezes() -> None:
    """O escape não é idempotente (`&` → `&amp;` → `&amp;amp;`); a guarda é
    a proveniência decidida, que todo texto nativo recebe na primeira
    passada — inclusive o que virou célula e não sai como objeto."""
    celula = CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 50, 20))
    vetor = objeto(BoundingBox(0, 0, 50, 20))
    vetor.estrutura_tabela = EstruturaTabela(n_linhas=1, n_colunas=1, celulas=(celula,))
    na_celula = texto_nativo(BoundingBox(5, 5, 45, 15), "A & B")
    paragrafo = texto_nativo(BoundingBox(50, 100, 500, 130), "Tom & Jerry")
    roteados = [
        ObjetoRoteado(vetor, Roteamento.PARSER_TABELA),
        ObjetoRoteado(na_celula, Roteamento.NENHUMA),
        ObjetoRoteado(paragrafo, Roteamento.NENHUMA),
    ]

    reconciliar_pagina(1, roteados, resultado_ocr([]))
    finais, _ = reconciliar_pagina(1, roteados, resultado_ocr([]))

    tabela = next(f for f in finais if f.estrutura_tabela is not None)
    assert tabela.estrutura_tabela.celulas[0].conteudo == "<p>A &amp; B</p>"
    assert paragrafo.conteudo == "<p>Tom &amp; Jerry</p>"


def test_texto_com_proveniencia_ja_decidida_nao_e_escapado_de_novo() -> None:
    """A guarda é "proveniência ainda não decidida", não "não é nativa":
    um objeto de texto que já saiu da Fase 2 como OCR (glifo consolidado,
    `origem=NATIVO`, roteado a `NENHUMA` se o mapa for reclassificado) traz
    HTML do OCR com entidades, que não pode ser escapado de novo."""
    reinjetado = texto_nativo(BoundingBox(50, 100, 500, 130), "<p>Tom &amp; Jerry</p>")
    reinjetado.proveniencia = Proveniencia.OCR

    finais, _ = reconciliar_pagina(1, [ObjetoRoteado(reinjetado, Roteamento.NENHUMA)], resultado_ocr([]))

    [final] = finais
    assert final.conteudo == "<p>Tom &amp; Jerry</p>"


def test_mesmo_objeto_repetido_na_lista_e_escapado_uma_vez() -> None:
    nativo = texto_nativo(BoundingBox(50, 100, 500, 130), "A & B")

    _escapar_texto_nativo([nativo, nativo])

    assert nativo.conteudo == "A &amp; B"


# --- repartição: casos da revisão adversarial da frente A2 ---------------------------


def test_linha_que_invade_a_celula_de_cima_vai_para_a_do_centro() -> None:
    """O ascendente invade a linha de cima da grade; o centro decide, e a
    invasão vertical não conta como atravessar (mutantes "primeira célula
    tocada" e "atravessa em qualquer direção" sobreviviam)."""
    estrutura = grade([0, 100], [0, 20, 40])
    nativo = texto_com_linhas(linha_nativa((5, 18, 60, 30, "segunda")))

    resultado, _ = preencher(estrutura, [nativo])

    assert [c.conteudo for c in resultado.celulas] == [None, "<p>segunda</p>"]


def test_centro_exatamente_na_divisoria_vai_para_a_celula_de_baixo() -> None:
    """Intervalos semiabertos: o centro na divisória pertence à célula que
    começa nela."""
    estrutura = grade([0, 100], [0, 20, 40])
    nativo = texto_com_linhas(linha_nativa((5, 15, 60, 25, "meio")))

    resultado, _ = preencher(estrutura, [nativo])

    assert [c.conteudo for c in resultado.celulas] == [None, "<p>meio</p>"]


@pytest.mark.parametrize(
    ("borda", "esperado"),
    [(100.05, ["<p>Item 1</p>", None]), (100.15, [None, None])],
    ids=["invade-dentro-do-piso", "invade-alem-do-piso"],
)
def test_piso_de_ruido_decide_se_a_linha_atravessa(borda, esperado) -> None:
    """Até 0,1 pt na célula vizinha é ruído de coordenada: a linha fica
    inteira na sua célula. Além disso ela atravessa, desce às palavras, e a
    palavra que atravessa deixa o bloco de fora."""
    estrutura = grade([0, 100, 200], [0, 20])
    nativo = texto_com_linhas(linha_nativa((10, 5, 60, 15, "Item"), (65, 5, borda, 15, "1")))

    resultado, _ = preencher(estrutura, [nativo])

    assert [c.conteudo for c in resultado.celulas] == esperado


def test_remanescente_por_palavra_leva_so_as_palavras_de_fora() -> None:
    """O caso real do "D" de "Dezembro" na p.47 do manual: a linha de
    cabeçalho atravessa as colunas e desce às palavras, e só a palavra fora
    da grade fica no objeto, com as linhas remontadas com ela."""
    tabela = ObjetoGeometrico(bbox=BoundingBox(0, 0, 100, 20), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)
    tabela.estrutura_tabela = grade([0, 50, 100], [0, 20])
    cabecalho = texto_com_linhas(linha_nativa((10, 5, 40, 15, "Jan"), (60, 5, 90, 15, "Fev"), (120, 5, 125, 15, "D")))

    finais, _ = reconciliar_pagina(
        1, [ObjetoRoteado(tabela, Roteamento.PARSER_TABELA), ObjetoRoteado(cabecalho, Roteamento.NENHUMA)], resultado_ocr([])
    )

    assert [c.conteudo for c in tabela.estrutura_tabela.celulas] == ["<p>Jan</p>", "<p>Fev</p>"]
    [resto] = [o for o in finais if o is cabecalho]
    assert resto.conteudo == "<p>D</p>"
    assert [(linha.texto, [p.texto for p in linha.palavras]) for linha in resto.linhas] == [("D", ["D"])]
    assert resto.bbox == BoundingBox(120, 5, 125, 15)


def test_remanescente_e_escapado() -> None:
    """As linhas são texto cru; o remanescente sai escapado como o resto do
    texto nativo (frente A3) — sem isso "a<b" viraria tag na Fase 3."""
    tabela = ObjetoGeometrico(bbox=BoundingBox(0, 0, 100, 20), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)
    tabela.estrutura_tabela = grade([0, 100], [0, 20])
    nativo = texto_com_linhas(linha_nativa((5, 5, 40, 15, "dentro")), linha_nativa((5, 40, 30, 50, "a<b"), (35, 40, 45, 50, "&")))

    finais, _ = reconciliar_pagina(
        1, [ObjetoRoteado(tabela, Roteamento.PARSER_TABELA), ObjetoRoteado(nativo, Roteamento.NENHUMA)], resultado_ocr([])
    )

    [resto] = [o for o in finais if o is nativo]
    assert resto.conteudo == "<p>a&lt;b &amp;</p>"


def test_tabela_dentro_de_celula_de_outra_recebe_o_proprio_texto() -> None:
    """A palavra da tabela de dentro toca uma célula de cada tabela: não
    atravessa nada, e vai para a menor célula que contém o seu centro
    (somadas, as duas tabelas saíam vazias; revisão da frente A2)."""
    externa = grade([0, 200], [0, 200])
    interna = grade([50, 100, 150], [50, 150])
    nativo = texto_com_linhas(linha_nativa((60, 95, 80, 105, "I00"), (110, 95, 130, 105, "I01")))

    reparticao = _repartir_texto_nativo([externa, interna], [nativo])

    assert _estrutura_preenchida(0, externa, reparticao).celulas[0].conteudo is None
    assert [c.conteudo for c in _estrutura_preenchida(1, interna, reparticao).celulas] == ["<p>I00</p>", "<p>I01</p>"]
    assert reparticao.consumidos == {id(nativo)}


def test_bloco_parcial_e_rotulado_pelo_texto_que_ficou_de_fora() -> None:
    """Com o OCR real da p.44 do manual, o bloco do OCR lê só "Preenchido
    por:", e o bloco nativo fundido também tem o último item da tabela:
    pelo texto inteiro o rótulo não passava (revisão da frente A2)."""
    tabela = ObjetoGeometrico(bbox=BoundingBox(0, 0, 200, 20), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)
    tabela.estrutura_tabela = grade([0, 200], [0, 20])
    bloco_nativo = texto_com_linhas(
        linha_nativa((5, 5, 60, 15, "7.2"), (65, 5, 120, 15, "preposto")),
        linha_nativa((5, 40, 70, 50, "Preenchido"), (73, 40, 90, 50, "por:")),
    )
    rotulo = bloco(BoundingBox(3, 38, 95, 52), conteudo="<p>Preenchido por:</p>", rotulo="Text")

    finais, _ = reconciliar_pagina(
        1,
        [ObjetoRoteado(tabela, Roteamento.PARSER_TABELA), ObjetoRoteado(bloco_nativo, Roteamento.NENHUMA)],
        resultado_ocr([rotulo]),
    )

    [resto] = [o for o in finais if o is bloco_nativo]
    assert resto.rotulo_semantico == "Text"
    assert resto.conteudo == "<p>Preenchido por:</p>"
    assert [o for o in finais if o.proveniencia is Proveniencia.OCR] == []


def test_ordem_na_celula_segue_as_unidades_que_estao_nela() -> None:
    """O bloco A começa na célula de cima e continua na de baixo, abaixo do
    bloco B: na célula de baixo, B vem antes (antes da revisão, a ordem era
    pela caixa do bloco inteiro)."""
    estrutura = grade([0, 100], [0, 20, 60])
    bloco_a = texto_com_linhas(linha_nativa((5, 5, 40, 15, "A1")), linha_nativa((5, 45, 40, 55, "A2")))
    bloco_b = texto_com_linhas(linha_nativa((5, 25, 40, 35, "B")))

    resultado, _ = preencher(estrutura, [bloco_a, bloco_b])

    assert [c.conteudo for c in resultado.celulas] == ["<p>A1</p>", "<p>B</p><p>A2</p>"]


def test_texto_nativo_reconciliado_aceita_replace() -> None:
    """A invariante das linhas vale na saída da Fase 1; depois da
    reconciliação o conteúdo é HTML, e `dataclasses.replace` não pode
    quebrar (armadilha para o item 11 da Fase 3; revisão da frente A2)."""
    import dataclasses

    nativo = texto_com_linhas(linha_nativa((5, 5, 40, 15, "a<b")))
    [final], _ = reconciliar_pagina(1, [ObjetoRoteado(nativo, Roteamento.NENHUMA)], resultado_ocr([]))

    copia = dataclasses.replace(final)
    assert copia.conteudo == "<p>a&lt;b</p>"
