"""Validação do item 11 da Fase 3 (orquestrador): o Markdown do documento
inteiro, nos três documentos reais do corpus, renderizado.

Artefato de inspeção, não código de produção. Uso (os renderizadores não
são dependência do projeto):

    uv run --with cmarkgfm --with "markdown-it-py[linkify]" python -X utf8 scripts/validar_orquestrador_fase3.py

Para cada documento — o PDF de 5 páginas, o Diário Oficial e o manual —:
a Fase 1 de produção (com o detector do Surya, em cache fora do
repositório, o mesmo de `validar_reabertura_fase2.py`); a Fase 2 inteira
(`classificar_e_extrair`), com o OCR real gravado por
`scripts/coletar_ocr_real.py` (`docs/validacao/ocr_real/`) entregue por um
adaptador que devolve a página gravada a cada chamada, e um VLM falso cuja
descrição se declara simulada, com um identificador tirado dos pixels do
recorte — não há descrição real do VLM gravada; e a
Fase 3 (`montar_markdown`). A função pública `extrair_para_markdown` não
roda aqui numa chamada só: ela criaria o OCR e o VLM reais, que precisam do
servidor da máquina canônica.

A configuração de ambiente da Fase 2 é desligada (`_ambiente_configurado`
dos módulos de OCR e de descrição): ela pararia um servidor llama.cpp de pé
nesta máquina (`configurar_ambiente_descricao`), e o OCR gravado não precisa
dela.

Grava o Markdown de cada documento em `docs/validacao/fase3-item11-saidas/`
e imprime, por documento: páginas, tamanho, contagem de cada marca
(abertura de página, nota de página 100% OCR, marca de OCR por bloco,
descrição de VLM, marcador de falha e a variante com contagem, marca de
continuação de tabela), tabelas em pipe e em HTML e blocos repetidos; e,
renderizado no cmark-gfm e no markdown-it, quantas tabelas, quantas
aberturas de página, quantos marcadores e quantas marcas de continuação
saem como ênfase num parágrafo próprio — a marca engolida por um bloco
HTML vizinho não sairia assim.
"""

from __future__ import annotations

import hashlib
import pickle
import re
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import cmarkgfm  # noqa: E402
from cmarkgfm.cmark import Options  # noqa: E402
from markdown_it import MarkdownIt  # noqa: E402
from surya.inference.schema import BatchOutputItem  # noqa: E402

import pdf_extractor.fase2.descricao as descricao_module  # noqa: E402
import pdf_extractor.fase2.ocr as ocr_module  # noqa: E402
from coletar_ocr_real import PDFS, PreditorGravado, carregar_coleta  # noqa: E402
from pdf_extractor.fase1.orquestrador import mapear_geometria  # noqa: E402
from pdf_extractor.fase2.orquestrador import classificar_e_extrair  # noqa: E402
from pdf_extractor.fase3.orquestrador import montar_markdown  # noqa: E402

CACHE = Path(tempfile.gettempdir()) / "pdf_extractor_validacao"
SAIDAS = RAIZ / "docs" / "validacao" / "fase3-item11-saidas"
DESCRICAO_SIMULADA = "Descrição simulada pela validação, o VLM não rodou: imagem {}."


class PreditorDoDocumento:
    """O OCR real gravado de um documento inteiro: a k-ésima chamada devolve
    a página k (a Fase 2 chama o OCR uma vez por página, em ordem)."""

    def __init__(self, coleta: dict[str, dict]) -> None:
        self._coleta = coleta
        self._pagina = 0

    def __call__(self, imagens, full_page: bool = True):
        registro = self._coleta[str(self._pagina)]
        self._pagina += 1
        return PreditorGravado(registro)(imagens, full_page)


class VLMSimulado:
    """Descrição que se declara simulada, com um identificador tirado dos
    pixels do recorte — letras, não dígitos, para o item 3 não tomar o
    identificador por contador de página. Recorte igual, descrição igual
    (o logotipo repetido agrupa como agruparia com o VLM real, se ele o
    descrevesse igual); recorte diferente, descrição diferente. Com uma
    descrição fixa, o item 3 agrupava imagens distintas na mesma posição."""

    def generate(self, batch):
        saidas = []
        for item in batch:
            resumo = hashlib.sha1(item.image.tobytes()).hexdigest()[:6]
            identificador = "".join("abcdefghijklmnop"[int(c, 16)] for c in resumo)
            saidas.append(BatchOutputItem(raw=DESCRICAO_SIMULADA.format(identificador), token_count=10, error=False))
        return saidas


