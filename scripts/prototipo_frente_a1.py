"""Frente A1 da reabertura da Fase 2: protótipo de medição que precedeu o desenho (2026-11-30).

Não é código de produção nem a validação final da frente (esta vai para a Parte A1 de
`scripts/validar_reabertura_fase2.py`); fica aqui porque o diretório temporário da sessão evapora.
Sem servidor: OCR real gravado (`docs/validacao/ocr_real/`) e Fase 1 de produção em cache.

Variantes da reconciliação, comparadas no DO, no manual e no PDF de 5 páginas:
  P   produção;
  R   produção + reivindicação pela maior fração contida (regra da anatomia);
  A1  R + Table sem grade nossa, ou sobre grade sem texto, vira conteúdo + bloco que não explica
      palavra nenhuma do nativo sai inteiro + sem `_orfaos_para_objetos`;
  T   as regras de A1 com a reivindicação de produção (primeiro bloco na ordem do OCR que toca).

Variáveis de ambiente: CORRIGIR_VIES=1 inverte a reta do viés da caixa do OCR medida no manual
(`scripts/medir_vies_caixa_ocr.py`), só como diagnóstico; DESPEJAR_MD=1 grava o Markdown das
tabelas do OCR do DO em `a1_tabelas_do.json` no cache.

Medido contra a reconciliação anterior à frente A1. Depois dela, a variante P chama a reconciliação
nova (`reconciliar_pagina`), e os números de P só se repetem sobre o código anterior (`git stash`);
`_orfaos_para_objetos`, que a frente A1 removeu, está copiada aqui para as variantes P e R.

Uso: `uv run python -X utf8 scripts/prototipo_frente_a1.py`
"""

import pickle
import re
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from html import escape, unescape
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import fitz
from PIL import Image

from coletar_ocr_real import PDFS, PreditorGravado, carregar_coleta, sem_servidor_local
from pdf_extractor.fase1.geometria import uniao_bbox
from pdf_extractor.fase2.alinhamento_texto import _e_palavra, bloco_le_o_texto, sobra_do_ocr
from pdf_extractor.fase2.classificacao import Roteamento, classificar_pagina
from pdf_extractor.fase2.descricao import _consolidar_imagens_adjacentes
from pdf_extractor.fase2.ocr import DPI_OCR, ocr_pagina
from pdf_extractor.fase2.orquestrador import reconstruir_ou_registrar_falha
from pdf_extractor.fase2 import reconciliacao as rec
from pdf_extractor.fase3.ordem_leitura import ordenar_pagina
from pdf_extractor.fase3.serializacao import html_para_markdown
from pdf_extractor.modelos import (
    BoundingBox, FalhaRegistrada, ObjetoGeometrico, Origem, Proveniencia, TipoFalha, TipoObjeto,
)

CACHE = Path(tempfile.gettempdir()) / "pdf_extractor_validacao"
TAG = re.compile(r"<[^>]+>")


def plano(html):
    return " ".join(unescape(TAG.sub(" ", html or "")).split())


def fracao(bbox, alvo):
    a = rec._area(bbox)
    return rec._area_de_sobreposicao(bbox, alvo) / a if a > 0 else 0.0


def escolher(bbox, candidatos, maior_fracao):
    tocam = [(k, b) for k, b in candidatos if rec._sobrepoe(bbox, b.bbox)]
    if not tocam:
        return None
    if not maior_fracao:
        return tocam[0][0]
    return max(tocam, key=lambda kb: (fracao(bbox, kb[1].bbox), -kb[0]))[0]


def envoltoria(estrutura):
    cs = estrutura.celulas
    return BoundingBox(min(c.bbox.x0 for c in cs), min(c.bbox.y0 for c in cs), max(c.bbox.x1 for c in cs), max(c.bbox.y1 for c in cs))


