"""Testes de pdf_extractor.fase3.serializacao — texto, marcas, imagem e falha (itens 7, 9 e 10 da Fase 3).

Só HTML e objetos construídos à mão — a serialização opera sobre o
`conteudo` já pronto da Fase 2, sem PDF nem modelo. Os trechos de HTML são
os reais registrados em docs/validacao (páginas 4 e 5 do manual, OCR de
página inteira do PDF de 5 páginas, descrição do VLM e falhas do mesmo
PDF): cabeçalho com `<br/>`, headings `<h2>`/`<h3>`, negrito, checklist com
`<input type="checkbox">`, sobrescrito. Os casos cobrem cada conversão
decidida (e seu motivo), o escape desligado, o teste binário de página 100%
OCR, as duas marcas do Ramo 8, o bloco repetido com faixas de páginas e
intervalo de contador, a imagem descrita pelo VLM com a marca de descrição
(item 9), o marcador de falha com a frase de cada `TipoFalha` e a variante
com contagem (item 10), e o que cada função recusa. A tabela (item 8) está
em test_serializacao_tabela.py.
"""

from enum import StrEnum

import pytest

from pdf_extractor.fase3.cabecalho_rodape import detectar_cabecalhos_rodapes
from pdf_extractor.fase3.modelos import BlocoRepetido
from pdf_extractor.fase3.serializacao import (
    MARCA_DESCRICAO_VLM,
    MARCA_OCR,
    ContextoPagina,
    contexto_da_pagina,
    descrever_paginas,
    e_imagem_serializavel,
    e_texto_serializavel,
    html_para_markdown,
    marca_de_paginas,
    marcador_de_falha,
    nota_de_pagina_ocr,
    serializar_bloco_repetido,
    serializar_falha,
    serializar_imagem,
    serializar_texto,
)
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

CAIXA = BoundingBox(106.0, 80.0, 522.0, 172.0)
RODAPE = BoundingBox(50.0, 810.0, 300.0, 830.0)

# HTML real: manual, páginas 4 e 5 (docs/validacao/fase2-item5-reabertura-manual-real.md)
# e OCR de página inteira do PDF de 5 páginas (docs/validacao/fase2-ocr-pagina-inteira.md).
CABECALHO = "<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>"
TITULO_H2 = "<h2>1. APRESENTAÇÃO</h2>"
TITULO_H3 = "<h3>Instrução Normativa 05/2017</h3>"
ART_39 = (
    "<p>art. 39. As atividades de gestão e fiscalização da execução contratual são o conjunto de ações "
    "que tem por objetivo <b>aferir o cumprimento dos resultados previstos pela Administração</b> para os "
    "serviços contratados, <b>verificar a regularidade</b> das obrigações previdenciárias, fiscais e "
    "trabalhistas [...] com vista a <b>assegurar o cumprimento das cláusulas</b> avençadas e a solução de "
    "problemas relativos ao objeto.</p>"
)
CHECKLIST = (
    '<ul style="list-style-type: none;">'
    '<li><input checked="" type="checkbox"/> Assegurar que os recursos públicos serão aplicados em '
    "conformidade com o interesse público;</li>"
    '<li><input checked="" type="checkbox"/> Assegurar que o objeto contratado será entregue na quantidade, '
    "qualidade, na forma e tempo devidos;</li>"
    '<li><input checked="" type="checkbox"/> Assegurar que os contratos administrativos sejam fielmente '
    "executados pelas partes, buscando a finalidade pública; e</li>"
    '<li><input checked="" type="checkbox"/> Aferir o cumprimento das obrigações acessórias pelo contratado '
    "em conformidade com a legislação vigente.</li></ul>"
)


def texto(conteudo: str | None, proveniencia: Proveniencia = Proveniencia.NATIVA, **kwargs) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=kwargs.pop("bbox", CAIXA),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
        conteudo=conteudo,
        proveniencia=proveniencia,
        **kwargs,
    )


def imagem_descrita(descricao: str = "<p>Fundo decorativo azul.</p>") -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=CAIXA,
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=False,
        conteudo=descricao,
        proveniencia=Proveniencia.VLM,
    )


def tabela() -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=CAIXA,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.PARSER_TABELA,
        estrutura_tabela=EstruturaTabela(n_linhas=1, n_colunas=1),
    )


def com_falha() -> ObjetoGeometrico:
    return texto(
        None,
        Proveniencia.OCR,
        falhas=[FalhaRegistrada(TipoFalha.VAZIO, 1, 0, CAIXA, "nenhum bloco do OCR cobre a região")],
    )


# --- html_para_markdown ----------------------------------------------------


def test_heading_sai_em_atx_sem_escape_do_ponto() -> None:
    assert html_para_markdown(TITULO_H2) == "## 1. APRESENTAÇÃO"
    assert html_para_markdown(TITULO_H3) == "### Instrução Normativa 05/2017"


def test_quebra_de_linha_vira_barra_invertida_visivel() -> None:
    assert html_para_markdown(CABECALHO) == "MANUAL DE\\\nGESTÃO E FISCALIZAÇÃO\\\nDE CONTRATOS"


def test_negrito_e_colchetes_do_texto_real() -> None:
    markdown = html_para_markdown(ART_39)
    assert markdown.startswith("art. 39. As atividades")
    assert "**aferir o cumprimento dos resultados previstos pela Administração**" in markdown
    assert "**verificar a regularidade**" in markdown
    assert "**assegurar o cumprimento das cláusulas**" in markdown
    assert "[...]" in markdown  # escape_misc desligado: colchete não ganha barra


def test_checklist_do_ocr_vira_lista_de_tarefas_gfm() -> None:
    assert html_para_markdown(CHECKLIST) == (
        "- [x] Assegurar que os recursos públicos serão aplicados em conformidade com o interesse público;\n"
        "- [x] Assegurar que o objeto contratado será entregue na quantidade, qualidade, na forma e tempo devidos;\n"
        "- [x] Assegurar que os contratos administrativos sejam fielmente executados pelas partes, "
        "buscando a finalidade pública; e\n"
        "- [x] Aferir o cumprimento das obrigações acessórias pelo contratado em conformidade com a "
        "legislação vigente."
    )


def test_caixa_desmarcada_e_input_que_nao_e_caixa() -> None:
    assert html_para_markdown('<ul><li><input type="checkbox"/> Pendente</li></ul>') == "- [ ] Pendente"
    assert html_para_markdown('<p>Nome: <input type="text"/> fim</p>') == "Nome: fim"


