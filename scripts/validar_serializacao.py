"""Validação dos itens 7 a 10 da Fase 3 (serialização de texto/heading, marca de proveniência, tabela, imagem e falha).

Artefato de inspeção, não código de produção (mesma categoria de
`validar_continuidade_tabela.py`). Uso:

    uv run scripts/validar_serializacao.py

Seis partes, da mais real para a mais sintética, todas sem modelo nesta
máquina (a máquina canônica está fora de alcance desde 2026-10-21). A
quarta (item 8) imprime o Markdown das tabelas reais do manual — p.40, a
cadeia p.43→44 e p.47 — e dos casos 1, 3 e 11 do sintético, mais a
contagem pipe × HTML do corpus; nas partes 2 e 3 as tabelas também saem
serializadas, com a ligação do item 6 quando existe. A quinta (item 9)
reconstitui a página 1 do PDF de 5 páginas inteira — os blocos de OCR
reais da Parte 1 mais as duas imagens com a descrição real do VLM — em
ordem de leitura, com nota de página e marcas de descrição. A sexta (item
10) serializa as cinco falhas reais da página 2 do mesmo PDF e uma imagem
com servidor indisponível, e mostra a variante com contagem para o
orquestrador. As três primeiras:

1. **Página 100% OCR.** Os blocos de texto que o OCR de página inteira
   devolveu para a página 1 do PDF de 5 páginas (texto todo em glifo
   vetorial), como registrados em `docs/validacao/fase2-ocr-pagina-inteira.md`
   — HTML real do Surya, com heading, checklist e negrito. O cabeçalho
   `PageHeader`, idêntico nas 5 páginas (validação do item 7 da Fase 2),
   entra como bloco repetido do item 3; o resto é o corpo da página.
2. **Página mista.** Páginas 4 e 5 do manual: texto nativo lido agora do PDF
   (introspecção nativa, pipeline sem modelo), com o rótulo semântico e o
   heading que o OCR real transferiu a cada objeto na validação da
   reabertura do item 5 da Fase 2 (`docs/validacao/fase2-item5-reabertura-manual-real.md`,
   2026-10-08), reaplicados por bbox; o cabeçalho de página é o objeto de
   OCR registrado lá (imagem com texto absorvida pelo bloco `PageHeader`).
   Itens 3 e 5 da Fase 3 rodam de verdade; o item 3 não agrupa os dois
   cabeçalhos (bboxes diferentes, como a docstring do item 6 já antecipa),
   então eles ficam no corpo e mostram a marca por bloco.
3. **Sintético de tabela continuada**, pipeline sem modelo: os blocos
   repetidos que o item 3 encontra (rodapé "Página 18"/"Página 19" do caso
   9, contador de página) passam por `serializar_bloco_repetido`.

Em cada página, todo nó de leitura sai pelo serializador do seu tipo —
falha, tabela, imagem descrita, texto; o que nenhum aceita (imagem sem
descrição e sem falha, só no pipeline sem modelo) é anunciado como pendente,
sem inventar nada. Páginas impressas a partir de 1, índices a partir de 0.
"""

from __future__ import annotations

import sys
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

import fitz  # noqa: E402

from pdf_extractor.fase3.cabecalho_rodape import detectar_cabecalhos_rodapes  # noqa: E402
from pdf_extractor.fase3.continuidade_tabela import detectar_continuidade_tabelas  # noqa: E402
from pdf_extractor.fase3.modelos import BlocoRepetido, ContinuidadeTabela  # noqa: E402
from pdf_extractor.fase3.ordem_leitura import ordenar_pagina  # noqa: E402
from pdf_extractor.fase3.serializacao import (  # noqa: E402
    _linhas_html,
    contexto_da_pagina,
    e_continuacao,
    e_imagem_serializavel,
    e_texto_serializavel,
    marcador_de_falha,
    nota_de_pagina_ocr,
    serializar_bloco_repetido,
    serializar_falha,
    serializar_imagem,
    serializar_tabela,
    serializar_texto,
)
from pdf_extractor.modelos import (  # noqa: E402
    BoundingBox,
    FalhaRegistrada,
    ObjetoGeometrico,
    Origem,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)
from scripts.validar_continuidade_tabela import fase2_sem_ocr  # noqa: E402
from tests.fixtures.gerar_pdf_tabela_continuada import (  # noqa: E402
    CAMINHO_SAIDA_PADRAO,
    gerar_pdf_tabela_continuada,
)

