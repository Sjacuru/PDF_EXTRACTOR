"""Validação do item 5 da Fase 3 (ordem de leitura) contra documentos reais e sintéticos.

Artefato de inspeção, não código de produção (mesma categoria de
`validar_ocr_local.py`). Dois modos:

    uv run scripts/validar_ordem_leitura.py local
        Fase 1 local (introspecção + detector do Surya em CPU + fusão) nas
        páginas escolhidas do manual, do sintético da Fase 1 e do sintético de
        duas colunas; classificação da Fase 2 como proxy, sem OCR — tabela vira
        nó, glifo roteado ao OCR some (seria absorvido), decorativo entra só como
        separador, texto nativo dentro de tabela vira célula. Referência de
        ordem: os rótulos Bnn do sintético de duas colunas (ordem humana) ou a
        ordem do fluxo de conteúdo do PDF (texto nativo — não é gabarito: caixa
        flutuante do Word vem fora da ordem visual).

    uv run scripts/validar_ordem_leitura.py do
        Fase 1 + Fase 2 com o OCR real do Diário Oficial de teste, gravado por
        `scripts/coletar_ocr_real.py do` na máquina canônica, com a
        configuração de produção, e traduzido por `ocr_pagina` como em
        produção; depois `ordenar_pagina` sobre a saída real da Fase 2. (Até
        2026-11-16 este modo chamava o servidor e pulava
        `configurar_ambiente_ocr`, isto é, rodava sem a regeneração de
        página inteira de produção.) Referência: a
        ordem em que o OCR de página inteira devolveu os blocos (o modelo foi
        treinado para ler na ordem certa; blocos de texto idêntico — "RESOLVE"
        em dezoito portarias — são casados também pela sobreposição de bbox).

Imprime, por página, o número de nós, os pares discordantes com a referência
(distância de Kendall sobre os nós que têm referência) e a listagem na ordem
obtida. Os pickles intermediários ficam em <tempdir>/pdf_extractor_validacao/
para repetir sem recomputar (apague para forçar). Os números registrados em
docs/validacao/fase3-item5-ordem-leitura-real.md saíram daqui.
"""

from __future__ import annotations

import pickle
import re
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts" / "maquina_canonica"))
sys.stdout.reconfigure(encoding="utf-8")

import fitz  # noqa: E402
from PIL import Image  # noqa: E402

from pdf_extractor.fase1.deteccao_visual import detectar_texto_visual  # noqa: E402
from pdf_extractor.fase1.fusao import fundir_nativo_e_visual  # noqa: E402
from pdf_extractor.fase1.introspeccao_nativa import introspectar_pagina_nativa  # noqa: E402
from pdf_extractor.fase2.classificacao import Roteamento, classificar_pagina  # noqa: E402
from pdf_extractor.fase2.descricao import _consolidar_imagens_adjacentes  # noqa: E402
from pdf_extractor.fase2.orquestrador import reconstruir_ou_registrar_falha  # noqa: E402
from pdf_extractor.fase3.ordem_leitura import e_no_de_leitura, ordenar_pagina  # noqa: E402
from pdf_extractor.modelos import BoundingBox, ObjetoGeometrico, Proveniencia, TipoObjeto  # noqa: E402

PDFS = {
    "duas_colunas": (RAIZ / "docs" / "Testes_PDF" / "sintetico_duas_colunas.pdf", None),
    "sintetico": (RAIZ / "docs" / "Testes_PDF" / "sintetico_fase1.pdf", None),
    "manual": (RAIZ / "docs" / "Testes_PDF" / "Manual CGM - Gestão e Fisc de Contratos 2023.pdf", [0, 3, 4, 10, 25, 39, 46]),
}
DO = RAIZ / "docs" / "Testes_PDF" / "DO_paginas_teste.pdf"
CACHE = Path(tempfile.gettempdir()) / "pdf_extractor_validacao"
CACHE.mkdir(exist_ok=True)

_ROTULO = re.compile(r"\bB(\d\d)\b")
_TAG = re.compile(r"<[^>]+>")


# --- medição -------------------------------------------------------------------------------------

def _intersecao(a: BoundingBox, b: BoundingBox) -> float:
    return max(0.0, min(a.x1, b.x1) - max(a.x0, b.x0)) * max(0.0, min(a.y1, b.y1) - max(a.y0, b.y0))


def referencia_rotulos(ordem: list[ObjetoGeometrico]) -> dict[int, float]:
    ref = {}
    for k, o in enumerate(ordem):
        m = _ROTULO.search(o.conteudo or "")
        if m:
            ref[k] = int(m.group(1))
    return ref


