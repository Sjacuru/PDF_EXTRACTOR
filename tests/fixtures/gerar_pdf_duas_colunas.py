"""Gerador do PDF sintético de duas colunas (ordem de leitura, item 5 da Fase 3).

Produz um PDF A4 de 7 páginas com texto nativo, uma por caso de leiaute que
a ordem de leitura precisa resolver. Cada bloco de texto começa com um
rótulo `Bnn` na ordem em que um leitor humano o leria, então a ordem
esperada de uma página é a ordem dos rótulos — a medição é automática, sem
gabarito à parte.

1. duas colunas simples sob título e subtítulo de largura total, com
   rodapé curto alinhado à esquerda — o rodapé não cruza a coluna da
   direita e é lido antes dela: limitação conhecida, documentada em
   `fase3/ordem_leitura.py`;
2. duas zonas de colunas separadas por uma régua horizontal (vetor);
3. duas zonas de colunas SEM nenhum separador — a falha conhecida do método
   (DAN-0008): a geometria é a de duas colunas longas;
4. figura atravessando as duas colunas no meio da zona — leitura por banda,
   como Breuel e Docling (os rótulos codificam essa decisão);
5. zona de duas colunas dentro de uma moldura desenhada — vetor que contém
   os blocos e não pode contar como separador;
6. título centralizado curto entre parágrafos de largura total (caso do PR
   #4438 do Docling);
7. capa de jornal: foto, manchete e subtítulo de largura total, três colunas.

Diferente de `gerar_pdf_sintetico.py`, não expõe a geometria como
constantes: o que os testes e a validação precisam é a ordem, e ela está
nos rótulos. Página A4 (595×842 pt), tamanho do Diário Oficial de teste.

Este módulo não gera o PDF na importação. Para gerar o arquivo:
    uv run python -m tests.fixtures.gerar_pdf_duas_colunas
Isso escreve docs/Testes_PDF/sintetico_duas_colunas.pdf.
"""

from __future__ import annotations

import io
from pathlib import Path

import fitz
from PIL import Image

CAMINHO_SAIDA_PADRAO = (
    Path(__file__).resolve().parents[2] / "docs" / "Testes_PDF" / "sintetico_duas_colunas.pdf"
)
LARGURA, ALTURA = 595.0, 842.0
MARGEM = 40.0
CALHA = 20.0
LOREM = (
    "Texto corrido de preenchimento para o bloco, com palavras suficientes "
    "para ocupar algumas linhas da coluna e parecer um parágrafo de verdade."
)


def _png(cor: tuple[int, int, int]) -> bytes:
    """Imagem raster sólida, sem texto — figura decorativa."""
    imagem = Image.new("RGB", (300, 200), color=cor)
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return buffer.getvalue()