MANUAL = RAIZ / "docs" / "Testes_PDF" / "Manual CGM - Gestão e Fisc de Contratos 2023.pdf"

# --- Parte 1: OCR real da página 1 do PDF de 5 páginas (px @ 300 DPI → pt) ----

CABECALHO_OCR = "<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>"
BLOCOS_OCR_PAGINA_1: list[tuple[str, tuple[int, int, int, int], str]] = [
    ("PageHeader", (1058, 125, 1448, 211), CABECALHO_OCR),
    ("SectionHeader", (428, 238, 2083, 300), "<h2>2. CONCEITOS E OBJETIVOS DA GESTÃO E FISCALIZAÇÃO DE CONTRATOS</h2>"),
    (
        "Text",
        (428, 337, 1453, 733),
        "<p>A Gestão e a Fiscalização de contratos são atividades complementares e têm como objetivo zelar "
        "pelo emprego adequado dos recursos públicos e têm definições e atribuições distintas, não sendo "
        "adequada a acumulação dessas atividades por um único responsável.</p>",
    ),
    ("Text", (428, 828, 2175, 950), "<p>Os principais objetivos do acompanhamento e da fiscalização de contratos são:</p>"),
    (
        "ListGroup",
        (436, 990, 2175, 1610),
        '<ul style="list-style-type: none;"><li><input checked="" type="checkbox"/> Assegurar que os recursos '
        "públicos serão aplicados em conformidade com o interesse público;</li><li><input checked=\"\" "
        'type="checkbox"/> Assegurar que o objeto contratado será entregue na quantidade, qualidade, na forma e '
        'tempo devidos;</li><li><input checked="" type="checkbox"/> Assegurar que os contratos administrativos '
        'sejam fielmente executados pelas partes, buscando a finalidade pública; e</li><li><input checked="" '
        'type="checkbox"/> Aferir o cumprimento das obrigações acessórias pelo contratado em conformidade com a '
        "legislação vigente.</li></ul>",
    ),
    (
        "Text",
        (428, 1713, 2168, 1838),
        "<p>A INSTRUÇÃO NORMATIVA Nº 05/2017 editada pelo Governo Federal traz a seguinte definição:</p>",
    ),
    ("SectionHeader", (1311, 1845, 1930, 1901), "<h3>Instrução Normativa 05/2017</h3>"),
    (
        "Text",
        (1007, 1937, 2244, 2419),
        "<p>art. 39. As atividades de gestão e fiscalização da execução contratual são o conjunto de ações que "
        "tem por objetivo <b>aferir o cumprimento dos resultados previstos pela Administração</b> para os "
        "serviços contratados, <b>verificar a regularidade</b> das obrigações previdenciárias, fiscais e "
        "trabalhistas [...] com vista a <b>assegurar o cumprimento das cláusulas</b> avençadas e a solução de "
        "problemas relativos ao objeto.</p>",
    ),
    (
        "Text",
        (428, 2468, 2175, 2729),
        "<p>Verifica-se, portanto, que a Administração Pública tem o papel de exercer a fiscalização de seus "
        "contratos como atividade de controle, buscando acompanhar o cumprimento das cláusulas acordadas e "
        "também verificando os resultados alcançados face ao que era esperado.</p>",
    ),
    (
        "Text",
        (428, 2762, 2175, 2954),
        "<p>O desempenho das atividades de Gestão e Fiscalização, além dos aspectos legais, deve levar em "
        "consideração as dimensões de economicidade, eficiência, eficácia e efetividade.</p>",
    ),
]
# Os dois blocos `Picture` (pulados pelo OCR) são as duas imagens descritas pelo VLM na
# validação completa do mesmo PDF (docs/validacao/fase2-pipeline-completo-5paginas.md,
# VLM na máquina canônica; bboxes em pt e fragmentos consolidados conforme
# docs/validacao/fase2-item7-orquestrador-cinco-paginas-real.md) — Parte 5.
IMAGENS_VLM_PAGINA_1: list[tuple[tuple[int, int, int, int], int, str]] = [
    (
        (355, 84, 602, 196),
        10,
        "<p>A imagem mostra duas mãos segurando peças de um quebra-cabeça, simbolizando conexão ou integração, "
        "sem texto ou elementos gráficos adicionais.</p>",
    ),
    (
        (99, 453, 211, 584),
        0,
        "<p>A imagem mostra um logotipo estilizado com aspas grandes em azul escuro e o texto “O que diz a... "
        "Legislação” em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há "
        "texto legível, na verdade o texto está presente e claramente visível.</p>",
    ),
]

