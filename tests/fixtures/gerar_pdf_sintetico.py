"""Gerador do PDF sintético de teste da Fase 1.

Produz um PDF de 2 páginas com composição conhecida e controlada — texto
corrido, tabela nativa (grade vetorial + texto em célula), imagem
decorativa (sem texto) e imagem com texto embutido na página 1; três
cenários de sobreposição (tabela‑tabela, imagem‑imagem, texto‑texto) na
página 2.

Diferente dos PDFs reais em docs/Testes_PDF (cujo conteúdo exato não é
conhecido a priori), a geometria de cada elemento aqui é exposta como
constantes (`ELEMENTOS_PAGINA_1`, `ELEMENTOS_PAGINA_2`) para que os testes
de introspecção nativa da Fase 1 possam comparar o que foi detectado
contra o que sabemos, de antemão, que existe no arquivo.

Este módulo não gera o PDF na importação. Para gerar o arquivo usado nos
testes, execute:
    uv run python -m tests.fixtures.gerar_pdf_sintetico
Isso escreve docs/Testes_PDF/sintetico_fase1.pdf.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import fitz
from PIL import Image, ImageDraw

# Mesmo tamanho de página dos PDFs reais em docs/Testes_PDF (Letter),
# verificado empiricamente antes de escolher este valor.
TAMANHO_PAGINA = (612.0, 792.0)

CAMINHO_SAIDA_PADRAO = (
    Path(__file__).resolve().parents[2] / "docs" / "Testes_PDF" / "sintetico_fase1.pdf"
)


@dataclass(frozen=True)
class ElementoEsperado:
    """Descrição de um elemento que sabemos, de antemão, ter sido desenhado
    no PDF sintético — usado pelos testes de introspecção para verificar o
    que deveria ser detectado, sem depender de inspeção visual manual."""

    pagina: int  # 0-indexado, como fitz
    tipo: str  # "texto" | "tabela" | "imagem" | "imagem_com_texto"
    bbox: tuple[float, float, float, float]  # (x0, y0, x1, y1) em pontos
    descricao: str


# --- Página 1: elementos básicos --------------------------------------------

_P1_TEXTO_BBOX = (50.0, 90.0, 545.0, 160.0)
_P1_TABELA_BBOX = (50.0, 190.0, 300.0, 290.0)
_P1_IMAGEM_DECORATIVA_BBOX = (350.0, 190.0, 450.0, 290.0)
_P1_IMAGEM_COM_TEXTO_BBOX = (50.0, 320.0, 300.0, 420.0)

# --- Página 2: sobreposições -------------------------------------------------

_P2_TABELA_A_BBOX = (50.0, 100.0, 300.0, 220.0)
_P2_TABELA_B_BBOX = (200.0, 150.0, 450.0, 270.0)  # sobrepõe A em x=200-300, y=150-220

_P2_IMAGEM_A_BBOX = (50.0, 300.0, 200.0, 420.0)
_P2_IMAGEM_B_BBOX = (150.0, 350.0, 300.0, 470.0)  # sobrepõe A em x=150-200, y=350-420

_P2_TEXTO_A_BBOX = (50.0, 500.0, 300.0, 560.0)
_P2_TEXTO_B_BBOX = (200.0, 530.0, 450.0, 590.0)  # sobrepõe A em x=200-300, y=530-560

ELEMENTOS_PAGINA_1: tuple[ElementoEsperado, ...] = (
    ElementoEsperado(0, "texto", _P1_TEXTO_BBOX, "parágrafo de texto corrido"),
    ElementoEsperado(0, "tabela", _P1_TABELA_BBOX, "tabela nativa 3x3"),
    ElementoEsperado(0, "imagem", _P1_IMAGEM_DECORATIVA_BBOX, "imagem decorativa, sem texto"),
    ElementoEsperado(
        0, "imagem_com_texto", _P1_IMAGEM_COM_TEXTO_BBOX, "imagem com texto embutido nos pixels"
    ),
)

ELEMENTOS_PAGINA_2: tuple[ElementoEsperado, ...] = (
    ElementoEsperado(1, "tabela", _P2_TABELA_A_BBOX, "tabela A (sobreposta por B)"),
    ElementoEsperado(1, "tabela", _P2_TABELA_B_BBOX, "tabela B (sobrepõe A)"),
    ElementoEsperado(1, "imagem", _P2_IMAGEM_A_BBOX, "imagem A (sobreposta por B)"),
    ElementoEsperado(1, "imagem", _P2_IMAGEM_B_BBOX, "imagem B (sobrepõe A)"),
    ElementoEsperado(1, "texto", _P2_TEXTO_A_BBOX, "texto A (sobreposto por B)"),
    ElementoEsperado(1, "texto", _P2_TEXTO_B_BBOX, "texto B (sobrepõe A)"),
)


def _gerar_png_decorativo(cor_rgb: tuple[int, int, int]) -> bytes:
    """Gera uma imagem raster sólida, sem nenhum texto — usada para os
    casos "imagem decorativa" e as duas imagens sobrepostas da página 2."""
    imagem = Image.new("RGB", (300, 300), color=cor_rgb)
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return buffer.getvalue()


def _gerar_png_com_texto(texto: str) -> bytes:
    """Gera uma imagem raster com texto desenhado nos pixels (não texto PDF
    selecionável) — simula um gráfico escaneado ou foto contendo texto,
    usada para o caso "imagem com texto"."""
    imagem = Image.new("RGB", (500, 200), color=(255, 255, 255))
    desenho = ImageDraw.Draw(imagem)
    desenho.rectangle((10, 10, 490, 190), outline=(0, 0, 0), width=3)
    desenho.text((30, 80), texto, fill=(0, 0, 0))
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return buffer.getvalue()


def _desenhar_tabela(pagina: fitz.Page, bbox: tuple[float, float, float, float]) -> None:
    """Desenha uma tabela nativa 3x3: grade vetorial (linhas) + texto em
    cada célula — sem usar nenhuma API de "tabela" do PyMuPDF, para que a
    introspecção precise reconstruir a tabela a partir de vetores + texto,
    como aconteceria com uma tabela nativa real de um PDF gerado por outra
    ferramenta."""
    x0, y0, x1, y1 = bbox
    n_colunas, n_linhas = 3, 3
    largura_coluna = (x1 - x0) / n_colunas
    altura_linha = (y1 - y0) / n_linhas

    for i in range(n_linhas + 1):
        y = y0 + i * altura_linha
        pagina.draw_line((x0, y), (x1, y), color=(0, 0, 0), width=1.0)
    for j in range(n_colunas + 1):
        x = x0 + j * largura_coluna
        pagina.draw_line((x, y0), (x, y1), color=(0, 0, 0), width=1.0)

    for linha in range(n_linhas):
        for coluna in range(n_colunas):
            texto_celula = f"L{linha + 1}C{coluna + 1}"
            px = x0 + coluna * largura_coluna + 5
            py = y0 + linha * altura_linha + altura_linha / 2
            pagina.insert_text((px, py), texto_celula, fontsize=9)


def gerar_pdf_sintetico(caminho_saida: Path = CAMINHO_SAIDA_PADRAO) -> Path:
    """Constrói o PDF sintético e o salva em `caminho_saida`.

    Retorna o caminho escrito. Sobrescreve o arquivo se já existir — o
    conteúdo é sempre determinístico a partir deste módulo, então não há
    estado a preservar entre gerações.
    """
    documento = fitz.open()

    # --- Página 1: elementos básicos ---
    pagina1 = documento.new_page(width=TAMANHO_PAGINA[0], height=TAMANHO_PAGINA[1])
    pagina1.insert_text((50, 60), "Página 1: Elementos Básicos", fontsize=16)

    pagina1.insert_textbox(
        fitz.Rect(*_P1_TEXTO_BBOX),
        "Este é um parágrafo de texto corrido nativo, usado para validar a "
        "extração de spans de texto selecionável diretamente do conteúdo "
        "do PDF, sem qualquer necessidade de OCR.",
        fontsize=11,
    )

    _desenhar_tabela(pagina1, _P1_TABELA_BBOX)

    pagina1.insert_image(fitz.Rect(*_P1_IMAGEM_DECORATIVA_BBOX), stream=_gerar_png_decorativo((120, 170, 220)))

    pagina1.insert_image(
        fitz.Rect(*_P1_IMAGEM_COM_TEXTO_BBOX),
        stream=_gerar_png_com_texto("TEXTO DENTRO DA IMAGEM"),
    )

    # --- Página 2: sobreposições ---
    pagina2 = documento.new_page(width=TAMANHO_PAGINA[0], height=TAMANHO_PAGINA[1])
    pagina2.insert_text((50, 60), "Página 2: Sobreposições", fontsize=16)

    _desenhar_tabela(pagina2, _P2_TABELA_A_BBOX)
    _desenhar_tabela(pagina2, _P2_TABELA_B_BBOX)

    pagina2.insert_image(fitz.Rect(*_P2_IMAGEM_A_BBOX), stream=_gerar_png_decorativo((220, 120, 120)))
    pagina2.insert_image(fitz.Rect(*_P2_IMAGEM_B_BBOX), stream=_gerar_png_decorativo((120, 220, 150)))

    pagina2.insert_textbox(
        fitz.Rect(*_P2_TEXTO_A_BBOX),
        "Bloco de texto A, posicionado para que sua área se sobreponha "
        "parcialmente ao bloco de texto B abaixo.",
        fontsize=11,
    )
    pagina2.insert_textbox(
        fitz.Rect(*_P2_TEXTO_B_BBOX),
        "Bloco de texto B, sobrepondo parcialmente o bloco de texto A.",
        fontsize=11,
    )

    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    documento.save(caminho_saida)
    documento.close()
    return caminho_saida


if __name__ == "__main__":
    caminho = gerar_pdf_sintetico()
    print(f"PDF sintético gerado em: {caminho}")
