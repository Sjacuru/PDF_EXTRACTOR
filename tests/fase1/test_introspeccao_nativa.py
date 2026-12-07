"""Testes de pdf_extractor.fase1.introspeccao_nativa.

Duas categorias:
1. Comparação contra o gabarito conhecido do PDF sintético
   (ELEMENTOS_PAGINA_1/2) — inclui casos onde o comportamento correto e
   esperado É a fusão de objetos sobrepostos (limitação documentada em
   DAN-0002 para texto; achado equivalente para vetores, descoberto ao
   escrever este arquivo — ver docstrings dos testes de sobreposição).
2. Geração de um resumo .md legível, para inspeção humana, contra o
   sintético e o PDF real de 5 páginas — salvo nesta mesma pasta
   (tests/fase1/saida_exemplo_*.md), não em docs/Testes_PDF/.
"""

from pathlib import Path

import fitz
import pytest

from pdf_extractor.fase1.introspeccao_nativa import introspectar_pagina_nativa
from pdf_extractor.modelos import ObjetoGeometrico, Origem, TipoObjeto
from tests.fase1.apoio import renderizar_resumo_md
from tests.fixtures.gerar_pdf_sintetico import gerar_pdf_sintetico

CAMINHO_PDF_CINCO_PAGINAS = (
    Path(__file__).resolve().parents[2] / "docs" / "Testes_PDF" / "Cinco_Pag_teste_inicial..pdf"
)


@pytest.fixture
def pdf_sintetico(tmp_path: Path) -> fitz.Document:
    caminho = gerar_pdf_sintetico(tmp_path / "sintetico.pdf")
    documento = fitz.open(caminho)
    yield documento
    documento.close()


def _por_tipo(objetos: list[ObjetoGeometrico], tipo: TipoObjeto) -> list[ObjetoGeometrico]:
    return [o for o in objetos if o.tipo_preliminar is tipo]


# --- Página 1: sem sobreposição — mapeamento deve ser limpo -----------------


def test_pagina1_tabela_vira_um_unico_vetor_grafico_com_bbox_exata(
    pdf_sintetico: fitz.Document,
) -> None:
    objetos = introspectar_pagina_nativa(pdf_sintetico[0])

    vetores = _por_tipo(objetos, TipoObjeto.VETOR_GRAFICO)

    assert len(vetores) == 1
    bbox = vetores[0].bbox
    assert (bbox.x0, bbox.y0, bbox.x1, bbox.y1) == pytest.approx((50.0, 190.0, 300.0, 290.0))


def test_pagina1_tem_as_duas_imagens_esperadas(pdf_sintetico: fitz.Document) -> None:
    objetos = introspectar_pagina_nativa(pdf_sintetico[0])

    imagens = _por_tipo(objetos, TipoObjeto.IMAGEM)

    bboxes = {(round(i.bbox.x0), round(i.bbox.y0), round(i.bbox.x1), round(i.bbox.y1)) for i in imagens}
    assert bboxes == {(350, 190, 450, 290), (50, 320, 300, 420)}
    assert all(i.origem is Origem.NATIVO and i.contem_texto is None for i in imagens)


def test_pagina1_paragrafo_e_extraido_com_espacos_entre_linhas(
    pdf_sintetico: fitz.Document,
) -> None:
    objetos = introspectar_pagina_nativa(pdf_sintetico[0])

    textos = _por_tipo(objetos, TipoObjeto.TEXTO_CORRIDO)
    paragrafo = next(o for o in textos if o.conteudo and "parágrafo de texto corrido" in o.conteudo)

    assert "textoselecionável" not in paragrafo.conteudo  # bug do esqueleto provisório, corrigido
    assert "texto selecionável" in paragrafo.conteudo


# --- Página 2: sobreposição — comportamento conhecido, não corrigido -------


