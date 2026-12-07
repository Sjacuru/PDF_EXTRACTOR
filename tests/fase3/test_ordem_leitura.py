"""Testes de pdf_extractor.fase3.ordem_leitura (item 5 da Fase 3).

Só objetos construídos à mão — a ordenação opera sobre o mapa já pronto da
Fase 2, sem PDF nem modelo. Os casos cobrem as duas regras (vertical pela
borda superior; horizontal com separador), a fronteira do piso de ruído, o
desempate por topo e entre caixas idênticas, quem é nó e quem é só
separador, a moldura em volta de uma zona, o toco de falha dentro de um
objeto de texto (que gerava ciclo numa variante descartada do protótipo), o
rompimento determinístico de ciclo e a entrada intacta. A validação contra
leiautes reais (Diário Oficial de 5 páginas, manual, sintético de duas
colunas) está em docs/validacao/fase3-item5-ordem-leitura-real.md.
"""

from itertools import permutations

import pytest

from pdf_extractor.fase3.geometria import PISO_RUIDO_EXTRACAO
from pdf_extractor.fase3.ordem_leitura import e_no_de_leitura, ordenar_pagina
from pdf_extractor.modelos import (
    BoundingBox,
    EstruturaTabela,
    FalhaRegistrada,
    ObjetoGeometrico,
    Origem,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)

# Página A4, com as caixas de texto que a Fase 1 extrai do sintético de duas
# colunas de tests/fixtures (colunas de 247,5 pt e calha de 20 pt no fixture;
# o texto mede 40–284 e 308–551).
ESQ = (40.0, 284.0)
DIR = (308.0, 551.0)
LARGURA_TOTAL = (40.0, 555.0)


def texto(x0: float, y0: float, x1: float, y1: float, nome: str) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(x0, y0, x1, y1),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
        conteudo=f"<p>{nome}</p>",
        proveniencia=Proveniencia.NATIVA,
    )


def texto_vazio(x0: float, y0: float, x1: float, y1: float, conteudo: str | None) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(x0, y0, x1, y1),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.VISUAL,
        conteudo=conteudo,
        proveniencia=Proveniencia.OCR,
    )


def imagem(x0: float, y0: float, x1: float, y1: float) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(x0, y0, x1, y1),
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=False,
        proveniencia=Proveniencia.VLM,
    )


def decorativo(x0: float, y0: float, x1: float, y1: float) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(x0, y0, x1, y1),
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.NENHUMA,
    )


def com_falha(x0: float, y0: float, x1: float, y1: float) -> ObjetoGeometrico:
    bbox = BoundingBox(x0, y0, x1, y1)
    falha = FalhaRegistrada(tipo=TipoFalha.VAZIO, tentativas=1, pagina=0, bbox=bbox, mensagem="")
    return ObjetoGeometrico(
        bbox=bbox,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.OCR,
        falhas=[falha],
    )


def tabela(x0: float, y0: float, x1: float, y1: float) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(x0, y0, x1, y1),
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.PARSER_TABELA,
        estrutura_tabela=EstruturaTabela(n_linhas=2, n_colunas=2),
    )


def coluna(faixa: tuple[float, float], prefixo: str, topos: tuple[float, ...], altura: float = 40.0) -> list[ObjetoGeometrico]:
    x0, x1 = faixa
    return [texto(x0, y, x1, y + altura, f"{prefixo}{i}") for i, y in enumerate(topos)]


def nomes(objetos: list[ObjetoGeometrico]) -> list[str]:
    return [o.conteudo.removeprefix("<p>").removesuffix("</p>") for o in objetos]


# --- regra vertical e coluna única -------------------------------------------------


def test_coluna_unica_sai_de_cima_para_baixo_e_a_entrada_fica_intacta() -> None:
    p0, p1, p2, p3 = coluna(LARGURA_TOTAL, "p", (60, 120, 180, 240))
    entrada = [p2, p0, p3, p1]

    ordem = ordenar_pagina(entrada)

    assert nomes(ordem) == ["p0", "p1", "p2", "p3"]
    assert entrada == [p2, p0, p3, p1]
    assert all(saida is original for saida, original in zip(ordem, [p0, p1, p2, p3]))


