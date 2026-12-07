"""Testes de pdf_extractor.fase3.continuidade_tabela (item 6 da Fase 3).

Só objetos construídos à mão — a detecção opera sobre as páginas já
ordenadas da Fase 3, sem PDF nem modelo. Os casos cobrem as quatro
verificações na ordem em que rodam (texto de corpo ou falha entre os
trechos, mesma estrutura, cabeçalho repetido, regra da cópia), as
fronteiras do piso de ruído, quem bloqueia e quem não bloqueia, a
envoltória exata da grade, os blocos repetidos do item 3 devolvidos à
verificação, a escolha do candidato (última tabela de N, primeira de N+1),
a cadeia de três páginas, células mescladas na fronteira do cabeçalho, as
limitações declaradas no módulo (nomeadas como tal) e a entrada intacta. A
validação contra o manual real e o sintético de tabela continuada está em
docs/validacao/fase3-item6-continuidade-tabela-real.md.
"""

import dataclasses
from collections.abc import Sequence

import pytest

from pdf_extractor.fase3.cabecalho_rodape import detectar_cabecalhos_rodapes
from pdf_extractor.fase3.continuidade_tabela import detectar_continuidade_tabelas
from pdf_extractor.fase3.geometria import PISO_RUIDO_EXTRACAO
from pdf_extractor.modelos import (
    BoundingBox,
    CelulaTabela,
    EstruturaTabela,
    FalhaRegistrada,
    ObjetoGeometrico,
    Origem,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)

LARGURAS = (50.0, 300.0, 100.0)  # tabela padrão: x de 40 a 490
ESTREITAS = (40.0, 150.0, 50.0)  # tabela na coluna esquerda: x de 40 a 280
ALTURA_LINHA = 20.0
TITULO = ["Tabela 1 – Ocorrências", None, None]
ROTULOS = ["Item", "Descrição", "Valor"]


def dados(primeiro: int, ultimo: int) -> list[list[str | None]]:
    return [[f"{i}", f"Descrição do item {i}", f"{i * 10},00"] for i in range(primeiro, ultimo + 1)]


def vazias(quantas: int) -> list[list[str | None]]:
    return [[None, None, None] for _ in range(quantas)]


def _html(conteudo: str | None) -> str | None:
    if conteudo is None:
        return None
    return conteudo if conteudo.startswith("<") else f"<p>{conteudo}</p>"


def objeto_de_tabela(estrutura: EstruturaTabela, bbox: BoundingBox) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=bbox,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.PARSER_TABELA,
        estrutura_tabela=estrutura,
    )


def tabela(
    linhas: Sequence[Sequence[str | None]],
    x0: float = 40.0,
    y0: float = 100.0,
    larguras: Sequence[float] = LARGURAS,
    mescladas: Sequence[int] = (),
) -> ObjetoGeometrico:
    """Objeto de tabela como a Fase 2 entrega: grade de `len(linhas)` ×
    `len(larguras)`, uma célula por coluna com o conteúdo em HTML, ou uma
    célula só nas linhas em `mescladas`."""
    xs = [x0]
    for largura in larguras:
        xs.append(xs[-1] + largura)
    celulas = []
    for i, conteudos in enumerate(linhas):
        topo, base = y0 + i * ALTURA_LINHA, y0 + (i + 1) * ALTURA_LINHA
        if i in mescladas:
            celulas.append(
                CelulaTabela(
                    linha=i, coluna=0, bbox=BoundingBox(xs[0], topo, xs[-1], base),
                    conteudo=_html(conteudos[0]), colspan=len(larguras),
                )
            )
        else:
            for j, conteudo in enumerate(conteudos):
                celulas.append(
                    CelulaTabela(linha=i, coluna=j, bbox=BoundingBox(xs[j], topo, xs[j + 1], base), conteudo=_html(conteudo))
                )
    estrutura = EstruturaTabela(n_linhas=len(linhas), n_colunas=len(larguras), celulas=tuple(celulas))
    return objeto_de_tabela(estrutura, BoundingBox(xs[0], y0, xs[-1], y0 + len(linhas) * ALTURA_LINHA))


