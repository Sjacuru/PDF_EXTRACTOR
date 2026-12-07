"""Testes do parser de tabela da Fase 2 (item 3).

Cobre `forma_grade` (movida de `classificacao.py` durante o item 3, para
existir uma única definição de "isto é uma grade" compartilhada entre
classificação e reconstrução) e `reconstruir_tabela`, inclusive detecção de
célula mesclada.

Os casos de regressão usam números medidos contra documentos reais:
`Cinco_Pag_teste_inicial..pdf` (dois falsos positivos da heurística anterior)
e o Anexo D do manual de 48 páginas (tabela majoritariamente mesclada, que
motivou a própria existência da detecção de mescla). A reabertura da Fase 2
acrescentou os casos de sombreado (manual, p.38 e p.43) e um título sobre
barra do Diário Oficial, com as coordenadas reais dos desenhos.
"""

import pytest

from pdf_extractor.modelos import BoundingBox
from pdf_extractor.fase2.tabela import TOLERANCIA_COLAPSO, forma_grade, reconstruir_tabela


def grade_de_tracos(
    x0: float, y0: float, largura: float, altura: float, linhas: int, colunas: int
) -> list[BoundingBox]:
    """Gera os traços de uma grade completa: `linhas+1` horizontais e
    `colunas+1` verticais, todos atravessando de ponta a ponta.

    Traços degenerados (espessura zero), como o PyMuPDF devolve para linhas
    retas puras em `get_drawings()`.
    """
    horizontais = [
        BoundingBox(x0, y0 + i * altura / linhas, x0 + largura, y0 + i * altura / linhas)
        for i in range(linhas + 1)
    ]
    verticais = [
        BoundingBox(x0 + j * largura / colunas, y0, x0 + j * largura / colunas, y0 + altura)
        for j in range(colunas + 1)
    ]
    return horizontais + verticais


def hastes_de_letras(bbox: BoundingBox, quantidade: int) -> list[BoundingBox]:
    """Traços curtos e verticais, como os contornos de haste de letra."""
    return [
        BoundingBox(bbox.x0 + 5 + i * 3, bbox.y0 + 10, bbox.x0 + 5 + i * 3, bbox.y0 + 20)
        for i in range(quantidade)
    ]


# --- forma_grade: casos básicos --------------------------------------------


def test_grade_2x2_e_reconhecida() -> None:
    assert forma_grade(grade_de_tracos(0, 0, 100, 60, linhas=2, colunas=2)) is True


def test_tabela_de_uma_linha_deixa_de_ser_reconhecida() -> None:
    """Custo aceito da regra simétrica: 1 linha x 2 colunas dá 2 fronteiras
    horizontais, e o limiar agora exige >=3 nas duas direções — não mais
    '>=3 em alguma direção'.

    Aceito deliberadamente: o viés fica do lado de classificar tabela como
    texto (o OCR de página inteira cobre o conteúdo de qualquer forma), não
    do lado oposto — que foi o que produziu o caso espelhado abaixo.
    """
    assert forma_grade(grade_de_tracos(0, 0, 100, 30, linhas=1, colunas=2)) is False


def test_caso_espelhado_lista_com_bordas_nao_e_tabela() -> None:
    """O motivo real da regra ser simétrica: uma lista com borda esquerda e
    direita (1 coluna, várias linhas) tem tantos cruzamentos quanto uma
    tabela pequena, e só o limiar assimétrico ('>=3 em alguma direção')
    deixava passar. Rejeitado corretamente pela regra simétrica."""
    esquerda = [BoundingBox(0, 0, 0, 120)]
    direita = [BoundingBox(200, 0, 200, 120)]
    horizontais = [BoundingBox(0, y, 200, y) for y in (0, 20, 40, 60, 80, 100, 120)]

    assert forma_grade(esquerda + direita + horizontais) is False


def test_retangulo_simples_nao_e_tabela() -> None:
    """Moldura decorativa: 2 horizontais x 2 verticais, cruzando só nos 4
    cantos — 4 cruzamentos, abaixo do mínimo de 6."""
    moldura = grade_de_tracos(0, 0, 100, 50, linhas=1, colunas=1)

    assert len(moldura) == 4
    assert forma_grade(moldura) is False


