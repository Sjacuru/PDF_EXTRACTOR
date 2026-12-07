"""Testes de pdf_extractor.fase2.alinhamento_texto (reabertura do item 5).

Só strings: a sobra depende apenas dos dois textos. Os casos são os que
guiaram o desenho — prototipados contra três formulações antes desta (ver
docstring do módulo) —, incluindo os que as formulações anteriores erravam
de forma silenciosa (texto novo escondido atrás de nativo não lido) e as
duas limitações aceitas, que erram de forma visível.
"""

import pytest

from pdf_extractor.fase2.alinhamento_texto import (
    _chave,
    _palavras,
    bloco_le_o_texto,
    explica_alguma_palavra,
    sobra_do_ocr,
    tem_palavra,
)

# Bloco real do OCR de página inteira do PDF de 5 páginas, p.4
# (`docs/validacao/fase2-pipeline-completo-5paginas.md`).
CITACAO_REAL = (
    "Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da "
    "formalização do ato de designação. (§ 4º, art.17 do Decreto Rio nº 51.629/2022)."
)


@pytest.mark.parametrize(
    ("nativos", "ocr", "sobra"),
    [
        pytest.param(["Fiscalização do contrato"], "• Fiscalização do contrato", "", id="marcador vetorial antes do parágrafo"),
        pytest.param(["Fiscalização do contrato"], "☐ Fiscalizacao do contrato", "", id="checkbox + erro de OCR"),
        pytest.param(
            ["Fiscalização do contrato"],
            '<li><input checked="" type="checkbox"/>Fiscalização do contrato</li>',
            "",
            id="checkbox como HTML do Surya",
        ),
        pytest.param(["Texto do parágrafo nativo."], "Texto do parágrafo nativo. Legenda da figura 3", "Legenda da figura 3", id="legenda de imagem anexada ao bloco"),
        pytest.param(["A fisca- lização"], "A fiscalização", "", id="hifenização nativa que o OCR juntou"),
        pytest.param(["A fisca- lização"], "A fisca- lização", "", id="hifenização mantida pelo OCR"),
        pytest.param(["casa"], "• cada", "", id="marcador + erro na mesma palavra"),
        pytest.param(["item um", "item dois"], "• item um • item dois", "", id="dois marcadores intercalados"),
        pytest.param(["Nome:"], "Nome: João da Silva", "João da Silva", id="campo de formulário preenchido só na imagem"),
        pytest.param(["Acórdão 2204/2010 - Plenário"], "Acordao 2204/2O1O - Plenario", "", id="OCR errou muito mas não inseriu"),
        pytest.param(["4.1 Representantes da Administração"], "<h3><b>4.1 Representantes da Administração</b></h3>", "", id="heading e negrito do OCR"),
        pytest.param(
            ["Título nativo"],
            "Título nativo Texto desenhado como contorno vetorial, lido só pelo OCR",
            "Texto desenhado como contorno vetorial, lido só pelo OCR",
            id="texto vetorial inteiro além do nativo",
        ),
        pytest.param(["Primeira linha do parágrafo. Segunda linha do parágrafo."], "Segunda linha do parágrafo.", "", id="bloco cobre só parte do nativo"),
        pytest.param(
            ["Primeira linha do parágrafo. Segunda linha do parágrafo."],
            "Segunda linha do parágrafo. Legenda da figura 3",
            "Legenda da figura 3",
            id="parte do nativo + legenda nova (silencioso nas formulações anteriores)",
        ),
        pytest.param(["Nome: Maria", "CPF: 123.456"], "CPF: 123.456 Nome: Maria", "", id="OCR leu os nativos em outra ordem"),
        pytest.param(["Nome: Maria", "CPF: 123.456"], "CPF: 123.456 Nome: Maria Assinatura do responsável", "Assinatura do responsável", id="ordem trocada + texto novo"),
        pytest.param(["L1C1 L1C2 L1C3", "L1C1 L1C2 L1C3"], "L1C1 L1C2 L1C3 L1C1 L1C2 L1C3", "", id="dois nativos idênticos"),
        pytest.param(["L1C1 L1C2 L1C3", "L1C1 L1C2 L1C3"], "L1C1 L1C2 L1C3 L1C1 L1C2 L1C3 L1C1 L1C2 L1C3", "L1C1 L1C2 L1C3", id="dois nativos idênticos, OCR leu três"),
        pytest.param(
            ["de"],
            "Texto desenhado como contorno vetorial, lido somente pelo OCR de página inteira",
            "Texto desenhado como contorno vetorial, lido somente pelo OCR página inteira",
            id="nativo curto explica só a própria palavra",
        ),
        pytest.param(["primeira linha"], "primeira linhu legenda", "legenda", id="erro + palavra nova na mesma lacuna"),
        pytest.param(["Texto nativo que o OCR pulou"], "Carimbo: CONFIDENCIAL", "Carimbo: CONFIDENCIAL", id="OCR não leu nada do nativo"),
        pytest.param(["fiscalização do contrato"], "fiscali zação do contrato", "zação", id="limitação visível: palavra partida pelo OCR"),
        pytest.param(["4E Instituto"], "AE Instituto", "AE", id="limitação visível: palavra errada em mais da metade"),
        pytest.param(
            ["A INSTRUÇÃO NORMATIVA N° 05/2017 traz a seguinte definição:"],
            "<p>A INSTRUÇÃO NORMATIVA Nº 05/2017 traz a seguinte definição:</p>",
            "",
            id="grau no nativo, ordinal no OCR (caso real do manual)",
        ),
        pytest.param(
            ["bem como o Decreto Rio nº 51.629/20221, as premissas"],
            "<p>bem como o Decreto Rio nº 51.629/2022<sup>1</sup>, as premissas</p>",
            "",
            id="sobrescrito colado no nativo, marcado no OCR (caso real do manual)",
        ),
        pytest.param([], "Só o OCR viu isto", "Só o OCR viu isto", id="sem nativo, tudo é sobra"),
        pytest.param(["Texto nativo"], "", "", id="bloco vazio"),
    ],
)
def test_sobra_do_ocr(nativos: list[str], ocr: str, sobra: str) -> None:
    assert sobra_do_ocr(nativos, ocr) == sobra