def tabela_de_celulas(
    celulas: Sequence[tuple[int, int, int, int, str | None]],
    n_linhas: int,
    larguras: Sequence[float] = LARGURAS,
    x0: float = 40.0,
    y0: float = 100.0,
) -> ObjetoGeometrico:
    """Tabela com mesclas arbitrárias: cada célula é (linha, coluna, colspan, rowspan, conteúdo)."""
    xs = [x0]
    for largura in larguras:
        xs.append(xs[-1] + largura)
    montadas = tuple(
        CelulaTabela(
            linha=linha, coluna=coluna, colspan=colspan, rowspan=rowspan,
            bbox=BoundingBox(xs[coluna], y0 + linha * ALTURA_LINHA, xs[coluna + colspan], y0 + (linha + rowspan) * ALTURA_LINHA),
            conteudo=_html(conteudo),
        )
        for linha, coluna, colspan, rowspan, conteudo in celulas
    )
    estrutura = EstruturaTabela(n_linhas=n_linhas, n_colunas=len(larguras), celulas=montadas)
    return objeto_de_tabela(estrutura, BoundingBox(xs[0], y0, xs[-1], y0 + n_linhas * ALTURA_LINHA))


def texto(
    x0: float, y0: float, x1: float, y1: float,
    conteudo: str = "Legenda",
    rotulo: str | None = None,
    proveniencia: Proveniencia = Proveniencia.NATIVA,
) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(x0, y0, x1, y1),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
        conteudo=f"<p>{conteudo}</p>",
        proveniencia=proveniencia,
        rotulo_semantico=rotulo,
    )


def imagem_descrita(x0: float, y0: float, x1: float, y1: float) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(x0, y0, x1, y1),
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=False,
        conteudo="<p>Faixa decorativa azul.</p>",
        proveniencia=Proveniencia.VLM,
    )


def toco(x0: float, y0: float, x1: float, y1: float) -> ObjetoGeometrico:
    bbox = BoundingBox(x0, y0, x1, y1)
    falha = FalhaRegistrada(tipo=TipoFalha.VAZIO, tentativas=1, pagina=0, bbox=bbox, mensagem="")
    return ObjetoGeometrico(
        bbox=bbox, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.VISUAL,
        proveniencia=Proveniencia.OCR, falhas=[falha],
    )


def test_cabecalho_repetido_de_duas_linhas_vira_ligacao_que_descarta_duas_linhas() -> None:
    anterior = tabela([TITULO, ROTULOS, *dados(1, 5)], mescladas=(0,))
    continuacao = tabela([TITULO, ROTULOS, *dados(6, 8)], mescladas=(0,))

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.anterior is anterior
    assert ligacao.continuacao is continuacao
    assert ligacao.linhas_cabecalho_repetidas == 2


def test_continuacao_sem_cabecalho_repetido_liga_sem_descartar_linha() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    continuacao = tabela(dados(6, 8))

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 0


def test_tabela_em_tres_paginas_vira_cadeia_de_duas_ligacoes() -> None:
    a = tabela([ROTULOS, *dados(1, 5)])
    b = tabela([ROTULOS, *dados(6, 10)])
    c = tabela([ROTULOS, *dados(11, 12)])

    primeira, segunda = detectar_continuidade_tabelas([[a], [b], [c]])

    assert primeira.anterior is a and primeira.continuacao is b
    assert segunda.anterior is b and segunda.continuacao is c
    assert (primeira.linhas_cabecalho_repetidas, segunda.linhas_cabecalho_repetidas) == (1, 1)


def test_ligacao_e_hasheavel_e_igual_so_a_si_mesma() -> None:
    a, b = tabela([ROTULOS, *dados(1, 5)]), tabela([ROTULOS, *dados(6, 8)])
    outra_a, outra_b = tabela([ROTULOS, *dados(1, 5)]), tabela([ROTULOS, *dados(6, 8)])

    [ligacao] = detectar_continuidade_tabelas([[a], [b]])
    [igual_campo_a_campo] = detectar_continuidade_tabelas([[outra_a], [outra_b]])

    assert ligacao != igual_campo_a_campo
    assert len({ligacao, igual_campo_a_campo}) == 2


# Verificação 1: nada que a serialização emita como texto entre os trechos.


def test_texto_de_corpo_acima_da_continuacao_impede_a_ligacao() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    legenda = texto(40, 40, 490, 60, "Tabela 2 – Outra tabela, mesmas colunas")
    continuacao = tabela([ROTULOS, *dados(1, 3)])

    assert detectar_continuidade_tabelas([[anterior], [legenda, continuacao]]) == []