def corresponde(bloco_bbox, env):
    cx, cy = rec._centro(bloco_bbox)
    ex, ey = rec._centro(env)
    return (env.x0 <= cx <= env.x1 and env.y0 <= cy <= env.y1) or (
        bloco_bbox.x0 <= ex <= bloco_bbox.x1 and bloco_bbox.y0 <= ey <= bloco_bbox.y1
    )


def palavras(texto):
    return [p for p in texto.split() if _e_palavra(p)]


def consolidar(absorvidos, blocos, n, nativos, consumidos, falha_pagina, textos_rotulo, ignorados, grades_do_bloco, v):
    maior = v in ("R", "A1")  # T: regras da A1 com a reivindicação de produção
    utilizaveis = [(k, b) for k, b in enumerate(blocos) if not b.skipped and b.conteudo and id(b) not in ignorados]
    dono = {id(r): escolher(r.objeto.bbox, utilizaveis, maior) for r in absorvidos}
    pendentes = list(absorvidos)
    rotulados = set()
    resultado, falhas, substituidas, intactos = [], [], set(), 0
    for k, bloco in utilizaveis:
        contidos = [r for r in pendentes if dono[id(r)] == k]
        for r in contidos:
            pendentes.remove(r)
        grades = grades_do_bloco.get(k, [])
        sob = sorted((x for x in nativos if rec._sobrepoe(x.bbox, bloco.bbox)), key=lambda x: (x.bbox.y0, x.bbox.x0))
        if sob:
            for x in sob:
                if id(x) not in consumidos and id(x) not in rotulados and bloco_le_o_texto(bloco.conteudo, (textos_rotulo or {}).get(id(x), x.conteudo)):
                    rec._rotular_pelo_bloco(x, bloco)
                    rotulados.add(id(x))
            sobra = sobra_do_ocr([x.conteudo for x in sob], bloco.conteudo)
            if not sobra:
                rep = next((x for x in sob if id(x) not in consumidos), sob[0])
                rep.glifos_absorvidos += len(contidos)
                continue
            if v in ("A1", "T") and palavras(sobra) == palavras(sobra_do_ocr([], bloco.conteudo)):
                conteudo = bloco.conteudo
                intactos += 1
            else:
                conteudo = f"<p>{escape(sobra, quote=False)}</p>"
        else:
            conteudo = bloco.conteudo
        geometria = [r.objeto for r in contidos] + [g.objeto for g in grades]
        if geometria:
            bbox_final = uniao_bbox([o.bbox for o in geometria])
            origem = Origem.NATIVO if any(o.origem is Origem.NATIVO for o in geometria) else Origem.VISUAL
        else:
            bbox_final, origem = bloco.bbox, Origem.VISUAL
        substituidas.update(id(g.objeto) for g in grades)
        resultado.append(ObjetoGeometrico(bbox=bbox_final, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=origem, conteudo=conteudo,
                                          proveniencia=Proveniencia.OCR, rotulo_semantico=bloco.rotulo, glifos_absorvidos=len(contidos)))
    com_falha = [(k, b) for k, b in enumerate(blocos) if b.falha is not None]
    dono_f = {id(r): escolher(r.objeto.bbox, com_falha, maior) for r in pendentes}
    for k, bloco in com_falha:
        contidos = [r for r in pendentes if dono_f[id(r)] == k]
        for r in contidos:
            pendentes.remove(r)
        if contidos:
            bbox_final = uniao_bbox([r.objeto.bbox for r in contidos])
            falha = FalhaRegistrada(tipo=bloco.falha.tipo, tentativas=bloco.falha.tentativas, pagina=n, bbox=bbox_final, mensagem=bloco.falha.mensagem)
        elif any(rec._sobrepoe(r.objeto.bbox, bloco.bbox) for r in absorvidos) or any(rec._sobrepoe(x.bbox, bloco.bbox) for x in nativos):
            falhas.append(bloco.falha)
            continue
        else:
            bbox_final, falha = bloco.bbox, bloco.falha
        falhas.append(falha)
        resultado.append(ObjetoGeometrico(bbox=bbox_final, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.VISUAL,
                                          proveniencia=Proveniencia.OCR, rotulo_semantico=bloco.rotulo, glifos_absorvidos=len(contidos), falhas=[falha]))
    if falha_pagina is not None and not pendentes:
        falhas.append(falha_pagina)
    elif pendentes and not blocos:
        bbox_final = uniao_bbox([r.objeto.bbox for r in pendentes])
        falha = FalhaRegistrada(tipo=TipoFalha.ERRO_FERRAMENTA, tentativas=None, pagina=n, bbox=bbox_final, mensagem="página sem bloco")
        falhas.append(falha)
        resultado.append(ObjetoGeometrico(bbox=bbox_final, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.VISUAL,
                                          proveniencia=Proveniencia.OCR, glifos_absorvidos=len(pendentes), falhas=[falha]))
        pendentes = []
    for r in pendentes:
        cobrem = [b for b in blocos if rec._sobrepoe(r.objeto.bbox, b.bbox)]
        descartado = any(id(b) in ignorados for b in cobrem)
        falha = FalhaRegistrada(tipo=TipoFalha.VAZIO, tentativas=None, pagina=n, bbox=r.objeto.bbox,
                                mensagem="sob Table descartado" if descartado else rec._mensagem_de_vazio(r.objeto.bbox, blocos))
        falhas.append(falha)
        resultado.append(ObjetoGeometrico(bbox=r.objeto.bbox, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=r.objeto.origem,
                                          proveniencia=Proveniencia.OCR, falhas=[falha]))
    return resultado, falhas, substituidas, intactos