@pytest.mark.parametrize(
    ("nativos", "ocr", "sobra"),
    [
        # Regra 1: entre duas palavras novas, sempre.
        pytest.param(["Texto nativo."], "Texto nativo. Tom & Jerry", "Tom & Jerry", id="1: entre duas palavras novas"),
        pytest.param(["Conta:"], "Conta: 2 + 2 = 4", "2 + 2 = 4", id="1: vários símbolos entre palavras novas"),
        pytest.param(
            ["Texto nativo."],
            "Texto nativo. Capítulo um * * * Capítulo dois",
            "Capítulo um * * * Capítulo dois",
            id="1: sequência de símbolos entre palavras novas",
        ),
        pytest.param(
            ["Texto nativo."],
            "Texto nativo. III - fiscalizar sua execução. ”",
            "III - fiscalizar sua execução. ”",
            id="1 e 2: hífen no meio e aspas no fim do bloco real do OCR",
        ),
        # Regra 2: na fronteira com o nativo e na ponta do bloco, pelo lado a
        # que o sinal se prende.
        pytest.param(
            [CITACAO_REAL[: CITACAO_REAL.index(" (§")]],
            CITACAO_REAL,
            "(§ 4º, art.17 do Decreto Rio nº 51.629/2022).",
            id="2: citação do bloco real do OCR depois da frase nativa",
        ),
        pytest.param(
            ["Texto nativo."],
            "Texto nativo. § 1º O contrato será rescindido.",
            "§ 1º O contrato será rescindido.",
            id="2: parágrafo que abre o texto novo depois do nativo",
        ),
        pytest.param(["Texto nativo."], "§ 2º Nova cláusula. Texto nativo.", "§ 2º Nova cláusula.", id="2: parágrafo que abre o bloco"),
        pytest.param(["Texto nativo."], "Taxa de 50 % Texto nativo.", "Taxa de 50 %", id="2: porcentagem antes do nativo"),
        pytest.param(["Texto nativo"], "Citação nova ” Texto nativo", "Citação nova ”", id="2: fechamento antes do nativo"),
        pytest.param(["Texto nativo"], "Texto nativo “ Citação nova", "“ Citação nova", id="2: abertura depois do nativo"),
        pytest.param(["Citação nativa."], "Citação nativa. ” Texto novo", "Texto novo", id="2: fechamento do nativo fica com ele"),
        pytest.param(
            ["Texto nativo."],
            "verificar a regularidade [...] Texto nativo.",
            "verificar a regularidade [...]",
            id="2: elisão que abre e fecha, antes do nativo",
        ),
        pytest.param(
            ["trabalhistas"],
            "trabalhistas [...] com vista a assegurar",
            "[...] com vista a assegurar",
            id="2: elisão que abre e fecha, depois do nativo",
        ),
        pytest.param(
            ["Art. 7º"],
            "Art. 7º [...]: requisitos",
            "[...]: requisitos",
            id="2: colchete que abre a sobra (a serialização escapa a definição de link)",
        ),
        pytest.param(["Texto nativo anterior."], "Texto nativo anterior. Art. 7º [...]:", "Art. 7º [...]:", id="2: elisão com dois-pontos no fim do bloco"),
        pytest.param(["Texto nativo"], "Citação nova ”. Texto nativo", "Citação nova ”.", id="2: fechamento com ponto antes do nativo"),
        pytest.param(["Texto nativo"], "Texto nativo (nova cláusula ),", "(nova cláusula ),", id="2: parêntese com vírgula no fim do bloco"),
        pytest.param(["Texto nativo"], "Citação nova [...]. Texto nativo", "Citação nova [...].", id="2: elisão com ponto antes do nativo"),
        pytest.param(["Texto nativo."], "Texto nativo. ¶ 3 Novo parágrafo.", "¶ 3 Novo parágrafo.", id="2: sinal de parágrafo"),
        pytest.param(["Texto nativo."], "Taxa de 3 ‰ Texto nativo.", "Taxa de 3 ‰", id="2: por mil"),
        pytest.param(["Texto nativo"], "Texto nativo ... Frase nova", "Frase nova", id="3: reticências sozinhas não têm lado"),
        # Regra 3: o resto fica fora na fronteira com o nativo.
        pytest.param(
            ["Economicidade"],
            "Economicidade - é a característica de algo.",
            "é a característica de algo.",
            id="3: hífen depois do nativo não abre a sobra",
        ),
        pytest.param(["Plenário"], "Acórdão 2204/2010 - Plenário", "Acórdão 2204/2010", id="3: hífen antes do nativo"),
        pytest.param(["Item nativo"], "Legenda nova • Item nativo", "Legenda nova", id="3: marcador do item nativo fica fora"),
        pytest.param(["Texto nativo."], "• Item novo Texto nativo.", "Item novo", id="3: marcador na ponta do bloco fica fora"),
        pytest.param(["nativo"], "novo1 • nativo • novo2", "novo1 novo2", id="3: marcadores em volta do nativo"),
        pytest.param(["Item um", "Item dois"], "• Item um • Item dois", "", id="3: marcadores entre itens nativos"),
        pytest.param(["Texto nativo."], "Texto nativo. ~~~~~ Legenda nova", "Legenda nova", id="3: til não abre a sobra"),
        pytest.param(["Texto nativo."], "Texto nativo. > Citação nova", "Citação nova", id="3: sinal de maior não abre a sobra"),
        pytest.param(["Texto nativo."], "Texto nativo. # Novo título", "Novo título", id="3: cerquilha não abre a sobra"),
        pytest.param(["Tom & Jerry"], "Tom & Jerry", "", id="entre duas palavras explicadas fica fora"),
        pytest.param(["Texto"], "• • •", "", id="bloco só de símbolos não deixa sobra"),
        pytest.param(["Texto nativo"], "Texto nativo • • •", "", id="símbolos depois do nativo não deixam sobra"),
        pytest.param(["Nº 5"], "° Nº 5", "", id="sinal de grau sozinho é símbolo, não palavra"),
        pytest.param(
            ["Termo"],
            "Termo – definição nova",
            "definição nova",
            id="limitação silenciosa: travessão entre nativo e texto novo",
        ),
        pytest.param(
            ["Texto nativo"],
            'Texto nativo " Citação nova',
            "Citação nova",
            id="limitação silenciosa: aspas retas não dizem de que lado estão",
        ),
        pytest.param(
            ["Tom Jerry"],
            "Tom & Jerry",
            "",
            id="limitação silenciosa: símbolo que o nativo não tem entre palavras nativas",
        ),
    ],
)
def test_simbolo_isolado_na_sobra(nativos: list[str], ocr: str, sobra: str) -> None:
    """As três regras do símbolo isolado (docstring do módulo; achado da
    revisão da frente A3 da reabertura da Fase 2, regras aprovadas pelo
    usuário em 2026-11-10). Até 2026-11-09 todo token sem caractere
    alfanumérico era descartado, e "Tom & Jerry" de texto novo saía "Tom
    Jerry"; a regra 1 sozinha perderia os casos da 2; "ao menos uma vizinha
    nova" começava a sobra por "- ", "~~~~~" e ">" e trazia o marcador do
    item nativo."""
    assert sobra_do_ocr(nativos, ocr) == sobra