def test_sobrescrito_e_subscrito_nao_colam_no_texto() -> None:
    """Caso real da reabertura do item 5 da Fase 2: o OCR escreve
    `51.629/2022<sup>1</sup>`; sem símbolo, a biblioteca entregaria
    `51.629/20221`."""
    assert html_para_markdown("<p>Decreto Rio nº 51.629/2022<sup>1</sup>, e H<sub>2</sub>O.</p>") == (
        "Decreto Rio nº 51.629/2022^1^, e H~2~O."
    )


def test_formula_vira_latex_entre_cifroes_sem_escapar_o_latex() -> None:
    assert html_para_markdown("<p>Seja <math>x_1^2 + y_{2}</math> a soma.</p>") == "Seja $x_1^2 + y_{2}$ a soma."
    assert html_para_markdown('<math display="block">\\sum_{i=1}^{n} a_i</math>') == "$$\\sum_{i=1}^{n} a_i$$"
    assert html_para_markdown("<p>Vazia <math></math> aqui</p>") == "Vazia aqui"


def test_asterisco_e_sublinhado_do_texto_sao_escapados() -> None:
    assert html_para_markdown("<p>Valor * 2 e nome_do_campo</p>") == "Valor \\* 2 e nome\\_do\\_campo"


def test_cifrao_e_menor_que_do_texto_sao_escapados_mas_a_formula_nao() -> None:
    """`$…$` é o delimitador de fórmula que introduzimos; "R$" é comum em
    pt-BR. `<` seguido de letra é lido como tag por qualquer renderizador."""
    assert html_para_markdown("<p>R$ 1.000,00 e x < 5</p>") == "R\\$ 1.000,00 e x \\< 5"
    assert html_para_markdown("<p>Preencha &lt;nome&gt; e <math>$a_1$</math></p>") == "Preencha \\<nome> e $a_1$"
    assert html_para_markdown("<table><tr><td>US$ 3</td><td>b</td></tr><tr><td>1</td><td>2</td></tr></table>") == (
        "| US\\$ 3 | b |\n| --- | --- |\n| 1 | 2 |"
    )


@pytest.mark.parametrize(
    ("html", "markdown"),
    [
        pytest.param("<p>Use &amp;amp; para o e comercial</p>", "Use \\&amp; para o e comercial", id="entidade nomeada"),
        pytest.param("<p>&amp;lt;b&amp;gt; abre o negrito</p>", "\\&lt;b\\&gt; abre o negrito", id="duas no mesmo trecho"),
        pytest.param("<p>&amp;#60; &amp;#x3C; &amp;#X3c;</p>", "\\&#60; \\&#x3C; \\&#X3c;", id="numéricas decimal e hexadecimal"),
        pytest.param(
            "<p>&amp;#12345678; &amp;#x1234567;</p>",
            "\\&#12345678; \\&#x1234567;",
            id="numéricas longas: o cmark-gfm do GitHub ainda as lê",
        ),
        pytest.param("<h2>&amp;copy; no título</h2>", "## \\&copy; no título", id="em heading"),
        pytest.param("<p>Tom &amp; Jerry, P&amp;D e AT&amp;T</p>", "Tom & Jerry, P&D e AT&T", id="e comercial solto"),
        pytest.param(
            "<p>&amp;foo; &amp;#; &amp;#x; &amp;#abc; &amp;amp sem ponto e vírgula</p>",
            "&foo; &#; &#x; &#abc; &amp sem ponto e vírgula",
            id="o que o CommonMark não lê como referência",
        ),
        pytest.param("<p><code>&amp;amp;</code></p>", "`&amp;`", id="code span é literal, sem barra"),
        pytest.param(
            "<p>&amp;Ccedil; &amp;frac12; &amp;Amp; &amp;CounterClockwiseContourIntegral;</p>",
            "\\&Ccedil; \\&frac12; &Amp; \\&CounterClockwiseContourIntegral;",
            id="nome com maiúscula, com dígito, caixa errada e só do HTML5",
        ),
    ],
)
def test_e_comercial_que_comeca_referencia_de_entidade_e_escapado(html: str, markdown: str) -> None:
    """Texto do documento que diga "&amp;" — escrito assim no PDF, como num
    manual de HTML — sairia certo no Markdown bruto e apareceria como "&"
    para quem lê renderizado (achado da revisão da frente A3 da reabertura
    da Fase 2; decisão do usuário, 2026-11-09). Só o `&` que o CommonMark
    leria como referência ganha barra."""
    assert html_para_markdown(html) == markdown


def test_e_comercial_de_entidade_em_celula_e_em_tabela_html() -> None:
    """Em pipe-table a célula passa pelo mesmo escape; a tabela que fica em
    HTML guarda a entidade como entidade, que o bloco HTML mostra certo."""
    pipe = "<table><tr><td>&amp;amp;</td><td>b</td></tr><tr><td>1</td><td>2</td></tr></table>"
    assert html_para_markdown(pipe) == "| \\&amp; | b |\n| --- | --- |\n| 1 | 2 |"
    mesclada = html_para_markdown('<table><tr><td colspan="2">&amp;amp;</td></tr><tr><td>1</td><td>2</td></tr></table>')
    assert '<td colspan="2">&amp;amp;</td>' in mesclada and "\\&" not in mesclada