def test_texto_de_corpo_abaixo_da_anterior_impede_a_ligacao() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])  # termina em y=220
    assinaturas = texto(40, 230, 300, 250, "Preenchido por: Data:")
    continuacao = tabela([ROTULOS, *dados(6, 8)])

    assert detectar_continuidade_tabelas([[anterior, assinaturas], [continuacao]]) == []


def test_texto_na_outra_coluna_nao_impede() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)], larguras=ESTREITAS)
    coluna_direita = texto(310, 100, 555, 800, "Parágrafo da coluna direita, até o fim da página")
    continuacao = tabela([ROTULOS, *dados(6, 8)], larguras=ESTREITAS)
    coluna_direita_seguinte = texto(310, 40, 555, 800, "Parágrafo da coluna direita, outra vez")

    [ligacao] = detectar_continuidade_tabelas([[anterior, coluna_direita], [continuacao, coluna_direita_seguinte]])

    assert ligacao.linhas_cabecalho_repetidas == 1


def test_fronteira_do_piso_de_ruido_na_faixa_horizontal() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)], larguras=ESTREITAS)  # x até 280, y até 220
    continuacao = tabela([ROTULOS, *dados(6, 8)], larguras=ESTREITAS)
    encosta = texto(280.0 - PISO_RUIDO_EXTRACAO, 300, 555, 320)
    entra = texto(280.0 - 2 * PISO_RUIDO_EXTRACAO, 300, 555, 320)

    assert len(detectar_continuidade_tabelas([[anterior, encosta], [continuacao]])) == 1
    assert detectar_continuidade_tabelas([[anterior, entra], [continuacao]]) == []


@pytest.mark.parametrize("rotulo", ["PageHeader", "PageFooter"])
def test_texto_rotulado_como_margem_de_pagina_nao_impede(rotulo: str) -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    rodape = texto(40, 230, 300, 250, "MANUAL DE GESTÃO", rotulo=rotulo, proveniencia=Proveniencia.OCR)
    cabecalho = texto(40, 40, 300, 60, "MANUAL DE GESTÃO", rotulo=rotulo, proveniencia=Proveniencia.OCR)
    continuacao = tabela([ROTULOS, *dados(6, 8)])

    [ligacao] = detectar_continuidade_tabelas([[anterior, rodape], [cabecalho, continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 1


def test_descricao_de_imagem_acima_da_continuacao_nao_impede() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    banner = imagem_descrita(40, 10, 555, 30)
    continuacao = tabela([ROTULOS, *dados(6, 8)])

    assert len(detectar_continuidade_tabelas([[anterior], [banner, continuacao]])) == 1


def test_transcricao_de_imagem_com_texto_conta_como_texto() -> None:
    # A regra é por proveniência, não por tipo: o que o OCR leu numa imagem
    # é texto do documento.
    anterior = tabela([ROTULOS, *dados(1, 5)])
    carimbo = ObjetoGeometrico(
        bbox=BoundingBox(40, 10, 300, 30), tipo_preliminar=TipoObjeto.IMAGEM, origem=Origem.NATIVO,
        contem_texto=True, conteudo="<p>Tabela 2</p>", proveniencia=Proveniencia.OCR,
    )
    continuacao = tabela([ROTULOS, *dados(6, 8)])

    assert detectar_continuidade_tabelas([[anterior], [carimbo, continuacao]]) == []


@pytest.mark.parametrize("com_conteudo", [False, True])
def test_objeto_com_falha_registrada_impede_a_ligacao(com_conteudo: bool) -> None:
    # A serialização emite um marcador de falha no lugar dele, e o detector
    # viu texto ali — bloqueia como texto, tenha ou não sobrado conteúdo.
    anterior = tabela([ROTULOS, *dados(1, 5)])
    resto = toco(60, 230, 70, 240)
    if com_conteudo:
        resto.conteudo = "<p>trecho parcial</p>"
    continuacao = tabela([ROTULOS, *dados(6, 8)])

    assert detectar_continuidade_tabelas([[anterior, resto], [continuacao]]) == []


def test_texto_que_entra_na_tabela_nao_esta_abaixo_dela() -> None:
    # Texto nativo que atravessa duas células fica solto dentro da tabela
    # (manual real, p.43): vem depois dela na ordem de leitura, mas o centro
    # dele está dentro da grade.
    anterior = tabela([ROTULOS, *dados(1, 5)])  # termina em y=220
    atravessa = texto(45, 205, 400, 225, "2.9 Os pedidos de substituição estão sendo atendidos")
    continuacao = tabela([ROTULOS, *dados(6, 8)])

    assert len(detectar_continuidade_tabelas([[anterior, atravessa], [continuacao]])) == 1


def test_legenda_que_invade_a_borda_da_tabela_ainda_esta_abaixo() -> None:
    # A caixa do PyMuPDF entra meio ponto na tabela; o centro fica fora.
    anterior = tabela([ROTULOS, *dados(1, 5)])  # termina em y=220
    fonte = texto(40, 219.5, 300, 240, "Fonte: elaboração própria")
    continuacao = tabela([ROTULOS, *dados(6, 8)])

    assert detectar_continuidade_tabelas([[anterior, fonte], [continuacao]]) == []


def test_fronteira_do_piso_de_ruido_no_centro_do_texto() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])  # termina em y=220
    continuacao = tabela([ROTULOS, *dados(6, 8)])
    centro_na_borda = texto(40, 200.0, 300, 240.0)  # centro em 220
    centro_dentro = texto(40, 199.0, 300, 240.0)  # centro em 219,5, mais que o piso para dentro

    assert detectar_continuidade_tabelas([[anterior, centro_na_borda], [continuacao]]) == []
    assert len(detectar_continuidade_tabelas([[anterior, centro_dentro], [continuacao]])) == 1


def test_borda_e_a_envoltoria_exata_das_celulas_nao_a_bbox_do_objeto() -> None:
    # Decoração fundida ao grupo vetorial infla a bbox da Fase 1 (DAN-0003);
    # a legenda logo abaixo da grade continua "abaixo".
    anterior = tabela([ROTULOS, *dados(1, 5)])  # grade até y=220
    anterior.bbox = BoundingBox(40, 100, 490, 320)
    fonte = texto(40, 230, 300, 250, "Preenchido por: Data:")
    continuacao = tabela([ROTULOS, *dados(6, 8)])

    assert detectar_continuidade_tabelas([[anterior, fonte], [continuacao]]) == []


def test_faixa_horizontal_e_a_da_grade_nao_a_da_bbox_inflada() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)], larguras=ESTREITAS)  # grade até x=280
    anterior.bbox = BoundingBox(40, 100, 555, 220)
    coluna_direita = texto(310, 230, 555, 400, "Parágrafo da coluna direita")
    continuacao = tabela([ROTULOS, *dados(6, 8)], larguras=ESTREITAS)

    assert len(detectar_continuidade_tabelas([[anterior, coluna_direita], [continuacao]])) == 1