# --- Parte 2: rótulos/headings que o OCR real deu às páginas 4 e 5 do manual ----

ROTULOS_MANUAL: dict[int, list[tuple[str, int | None, tuple[int, int, int, int]]]] = {
    3: [
        ("SectionHeader", 2, (106, 56, 209, 68)),
        ("Text", None, (106, 80, 522, 172)),
        ("Text", None, (106, 184, 522, 228)),
        ("Text", None, (106, 240, 522, 300)),
        ("Text", None, (106, 313, 522, 405)),
        ("Footnote", None, (106, 689, 352, 724)),
    ],
    4: [
        ("SectionHeader", 2, (106, 56, 501, 68)),
        ("Text", None, (106, 80, 349, 172)),
        ("Text", None, (106, 184, 522, 227)),
        ("ListGroup", None, (139, 239, 522, 267)),
        ("ListGroup", None, (139, 279, 522, 307)),
        ("ListGroup", None, (139, 319, 522, 347)),
        ("ListGroup", None, (139, 359, 522, 387)),
        ("Text", None, (106, 399, 520, 442)),
        ("SectionHeader", 3, (318, 447, 461, 457)),
        ("Text", None, (245, 469, 537, 584)),
        ("Text", None, (106, 599, 522, 659)),
        ("Text", None, (106, 671, 522, 715)),
    ],
}
CABECALHO_MANUAL: dict[int, tuple[int, int, int, int]] = {3: (26, 14, 591, 53), 4: (26, 14, 591, 44)}


def _pt(bbox_px: tuple[int, int, int, int], dpi: int = 300) -> BoundingBox:
    return BoundingBox(*(v * 72.0 / dpi for v in bbox_px))


def _texto_ocr(bbox: BoundingBox, rotulo: str, html: str) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=bbox,
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
        conteudo=html,
        proveniencia=Proveniencia.OCR,
        rotulo_semantico=rotulo,
    )


def _descrever(objeto: ObjetoGeometrico) -> str:
    b = objeto.bbox
    return f"{objeto.tipo_preliminar.value} ({b.x0:.0f},{b.y0:.0f},{b.x1:.0f},{b.y1:.0f})"


def serializar_pagina(
    numero: int, corpo: list[ObjetoGeometrico], continuidades: Sequence[ContinuidadeTabela] = ()
) -> None:
    """Itens 5, 7 e 8 numa página do corpo: ordem de leitura, nota se for o
    caso, texto e tabela serializados; o que não é texto nem tabela é
    anunciado como pendente."""
    ordenados = ordenar_pagina(corpo)
    contexto = contexto_da_pagina(numero, ordenados)
    print(f"\n----- página {numero + 1} (índice {numero}): {len(ordenados)} nó(s), toda_ocr={contexto.toda_ocr}\n")
    nota = nota_de_pagina_ocr(contexto)
    if nota:
        print(nota + "\n")
    pendentes: list[str] = []

    def despejar() -> None:
        # Nós consecutivos que não são texto saem numa linha só: sem o VLM, o
        # pipeline sem modelo deixa dezenas de fragmentos de imagem por página.
        if pendentes:
            resumo = ", ".join(f"{quantos}× {tipo}" for tipo, quantos in Counter(pendentes).items())
            print(f"[{len(pendentes)} nó(s) pendente(s) de outros itens: {resumo}]\n")
            pendentes.clear()

    # Mesma ordem de despacho que o item 11 deve seguir: falha primeiro.
    for objeto in ordenados:
        if objeto.falhas:
            despejar()
            print(serializar_falha(objeto) + "\n")
        elif e_texto_serializavel(objeto):
            despejar()
            print(serializar_texto(objeto, contexto) + "\n")
        elif objeto.estrutura_tabela is not None:
            despejar()
            if e_continuacao(objeto, continuidades):
                print("[trecho de continuação de tabela: já emitido junto com o trecho da página anterior]\n")
            else:
                print(serializar_tabela(objeto, continuidades) + "\n")
        elif e_imagem_serializavel(objeto):
            despejar()
            print(serializar_imagem(objeto) + "\n")
        elif objeto.tipo_preliminar is TipoObjeto.IMAGEM:
            pendentes.append(f"imagem, proveniência {objeto.proveniencia} (item 9)")
        else:
            pendentes.append(f"nó sem serializador {_descrever(objeto)}")
    despejar()