def fase1(nome: str):
    cache = CACHE / f"fase1_producao_{nome}_linhas.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    CACHE.mkdir(parents=True, exist_ok=True)
    paginas = mapear_geometria(PDFS[nome])
    cache.write_bytes(pickle.dumps(paginas))
    return paginas


def contagens(markdown: str) -> dict[str, int]:
    blocos = markdown.split("\n\n")
    return {
        "aberturas de página": len(re.findall(r"^\*\(Página \d+\)\*$", markdown, re.M)),
        "notas de página 100% OCR": len(re.findall(r"^\*\(Página \d+: todo o texto", markdown, re.M)),
        "marcas de OCR por bloco": markdown.count("*(texto extraído via OCR)*"),
        "descrições de VLM": markdown.count("*(descrição de imagem gerada por VLM)*"),
        "marcadores de falha": len(re.findall(r"^\*\[Conteúdo não extraído — ", markdown, re.M)),
        "marcadores com contagem": len(re.findall(r"^\*\[Conteúdo não extraído em \d+ regiões", markdown, re.M)),
        "marcas de continuação de tabela": len(re.findall(r"^\*\(continuação da tabela da página \d+:", markdown, re.M)),
        "tabelas em pipe": sum(1 for b in blocos if b.startswith("| ") and "\n| --- |" in b),
        "tabelas em HTML": sum(1 for b in blocos if b.startswith("<table")),
        "blocos repetidos": markdown.count("*(repetido nas páginas"),
    }


def renderizado(html: str) -> dict[str, int]:
    return {
        "tabelas": html.count("<table"),
        "aberturas como parágrafo": len(re.findall(r"<p><em>\(Página \d+[):]", html)),
        "marcadores como parágrafo": len(re.findall(r"<p><em>\[Conteúdo não extraído", html)),
        "continuações como parágrafo": len(re.findall(r"<p><em>\(continuação da tabela", html)),
    }


def main() -> None:
    ocr_module._ambiente_configurado = True
    descricao_module._ambiente_configurado = True
    SAIDAS.mkdir(parents=True, exist_ok=True)
    markdown_it = MarkdownIt("gfm-like")
    for nome in ("cinco", "do", "manual"):
        coleta = carregar_coleta(nome)
        paginas = fase1(nome)
        inicio = time.perf_counter()
        paginas_finais, falhas = classificar_e_extrair(paginas, PDFS[nome], PreditorDoDocumento(coleta), VLMSimulado())
        meio = time.perf_counter()
        markdown = montar_markdown(paginas_finais)
        fim = time.perf_counter()
        destino = SAIDAS / f"{nome}.md"
        destino.write_text(markdown, encoding="utf-8")
        c = contagens(markdown)
        print(f"\n===== {PDFS[nome].name}: {len(paginas)} páginas → {destino.relative_to(RAIZ)}")
        print(f"  Fase 2 com o OCR gravado: {meio - inicio:.1f} s; Fase 3: {fim - meio:.2f} s; "
              f"{len(markdown)} caracteres, {len(markdown.split(chr(10) + chr(10)))} blocos; {len(falhas)} falha(s) na lista "
              f"({dict(Counter(f.tipo.name for f in falhas))})")
        for chave, valor in c.items():
            print(f"  {chave}: {valor}")
        for rotulo, html in (
            ("cmark-gfm", cmarkgfm.github_flavored_markdown_to_html(markdown, options=Options.CMARK_OPT_UNSAFE)),
            ("markdown-it", markdown_it.render(markdown)),
        ):
            r = renderizado(html)
            esperado_tabelas = c["tabelas em pipe"] + c["tabelas em HTML"]
            esperado_aberturas = c["aberturas de página"] + c["notas de página 100% OCR"]
            esperado_marcadores = c["marcadores de falha"] + c["marcadores com contagem"]
            print(
                f"  {rotulo:11s}: {r['tabelas']} tabela(s) de {esperado_tabelas}; "
                f"{r['aberturas como parágrafo']} abertura(s) de {esperado_aberturas}; "
                f"{r['marcadores como parágrafo']} marcador(es) de {esperado_marcadores}; "
                f"{r['continuações como parágrafo']} continuação(ões) de {c['marcas de continuação de tabela']}"
            )


if __name__ == "__main__":
    main()