def test_blocos_repetidos_do_item_3_devolvidos_a_verificacao() -> None:
    # "Quadro 1"/"Quadro 2" na mesma posição têm a assinatura de um contador
    # de página e saem do corpo no item 3; devolvidos, separam as tabelas.
    titulos = [texto(40, 60, 490, 80, f"Quadro {n}") for n in (1, 2)]
    tabelas = [tabela([ROTULOS, *dados(1, 5)]), tabela([ROTULOS, *dados(6, 8)])]
    blocos, corpo = detectar_cabecalhos_rodapes([[titulos[0], tabelas[0]], [titulos[1], tabelas[1]]])
    assert len(blocos) == 1 and corpo == [[tabelas[0]], [tabelas[1]]]

    assert len(detectar_continuidade_tabelas(corpo)) == 1  # limitação declarada, sem os blocos
    assert detectar_continuidade_tabelas(corpo, blocos) == []


def test_bloco_repetido_devolvido_com_rotulo_de_margem_segue_nao_impedindo() -> None:
    rodapes = [texto(40, 810, 200, 830, f"Página {n}", rotulo="PageFooter", proveniencia=Proveniencia.OCR) for n in (1, 2)]
    tabelas = [tabela([ROTULOS, *dados(1, 5)]), tabela([ROTULOS, *dados(6, 8)])]
    blocos, corpo = detectar_cabecalhos_rodapes([[tabelas[0], rodapes[0]], [tabelas[1], rodapes[1]]])
    assert len(blocos) == 1

    [ligacao] = detectar_continuidade_tabelas(corpo, blocos)

    assert ligacao.linhas_cabecalho_repetidas == 1


# Verificação 2: mesma estrutura.


def test_numero_de_colunas_diferente_nao_liga() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    continuacao = tabela([["Item", "Descrição"], ["6", "Descrição do item 6"]], larguras=(50.0, 400.0))

    assert detectar_continuidade_tabelas([[anterior], [continuacao]]) == []


