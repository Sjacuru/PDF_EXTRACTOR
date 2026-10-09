"""Testes de pdf_extractor.fase2.alinhamento_texto (reabertura do item 5).

Só strings: a sobra depende apenas dos dois textos. Os casos são os que
guiaram o desenho — prototipados contra três formulações antes desta (ver
docstring do módulo) —, incluindo os que as formulações anteriores erravam
de forma silenciosa (texto novo escondido atrás de nativo não lido) e as
duas limitações aceitas, que erram de forma visível.
"""

import pytest

from pdf_extractor.fase2.alinhamento_texto import _chave, _palavras, bloco_le_o_texto, sobra_do_ocr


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
    ],
)
def test_bloco_le_o_texto(bloco: str, nativo: str, le: bool) -> None:
    assert bloco_le_o_texto(bloco, nativo) is le