def parte_1_pagina_toda_ocr() -> None:
    print("=" * 78)
    print("PARTE 1 — página 100% OCR: PDF de 5 páginas, p.1, HTML real do OCR de página inteira")
    print("=" * 78)
    objetos = [_texto_ocr(_pt(bbox), rotulo, html) for rotulo, bbox, html in BLOCOS_OCR_PAGINA_1]
    cabecalho, corpo = objetos[0], objetos[1:]
    # O cabeçalho é idêntico nas 5 páginas (validação do item 7 da Fase 2):
    # é o que o item 3 agruparia. As outras 4 ocorrências repetem o mesmo HTML.
    bloco = BlocoRepetido(
        tuple([cabecalho] + [_texto_ocr(cabecalho.bbox, "PageHeader", CABECALHO_OCR) for _ in range(4)]),
        (0, 1, 2, 3, 4),
    )
    print("\n----- topo do documento (bloco repetido do item 3)\n")
    print(serializar_bloco_repetido(bloco) + "\n")
    serializar_pagina(0, corpo)


def _reaplicar_rotulos(numero: int, objetos: list[ObjetoGeometrico]) -> list[ObjetoGeometrico]:
    """Dá a cada texto nativo o rótulo e o heading registrados no artefato,
    casando por bbox arredondada (tolerância de 2 pt); avisa o que não casar."""
    registros = list(ROTULOS_MANUAL[numero])
    for objeto in objetos:
        if objeto.tipo_preliminar is not TipoObjeto.TEXTO_CORRIDO or not objeto.conteudo:
            continue
        for registro in registros:
            rotulo, nivel, (x0, y0, x1, y1) = registro
            b = objeto.bbox
            if max(abs(b.x0 - x0), abs(b.y0 - y0), abs(b.x1 - x1), abs(b.y1 - y1)) <= 2.0:
                objeto.rotulo_semantico = rotulo
                if nivel is not None:
                    interno = objeto.conteudo.removeprefix("<p>").removesuffix("</p>")
                    objeto.conteudo = f"<h{nivel}>{interno}</h{nivel}>"
                registros.remove(registro)
                break
    for rotulo, _, bbox in registros:
        print(f"  [aviso] registro {rotulo} {bbox} sem texto nativo correspondente")
    x0, y0, x1, y1 = CABECALHO_MANUAL[numero]
    return objetos + [_texto_ocr(BoundingBox(x0, y0, x1, y1), "PageHeader", CABECALHO_OCR)]


def parte_2_paginas_mistas() -> None:
    print("\n" + "=" * 78)
    print("PARTE 2 — páginas mistas: manual p.4–5, texto nativo do PDF + rótulos/heading/cabeçalho do OCR real")
    print("=" * 78)
    inicio = time.perf_counter()
    doc = fitz.open(MANUAL)
    paginas = fase2_sem_ocr(doc)
    doc.close()
    duas = [_reaplicar_rotulos(numero, paginas[numero]) for numero in (3, 4)]
    blocos, corpo = detectar_cabecalhos_rodapes(duas)
    print(f"\npipeline sem modelo no manual inteiro: {time.perf_counter() - inicio:.1f} s; item 3 nas duas páginas: {len(blocos)} bloco(s) repetido(s)")
    for bloco in blocos:
        print(serializar_bloco_repetido(bloco))
    ordenadas = [ordenar_pagina(objetos) for objetos in corpo]
    continuidades = detectar_continuidade_tabelas(ordenadas)
    for numero, objetos in zip((3, 4), corpo):
        serializar_pagina(numero, objetos, continuidades)
    return paginas


def _corpo_ordenado(paginas: list[list[ObjetoGeometrico]]) -> tuple[list[list[ObjetoGeometrico]], list[ContinuidadeTabela]]:
    """Itens 3, 5 e 6 sobre as páginas da Fase 2."""
    _, corpo = detectar_cabecalhos_rodapes(paginas)
    ordenadas = [ordenar_pagina(objetos) for objetos in corpo]
    return ordenadas, detectar_continuidade_tabelas(ordenadas)


