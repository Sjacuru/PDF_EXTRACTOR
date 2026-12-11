"""Testes do orquestrador da Fase 3 (item 11): `extrair_para_markdown` e
`montar_markdown`, com os dois primeiros golden-files da Fase 3.

Os golden-files rodam a função pública de ponta a ponta — a Fase 1 de
verdade (detector do Surya em CPU), a Fase 2 com os backends falsos e
determinísticos do golden-file da Fase 2 (`tests/fase2/apoio.py`: um OCR
"perfeito", que lê o texto nativo da página num bloco só, e um VLM que
devolve sempre a mesma descrição) — e comparam o Markdown inteiro com o
arquivo aprovado; na primeira execução o arquivo é gerado e o teste falha,
para revisão humana. Provam a fiação, não a qualidade de modelo nenhum.
Dois documentos (decisão do usuário, 2026-12-07): o sintético da Fase 1
(texto, tabela, imagem decorativa e imagem com texto) e o sintético de
tabela continuada (23 páginas, cadeias de tabela, rodapé numerado).

O resto — página 100% OCR, `<table>` do OCR, colapso de marcadores, bloco
repetido, cadeia de tabela, o `else` do despacho — é exercitado em páginas
montadas sobre `montar_markdown`, sem modelo.
"""

from __future__ import annotations

import copy
import subprocess
import sys
from pathlib import Path

import fitz
import pytest
from surya.detection import DetectionPredictor

from pdf_extractor.fase1.introspeccao_nativa import introspectar_pagina_nativa
from pdf_extractor.fase3.modelos import ResultadoExtracao
from pdf_extractor.fase3.orquestrador import extrair_para_markdown, montar_markdown
from pdf_extractor.fase3.serializacao import marcador_de_falha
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
import pdf_extractor.fase2.descricao as descricao_module
import pdf_extractor.fase3.orquestrador as orquestrador_module
from tests.fase2.apoio import FalsoBackendDescricao, FalsoRecognitionPredictor, ocr_perfeito_por_pagina
from tests.fixtures.gerar_pdf_tabela_continuada import CAMINHO_SAIDA_PADRAO, gerar_pdf_tabela_continuada

RAIZ = Path(__file__).resolve().parents[2]
SINTETICO_FASE1 = RAIZ / "docs" / "Testes_PDF" / "sintetico_fase1.pdf"
GOLDEN = Path(__file__).resolve().parent / "golden"


# --- golden-files ---------------------------------------------------------------


def _comparar_com_golden(markdown: str, golden: Path) -> None:
    if not golden.exists():
        golden.parent.mkdir(parents=True, exist_ok=True)
        golden.write_text(markdown, encoding="utf-8")
        pytest.fail(
            f"Golden-file não existia — criado agora em {golden}. Revise o conteúdo "
            "manualmente e rode os testes de novo para validar que a saída é estável."
        )
    assert markdown == golden.read_text(encoding="utf-8"), (
        "Markdown da Fase 3 divergiu do golden-file aprovado. Se for uma melhoria legítima "
        f"(não uma regressão), revise e sobrescreva {golden} deliberadamente."
    )


def _html_do_ocr_perfeito(caminho: Path, texto_desenhado: dict[int, str] | None = None) -> dict[int, str]:
    """O texto que o OCR falso devolve por página: o texto nativo, que a
    introspecção nativa dá sem o detector do Surya — o mesmo, na mesma
    ordem, que a Fase 1 inteira daria (a fusão não toca o texto nativo) —,
    para o teste rodar a Fase 1 uma vez só, dentro da função pública."""
    with fitz.open(caminho) as documento:
        paginas = [introspectar_pagina_nativa(pagina) for pagina in documento]
    return ocr_perfeito_por_pagina(paginas, texto_desenhado)