@dataclass
class Grade:
    indice: int
    objeto: ObjetoGeometrico
    env: BoundingBox
    com_texto: bool


def reconciliar(n, roteados, ocr, v):
    absorvidos = [r for r in roteados if r.roteamento is Roteamento.ABSORVIDO_OCR]
    tabelas = [r for r in roteados if r.roteamento is Roteamento.PARSER_TABELA]
    vlm = [r for r in roteados if r.roteamento is Roteamento.DESCRICAO_VLM]
    sem = [r for r in roteados if r.roteamento is Roteamento.NENHUMA]
    nativos = rec._textos_nativos(roteados)
    rec._escapar_texto_nativo(nativos)
    reparticao = rec._repartir_texto_nativo([r.objeto.estrutura_tabela for r in tabelas], nativos)
    resultado_tabelas, falhas, grades, orfaos = [], [], [], []
    for i, r in enumerate(tabelas):
        e = r.objeto.estrutura_tabela
        if e is None:
            r.objeto.proveniencia = Proveniencia.PARSER_TABELA
            resultado_tabelas.append(r.objeto)
            falhas.extend(r.objeto.falhas)
            continue
        r.objeto.estrutura_tabela = rec._estrutura_preenchida(i, e, reparticao)
        r.objeto.proveniencia = Proveniencia.PARSER_TABELA
        resultado_tabelas.append(r.objeto)
        grades.append(Grade(i, r.objeto, envoltoria(e), any(c.conteudo for c in r.objeto.estrutura_tabela.celulas)))
        if v not in ("A1", "T"):
            orfaos.extend(_orfaos_para_objetos(e.orfaos, ocr.blocos))
    ignorados, candidatos = set(), {}
    info_tables = []
    for k, b in enumerate(ocr.blocos):
        if b.rotulo != "Table" or b.skipped or not b.conteudo:
            continue
        if v not in ("A1", "T"):
            ignorados.add(id(b))
            continue
        corresp = [g for g in grades if corresponde(b.bbox, g.env)]
        if not corresp:
            info_tables.append((k, "sem grade: conteúdo como qualquer bloco"))
            continue
        if any(g.com_texto for g in corresp) or not plano(b.conteudo):
            ignorados.add(id(b))
            info_tables.append((k, "sobre grade com texto nativo: descartado (DAN-0006)"))
            continue
        for g in corresp:
            candidatos.setdefault(id(g.objeto), (g, []))[1].append((k, b))
        info_tables.append((k, f"sobre {len(corresp)} grade(s) sem texto: substitui"))
    grades_do_bloco = {}
    for g, cands in candidatos.values():
        k = max(cands, key=lambda kb: (fracao(g.objeto.bbox, kb[1].bbox), -kb[0]))[0]
        grades_do_bloco.setdefault(k, []).append(g)
    consumidos = reparticao.consumidos
    for x in nativos:
        if id(x) in consumidos:
            x.proveniencia = Proveniencia.NATIVA
    consolidados, f2, substituidas, intactos = consolidar(
        absorvidos, ocr.blocos, n, nativos, consumidos, ocr.falha_da_pagina,
        {i: escape(rec._texto_das_unidades(fora), quote=False) for i, fora in reparticao.remanescentes.items()},
        ignorados, grades_do_bloco, v,
    )
    resultado = [o for o in resultado_tabelas if id(o) not in substituidas] + orfaos + consolidados
    falhas.extend(f2)
    for x in nativos:
        fora = reparticao.remanescentes.pop(id(x), None)
        if fora is not None:
            rec._aplicar_remanescente(x, fora)
    for r in sem:
        if id(r.objeto) in consumidos:
            continue
        resultado.append(rec._finalizar_sem_ferramenta(r.objeto))
    resultado.extend(r.objeto for r in vlm)
    return resultado, falhas, {"substituidas": len(substituidas), "intactos": intactos, "tables": info_tables, "orfaos": len(orfaos)}