@pytest.mark.parametrize(
    ("html", "markdown"),
    [
        pytest.param("<p>``` código</p>", "\\``` código", id="cerca de crases que abre o parágrafo"),
        pytest.param("<p>~~~~~ Legenda</p>", "\\~~~~~ Legenda", id="cerca de tis"),
        pytest.param("<p>[...]: requisitos</p>", "\\[...]: requisitos", id="definição de link"),
        pytest.param("<p>---</p>", "\\---", id="régua"),
        pytest.param("<p>Texto<br/>---</p>", "Texto\\\n\\---", id="sublinhado de título depois de <br>"),
        pytest.param("<p>Título do PDF\n=====</p>", "Título do PDF\n\\=====", id="sublinhado depois de quebra de linha (resposta do VLM)"),
        pytest.param("<p>linha um\n``` dois</p>", "linha um\n\\``` dois", id="cerca depois de quebra de linha"),
        pytest.param("<ul><li>---</li></ul>", "- \\---", id="item de lista só de hifens"),
        pytest.param("<p><b>x</b>\n---</p>", "**x**\n\\---", id="linha depois de tag inline"),
        pytest.param("<p><span>``` x</span></p>", "\\``` x", id="primeiro texto de tag inline abre a linha"),
        pytest.param("<p>a ``` b e [x]: y e --- z</p>", "a ``` b e [x]: y e --- z", id="no meio da linha, sem barra"),
        pytest.param("<h2>``` título</h2>", "## ``` título", id="heading é linha só"),
        pytest.param(
            "<table><tr><td>---</td><td>[a]: b</td></tr><tr><td>1</td><td>2</td></tr></table>",
            "| --- | [a]: b |\n| --- | --- |\n| 1 | 2 |",
            id="célula é linha só",
        ),
        pytest.param("<p>1. Item</p>", "1. Item", id="lista continua o risco aceito"),
        pytest.param("<p>&gt; citação</p>", "> citação", id="citação continua o risco aceito"),
        pytest.param("<p>- item</p>", "- item", id="marcador de lista sem construção depois, sem barra"),
        pytest.param("<p>-5 graus</p>", "-5 graus", id="hífen colado a número não é régua"),
        pytest.param("<p>a<br/> ---</p>", "a\\\n \\---", id="régua com recuo depois de <br>"),
        # Depois de um prefixo de bloco, o conteúdo abre bloco também.
        pytest.param("<p>&gt; ``` x</p>", "> \\``` x", id="cerca depois de citação"),
        pytest.param("<p>&gt;```x</p>", ">\\```x", id="cerca colada à citação"),
        pytest.param("<p>- [x]: y</p>", "- \\[x]: y", id="definição de link depois de marcador de lista"),
        pytest.param("<p>1. [x]: y</p>", "1. \\[x]: y", id="definição de link depois de número"),
        pytest.param("<p>+ ---</p>", "+ \\---", id="régua depois de marcador de lista"),
        pytest.param(
            '<ul><li><input type="checkbox" checked/>[...]: requisitos</li></ul>',
            "- [x] \\[...]: requisitos",
            id="definição de link depois da nossa caixa de seleção",
        ),
        # A passada é sobre as linhas do Markdown, não nó a nó.
        pytest.param("<p>Título\n<u>---</u></p>", "Título\n\\---", id="quebra de linha no fim do nó anterior"),
        pytest.param("<p><span>[x]</span>: y</p>", "\\[x]: y", id="definição de link partida entre nós"),
        pytest.param("<p>``<u>`</u> x</p>", "\\``` x", id="cerca partida entre nós"),
        pytest.param("<p><!-- c -->[x]: y</p>", "\\[x]: y", id="depois de comentário HTML descartado"),
        pytest.param("<p>&nbsp;[x]: y</p>", "\\[x]: y", id="depois de espaço inseparável aparado"),
        pytest.param("<ul><li>&nbsp;``` x</li></ul>", "- \\``` x", id="espaço inseparável em item de lista"),
        pytest.param("<p><del>~nota</del> fim</p>", "\\~~~nota~~ fim", id="cerca montada pela conversão de <del>"),
        pytest.param("<p><sub>~~x</sub> y</p>", "\\~~~x~ y", id="cerca montada pela conversão de <sub>"),
        # O que a própria conversão emite passa protegido.
        pytest.param("<hr/><p>Nota.</p>", "---\n\nNota.", id="régua da conversão"),
        pytest.param("<pre>``` dentro\n---</pre>", "```\n``` dentro\n---\n```", id="bloco pre da conversão"),
    ],
)
def test_construcao_que_esconde_texto_no_inicio_da_linha_e_escapada(html: str, markdown: str) -> None:
    """Cerca de código engole o resto do documento, definição de link some,
    linha só de `-` ou `=` vira régua ou título — o revisor humano não vê o
    texto, medido com o cmark-gfm e o markdown-it (achado da revisão da
    frente A3 da reabertura da Fase 2; decisão do usuário, 2026-11-10).
    Lista, citação e título, que mostram o texto, continuam sem barra; os
    casos de prefixo de bloco, partida entre nós, comentário, espaço
    inseparável e til da conversão vieram da segunda revisão adversarial."""
    assert html_para_markdown(html) == markdown


@pytest.mark.parametrize(
    ("html", "markdown"),
    [
        pytest.param(
            "<p>Veja https://prefeitura.rio/exibe_conteudo?id=4_5 agora</p>",
            "Veja https://prefeitura.rio/exibe_conteudo?id=4_5 agora",
            id="sublinhado na URL",
        ),
        pytest.param(
            "<p>https://exemplo.com.br/?a=1&amp;amp;b=2&amp;c=$3</p>",
            "https://exemplo.com.br/?a=1&amp;b=2&c=$3",
            id="entidade e cifrão na URL",
        ),
        pytest.param(
            "<p>Acesse www.rio.rj.gov.br/cgm_rio.</p>",
            "Acesse www.rio.rj.gov.br/cgm_rio.",
            id="www e ponto final fora da URL",
        ),
        pytest.param("<p>(ver https://a.br/x_y) e_z</p>", "(ver https://a.br/x_y) e\\_z", id="entre parênteses"),
        pytest.param(
            "<p>https://a.br/x_ *nota*</p>",
            "https://a.br/x_ \\*nota\\*",
            id="pontuação colada ao fim fica crua (escapada, a barra entraria no link)",
        ),
        pytest.param("<p>https://a.br/?q=1&amp;amp;</p>", "https://a.br/?q=1&amp;", id="entidade colada ao fim fica crua"),
        pytest.param("<p>texto_https://a.br/x_y</p>", "texto\\_https://a.br/x_y", id="depois de sublinhado ainda é URL no GFM"),
        pytest.param("<p>textohttps://a.br/x_y</p>", "textohttps://a.br/x\\_y", id="colada a uma letra não é URL"),
        pytest.param(
            "<table><tr><td>https://a.br/x|y_z</td><td>b</td></tr><tr><td>1</td><td>2</td></tr></table>",
            "| https://a.br/x\\|y_z | b |\n| --- | --- |\n| 1 | 2 |",
            id="barra vertical em célula escapada também na URL",
        ),
        # O esquema, como o cmark-gfm do GitHub o reconhece: não colado a letra.
        pytest.param(
            "<p>Disponível em: &lt;https://www.planalto.gov.br/ccivil_03/lei_8666.htm&gt;.</p>",
            "Disponível em: \\<https://www.planalto.gov.br/ccivil_03/lei_8666.htm>.",
            id="referência ABNT entre sinais de menor e maior",
        ),
        pytest.param("<p>“https://www.rio.rj.gov.br/web/cgm_rio”</p>", "“https://www.rio.rj.gov.br/web/cgm_rio”", id="entre aspas"),
        pytest.param("<p>Portal:https://a.br/x_y</p>", "Portal:https://a.br/x_y", id="depois de dois-pontos"),
        pytest.param("<p>1https://a.br/x_y</p>", "1https://a.br/x_y", id="depois de dígito"),
        pytest.param("<p>HTTPS://a.br/x_y</p>", "HTTPS://a.br/x_y", id="esquema em maiúsculas"),
        pytest.param("<p>(https://a.br/x_y)</p>", "(https://a.br/x_y)", id="depois de parêntese"),
        # www. só depois de início, espaço, `*`, `_`, `~` ou `(`.
        pytest.param("<p>~www.a.br/x_y</p>", "~www.a.br/x_y", id="www depois de til"),
        pytest.param("<p>(www.a.br/x_y)</p>", "(www.a.br/x_y)", id="www depois de parêntese"),
        pytest.param("<p>ver.www.a.br/x_y</p>", "ver.www.a.br/x\\_y", id="www depois de ponto não é URL"),
        # Sem domínio, o GitHub não faz link: o texto segue o escape.
        pytest.param("<p>www._x_ e https://_x_ fim</p>", "www.\\_x\\_ e https://\\_x\\_ fim", id="sem letra ou dígito depois"),
        # A URL termina no `<`, que é escapado como texto.
        pytest.param("<p>https://a.br/x&lt;b&gt;</p>", "https://a.br/x\\<b>", id="URL termina no sinal de menor"),
    ],
)
def test_url_solta_fica_sem_escape(html: str, markdown: str) -> None:
    """O GitHub transforma a URL solta em link tomando o texto cru; uma barra
    dentro dela aparecia no link e corrompia o endereço (`%5C`), medido com o
    cmark-gfm. A URL é a que o cmark-gfm reconhece, com a pontuação colada
    ao fim, que ele tira do link sozinho (decisão do usuário, 2026-11-10;
    regra do esquema e do domínio da segunda revisão adversarial)."""
    assert html_para_markdown(html) == markdown