def test_sintetico_fase1_bate_com_golden_file(det_predictor: DetectionPredictor, tmp_path: Path) -> None:
    # O isolamento de ambiente da Fase 2 está ativo (tests/fase3/conftest.py):
    # a sentinela do llama.cpp é a do diretório temporário, não a de verdade.
    assert descricao_module._SENTINELA_LLAMACPP.is_relative_to(tmp_path)
    html = _html_do_ocr_perfeito(SINTETICO_FASE1, {0: "TEXTO DENTRO DA IMAGEM"})

    resultado = extrair_para_markdown(
        SINTETICO_FASE1,
        det_predictor,
        FalsoRecognitionPredictor(html),
        FalsoBackendDescricao("uma imagem qualquer, sem texto legível"),
    )

    assert isinstance(resultado, ResultadoExtracao)
    assert isinstance(resultado.falhas, tuple)
    _comparar_com_golden(resultado.markdown, GOLDEN / "sintetico_fase1.md")


def test_sintetico_tabela_continuada_bate_com_golden_file(det_predictor: DetectionPredictor) -> None:
    if not CAMINHO_SAIDA_PADRAO.exists():
        gerar_pdf_tabela_continuada(CAMINHO_SAIDA_PADRAO)
    html = _html_do_ocr_perfeito(CAMINHO_SAIDA_PADRAO)

    resultado = extrair_para_markdown(
        CAMINHO_SAIDA_PADRAO, det_predictor, FalsoRecognitionPredictor(html), FalsoBackendDescricao()
    )

    _comparar_com_golden(resultado.markdown, GOLDEN / "sintetico_tabela_continuada.md")


# --- páginas montadas -------------------------------------------------------------


def texto(y0: float, conteudo: str, proveniencia: Proveniencia = Proveniencia.NATIVA, x0: float = 50) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(x0, y0, x0 + 400, y0 + 12),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO if proveniencia is Proveniencia.NATIVA else Origem.VISUAL,
        conteudo=conteudo,
        proveniencia=proveniencia,
    )


def falha_vazio(y0: float, pagina: int = 0, x0: float = 50) -> ObjetoGeometrico:
    caixa = BoundingBox(x0, y0, x0 + 10, y0 + 10)
    return ObjetoGeometrico(
        bbox=caixa,
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.OCR,
        falhas=[FalhaRegistrada(TipoFalha.VAZIO, None, pagina, caixa, "nenhum bloco")],
    )


def tabela(y0: float, linhas: list[list[str]]) -> ObjetoGeometrico:
    """Tabela da grade do parser: duas colunas de 100 pt, linhas de 20 pt."""
    celulas = tuple(
        CelulaTabela(
            linha=i,
            coluna=j,
            bbox=BoundingBox(50 + 100 * j, y0 + 20 * i, 150 + 100 * j, y0 + 20 * (i + 1)),
            conteudo=f"<p>{valor}</p>" if valor else None,
        )
        for i, linha in enumerate(linhas)
        for j, valor in enumerate(linha)
    )
    return ObjetoGeometrico(
        bbox=BoundingBox(50, y0, 250, y0 + 20 * len(linhas)),
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.PARSER_TABELA,
        estrutura_tabela=EstruturaTabela(n_linhas=len(linhas), n_colunas=2, celulas=celulas),
    )


MARCADOR_VAZIO = marcador_de_falha(FalhaRegistrada(TipoFalha.VAZIO, None, 0, BoundingBox(0, 0, 1, 1), "x"), Proveniencia.OCR)


def test_pagina_mista_abre_com_o_numero_e_marca_o_ocr_por_bloco() -> None:
    markdown = montar_markdown([[texto(50, "<p>Parágrafo nativo.</p>"), texto(80, "<p>Lido pelo OCR.</p>", Proveniencia.OCR)]])

    assert markdown == "*(Página 1)*\n\nParágrafo nativo.\n\n*(texto extraído via OCR)*\n\nLido pelo OCR.\n"


def test_pagina_toda_ocr_abre_com_a_nota_e_sem_marca_por_bloco() -> None:
    markdown = montar_markdown([[], [texto(50, "<h2>Título</h2>", Proveniencia.OCR), texto(80, "<p>Corpo.</p>", Proveniencia.OCR)]])

    assert markdown == (
        "*(Página 1)*\n\n*(Página 2: todo o texto desta página foi extraído via OCR)*\n\n## Título\n\nCorpo.\n"
    )


