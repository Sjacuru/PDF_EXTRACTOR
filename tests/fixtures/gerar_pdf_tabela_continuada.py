"""Gerador do PDF sintético de tabela continuada (item 6 da Fase 3).

Produz um PDF A4 de 23 páginas com tabelas desenhadas a vetor (grade de
linhas) e texto nativo nas células preenchidas, um caso de leiaute por par (ou
trio) de páginas. Todas as páginas têm tabela, então todo par de páginas
consecutivas é candidato; `LIGACOES_ESPERADAS` diz, por par (índices de
página a partir de zero), quantas linhas de cabeçalho repetidas a
continuidade de tabela deve registrar, ou `None` quando não deve ligar. Par
fora do dicionário é fronteira entre casos: o título "Caso N" no topo da
página seguinte, ou um parágrafo sob a tabela anterior, impede a ligação.

1. cabeçalho repetido (título mesclado + rótulos das colunas) → 2 linhas;
2. continuação sem cabeçalho repetido → 0;
3. cadeia de três páginas, rótulos repetidos → duas ligações de 1 linha;
4. legenda entre duas tabelas distintas de mesma estrutura → sem ligação;
5. o mesmo formulário, com o mesmo conteúdo, impresso duas vezes → sem
   ligação (regra da cópia);
6. mesmo modelo, conteúdo diferente, nada entre as tabelas → o certo seria
   não ligar; a geometria não distingue e liga, com 2 linhas de cabeçalho —
   limitação registrada em `fase3/continuidade_tabela.py`, listada em
   `LIMITACOES_CONHECIDAS`;
7. margens espelhadas: continuação deslocada 1 cm à esquerda, mesmas
   larguras → 2 linhas;
8. mesmo número de colunas, larguras diferentes → sem ligação;
9. banner (imagem) no topo da página seguinte e rodapé "Página N" nas duas
   páginas — que o item 3 da Fase 3 (cabeçalho/rodapé repetido, contador de
   página) tira do corpo → 1 linha; se os blocos do item 3 forem devolvidos
   à verificação sem o rótulo `PageFooter` que só o OCR dá, o rodapé
   bloqueia (o script de validação mostra os dois resultados);
10. tabela na coluna esquerda de uma página de duas colunas, com texto na
    coluna direita nas duas páginas e um parágrafo da coluna direita
    inteiramente abaixo da altura em que a tabela termina — só a faixa
    horizontal o distingue de um texto entre os trechos → 1 linha;
11. formulário em branco cortado (cabeçalho repetido, linhas vazias) → 2.

Página A4 (595×842 pt). Este módulo não gera o PDF na importação. Para
gerar o arquivo:
    uv run python -m tests.fixtures.gerar_pdf_tabela_continuada
Isso escreve docs/Testes_PDF/sintetico_tabela_continuada.pdf.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from pathlib import Path

import fitz
from PIL import Image

CAMINHO_SAIDA_PADRAO = (
    Path(__file__).resolve().parents[2] / "docs" / "Testes_PDF" / "sintetico_tabela_continuada.pdf"
)
LARGURA, ALTURA = 595.0, 842.0
MARGEM = 40.0
ALTURA_LINHA = 20.0
LARGURAS = (50.0, 300.0, 100.0)
LARGURAS_ESTREITAS = (40.0, 150.0, 50.0)
TITULO = [["Tabela 1 - Ocorrências do contrato", None, None]]  # hífen: "helv" não codifica o meia-risca
ROTULOS = [["Item", "Descrição", "Valor"]]

LIGACOES_ESPERADAS: dict[tuple[int, int], int | None] = {
    (0, 1): 2,
    (2, 3): 0,
    (4, 5): 1,
    (5, 6): 1,
    (7, 8): None,
    (9, 10): None,
    (11, 12): None,
    (13, 14): 2,
    (15, 16): None,
    (17, 18): 1,
    (19, 20): 1,
    (21, 22): 2,
}
# Pares em que o resultado medido difere do esperado por limitação declarada
# do método, com o que a geometria devolve.
LIMITACOES_CONHECIDAS: dict[tuple[int, int], int | None] = {(11, 12): 2}


def _png(cor: tuple[int, int, int]) -> bytes:
    """Imagem raster sólida, sem texto — banner decorativo."""
    imagem = Image.new("RGB", (400, 30), color=cor)
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return buffer.getvalue()


def _dados(primeiro: int, ultimo: int, prefixo: str = "") -> list[list[str | None]]:
    return [[f"{i}", f"{prefixo}Descrição do item {i}", f"{i * 10},00"] for i in range(primeiro, ultimo + 1)]


def _vazias(quantas: int) -> list[list[str | None]]:
    return [[None, None, None] for _ in range(quantas)]


class _Documento:
    def __init__(self) -> None:
        self.doc = fitz.open()
        self.pagina: fitz.Page | None = None

    def nova(self) -> fitz.Page:
        self.pagina = self.doc.new_page(width=LARGURA, height=ALTURA)
        return self.pagina

    def texto(self, x0: float, y0: float, x1: float, y1: float, texto: str) -> None:
        assert self.pagina is not None
        self.pagina.insert_textbox(fitz.Rect(x0, y0, x1, y1), texto, fontsize=9, fontname="helv")

    def tabela(
        self,
        x0: float,
        y0: float,
        larguras: Sequence[float],
        linhas: Sequence[Sequence[str | None]],
        mescladas: Sequence[int] = (),
    ) -> float:
        """Grade de linhas vetoriais com um texto nativo por célula; nas linhas
        em `mescladas` há uma célula só, com o primeiro conteúdo. Devolve o y
        da borda inferior."""
        assert self.pagina is not None
        pagina = self.pagina
        xs = [x0]
        for largura in larguras:
            xs.append(xs[-1] + largura)
        y = y0
        for indice, celulas in enumerate(linhas):
            y1 = y + ALTURA_LINHA
            pagina.draw_line((xs[0], y), (xs[-1], y))
            if indice in mescladas:
                pagina.draw_line((xs[0], y), (xs[0], y1))
                pagina.draw_line((xs[-1], y), (xs[-1], y1))
                if celulas[0]:
                    self.texto(xs[0] + 3, y + 4, xs[-1] - 3, y1, celulas[0])
            else:
                for x in xs:
                    pagina.draw_line((x, y), (x, y1))
                for coluna, conteudo in enumerate(celulas):
                    if conteudo:
                        self.texto(xs[coluna] + 3, y + 4, xs[coluna + 1] - 3, y1, conteudo)
            y = y1
        pagina.draw_line((xs[0], y), (xs[-1], y))
        return y

    def caso(self, numero: int, titulo: str) -> None:
        self.nova()
        self.texto(MARGEM, 50, 500, 70, f"Caso {numero}: {titulo}")


def gerar_pdf_tabela_continuada(caminho_saida: Path = CAMINHO_SAIDA_PADRAO) -> Path:
    d = _Documento()

    d.caso(1, "cabeçalho repetido")
    d.tabela(MARGEM, 90, LARGURAS, TITULO + ROTULOS + _dados(1, 34), mescladas=(0,))
    d.nova()
    d.tabela(MARGEM, 40, LARGURAS, TITULO + ROTULOS + _dados(35, 42), mescladas=(0,))
    d.texto(MARGEM, 300, 500, 330, "Parágrafo depois da tabela.")

    d.caso(2, "sem cabeçalho repetido")
    d.tabela(MARGEM, 90, LARGURAS, ROTULOS + _dados(1, 35))
    d.nova()
    d.tabela(MARGEM, 40, LARGURAS, _dados(36, 40))

    d.caso(3, "cadeia de três páginas")
    d.tabela(MARGEM, 90, LARGURAS, ROTULOS + _dados(1, 35))
    d.nova()
    d.tabela(MARGEM, 40, LARGURAS, ROTULOS + _dados(36, 73))
    d.nova()
    d.tabela(MARGEM, 40, LARGURAS, ROTULOS + _dados(74, 80))

    d.caso(4, "legenda entre tabelas distintas")
    d.tabela(MARGEM, 90, LARGURAS, ROTULOS + _dados(1, 35))
    d.nova()
    d.texto(MARGEM, 40, 500, 60, "Tabela 2 - Outra tabela, mesmas colunas")
    d.tabela(MARGEM, 70, LARGURAS, ROTULOS + _dados(1, 8))

    d.caso(5, "formulário idêntico repetido")
    d.tabela(MARGEM, 90, LARGURAS, TITULO + ROTULOS + _dados(1, 6), mescladas=(0,))
    d.nova()
    d.tabela(MARGEM, 40, LARGURAS, TITULO + ROTULOS + _dados(1, 6), mescladas=(0,))

    d.caso(6, "mesmo modelo, conteúdo diferente")
    d.tabela(MARGEM, 90, LARGURAS, TITULO + ROTULOS + _dados(1, 6, "A "), mescladas=(0,))
    d.nova()
    d.tabela(MARGEM, 40, LARGURAS, TITULO + ROTULOS + _dados(1, 6, "B "), mescladas=(0,))

    d.caso(7, "margens espelhadas")
    d.tabela(85.0, 90, LARGURAS, TITULO + ROTULOS + _dados(1, 34), mescladas=(0,))
    d.nova()
    d.tabela(85.0 - 28.35, 40, LARGURAS, TITULO + ROTULOS + _dados(35, 40), mescladas=(0,))

    d.caso(8, "larguras diferentes")
    d.tabela(MARGEM, 90, LARGURAS, ROTULOS + _dados(1, 35))
    d.nova()
    d.tabela(MARGEM, 40, (80.0, 270.0, 100.0), ROTULOS + _dados(36, 40))

    d.caso(9, "banner e rodapé numerado")
    d.tabela(MARGEM, 90, LARGURAS, ROTULOS + _dados(1, 35))
    d.texto(MARGEM, 810, 300, 830, "Página 18")
    pagina = d.nova()
    pagina.insert_image(fitz.Rect(MARGEM, 8, 555, 32), stream=_png((200, 200, 255)))
    d.tabela(MARGEM, 40, LARGURAS, ROTULOS + _dados(36, 40))
    d.texto(MARGEM, 810, 300, 830, "Página 19")

    d.caso(10, "duas colunas")
    d.texto(MARGEM, 90, 280, 300, "Parágrafo da coluna esquerda antes da tabela. " * 6)
    d.tabela(MARGEM, 320, LARGURAS_ESTREITAS, ROTULOS + _dados(1, 14))  # termina em y=620
    d.texto(310, 90, 555, 640, "Parágrafo da coluna direita, ao lado da tabela. " * 20)
    d.texto(310, 650, 555, 800, "Nota da coluna direita, abaixo da altura em que a tabela termina. " * 3)
    d.nova()
    d.tabela(MARGEM, 40, LARGURAS_ESTREITAS, ROTULOS + _dados(15, 20))
    d.texto(MARGEM, 200, 280, 400, "Parágrafo da coluna esquerda depois da tabela. " * 6)
    d.texto(310, 40, 555, 800, "Parágrafo da coluna direita, outra vez até o fim. " * 20)

    d.caso(11, "formulário em branco cortado")
    d.tabela(MARGEM, 90, LARGURAS, TITULO + ROTULOS + _vazias(34), mescladas=(0,))
    d.nova()
    d.tabela(MARGEM, 40, LARGURAS, TITULO + ROTULOS + _vazias(4), mescladas=(0,))

    assert d.doc.page_count == 23
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    d.doc.save(caminho_saida)
    d.doc.close()
    return caminho_saida


if __name__ == "__main__":
    print(gerar_pdf_tabela_continuada())