def _orfaos_para_objetos(orfaos, blocos):
    """Cópia da função que a frente A1 removeu de `fase2/reconciliacao.py`: todo bloco utilizável que toca
    a região órfã de uma tabela vira um objeto de OCR inteiro."""
    objetos = []
    for orfao in orfaos:
        for bloco in blocos:
            if bloco.skipped or not bloco.conteudo or bloco.rotulo == "Table" or not rec._sobrepoe(bloco.bbox, orfao):
                continue
            objetos.append(ObjetoGeometrico(bbox=bloco.bbox, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.VISUAL,
                                            conteudo=bloco.conteudo, proveniencia=Proveniencia.OCR, rotulo_semantico=bloco.rotulo))
    return objetos


def discordancia_ocr(ordem, blocos):
    ref = {}
    for k, o in enumerate(ordem):
        if o.proveniencia is Proveniencia.OCR and o.conteudo:
            cands = [b for b, bl in enumerate(blocos) if bl.conteudo and bl.conteudo.strip() == o.conteudo.strip()]
            if cands:
                ref[k] = max(cands, key=lambda b: (rec._area_de_sobreposicao(blocos[b].bbox, o.bbox), -abs(blocos[b].bbox.y0 - o.bbox.y0)))
    seq = sorted(ref)
    ruins = sum(1 for a in range(len(seq)) for b in range(a + 1, len(seq)) if ref[seq[a]] > ref[seq[b]])
    return ruins, len(seq) * (len(seq) - 1) // 2


# --- entradas: OCR uma vez por página ---------------------------------------------------------
sem_servidor_local()
CACHE.mkdir(parents=True, exist_ok=True)
ocr_cache = CACHE / "a1_ocr_paginas.pkl"
if ocr_cache.exists():
    ocrs = pickle.loads(ocr_cache.read_bytes())
else:
    ocrs = {}
    for nome in ("do", "manual", "cinco"):
        coleta = carregar_coleta(nome)
        doc = fitz.open(PDFS[nome])
        for i, pagina in enumerate(doc):
            pm = pagina.get_pixmap(dpi=DPI_OCR)
            ocrs[(nome, i)] = ocr_pagina(Image.frombytes("RGB", (pm.width, pm.height), pm.samples), i, PreditorGravado(coleta[str(i)]), dpi=DPI_OCR)
        doc.close()
    ocr_cache.write_bytes(pickle.dumps(ocrs))

