"""Testes da serialização de tabela (item 8 da Fase 3) em pdf_extractor.fase3.serializacao.

Só objetos construídos à mão, com os construtores de tabela dos testes do
item 6 (continuidade de tabela): grade como a Fase 2 entrega, uma célula por
coluna ou mesclas arbitrárias. Os casos cobrem a forma dos dois modos (pipe
sem mescla, HTML com mescla), a construção do HTML a partir da grade (linha
sem célula ancorada, buraco, sobreposição, grade vazia), o conteúdo de
célula nos dois modos, a tabela continuada pelo item 6 (cabeçalho repetido
descartado, cadeia, `rowspan` logo após o corte, formulário em branco), as
recusas, a entrada intacta e o efeito da tabela no teste de página 100% OCR
do item 7. A saída contra as tabelas reais do manual e do sintético está em
docs/validacao/fase3-item8-serializacao-tabela.md.
"""

import pytest

from pdf_extractor.fase3.modelos import ContinuidadeTabela
from pdf_extractor.fase3.serializacao import (
    MARCA_OCR,
    cabeca_da_cadeia,
    contexto_da_pagina,
    e_continuacao,
    marca_de_continuacao,
    serializar_tabela,
    serializar_texto,
)
from pdf_extractor.modelos import (
    BoundingBox,
    CelulaTabela,
    EstruturaTabela,
    FalhaRegistrada,
    Proveniencia,
    TipoFalha,
)
from tests.fase3.test_continuidade_tabela import (
    ROTULOS,
    TITULO,
    dados,
    objeto_de_tabela,
    tabela,
    tabela_de_celulas,
    texto,
)

CAIXA = BoundingBox(40.0, 100.0, 490.0, 160.0)
CABECALHO_PIPE = "| Item | Descrição | Valor |\n| --- | --- | --- |"


def linha_pipe(i: int) -> str:
    return f"| {i} | Descrição do item {i} | {i * 10},00 |"


# --- forma dos dois modos -----------------------------------------------------


def test_grade_sem_mescla_vira_pipe_table_com_primeira_linha_de_cabecalho() -> None:
    markdown = serializar_tabela(tabela([ROTULOS] + dados(1, 2)))
    assert markdown == f"{CABECALHO_PIPE}\n{linha_pipe(1)}\n{linha_pipe(2)}"
    assert MARCA_OCR not in markdown


def test_celula_vazia_fica_vazia_nos_dois_modos() -> None:
    assert serializar_tabela(tabela([["a", None, "c"], [None, "b", None]])) == (
        "| a |  | c |\n| --- | --- | --- |\n|  | b |  |"
    )
    assert serializar_tabela(tabela([["Título", None, None], ["a", None, "c"]], mescladas=(0,))) == (
        '<table>\n<tr><td colspan="3">Título</td></tr>\n<tr><td>a</td><td></td><td>c</td></tr>\n</table>'
    )


def test_mescla_vira_html_com_atributos_so_quando_maiores_que_um() -> None:
    objeto = tabela_de_celulas(
        [(0, 0, 2, 1, "Título"), (0, 2, 1, 1, None), (1, 0, 1, 2, "a"), (1, 1, 1, 1, "b"), (1, 2, 1, 1, "c"),
         (2, 1, 1, 1, "d"), (2, 2, 1, 1, "e")],
        n_linhas=3,
    )
    markdown = serializar_tabela(objeto)
    assert markdown == (
        '<table>\n<tr><td colspan="2">Título</td><td></td></tr>\n'
        '<tr><td rowspan="2">a</td><td>b</td><td>c</td></tr>\n<tr><td>d</td><td>e</td></tr>\n</table>'
    )
    assert 'rowspan="1"' not in markdown and 'colspan="1"' not in markdown


def test_linha_sem_celula_ancorada_sai_como_tr_vazio() -> None:
    """Padrão real da p.43 do manual: `rowspan` 3 na coluna 0 a partir da
    linha 0, `rowspan` 2 nas demais a partir da linha 1, linha 2 sem âncora.
    Sem o `<tr></tr>`, todo `rowspan` seguinte deslocaria uma linha."""
    objeto = tabela_de_celulas(
        [(0, 0, 1, 3, None), (0, 1, 1, 1, "a"), (0, 2, 1, 1, "b"), (1, 1, 1, 2, "c"), (1, 2, 1, 2, "d")],
        n_linhas=3,
    )
    markdown = serializar_tabela(objeto)
    assert markdown.count("<tr>") == 3
    assert markdown == (
        '<table>\n<tr><td rowspan="3"></td><td>a</td><td>b</td></tr>\n'
        '<tr><td rowspan="2">c</td><td rowspan="2">d</td></tr>\n<tr></tr>\n</table>'
    )