def test_pagina2_tabelas_sobrepostas_fundem_em_um_unico_vetor_grafico(
    pdf_sintetico: fitz.Document,
) -> None:
    """Achado novo, descoberto ao escrever este módulo (mesma família do
    DAN-0002, agora para vetores em vez de texto): as duas tabelas nativas
    da página 2 se sobrepõem, e algumas de suas linhas se cruzam
    geometricamente — o agrupamento por conectividade, corretamente,
    trata isso como um único componente conectado. O resultado é um
    VETOR_GRAFICO cujo bbox é a união das duas tabelas, não dois objetos
    separados. Mesma decisão do DAN-0002 se aplica aqui: comportamento
    conhecido, não corrigido nesta fase, revisitar com evidência real."""
    objetos = introspectar_pagina_nativa(pdf_sintetico[1])

    vetores = _por_tipo(objetos, TipoObjeto.VETOR_GRAFICO)

    assert len(vetores) == 1
    bbox = vetores[0].bbox
    assert (bbox.x0, bbox.y0, bbox.x1, bbox.y1) == pytest.approx((50.0, 100.0, 450.0, 270.0))


def test_pagina2_imagens_sobrepostas_permanecem_dois_objetos_distintos(
    pdf_sintetico: fitz.Document,
) -> None:
    """Diferente de vetores e texto: imagens nativas não passam por
    agrupamento por conectividade (cada XObject já é uma unidade), então
    sobreposição entre elas não as funde."""
    objetos = introspectar_pagina_nativa(pdf_sintetico[1])

    imagens = _por_tipo(objetos, TipoObjeto.IMAGEM)

    bboxes = {(round(i.bbox.x0), round(i.bbox.y0), round(i.bbox.x1), round(i.bbox.y1)) for i in imagens}
    assert bboxes == {(50, 300, 200, 420), (150, 350, 300, 470)}


def test_pagina2_textos_sobrepostos_sao_fundidos_pelo_proprio_pymupdf(
    pdf_sintetico: fitz.Document,
) -> None:
    """Limitação documentada em DAN-0002: o PyMuPDF já funde os dois
    blocos de texto sobrepostos (A e B) em um único bloco antes desta
    função rodar — não há aqui nenhuma tentativa de detectar/desfazer."""
    objetos = introspectar_pagina_nativa(pdf_sintetico[1])

    textos_sobrepostos = [
        o
        for o in _por_tipo(objetos, TipoObjeto.TEXTO_CORRIDO)
        if o.conteudo and "Bloco de texto" in o.conteudo
    ]

    assert len(textos_sobrepostos) == 1
    assert "Bloco de texto A" in textos_sobrepostos[0].conteudo
    assert "Bloco de texto B" in textos_sobrepostos[0].conteudo


# --- Geração do resumo .md para inspeção humana -----------------------------
# Renderizador compartilhado em tests/fase1/apoio.py — usado também pelo
# golden-file do orquestrador (item 8).


def test_gera_resumo_md_do_sintetico_para_inspecao_humana(pdf_sintetico: fitz.Document) -> None:
    paginas = [introspectar_pagina_nativa(pagina) for pagina in pdf_sintetico]

    resumo = renderizar_resumo_md("sintetico_fase1.pdf (só introspecção nativa)", paginas)

    caminho_saida = Path(__file__).resolve().parent / "saida_exemplo_sintetico.md"
    caminho_saida.write_text(resumo, encoding="utf-8")

    assert caminho_saida.exists()
    assert "VETOR_GRAFICO" not in resumo  # valor do enum é sempre minúsculo (StrEnum)
    assert "vetor_grafico" in resumo


def test_gera_resumo_md_do_cinco_paginas_para_inspecao_humana() -> None:
    documento = fitz.open(CAMINHO_PDF_CINCO_PAGINAS)
    try:
        paginas = [introspectar_pagina_nativa(pagina) for pagina in documento]
    finally:
        documento.close()

    resumo = renderizar_resumo_md(
        "Cinco_Pag_teste_inicial..pdf (só introspecção nativa)", paginas
    )

    caminho_saida = Path(__file__).resolve().parent / "saida_exemplo_cinco_paginas.md"
    caminho_saida.write_text(resumo, encoding="utf-8")

    assert caminho_saida.exists()
    assert len(paginas) == 5


# --- linhas e palavras (frente A2 da reabertura da Fase 2) --------------------------