def test_lista_vazia_nao_e_grade() -> None:
    assert forma_grade([]) is False


def test_so_horizontais_nao_e_grade() -> None:
    traços = [BoundingBox(0, y, 100, y) for y in (0, 10, 20, 30)]
    assert forma_grade(traços) is False


def test_blocos_sem_orientacao_dominante_nao_contam() -> None:
    """Quadrados e pontos não são retas em direção alguma."""
    quadrados = [BoundingBox(x, x, x + 10, x + 10) for x in range(0, 50, 10)]
    ponto = [BoundingBox(5, 5, 5, 5)]
    assert forma_grade(quadrados + ponto) is False


# --- Regressão: os dois falsos positivos reais do PDF de glifo vetorial ---


def test_caixa_de_citacao_com_texto_dentro_nao_e_tabela() -> None:
    """Falso positivo real (Cinco_Pag_teste_inicial..pdf, pág. 2): borda +
    148 glifos, detectado pela primeira heurística como 'tabela com 152
    retas'. É uma caixa de citação com texto dentro."""
    bbox = BoundingBox(111, 344, 525, 433)
    borda = grade_de_tracos(111, 344, 414, 89, linhas=1, colunas=1)
    traços = borda + hastes_de_letras(bbox, 148)

    assert len(traços) == 152
    assert forma_grade(traços) is False


def test_titulo_com_barra_de_fundo_nao_e_tabela() -> None:
    """Falso positivo real (mesmo PDF, pág. 3): título de seção sobre barra
    colorida, detectado pela primeira heurística como 'tabela com 81
    retas'.

    Coordenadas reais dos 9 traços orientados do objeto (os outros 72 são
    contornos de letra sem orientação dominante). A barra são dois
    retângulos de 16 pt empilhados: contadas as duas arestas de cada um
    (regra medida e reprovada na reabertura da Fase 2), dariam três
    fronteiras horizontais e o título viraria grade; pelo centro, como
    antes da reabertura, davam duas. Pela regra atual nenhuma das duas é
    traço — são área preenchida — e não sobra fronteira horizontal alguma.
    """
    barra = [
        BoundingBox(104.52, 347.52, 521.16, 363.96),
        BoundingBox(104.52, 363.96, 521.16, 380.28),
    ]
    hastes = [
        BoundingBox(214.8, 351.6, 216.6, 359.52),
        BoundingBox(304.2, 351.6, 306.0, 359.52),
        BoundingBox(411.72, 351.6, 413.52, 359.52),
        BoundingBox(487.8, 351.6, 489.6, 359.52),
        BoundingBox(142.2, 368.28, 144.0, 376.2),
        BoundingBox(245.52, 368.28, 247.32, 376.2),
        BoundingBox(270.36, 368.28, 272.16, 376.2),
    ]
    traços = barra + hastes

    assert forma_grade(traços) is False
    assert reconstruir_tabela(traços) is None