def referencia_fluxo(ordem: list[ObjetoGeometrico], objetos_fase1: list[ObjetoGeometrico]) -> dict[int, float]:
    posicao = {id(o): i for i, o in enumerate(objetos_fase1)}
    return {k: posicao[id(o)] for k, o in enumerate(ordem)
            if o.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO and o.conteudo and id(o) in posicao}


def referencia_ocr(ordem: list[ObjetoGeometrico], blocos) -> dict[int, float]:
    ref = {}
    for k, o in enumerate(ordem):
        if o.proveniencia is Proveniencia.OCR and o.conteudo:
            candidatos = [b for b, bloco in enumerate(blocos)
                          if bloco.conteudo and bloco.conteudo.strip() == o.conteudo.strip()]
            if candidatos:
                ref[k] = max(candidatos, key=lambda b: (_intersecao(blocos[b].bbox, o.bbox), -abs(blocos[b].bbox.y0 - o.bbox.y0)))
    return ref


def discordancia(ref: dict[int, float], n: int) -> tuple[int, int, list[tuple[int, int]]]:
    """Pares (a antes de b na ordem obtida) em que a referência diz o contrário."""
    seq = [k for k in range(n) if k in ref]
    ruins = [(seq[a], seq[b]) for a in range(len(seq)) for b in range(a + 1, len(seq)) if ref[seq[a]] > ref[seq[b]]]
    pares = len(seq) * (len(seq) - 1) // 2
    return len(ruins), pares, ruins


def resumo(o: ObjetoGeometrico) -> str:
    texto = " ".join(_TAG.sub(" ", o.conteudo or "").split())[:48]
    rotulo = o.rotulo_semantico or ("tabela" if o.estrutura_tabela else o.tipo_preliminar.value)
    falha = f" FALHA:{o.falhas[0].tipo.value}" if o.falhas else ""
    return f"{rotulo:<13} ({o.bbox.x0:4.0f},{o.bbox.y0:4.0f},{o.bbox.x1:4.0f},{o.bbox.y1:4.0f}){falha} {texto}"


def relatar(nome: str, numero: int, pagina: list[ObjetoGeometrico], ref_de, detalhar: bool) -> None:
    t0 = time.perf_counter()
    ordem = ordenar_pagina(pagina)
    dt = time.perf_counter() - t0
    ref = ref_de(ordem)
    ruins, pares, exemplos = discordancia(ref, len(ordem))
    pct = f"{100 * ruins / pares:.1f}%" if pares else "n/a"
    separadores = sum(not e_no_de_leitura(o) for o in pagina)
    print(f"\n=== {nome} p.{numero}: {len(ordem)} nós, {separadores} só separadores, {len(ref)} com referência — "
          f"discordantes {ruins}/{pares} ({pct}), {dt * 1000:.1f} ms ===")
    if detalhar:
        for pos, o in enumerate(ordem, start=1):
            marca = f"ref={ref[pos - 1]:.0f}" if (pos - 1) in ref else ""
            print(f"  {pos:3d} {marca:<7} {resumo(o)}")
    for a, b in exemplos[:6]:
        print(f"  discordante: [{resumo(ordem[a])[-48:]}] saiu antes de [{resumo(ordem[b])[-48:]}]")


# --- entradas -------------------------------------------------------------------------------------

def fase1_pagina(pagina: fitz.Page, det_predictor) -> list[ObjetoGeometrico]:
    nativos = introspectar_pagina_nativa(pagina)
    visuais = detectar_texto_visual(pagina, det_predictor)
    return fundir_nativo_e_visual(nativos, visuais)


def _contem(w: BoundingBox, u: BoundingBox) -> bool:
    return w.x0 <= u.x0 and w.y0 <= u.y0 and w.x1 >= u.x1 and w.y1 >= u.y1


def proxy_fase2(objetos: list[ObjetoGeometrico], pagina: fitz.Page) -> list[ObjetoGeometrico]:
    """O que a Fase 2 entregaria sem OCR: tabela reconstruída, glifo absorvido
    fora, imagens consolidadas, texto dentro de tabela consumido como célula."""
    caixas = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
    saida, imagens = [], []
    for r in classificar_pagina(objetos, caixas):
        o = r.objeto
        if r.roteamento is Roteamento.PARSER_TABELA:
            reconstruir_ou_registrar_falha(r, pagina.number)
            saida.append(o)
        elif r.roteamento is Roteamento.ABSORVIDO_OCR:
            continue
        elif o.tipo_preliminar is TipoObjeto.IMAGEM:
            imagens.append(o)
        else:
            saida.append(o)
    tabelas = [o.bbox for o in saida if o.estrutura_tabela is not None]
    saida = [o for o in saida if o.estrutura_tabela is not None or o.tipo_preliminar is not TipoObjeto.TEXTO_CORRIDO
             or not any(_contem(t, o.bbox) for t in tabelas)]
    return saida + list(_consolidar_imagens_adjacentes(imagens))