def test_tabela_do_ocr_ao_lado_de_paragrafo_sai_em_blocos_separados() -> None:
    """Um parágrafo colado ao `</table>` seria engolido pelo bloco HTML do
    CommonMark: os blocos se unem com uma linha em branco."""
    mesclada = '<table><tr><td colspan="2">Título</td></tr><tr><td>a</td><td>b</td></tr></table>'
    markdown = montar_markdown(
        [[texto(50, "<p>Antes.</p>"), texto(80, mesclada, Proveniencia.OCR), texto(200, "<p>Depois.</p>")]]
    )

    assert "</table>\n\nDepois." in markdown
    assert "*(texto extraído via OCR)*\n\n<table>" in markdown


def test_marcadores_iguais_consecutivos_colapsam_e_o_que_nao_emite_nao_interrompe() -> None:
    """Três `VAZIO`, com um texto vazio no meio: um marcador com contagem."""
    pagina = [falha_vazio(50), texto(65, "<p></p>"), falha_vazio(80), falha_vazio(110)]

    markdown = montar_markdown([pagina])

    esperado = marcador_de_falha(pagina[0].falhas[0], Proveniencia.OCR, 3)
    assert markdown == f"*(Página 1)*\n\n{esperado}\n"
    assert "em 3 regiões consecutivas" in esperado


def test_texto_emitido_interrompe_a_sequencia_de_marcadores() -> None:
    markdown = montar_markdown([[falha_vazio(50), texto(80, "<p>Meio.</p>"), falha_vazio(110)]])

    assert markdown == f"*(Página 1)*\n\n{MARCADOR_VAZIO}\n\nMeio.\n\n{MARCADOR_VAZIO}\n"


def test_sequencia_de_marcadores_nao_atravessa_a_pagina() -> None:
    """Decisão do usuário, 2026-12-07."""
    markdown = montar_markdown([[falha_vazio(50), falha_vazio(80)], [falha_vazio(50, 1)]])

    duas = marcador_de_falha(FalhaRegistrada(TipoFalha.VAZIO, None, 0, BoundingBox(0, 0, 1, 1), "x"), Proveniencia.OCR, 2)
    assert markdown == f"*(Página 1)*\n\n{duas}\n\n*(Página 2)*\n\n{MARCADOR_VAZIO}\n"


def test_marcadores_diferentes_nao_colapsam() -> None:
    erro = ObjetoGeometrico(
        bbox=BoundingBox(50, 80, 60, 90),
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.VISUAL,
        proveniencia=Proveniencia.OCR,
        falhas=[FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 4, 0, BoundingBox(50, 80, 60, 90), "bloco com erro")],
    )

    markdown = montar_markdown([[falha_vazio(50), erro, falha_vazio(110)]])

    assert markdown.count("Conteúdo não extraído") == 3
    assert "regiões consecutivas" not in markdown


def test_bloco_repetido_sai_no_topo_uma_vez_com_as_paginas() -> None:
    paginas = [[texto(10, "<p>Cabeçalho da casa</p>"), texto(100, f"<p>Corpo {n}.</p>")] for n in (1, 2)]

    markdown = montar_markdown(paginas)

    assert markdown == (
        "Cabeçalho da casa\n\n*(repetido nas páginas 1–2)*\n\n*(Página 1)*\n\nCorpo 1.\n\n*(Página 2)*\n\nCorpo 2.\n"
    )


MARCA_CONTINUACAO_DA_1 = "*(continuação da tabela da página 1: as linhas desta página saem lá)*"


