"""Mede o viés da caixa que o OCR de página inteira devolve para cada bloco, contra a geometria exata da Fase 1.

Achado da pesquisa da frente A1 da reabertura da Fase 2 (2026-11-30). Sem servidor: lê o OCR real gravado
por `scripts/coletar_ocr_real.py` (`docs/validacao/ocr_real/`) e a Fase 1 de produção em cache.

Duas referências:

- **manual** (texto nativo, caixa exata): para cada bloco utilizável, a união dos textos nativos que ele lê
  (`alinhamento_texto.bloco_le_o_texto`) contra a caixa do bloco;
- **do** e **cinco** (texto desenhado como contorno vetorial): a união dos glifos que o bloco reivindica pela
  regra de produção (o primeiro bloco na ordem do OCR que toca), sem os grupos gigantes do DAN-0003. A
  referência depende da própria reivindicação, então é mais ruidosa que a do manual.

Imprime o desvio por faixa de altura e a reta de mínimos quadrados de cada borda contra a coordenada.

Uso: `uv run python -X utf8 scripts/medir_vies_caixa_ocr.py`
"""

from __future__ import annotations

import json
import pickle
import statistics
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import fitz
from PIL import Image

from coletar_ocr_real import PDFS, PreditorGravado, carregar_coleta, sem_servidor_local
from pdf_extractor.fase1.geometria import uniao_bbox
from pdf_extractor.fase1.orquestrador import mapear_geometria
from pdf_extractor.fase2 import reconciliacao as rec
from pdf_extractor.fase2.alinhamento_texto import bloco_le_o_texto
from pdf_extractor.fase2.classificacao import Roteamento, classificar_pagina
from pdf_extractor.fase2.ocr import DPI_OCR, ocr_pagina
from pdf_extractor.modelos import BoundingBox, TipoObjeto

CACHE = Path(tempfile.gettempdir()) / "pdf_extractor_validacao"
ROTULOS_DE_TEXTO = ("Text", "SectionHeader", "ListGroup", "Footnote", "PageHeader", "PageFooter", "Caption")


def fase1(nome: str):
    cache = CACHE / f"fase1_producao_{nome}_linhas.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    CACHE.mkdir(parents=True, exist_ok=True)
    paginas = mapear_geometria(PDFS[nome])
    cache.write_bytes(pickle.dumps(paginas))
    return paginas


def ocr_gravado(nome: str, indice: int, pagina: fitz.Page):
    coleta = carregar_coleta(nome)
    pm = pagina.get_pixmap(dpi=DPI_OCR)
    imagem = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
    return ocr_pagina(imagem, indice, PreditorGravado(coleta[str(indice)]), dpi=DPI_OCR)


def reta(xs: list[float], ys: list[float]) -> tuple[float, float]:
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return a, my - a * mx


def relatar(nome: str, medidas: list[tuple[float, float, float]]) -> None:
    """`medidas`: (centro vertical do texto, topo do bloco − topo do texto, base do bloco − base do texto)."""
    print(f"\n{nome}: {len(medidas)} blocos")
    for faixa in ((0, 200), (200, 400), (400, 600), (600, 900)):
        m = [x for x in medidas if faixa[0] <= x[0] < faixa[1]]
        if m:
            print(f"   y em [{faixa[0]}, {faixa[1]}): {len(m):3d} blocos; borda de cima {statistics.median(x[1] for x in m):+5.1f} pt, "
                  f"de baixo {statistics.median(x[2] for x in m):+5.1f} pt (medianas)")
    for coluna, nome_borda in ((1, "de cima"), (2, "de baixo")):
        a, b = reta([x[0] for x in medidas], [x[coluna] for x in medidas])
        residuo = statistics.median(abs(x[coluna] - (a * x[0] + b)) for x in medidas)
        print(f"   borda {nome_borda}: desvio = {a:+.4f}·y {b:+.2f} pt; resíduo mediano absoluto {residuo:.2f} pt")


def manual() -> None:
    paginas = fase1("manual")
    doc = fitz.open(PDFS["manual"])
    medidas, horizontais = [], []
    for indice, (objetos, pagina) in enumerate(zip(paginas, doc)):
        roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
        nativos = [r.objeto for r in roteados if r.roteamento is Roteamento.NENHUMA and r.objeto.conteudo
                   and r.objeto.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO]
        rec._escapar_texto_nativo(nativos)
        for bloco in ocr_gravado("manual", indice, pagina).blocos:
            if bloco.skipped or not bloco.conteudo or bloco.rotulo not in ROTULOS_DE_TEXTO:
                continue
            lidos = [n for n in nativos if rec._sobrepoe(n.bbox, bloco.bbox) and bloco_le_o_texto(bloco.conteudo, n.conteudo)]
            if not lidos:
                continue
            u = uniao_bbox([n.bbox for n in lidos])
            medidas.append(((u.y0 + u.y1) / 2, bloco.bbox.y0 - u.y0, bloco.bbox.y1 - u.y1))
            horizontais.append((u.x0, bloco.bbox.x0 - u.x0, u.x1, bloco.bbox.x1 - u.x1))
    doc.close()
    relatar("manual (texto nativo lido pelo bloco)", medidas)
    a, b = reta([h[0] for h in horizontais], [h[1] for h in horizontais])
    print(f"   borda da esquerda: desvio = {a:+.4f}·x {b:+.2f} pt; mediana {statistics.median(h[1] for h in horizontais):+.1f} pt")
    print(f"   borda da direita: mediana {statistics.median(h[3] for h in horizontais):+.1f} pt (texto de margem direita irregular)")


def glifos(nome: str) -> None:
    paginas = fase1(nome)
    doc = fitz.open(PDFS[nome])
    medidas = []
    for indice, (objetos, pagina) in enumerate(zip(paginas, doc)):
        roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
        pendentes = [r.objeto for r in roteados if r.roteamento is Roteamento.ABSORVIDO_OCR]
        for bloco in ocr_gravado(nome, indice, pagina).blocos:
            if bloco.skipped or not bloco.conteudo or bloco.rotulo not in ROTULOS_DE_TEXTO:
                continue
            contidos = [o for o in pendentes if rec._sobrepoe(o.bbox, bloco.bbox)]
            for o in contidos:
                pendentes.remove(o)
            if not contidos:
                continue
            u = uniao_bbox([o.bbox for o in contidos])
            if u.y1 - u.y0 > 120 or (u.x1 - u.x0) > 1.5 * (bloco.bbox.x1 - bloco.bbox.x0):
                continue  # grupo vetorial gigante (DAN-0003): não diz onde está o texto do bloco
            medidas.append(((u.y0 + u.y1) / 2, bloco.bbox.y0 - u.y0, bloco.bbox.y1 - u.y1))
    doc.close()
    relatar(f"{nome} (glifos reivindicados pelo bloco)", medidas)


if __name__ == "__main__":
    sem_servidor_local()
    for nome in ("manual", "do", "cinco"):
        bruto = json.loads((RAIZ / "docs/validacao/ocr_real" / f"{nome}.json").read_text(encoding="utf-8"))
        chave = next(iter(bruto["paginas"]))
        with fitz.open(PDFS[nome]) as doc:
            r = doc[int(chave)].rect
        registro = bruto["paginas"][chave]
        print(f"{nome}: imagem do OCR {registro['tamanho']} px (página de {r.width:.0f}×{r.height:.0f} pt a {bruto['dpi']} dpi), "
              f"image_bbox {registro['image_bbox']}")
    manual()
    glifos("do")
    glifos("cinco")