def test_titulo_sobre_barra_do_diario_oficial_nao_e_tabela() -> None:
    """Falso positivo real do Diário Oficial (p.3, "ATOS DO PREFEITO";
    `docs/Testes_PDF/DO_paginas_teste.pdf`), um dos quatro títulos de seção
    que a classificação mandava ao parser antes da reabertura da Fase 2.

    Os 17 traços orientados reais do objeto: dez segmentos do contorno da
    caixa (degenerados), o fundo cinza (24 pt de altura), o sublinhado
    preto (2,4 pt), a haste de um "I" e quatro marcas mínimas. Pelo centro,
    o fundo dava a terceira fronteira horizontal (o centro do sublinhado
    colapsa na base da caixa), a haste e uma das marcas davam a segunda e a
    terceira de quatro verticais, e havia 8 cruzamentos: grade. Pela regra
    atual o fundo é área, sobram duas fronteiras horizontais (topo e base
    da caixa) e não há grade. O sublinhado não decide nada aqui.
    """
    traços = [
        BoundingBox(33.05, 145.51, 298.5, 169.55),  # fundo cinza
        BoundingBox(86.04, 169.44, 245.52, 171.84),  # sublinhado preto, 2,4 pt
        BoundingBox(32.57, 145.51, 86.07, 145.51),
        BoundingBox(86.07, 145.51, 245.36, 145.51),
        BoundingBox(245.36, 145.51, 298.86, 145.51),
        BoundingBox(33.05, 145.99, 33.05, 167.27),
        BoundingBox(33.05, 167.27, 33.05, 169.19),
        BoundingBox(298.5, 145.99, 298.5, 167.27),
        BoundingBox(298.5, 167.27, 298.5, 169.19),
        BoundingBox(32.57, 169.55, 86.07, 169.55),
        BoundingBox(86.07, 169.55, 245.36, 169.55),
        BoundingBox(245.36, 169.55, 298.86, 169.55),
        BoundingBox(122.4, 152.64, 123.96, 160.32),  # haste do "I"
        BoundingBox(168.36, 167.28, 168.48, 167.88),
        BoundingBox(59.28, 170.52, 59.76, 170.64),
        BoundingBox(86.04, 170.52, 86.52, 170.64),
        BoundingBox(271.68, 170.52, 272.16, 170.64),
    ]

    assert forma_grade(traços) is False


# --- sombreado não é traço (reabertura da Fase 2) ---------------------------


def borda_desenhada_celula_a_celula(
    xs: list[float],
    ys: list[float],
    espessura: float,
    espessuras_verticais: list[float] | None = None,
    espessuras_horizontais: list[float] | None = None,
) -> list[BoundingBox]:
    """Bordas de tabela como o PDF do manual as traz: retângulos
    preenchidos, um segmento horizontal por célula, um quadradinho em cada
    canto e um segmento vertical por linha.

    `xs` e `ys` são as posições das bordas (canto superior esquerdo de cada
    uma), na ordem; com `espessura` uniforme, reproduz exatamente os
    desenhos medidos nas páginas 38 e 43 do manual. As listas opcionais dão
    a espessura de cada borda vertical (por índice de `xs`) e horizontal
    (por índice de `ys`), para moldura ou separador mais grossos.
    """
    tx = espessuras_verticais or [espessura] * len(xs)
    ty = espessuras_horizontais or [espessura] * len(ys)
    caixas = []
    for i, y in enumerate(ys):
        for j, x in enumerate(xs):
            caixas.append(BoundingBox(x, y, x + tx[j], y + ty[i]))
        for j in range(len(xs) - 1):
            caixas.append(BoundingBox(xs[j] + tx[j], y, xs[j + 1], y + ty[i]))
    for i in range(len(ys) - 1):
        for j, x in enumerate(xs):
            caixas.append(BoundingBox(x, ys[i] + ty[i], x + tx[j], ys[i + 1]))
    return caixas


def test_sombreado_da_celula_e_da_linha_de_texto_nao_vira_fronteira() -> None:
    """Caso real: as três primeiras linhas da tabela do Anexo B (manual,
    p.38), bordas de 0,48 pt. As duas primeiras são sombreadas, e o Word
    desenha o sombreado em dois retângulos por célula: o interior da célula,
    entre as bordas, e a caixa da linha de texto, recuada 3 pt e com a base
    3 pt acima da borda de baixo.

    Antes da reabertura da Fase 2 cada linha sombreada ganhava uma
    fronteira no centro da caixa da linha de texto (80,28 e 94,68 pt),
    e a tabela saía com 5 linhas em vez de 3.
    """
    bordas = borda_desenhada_celula_a_celula([58.8, 565.44], [74.4, 88.8, 103.44, 118.8], 0.48)
    sombreado = [
        BoundingBox(59.52, 74.88, 565.44, 88.8),  # interior da célula
        BoundingBox(62.4, 74.88, 562.32, 85.68),  # caixa da linha de texto
        BoundingBox(59.52, 89.28, 565.44, 103.44),
        BoundingBox(62.4, 89.28, 562.32, 100.08),
    ]

    estrutura = reconstruir_tabela(bordas + sombreado)

    assert estrutura is not None
    assert (estrutura.n_linhas, estrutura.n_colunas) == (3, 1)
    assert [round(c.bbox.y0, 2) for c in estrutura.celulas] == [74.64, 89.04, 103.68]
    assert all(c.rowspan == 1 and c.colspan == 1 for c in estrutura.celulas)