def test_html_tem_uma_tr_por_linha_e_nenhuma_linha_em_branco() -> None:
    markdown = serializar_tabela(tabela([TITULO, ROTULOS] + dados(1, 3), mescladas=(0,)))
    linhas = markdown.split("\n")
    assert linhas[0] == "<table>" and linhas[-1] == "</table>"
    assert len(linhas) == 2 + 5
    assert all(linha.startswith("<tr>") and linha.endswith("</tr>") for linha in linhas[1:-1])
    assert "\n\n" not in markdown and not markdown.startswith(" ")


def test_tabela_toda_vazia_mantem_a_grade() -> None:
    assert serializar_tabela(tabela([[None] * 3 for _ in range(3)])) == (
        "|  |  |  |\n| --- | --- | --- |\n|  |  |  |\n|  |  |  |"
    )


def test_tabela_de_uma_linha_e_so_cabecalho() -> None:
    assert serializar_tabela(tabela([ROTULOS])) == CABECALHO_PIPE


def test_tabela_de_uma_coluna_leva_pipes() -> None:
    assert serializar_tabela(tabela([["a"], ["b"]], larguras=(100.0,))) == "| a |\n| --- |\n| b |"


# --- o que o modelo não garante -------------------------------------------------


def test_buraco_na_grade_vira_celula_vazia() -> None:
    estrutura = EstruturaTabela(
        n_linhas=2,
        n_colunas=2,
        celulas=(
            CelulaTabela(0, 0, CAIXA, "<p>a</p>"),
            CelulaTabela(0, 1, CAIXA, "<p>b</p>"),
            CelulaTabela(1, 0, CAIXA, "<p>c</p>"),
        ),
    )
    assert serializar_tabela(objeto_de_tabela(estrutura, CAIXA)) == "| a | b |\n| --- | --- |\n| c |  |"


def test_celulas_sobrepostas_levantam() -> None:
    estrutura = EstruturaTabela(
        n_linhas=2,
        n_colunas=2,
        celulas=(
            CelulaTabela(0, 0, CAIXA, None, colspan=2),
            CelulaTabela(0, 1, CAIXA, None),
            CelulaTabela(1, 0, CAIXA, None),
            CelulaTabela(1, 1, CAIXA, None),
        ),
    )
    with pytest.raises(ValueError, match="sobrepostas"):
        serializar_tabela(objeto_de_tabela(estrutura, CAIXA))


@pytest.mark.parametrize("dimensoes", [(0, 3), (3, 0)])
def test_grade_sem_linha_ou_sem_coluna_levanta(dimensoes: tuple[int, int]) -> None:
    with pytest.raises(ValueError, match="sem linha ou sem coluna"):
        serializar_tabela(objeto_de_tabela(EstruturaTabela(*dimensoes), CAIXA))


# --- conteúdo de célula ----------------------------------------------------------


def test_barra_vertical_quebra_e_paragrafos_em_celula_de_pipe_table() -> None:
    objeto = tabela([["a | b", "<p>c<br/>d</p>", "<p>e</p><p>f</p>"], ["1", "2", "3"]])
    assert serializar_tabela(objeto) == "| a \\| b | c<br>d | e<br>f |\n| --- | --- | --- |\n| 1 | 2 | 3 |"


def test_paragrafo_unico_desembrulhado_em_html_e_varios_mantidos() -> None:
    objeto = tabela([["Título", None, None], ["<p>a</p><p>b</p>", "c", None]], mescladas=(0,))
    assert serializar_tabela(objeto) == (
        '<table>\n<tr><td colspan="3">Título</td></tr>\n<tr><td><p>a</p><p>b</p></td><td>c</td><td></td></tr>\n</table>'
    )


def test_quebra_de_linha_do_texto_nativo_vira_espaco_nos_dois_modos() -> None:
    assert serializar_tabela(tabela([["Processo de\ncontratação:", "x", "y"]])) == (
        "| Processo de contratação: | x | y |\n| --- | --- | --- |"
    )
    assert serializar_tabela(tabela([["Processo de\ncontratação:", None, None], ["a", "b", "c"]], mescladas=(0,))) == (
        '<table>\n<tr><td colspan="3">Processo de contratação:</td></tr>\n<tr><td>a</td><td>b</td><td>c</td></tr>\n</table>'
    )