def test_palavras_remove_html_e_entidades() -> None:
    assert _palavras("<p>Gest&atilde;o <b>e</b> fiscaliza&ccedil;&atilde;o</p>") == ["Gestão", "e", "fiscalização"]


def test_palavras_tag_inline_nao_separa_e_tag_de_bloco_separa() -> None:
    assert _palavras("<p>Decreto 51.629/2022<sup>1</sup>, texto<br/>seguinte</p>") == ["Decreto", "51.629/20221,", "texto", "seguinte"]


def test_palavras_junta_hifenizacao_de_fim_de_linha() -> None:
    assert _palavras("a fisca- lização do contra- to") == ["a", "fiscalização", "do", "contrato"]


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        pytest.param("a - b", ["a", "-", "b"], id="hífen sozinho não é hifenização"),
        pytest.param("Guarda- Chuva", ["Guarda-", "Chuva"], id="palavra seguinte em maiúscula não junta"),
    ],
)
def test_palavras_nao_junta_o_que_nao_e_hifenizacao(texto: str, esperado: list[str]) -> None:
    assert _palavras(texto) == esperado


@pytest.mark.parametrize(
    ("palavra", "chave"),
    [
        ("Plenário.", "plenário"),
        ("(Art.", "art"),
        ("2204/2010,", "2204/2010"),
        ("N°", "nº"),
        ("•", ""),
        ("–", ""),
    ],
)
def test_chave_tira_pontuacao_das_pontas_e_casefold(palavra: str, chave: str) -> None:
    assert _chave(palavra) == chave