class _Pagina:
    """Página em construção; numera os blocos na ordem em que são criados —
    que é a ordem de leitura esperada."""

    def __init__(self, doc: fitz.Document) -> None:
        self.page = doc.new_page(width=LARGURA, height=ALTURA)
        self.n = 0

    def bloco(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        texto: str | None = None,
        tamanho: float = 10.0,
        alinhamento: int = 0,
    ) -> None:
        self.n += 1
        conteudo = f"B{self.n:02d} " + (texto if texto is not None else LOREM)
        sobra = self.page.insert_textbox(
            fitz.Rect(x0, y0, x1, y1), conteudo, fontsize=tamanho, fontname="helv", align=alinhamento
        )
        if sobra < 0:
            raise ValueError(f"bloco B{self.n:02d} não coube em ({x0}, {y0}, {x1}, {y1}): faltam {-sobra:.1f} pt")

    def regua(self, y: float, x0: float = MARGEM, x1: float = LARGURA - MARGEM) -> None:
        self.page.draw_line((x0, y), (x1, y), color=(0, 0, 0), width=0.8)

    def moldura(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.page.draw_rect(fitz.Rect(x0, y0, x1, y1), color=(0, 0, 0), width=0.8)

    def figura(self, x0: float, y0: float, x1: float, y1: float, cor: tuple[int, int, int] = (90, 140, 200)) -> None:
        self.page.insert_image(fitz.Rect(x0, y0, x1, y1), stream=_png(cor))


def _colunas(n: int) -> list[tuple[float, float]]:
    """Faixas horizontais (x0, x1) de `n` colunas iguais entre as margens."""
    util = LARGURA - 2 * MARGEM - (n - 1) * CALHA
    largura = util / n
    return [(MARGEM + i * (largura + CALHA), MARGEM + i * (largura + CALHA) + largura) for i in range(n)]


def _paragrafos(p: _Pagina, x0: float, x1: float, y0: float, quantos: int, altura: float = 60.0, vao: float = 24.0) -> None:
    y = y0
    for _ in range(quantos):
        p.bloco(x0, y, x1, y + altura)
        y += altura + vao


def gerar_pdf_duas_colunas(caminho_saida: Path = CAMINHO_SAIDA_PADRAO) -> Path:
    """Constrói o PDF e o salva em `caminho_saida`; devolve o caminho escrito."""
    doc = fitz.open()
    (e0, e1), (d0, d1) = _colunas(2)

    # 1 — duas colunas simples, rodapé curto alinhado à esquerda
    p = _Pagina(doc)
    p.bloco(MARGEM, 60, LARGURA - MARGEM, 90, "Título de largura total da página", 16)
    p.bloco(MARGEM, 100, LARGURA - MARGEM, 125, "Subtítulo de largura total, logo abaixo do título", 11)
    _paragrafos(p, e0, e1, 150, 3)
    _paragrafos(p, d0, d1, 150, 3)
    p.bloco(MARGEM, 760, LARGURA - MARGEM, 790, "Rodapé de largura total, último bloco da página", 9)

    # 2 — duas zonas de colunas separadas por régua
    p = _Pagina(doc)
    p.bloco(MARGEM, 60, LARGURA - MARGEM, 90, "Título de largura total", 16)
    _paragrafos(p, e0, e1, 120, 2)
    _paragrafos(p, d0, d1, 120, 2)
    p.regua(300)
    _paragrafos(p, e0, e1, 330, 2)
    _paragrafos(p, d0, d1, 330, 2)

    # 3 — duas zonas SEM separador (só um vão vertical maior)
    p = _Pagina(doc)
    p.bloco(MARGEM, 60, LARGURA - MARGEM, 90, "Título de largura total", 16)
    _paragrafos(p, e0, e1, 120, 2)
    _paragrafos(p, d0, d1, 120, 2)
    _paragrafos(p, e0, e1, 360, 2)
    _paragrafos(p, d0, d1, 360, 2)

    # 4 — figura atravessando as duas colunas no meio da zona
    p = _Pagina(doc)
    p.bloco(MARGEM, 60, LARGURA - MARGEM, 90, "Título de largura total", 16)
    _paragrafos(p, e0, e1, 120, 2)
    _paragrafos(p, d0, d1, 120, 2)
    p.figura(MARGEM + 60, 300, LARGURA - MARGEM - 60, 420)
    _paragrafos(p, e0, e1, 450, 2)
    _paragrafos(p, d0, d1, 450, 2)

    # 5 — zona de duas colunas dentro de uma moldura
    p = _Pagina(doc)
    p.bloco(MARGEM, 60, LARGURA - MARGEM, 90, "Título de largura total", 16)
    p.moldura(MARGEM - 10, 110, LARGURA - MARGEM + 10, 320)
    _paragrafos(p, e0, e1, 120, 2)
    _paragrafos(p, d0, d1, 120, 2)
    p.bloco(MARGEM, 350, LARGURA - MARGEM, 410, "Parágrafo de largura total depois da moldura. " + LOREM, 10)

    # 6 — título centralizado curto entre parágrafos de largura total
    p = _Pagina(doc)
    p.bloco(MARGEM, 60, LARGURA - MARGEM, 120, "Parágrafo de largura total antes do capítulo. " + LOREM, 10)
    p.bloco(230, 150, 365, 176, "CAPÍTULO I", 12, 1)
    p.bloco(MARGEM, 190, LARGURA - MARGEM, 250, "Parágrafo de largura total depois do capítulo. " + LOREM, 10)
    p.bloco(MARGEM, 270, MARGEM + 280, 296, "Linha curta alinhada à esquerda.", 10)

    # 7 — capa de jornal: foto, manchete, subtítulo, três colunas
    p = _Pagina(doc)
    p.figura(MARGEM, 50, LARGURA - MARGEM, 300, cor=(200, 120, 90))
    p.bloco(MARGEM, 320, LARGURA - MARGEM, 360, "Manchete de largura total em corpo grande", 20, 1)
    p.bloco(MARGEM, 370, LARGURA - MARGEM, 395, "Subtítulo de largura total, centralizado", 12, 1)
    for c0, c1 in _colunas(3):
        _paragrafos(p, c0, c1, 420, 2, altura=90)

    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    doc.save(caminho_saida)
    doc.close()
    return caminho_saida


if __name__ == "__main__":
    print(f"PDF sintético de duas colunas gerado em: {gerar_pdf_duas_colunas()}")