def parte_3_sintetico() -> list[list[ObjetoGeometrico]]:
    print("\n" + "=" * 78)
    print("PARTE 3 — sintético de tabela continuada: blocos repetidos do item 3 serializados")
    print("=" * 78)
    if not CAMINHO_SAIDA_PADRAO.exists():
        gerar_pdf_tabela_continuada(CAMINHO_SAIDA_PADRAO)
    doc = fitz.open(CAMINHO_SAIDA_PADRAO)
    paginas = fase2_sem_ocr(doc)
    doc.close()
    blocos, corpo = detectar_cabecalhos_rodapes(paginas)
    print(f"\n{len(paginas)} páginas, {len(blocos)} bloco(s) repetido(s)\n")
    for bloco in blocos:
        print(f"----- bloco nas páginas (índices) {bloco.paginas}\n")
        print(serializar_bloco_repetido(bloco) + "\n")
    # A primeira página do caso 9 (a do rodapé "Página 18"), como corpo.
    indice = blocos[0].paginas[0] if blocos else 0
    _, continuidades = _corpo_ordenado(paginas)
    serializar_pagina(indice, corpo[indice], continuidades)
    return paginas


def _tabelas_cabeca(ordenadas: list[list[ObjetoGeometrico]], continuidades: list[ContinuidadeTabela]) -> list[tuple[int, ObjetoGeometrico]]:
    return [
        (numero, objeto)
        for numero, pagina in enumerate(ordenadas)
        for objeto in pagina
        if objeto.estrutura_tabela is not None and not e_continuacao(objeto, continuidades)
    ]


def _contar_modos(nome: str, ordenadas: list[list[ObjetoGeometrico]], continuidades: list[ContinuidadeTabela]) -> None:
    cabecas = _tabelas_cabeca(ordenadas, continuidades)
    saidas = [serializar_tabela(objeto, continuidades) for _, objeto in cabecas]
    html = sum(1 for saida in saidas if saida.startswith("<table>"))
    total_trechos = sum(1 for pagina in ordenadas for objeto in pagina if objeto.estrutura_tabela is not None)
    linhas = [len(saida.split("\n")) for saida in saidas]
    print(
        f"{nome}: {total_trechos} trecho(s) de tabela, {len(continuidades)} ligação(ões), "
        f"{len(cabecas)} tabela(s) final(is): {len(saidas) - html} pipe, {html} HTML; "
        f"linhas de Markdown por tabela: mín {min(linhas)}, máx {max(linhas)}"
    )


def _mostrar_tabela(titulo: str, ordenadas: list[list[ObjetoGeometrico]], indice: int, continuidades: list[ContinuidadeTabela]) -> None:
    cabecas = [objeto for numero, objeto in _tabelas_cabeca(ordenadas, continuidades) if numero == indice]
    print(f"\n----- {titulo} (página {indice + 1}, índice {indice}): {len(cabecas)} tabela(s) cabeça\n")
    for objeto in cabecas:
        ligacoes = [c for c in continuidades if c.anterior is objeto]
        for ligacao in ligacoes:
            estrutura = ligacao.continuacao.estrutura_tabela
            print(
                f"ligação com a página seguinte: {ligacao.linhas_cabecalho_repetidas} linha(s) de cabeçalho "
                f"descartada(s) da continuação {estrutura.n_linhas}x{estrutura.n_colunas}:"
            )
            for linha in _linhas_html(estrutura)[: ligacao.linhas_cabecalho_repetidas]:
                print("    " + linha)
            print()
        print(serializar_tabela(objeto, continuidades) + "\n")


def parte_4_tabelas(manual: list[list[ObjetoGeometrico]], sintetico: list[list[ObjetoGeometrico]]) -> None:
    print("\n" + "=" * 78)
    print("PARTE 4 — item 8: tabelas reais do manual e do sintético, com a ligação do item 6")
    print("=" * 78 + "\n")
    ordenadas_manual, continuidades_manual = _corpo_ordenado(manual)
    ordenadas_sintetico, continuidades_sintetico = _corpo_ordenado(sintetico)
    _contar_modos("manual", ordenadas_manual, continuidades_manual)
    _contar_modos("sintético", ordenadas_sintetico, continuidades_sintetico)
    _mostrar_tabela("manual, Anexo D (mapa de ocorrências)", ordenadas_manual, 39, continuidades_manual)
    _mostrar_tabela("manual, checklist G1 cortado entre as páginas 43 e 44", ordenadas_manual, 42, continuidades_manual)
    _mostrar_tabela("manual, cronograma em paisagem", ordenadas_manual, 46, continuidades_manual)
    _mostrar_tabela("sintético, caso 1 (título mesclado, cabeçalho repetido)", ordenadas_sintetico, 0, continuidades_sintetico)
    _mostrar_tabela("sintético, caso 3 (cadeia de três páginas, sem mescla)", ordenadas_sintetico, 4, continuidades_sintetico)
    _mostrar_tabela("sintético, caso 11 (formulário em branco cortado)", ordenadas_sintetico, 21, continuidades_sintetico)