def test_escapes_de_markdown_em_pipe_e_nenhum_em_html() -> None:
    assert serializar_tabela(tabela([["R$ 1*2_3 <5", "x", "y"]])) == (
        "| R\\$ 1\\*2\\_3 \\<5 | x | y |\n| --- | --- | --- |"
    )
    html = serializar_tabela(tabela([["R$ 1*2_3", None, None], ["a", "b", "c"]], mescladas=(0,)))
    assert '<td colspan="3">R$ 1*2_3</td>' in html


# --- tabela continuada (item 6) -------------------------------------------------


def test_ligacao_com_linhas_repetidas_concatena_sem_repetir_cabecalho() -> None:
    anterior = tabela([TITULO, ROTULOS] + dados(1, 3), mescladas=(0,))
    continuacao = tabela([TITULO, ROTULOS] + dados(4, 6), mescladas=(0,), y0=40.0)
    markdown = serializar_tabela(anterior, [ContinuidadeTabela(anterior, continuacao, 2)])
    assert markdown.count("<tr>") == 5 + 3
    assert markdown.count("Tabela 1") == 1 and markdown.count("Item") == 1
    assert "<tr><td>6</td><td>Descrição do item 6</td><td>60,00</td></tr>" in markdown
    assert markdown.startswith("<table>\n") and markdown.endswith("\n</table>")


def test_ligacao_sem_linha_repetida_concatena_tudo_em_pipe() -> None:
    anterior = tabela([ROTULOS] + dados(1, 2))
    continuacao = tabela(dados(3, 4), y0=40.0)
    markdown = serializar_tabela(anterior, [ContinuidadeTabela(anterior, continuacao, 0)])
    assert markdown == CABECALHO_PIPE + "\n" + "\n".join(linha_pipe(i) for i in range(1, 5))


def test_cadeia_de_tres_com_mescla_so_no_meio_vira_html_unico() -> None:
    primeira = tabela([ROTULOS] + dados(1, 2))
    meio = tabela([ROTULOS, ["Subtotal", None, None]] + dados(3, 4), mescladas=(1,), y0=40.0)
    ultima = tabela([ROTULOS] + dados(5, 6), y0=40.0)
    ligacoes = [ContinuidadeTabela(meio, ultima, 1), ContinuidadeTabela(primeira, meio, 1)]  # ordem embaralhada
    markdown = serializar_tabela(primeira, ligacoes)
    assert markdown.startswith("<table>\n")
    assert markdown.count("<tr>") == 3 + 3 + 2
    assert '<td colspan="3">Subtotal</td>' in markdown
    assert markdown.count("Item") == 1
    assert not e_continuacao(primeira, ligacoes) and e_continuacao(meio, ligacoes) and e_continuacao(ultima, ligacoes)


def test_rowspan_logo_apos_o_corte_e_preservado() -> None:
    anterior = tabela([ROTULOS] + dados(1, 1))
    continuacao = tabela_de_celulas(
        [(0, 0, 1, 1, "Item"), (0, 1, 1, 1, "Descrição"), (0, 2, 1, 1, "Valor"),
         (1, 0, 1, 2, "2"), (1, 1, 1, 1, "a"), (1, 2, 1, 1, "b"), (2, 1, 1, 1, "c"), (2, 2, 1, 1, "d")],
        n_linhas=3,
        y0=40.0,
    )
    assert serializar_tabela(anterior, [ContinuidadeTabela(anterior, continuacao, 1)]) == (
        "<table>\n<tr><td>Item</td><td>Descrição</td><td>Valor</td></tr>\n"
        "<tr><td>1</td><td>Descrição do item 1</td><td>10,00</td></tr>\n"
        '<tr><td rowspan="2">2</td><td>a</td><td>b</td></tr>\n<tr><td>c</td><td>d</td></tr>\n</table>'
    )


def test_todas_as_linhas_repetidas_anexa_zero_linhas() -> None:
    anterior = tabela([ROTULOS] + dados(1, 2))
    continuacao = tabela([ROTULOS], y0=40.0)
    ligacao = ContinuidadeTabela(anterior, continuacao, 1)
    assert serializar_tabela(anterior, [ligacao]) == serializar_tabela(anterior)