def test_linha_sombreada_de_varias_colunas_nao_gera_fatia_nem_rowspan() -> None:
    """Caso real: cabeçalho, linha de seção "1 Início dos serviços" e
    primeira linha de dados do checklist G1 (manual, p.43), bordas de
    0,96 pt, quatro colunas. Na linha de seção cada célula tem o interior
    sombreado e a caixa da linha de texto; nas colunas Sim/Não/NA e
    Observação a caixa da linha fica 2,2 pt mais baixa que nas outras duas.

    Antes da reabertura da Fase 2 isso dava duas fronteiras fantasmas no
    meio da linha de seção (179,64 e 181,8 pt) — duas linhas-fatia e
    `rowspan` espúrio. Agora: 3 linhas, 4 colunas, nenhuma mescla.
    """
    bordas = borda_desenhada_celula_a_celula(
        [102.0, 127.92, 400.8, 461.28, 521.76], [155.52, 171.36, 187.2, 210.0], 0.96
    )
    sombreado = [
        BoundingBox(103.2, 172.32, 128.16, 187.2),  # interiores das quatro células
        BoundingBox(128.64, 172.32, 400.8, 187.2),
        BoundingBox(401.28, 172.32, 461.28, 187.2),
        BoundingBox(461.76, 172.32, 521.76, 187.2),
        BoundingBox(105.84, 174.24, 125.28, 185.04),  # caixas das linhas de texto
        BoundingBox(131.76, 174.24, 398.16, 185.04),
        BoundingBox(404.64, 176.4, 458.4, 187.2),
        BoundingBox(465.12, 176.4, 518.88, 187.2),
    ]
    traços = bordas + sombreado

    estrutura = reconstruir_tabela(traços)

    assert forma_grade(traços) is True
    assert estrutura is not None
    assert (estrutura.n_linhas, estrutura.n_colunas) == (3, 4)
    assert len(estrutura.celulas) == 12
    assert all(c.rowspan == 1 and c.colspan == 1 for c in estrutura.celulas)


def test_sombreado_de_coluna_nao_vira_fronteira_vertical() -> None:
    """A regra vale nas duas direções: o interior sombreado de uma célula
    numa coluna estreita e alta (11 x 59 pt) e a caixa do texto dentro dele
    são retângulos verticais, e pelo centro abriam uma coluna fantasma."""
    xs = [50.0, 62.0, 250.0, 350.0]
    ys = [100.0, 160.0, 220.0, 280.0]
    grade = [BoundingBox(xs[0], y, xs[-1], y) for y in ys] + [BoundingBox(x, ys[0], x, ys[-1]) for x in xs]
    sombreado = [BoundingBox(50.5, 100.5, 61.5, 159.5), BoundingBox(53.0, 105.0, 59.0, 155.0)]

    estrutura = reconstruir_tabela(grade + sombreado)

    assert estrutura is not None
    assert (estrutura.n_linhas, estrutura.n_colunas) == (3, 3)
    assert all(c.rowspan == 1 and c.colspan == 1 for c in estrutura.celulas)