def parte_5_imagens() -> None:
    print("\n" + "=" * 78)
    print("PARTE 5 — item 9: corpo da p.1 do PDF de 5 páginas (sem o cabeçalho repetido) — blocos de OCR reais + as duas imagens descritas pelo VLM")
    print("=" * 78)
    textos = [_texto_ocr(_pt(bbox), rotulo, html) for rotulo, bbox, html in BLOCOS_OCR_PAGINA_1[1:]]
    imagens = [
        ObjetoGeometrico(
            bbox=BoundingBox(*bbox),
            tipo_preliminar=TipoObjeto.IMAGEM,
            origem=Origem.NATIVO,
            contem_texto=False,
            conteudo=html,
            proveniencia=Proveniencia.VLM,
            imagens_absorvidas=absorvidas,
        )
        for bbox, absorvidas, html in IMAGENS_VLM_PAGINA_1
    ]
    serializar_pagina(0, textos + imagens)


# As cinco falhas reais da p.2 do PDF de 5 páginas (OCR real na máquina canônica,
# docs/validacao/fase2-item7-orquestrador-cinco-paginas-real.md): glifos roteados
# ao OCR sem leitura. Com o OCR real gravado em 2026-11-16 (as mesmas bboxes), os
# quatro primeiros caem sob um bloco `Diagram` e o quinto sob um `Picture`, que o
# OCR pula; a mensagem é a que cada um leva desde a frente A4 da reabertura da
# Fase 2 (até então todas diziam "nenhum bloco do OCR de página inteira cobriu
# esta região"). O marcador de `VAZIO` não mostra a mensagem: a saída não muda.
FALHAS_REAIS_PAGINA_2: list[tuple[tuple[float, float, float, float], str]] = [
    ((249.96, 130.32, 357.24, 145.32), "Diagram"),
    ((294.10, 145.07, 311.65, 156.97), "Diagram"),
    ((249.96, 156.72, 357.24, 172.20), "Diagram"),
    ((249.96, 233.64, 357.24, 249.12), "Diagram"),
    ((76.32, 315.12, 122.28, 354.72), "Picture"),
]
MENSAGEM_VAZIO = "roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('{rotulo}')"


def parte_6_falhas() -> None:
    print("\n" + "=" * 78)
    print("PARTE 6 — item 10: as cinco falhas reais da p.2 do PDF de 5 páginas, mais servidor indisponível e a variante com contagem")
    print("=" * 78)
    objetos = []
    for (x0, y0, x1, y1), rotulo_do_bloco in FALHAS_REAIS_PAGINA_2:
        caixa = BoundingBox(x0, y0, x1, y1)
        falha = FalhaRegistrada(TipoFalha.VAZIO, None, 1, caixa, MENSAGEM_VAZIO.format(rotulo=rotulo_do_bloco))
        objetos.append(
            ObjetoGeometrico(
                bbox=caixa,
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=Origem.NATIVO,
                proveniencia=Proveniencia.OCR,
                falhas=[falha],
            )
        )
    # Imagem marcada pela indisponibilidade do VLM na validação em duas passadas
    # do item 7 da Fase 2 (mensagem real de `_falha_servidor_indisponivel`).
    caixa_imagem = BoundingBox(99.0, 453.0, 211.0, 584.0)
    objetos.append(
        ObjetoGeometrico(
            bbox=caixa_imagem,
            tipo_preliminar=TipoObjeto.IMAGEM,
            origem=Origem.NATIVO,
            contem_texto=False,
            proveniencia=Proveniencia.VLM,
            falhas=[FalhaRegistrada(TipoFalha.SERVIDOR_INDISPONIVEL, None, 1, caixa_imagem, "servidor de vlm inacessível")],
        )
    )
    serializar_pagina(1, objetos)
    print("----- variante com contagem, para o item 11 colapsar (a coluna omitida do DO, DAN-0009: 250 falhas VAZIO consecutivas)\n")
    print(marcador_de_falha(objetos[0].falhas[0], Proveniencia.OCR, 250) + "\n")


def main() -> None:
    parte_1_pagina_toda_ocr()
    manual = parte_2_paginas_mistas()
    sintetico = parte_3_sintetico()
    parte_4_tabelas(manual, sintetico)
    parte_5_imagens()
    parte_6_falhas()


if __name__ == "__main__":
    main()