def test_larguras_diferentes_com_o_mesmo_numero_de_colunas_nao_ligam() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    continuacao = tabela([ROTULOS, *dados(6, 8)], larguras=(80.0, 270.0, 100.0))

    assert detectar_continuidade_tabelas([[anterior], [continuacao]]) == []


def test_mesmas_larguras_deslocadas_ligam() -> None:
    # Margens espelhadas: a continuação está 1 cm à esquerda.
    anterior = tabela([TITULO, ROTULOS, *dados(1, 5)], mescladas=(0,))
    continuacao = tabela([TITULO, ROTULOS, *dados(6, 8)], x0=40.0 - 28.35, mescladas=(0,))

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 2


def test_fronteira_do_piso_de_ruido_na_largura_de_coluna() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    dentro_do_piso = tabela([ROTULOS, *dados(6, 8)], larguras=(50.0 + PISO_RUIDO_EXTRACAO / 2, 300.0, 100.0))
    fora_do_piso = tabela([ROTULOS, *dados(6, 8)], larguras=(50.0 + 2 * PISO_RUIDO_EXTRACAO, 300.0, 100.0))

    assert len(detectar_continuidade_tabelas([[anterior], [dentro_do_piso]])) == 1
    assert detectar_continuidade_tabelas([[anterior], [fora_do_piso]]) == []


def test_arestas_a_menos_do_piso_uma_da_outra_sao_a_mesma_aresta() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    continuacao = tabela([ROTULOS, *dados(6, 8)])
    estrutura = continuacao.estrutura_tabela
    assert estrutura is not None
    primeira, *resto = estrutura.celulas
    deslocada = dataclasses.replace(
        primeira, bbox=BoundingBox(primeira.bbox.x0, primeira.bbox.y0, primeira.bbox.x1 + 1e-5, primeira.bbox.y1)
    )
    continuacao.estrutura_tabela = dataclasses.replace(estrutura, celulas=(deslocada, *resto))

    assert len(detectar_continuidade_tabelas([[anterior], [continuacao]])) == 1


def test_estrutura_sem_celulas_so_liga_com_outra_sem_celulas() -> None:
    com_celulas = tabela([ROTULOS, *dados(1, 5)])
    sem_celulas = objeto_de_tabela(EstruturaTabela(0, 3), BoundingBox(40, 100, 490, 100))
    outra_sem_celulas = objeto_de_tabela(EstruturaTabela(0, 3), BoundingBox(40, 100, 490, 100))

    assert detectar_continuidade_tabelas([[com_celulas], [sem_celulas]]) == []
    [ligacao] = detectar_continuidade_tabelas([[sem_celulas], [outra_sem_celulas]])
    assert ligacao.linhas_cabecalho_repetidas == 0


# Verificação 3: cabeçalho repetido.


def test_corrida_para_na_primeira_linha_diferente() -> None:
    anterior = tabela([TITULO, ROTULOS, *dados(1, 3)], mescladas=(0,))
    continuacao = tabela([TITULO, ["Item", "Descrição", "Valor (R$)"], *dados(4, 5)], mescladas=(0,))

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 1


def test_linha_de_dados_igual_logo_apos_o_cabecalho_e_descartada_limitacao_declarada() -> None:
    anterior = tabela([ROTULOS, ["1", "a", "10"], ["2", "b", "20"]])
    continuacao = tabela([ROTULOS, ["1", "a", "10"], ["3", "c", "30"]])

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 2


def test_linha_vazia_no_fim_da_corrida_nao_e_reivindicada() -> None:
    anterior = tabela([ROTULOS, *vazias(1), *dados(1, 3)])
    continuacao = tabela([ROTULOS, *vazias(1), *dados(4, 6)])

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 1


def test_formulario_em_branco_cortado_liga_descartando_so_o_cabecalho() -> None:
    anterior = tabela([TITULO, ROTULOS, *vazias(10)], mescladas=(0,))
    continuacao = tabela([TITULO, ROTULOS, *vazias(3)], mescladas=(0,))

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 2


def test_sem_conteudo_algum_liga_sem_cabecalho_e_sem_ser_copia() -> None:
    anterior = tabela(vazias(5))
    continuacao = tabela(vazias(2))

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 0


def test_anterior_so_com_cabecalho_repete_uma_linha() -> None:
    anterior = tabela([ROTULOS])
    continuacao = tabela([ROTULOS, *dados(1, 2)])

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 1


