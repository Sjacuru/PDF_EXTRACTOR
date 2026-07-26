"""Esqueleto provisório: PDF → Markdown, só para avaliação antecipada.

ATENÇÃO — este script NÃO é a Fase 1 nem a Fase 3 reais. É uma fatia fina e
deliberadamente simplificada, atravessando as três fases do Módulo Piloto
só para conteúdo nativo, para dar sinal cedo sobre o risco mais alto e
menos testado do desenho até agora: a linearização (ordem de leitura).

Simplificações assumidas aqui que NÃO refletem decisões finais:
  - Detecção de tabela via `page.find_tables()` (heurística embutida do
    PyMuPDF) — a Fase 1 real ainda não decidiu se usa isso, um parser
    dedicado (camelot/pdfplumber), ou agrupamento de vetores por
    conectividade (como a Anatomia aprovada descreve).
  - Linearização por ordenação simples (y0, x0) — sem detecção de coluna.
    A Fase 3 real ainda não passou por grill-me.
  - Imagens viram sempre um placeholder — nenhum detector de presença de
    texto, OCR ou VLM está implementado ainda (isso é Fase 1 passos
    restantes + Fase 2, ainda não construídos).
  - Cobertura, fusão espacial e conflitos (o núcleo da Anatomia da Fase 1)
    não são exercitados aqui — só introspecção nativa direta.

Uso:
    uv run python scripts/esqueleto_md_provisorio.py <caminho_pdf> <caminho_md_saida>
"""

from __future__ import annotations

import sys
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdf_extractor.fase1.modelos import (  # noqa: E402
    BoundingBox,
    ObjetoGeometrico,
    Origem,
    TipoObjeto,
)


def _bbox_contida(interna: fitz.Rect, externa: fitz.Rect, limiar: float = 0.7) -> bool:
    """True se ao menos `limiar` da área de `interna` cai dentro de `externa`.

    Usado só para excluir da extração de texto solto os spans que já fazem
    parte de uma tabela detectada — evita duplicar o conteúdo da tabela
    como parágrafos soltos.
    """
    intersecao = interna & externa
    if intersecao.is_empty or interna.get_area() == 0:
        return False
    return (intersecao.get_area() / interna.get_area()) >= limiar


def _extrair_tabelas(pagina: fitz.Page) -> list[ObjetoGeometrico]:
    objetos = []
    for tabela in pagina.find_tables().tables:
        objetos.append(
            ObjetoGeometrico(
                bbox=BoundingBox(*tabela.bbox),
                tipo_preliminar=TipoObjeto.TABELA_NATIVA,
                origem=Origem.NATIVO,
                conteudo=tabela.to_markdown(),
            )
        )
    return objetos


def _extrair_texto(pagina: fitz.Page, bboxes_tabelas: list[fitz.Rect]) -> list[ObjetoGeometrico]:
    objetos = []
    for bloco in pagina.get_text("dict")["blocks"]:
        if bloco["type"] != 0:  # 0 = texto; 1 = imagem
            continue
        retangulo_bloco = fitz.Rect(bloco["bbox"])
        if any(_bbox_contida(retangulo_bloco, bbox_tabela) for bbox_tabela in bboxes_tabelas):
            continue  # já coberto por uma tabela detectada

        texto = "".join(
            span["text"] for linha in bloco["lines"] for span in linha["spans"]
        ).strip()
        if not texto:
            continue

        objetos.append(
            ObjetoGeometrico(
                bbox=BoundingBox(*bloco["bbox"]),
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=Origem.NATIVO,
                conteudo=texto,
            )
        )
    return objetos


def _extrair_imagens(pagina: fitz.Page) -> list[ObjetoGeometrico]:
    objetos = []
    for imagem in pagina.get_images():
        xref = imagem[0]
        for retangulo in pagina.get_image_rects(xref):
            objetos.append(
                ObjetoGeometrico(
                    bbox=BoundingBox(retangulo.x0, retangulo.y0, retangulo.x1, retangulo.y1),
                    tipo_preliminar=TipoObjeto.IMAGEM,
                    origem=Origem.NATIVO,
                    contem_texto=None,  # não avaliado nesta versão provisória
                )
            )
    return objetos


def _serializar_objeto(objeto: ObjetoGeometrico) -> str:
    if objeto.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO:
        return f"{objeto.conteudo}\n"
    if objeto.tipo_preliminar is TipoObjeto.TABELA_NATIVA:
        return f"{objeto.conteudo}\n"
    if objeto.tipo_preliminar is TipoObjeto.IMAGEM:
        largura = objeto.bbox.x1 - objeto.bbox.x0
        altura = objeto.bbox.y1 - objeto.bbox.y0
        return (
            f"*[imagem: {largura:.0f}×{altura:.0f}pt — conteúdo não avaliado "
            "nesta versão provisória; Fase 2 ainda não implementada]*\n"
        )
    return f"*[objeto tipo={objeto.tipo_preliminar} não tratado no esqueleto provisório]*\n"


def converter_pdf_para_markdown_provisorio(caminho_pdf: Path) -> str:
    """Converte um PDF inteiro em Markdown usando só introspecção nativa.

    Retorna o Markdown como string. Ver docstring do módulo para o que fica
    de fora (OCR, VLM, cobertura, fusão, detecção de coluna)."""
    documento = fitz.open(caminho_pdf)
    partes_markdown = []

    try:
        for indice_pagina, pagina in enumerate(documento):
            objetos_tabela = _extrair_tabelas(pagina)
            bboxes_tabelas = [
                fitz.Rect(o.bbox.x0, o.bbox.y0, o.bbox.x1, o.bbox.y1) for o in objetos_tabela
            ]
            objetos = (
                objetos_tabela
                + _extrair_texto(pagina, bboxes_tabelas)
                + _extrair_imagens(pagina)
            )

            # Linearização naive: y0 depois x0, sem detecção de coluna.
            objetos.sort(key=lambda o: (o.bbox.y0, o.bbox.x0))

            partes_markdown.append(f"<!-- página {indice_pagina + 1} -->\n")
            partes_markdown.extend(_serializar_objeto(o) for o in objetos)
            partes_markdown.append("\n---\n")
    finally:
        documento.close()

    return "\n".join(partes_markdown)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(
            "Uso: uv run python scripts/esqueleto_md_provisorio.py "
            "<caminho_pdf> <caminho_md_saida>"
        )
        raise SystemExit(1)

    caminho_pdf_entrada = Path(sys.argv[1])
    caminho_md_saida = Path(sys.argv[2])

    markdown = converter_pdf_para_markdown_provisorio(caminho_pdf_entrada)

    caminho_md_saida.parent.mkdir(parents=True, exist_ok=True)
    caminho_md_saida.write_text(markdown, encoding="utf-8")
    print(f"Markdown provisório escrito em: {caminho_md_saida}")