def test_sombreado_de_celula_mesclada_nao_parte_a_celula() -> None:
    """A regra vale também na detecção de mescla (`_tem_traco_horizontal`),
    não só no cálculo das fronteiras: o interior sombreado de uma célula
    mesclada de duas linhas tem o centro exatamente sobre a fronteira entre
    elas (que existe, vinda da coluna da direita), e pelo centro contava
    como divisória e partia a célula."""
    traços = [
        BoundingBox(50.0, 100.0, 350.0, 100.0),
        BoundingBox(50.0, 140.0, 350.0, 140.0),
        BoundingBox(50.0, 160.0, 350.0, 160.0),
        BoundingBox(250.0, 120.0, 350.0, 120.0),  # divisória só na coluna da direita
        BoundingBox(50.0, 100.0, 50.0, 160.0),
        BoundingBox(250.0, 100.0, 250.0, 160.0),
        BoundingBox(350.0, 100.0, 350.0, 160.0),
        BoundingBox(50.5, 100.5, 249.5, 139.5),  # interior sombreado da célula mesclada, centro y=120
    ]

    estrutura = reconstruir_tabela(traços)

    assert estrutura is not None
    assert (estrutura.n_linhas, estrutura.n_colunas) == (3, 2)
    primeira = next(c for c in estrutura.celulas if (c.linha, c.coluna) == (0, 0))
    assert primeira.rowspan == 2


def _grade_de_retangulos_unicos(espessura: float) -> list[BoundingBox]:
    """Grade 3x3 de 300x90 pt com cada borda desenhada como um único
    retângulo preenchido de `espessura`, de ponta a ponta."""
    caixas = []
    for i in range(4):
        y = i * 30.0
        caixas.append(BoundingBox(0, y, 300, y + espessura))
    for j in range(4):
        x = j * 100.0
        caixas.append(BoundingBox(x, 0, x + espessura, 90 + espessura))
    return caixas


def test_borda_com_espessura_ate_a_tolerancia_conta_como_traco() -> None:
    """Fronteira da regra: um retângulo é linha enquanto sua espessura não
    passa de `TOLERANCIA_COLAPSO` (as duas arestas caem na mesma
    fronteira)."""
    estrutura = reconstruir_tabela(_grade_de_retangulos_unicos(TOLERANCIA_COLAPSO))

    assert forma_grade(_grade_de_retangulos_unicos(TOLERANCIA_COLAPSO)) is True
    assert estrutura is not None
    assert (estrutura.n_linhas, estrutura.n_colunas) == (3, 3)


def test_limitacao_borda_mais_grossa_que_a_tolerancia_deixa_de_ser_traco() -> None:
    """Limitação declarada em `_orientacao`: borda mais grossa que
    `TOLERANCIA_COLAPSO` desenhada como um único retângulo é tratada como
    área, e a tabela não é reconhecida — a estrutura se perde sem aviso,
    o texto não (DAN-0004). Este teste fixa o comportamento; se um dia ele
    mudar, a limitação mudou."""
    traços = _grade_de_retangulos_unicos(TOLERANCIA_COLAPSO + 0.01)

    assert forma_grade(traços) is False
    assert reconstruir_tabela(traços) is None


_XS_4_COLUNAS = [50.0, 150.0, 250.0, 350.0, 450.0]
_YS_4_LINHAS = [100.0, 120.0, 140.0, 160.0, 180.0]


def test_limitacao_moldura_externa_grossa_encolhe_a_grade_para_o_miolo() -> None:
    """Limitação declarada em `_orientacao`: moldura externa de 2,25 pt (uma
    das espessuras de borda que o Word oferece) sobre bordas internas de
    0,48 pt, desenhada célula a célula. A grade certa é 4x4; a regra atual
    só enxerga o miolo de bordas finas e devolve 2x2 — o texto da primeira
    e da última linha e coluna fica fora da tabela, como parágrafo. Antes da
    reabertura da Fase 2 este caso saía 4x4."""
    moldura = [2.25, 0.48, 0.48, 0.48, 2.25]
    traços = borda_desenhada_celula_a_celula(
        _XS_4_COLUNAS, _YS_4_LINHAS, 0.48, espessuras_verticais=moldura, espessuras_horizontais=moldura
    )

    estrutura = reconstruir_tabela(traços)

    assert forma_grade(traços) is True
    assert estrutura is not None
    assert (estrutura.n_linhas, estrutura.n_colunas) == (2, 2)