def test_cadeia_de_tabela_sai_uma_vez_pela_cabeca() -> None:
    """Item 6 da Fase 3: nada entre os trechos, mesmas larguras — a cabeça
    emite a tabela inteira; a continuação emite, no lugar dela, a marca que
    diz onde as linhas saem (decisão do usuário, 2026-12-08)."""
    paginas = [[tabela(600, [["Item", "Valor"], ["a", "1"]])], [tabela(50, [["b", "2"], ["c", "3"]])]]

    markdown = montar_markdown(paginas)

    assert markdown == (
        "*(Página 1)*\n\n| Item | Valor |\n| --- | --- |\n| a | 1 |\n| b | 2 |\n| c | 3 |\n\n"
        f"*(Página 2)*\n\n{MARCA_CONTINUACAO_DA_1}\n"
    )


def test_cadeia_de_tres_paginas_cita_a_pagina_da_cabeca() -> None:
    """A terceira página continua a segunda, mas as linhas dela saem com a
    tabela que começa na primeira: a marca cita a página da cabeça."""
    paginas = [
        [tabela(600, [["Item", "Valor"], ["a", "1"]])],
        [tabela(50, [["b", "2"], ["c", "3"]])],
        [tabela(50, [["d", "4"]])],
    ]

    markdown = montar_markdown(paginas)

    assert markdown.count("| --- | --- |") == 1
    assert "| d | 4 |" in markdown
    assert markdown.endswith(
        f"*(Página 2)*\n\n{MARCA_CONTINUACAO_DA_1}\n\n*(Página 3)*\n\n{MARCA_CONTINUACAO_DA_1}\n"
    )


def test_marca_de_continuacao_interrompe_a_sequencia_de_marcadores() -> None:
    """Marcador, continuação, marcador: com a marca emitida no lugar da
    continuação, os dois marcadores não colapsam (antes da decisão de
    2026-12-08 a continuação não emitia nada, e eles viravam "em 2
    regiões"). A primeira falha fica à esquerda da faixa da tabela, para
    não impedir a ligação (item 6 da Fase 3); a segunda, abaixo dela."""
    paginas = [
        [tabela(600, [["Item", "Valor"], ["a", "1"]])],
        [falha_vazio(10, 1, x0=10), tabela(50, [["b", "2"]]), falha_vazio(120, 1)],
    ]

    markdown = montar_markdown(paginas)

    assert markdown.endswith(
        f"*(Página 2)*\n\n{MARCADOR_VAZIO}\n\n{MARCA_CONTINUACAO_DA_1}\n\n{MARCADOR_VAZIO}\n"
    )


def test_titulo_numerado_repetido_separa_duas_tabelas() -> None:
    """Decisão do usuário (2026-12-07), como o item 6 recomendava: os blocos
    repetidos voltam à verificação de continuidade. "Quadro 1"/"Quadro 2"
    na mesma posição é agrupado pelo item 3 como contador e sai do corpo;
    sem devolvê-lo à verificação, as duas tabelas seriam ligadas."""
    paginas = [
        [texto(560, "<p>Quadro 1</p>"), tabela(600, [["Item", "Valor"], ["a", "1"]])],
        [texto(560, "<p>Quadro 2</p>"), tabela(600, [["Nome", "Data"], ["b", "2"]])],
    ]

    markdown = montar_markdown(paginas)

    assert markdown.count("| --- | --- |") == 2


def test_pagina_sem_no_sai_so_com_a_abertura() -> None:
    decorativo = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 10, 10), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO,
        proveniencia=Proveniencia.NENHUMA,
    )
    assert montar_markdown([[decorativo]]) == "*(Página 1)*\n"


def test_pagina_so_com_bloco_repetido_sai_so_com_a_abertura() -> None:
    """O que a página tinha foi para o topo, e a marca do bloco a cita."""
    paginas = [[texto(10, "<p>Cabeçalho</p>"), texto(100, "<p>Corpo.</p>")], [texto(10, "<p>Cabeçalho</p>")]]

    markdown = montar_markdown(paginas)

    assert markdown.startswith("Cabeçalho\n\n*(repetido nas páginas 1–2)*\n\n")
    assert markdown.endswith("*(Página 2)*\n")


def test_documento_sem_pagina_devolve_string_vazia() -> None:
    assert montar_markdown([]) == ""