def test_comparacao_de_cabecalho_ignora_tags_e_espacos() -> None:
    anterior = tabela([ROTULOS, *dados(1, 2)])
    continuacao = tabela([["<b>Item</b>", "<p> Descrição </p>", "<h3>Valor</h3>"], *dados(3, 4)])

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 1


def test_colspan_diferente_com_o_mesmo_numero_de_celulas_nao_e_repeticao() -> None:
    anterior = tabela_de_celulas([(0, 0, 2, 1, "Título"), (0, 2, 1, 1, "X"), *_celulas_de_dados(1, 1, 2)], n_linhas=3)
    continuacao = tabela_de_celulas([(0, 0, 1, 1, "Título"), (0, 1, 2, 1, "X"), *_celulas_de_dados(1, 3, 4)], n_linhas=3)

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 0


def test_rowspan_diferente_com_as_mesmas_celulas_nao_e_repeticao() -> None:
    anterior = tabela_de_celulas(
        [(0, 0, 1, 2, "Grupo"), (0, 1, 1, 1, "a"), (0, 2, 1, 1, "1"), (1, 1, 1, 1, "b"), (1, 2, 1, 1, "2")], n_linhas=2
    )
    continuacao = tabela_de_celulas(
        [(0, 0, 1, 1, "Grupo"), (0, 1, 1, 1, "a"), (0, 2, 1, 1, "1"), (1, 0, 1, 1, None), (1, 1, 1, 1, "b"), (1, 2, 1, 1, "2")],
        n_linhas=2,
    )

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 0


def _celulas_de_dados(primeira_linha: int, primeiro: int, ultimo: int) -> list[tuple[int, int, int, int, str | None]]:
    celulas: list[tuple[int, int, int, int, str | None]] = []
    for deslocamento, conteudos in enumerate(dados(primeiro, ultimo)):
        celulas.extend((primeira_linha + deslocamento, coluna, 1, 1, conteudo) for coluna, conteudo in enumerate(conteudos))
    return celulas


def _cabecalho_com_rowspan() -> list[tuple[int, int, int, int, str | None]]:
    # Anexo H do manual: "Responsável" e "Tarefas" atravessam duas linhas ao
    # lado de células empilhadas; a de baixo está vazia.
    return [(0, 0, 1, 2, "Responsável"), (0, 1, 1, 2, "Tarefas"), (0, 2, 1, 1, "Meses"), (1, 2, 1, 1, None)]


def test_cabecalho_com_rowspan_e_descartado_inteiro() -> None:
    anterior = tabela_de_celulas([*_cabecalho_com_rowspan(), *_celulas_de_dados(2, 1, 3)], n_linhas=5)
    continuacao = tabela_de_celulas([*_cabecalho_com_rowspan(), *_celulas_de_dados(2, 4, 5)], n_linhas=4)

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 2


def test_corte_nunca_cai_dentro_de_celula_mesclada() -> None:
    # "Grupo" atravessa as linhas 0 e 1; a linha 1 difere entre os trechos.
    # Descartar só a linha 0 cortaria a célula: o corte recua para 0.
    anterior = tabela_de_celulas(
        [(0, 0, 1, 2, "Grupo"), (0, 1, 1, 1, "a"), (0, 2, 1, 1, "1"), (1, 1, 1, 1, "b"), (1, 2, 1, 1, "2")], n_linhas=2
    )
    continuacao = tabela_de_celulas(
        [(0, 0, 1, 2, "Grupo"), (0, 1, 1, 1, "a"), (0, 2, 1, 1, "1"), (1, 1, 1, 1, "c"), (1, 2, 1, 1, "3")], n_linhas=2
    )

    [ligacao] = detectar_continuidade_tabelas([[anterior], [continuacao]])

    assert ligacao.linhas_cabecalho_repetidas == 0


# Verificação 4: regra da cópia.


def test_copia_identica_nao_liga() -> None:
    anterior = tabela([TITULO, ROTULOS, *dados(1, 3)], mescladas=(0,))
    copia = tabela([TITULO, ROTULOS, *dados(1, 3)], mescladas=(0,))

    assert detectar_continuidade_tabelas([[anterior], [copia]]) == []


def test_copia_do_comeco_da_anterior_nao_liga() -> None:
    anterior = tabela([TITULO, ROTULOS, *dados(1, 6)], mescladas=(0,))
    comeco = tabela([TITULO, ROTULOS, *dados(1, 2)], mescladas=(0,))

    assert detectar_continuidade_tabelas([[anterior], [comeco]]) == []