def test_limitacao_separador_grosso_funde_as_duas_linhas_que_separa() -> None:
    """Limitação declarada em `_orientacao`: separador de 2,25 pt sob a
    primeira linha, resto das bordas de 0,48 pt. A grade certa é 4x3; a
    regra atual perde a fronteira do separador e devolve 3x3, com o
    cabeçalho e a primeira linha de dados na mesma linha de células. Antes
    da reabertura da Fase 2 este caso saía 4x3."""
    traços = borda_desenhada_celula_a_celula(
        _XS_4_COLUNAS[:4],
        _YS_4_LINHAS,
        0.48,
        espessuras_horizontais=[0.48, 2.25, 0.48, 0.48, 0.48],
    )

    estrutura = reconstruir_tabela(traços)

    assert estrutura is not None
    assert (estrutura.n_linhas, estrutura.n_colunas) == (3, 3)
    assert round(estrutura.celulas[0].bbox.y1, 2) == 140.24


def test_tabela_de_verdade_sobrevive_ao_filtro_de_glifos() -> None:
    bbox = BoundingBox(50, 190, 300, 290)
    grade = grade_de_tracos(50, 190, 250, 100, linhas=3, colunas=3)

    assert forma_grade(grade) is True


def test_tabela_com_glifos_dentro_continua_sendo_tabela() -> None:
    """Caso combinado: grade real + texto vetorial nas células."""
    bbox = BoundingBox(50, 190, 300, 290)
    traços = grade_de_tracos(50, 190, 250, 100, linhas=3, colunas=3) + hastes_de_letras(
        bbox, 60
    )

    assert forma_grade(traços) is True


# --- reconstruir_tabela: grade simples --------------------------------------


def test_grade_2x2_reconstroi_quatro_celulas_sem_mescla() -> None:
    traços = grade_de_tracos(0, 0, 100, 60, linhas=2, colunas=2)

    estrutura = reconstruir_tabela(traços)

    assert estrutura is not None
    assert estrutura.n_linhas == 2
    assert estrutura.n_colunas == 2
    assert len(estrutura.celulas) == 4
    assert all(c.colspan == 1 and c.rowspan == 1 for c in estrutura.celulas)


def test_celulas_da_grade_tem_bbox_correta() -> None:
    traços = grade_de_tracos(0, 0, 100, 60, linhas=2, colunas=2)

    estrutura = reconstruir_tabela(traços)

    celula_00 = next(c for c in estrutura.celulas if (c.linha, c.coluna) == (0, 0))
    assert celula_00.bbox == BoundingBox(0, 0, 50, 30)

    celula_11 = next(c for c in estrutura.celulas if (c.linha, c.coluna) == (1, 1))
    assert celula_11.bbox == BoundingBox(50, 30, 100, 60)


def test_grade_insuficiente_devolve_none() -> None:
    """Traços que não chegam a formar grade reconstruível (aqui, deixados
    para trás de propósito pelo chamador) não produzem tabela 0x0 silenciosa."""
    assert reconstruir_tabela([]) is None
    assert reconstruir_tabela([BoundingBox(0, 0, 100, 0)]) is None


# --- reconstruir_tabela: células mescladas ---------------------------------
#
# Estes casos espelham o Anexo D do manual (página 40): título, "Contrato
# n°:" e as 7 instruções atravessam as 8 colunas da tabela sem divisória
# vertical alguma. A primeira versão da heurística de grade (exigir que o
# traço cubra >=50% da bbox do objeto) tinha falso NEGATIVO justamente aqui:
# como as verticais só existem na faixa de dados, elas não atravessavam a
# bbox inteira do grupo (inflada por desenhos decorativos fundidos ao mesmo
# componente conectado) e a tabela inteira deixava de ser vista como grade.


def _grade_com_cabecalho_mesclado() -> list[BoundingBox]:
    """3 colunas x 3 linhas; a linha 0 (índice 0) não tem nenhuma vertical
    interna — é uma única célula mesclada atravessando as 3 colunas."""
    fronteiras_v = [0, 40, 80, 120]
    fronteiras_h = [0, 20, 50, 80]

    horizontais = [BoundingBox(0, y, 120, y) for y in fronteiras_h]
    verticais_bordas = [BoundingBox(x, 0, x, 80) for x in (fronteiras_v[0], fronteiras_v[-1])]
    # Verticais internas só abaixo de y=20 (fora da faixa do cabeçalho).
    verticais_internas = [
        BoundingBox(x, 20, x, 80) for x in fronteiras_v[1:-1]
    ]
    return horizontais + verticais_bordas + verticais_internas