def test_escape_misc_desligado_nao_poe_barra_em_hifen_nem_ponto() -> None:
    assert html_para_markdown("<p><b>Acórdão 2204/2010 - Plenário</b></p>") == "**Acórdão 2204/2010 - Plenário**"
    assert html_para_markdown("<p>Item 1. e 2) seguem.</p>") == "Item 1. e 2) seguem."


def test_italico_paragrafos_e_espacos() -> None:
    assert html_para_markdown("<p>Um <i>itálico</i>.</p><p>Dois.</p>") == "Um *itálico*.\n\nDois."
    assert html_para_markdown("<p>  espaços   múltiplos </p>") == "espaços múltiplos"
    assert html_para_markdown("<p>Texto <span class='x'>com span</span> fim</p>") == "Texto com span fim"


@pytest.mark.parametrize("html", ["", "   ", "<p></p>", "<p> </p>", "<ul></ul>"])
def test_conteudo_vazio_nao_emite_nada(html: str) -> None:
    assert html_para_markdown(html) == ""


def test_tabela_sem_mescla_vira_pipe_table_com_primeira_linha_de_cabecalho() -> None:
    html = "<table><tr><td>Item</td><td>Valor</td></tr><tr><td>a</td><td>b<br/>c</td></tr></table>"
    assert html_para_markdown(html) == "| Item | Valor |\n| --- | --- |\n| a | b<br>c |"


def test_barra_vertical_em_celula_de_pipe_table_e_escapada() -> None:
    """Sem isso a célula "a | b" abriria uma coluna a mais e a tabela
    deixaria de alinhar com o cabeçalho em silêncio."""
    html = "<table><tr><td>a | b</td><td>c</td></tr><tr><td>1</td><td>2</td></tr></table>"
    assert html_para_markdown(html) == "| a \\| b | c |\n| --- | --- |\n| 1 | 2 |"
    assert html_para_markdown("<p>a | b</p>") == "a | b"


def test_quebra_no_fim_do_bloco_nao_deixa_barra_solta() -> None:
    assert html_para_markdown("<p>a<br/></p>") == "a"
    assert html_para_markdown("<ul><li>item<br/></li></ul>") == "- item"
    assert html_para_markdown("<p>a<br/><br/>b</p>") == "a\\\n\\\nb"


def test_tabela_com_mescla_fica_em_html_normalizado() -> None:
    """O HTML da tabela, com espaço colapsado e `<br/>` normalizado."""
    html = (
        "<p>Antes.</p>\n<table>\n  <tr><td colspan=\"2\">Título</td></tr>\n"
        "  <tr><td rowspan=\"1\">a</td><td>b<br/>c</td></tr>\n</table>"
    )
    assert html_para_markdown(html) == (
        "Antes.\n\n"
        '<table>\n<tr><td colspan="2">Título</td></tr>\n<tr><td rowspan="1">a</td><td>b<br>c</td></tr>\n</table>'
    )


def test_mescla_e_lida_do_atributo_nao_do_texto() -> None:
    html = "<table><tr><td>colspan=2 é um atributo</td><td>B</td></tr><tr><td>1</td><td>2</td></tr></table>"
    assert html_para_markdown(html) == "| colspan=2 é um atributo | B |\n| --- | --- |\n| 1 | 2 |"


def test_tabela_aninhada_ou_linha_sem_celula_levam_a_tabela_a_html() -> None:
    """Em pipe, os pipes da tabela interna vazariam para a linha da externa, e
    uma `<tr>` vazia sairia como `|` solto, que encerra a pipe-table."""
    aninhada = "<table><tr><td><table><tr><td>i1</td><td>i2</td></tr></table></td><td>x</td></tr><tr><td>1</td><td>2</td></tr></table>"
    assert html_para_markdown(aninhada) == (
        "<table>\n<tr><td><table>\n<tr><td>i1</td><td>i2</td></tr>\n</table></td><td>x</td></tr>\n<tr><td>1</td><td>2</td></tr>\n</table>"
    )
    vazia = "<table><tr><td>a</td><td>b</td></tr><tr></tr><tr><td>c</td><td>d</td></tr></table>"
    assert html_para_markdown(vazia) == "<table>\n<tr><td>a</td><td>b</td></tr>\n<tr></tr>\n<tr><td>c</td><td>d</td></tr>\n</table>"


def test_linhas_de_tamanhos_diferentes_ou_caption_levam_a_tabela_a_html() -> None:
    """Achados da revisão da frente A1 da reabertura da Fase 2, com o
    `<table>` do OCR chegando como conteúdo: em pipe, a linha com mais
    células que o cabeçalho perde as de sobra ao renderizar (cmark-gfm e
    markdown-it), e o `<caption>` sai como parágrafo antes da primeira
    linha, sem a linha delimitadora — não vira tabela. Decisão do usuário
    em 2026-12-07."""
    irregular = "<table><tr><td>Cabeçalho</td></tr><tr><td>um</td><td>dois</td><td>três</td></tr></table>"
    assert html_para_markdown(irregular) == (
        "<table>\n<tr><td>Cabeçalho</td></tr>\n<tr><td>um</td><td>dois</td><td>três</td></tr>\n</table>"
    )
    com_legenda = "<table><caption>Quadro 1</caption><tr><td>a</td><td>b</td></tr><tr><td>1</td><td>2</td></tr></table>"
    assert html_para_markdown(com_legenda) == (
        "<table><caption>Quadro 1</caption>\n<tr><td>a</td><td>b</td></tr>\n<tr><td>1</td><td>2</td></tr>\n</table>"
    )
    regular_com_secoes = (
        "<table><thead><tr><th>a</th><th>b</th></tr></thead><tbody><tr><td>1</td><td>2</td></tr></tbody></table>"
    )
    assert html_para_markdown(regular_com_secoes) == "| a | b |\n| --- | --- |\n| 1 | 2 |"


