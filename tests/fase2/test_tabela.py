"""Testes do parser de tabela da Fase 2 (item 3).

Cobre `forma_grade` (movida de `classificacao.py` durante o item 3, para
existir uma única definição de "isto é uma grade" compartilhada entre
classificação e reconstrução) e `reconstruir_tabela`, inclusive detecção de
célula mesclada.

Os casos de regressão usam números medidos contra documentos reais:
`Cinco_Pag_teste_inicial..pdf` (dois falsos positivos da heurística anterior)
e o Anexo D do manual de 48 páginas (tabela majoritariamente mesclada, que
motivou a própria existência da detecção de mescla).
"""

import pytest

from pdf_extractor.fase1.modelos import BoundingBox
from pdf_extractor.fase2.tabela import forma_grade, reconstruir_tabela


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
    retas'."""
    bbox = BoundingBox(105, 348, 521, 380)
    barra = [BoundingBox(105, 348, 521, 380)]
    traços = barra + hastes_de_letras(bbox, 80)

    assert len(traços) == 81
    assert forma_grade(traços) is False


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
    from pdf_extractor.fase2.modelos import CelulaTabela, EstruturaTabela

    estrutura = EstruturaTabela(
        n_linhas=2,
        n_colunas=3,
        celulas=(CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 90, 20), colspan=3),),
    )
    assert estrutura.celulas[0].colspan == 3


def test_estrutura_tabela_rejeita_mescla_que_extrapola_a_grade() -> None:
    from pdf_extractor.fase2.modelos import CelulaTabela, EstruturaTabela

    with pytest.raises(ValueError, match="não cabe em n_colunas"):
        EstruturaTabela(
            n_linhas=2,
            n_colunas=3,
            celulas=(CelulaTabela(linha=0, coluna=1, bbox=BoundingBox(0, 0, 1, 1), colspan=3),),
        )


def test_celula_tabela_rejeita_span_menor_que_um() -> None:
    from pdf_extractor.fase2.modelos import CelulaTabela

    with pytest.raises(ValueError, match="colspan e rowspan"):
        CelulaTabela(linha=0, coluna=0, bbox=BoundingBox(0, 0, 1, 1), colspan=0)