def test_linha_mesclada_vira_uma_celula_com_colspan() -> None:
    traços = _grade_com_cabecalho_mesclado()

    estrutura = reconstruir_tabela(traços)

    assert estrutura is not None
    assert estrutura.n_linhas == 3
    assert estrutura.n_colunas == 3

    celulas_linha_0 = [c for c in estrutura.celulas if c.linha == 0]
    assert len(celulas_linha_0) == 1, "cabeçalho mesclado deve virar uma única célula"
    assert celulas_linha_0[0].coluna == 0
    assert celulas_linha_0[0].colspan == 3
    assert celulas_linha_0[0].rowspan == 1
    assert celulas_linha_0[0].bbox == BoundingBox(0, 0, 120, 20)


def test_linhas_nao_mescladas_continuam_normais() -> None:
    traços = _grade_com_cabecalho_mesclado()

    estrutura = reconstruir_tabela(traços)

    celulas_linha_1 = [c for c in estrutura.celulas if c.linha == 1]
    celulas_linha_2 = [c for c in estrutura.celulas if c.linha == 2]

    assert len(celulas_linha_1) == 3
    assert len(celulas_linha_2) == 3
    assert all(c.colspan == 1 and c.rowspan == 1 for c in celulas_linha_1 + celulas_linha_2)


def _grade_com_coluna_mesclada() -> list[BoundingBox]:
    """Espelho vertical do caso anterior: uma coluna sem divisória
    horizontal interna, mesclando as 3 linhas."""
    fronteiras_v = [0, 20, 50, 80]
    fronteiras_h = [0, 40, 80, 120]

    verticais = [BoundingBox(x, 0, x, 120) for x in fronteiras_v]
    horizontais_bordas = [
        BoundingBox(0, y, 80, y) for y in (fronteiras_h[0], fronteiras_h[-1])
    ]
    horizontais_internas = [
        BoundingBox(20, y, 80, y) for y in fronteiras_h[1:-1]
    ]
    return verticais + horizontais_bordas + horizontais_internas


def _grade_com_divisorias_fatiadas_por_coluna() -> list[BoundingBox]:
    """Mesma grade 3x3 de `test_grade_2x2_reconstroi...`, mas cada divisória
    horizontal é desenhada como 3 segmentos curtos (um por coluna) com uma
    lacuna de 0.5pt entre eles, em vez de um traço contínuo.

    Reproduz o padrão real medido no manual (Anexo D, página 40): o
    PyMuPDF devolveu a divisória sob o cabeçalho da tabela como 7 segmentos
    separados, um por coluna, não uma linha só. A primeira versão de
    `_tem_traco_horizontal` exigia um traço único cobrindo o intervalo
    inteiro e nunca encontrava essa divisória — fundia linhas que no PDF
    original são distintas.
    """
    fronteiras_v = [0, 40, 80, 120]
    fronteiras_h = [0, 30, 60]
    lacuna = 0.5

    verticais = [BoundingBox(x, 0, x, 60) for x in fronteiras_v]
    horizontais_fatiadas = [
        BoundingBox(fronteiras_v[j] + (lacuna if j > 0 else 0), y, fronteiras_v[j + 1], y)
        for y in fronteiras_h
        for j in range(3)
    ]
    return verticais + horizontais_fatiadas


def test_divisoria_fatiada_por_coluna_nao_e_confundida_com_mescla() -> None:
    """FIXA O BUG ENCONTRADO NA VALIDAÇÃO CONTRA O MANUAL REAL: a versão
    anterior de _tem_traco_horizontal exigia um traço contínuo cobrindo a
    largura inteira e, com a divisória fatiada, nunca a encontrava —
    fundindo as duas linhas por engano."""
    traços = _grade_com_divisorias_fatiadas_por_coluna()

    estrutura = reconstruir_tabela(traços)

    assert estrutura is not None
    assert estrutura.n_linhas == 2
    assert estrutura.n_colunas == 3
    assert len(estrutura.celulas) == 6, "6 células distintas, nenhuma mesclada"
    assert all(c.colspan == 1 and c.rowspan == 1 for c in estrutura.celulas)