def test_tabela_aninhada_vai_junto_com_a_externa_mesclada() -> None:
    html = '<table><tr><td colspan="2"><table><tr><td>in</td></tr></table></td></tr><tr><td>a</td><td>b</td></tr></table>'
    assert html_para_markdown(html) == (
        '<table>\n<tr><td colspan="2"><table>\n<tr><td>in</td></tr>\n</table></td></tr>\n<tr><td>a</td><td>b</td></tr>\n</table>'
    )


def test_marcador_protegido_dentro_de_outro_e_restaurado() -> None:
    """Fórmula dentro de tabela mesclada: `re.sub` não reexamina o que
    inseriu, então a restauração roda em laço."""
    html = '<table><tr><td colspan="2"><math>x_1</math></td></tr><tr><td>a</td><td>b</td></tr></table>'
    markdown = html_para_markdown(html)
    assert "$x_1$" in markdown
    assert "" not in markdown and "" not in markdown


def test_caractere_de_uso_privado_do_documento_nao_e_confundido_com_marcador() -> None:
    """O manual real tem 36 caracteres de uso privado (Wingdings). Um que
    imite o formato do marcador passa intacto, sem erro nem duplicação."""
    assert html_para_markdown("<p>texto 0:7 estranho</p>") == "texto 0:7 estranho"
    assert html_para_markdown("<p>a 0:0 <math>x</math>  b</p>") == "a 0:0 $x$  b"


def test_quebra_de_linha_dentro_da_formula_nao_parte_o_heading_nem_a_lista() -> None:
    assert html_para_markdown("<h2>Seja <math>a\n+ b</math> dado</h2>") == "## Seja $a + b$ dado"
    assert html_para_markdown("<ul><li>Item <math>a\r\n+ b</math> fim</li><li>dois</li></ul>") == (
        "- Item $a + b$ fim\n- dois"
    )
    assert html_para_markdown("<p><math>$x$</math> e <math display=block>y</math></p>") == "$x$ e $$y$$"


def test_formula_com_barra_vertical_em_celula_mantem_a_tabela_em_html() -> None:
    html = "<table><tr><td><math>|x|</math></td><td>B</td></tr><tr><td>1</td><td>2</td></tr></table>"
    assert html_para_markdown(html) == "<table>\n<tr><td>$|x|$</td><td>B</td></tr>\n<tr><td>1</td><td>2</td></tr>\n</table>"


def test_quebra_no_fim_de_tag_inline_nao_quebra_a_enfase() -> None:
    assert html_para_markdown("<p><b>Título:<br/></b>texto</p>") == "**Título:** texto"
    assert html_para_markdown("<p><br/>linha</p>") == "linha"
    assert html_para_markdown("<p>a</p><br/><p>b</p>") == "a\n\nb"


def test_heading_vazio_nao_e_emitido_e_cerquilha_final_ganha_barra() -> None:
    assert html_para_markdown("<h2></h2>") == ""
    assert html_para_markdown("<h2> </h2><p>x</p>") == "x"
    assert html_para_markdown("<h2>Tópico #</h2>") == "## Tópico \\#"
    assert html_para_markdown("<h2>C#</h2>") == "## C#"


def test_checked_so_como_atributo_proprio() -> None:
    assert html_para_markdown('<ul><li><input type="checkbox" aria-checked="false"/> a</li></ul>') == "- [ ] a"
    assert html_para_markdown("<ul><li><input type=checkbox checked> b</li></ul>") == "- [x] b"
    assert html_para_markdown('<ul><li><input checked="checked" type="checkbox"/> c</li></ul>') == "- [x] c"


def test_rowspan_zero_e_mescla_e_tabela_em_html_sai_como_bloco() -> None:
    html = 'Antes<table><tr><td rowspan="0">a</td><td>b</td></tr><tr><td>c</td></tr></table>Depois'
    assert html_para_markdown(html) == (
        'Antes\n\n<table>\n<tr><td rowspan="0">a</td><td>b</td></tr>\n<tr><td>c</td></tr>\n</table>\n\nDepois'
    )


# --- contexto da página e nota ----------------------------------------------


def test_contexto_rejeita_numero_negativo() -> None:
    with pytest.raises(ValueError):
        ContextoPagina(numero=-1, toda_ocr=False)


def test_pagina_toda_ocr_so_conta_texto() -> None:
    """Tabela sem célula com texto, imagem descrita, falha e texto vazio não
    entram na conta (tabela com texto conta como nativo — item 8)."""
    pagina = [
        texto(TITULO_H2, Proveniencia.OCR),
        texto(ART_39, Proveniencia.OCR),
        texto("<p></p>", Proveniencia.NATIVA),
        texto("<p>&nbsp;</p>", Proveniencia.NATIVA),
        tabela(),
        imagem_descrita(),
        com_falha(),
    ]
    contexto = contexto_da_pagina(2, pagina)
    assert contexto == ContextoPagina(numero=2, toda_ocr=True)
    assert nota_de_pagina_ocr(contexto) == "*(Página 3: todo o texto desta página foi extraído via OCR)*"


def test_pagina_mista_e_pagina_sem_texto_nao_recebem_nota() -> None:
    mista = contexto_da_pagina(0, [texto(TITULO_H2), texto(ART_39, Proveniencia.OCR)])
    assert mista.toda_ocr is False
    assert nota_de_pagina_ocr(mista) == ""

    sem_texto = contexto_da_pagina(0, [tabela(), imagem_descrita(), com_falha()])
    assert sem_texto.toda_ocr is False
    assert nota_de_pagina_ocr(sem_texto) == ""
    assert contexto_da_pagina(0, []).toda_ocr is False


def test_imagem_com_texto_nao_decide_a_nota() -> None:
    """Imagem é do item 9; a nota fala dos objetos de texto."""
    imagem = ObjetoGeometrico(
        bbox=CAIXA,
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=True,
        conteudo=CABECALHO,
        proveniencia=Proveniencia.OCR,
    )
    assert e_texto_serializavel(imagem) is False
    assert contexto_da_pagina(0, [imagem]).toda_ocr is False
    assert contexto_da_pagina(0, [imagem, texto(ART_39, Proveniencia.OCR)]).toda_ocr is True


# --- serializar_texto -------------------------------------------------------