def test_continuacao_nao_e_emitida_sozinha() -> None:
    anterior = tabela([ROTULOS] + dados(1, 2))
    continuacao = tabela(dados(3, 4), y0=40.0)
    ligacoes = [ContinuidadeTabela(anterior, continuacao, 0)]
    assert e_continuacao(continuacao, ligacoes) is True
    assert e_continuacao(anterior, ligacoes) is False
    with pytest.raises(ValueError, match="continuação"):
        serializar_tabela(continuacao, ligacoes)


def test_cabeca_da_cadeia_segue_as_ligacoes_para_tras() -> None:
    """Item 11: a marca de continuação diz a página da cabeça, a que emite
    a tabela inteira — numa cadeia de três, a do primeiro trecho."""
    primeira, meio, ultima = tabela([ROTULOS]), tabela(dados(1, 2), y0=40.0), tabela(dados(3, 4), y0=60.0)
    ligacoes = [ContinuidadeTabela(meio, ultima, 0), ContinuidadeTabela(primeira, meio, 0)]  # ordem embaralhada
    assert cabeca_da_cadeia(ultima, ligacoes) is primeira
    assert cabeca_da_cadeia(meio, ligacoes) is primeira
    assert cabeca_da_cadeia(primeira, ligacoes) is primeira
    assert cabeca_da_cadeia(primeira, []) is primeira
    # gerador e ligação repetida: o mesmo contrato de `serializar_tabela`
    assert cabeca_da_cadeia(ultima, (ligacao for ligacao in ligacoes)) is primeira
    assert cabeca_da_cadeia(ultima, ligacoes + ligacoes) is primeira


def test_cabeca_da_cadeia_recusa_ligacoes_malformadas() -> None:
    """Para trás, o ciclo não é pego pelas outras verificações: entre dois
    trechos, cada um tem uma ligação chegando só."""
    a, b, c = tabela([ROTULOS]), tabela([ROTULOS], y0=40.0), tabela([ROTULOS], y0=60.0)
    with pytest.raises(ValueError, match="chegam ao mesmo trecho"):
        cabeca_da_cadeia(c, [ContinuidadeTabela(a, c, 0), ContinuidadeTabela(b, c, 0)])
    with pytest.raises(ValueError, match="ciclo"):
        cabeca_da_cadeia(a, [ContinuidadeTabela(a, b, 0), ContinuidadeTabela(b, a, 0)])


def test_marca_de_continuacao_conta_a_pagina_de_um() -> None:
    """Texto aprovado pelo usuário em 2026-12-08."""
    assert marca_de_continuacao(42) == "*(continuação da tabela da página 43: as linhas desta página saem lá)*"


def test_formulario_em_branco_cortado() -> None:
    anterior = tabela([TITULO, ROTULOS] + [[None] * 3] * 4, mescladas=(0,))
    continuacao = tabela([TITULO, ROTULOS] + [[None] * 3] * 2, mescladas=(0,), y0=40.0)
    markdown = serializar_tabela(anterior, [ContinuidadeTabela(anterior, continuacao, 2)])
    assert markdown.count("<tr>") == 6 + 2
    assert markdown.count("<tr><td></td><td></td><td></td></tr>") == 6


def test_ligacoes_malformadas_na_cadeia_levantam_e_fora_dela_nao_atrapalham() -> None:
    a, b, c = tabela([ROTULOS]), tabela([ROTULOS], y0=40.0), tabela([ROTULOS], y0=60.0)
    alheia = tabela([ROTULOS] + dados(1, 1), y0=300.0)
    with pytest.raises(ValueError, match="partem do mesmo trecho"):
        serializar_tabela(a, [ContinuidadeTabela(a, b, 0), ContinuidadeTabela(a, c, 0)])
    with pytest.raises(ValueError, match="chegam ao mesmo trecho"):
        serializar_tabela(a, [ContinuidadeTabela(a, c, 0), ContinuidadeTabela(b, c, 0)])
    # um ciclo exige um trecho com duas ligações chegando (b, aqui) ou uma cabeça que é continuação:
    # as duas verificações acima o pegam antes de qualquer laço infinito
    with pytest.raises(ValueError, match="chegam ao mesmo trecho"):
        serializar_tabela(a, [ContinuidadeTabela(a, b, 0), ContinuidadeTabela(b, c, 0), ContinuidadeTabela(c, b, 0)])
    with pytest.raises(ValueError, match="continuação"):
        serializar_tabela(a, [ContinuidadeTabela(a, b, 0), ContinuidadeTabela(b, a, 0)])
    # a ligação malformada entre a, b e c não impede a tabela alheia de sair
    assert serializar_tabela(alheia, [ContinuidadeTabela(a, b, 0), ContinuidadeTabela(a, c, 0)]) == serializar_tabela(alheia)