def test_coluna_mesclada_vira_uma_celula_com_rowspan() -> None:
    traços = _grade_com_coluna_mesclada()

    estrutura = reconstruir_tabela(traços)

    assert estrutura is not None
    celulas_coluna_0 = [c for c in estrutura.celulas if c.coluna == 0]
    assert len(celulas_coluna_0) == 1, "coluna mesclada deve virar uma única célula"
    assert celulas_coluna_0[0].linha == 0
    assert celulas_coluna_0[0].rowspan == 3
    assert celulas_coluna_0[0].colspan == 1


# --- reconstruir_tabela: regiões órfãs (bbox maior que a grade) -----------


def test_sem_bbox_orfaos_fica_vazio() -> None:
    traços = grade_de_tracos(0, 0, 100, 60, linhas=2, colunas=2)

    estrutura = reconstruir_tabela(traços)

    assert estrutura.orfaos == ()


def test_bbox_igual_a_grade_nao_gera_orfao() -> None:
    traços = grade_de_tracos(0, 0, 100, 60, linhas=2, colunas=2)

    estrutura = reconstruir_tabela(traços, bbox=BoundingBox(0, 0, 100, 60))

    assert estrutura.orfaos == ()


def test_bbox_maior_a_direita_vira_regiao_orfa() -> None:
    """Caso real: página 47 do manual — a grade reconstruída termina em
    x=728.5pt, mas a bbox do objeto (inflada por desenhos fundidos ao
    mesmo componente conectado) vai até x=745pt, onde está o 'D' de
    'Dezembro' truncado no PDF original."""
    traços = grade_de_tracos(0, 0, 100, 60, linhas=2, colunas=2)

    estrutura = reconstruir_tabela(traços, bbox=BoundingBox(0, 0, 117, 60))

    assert len(estrutura.orfaos) == 1
    assert estrutura.orfaos[0] == BoundingBox(100, 0, 117, 60)


def test_bbox_maior_dos_quatro_lados_gera_quatro_orfaos() -> None:
    traços = grade_de_tracos(50, 50, 100, 60, linhas=2, colunas=2)

    estrutura = reconstruir_tabela(traços, bbox=BoundingBox(30, 30, 170, 130))

    assert len(estrutura.orfaos) == 4


def test_diferenca_dentro_da_tolerancia_nao_vira_orfao() -> None:
    """Ruído de ponto flutuante não pode virar região órfã espúria."""
    traços = grade_de_tracos(0, 0, 100, 60, linhas=2, colunas=2)

    estrutura = reconstruir_tabela(traços, bbox=BoundingBox(0, 0, 101, 60))

    assert estrutura.orfaos == ()


# --- Modelo: colspan/rowspan ------------------------------------------------


def test_estrutura_tabela_valida_celula_mesclada_dentro_da_grade() -> None:
    from pdf_extractor.modelos import CelulaTabela, EstruturaTabela

    estrutura = EstruturaTabela(
        n_linhas=2,
        n_colunas=3,
        celulas=(CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 90, 20), colspan=3),),
    )
    assert estrutura.celulas[0].colspan == 3


def test_estrutura_tabela_rejeita_mescla_que_extrapola_a_grade() -> None:
    from pdf_extractor.modelos import CelulaTabela, EstruturaTabela

    with pytest.raises(ValueError, match="não cabe em n_colunas"):
        EstruturaTabela(
            n_linhas=2,
            n_colunas=3,
            celulas=(CelulaTabela(linha=0, coluna=1, bbox=BoundingBox(0, 0, 1, 1), colspan=3),),
        )


def test_celula_tabela_rejeita_span_menor_que_um() -> None:
    from pdf_extractor.modelos import CelulaTabela

    with pytest.raises(ValueError, match="colspan e rowspan"):
        CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 1, 1), colspan=0)