MISTA = ContextoPagina(numero=3, toda_ocr=False)
TODA_OCR = ContextoPagina(numero=0, toda_ocr=True)


def test_nativo_sai_sem_marca() -> None:
    assert serializar_texto(texto(TITULO_H2), MISTA) == "## 1. APRESENTAÇÃO"
    assert serializar_texto(texto(ART_39), MISTA).startswith("art. 39.")


def test_ocr_em_pagina_mista_leva_marca_em_paragrafo_proprio() -> None:
    """A marca antes do bloco, separada por linha em branco: colada, ela
    quebraria o heading e se fundiria ao parágrafo."""
    assert serializar_texto(texto(CABECALHO, Proveniencia.OCR), MISTA) == (
        f"{MARCA_OCR}\n\nMANUAL DE\\\nGESTÃO E FISCALIZAÇÃO\\\nDE CONTRATOS"
    )
    assert serializar_texto(texto(TITULO_H2, Proveniencia.OCR), MISTA) == f"{MARCA_OCR}\n\n## 1. APRESENTAÇÃO"
    assert MARCA_OCR == "*(texto extraído via OCR)*"


def test_ocr_em_pagina_toda_ocr_nao_leva_marca_por_bloco() -> None:
    assert serializar_texto(texto(TITULO_H2, Proveniencia.OCR), TODA_OCR) == "## 1. APRESENTAÇÃO"
    assert serializar_texto(texto(CHECKLIST, Proveniencia.OCR), TODA_OCR).startswith("- [x] Assegurar")


def test_texto_vazio_nao_emite_nem_marca() -> None:
    assert serializar_texto(texto("<p> </p>", Proveniencia.OCR), MISTA) == ""


@pytest.mark.parametrize(
    "objeto",
    [
        pytest.param(com_falha(), id="falha registrada"),
        pytest.param(tabela(), id="estrutura de tabela"),
        pytest.param(imagem_descrita(), id="descrição de VLM"),
        pytest.param(texto(None), id="sem conteúdo"),
        pytest.param(texto("<p>decorativo?</p>", Proveniencia.NENHUMA), id="proveniência nenhuma"),
    ],
)
def test_serializar_texto_recusa_o_que_e_de_outro_item(objeto: ObjetoGeometrico) -> None:
    assert e_texto_serializavel(objeto) is False
    with pytest.raises(ValueError):
        serializar_texto(objeto, MISTA)


# --- bloco repetido ---------------------------------------------------------


@pytest.mark.parametrize(
    ("paginas", "esperado"),
    [
        ((0, 1, 2, 3), "1–4"),
        ((0, 2, 4), "1, 3 e 5"),
        ((0, 1, 2, 4), "1–3 e 5"),
        ((0, 1, 3, 4, 7), "1–2, 4–5 e 8"),
        ((3,), "4"),
    ],
)
def test_descrever_paginas_distingue_faixa_de_ocorrencia_isolada(paginas: tuple[int, ...], esperado: str) -> None:
    assert descrever_paginas(paginas) == esperado


def test_bloco_identico_mostra_a_representante_e_a_faixa_de_paginas() -> None:
    bloco = BlocoRepetido(tuple(texto(CABECALHO) for _ in range(48)), tuple(range(48)))
    assert serializar_bloco_repetido(bloco) == (
        "MANUAL DE\\\nGESTÃO E FISCALIZAÇÃO\\\nDE CONTRATOS\n\n*(repetido nas páginas 1–48)*"
    )


def test_bloco_de_ocr_leva_a_marca_de_ocr_antes() -> None:
    """Fora de qualquer página, a nota de página nunca cobre o bloco."""
    bloco = BlocoRepetido(tuple(texto(CABECALHO, Proveniencia.OCR) for _ in range(5)), (0, 1, 2, 3, 4))
    assert serializar_bloco_repetido(bloco) == (
        f"{MARCA_OCR}\n\nMANUAL DE\\\nGESTÃO E FISCALIZAÇÃO\\\nDE CONTRATOS\n\n*(repetido nas páginas 1–5)*"
    )


def test_contador_expoe_o_intervalo_junto_das_paginas() -> None:
    """Mitigação prometida no item 3: "ANEXO 1" (p.10) e "ANEXO 2" (p.11)
    agrupados como contador ficam recuperáveis pelo intervalo."""
    bloco = BlocoRepetido((texto("<p>ANEXO 1</p>"), texto("<p>ANEXO 2</p>")), (9, 10))
    assert marca_de_paginas(bloco) == "*(repetido nas páginas 10–11; contador de 1 a 2)*"
    assert serializar_bloco_repetido(bloco) == "ANEXO 1\n\n*(repetido nas páginas 10–11; contador de 1 a 2)*"


def test_dois_contadores_viram_dois_intervalos() -> None:
    """Rodapé fundido pelo PyMuPDF, caso real do item 3: "Página 1 de 4 1"."""
    bloco = BlocoRepetido(
        (texto("<p>Página 1 de 4 1</p>"), texto("<p>Página 2 de 4 2</p>"), texto("<p>Página 4 de 4 4</p>")),
        (0, 1, 3),
    )
    assert marca_de_paginas(bloco) == "*(repetido nas páginas 1–2 e 4; contador de 1 a 4 e contador de 1 a 4)*"


def test_bloco_do_item_3_de_ponta_a_ponta() -> None:
    """O detector do item 3 agrupa "Página 18"/"Página 19" e a serialização
    mostra a primeira com o intervalo do contador."""
    paginas = [
        [texto("<p>Parágrafo um.</p>"), texto("<p>Página 18</p>", bbox=RODAPE)],
        [texto("<p>Parágrafo dois.</p>"), texto("<p>Página 19</p>", bbox=RODAPE)],
    ]
    blocos, _ = detectar_cabecalhos_rodapes(paginas)
    [bloco] = blocos
    assert serializar_bloco_repetido(bloco) == "Página 18\n\n*(repetido nas páginas 1–2; contador de 18 a 19)*"


def test_bloco_cuja_representante_e_imagem_sai_com_a_marca_de_descricao() -> None:
    """Logotipo com descrição idêntica em duas páginas, agrupado pelo item 3."""
    bloco = BlocoRepetido((imagem_descrita(), imagem_descrita()), (0, 1))
    assert serializar_bloco_repetido(bloco) == (
        f"{MARCA_DESCRICAO_VLM}\n\nFundo decorativo azul.\n\n*(repetido nas páginas 1–2)*"
    )


def test_bloco_cuja_representante_nao_e_texto_nem_imagem_descrita_e_recusado() -> None:
    sem_descricao = imagem_descrita()
    sem_descricao.conteudo = None
    with pytest.raises(ValueError, match="representante"):
        serializar_bloco_repetido(BlocoRepetido((sem_descricao, imagem_descrita()), (0, 1)))