def test_texto_nativo_traz_linhas_e_palavras_com_caixas(pdf_sintetico: fitz.Document) -> None:
    """Toda linha e toda palavra com a caixa exata, e as linhas
    reconstituem o conteúdo (verificado na construção do objeto)."""
    for pagina in pdf_sintetico:
        for objeto in _por_tipo(introspectar_pagina_nativa(pagina), TipoObjeto.TEXTO_CORRIDO):
            assert objeto.linhas, objeto.conteudo
            assert " ".join(linha.texto for linha in objeto.linhas).split() == objeto.conteudo.split()
            for linha in objeto.linhas:
                assert linha.palavras
                for palavra in linha.palavras:
                    assert linha.bbox.x0 - 0.5 <= palavra.bbox.x0 <= palavra.bbox.x1 <= linha.bbox.x1 + 0.5


def test_palavras_de_uma_linha_de_rotulos_ficam_nas_proprias_colunas(tmp_path: Path) -> None:
    """O caso que a frente A2 resolve: rótulos de colunas na mesma linha de
    base saem num bloco só do PyMuPDF, mas cada palavra guarda a própria
    posição."""
    documento = fitz.open()
    pagina = documento.new_page(width=400, height=200)
    for x, rotulo in ((50, "Item"), (150, "Descrição"), (300, "Valor")):
        pagina.insert_text((x, 100), rotulo, fontsize=10)
    textos = _por_tipo(introspectar_pagina_nativa(pagina), TipoObjeto.TEXTO_CORRIDO)
    documento.close()

    palavras = [(round(p.bbox.x0), p.texto) for t in textos for l in t.linhas for p in l.palavras]
    assert palavras == [(50, "Item"), (150, "Descrição"), (300, "Valor")]


def test_linha_so_de_espaco_nao_entra(tmp_path: Path) -> None:
    """Uma linha só de espaço punha espaço duplo no conteúdo (354 dos 623
    textos do manual) e não tem palavra para repartir."""
    documento = fitz.open()
    pagina = documento.new_page(width=400, height=200)
    pagina.insert_text((50, 100), "antes", fontsize=10)
    pagina.insert_text((50, 112), "   ", fontsize=10)
    pagina.insert_text((50, 124), "depois", fontsize=10)
    textos = _por_tipo(introspectar_pagina_nativa(pagina), TipoObjeto.TEXTO_CORRIDO)
    documento.close()

    assert all("  " not in t.conteudo for t in textos)
    assert all(linha.texto.strip() for t in textos for linha in t.linhas)


def test_palavras_de_uma_mesma_linha_tem_caixas_proprias(tmp_path: Path) -> None:
    """Uma linha só do PDF com várias palavras: cada uma com a própria
    caixa, não a da linha (mutante que dava a caixa da linha a toda palavra
    sobrevivia; revisão da frente A2)."""
    documento = fitz.open()
    pagina = documento.new_page(width=400, height=200)
    pagina.insert_text((50, 100), "Item          Descrição", fontsize=10)
    [texto] = _por_tipo(introspectar_pagina_nativa(pagina), TipoObjeto.TEXTO_CORRIDO)
    documento.close()

    [linha] = texto.linhas
    primeira, segunda = linha.palavras
    assert (primeira.texto, segunda.texto) == ("Item", "Descrição")
    assert primeira.bbox.x1 < segunda.bbox.x0
    assert primeira.bbox.x0 == pytest.approx(linha.bbox.x0, abs=1) and segunda.bbox.x1 == pytest.approx(linha.bbox.x1, abs=1)


def test_espaco_nao_separavel_separa_palavras() -> None:
    """O critério é o de `str.split`: o espaço não separável (U+00A0, comum
    em documento do Word) separa — sem isso a palavra levaria um espaço e
    a extração cairia na invariante de `PalavraNativa`. A linha é montada
    no formato do `rawdict`, porque o PyMuPDF troca o U+00A0 por espaço
    comum ao escrever uma página de teste."""
    from pdf_extractor.fase1.introspeccao_nativa import _linha_nativa

    caracteres = [
        {"c": c, "bbox": (10.0 * i, 0.0, 10.0 * i + 8, 10.0)} for i, c in enumerate("R$ 100,00")
    ]
    linha = _linha_nativa({"bbox": (0.0, 0.0, 80.0, 10.0), "spans": [{"chars": caracteres}]})

    assert [p.texto for p in linha.palavras] == ["R$", "100,00"]
    assert linha.palavras[1].bbox.x0 == 30.0