def test_paragrafo_vazio_antes_do_primeiro_nao_gera_quebra() -> None:
    assert serializar_tabela(tabela([["<p></p><p>a</p>", "b", "c"]])) == "| a | b | c |\n| --- | --- | --- |"
    assert serializar_tabela(tabela([["<p>a</p>b", "x<p>c</p>", "d"]])) == "| a<br>b | x<br>c | d |\n| --- | --- | --- |"


def test_barra_vertical_dentro_de_code_em_celula_e_escapada() -> None:
    """O GFM exige `\\|` também dentro de code span; sem isso o cabeçalho ganha
    uma célula a mais e a tabela inteira deixa de ser reconhecida."""
    assert serializar_tabela(tabela([["<p><code>a|b</code></p>", "x", "y"], ["1", "2", "3"]])) == (
        "| `a\\|b` | x | y |\n| --- | --- | --- |\n| 1 | 2 | 3 |"
    )


def test_gerador_e_ligacao_repetida_sao_aceitos() -> None:
    anterior = tabela([ROTULOS] + dados(1, 2))
    continuacao = tabela(dados(3, 4), y0=40.0)
    ligacao = ContinuidadeTabela(anterior, continuacao, 0)
    esperado = serializar_tabela(anterior, [ligacao])
    assert serializar_tabela(anterior, (l for l in [ligacao])) == esperado
    assert serializar_tabela(anterior, [ligacao, ligacao]) == esperado
    assert esperado.count("| 3 |") == 1


# --- recusas, entrada intacta e contexto da página ------------------------------


def test_recusa_objeto_sem_estrutura_e_com_falha() -> None:
    with pytest.raises(ValueError, match="estrutura de tabela"):
        serializar_tabela(texto(0.0, 0.0, 10.0, 10.0))
    com_falha = tabela([ROTULOS])
    com_falha.falhas.append(FalhaRegistrada(TipoFalha.VAZIO, 1, 0, com_falha.bbox, "nenhum bloco"))
    with pytest.raises(ValueError, match="sem falha"):
        serializar_tabela(com_falha)
    with pytest.raises(ValueError):
        serializar_texto(tabela([ROTULOS]), contexto_da_pagina(0, []))


def test_entrada_intacta() -> None:
    anterior = tabela([TITULO, ROTULOS] + dados(1, 2), mescladas=(0,))
    continuacao = tabela([TITULO, ROTULOS] + dados(3, 4), mescladas=(0,), y0=40.0)
    estrutura_a, estrutura_c = anterior.estrutura_tabela, continuacao.estrutura_tabela
    conteudos = [celula.conteudo for celula in estrutura_a.celulas + estrutura_c.celulas]

    serializar_tabela(anterior, [ContinuidadeTabela(anterior, continuacao, 2)])

    assert anterior.estrutura_tabela is estrutura_a and continuacao.estrutura_tabela is estrutura_c
    assert [celula.conteudo for celula in estrutura_a.celulas + estrutura_c.celulas] == conteudos


def test_pagina_com_tabela_nativa_e_texto_de_ocr_e_mista() -> None:
    """Formulário com um logotipo transcrito pelo OCR: a nota "todo o texto
    desta página foi extraído via OCR" seria falsa."""
    pagina = [tabela([ROTULOS] + dados(1, 2)), texto(0.0, 0.0, 100.0, 10.0, "Logotipo", proveniencia=Proveniencia.OCR)]
    assert contexto_da_pagina(0, pagina).toda_ocr is False


def test_tabela_vazia_nao_decide_a_nota() -> None:
    pagina = [tabela([[None] * 3]), texto(0.0, 0.0, 100.0, 10.0, "Lido por OCR", proveniencia=Proveniencia.OCR)]
    assert contexto_da_pagina(0, pagina).toda_ocr is True
    assert contexto_da_pagina(0, [tabela([ROTULOS])]).toda_ocr is False