# --- imagem (item 9) --------------------------------------------------------

DESCRICAO_REAL = (
    "<p>A imagem mostra um logotipo estilizado com aspas grandes em azul escuro e o texto “O que diz a... "
    "Legislação” em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há "
    "texto legível, na verdade o texto está presente e claramente visível.</p>"
)


def test_imagem_descrita_sai_com_a_marca_em_paragrafo_proprio() -> None:
    assert serializar_imagem(imagem_descrita()) == f"{MARCA_DESCRICAO_VLM}\n\nFundo decorativo azul."
    assert MARCA_DESCRICAO_VLM == "*(descrição de imagem gerada por VLM)*"


def test_descricao_real_do_pdf_de_cinco_paginas() -> None:
    """Descrição registrada em docs/validacao/fase2-pipeline-completo-5paginas.md:
    o VLM relata texto que o detector não viu (DAN-0010) — a serialização
    emite o que recebeu, marcado como descrição."""
    markdown = serializar_imagem(imagem_descrita(DESCRICAO_REAL))
    assert markdown.startswith(f"{MARCA_DESCRICAO_VLM}\n\nA imagem mostra um logotipo estilizado")
    assert "“O que diz a... Legislação”" in markdown
    assert markdown.count("\n\n") == 1


def test_descricao_passa_pela_mesma_conversao_do_texto() -> None:
    assert serializar_imagem(imagem_descrita("<p>Gráfico de barras com 3*2 séries e nome_x</p>")) == (
        f"{MARCA_DESCRICAO_VLM}\n\nGráfico de barras com 3\\*2 séries e nome\\_x"
    )
    assert serializar_imagem(imagem_descrita("<p>Duas frases.</p><p>Segundo parágrafo.</p>")) == (
        f"{MARCA_DESCRICAO_VLM}\n\nDuas frases.\n\nSegundo parágrafo."
    )


def test_imagem_consolidada_e_imagem_em_pagina_toda_ocr_levam_a_marca() -> None:
    consolidada = imagem_descrita()
    consolidada.imagens_absorvidas = 12
    assert serializar_imagem(consolidada).startswith(MARCA_DESCRICAO_VLM)
    pagina = [texto(TITULO_H2, Proveniencia.OCR), consolidada]
    assert contexto_da_pagina(0, pagina).toda_ocr is True  # a imagem não decide a nota
    assert serializar_imagem(consolidada).startswith(MARCA_DESCRICAO_VLM)  # e leva a marca mesmo assim


def test_e_imagem_serializavel_e_as_recusas() -> None:
    assert e_imagem_serializavel(imagem_descrita()) is True
    com_falha = imagem_descrita()
    com_falha.conteudo = None
    com_falha.falhas.append(FalhaRegistrada(TipoFalha.VAZIO, 1, 0, CAIXA, "VLM de descrição devolveu resposta vazia"))
    sem_conteudo = imagem_descrita()
    sem_conteudo.conteudo = None
    transcricao = ObjetoGeometrico(
        bbox=CAIXA,
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=True,
        conteudo=CABECALHO,
        proveniencia=Proveniencia.OCR,
    )
    for objeto in (com_falha, sem_conteudo, transcricao, texto(ART_39), tabela()):
        assert e_imagem_serializavel(objeto) is False
        with pytest.raises(ValueError):
            serializar_imagem(objeto)
    with pytest.raises(ValueError, match="descrição vazia"):
        serializar_imagem(imagem_descrita("<p> </p>"))
    assert e_texto_serializavel(imagem_descrita()) is False


def test_imagem_com_texto_sem_ocr_por_servidor_indisponivel_e_do_item_10() -> None:
    """Única forma de uma imagem chegar com proveniência OCR
    (`fase2/orquestrador.py::_falha_servidor_indisponivel`): sem conteúdo,
    com falha — nenhum dos dois serializadores a aceita."""
    imagem = ObjetoGeometrico(
        bbox=CAIXA,
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=True,
        proveniencia=Proveniencia.OCR,
        falhas=[FalhaRegistrada(TipoFalha.SERVIDOR_INDISPONIVEL, 1, 0, CAIXA, "servidor de ocr inacessível")],
    )
    assert e_imagem_serializavel(imagem) is False and e_texto_serializavel(imagem) is False
    with pytest.raises(ValueError):
        serializar_imagem(imagem)
    with pytest.raises(ValueError):
        serializar_texto(imagem, MISTA)


@pytest.mark.parametrize("contem_texto", [True, None])
def test_imagem_descrita_exige_contem_texto_false(contem_texto: bool | None) -> None:
    """A Fase 2 só manda ao VLM imagem com `contem_texto=False`, e a
    consolidação de fragmentos também o grava assim; outro valor com
    proveniência VLM é estado que ninguém produz."""
    imagem = imagem_descrita()
    imagem.contem_texto = contem_texto
    assert e_imagem_serializavel(imagem) is False
    with pytest.raises(ValueError):
        serializar_imagem(imagem)


# --- falha (item 10) --------------------------------------------------------

# A mensagem que quatro das cinco falhas reais da p.2 do PDF de 5 páginas levam
# desde a frente A4 da reabertura da Fase 2 (OCR real de 2026-11-16: glifos sob
# um bloco `Diagram` que o OCR pula); até então todas diziam "nenhum bloco do
# OCR de página inteira cobriu esta região". O marcador de `VAZIO` não a mostra.
MENSAGEM_VAZIO_REAL = "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('Diagram')"


def falha(tipo: TipoFalha, tentativas: int | None = 1, mensagem: str = MENSAGEM_VAZIO_REAL) -> FalhaRegistrada:
    return FalhaRegistrada(tipo, tentativas, 0, CAIXA, mensagem)


def com_falhas(*falhas: FalhaRegistrada, proveniencia: Proveniencia = Proveniencia.OCR) -> ObjetoGeometrico:
    return texto(None, proveniencia, falhas=list(falhas))


def test_cada_tipo_de_falha_tem_a_frase_do_ramo_7() -> None:
    assert serializar_falha(com_falhas(falha(TipoFalha.VAZIO))) == (
        "*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*"
    )
    assert serializar_falha(com_falhas(falha(TipoFalha.LOOP, 1))) == (
        "*[Conteúdo não extraído — ferramenta entrou em loop de repetição após 1 tentativa]*"
    )
    assert serializar_falha(com_falhas(falha(TipoFalha.ERRO_FERRAMENTA, mensagem="bloco 'Text' retornou com error=True"))) == (
        "*[Conteúdo não extraído — erro da ferramenta: bloco 'Text' retornou com error=True]*"
    )
    assert serializar_falha(com_falhas(falha(TipoFalha.SERVIDOR_INDISPONIVEL, mensagem="servidor de ocr inacessível"))) == (
        "*[Conteúdo não extraído — servidor de OCR indisponível]*"
    )