def test_no_que_nenhum_serializador_aceita_levanta_erro() -> None:
    """Imagem sem conteúdo e sem falha: estado que a Fase 2 não produz."""
    imagem = ObjetoGeometrico(
        bbox=BoundingBox(50, 50, 150, 150), tipo_preliminar=TipoObjeto.IMAGEM, origem=Origem.NATIVO,
        contem_texto=False, proveniencia=Proveniencia.VLM,
    )
    with pytest.raises(ValueError, match="nenhum serializador aceita"):
        montar_markdown([[imagem]])


def test_objeto_com_conteudo_e_falha_levanta_erro() -> None:
    objeto = falha_vazio(50)
    objeto.conteudo = "<p>texto</p>"
    with pytest.raises(ValueError, match="conteúdo e falha"):
        montar_markdown([[objeto]])


def test_toda_falha_anexada_a_no_vira_marcador() -> None:
    """O invariante: cada falha de um nó de leitura aparece como marcador
    na posição dele. O número de marcadores não é o de falhas do documento
    (a falha que não chegou a objeto nenhum só está na lista)."""
    pagina = [falha_vazio(50), texto(70, "<p>a</p>"), falha_vazio(90), texto(110, "<p>b</p>"), falha_vazio(130)]

    markdown = montar_markdown([pagina])

    assert markdown.count(MARCADOR_VAZIO) == 3


def test_montar_markdown_nao_altera_a_entrada() -> None:
    paginas = [
        [texto(10, "<p>Cabeçalho</p>"), texto(100, "<p>Um</p>"), falha_vazio(130)],
        [texto(10, "<p>Cabeçalho</p>"), tabela(600, [["Item", "Valor"], ["a", "1"]])],
    ]
    ids = [[id(o) for o in p] for p in paginas]
    campos = copy.deepcopy(paginas)

    montar_markdown(paginas)

    assert [[id(o) for o in p] for p in paginas] == ids
    assert paginas == campos


def test_tabela_com_estrutura_e_falha_sai_como_marcador() -> None:
    """A falha vem antes da tabela no despacho: a ordem importa entre os
    dois (texto e imagem já excluem o objeto com falha)."""
    objeto = tabela(50, [["Item", "Valor"], ["a", "1"]])
    objeto.falhas = [FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 1, 0, objeto.bbox, "grade com falha")]

    markdown = montar_markdown([[objeto]])

    assert "| Item |" not in markdown
    assert "erro da ferramenta: grade com falha" in markdown


def _com_falha(y0: float, falha: FalhaRegistrada, proveniencia: Proveniencia = Proveniencia.OCR) -> ObjetoGeometrico:
    caixa = BoundingBox(50, y0, 60, y0 + 10)
    return ObjetoGeometrico(
        bbox=caixa, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.VISUAL,
        proveniencia=proveniencia, falhas=[falha],
    )


def test_marcadores_do_mesmo_tipo_com_texto_diferente_nao_colapsam() -> None:
    """Iguais é o texto da variante singular, não o tipo da falha: dois
    erros de ferramenta com mensagens diferentes, e servidor indisponível
    de OCR e de VLM, ficam separados."""
    caixa = BoundingBox(0, 0, 1, 1)
    pagina = [
        _com_falha(50, FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 4, 0, caixa, "primeiro erro")),
        _com_falha(70, FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 4, 0, caixa, "segundo erro")),
        _com_falha(90, FalhaRegistrada(TipoFalha.SERVIDOR_INDISPONIVEL, None, 0, caixa, "sem servidor")),
        _com_falha(110, FalhaRegistrada(TipoFalha.SERVIDOR_INDISPONIVEL, None, 0, caixa, "sem servidor"), Proveniencia.VLM),
    ]

    markdown = montar_markdown([pagina])

    assert markdown.count("Conteúdo não extraído") == 4
    assert "regiões consecutivas" not in markdown