def test_objetos_que_se_sobrepoem_sao_ordenados_pela_borda_superior_e_nao_so_pelo_desempate() -> None:
    # a e b se sobrepõem nas duas direções. Sozinhos, o desempate por topo já daria a antes
    # de b; p e a régua existem para que só a aresta "a precede b" (borda superior) decida:
    # p precede a (à esquerda, nada entre os dois) mas não b (a régua, a 230, atravessa a
    # calha entre p e b). Sem a aresta, b (y0 150) sairia antes de p (210) e de a.
    a = texto(40, 100, 300, 200, "a")
    b = texto(100, 150, 400, 260, "b")
    p = texto(0, 210, 30, 220, "p")
    regua = decorativo(0, 230, 400, 230)

    assert nomes(ordenar_pagina([b, regua, a, p])) == ["p", "a", "b"]


def test_mesma_altura_desempata_pela_esquerda() -> None:
    a = texto(40, 100, 300, 180, "a")
    c = texto(200, 100, 500, 180, "c")  # mesma borda superior, sobreposição horizontal

    assert nomes(ordenar_pagina([c, a])) == ["a", "c"]


def test_caixas_identicas_saem_na_ordem_de_entrada() -> None:
    a = texto(40, 100, 555, 140, "a")
    b = texto(40, 100, 555, 140, "b")

    assert nomes(ordenar_pagina([a, b])) == ["a", "b"]
    assert nomes(ordenar_pagina([b, a])) == ["b", "a"]


def test_sobreposicao_horizontal_dentro_do_piso_nao_conta_e_alem_dele_conta() -> None:
    # b é mais alto que a. Sobrepondo a por exatamente um piso, as caixas só encostam:
    # vale a regra horizontal e a (à esquerda) sai primeiro; por dois pisos, sobrepõem-se e
    # vale a regra vertical — b, mais alto, sai primeiro.
    a = texto(40, 100, 300, 140, "a")
    encosta = texto(300 - PISO_RUIDO_EXTRACAO, 60, 500, 90, "b")
    sobrepoe = texto(300 - 2 * PISO_RUIDO_EXTRACAO, 60, 500, 90, "b")

    assert nomes(ordenar_pagina([encosta, a])) == ["a", "b"]
    assert nomes(ordenar_pagina([sobrepoe, a])) == ["b", "a"]


# --- regra horizontal: colunas --------------------------------------------------------


def test_duas_colunas_sob_titulo_le_a_coluna_esquerda_inteira_antes_da_direita() -> None:
    titulo = texto(LARGURA_TOTAL[0], 60, LARGURA_TOTAL[1], 85, "titulo")
    e0, e1, e2 = coluna(ESQ, "e", (120, 180, 240))
    d0, d1, d2 = coluna(DIR, "d", (120, 180, 240))

    ordem = ordenar_pagina([d0, e0, d1, titulo, e1, d2, e2])

    assert nomes(ordem) == ["titulo", "e0", "e1", "e2", "d0", "d1", "d2"]


def test_coluna_esquerda_mais_longa_que_a_direita_continua_inteira_antes_dela() -> None:
    e = coluna(ESQ, "e", (120, 180, 240, 300, 360))
    d = coluna(DIR, "d", (120, 180))

    assert nomes(ordenar_pagina(d + e)) == ["e0", "e1", "e2", "e3", "e4", "d0", "d1"]


def test_coluna_direita_mais_longa_e_comecando_mais_alto_sai_depois_da_esquerda_inteira() -> None:
    # d0 é o nó mais alto da página; o desempate por topo o escolheria primeiro — a regra
    # horizontal (esquerda inteira antes da direita) é o que o segura
    e = coluna(ESQ, "e", (120, 180))
    d = coluna(DIR, "d", (100, 160, 220, 280))

    assert nomes(ordenar_pagina(d + e)) == ["e0", "e1", "d0", "d1", "d2", "d3"]