def modo_local() -> None:
    from surya.detection import DetectionPredictor

    cache = CACHE / "fase1_corpus_linhas.pkl"  # com `linhas` (frente A2); pickles anteriores não as têm
    if cache.exists():
        corpus = pickle.loads(cache.read_bytes())
    else:
        det_predictor = DetectionPredictor()
        corpus = {}
        for nome, (caminho, paginas) in PDFS.items():
            doc = fitz.open(caminho)
            corpus[nome] = {n: fase1_pagina(doc[n], det_predictor)
                            for n in (range(doc.page_count) if paginas is None else paginas)}
            doc.close()
        cache.write_bytes(pickle.dumps(corpus))
    for nome, paginas in corpus.items():
        doc = fitz.open(PDFS[nome][0])
        for numero, objetos in paginas.items():
            pagina = proxy_fase2(objetos, doc[numero])
            ref_de = referencia_rotulos if nome == "duas_colunas" else (lambda ordem, objetos=objetos: referencia_fluxo(ordem, objetos))
            relatar(nome, numero, pagina, ref_de, detalhar=(nome != "manual"))
        doc.close()


def modo_do() -> None:
    from coletar_ocr_real import PreditorGravado, carregar_coleta, sem_servidor_local

    sem_servidor_local()

    from pdf_extractor.fase1.orquestrador import mapear_geometria
    from pdf_extractor.fase2.ocr import DPI_OCR, ocr_pagina
    from pdf_extractor.fase2.reconciliacao import reconciliar_pagina

    # Fase 1 com `linhas` (frente A2), reconciliação da frente A1 (bloco `Table` como conteúdo) e
    # bloco sem palavra tratado como vazio (item 11 da Fase 3, 2026-12-08: o `<img/>` do cabeçalho):
    # um pickle anterior traria a saída da Fase 2 de antes.
    cache = CACHE / "do_fase2_ocr_gravado_item11.pkl"
    if cache.exists():
        resultados = pickle.loads(cache.read_bytes())
    else:
        coleta = carregar_coleta("do")
        t0 = time.perf_counter()
        paginas = mapear_geometria(DO)
        faltando = [n for n in range(len(paginas)) if str(n) not in coleta]
        if faltando:
            raise SystemExit(f"OCR do DO não gravado para os índices {faltando}: rode scripts/coletar_ocr_real.py do")
        print(f"Fase 1: {len(paginas)} páginas em {time.perf_counter() - t0:.1f} s", flush=True)
        doc = fitz.open(DO)
        resultados = {}
        for n, objetos in enumerate(paginas):
            pagina = doc[n]
            caixas = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
            roteados = classificar_pagina(objetos, caixas)
            for r in roteados:
                if r.roteamento is Roteamento.PARSER_TABELA:
                    reconstruir_ou_registrar_falha(r, n)
            pm = pagina.get_pixmap(dpi=DPI_OCR)
            imagem = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
            registro = coleta[str(n)]
            resultado_ocr = ocr_pagina(imagem, n, PreditorGravado(registro), dpi=DPI_OCR)
            finais, falhas = reconciliar_pagina(n, roteados, resultado_ocr)
            print(f"p.{n}: OCR {registro['segundos']:.1f} s na coleta, {len(resultado_ocr.blocos)} blocos; {len(finais)} objetos finais, {len(falhas)} falhas", flush=True)
            resultados[n] = {"finais": finais, "blocos": resultado_ocr.blocos, "ocr_s": registro["segundos"]}
        doc.close()
        cache.write_bytes(pickle.dumps(resultados))
    for n, r in resultados.items():
        finais = r["finais"]
        imagens = [o for o in finais if o.tipo_preliminar is TipoObjeto.IMAGEM]
        pagina = [o for o in finais if o.tipo_preliminar is not TipoObjeto.IMAGEM] + list(_consolidar_imagens_adjacentes(imagens))
        relatar("do", n, pagina, lambda ordem, blocos=r["blocos"]: referencia_ocr(ordem, blocos), detalhar=True)


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "local"
    {"local": modo_local, "do": modo_do}[modo]()