@pytest.mark.parametrize(
    ("bloco", "nativo", "le"),
    [
        pytest.param("<h2>1. APRESENTAÇÃO</h2>", "1. APRESENTAÇÃO", True, id="título idêntico"),
        pytest.param("<hr/><p><sup>1</sup> Publicado no Diário em 10/09/2022.</p>", "1 Publicado no Diário em 10/09/2022.", True, id="nota de rodapé"),
        pytest.param("<h2>Título da seção</h2>", "Título da seção Texto do parágrafo fundido.", False, id="bloco explica só parte do nativo"),
        pytest.param("<p>Texto do parágrafo inteiro, lido pelo OCR.</p>", "parágrafo", True, id="nativo menor que o bloco"),
        pytest.param("<p>Qualquer texto</p>", "•", False, id="nativo sem palavra não é lido"),
        pytest.param("<p>Qualquer texto</p>", "°", False, id="sinal de grau sozinho é símbolo, não palavra"),
        pytest.param("<p>Tom e Jerry</p>", "Tom & Jerry", True, id="símbolo do nativo não decide"),
        pytest.param("<p>Tom e Jerry</p>", "Tom & Jerry & Spike", False, id="palavra nativa não lida decide"),
    ],
)
def test_bloco_le_o_texto(bloco: str, nativo: str, le: bool) -> None:
    assert bloco_le_o_texto(bloco, nativo) is le


# --- frente A1 da reabertura da Fase 2 ------------------------------------------


@pytest.mark.parametrize(
    ("conteudo", "tem"),
    [
        pytest.param("<table><tr><td>Relação dos Produtos</td></tr></table>", True, id="tabela com texto"),
        pytest.param("<table><tr><td></td><td>-</td></tr><tr><td>...</td><td>&nbsp;</td></tr></table>", False, id="tabela só de traço, reticência e espaço"),
        pytest.param("<table><tr><td>5229</td></tr></table>", True, id="número é palavra"),
        pytest.param("<p>&amp; § %</p>", False, id="só símbolos"),
        pytest.param("", False, id="vazio"),
    ],
)
def test_tem_palavra(conteudo: str, tem: bool) -> None:
    assert tem_palavra(conteudo) is tem


@pytest.mark.parametrize(
    ("nativos", "ocr", "explica"),
    [
        pytest.param(["parágrafo vizinho sem relação"], "<h2>Título só do OCR</h2>", False, id="nativo vizinho que o bloco não lê"),
        pytest.param(["Programa Valor"], "<table><tr><td>Programa</td><td>Valor</td></tr><tr><td>10.3001</td></tr></table>", True, id="lê parte"),
        pytest.param(["Programa Valor"], "<table><tr><td>Programa</td><td>Valor</td></tr></table>", True, id="lê tudo"),
        pytest.param(["- & §"], "<p>Texto novo - &amp; §</p>", False, id="símbolo em comum não conta"),
        pytest.param([], "<p>Texto</p>", False, id="sem nativo"),
        pytest.param(["Fiscalizacao"], "<p>Fiscalização do contrato</p>", True, id="palavra com erro de OCR ainda é explicada"),
        pytest.param(
            ["parágrafo vizinho"], "<table><tr><td>Programa</td></tr></table>", True,
            id="limitação: par espúrio pela maioria dos caracteres",
        ),
    ],
)
def test_explica_alguma_palavra(nativos: list[str], ocr: str, explica: bool) -> None:
    """Contado por palavra: os símbolos isolados entram ou não na sobra pelas
    regras de vizinhança, e um símbolo em comum com o nativo não decide."""
    assert explica_alguma_palavra(nativos, ocr) is explica