def test_tres_colunas_sob_foto_manchete_e_subtitulo() -> None:
    foto = imagem(40, 50, 555, 300)
    manchete = texto(85, 320, 510, 347, "manchete")
    subtitulo = texto(184, 370, 411, 386, "subtitulo")
    colunas = [coluna((x0, x1), prefixo, (420, 534), altura=73)
               for prefixo, (x0, x1) in (("a", (40, 198)), ("b", (218, 376)), ("c", (397, 555)))]
    entrada = [objeto for trio in zip(*colunas) for objeto in trio] + [subtitulo, foto, manchete]

    ordem = ordenar_pagina(entrada)

    assert ordem[0] is foto
    assert nomes(ordem[1:]) == ["manchete", "subtitulo", "a0", "a1", "b0", "b1", "c0", "c1"]


# --- separadores entre zonas ------------------------------------------------------------


def _duas_zonas() -> tuple[ObjetoGeometrico, list[ObjetoGeometrico], list[ObjetoGeometrico]]:
    """Título de largura total; zona 1 (e0, e1 | d0, d1) em y 120–220; zona 2
    (e2, e3 | d2, d3) em y 280–380 — o espaço entre 220 e 280 recebe o separador."""
    titulo = texto(LARGURA_TOTAL[0], 60, LARGURA_TOTAL[1], 85, "titulo")
    zona1 = coluna(ESQ, "e", (120, 180)) + coluna(DIR, "d", (120, 180))
    zona2 = [texto(ESQ[0], y, ESQ[1], y + 40, f"e{i + 2}") for i, y in enumerate((280, 340))]
    zona2 += [texto(DIR[0], y, DIR[1], y + 40, f"d{i + 2}") for i, y in enumerate((280, 340))]
    return titulo, zona1, zona2


@pytest.mark.parametrize(
    "separador",
    [
        pytest.param(decorativo(40, 250, 555, 250), id="régua decorativa (altura zero)"),
        pytest.param(texto(40, 240, 555, 262, "sub"), id="subtítulo de largura total"),
        pytest.param(imagem(100, 232, 495, 268), id="figura atravessando as colunas"),
        pytest.param(tabela(60, 232, 540, 268), id="tabela atravessando as colunas"),
    ],
)
def test_separador_de_largura_total_entre_duas_zonas_fecha_a_zona_de_cima_antes_da_de_baixo(
    separador: ObjetoGeometrico,
) -> None:
    # Só a régua decorativa exercita a regra do separador: ela não é nó, então a zona de
    # baixo não depende dela e só a quebra das arestas "e2 precede d0" a segura. Subtítulo,
    # figura e tabela são nós de largura total e já ordenam as zonas pela regra vertical —
    # os três casos fixam a leitura por bandas.
    titulo, zona1, zona2 = _duas_zonas()
    entrada = zona2 + [separador] + zona1 + [titulo]

    ordem = ordenar_pagina(entrada)

    esperado_antes = ["titulo", "e0", "e1", "d0", "d1"]
    esperado_depois = ["e2", "e3", "d2", "d3"]
    if e_no_de_leitura(separador):
        assert ordem[5] is separador
        assert nomes(ordem[:5]) + nomes(ordem[6:]) == esperado_antes + esperado_depois
    else:
        assert separador not in ordem
        assert nomes(ordem) == esperado_antes + esperado_depois


def test_desempate_por_topo_quando_as_zonas_nao_tem_relacao_entre_si() -> None:
    # sem o título, a zona de baixo só se relaciona com a de cima pela régua (que não é nó):
    # d0 (direita, em cima) e e2 (esquerda, embaixo) não têm aresta entre si — o desempate decide
    _, zona1, zona2 = _duas_zonas()
    regua = decorativo(40, 250, 555, 250)

    ordem = ordenar_pagina(zona2 + [regua] + zona1)

    assert nomes(ordem) == ["e0", "e1", "d0", "d1", "e2", "e3", "d2", "d3"]