import os, dataclasses
if os.environ.get('CORRIGIR_VIES'):
    # diagnóstico: inverte a reta medida no manual (borda de cima 0,0132·y − 8,86; de baixo 0,0132·y − 6,00)
    from pdf_extractor.fase2.ocr import ResultadoOCRPagina
    def _corrige(b):
        bb = b.bbox
        return dataclasses.replace(b, bbox=BoundingBox(bb.x0, (bb.y0 + 8.86) / 1.0132, bb.x1, (bb.y1 + 6.00) / 1.0132))
    ocrs = {k: ResultadoOCRPagina(blocos=tuple(_corrige(b) for b in r.blocos), falha_da_pagina=r.falha_da_pagina) for k, r in ocrs.items()}
    print('CAIXAS DO OCR CORRIGIDAS PELA RETA (diagnóstico)')

resumo = {}
saidas = {}
for v in ("P", "R", "A1", "T"):
    for nome in ("do", "manual", "cinco"):
        paginas = pickle.loads((CACHE / f"fase1_producao_{nome}_linhas.pkl").read_bytes())
        doc = fitz.open(PDFS[nome])
        tot = Counter()
        for i, (objetos, pagina) in enumerate(zip(paginas, doc)):
            roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
            for r in roteados:
                if r.roteamento is Roteamento.PARSER_TABELA:
                    reconstruir_ou_registrar_falha(r, i)
            ocr = ocrs[(nome, i)]
            if v == "P":
                finais, falhas = rec.reconciliar_pagina(i, roteados, ocr)
                info = {}
            else:
                finais, falhas, info = reconciliar(i, roteados, ocr, v)
            saidas[(v, nome, i)] = (finais, info)
            tot["objetos"] += len(finais)
            tot["vazio"] += sum(1 for f in falhas if f.tipo is TipoFalha.VAZIO)
            tot["vazio_table"] += sum(1 for f in falhas if f.tipo is TipoFalha.VAZIO and "Table" in f.mensagem)
            tot["ocr_table"] += sum(1 for o in finais if o.proveniencia is Proveniencia.OCR and o.conteudo and "<table" in o.conteudo)
            tot["grades"] += sum(1 for o in finais if o.estrutura_tabela is not None)
            tot["palavras_ocr"] += sum(len(plano(o.conteudo).split()) for o in finais if o.proveniencia is Proveniencia.OCR)
            tot["palavras_celula"] += sum(len(plano(c.conteudo).split()) for o in finais if o.estrutura_tabela for c in o.estrutura_tabela.celulas)
            tot["orfaos"] += info.get("orfaos", 0)
            tot["substituidas"] += info.get("substituidas", 0)
            tot["intactos"] += info.get("intactos", 0)
            tot["bbox_do_bloco"] += sum(1 for o in finais if o.proveniencia is Proveniencia.OCR and o.conteudo and o.glifos_absorvidos == 0 and o.origem is Origem.VISUAL)
            if nome == "do":
                imagens = [o for o in finais if o.tipo_preliminar is TipoObjeto.IMAGEM]
                pag = [o for o in finais if o.tipo_preliminar is not TipoObjeto.IMAGEM] + list(_consolidar_imagens_adjacentes(imagens))
                t0 = time.perf_counter()
                ordem = ordenar_pagina(pag)
                ruins, pares = discordancia_ocr(ordem, ocr.blocos)
                tot[f"ordem_p{i + 1}"] = f"{ruins}/{pares} ({time.perf_counter() - t0:.1f} s)"
        doc.close()
        resumo[(v, nome)] = tot
        print(v, nome, dict(tot), flush=True)