def test_objeto_com_duas_falhas_emite_um_marcador_por_falha() -> None:
    caixa = BoundingBox(50, 50, 60, 60)
    objeto = ObjetoGeometrico(
        bbox=caixa, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.VISUAL, proveniencia=Proveniencia.OCR,
        falhas=[
            FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 4, 0, caixa, "erro"),
            FalhaRegistrada(TipoFalha.VAZIO, None, 0, caixa, "vazio"),
        ],
    )

    markdown = montar_markdown([[objeto]])

    assert markdown == f"*(Página 1)*\n\n{marcador_de_falha(objeto.falhas[0], Proveniencia.OCR)}\n\n{MARCADOR_VAZIO}\n"


def test_extrair_para_markdown_liga_as_tres_fases(monkeypatch, tmp_path: Path) -> None:
    """A fiação da função pública, sem modelo: as páginas da Fase 1 vão à
    Fase 2, a saída da Fase 2 a `montar_markdown`, e as falhas da Fase 2
    chegam ao resultado, numa tupla."""
    pdf = tmp_path / "x.pdf"
    fase1 = [[texto(50, "<p>bruto</p>")]]
    fase2 = [[texto(50, "<p>Final.</p>")]]
    falhas = [FalhaRegistrada(TipoFalha.VAZIO, None, 0, BoundingBox(0, 0, 1, 1), "só na lista")]
    chamadas = {}

    def falsa_fase1(caminho, det_predictor):
        chamadas["fase1"] = (caminho, det_predictor)
        return fase1

    def falsa_fase2(paginas, caminho, recognition_predictor, backend):
        chamadas["fase2"] = (paginas, caminho, recognition_predictor, backend)
        return fase2, falhas

    monkeypatch.setattr(orquestrador_module, "mapear_geometria", falsa_fase1)
    monkeypatch.setattr(orquestrador_module, "classificar_e_extrair", falsa_fase2)

    resultado = extrair_para_markdown(str(pdf), "det", "ocr", "vlm")

    assert chamadas["fase1"] == (pdf, "det")
    assert chamadas["fase2"] == (fase1, pdf, "ocr", "vlm")
    assert resultado == ResultadoExtracao(markdown="*(Página 1)*\n\nFinal.\n", falhas=tuple(falhas))


def test_extrair_para_markdown_recusa_antes_da_fase_1(monkeypatch, tmp_path: Path) -> None:
    """Depois da descrição de imagem num processo, a chamada seguinte recusa
    logo no começo, antes da Fase 1, que custa minutos por documento (achado
    da revisão das decisões de 2026-12-08: a recusa só vinha na passada de
    OCR da Fase 2)."""
    from pdf_extractor.fase2.descricao import MODEL_CHECKPOINT_DESCRICAO
    from surya.settings import settings

    def fase1_nao_deveria_rodar(caminho, det_predictor):
        raise AssertionError("a Fase 1 rodou antes da recusa")

    monkeypatch.setattr(settings, "SURYA_MODEL_CHECKPOINT", MODEL_CHECKPOINT_DESCRICAO)
    monkeypatch.setattr(orquestrador_module, "mapear_geometria", fase1_nao_deveria_rodar)

    with pytest.raises(RuntimeError, match="um documento por processo"):
        extrair_para_markdown(tmp_path / "x.pdf")


# --- interface pública do pacote -------------------------------------------------


def test_pacote_expoe_extrair_para_markdown() -> None:
    import pdf_extractor
    from pdf_extractor.fase3 import orquestrador

    assert pdf_extractor.extrair_para_markdown is orquestrador.extrair_para_markdown
    assert pdf_extractor.ResultadoExtracao is ResultadoExtracao
    with pytest.raises(AttributeError):
        pdf_extractor.nao_existe  # noqa: B018


def test_importar_o_pacote_nao_carrega_a_fase_3() -> None:
    """A exportação é tardia: só pedir o nome carrega o orquestrador.
    Em subprocesso limpo, como os testes de direção de dependência."""
    codigo = (
        "import sys; import pdf_extractor; import pdf_extractor.modelos; "
        "print(sorted(m for m in sys.modules if m.startswith('pdf_extractor.fase')))"
    )
    resultado = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, check=True)
    assert resultado.stdout.strip() == "[]"