def test_moldura_em_volta_da_zona_nao_separa_as_colunas_e_nao_aparece_na_saida() -> None:
    titulo, zona1, _ = _duas_zonas()
    moldura = decorativo(30, 110, 565, 230)  # contém e0, e1, d0 e d1
    fim = texto(LARGURA_TOTAL[0], 260, LARGURA_TOTAL[1], 300, "fim")

    ordem = ordenar_pagina([fim, moldura, *zona1, titulo])

    assert nomes(ordem) == ["titulo", "e0", "e1", "d0", "d1", "fim"]


def test_objeto_que_contem_so_o_toco_de_falha_continua_separando_o_toco_do_cabecalho() -> None:
    # coordenadas reais da página 4 do Diário Oficial de teste: o toco (22,159,30,163) está
    # dentro de "A SUBSECRETÁRIA..." (22,151,287,163). Com a regra rejeitada ("contém um já
    # exclui") esse objeto deixava de separar o toco do cabeçalho, o toco "precedia" o
    # cabeçalho e as regras fechavam um ciclo. Só com os quatro nós a ordem final sairia
    # igual nas duas regras (o rompimento escolheria o próprio cabeçalho, o mais alto dos
    # quatro); o número de página no canto superior direito é o que distingue: tem os nós do
    # ciclo como predecessores, então com a regra rejeitada o rompimento o emitiria primeiro.
    numero = texto(500, 60, 560, 70, "numero")
    cabecalho = texto(233, 97, 340, 130, "cabecalho")
    esquerda = texto(22, 151, 287, 163, "esquerda")
    toco = com_falha(22, 159, 30, 163)
    direita = texto(298, 151, 564, 163, "direita")

    ordem = ordenar_pagina([toco, direita, numero, esquerda, cabecalho])

    assert ordem == [cabecalho, esquerda, toco, numero, direita]


# --- quem é nó -------------------------------------------------------------------------------


def test_imagem_tabela_e_objeto_com_falha_sao_nos_e_vetor_decorativo_nao() -> None:
    linha = decorativo(40, 100, 555, 100)
    figura = imagem(40, 120, 300, 220)
    grade = tabela(40, 240, 300, 340)
    falhado = com_falha(40, 360, 300, 380)

    assert [e_no_de_leitura(o) for o in (linha, figura, grade, falhado)] == [False, True, True, True]
    assert ordenar_pagina([falhado, linha, grade, figura]) == [figura, grade, falhado]


def test_texto_sem_conteudo_e_sem_falha_nao_e_no() -> None:
    paragrafo = texto(40, 120, 555, 160, "p")

    for conteudo in (None, ""):
        vazio = texto_vazio(40, 60, 555, 100, conteudo)
        assert not e_no_de_leitura(vazio)
        assert ordenar_pagina([vazio, paragrafo]) == [paragrafo]


def test_pagina_vazia_ou_so_decorativa_devolve_lista_vazia() -> None:
    assert ordenar_pagina([]) == []
    assert ordenar_pagina([decorativo(40, 100, 555, 100), decorativo(40, 200, 555, 300)]) == []


def test_caixa_degenerada_com_falha_e_no_e_nao_quebra() -> None:
    linha_falhada = com_falha(40, 100, 555, 100)
    paragrafo = texto(40, 120, 555, 160, "p")

    assert ordenar_pagina([paragrafo, linha_falhada]) == [linha_falhada, paragrafo]


# --- ciclo -----------------------------------------------------------------------------------


def test_ciclo_entre_as_duas_regras_e_rompido_de_forma_deterministica() -> None:
    # escada: a < b (horizontal), b < c, c < d, d < a (verticais) — nenhum dos quatro
    # separa os pares horizontais; rompe pelo nó mais alto (b) e segue
    a = texto(0, 100, 100, 120, "a")
    b = texto(300, 50, 400, 70, "b")
    c = texto(200, 60, 350, 80, "c")
    d = texto(50, 70, 250, 90, "d")

    for entrada in permutations([a, b, c, d]):
        assert nomes(ordenar_pagina(list(entrada))) == ["b", "c", "d", "a"]