print("\n=== Table por variante A1 ===")
for (v, nome, i), (finais, info) in saidas.items():
    if v == "T" and info.get("tables"):
        for k, d in info["tables"]:
            print(f"  {nome} p.{i + 1} bloco {k}: {d}")

print("\n=== DO p.2 e p.3 na variante A1: objetos de OCR com <table> ===")
for i in (1, 2):
    finais, _ = saidas[("T", "do", i)]
    for o in finais:
        if o.proveniencia is Proveniencia.OCR and o.conteudo and "<table" in o.conteudo:
            md = html_para_markdown(o.conteudo)
            print(f"\n--- p.{i + 1} bbox ({o.bbox.x0:.0f},{o.bbox.y0:.0f},{o.bbox.x1:.0f},{o.bbox.y1:.0f}) glifos={o.glifos_absorvidos} origem={o.origem.name}; Markdown {len(md)} car., {md.count(chr(10)) + 1} linhas")
            print("\n".join(md.splitlines()[:14]))

print("\n=== manual p.47 na P × A1: objetos de OCR ===")
for v in ("P", "T"):
    finais, _ = saidas[(v, "manual", 46)]
    print(v, [(o.rotulo_semantico, plano(o.conteudo)[:50]) for o in finais if o.proveniencia is Proveniencia.OCR and o.conteudo])

print("\n=== manual p.41 topo na P × A1 ===")
for v in ("P", "T"):
    finais, _ = saidas[(v, "manual", 40)]
    print(v, [(o.rotulo_semantico, getattr(o.proveniencia, 'name', None), plano(o.conteudo)[:50], o.glifos_absorvidos, [f.tipo.name for f in o.falhas])
              for o in finais if o.bbox.y1 < 125])

print("\n=== DO p.2 na P × R × A1: objetos de OCR, bbox e palavras ===")
for v in ("P", "A1", "T"):
    finais, _ = saidas[(v, "do", 1)]
    print(v)
    for o in finais:
        if o.proveniencia is Proveniencia.OCR:
            print(f"   {o.rotulo_semantico!s:<14} ({o.bbox.x0:4.0f},{o.bbox.y0:4.0f},{o.bbox.x1:4.0f},{o.bbox.y1:4.0f}) glifos={o.glifos_absorvidos:3d} "
                  f"{len(plano(o.conteudo).split()):4d} palavras {'FALHA ' + o.falhas[0].tipo.name if o.falhas else ''} {plano(o.conteudo)[:40]}")

print("\n=== DO p.3: pares fora da ordem do OCR que envolvem as tabelas novas (variante T) ===")
finais, _ = saidas[("T", "do", 2)]
blocos = ocrs[("do", 2)].blocos
imagens = [o for o in finais if o.tipo_preliminar is TipoObjeto.IMAGEM]
pag = [o for o in finais if o.tipo_preliminar is not TipoObjeto.IMAGEM] + list(_consolidar_imagens_adjacentes(imagens))
ordem = ordenar_pagina(pag)
ref = {}
for k, o in enumerate(ordem):
    if o.proveniencia is Proveniencia.OCR and o.conteudo:
        cands = [b for b, bl in enumerate(blocos) if bl.conteudo and bl.conteudo.strip() == o.conteudo.strip()]
        if cands:
            ref[k] = max(cands, key=lambda b: (rec._area_de_sobreposicao(blocos[b].bbox, o.bbox), -abs(blocos[b].bbox.y0 - o.bbox.y0)))
