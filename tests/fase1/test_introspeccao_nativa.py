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
from pdf_extractor.fase1.modelos import ObjetoGeometrico, Origem, TipoObjeto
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
