"""Validação do item 6 da Fase 3 (continuidade de tabela entre páginas) contra o manual real e o sintético.

Artefato de inspeção, não código de produção (mesma categoria de
`validar_ordem_leitura.py`). Uso:

    uv run scripts/validar_continuidade_tabela.py [caminho.pdf ...]
    uv run scripts/validar_continuidade_tabela.py --ocr-real

Sem argumentos, roda o sintético de tabela continuada (gerado se não existir,
`tests/fixtures/gerar_pdf_tabela_continuada.py`) e o manual de 48 páginas.
Pipeline sem modelo algum: Fase 1 só com a introspecção nativa (sem o
detector do Surya — tabela e texto nativo não dependem dele; as imagens
ficam com `contem_texto=False`), classificação e reconstrução de tabela da
Fase 2, reconciliação com um resultado de OCR vazio (as células recebem o
texto nativo, como em produção), cabeçalho/rodapé repetido e ordem de
leitura da Fase 3, e então `detectar_continuidade_tabelas`.

Imprime, por par de páginas consecutivas com tabela nas duas, a decisão e o
motivo (reproduzindo as verificações do módulo, na mesma ordem); para cada
ligação, as linhas de cabeçalho repetidas; para o sintético, esperado ×
obtido. Páginas impressas a partir de 1, índices a partir de 0. Os números
em docs/validacao/fase3-item6-continuidade-tabela-real.md saíram daqui.

`--ocr-real` roda só o manual, com a Fase 1 de produção (`mapear_geometria`,
com o detector do Surya) e o OCR real de cada página, gravado por
`scripts/coletar_ocr_real.py manual` na máquina canônica e traduzido por
`ocr_pagina` como em produção — os rótulos `PageHeader`/`PageFooter`, a
sobra do OCR e os glifos absorvidos passam a existir, e com eles o que o
módulo exclui ou não da verificação 1 (pendência do item 6, 2026-10-27).
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

import fitz  # noqa: E402

from pdf_extractor.fase1.fusao import fundir_nativo_e_visual  # noqa: E402
from pdf_extractor.fase1.introspeccao_nativa import introspectar_pagina_nativa  # noqa: E402
from pdf_extractor.fase2.classificacao import Roteamento, classificar_pagina  # noqa: E402
from pdf_extractor.fase2.ocr import ResultadoOCRPagina  # noqa: E402
from pdf_extractor.fase2.reconciliacao import reconciliar_pagina  # noqa: E402
from pdf_extractor.fase2.orquestrador import reconstruir_ou_registrar_falha  # noqa: E402
from pdf_extractor.fase3.cabecalho_rodape import detectar_cabecalhos_rodapes  # noqa: E402
from pdf_extractor.fase3.continuidade_tabela import (  # noqa: E402
    _bloqueia,
    _ha_bloqueio_abaixo,
    _ha_bloqueio_acima,
    _linhas,
    _linhas_de_cabecalho_repetidas,
    _mesma_estrutura,
    _tabelas,
    detectar_continuidade_tabelas,
    envoltoria_da_grade,
    larguras_de_coluna,
)
from pdf_extractor.fase3.geometria import PISO_RUIDO_EXTRACAO, sobrepoe_na_horizontal  # noqa: E402
from pdf_extractor.fase3.ordem_leitura import ordenar_pagina  # noqa: E402
from pdf_extractor.modelos import BoundingBox, ObjetoGeometrico  # noqa: E402
from tests.fixtures.gerar_pdf_tabela_continuada import (  # noqa: E402
    CAMINHO_SAIDA_PADRAO,
    LIGACOES_ESPERADAS,
    LIMITACOES_CONHECIDAS,
    gerar_pdf_tabela_continuada,
)

MANUAL = RAIZ / "docs" / "Testes_PDF" / "Manual CGM - Gestão e Fisc de Contratos 2023.pdf"
_TAG = re.compile(r"<[^>]+>")


def _texto(conteudo: str | None, n: int = 32) -> str:
    if not conteudo:
        return "-"
    limpo = " ".join(_TAG.sub(" ", conteudo).split())
    return limpo if len(limpo) <= n else limpo[: n - 1] + "…"


def fase2_sem_ocr(doc: fitz.Document) -> list[list[ObjetoGeometrico]]:
    paginas = []
    for numero, pagina in enumerate(doc):
        objetos = fundir_nativo_e_visual(introspectar_pagina_nativa(pagina), [])
        caixas = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
        roteados = classificar_pagina(objetos, caixas)
        for roteado in roteados:
            if roteado.roteamento is Roteamento.PARSER_TABELA:
                reconstruir_ou_registrar_falha(roteado, numero)
        finais, _ = reconciliar_pagina(numero, roteados, ResultadoOCRPagina(()))
        paginas.append(finais)
    return paginas


def fase2_com_ocr_real(caminho: Path, doc: fitz.Document) -> list[list[ObjetoGeometrico]]:
    from coletar_ocr_real import PreditorGravado, carregar_coleta, sem_servidor_local

    sem_servidor_local()
    from PIL import Image

    from pdf_extractor.fase1.orquestrador import mapear_geometria
    from pdf_extractor.fase2.ocr import DPI_OCR, ocr_pagina

    coleta = carregar_coleta("manual")
    faltando = [n for n in range(doc.page_count) if str(n) not in coleta]
    if faltando:
        raise SystemExit(f"OCR do manual não gravado para os índices {faltando}: rode scripts/coletar_ocr_real.py manual")
    paginas = []
    for numero, objetos in enumerate(mapear_geometria(caminho)):
        pagina = doc[numero]
        caixas = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
        roteados = classificar_pagina(objetos, caixas)
        for roteado in roteados:
            if roteado.roteamento is Roteamento.PARSER_TABELA:
                reconstruir_ou_registrar_falha(roteado, numero)
        pixmap = pagina.get_pixmap(dpi=DPI_OCR)
        imagem = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        resultado = ocr_pagina(imagem, numero, PreditorGravado(coleta[str(numero)]), dpi=DPI_OCR)
        finais, _ = reconciliar_pagina(numero, roteados, resultado)
        paginas.append(finais)
    return paginas


def _entre(pagina: list[ObjetoGeometrico], tabela: ObjetoGeometrico, abaixo: bool) -> list[str]:
    """Os objetos que bloqueiam, como o módulo os vê: centro vertical fora da
    envoltória exata da grade, na mesma faixa horizontal."""
    caixa = envoltoria_da_grade(tabela)
    bloqueadores = []
    for o in pagina:
        centro = (o.bbox.y0 + o.bbox.y1) / 2
        fora = (centro >= caixa.y1 - PISO_RUIDO_EXTRACAO) if abaixo else (centro <= caixa.y0 + PISO_RUIDO_EXTRACAO)
        if _bloqueia(o) and sobrepoe_na_horizontal(o.bbox, caixa) and fora:
            rotulo = f"{o.rotulo_semantico}: " if o.rotulo_semantico else ""
            bloqueadores.append(rotulo + ("[falha]" if o.falhas else _texto(o.conteudo)))
    return bloqueadores


def explicar(ordenadas: list[list[ObjetoGeometrico]]) -> dict[tuple[int, int], int | None]:
    """Repete as verificações do módulo, par a par, imprimindo o motivo."""
    obtido: dict[tuple[int, int], int | None] = {}
    for n in range(len(ordenadas) - 1):
        tabelas, seguintes = _tabelas(ordenadas[n]), _tabelas(ordenadas[n + 1])
        if not tabelas or not seguintes:
            continue
        anterior, continuacao = tabelas[-1], seguintes[0]
        ea, ec = anterior.estrutura_tabela, continuacao.estrutura_tabela
        rotulo = f"  p{n + 1}→p{n + 2} (índices {n},{n + 1}): {ea.n_linhas}x{ea.n_colunas} → {ec.n_linhas}x{ec.n_colunas}:"
        obtido[(n, n + 1)] = None
        if _ha_bloqueio_abaixo(ordenadas[n], anterior):
            print(f"{rotulo} não liga — texto ou falha abaixo da anterior: {_entre(ordenadas[n], anterior, True)}")
        elif _ha_bloqueio_acima(ordenadas[n + 1], continuacao):
            print(f"{rotulo} não liga — texto ou falha acima da continuação: {_entre(ordenadas[n + 1], continuacao, False)}")
        elif not _mesma_estrutura(ea, ec):
            print(
                f"{rotulo} não liga — estrutura: larguras {[round(x, 1) for x in larguras_de_coluna(ea)]}"
                f" vs {[round(x, 1) for x in larguras_de_coluna(ec)]}"
            )
        else:
            repetidas = _linhas_de_cabecalho_repetidas(ea, ec)
            if repetidas is None:
                print(f"{rotulo} não liga — cópia (todas as linhas repetem o começo da anterior)")
            else:
                obtido[(n, n + 1)] = repetidas
                print(f"{rotulo} LIGA, {repetidas} linha(s) de cabeçalho repetida(s)")
                for indice, linha in enumerate(_linhas(ec)[:repetidas]):
                    print(f"      linha {indice}: {[' '.join(tokens) for *_, tokens in linha]}")
    return obtido


def validar(caminho: Path, ocr_real: bool = False) -> dict[tuple[int, int], int | None]:
    inicio = time.perf_counter()
    doc = fitz.open(caminho)
    paginas = fase2_com_ocr_real(caminho, doc) if ocr_real else fase2_sem_ocr(doc)
    blocos, corpo = detectar_cabecalhos_rodapes(paginas)
    ordenadas = [ordenar_pagina(pagina) for pagina in corpo]
    ligacoes = detectar_continuidade_tabelas(ordenadas)
    ligacoes_com_blocos = detectar_continuidade_tabelas(ordenadas, blocos)
    com_tabela = sum(1 for pagina in ordenadas if _tabelas(pagina))
    print(
        f"\n===== {caminho.name}: {doc.page_count} páginas, {com_tabela} com tabela, "
        f"{len(blocos)} bloco(s) repetido(s) {[_texto(b.representante.conteudo, 20) for b in blocos]}, "
        f"{len(ligacoes)} ligação(ões), {time.perf_counter() - inicio:.1f} s"
    )
    obtido = explicar(ordenadas)
    pares_modulo = {
        (n, n + 1): c.linhas_cabecalho_repetidas
        for c in ligacoes
        for n in range(len(ordenadas))
        if any(o is c.anterior for o in ordenadas[n])
    }
    assert {k: v for k, v in obtido.items() if v is not None} == pares_modulo, "explicação diverge do módulo"
    pares_com_blocos = {
        (n, n + 1): c.linhas_cabecalho_repetidas
        for c in ligacoes_com_blocos
        for n in range(len(ordenadas))
        if any(o is c.anterior for o in ordenadas[n])
    }
    mudancas = {par for par in set(pares_modulo) | set(pares_com_blocos) if pares_modulo.get(par) != pares_com_blocos.get(par)}
    if mudancas:
        print("  com os blocos repetidos do item 3 devolvidos à verificação 1 (sem OCR, sem rótulo de margem):")
        for par in sorted(mudancas):
            print(f"    índices {par}: {pares_modulo.get(par)} → {pares_com_blocos.get(par)}")
    else:
        print("  com os blocos repetidos do item 3 devolvidos à verificação 1: mesmo resultado")
    doc.close()
    return obtido


def main(argv: list[str]) -> None:
    if argv == ["--ocr-real"]:
        validar(MANUAL, ocr_real=True)
        return
    caminhos = [Path(a) for a in argv] or [CAMINHO_SAIDA_PADRAO, MANUAL]
    for caminho in caminhos:
        if caminho == CAMINHO_SAIDA_PADRAO and not caminho.exists():
            gerar_pdf_tabela_continuada(caminho)
        obtido = validar(caminho)
        if caminho == CAMINHO_SAIDA_PADRAO:
            print("\n  esperado × obtido (None = sem ligação):")
            contagem = {"OK": 0, "limitação conhecida": 0, "<<< DIFERENTE": 0}
            for par, resultado in sorted(obtido.items()):
                esperado = LIGACOES_ESPERADAS.get(par)
                if resultado == esperado:
                    veredito = "OK"
                elif LIMITACOES_CONHECIDAS.get(par, "ausente") == resultado:
                    veredito = "limitação conhecida"
                else:
                    veredito = "<<< DIFERENTE"
                contagem[veredito] += 1
                print(f"    índices {par}: esperado {esperado}, obtido {resultado} — {veredito}")
            print(
                f"  {contagem['OK']}/{len(obtido)} pares como esperado, "
                f"{contagem['limitação conhecida']} limitação(ões) conhecida(s), {contagem['<<< DIFERENTE']} diferente(s)"
            )


if __name__ == "__main__":
    main(sys.argv[1:])