seq = sorted(ref)
ruins = [(seq[a], seq[b]) for a in range(len(seq)) for b in range(a + 1, len(seq)) if ref[seq[a]] > ref[seq[b]]]
com_table = [(a, b) for a, b in ruins if ordem[a].rotulo_semantico == "Table" or ordem[b].rotulo_semantico == "Table"]
print(len(ruins), "pares fora da ordem;", len(com_table), "envolvem uma tabela nova")
for a, b in com_table[:12]:
    print(f"   [{ordem[a].rotulo_semantico} bloco {ref[a]} ({ordem[a].bbox.x0:.0f},{ordem[a].bbox.y0:.0f}) {plano(ordem[a].conteudo)[:30]}] antes de "
          f"[{ordem[b].rotulo_semantico} bloco {ref[b]} ({ordem[b].bbox.x0:.0f},{ordem[b].bbox.y0:.0f}) {plano(ordem[b].conteudo)[:30]}]")


print("\n=== reivindicação: objetos que mudam de bloco entre 'primeiro na ordem do OCR' e 'maior fração' ===")
for nome in ("do", "manual", "cinco"):
    paginas = pickle.loads((CACHE / f"fase1_producao_{nome}_linhas.pkl").read_bytes())
    doc = fitz.open(PDFS[nome])
    mudam = Counter()
    for i, (objetos, pagina) in enumerate(zip(paginas, doc)):
        roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
        uteis = [(k, b) for k, b in enumerate(ocrs[(nome, i)].blocos) if not b.skipped and b.conteudo and b.rotulo != "Table"]
        for r in roteados:
            if r.roteamento is Roteamento.ABSORVIDO_OCR:
                a, b = escolher(r.objeto.bbox, uteis, False), escolher(r.objeto.bbox, uteis, True)
                if a != b:
                    mudam[i + 1] += 1
    doc.close()
    print(f"   {nome}: {sum(mudam.values())} objetos; por página {dict(mudam)}")

print("\n=== margem do critério de correspondência Table × grade ===")
for nome in ("do", "manual"):
    paginas = pickle.loads((CACHE / f"fase1_producao_{nome}_linhas.pkl").read_bytes())
    doc = fitz.open(PDFS[nome])
    for i, (objetos, pagina) in enumerate(zip(paginas, doc)):
        tables = [b for b in ocrs[(nome, i)].blocos if b.rotulo == "Table" and not b.skipped and b.conteudo]
        if not tables:
            continue
        roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
        envs = []
        for r in roteados:
            if r.roteamento is Roteamento.PARSER_TABELA:
                reconstruir_ou_registrar_falha(r, i)
                if r.objeto.estrutura_tabela is not None:
                    envs.append(envoltoria(r.objeto.estrutura_tabela))
        for b in tables:
            cx, cy = rec._centro(b.bbox)
            linhas = []
            for env in envs:
                ex, ey = rec._centro(env)
                m1 = min(cx - env.x0, env.x1 - cx, cy - env.y0, env.y1 - cy)
                m2 = min(ex - b.bbox.x0, b.bbox.x1 - ex, ey - b.bbox.y0, b.bbox.y1 - ey)
                if m1 > -60 or m2 > -60:
                    linhas.append(f"centro do bloco na envoltória {m1:+.1f} pt; centro da envoltória no bloco {m2:+.1f} pt")
            print(f"   {nome} p.{i + 1} Table ({b.bbox.x0:.0f},{b.bbox.y0:.0f},{b.bbox.x1:.0f},{b.bbox.y1:.0f}): " + (" | ".join(linhas) or "nenhuma grade perto"))
    doc.close()

if os.environ.get("DESPEJAR_MD"):
    import json as _json
    despejo = []
    for i in (1, 2):
        finais, _ = saidas[("T", "do", i)]
        for o in finais:
            if o.proveniencia is Proveniencia.OCR and o.conteudo and "<table" in o.conteudo:
                despejo.append({"pagina": i + 1, "bbox": [o.bbox.x0, o.bbox.y0, o.bbox.x1, o.bbox.y1], "html": o.conteudo, "markdown": html_para_markdown(o.conteudo)})
    (CACHE / "a1_tabelas_do.json").write_text(_json.dumps(despejo, ensure_ascii=False, indent=1), encoding="utf-8")
    print("despejo", len(despejo))