def test_continuacao_so_com_cabecalho_e_copia_limitacao_declarada() -> None:
    anterior = tabela([TITULO, ROTULOS, *dados(1, 3)], mescladas=(0,))
    so_cabecalho = tabela([TITULO, ROTULOS], mescladas=(0,))

    assert detectar_continuidade_tabelas([[anterior], [so_cabecalho]]) == []


def test_copia_com_linhas_vazias_no_fim_liga_limitacao_declarada() -> None:
    anterior = tabela([TITULO, ROTULOS, *vazias(3)], mescladas=(0,))
    copia = tabela([TITULO, ROTULOS, *vazias(3)], mescladas=(0,))

    [ligacao] = detectar_continuidade_tabelas([[anterior], [copia]])

    assert ligacao.linhas_cabecalho_repetidas == 2


# Candidatos, páginas e entrada.


def test_so_a_ultima_tabela_de_n_e_a_primeira_de_n_mais_1_sao_candidatas() -> None:
    igual = tabela([ROTULOS, *dados(1, 3)], y0=100)
    outra = tabela([["a", "b"], ["c", "d"]], larguras=(100.0, 100.0), y0=400)
    continuacao = tabela([ROTULOS, *dados(4, 5)])
    outra_seguinte = tabela([["a", "b"], ["c", "d"]], larguras=(100.0, 100.0), y0=400)

    assert detectar_continuidade_tabelas([[igual, outra], [continuacao]]) == []
    [ligacao] = detectar_continuidade_tabelas([[igual], [continuacao, outra_seguinte]])
    assert ligacao.anterior is igual and ligacao.continuacao is continuacao


def test_tabelas_lado_a_lado_a_ultima_na_ordem_e_a_da_direita_limitacao_declarada() -> None:
    # A da esquerda é a cortada pela página, mas a ordem de leitura põe a da
    # direita por último: a continuação é ligada à da direita.
    esquerda = tabela([ROTULOS, *dados(1, 10)], larguras=ESTREITAS)  # x 40–280, até y=320
    direita = tabela([ROTULOS, *dados(1, 2)], larguras=ESTREITAS, x0=310.0)  # x 310–550, até y=160
    continuacao = tabela([ROTULOS, *dados(11, 12)], larguras=ESTREITAS)

    [ligacao] = detectar_continuidade_tabelas([[esquerda, direita], [continuacao]])

    assert ligacao.anterior is direita


def test_pares_sem_tabela_nas_duas_paginas_sao_pulados() -> None:
    primeira = tabela([ROTULOS, *dados(1, 3)])
    segunda = tabela([ROTULOS, *dados(4, 5)])

    assert detectar_continuidade_tabelas([[primeira], [texto(40, 40, 490, 60)], [segunda]]) == []
    assert detectar_continuidade_tabelas([[primeira]]) == []
    assert detectar_continuidade_tabelas([]) == []


def test_entrada_intacta() -> None:
    anterior = tabela([ROTULOS, *dados(1, 5)])
    resto = toco(60, 230, 70, 240)
    continuacao = tabela([ROTULOS, *dados(6, 8)])
    paginas = [[anterior, resto], [continuacao]]
    copia = [list(pagina) for pagina in paginas]

    detectar_continuidade_tabelas(paginas)

    assert [len(p) for p in paginas] == [len(p) for p in copia]
    assert all(a is b for original, guardada in zip(paginas, copia) for a, b in zip(original, guardada))


def test_tabela_com_falha_registrada_nao_e_candidata() -> None:
    """Guarda de contrato com o item 8: objeto com falha vira marcador de
    falha na serialização, não trecho de tabela — ligado, as linhas do outro
    trecho não sairiam em lugar nenhum."""
    anterior = tabela([ROTULOS] + dados(1, 3))
    continuacao = tabela(dados(4, 6), y0=40.0)
    assert len(detectar_continuidade_tabelas([[anterior], [continuacao]])) == 1

    for com_falha in (anterior, continuacao):
        com_falha.falhas.append(FalhaRegistrada(TipoFalha.VAZIO, 1, 0, com_falha.bbox, "nenhum bloco"))
        assert detectar_continuidade_tabelas([[anterior], [continuacao]]) == []
        com_falha.falhas.clear()