def test_loop_sem_numero_de_tentativas_sai_sem_o_apos() -> None:
    """Frente E da reabertura da Fase 2: o loop do OCR grava `tentativas=None`
    (pode vir do resultado de página inteira, cujas gerações não são
    observáveis), e a frase não inventa um número."""
    em_loop = falha(TipoFalha.LOOP, None, mensagem="HTML do bloco 'Text' em loop de repetição")
    assert serializar_falha(com_falhas(em_loop)) == (
        "*[Conteúdo não extraído — ferramenta entrou em loop de repetição]*"
    )
    assert marcador_de_falha(em_loop, Proveniencia.OCR, quantidade=3) == (
        "*[Conteúdo não extraído em 3 regiões consecutivas — ferramenta entrou em loop de repetição]*"
    )


def test_servidor_indisponivel_nomeia_a_ferramenta_pela_proveniencia() -> None:
    """Caso real da validação em duas passadas do item 7 da Fase 2: imagem
    marcada por `_falha_servidor_indisponivel` com proveniência VLM."""
    imagem = imagem_descrita()
    imagem.conteudo = None
    imagem.falhas.append(falha(TipoFalha.SERVIDOR_INDISPONIVEL, mensagem="servidor de vlm inacessível"))
    assert serializar_falha(imagem) == "*[Conteúdo não extraído — servidor de VLM indisponível]*"
    sem_ferramenta = com_falhas(falha(TipoFalha.SERVIDOR_INDISPONIVEL), proveniencia=Proveniencia.NENHUMA)
    assert serializar_falha(sem_ferramenta) == "*[Conteúdo não extraído — servidor de inferência indisponível]*"


def test_mensagem_livre_nao_rompe_o_marcador() -> None:
    mensagem = "falhou em [x] *aqui*\ncom_sub\\linha </em> <!-- fim -->"
    assert serializar_falha(com_falhas(falha(TipoFalha.ERRO_FERRAMENTA, mensagem=mensagem))) == (
        "*[Conteúdo não extraído — erro da ferramenta: falhou em \\[x\\] \\*aqui\\* com\\_sub\\\\linha \\</em> \\<!-- fim -->]*"
    )
    entidade = "resposta com &amp; e &#60; literais, Tom & Jerry"
    assert serializar_falha(com_falhas(falha(TipoFalha.ERRO_FERRAMENTA, mensagem=entidade))) == (
        "*[Conteúdo não extraído — erro da ferramenta: resposta com \\&amp; e \\&#60; literais, Tom & Jerry]*"
    )


@pytest.mark.parametrize("tipo", list(TipoFalha))
def test_todo_tipo_de_falha_tem_frase(tipo: TipoFalha) -> None:
    """Cobertura do tipo inteiro: um valor sem frase seria buraco no contrato."""
    markdown = serializar_falha(com_falhas(falha(tipo, 2, mensagem="motivo")))
    assert markdown.startswith("*[Conteúdo não extraído — ") and markdown.endswith("]*")


def test_tipo_sem_frase_e_recusado() -> None:
    """Um valor que entre em `TipoFalha` sem frase não vira marcador genérico
    em silêncio: `_motivo` levanta. Hoje todo valor tem frase, então o caso
    só se monta com um tipo de fora (o `TIMEOUT` removido em 2026-11-11
    seria um)."""

    class TipoDeFora(StrEnum):
        TIMEOUT = "timeout"

    with pytest.raises(ValueError, match="sem frase"):
        marcador_de_falha(falha(TipoDeFora.TIMEOUT, 3), Proveniencia.OCR)


def test_variante_com_contagem_para_o_orquestrador() -> None:
    """Os 250 `VAZIO` consecutivos da coluna omitida do Diário Oficial (DAN-0009)."""
    vazio = falha(TipoFalha.VAZIO)
    assert marcador_de_falha(vazio, Proveniencia.OCR, 250) == (
        "*[Conteúdo não extraído em 250 regiões consecutivas — ferramenta não encontrou nada nestas regiões]*"
    )
    assert marcador_de_falha(falha(TipoFalha.LOOP, 2), Proveniencia.VLM, 3) == (
        "*[Conteúdo não extraído em 3 regiões consecutivas — ferramenta entrou em loop de repetição após 2 tentativas]*"
    )
    assert marcador_de_falha(vazio, Proveniencia.OCR, 1) == serializar_falha(com_falhas(vazio))
    with pytest.raises(ValueError):
        marcador_de_falha(vazio, Proveniencia.OCR, 0)


def test_falha_real_do_pdf_de_cinco_paginas() -> None:
    """p.2 do PDF de 5 páginas: glifo roteado ao OCR sem bloco por cima
    (`docs/validacao/fase2-item7-orquestrador-cinco-paginas-real.md`)."""
    caixa = BoundingBox(249.96, 156.72, 357.24, 172.20)
    objeto = texto(None, Proveniencia.OCR, bbox=caixa, falhas=[FalhaRegistrada(TipoFalha.VAZIO, 1, 1, caixa, MENSAGEM_VAZIO_REAL)])
    assert serializar_falha(objeto) == "*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*"
    assert e_texto_serializavel(objeto) is False


def test_varias_falhas_viram_varios_marcadores() -> None:
    assert serializar_falha(com_falhas(falha(TipoFalha.VAZIO), falha(TipoFalha.LOOP, 2))) == (
        "*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*\n\n"
        "*[Conteúdo não extraído — ferramenta entrou em loop de repetição após 2 tentativas]*"
    )


def test_tabela_e_imagem_com_falha_recebem_o_marcador() -> None:
    com_grade = tabela()
    com_grade.falhas.append(falha(TipoFalha.ERRO_FERRAMENTA, mensagem="grade não reconstruída"))
    assert serializar_falha(com_grade) == "*[Conteúdo não extraído — erro da ferramenta: grade não reconstruída]*"
    imagem = imagem_descrita()
    imagem.conteudo = None
    imagem.falhas.append(falha(TipoFalha.VAZIO, mensagem="VLM de descrição devolveu resposta vazia"))
    assert serializar_falha(imagem) == "*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*"
    assert e_imagem_serializavel(imagem) is False and e_texto_serializavel(com_grade) is False


def test_serializar_falha_recusa_sem_falha_e_com_conteudo() -> None:
    with pytest.raises(ValueError, match="falha registrada"):
        serializar_falha(texto(ART_39))
    with pytest.raises(ValueError, match="conteúdo e falha"):
        serializar_falha(texto(ART_39, Proveniencia.OCR, falhas=[falha(TipoFalha.VAZIO)]))
