"""Validação da reabertura da Fase 2 que precede o item 11 da Fase 3 (orquestrador).

Artefato de inspeção, não código de produção (mesma categoria de
`validar_serializacao.py`). Uso:

    uv run scripts/validar_reabertura_fase2.py [PARTE ...]

Uma parte por frente da reabertura, na ordem aprovada em 2026-11-05 (ver
`docs/fases/fase2.md`, "Reabertura antes do item 11 da Fase 3"); sem argumento, roda todas. Pipeline sem
modelo algum: Fase 1 só com a introspecção nativa (sem o detector do
Surya: tabela e texto nativo não dependem dele), classificação e
reconstrução de tabela da Fase 2, reconciliação com um resultado de OCR
vazio (as células recebem o texto nativo, como em produção) e, quando a
parte precisa, os itens 3, 5, 6 e 8 da Fase 3. Páginas impressas a partir
de 1, índices a partir de 0.

Parte B — sombreado não é fronteira (parser de tabela, item 3 da Fase 2).
Imprime: (1) as decisões de `forma_grade` em todo o corpus, isto é, quais
objetos vetoriais a classificação manda ao parser, e os dois falsos
positivos reais do PDF de 5 páginas com cruzamentos e fronteiras; (2) por
tabela do manual, a grade reconstruída e cinco medidas da qualidade dela —
fronteiras horizontais sem nenhum traço fino na posição (as fantasmas),
linhas com menos de 10 pt de altura (mais baixas que uma linha de texto do
corpo do manual, 9,47 pt: as linhas-fatia), linhas da grade sem célula
ancorada (o `<tr></tr>` do item 8 da Fase 3), células mescladas, células
com conteúdo, e textos nativos soltos que tocam a grade; (3) uma
assinatura das estruturas de tabela dos sintéticos, para comparar antes e
depois sem imprimir centenas de células; (4) as ligações do item 6 da
Fase 3 no manual e no sintético; (5) o Markdown das tabelas do manual com
sombreado (p.38, cadeia p.43→44, p.46, p.47), pelo item 8 da Fase 3.

As medidas de (2) usam uma definição fixa de "traço fino" (retângulo
orientado com espessura de até 2 pt), escrita aqui e não importada do
parser, para medir a mesma coisa antes e depois da mudança da regra.

Parte A3 — escape de `<`, `>` e `&` do texto nativo (reconciliação, item 5
da Fase 2). Imprime: (1) por PDF do corpus, quantos textos nativos têm um
desses caracteres e uma assinatura de todo o conteúdo final da Fase 2 (de
objeto e de célula), para mostrar que nada muda onde nada havia a escapar;
(2) uma página montada em memória com os três caracteres num título que o
OCR rotula como heading, em parágrafos (um com `<` seguido de letra, outro
começando por `<`) e em células de uma grade 2x2, com blocos de OCR falsos
sobre o título e um parágrafo — o conteúdo final de cada objeto e célula
na Fase 2 e o Markdown da página pelos itens 5, 7 e 8 da Fase 3.

Parte A3S — as decisões que a revisão da frente A3 levantou (usuário,
2026-11-09 e 2026-11-10): símbolo isolado na sobra do OCR
(`alinhamento_texto.py`, item 5 da Fase 2), e no Markdown
(`serializacao.py`, item 7 da Fase 3) o `&` que começa referência de
entidade, as construções que escondem texto no início da linha e a URL
solta. Imprime: (1) a sobra de blocos reais do OCR de página inteira do
PDF de 5 páginas que contêm símbolos isolados ("–", "-", "”", "(§",
"[...]"), em dois blocos mistos montados com eles — o bloco real inteiro
novo depois de um parágrafo nativo, e o começo do bloco real como nativo,
até o primeiro símbolo —, cada sobra seguida do Markdown que ela vira;
(2) uma página montada em memória, levada até o Markdown pelos itens 5 e
7 da Fase 3: um parágrafo nativo coberto por um bloco de OCR falso que lê
também a citação "(§ 4º, art.17 …)" real; um parágrafo nativo que diz
"&amp;" e "&lt;b&gt;" literalmente; um com uma URL com sublinhado; e uma
imagem com uma descrição de VLM em três linhas, a do meio só de "-" — a
quebra de linha que chega à serialização vem da resposta do modelo, não
do texto nativo, que a Fase 1 entrega com as linhas do bloco unidas por
espaço. A citação sai antes do parágrafo que ela fecha: a página montada
não tem glifo nenhum sob a citação, então a sobra fica com a bbox do
bloco, que começa 2 pt acima do parágrafo (comportamento anterior a esta
parte; com glifos absorvidos, a bbox seria a deles).

Parte D — `TipoFalha` sem `TIMEOUT` nem `merece_retry` (modelo
compartilhado, 2026-11-11). Sem PDF. Imprime os valores do tipo e, para
cada um, quem o produz no código de produção e a frase do marcador do
item 10 da Fase 3; depois, toda referência em `src/`, `tests/` e
`scripts/` a um nome de `TipoFalha` que não existe ou a `merece_retry`
(esperado: nenhuma). A busca é pela árvore sintática, não por texto, para
não contar docstring, e só vê a forma escrita hoje no código: produtor é
`FalhaRegistrada(...)` com o `tipo` escrito como `TipoFalha.NOME`, e
referência é `TipoFalha.NOME` ou `.merece_retry`. Escapam alias de
import, `TipoFalha("valor")`, `getattr`, `**kwargs`, `dataclasses.replace`
e tipo passado por variável — nenhum existe hoje (revisão da frente D);
quando a frente A4 gravar a falha do bloco com o tipo vindo do bloco,
esse produtor não aparece aqui.

Parte E — número real de tentativas (`fase2/cliente_surya.py`, frente E,
2026-11-13). Sem PDF nem modelo. Imprime: (1) para sete roteiros de
resposta do modelo (erro sempre, loop sempre, erro e depois loop, vazio na
primeira, erro-erro-vazio, vinte "a" e uma quebra de linha, loop e depois
uma descrição aceita), quantas gerações o `chat_completions_batch` real do
Surya pediu a um cliente OpenAI roteirizado, por dentro de
`descrever_pagina` (item 6), e o que a falha gravou e o marcador do item
10 da Fase 3 dizem; (2) `ocr_pagina` (item 4) com o `RecognitionPredictor`
real sobre o mesmo cliente, roteirizado por tipo de pedido (página inteira,
layout, bloco), em quatro roteiros: bloco com erro depois do fallback ao
modo bloco, bloco em loop, página aceita com um bloco em loop fechado por
tag (limite anterior à frente E: passava como texto válido; desde a frente
A4, `LOOP` pelo texto sem tags) e página e layout com erro (servidor mudo:
zero blocos; desde a frente A4, a falha da página); (3) a falha `VAZIO` da reconciliação (item 5) para um glifo sem
bloco por cima, e a de servidor indisponível do orquestrador (item 7). A
espera entre repetições do cliente é desligada, e `descrever_pagina` roda
sem a configuração de ambiente, que derrubaria um servidor llama.cpp de pé
nesta máquina.

Parte A4 — falha do bloco do OCR propagada aos objetos sob ele, e detector
de loop sobre o texto sem tags (reconciliação e OCR, itens 5 e 4 da Fase
2). Usa o OCR real gravado por `scripts/coletar_ocr_real.py` na máquina
canônica (DO, manual e PDF de 5 páginas, configuração de produção) — não
precisa do servidor — e a Fase 1 de produção, com o detector do Surya em
CPU, guardada em cache fora do repositório. Imprime: (1) quantos blocos
reais o detector de loop pega em cada variante do texto testado (o HTML,
como hoje; sem tags; tags trocadas por espaço; sem tags nem espaço; as
duas últimas com uma guarda que tira do fim o que não é letra nem dígito),
e a mesma tabela para casos montados: loops fechados por tag, e conteúdo
legítimo com repetição no fim — inclusive o cronograma real da p.47 do
manual preenchido com "X" e com as linhas iguais; (2) por PDF, as falhas
dos objetos da Fase 2 com o OCR real, agrupadas por tipo, mensagem e o que
cobre o objeto pela geometria (nenhum bloco, bloco pulado, `Table`, bloco
vazio ou com falha), com a mensagem que cada uma leva; (3) a propagação
da falha, pela reconciliação até o marcador do item 10 da Fase 3, que não
tem caso real (nenhum bloco do corpus voltou com erro): com o
`RecognitionPredictor` real e o cliente roteirizado da Parte E, nos
quatro roteiros do OCR, com um glifo sob o bloco do layout e um fora; e
numa página montada com cada caso — bloco com erro sobre glifos, um deles
também sob um bloco bom; bloco em loop só sobre um título nativo; bloco
com erro sem nada por baixo; `Picture`, `Table` e nenhum bloco. As partes
(1) e (2) foram escritas em 2026-11-16, antes do desenho da frente, e
rodaram com o estado anterior a ela (registrado no artefato); (3) e a
coluna de produção de (1) vieram com a frente.

Parte C — grade não reconstruível registra `ERRO_FERRAMENTA` (orquestrador,
item 7 da Fase 2; `reconstruir_ou_registrar_falha`, 2026-11-30). Imprime:
(1) por PDF do corpus, quantas tabelas a classificação manda ao parser e
quantas saem sem estrutura, sem modelo e com a Fase 1 de produção em cache
(esperado: nenhuma — `forma_grade` aceita a grade pelo mesmo
`_calcular_grade` da reconstrução); (2) a rota pela qual o caso é
alcançável, uma `TABELA_NATIVA` numa página sem traço nenhum, por
`classificar_e_extrair` com OCR e VLM falsos, até o marcador do item 10 da
Fase 3, e o mesmo objeto sem a falha, como saía antes (não é nó de
leitura: sumia); (3) a recusa da reconciliação a tabela sem estrutura e
sem falha.

Parte A2 — repartição do texto nativo por célula (reconciliação, item 5 da
Fase 2; `ObjetoGeometrico.linhas` da Fase 1, 2026-11-30). Imprime: (1) por
página com tabela do manual e do sintético da Fase 1, e no total do
sintético de tabela continuada, quantas células têm conteúdo, quantos
blocos nativos ficaram inteiros nas células, com parte fora ou atravessados
por uma divisória dentro de uma palavra, e os textos soltos sobre a grade;
(2) as primeiras linhas da grade do checklist G1 (p.43), já repartidas;
(3) as ligações do item 6 da Fase 3; (4) o Markdown das tabelas da p.40, da
cadeia p.43→44 e da p.47 pelo item 8 da Fase 3. Sem modelo (introspecção
nativa, sem o detector do Surya).

Parte A1 — bloco `Table` do OCR sem grade nossa vira conteúdo
(reconciliação, item 5 da Fase 2; `_destino_dos_blocos_table`,
2026-12-01). Com o OCR real gravado e a Fase 1 de produção em cache, como
a Parte A4. Imprime: (1) cada bloco `Table` do corpus, com a grade nossa
que ele lê (e a folga das duas condições do critério de correspondência),
o texto nativo e os absorvidos sob ele e a decisão — descartado,
substitui a grade, ou bloco como os outros; (2) por documento, objetos,
`VAZIO` (sob `Table`), grades, tabelas do OCR e palavras de OCR; (3) no
Diário Oficial, as tabelas do OCR com as primeiras linhas do Markdown
(item 7 da Fase 3) e, por página, os pares fora da ordem dos blocos do
OCR na ordem de leitura (item 5 da Fase 3); (4) no manual, o quadro de uma
coluna da p.41 e os objetos de OCR da p.47 (a região órfã); (5) quantos
absorvidos a regra de reivindicação mantida e a da maior fração contida,
recusada pela medição, dariam a blocos diferentes; (6) uma página montada
com as regras que o corpus não exercita, até o Markdown. O "antes" é a
variante P de `scripts/prototipo_frente_a1.py`, medida sobre a
reconciliação anterior à frente e registrada no artefato (esta parte usa
as funções novas e não roda sobre o código anterior).
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import hashlib
import html
import json
import pickle
import re
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

import fitz  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from surya.inference.backends import openai_client  # noqa: E402
from surya.inference.prompts import PROMPT_MAPPING  # noqa: E402
from surya.inference.util import detect_repeat_token  # noqa: E402
from surya.recognition import RecognitionPredictor  # noqa: E402
from surya.recognition.schema import BlockOCRResult, PageOCRResult  # noqa: E402

from pdf_extractor.fase1.fusao import fundir_nativo_e_visual  # noqa: E402
from pdf_extractor.fase1.introspeccao_nativa import introspectar_pagina_nativa  # noqa: E402
from pdf_extractor.fase2 import alinhamento_texto, tabela  # noqa: E402
from pdf_extractor.fase2 import descricao as descricao_vlm  # noqa: E402
from pdf_extractor.fase2.classificacao import ObjetoRoteado, Roteamento, classificar_pagina  # noqa: E402
from pdf_extractor.fase2.cliente_surya import geracoes_por_pedido, verificar_cliente_surya  # noqa: E402
from pdf_extractor.fase2.ocr import DPI_OCR, BlocoOCR, ResultadoOCRPagina, ocr_pagina  # noqa: E402
from pdf_extractor.fase2.orquestrador import _falha_servidor_indisponivel, reconstruir_ou_registrar_falha  # noqa: E402
from pdf_extractor.fase2.reconciliacao import reconciliar_pagina  # noqa: E402
from pdf_extractor.modelos import (  # noqa: E402
    BoundingBox,
    FalhaRegistrada,
    ObjetoGeometrico,
    Origem,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)
from scripts.coletar_ocr_real import PDFS as PDFS_DA_COLETA  # noqa: E402
from scripts.coletar_ocr_real import PreditorGravado, carregar_coleta, sem_servidor_local  # noqa: E402
from scripts.validar_serializacao import _corpo_ordenado, _mostrar_tabela, serializar_pagina  # noqa: E402
from pdf_extractor.fase3.serializacao import html_para_markdown, marcador_de_falha, serializar_falha  # noqa: E402
from tests.fixtures.gerar_pdf_tabela_continuada import (  # noqa: E402
    CAMINHO_SAIDA_PADRAO,
    gerar_pdf_tabela_continuada,
)

TESTES = RAIZ / "docs" / "Testes_PDF"
MANUAL = TESTES / "Manual CGM - Gestão e Fisc de Contratos 2023.pdf"
CINCO = TESTES / "Cinco_Pag_teste_inicial..pdf"
CORPUS = {
    "sintético da Fase 1": TESTES / "sintetico_fase1.pdf",
    "sintético de tabela continuada": CAMINHO_SAIDA_PADRAO,
    "sintético de duas colunas": TESTES / "sintetico_duas_colunas.pdf",
    "manual (48 p.)": MANUAL,
    "PDF de 5 páginas": CINCO,
    "Diário Oficial (5 p.)": TESTES / "DO_paginas_teste.pdf",
}
# Os dois falsos positivos reais da primeira heurística de grade (item 2 da
# Fase 2): caixa de citação com borda (p.2) e título sobre barra (p.3).
FALSOS_POSITIVOS_REAIS = ((1, (110.8, 344.2)), (2, (104.5, 347.5)))

ESPESSURA_TRACO_FINO = 2.0  # definição fixa desta medição (ver docstring)
ALTURA_LINHA_FATIA = 10.0


def _cabecalho(titulo: str) -> None:
    print("\n" + "=" * 78)
    print(titulo)
    print("=" * 78)


def _fase2_sem_ocr(doc: fitz.Document) -> tuple[list[list[ObjetoGeometrico]], dict[int, tuple[BoundingBox, ...]]]:
    """O pipeline de `validar_continuidade_tabela.fase2_sem_ocr`, devolvendo
    também os traços de cada tabela (por `id` do objeto) para as medidas."""
    paginas: list[list[ObjetoGeometrico]] = []
    retas_por_tabela: dict[int, tuple[BoundingBox, ...]] = {}
    for numero, pagina in enumerate(doc):
        objetos = fundir_nativo_e_visual(introspectar_pagina_nativa(pagina), [])
        caixas = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
        roteados = classificar_pagina(objetos, caixas)
        for roteado in roteados:
            if roteado.roteamento is Roteamento.PARSER_TABELA:
                reconstruir_ou_registrar_falha(roteado, numero)
                retas_por_tabela[id(roteado.objeto)] = tuple(roteado.retas)
        finais, _ = reconciliar_pagina(numero, roteados, ResultadoOCRPagina(()))
        paginas.append(finais)
    return paginas, retas_por_tabela


def _e_traco_fino_horizontal(caixa: BoundingBox) -> bool:
    largura, altura = caixa.x1 - caixa.x0, caixa.y1 - caixa.y0
    return altura <= ESPESSURA_TRACO_FINO and largura > 0 and largura >= altura * tabela.RAZAO_MINIMA_RETA


def _envoltoria(objeto: ObjetoGeometrico) -> BoundingBox:
    celulas = objeto.estrutura_tabela.celulas
    return BoundingBox(
        min(c.bbox.x0 for c in celulas),
        min(c.bbox.y0 for c in celulas),
        max(c.bbox.x1 for c in celulas),
        max(c.bbox.y1 for c in celulas),
    )


def _toca(a: BoundingBox, b: BoundingBox) -> bool:
    return min(a.x1, b.x1) > max(a.x0, b.x0) and min(a.y1, b.y1) > max(a.y0, b.y0)


def _medidas(objeto: ObjetoGeometrico, retas: tuple[BoundingBox, ...], pagina: list[ObjetoGeometrico]) -> str:
    estrutura = objeto.estrutura_tabela
    _, fronteiras_h, _ = tabela._calcular_grade(retas)
    finos = [r for r in retas if _e_traco_fino_horizontal(r)]
    fantasmas = [
        y for y in fronteiras_h if not any(abs((r.y0 + r.y1) / 2 - y) <= tabela.TOLERANCIA_COLAPSO for r in finos)
    ]
    alturas = [b - a for a, b in zip(fronteiras_h, fronteiras_h[1:])]
    fatias = sum(1 for altura in alturas if altura < ALTURA_LINHA_FATIA)
    ancoradas = {c.linha for c in estrutura.celulas}
    sem_ancora = sum(1 for i in range(estrutura.n_linhas) if i not in ancoradas)
    mescladas = sum(1 for c in estrutura.celulas if c.colspan > 1 or c.rowspan > 1)
    com_conteudo = sum(1 for c in estrutura.celulas if c.conteudo)
    envoltoria = _envoltoria(objeto)
    soltos = sum(
        1
        for o in pagina
        if o.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO
        and o.proveniencia is Proveniencia.NATIVA
        and _toca(o.bbox, envoltoria)
    )
    return (
        f"{estrutura.n_linhas:>2}x{estrutura.n_colunas:<2} fantasmas {len(fantasmas):>2}  fatias<10pt {fatias:>2}  "
        f"<tr> sem âncora {sem_ancora}  mescladas {mescladas:>2}  com conteúdo {com_conteudo:>2}  soltos {soltos}"
        + (f"  fantasmas em y={[round(y, 2) for y in fantasmas]}" if fantasmas else "")
    )


def _assinatura(paginas: list[list[ObjetoGeometrico]]) -> tuple[int, int, str]:
    linhas = []
    celulas = 0
    for numero, pagina in enumerate(paginas):
        for objeto in pagina:
            estrutura = objeto.estrutura_tabela
            if estrutura is None:
                continue
            celulas += len(estrutura.celulas)
            linhas.append(
                repr(
                    (
                        numero,
                        estrutura.n_linhas,
                        estrutura.n_colunas,
                        tuple(
                            (
                                c.linha,
                                c.coluna,
                                c.colspan,
                                c.rowspan,
                                tuple(round(v, 2) for v in (c.bbox.x0, c.bbox.y0, c.bbox.x1, c.bbox.y1)),
                                c.conteudo,
                            )
                            for c in estrutura.celulas
                        ),
                    )
                )
            )
    return len(linhas), celulas, hashlib.sha1("\n".join(linhas).encode("utf-8")).hexdigest()[:12]


def parte_b() -> None:
    _cabecalho("PARTE B — sombreado não é fronteira (parser de tabela, item 3 da Fase 2)")

    print("\n----- (1) decisões de forma_grade: objetos vetoriais que a classificação manda ao parser\n")
    resultados: dict[str, tuple[list[list[ObjetoGeometrico]], dict[int, tuple[BoundingBox, ...]]]] = {}
    for nome, caminho in CORPUS.items():
        if caminho == CAMINHO_SAIDA_PADRAO and not caminho.exists():
            gerar_pdf_tabela_continuada(caminho)
        inicio = time.perf_counter()
        doc = fitz.open(caminho)
        paginas, retas = _fase2_sem_ocr(doc)
        doc.close()
        resultados[nome] = (paginas, retas)
        tabelas = [
            (numero, objeto) for numero, pagina in enumerate(paginas) for objeto in pagina if objeto.estrutura_tabela
        ]
        vetores = sum(1 for pagina in paginas for o in pagina if o.tipo_preliminar is TipoObjeto.VETOR_GRAFICO)
        print(
            f"{nome}: {len(paginas)} página(s), {vetores} objeto(s) vetorial(is) final(is), "
            f"{len(tabelas)} tabela(s) ({time.perf_counter() - inicio:.1f} s)"
        )
        if nome != "sintético de tabela continuada":
            for numero, objeto in tabelas:
                e = objeto.estrutura_tabela
                b = objeto.bbox
                print(f"    p.{numero + 1}: {e.n_linhas}x{e.n_colunas}  bbox ({b.x0:.1f}, {b.y0:.1f}, {b.x1:.1f}, {b.y1:.1f})")

    print("\nfalsos positivos reais da primeira heurística (PDF de 5 páginas) — devem seguir fora do parser:")
    doc = fitz.open(CINCO)
    for indice, (x0, y0) in FALSOS_POSITIVOS_REAIS:
        pagina = doc[indice]
        caixas = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
        objetos = fundir_nativo_e_visual(introspectar_pagina_nativa(pagina), [])
        alvo = next(
            o
            for o in objetos
            if o.tipo_preliminar is TipoObjeto.VETOR_GRAFICO and abs(o.bbox.x0 - x0) < 1 and abs(o.bbox.y0 - y0) < 1
        )
        retas = [
            c
            for c in caixas
            if c.x0 >= alvo.bbox.x0 - 1 and c.y0 >= alvo.bbox.y0 - 1 and c.x1 <= alvo.bbox.x1 + 1 and c.y1 <= alvo.bbox.y1 + 1
        ]
        cruzamentos, fh, fv = tabela._calcular_grade(retas)
        print(
            f"    p.{indice + 1} bbox ({alvo.bbox.x0:.1f}, {alvo.bbox.y0:.1f}, {alvo.bbox.x1:.1f}, {alvo.bbox.y1:.1f}): "
            f"{len(retas)} traços, {cruzamentos} cruzamentos, {len(fh)} fronteiras h, {len(fv)} v → "
            f"forma_grade = {tabela.forma_grade(retas)}"
        )
    doc.close()

    print("\n----- (2) as 10 tabelas do manual\n")
    paginas, retas = resultados["manual (48 p.)"]
    for numero, pagina in enumerate(paginas):
        for objeto in pagina:
            if objeto.estrutura_tabela is not None:
                print(f"p.{numero + 1:>2}: {_medidas(objeto, retas[id(objeto)], pagina)}")

    print("\n----- (3) assinatura das estruturas de tabela (n.º de tabelas, n.º de células, sha1 de grade + conteúdo)\n")
    for nome in ("sintético da Fase 1", "sintético de tabela continuada", "sintético de duas colunas"):
        n_tabelas, n_celulas, digest = _assinatura(resultados[nome][0])
        print(f"{nome}: {n_tabelas} tabela(s), {n_celulas} célula(s), sha1 {digest}")

    print("\n----- (4) ligações do item 6 da Fase 3\n")
    ordenadas = {}
    for nome in ("manual (48 p.)", "sintético de tabela continuada"):
        ordenadas_doc, continuidades = _corpo_ordenado(resultados[nome][0])
        ordenadas[nome] = (ordenadas_doc, continuidades)
        indice_por_id = {id(o): n for n, pagina in enumerate(ordenadas_doc) for o in pagina}
        descricao = ", ".join(
            f"p.{indice_por_id[id(c.anterior)] + 1}→p.{indice_por_id[id(c.continuacao)] + 1} ({c.linhas_cabecalho_repetidas} repetida(s))"
            for c in continuidades
        )
        print(f"{nome}: {len(continuidades)} ligação(ões): {descricao}")

    print("\n----- (5) Markdown das tabelas do manual com sombreado (item 8 da Fase 3)")
    ordenadas_manual, continuidades_manual = ordenadas["manual (48 p.)"]
    _mostrar_tabela("manual, Anexo B (levantamento e consolidação)", ordenadas_manual, 37, continuidades_manual)
    _mostrar_tabela("manual, checklist G1 cortado entre as páginas 43 e 44", ordenadas_manual, 42, continuidades_manual)
    _mostrar_tabela("manual, checklist de controles da fiscalização", ordenadas_manual, 45, continuidades_manual)
    _mostrar_tabela("manual, cronograma em paisagem", ordenadas_manual, 46, continuidades_manual)


def _assinatura_de_conteudo(paginas: list[list[ObjetoGeometrico]]) -> tuple[int, str]:
    """sha1 de todo `conteudo` final da Fase 2, de objeto e de célula, na
    ordem em que sai — muda se qualquer texto mudar em qualquer lugar."""
    partes = []
    for numero, pagina in enumerate(paginas):
        for objeto in pagina:
            partes.append(f"{numero}|{objeto.tipo_preliminar.value}|{objeto.conteudo}")
            if objeto.estrutura_tabela is not None:
                partes.extend(f"{numero}|célula|{c.conteudo}" for c in objeto.estrutura_tabela.celulas)
    return len(partes), hashlib.sha1("\n".join(partes).encode("utf-8")).hexdigest()[:12]


def _pagina_com_caracteres_de_marcacao() -> fitz.Document:
    """Uma página de texto nativo com `<`, `>` e `&` onde cada um quebrava
    algo: num título que o OCR rotula como heading, num parágrafo (inclusive
    `<` seguido de letra, que o leitor de HTML toma por tag), num parágrafo
    que começa por `<` e numa célula de tabela de grade 2x2."""
    doc = fitz.open()
    pagina = doc.new_page(width=595, height=842)
    pagina.insert_text((72, 90), "Custo < Receita", fontsize=14)
    pagina.insert_text((72, 130), "Se a<b então c, e Tom & Jerry > zero.", fontsize=11)
    pagina.insert_text((72, 160), "<5 itens no estoque", fontsize=11)
    for y in (200, 230, 260):
        pagina.draw_line(fitz.Point(72, y), fitz.Point(372, y), width=0.5)
    for x in (72, 222, 372):
        pagina.draw_line(fitz.Point(x, 200), fitz.Point(x, 260), width=0.5)
    # Um texto por linha da grade, em colunas diferentes: dois textos na mesma
    # linha de base sairiam num bloco só do PyMuPDF (o problema da frente A2).
    pagina.insert_text((80, 220), "Valor < 5", fontsize=10)
    pagina.insert_text((230, 250), "A & B > C", fontsize=10)
    return doc


def _blocos_falsos(objetos: list[ObjetoGeometrico]) -> ResultadoOCRPagina:
    """O que um OCR de página inteira devolveria sobre o título e o
    parágrafo: o título como heading, e o parágrafo com uma frase a mais
    que o texto nativo não tem (vira a sobra). HTML com entidades, como o
    Surya entrega `<` e `&` inambíguos."""

    def caixa_de(inicio: str) -> BoundingBox:
        alvo = next(o for o in objetos if (o.conteudo or "").startswith(inicio))
        b = alvo.bbox
        return BoundingBox(b.x0 - 1, b.y0 - 1, b.x1 + 40, b.y1 + 1)

    return ResultadoOCRPagina(
        (
            BlocoOCR(caixa_de("Custo"), "SectionHeader", "<h2>Custo &lt; Receita</h2>", False),
            BlocoOCR(
                caixa_de("Se a"),
                "Text",
                "<p>Se a&lt;b então c, e Tom &amp; Jerry &gt; zero. Nota: x&lt;y vale.</p>",
                False,
            ),
        ),
    )


def parte_a3() -> None:
    _cabecalho("PARTE A3 — escape de <, > e & do texto nativo (reconciliação, item 5 da Fase 2)")

    print("\n----- (1) o corpus: textos nativos com <, > ou &, e assinatura de todo o conteúdo da Fase 2 (sem OCR)\n")
    for nome, caminho in CORPUS.items():
        if caminho == CAMINHO_SAIDA_PADRAO and not caminho.exists():
            gerar_pdf_tabela_continuada(caminho)
        doc = fitz.open(caminho)
        nativos = [
            o
            for pagina in doc
            for o in introspectar_pagina_nativa(pagina)
            if o.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO and o.conteudo
        ]
        com_marcacao = [o for o in nativos if any(c in o.conteudo for c in "<>&")]
        paginas, _ = _fase2_sem_ocr(doc)
        doc.close()
        n, digest = _assinatura_de_conteudo(paginas)
        print(
            f"{nome}: {len(nativos)} texto(s) nativo(s), {len(com_marcacao)} com <, > ou &; "
            f"{n} conteúdo(s) de objeto e de célula, sha1 {digest}"
        )

    print("\n----- (2) página montada com <, > e & no título, em parágrafos e em células, com blocos de OCR falsos\n")
    doc = _pagina_com_caracteres_de_marcacao()
    pagina = doc[0]
    objetos = fundir_nativo_e_visual(introspectar_pagina_nativa(pagina), [])
    caixas = [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]
    roteados = classificar_pagina(objetos, caixas)
    for roteado in roteados:
        if roteado.roteamento is Roteamento.PARSER_TABELA:
            reconstruir_ou_registrar_falha(roteado, 0)
    finais, _ = reconciliar_pagina(0, roteados, _blocos_falsos(objetos))
    doc.close()

    print("Fase 2, conteúdo final de cada objeto (e de cada célula):")
    for objeto in finais:
        print(f"    {objeto.proveniencia.value:>14}  rótulo={objeto.rotulo_semantico}  {objeto.conteudo!r}")
        if objeto.estrutura_tabela is not None:
            for c in objeto.estrutura_tabela.celulas:
                print(f"    {'célula':>14}  ({c.linha},{c.coluna})  {c.conteudo!r}")
    print("\nFase 3, Markdown da página (itens 5, 7 e 8):")
    serializar_pagina(0, finais)


# Blocos reais do OCR de página inteira do PDF de 5 páginas (texto desenhado
# como contorno vetorial) com símbolo isolado, registrados em
# docs/validacao/fase2-pipeline-completo-5paginas.md (p.1, 2 e 4) e
# fase2-ocr-pagina-inteira.md (p.1, o art. 39 com "[...]", aqui encurtado e
# sem os três `<b>`, que não mudam a sobra).
BLOCOS_REAIS_COM_SIMBOLO = (
    "<p>Economicidade - é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.</p>",
    "<p>Eficiência – é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.</p>",
    "<p>III - fiscalizar sua execução. ”</p>",
    "<p>Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da "
    "formalização do ato de designação. (§ 4º, art.17 do Decreto Rio nº 51.629/2022).</p>",
    "<p>verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a "
    "assegurar o cumprimento das cláusulas avençadas</p>",
)
PARAGRAFO_NATIVO = "Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação."
PARAGRAFO_COM_ENTIDADES = "Em HTML, escreva &amp; para o e comercial e &lt;b&gt; para abrir o negrito."
PARAGRAFO_COM_URL = "Consulte https://prefeitura.rio/exibe_conteudo?id=4_5 para o modelo_de_termo."
# Resposta de VLM em três linhas, como `descrever_pagina` a grava (texto
# escapado num `<p>`); a linha do meio, só de "-", sublinharia a primeira e
# a transformaria em título.
DESCRICAO_VLM_EM_LINHAS = "<p>A imagem mostra um quadro com dois campos.\n---\nNo rodapé, a assinatura do fiscal.</p>"


def _comeco_ate_o_primeiro_simbolo(texto: str) -> str:
    """As palavras do texto até o primeiro token sem caractere alfanumérico."""
    palavras = []
    for token in alinhamento_texto._palavras(texto):
        if not any(c.isalnum() for c in token):
            break
        palavras.append(token)
    return " ".join(palavras)


def parte_a3s() -> None:
    _cabecalho("PARTE A3S — símbolo isolado na sobra do OCR (item 5 da Fase 2); entidade, início de linha e URL no Markdown (item 7 da Fase 3)")

    print("\n----- (1) sobra de blocos reais do OCR com símbolo isolado, em dois blocos mistos montados com eles, e o Markdown dela\n")
    for bloco in BLOCOS_REAIS_COM_SIMBOLO:
        texto = " ".join(alinhamento_texto._palavras(bloco))
        print(f"bloco real: {texto!r}")
        anterior = "Parágrafo nativo anterior."
        comeco = _comeco_ate_o_primeiro_simbolo(bloco)
        for rotulo, nativos, ocr in (
            ("(a) depois de um parágrafo nativo", [anterior], f"<p>{anterior}</p>" + bloco),
            (f"(b) com {comeco!r} nativo", [comeco], bloco),
        ):
            sobra = alinhamento_texto.sobra_do_ocr(nativos, ocr)
            # Como a reconciliação a grava (`_consolidar_absorvidos`).
            markdown = html_para_markdown(f"<p>{html.escape(sobra, quote=False)}</p>")
            print(f"    {rotulo}: sobra {sobra!r}\n        Markdown {markdown!r}")

    print("\n----- (2) página montada: citação real sob um bloco do OCR; entidades literais; URL; descrição de VLM em linhas\n")
    doc = fitz.open()
    pagina = doc.new_page(width=595, height=842)
    pagina.insert_textbox(fitz.Rect(72, 80, 523, 140), PARAGRAFO_NATIVO, fontsize=11)
    pagina.insert_textbox(fitz.Rect(72, 200, 523, 240), PARAGRAFO_COM_ENTIDADES, fontsize=11)
    pagina.insert_textbox(fitz.Rect(72, 260, 523, 300), PARAGRAFO_COM_URL, fontsize=11)
    objetos = fundir_nativo_e_visual(introspectar_pagina_nativa(pagina), [])
    roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
    alvo = next(o for o in objetos if (o.conteudo or "").startswith("Os fiscais"))
    b = alvo.bbox
    resultado_ocr = ResultadoOCRPagina(
        (BlocoOCR(BoundingBox(b.x0 - 2, b.y0 - 2, b.x1 + 2, b.y1 + 16), "Text", BLOCOS_REAIS_COM_SIMBOLO[3], False),),
    )
    finais, _ = reconciliar_pagina(0, roteados, resultado_ocr)
    doc.close()
    finais.append(
        ObjetoGeometrico(
            bbox=BoundingBox(72, 320, 300, 420),
            tipo_preliminar=TipoObjeto.IMAGEM,
            origem=Origem.NATIVO,
            contem_texto=False,
            conteudo=DESCRICAO_VLM_EM_LINHAS,
            proveniencia=Proveniencia.VLM,
        )
    )
    print("Fase 2, conteúdo final de cada objeto (a imagem acrescentada como `descrever_pagina` a deixaria):")
    for objeto in finais:
        print(f"    {objeto.proveniencia.value:>14}  rótulo={objeto.rotulo_semantico}  {objeto.conteudo!r}")
    print("\nFase 3, Markdown da página (itens 5 e 7):")
    serializar_pagina(0, finais)


def _referencias_a_tipo_falha(arquivo: Path) -> list[tuple[str, int, str, bool]]:
    """(nome, linha, função, é produtor) para cada `TipoFalha.NOME` e cada
    `.merece_retry` do arquivo. Produtor é a referência que é o `tipo` de
    uma construção de `FalhaRegistrada` (argumento nomeado ou primeiro
    posicional)."""
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    produtores = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Call) and getattr(no.func, "id", getattr(no.func, "attr", None)) == "FalhaRegistrada":
            candidatos = [k.value for k in no.keywords if k.arg == "tipo"] + no.args[:1]
            produtores.update(id(candidato) for candidato in candidatos)
    referencias = []

    def visitar(no: ast.AST, funcao: str) -> None:
        for filho in ast.iter_child_nodes(no):
            if isinstance(filho, ast.Attribute):
                if isinstance(filho.value, ast.Name) and filho.value.id == "TipoFalha":
                    referencias.append((filho.attr, filho.lineno, funcao, id(filho) in produtores))
                elif filho.attr == "merece_retry":
                    referencias.append(("merece_retry", filho.lineno, funcao, False))
            visitar(filho, filho.name if isinstance(filho, (ast.FunctionDef, ast.AsyncFunctionDef)) else funcao)

    visitar(arvore, "<módulo>")
    return referencias


def parte_d() -> None:
    _cabecalho("PARTE D — TipoFalha: valores, produtores e frase do marcador (modelo compartilhado)")
    nomes = [tipo.name for tipo in TipoFalha]
    print(f"Valores de TipoFalha: {', '.join(nomes)}")
    print(f"TipoFalha.LOOP tem merece_retry: {hasattr(TipoFalha.LOOP, 'merece_retry')}")
    referencias: dict[str, list[tuple[str, int, str, bool]]] = {}
    for pasta in ("src", "tests", "scripts"):
        for arquivo in sorted((RAIZ / pasta).rglob("*.py")):
            for nome, linha, funcao, produtor in _referencias_a_tipo_falha(arquivo):
                referencias.setdefault(nome, []).append((arquivo.relative_to(RAIZ).as_posix(), linha, funcao, produtor))

    print()
    print("Por valor: produtores em src/ (construção de FalhaRegistrada), outras referências e a frase do marcador:")
    for tipo in TipoFalha:
        todas = referencias.get(tipo.name, [])
        produtores = [r for r in todas if r[3] and r[0].startswith("src/")]
        print()
        print(f"  {tipo.name}")
        for arquivo, linha, funcao, _ in produtores:
            print(f"    produz: {arquivo}:{linha} ({funcao})")
        if not produtores:
            print("    produz: NINGUÉM")
        outras = len(todas) - len(produtores)
        print(f"    outras referências (consumidores, testes, scripts): {outras}")
        # O número que o produtor real grava desde a frente E: exato no erro e
        # no loop que o cliente também vê; `None` nos demais.
        tentativas = geracoes_por_pedido() if tipo in (TipoFalha.LOOP, TipoFalha.ERRO_FERRAMENTA) else None
        falha = FalhaRegistrada(tipo, tentativas, 0, BoundingBox(0, 0, 10, 10), "mensagem do produtor")
        print(f"    marcador: {marcador_de_falha(falha, Proveniencia.OCR)}")

    print()
    orfas = [(nome, r) for nome, lista in sorted(referencias.items()) if nome not in nomes for r in lista]
    print(f"Referências a nome que TipoFalha não tem, ou a merece_retry: {len(orfas)}")
    for nome, (arquivo, linha, funcao, _) in orfas:
        print(f"  {nome}: {arquivo}:{linha} ({funcao})")


LOOP_DO_CLIENTE = "17" * 400
ERRO_NO_ROTEIRO = None  # a geração levanta exceção, como um timeout
ROTEIROS_DO_VLM = (
    ("erro sempre (servidor mudo)", [ERRO_NO_ROTEIRO]),
    ("loop sempre", [LOOP_DO_CLIENTE]),
    ("erro, depois loop", [ERRO_NO_ROTEIRO, LOOP_DO_CLIENTE]),
    ("vazio na primeira", [""]),
    ("erro, erro, depois vazio", [ERRO_NO_ROTEIRO, ERRO_NO_ROTEIRO, ""]),
    ('vinte "a" e uma quebra de linha', ["a" * 20 + "\n"]),
    ("loop, depois uma descrição aceita", [LOOP_DO_CLIENTE, "Uma descrição."]),
)


class _ClienteOpenAIRoteirizado:
    """Faz o papel do `OpenAI()` que o backend cria: cada geração consome a
    próxima resposta do roteiro (a última se repete) e é contada."""

    def __init__(self, roteiro: list[str | None]) -> None:
        self._roteiro = roteiro
        self.geracoes = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._criar))

    def _criar(self, **kwargs):
        resposta = self._roteiro[min(self.geracoes, len(self._roteiro) - 1)]
        self.geracoes += 1
        if resposta is ERRO_NO_ROTEIRO:
            raise TimeoutError("servidor não respondeu")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=resposta), logprobs=None)],
            usage=SimpleNamespace(completion_tokens=len(resposta)),
        )


class _BackendComClienteReal:
    """Faz o papel do `LlamaCppBackend`: entrega o lote ao
    `chat_completions_batch` real do Surya, com o cliente roteirizado."""

    def __init__(self, cliente: _ClienteOpenAIRoteirizado) -> None:
        self._cliente = cliente

    def generate(self, batch):
        return openai_client.chat_completions_batch(batch, client=self._cliente, model_name="roteirizado", max_workers=1)


_TIPO_DE_PEDIDO_POR_PROMPT = {texto: tipo for tipo, texto in PROMPT_MAPPING.items()}
_NOME_DO_PEDIDO = {"high_accuracy_bbox": "página inteira", "layout": "layout", "block": "bloco"}
_LAYOUT_DE_UM_BLOCO = json.dumps([{"label": "Text", "bbox": "50 50 950 950", "count": 20}])
_PAGINA_COM_BLOCO_EM_LOOP_FECHADO = (
    '<div data-bbox="50 50 950 950" data-label="Text"><p>' + "17" * 400 + "</p></div>"
)
ROTEIROS_DO_OCR = (
    (
        "página com erro sempre; layout respondendo; bloco com erro sempre",
        {"high_accuracy_bbox": [ERRO_NO_ROTEIRO], "layout": [_LAYOUT_DE_UM_BLOCO], "block": [ERRO_NO_ROTEIRO]},
    ),
    (
        "página com erro sempre; layout respondendo; bloco em loop sempre",
        {"high_accuracy_bbox": [ERRO_NO_ROTEIRO], "layout": [_LAYOUT_DE_UM_BLOCO], "block": [LOOP_DO_CLIENTE]},
    ),
    (
        "página aceita com um bloco em loop fechado por tag (passava antes da frente A4)",
        {"high_accuracy_bbox": [_PAGINA_COM_BLOCO_EM_LOOP_FECHADO], "layout": [_LAYOUT_DE_UM_BLOCO], "block": ["<p>x</p>"]},
    ),
    (
        "página e layout com erro sempre (servidor mudo: falha da página desde a frente A4)",
        {"high_accuracy_bbox": [ERRO_NO_ROTEIRO], "layout": [ERRO_NO_ROTEIRO], "block": ["<p>x</p>"]},
    ),
)


class _ClientePorTipoDePedido:
    """Como `_ClienteOpenAIRoteirizado`, com um roteiro por tipo de pedido do
    OCR (página inteira, layout, bloco), reconhecido pelo texto do prompt;
    conta as gerações de cada tipo."""

    def __init__(self, roteiros: dict[str, list[str | None]]) -> None:
        self._roteiros = roteiros
        self.geracoes: dict[str, int] = {}
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._criar))

    def _criar(self, **kwargs):
        tipo = _TIPO_DE_PEDIDO_POR_PROMPT[kwargs["messages"][0]["content"][1]["text"]]
        feitas = self.geracoes.get(tipo, 0)
        self.geracoes[tipo] = feitas + 1
        roteiro = self._roteiros[tipo]
        resposta = roteiro[min(feitas, len(roteiro) - 1)]
        if resposta is ERRO_NO_ROTEIRO:
            raise TimeoutError("servidor não respondeu")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=resposta), logprobs=None)],
            usage=SimpleNamespace(completion_tokens=len(resposta)),
        )


class _GerenciadorComClienteReal:
    """Faz o papel do gerenciador de inferência que o `RecognitionPredictor`
    (e, no fallback, o `LayoutPredictor`) usa: entrega o lote ao
    `chat_completions_batch` real do Surya, com o cliente roteirizado."""

    def __init__(self, cliente: _ClientePorTipoDePedido) -> None:
        self._cliente = cliente

    def generate(self, batch):
        return openai_client.chat_completions_batch(batch, client=self._cliente, model_name="roteirizado", max_workers=1)


def _pagina_com_linhas() -> Image.Image:
    """Uma página que não está em branco (o modo página inteira trata saída
    vazia de página em branco como resultado, não como falha)."""
    imagem = Image.new("RGB", (400, 400), "white")
    desenho = ImageDraw.Draw(imagem)
    for y in range(40, 360, 12):
        desenho.rectangle([40, y, 360, y + 6], fill="black")
    return imagem


def _imagem_sem_texto() -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 100, 100), tipo_preliminar=TipoObjeto.IMAGEM, origem=Origem.NATIVO, contem_texto=False
    )


def _mostrar_falha(falha: FalhaRegistrada, marcador: str) -> None:
    print(f"    falha {falha.tipo.name}, tentativas gravadas: {falha.tentativas}; mensagem: {falha.mensagem}")
    print(f"    {marcador}")


def parte_e() -> None:
    _cabecalho("PARTE E — número real de tentativas (VLM e OCR da Fase 2; marcador do item 10 da Fase 3)")
    verificar_cliente_surya()
    print(f"Cliente do Surya verificado; gerações de um pedido que termina em erro ou loop: {geracoes_por_pedido()}")

    espera_original = openai_client.time
    configurado_original = descricao_vlm._ambiente_configurado
    openai_client.time = SimpleNamespace(sleep=lambda segundos: None)
    descricao_vlm._ambiente_configurado = True
    try:
        print()
        print("(1) VLM — descrever_pagina com o chat_completions_batch real e um cliente roteirizado:")
        for nome, roteiro in ROTEIROS_DO_VLM:
            cliente = _ClienteOpenAIRoteirizado(roteiro)
            [objeto], _ = descricao_vlm.descrever_pagina(
                Image.new("RGB", (100, 100)), [_imagem_sem_texto()], _BackendComClienteReal(cliente), numero_pagina=0
            )
            print()
            print(f"  {nome}: {cliente.geracoes} geração(ões) feita(s)")
            if objeto.falhas:
                [falha] = objeto.falhas
                _mostrar_falha(falha, serializar_falha(objeto))
            else:
                print(f"    descrição aceita, sem falha: {objeto.conteudo}")

        print()
        print("(2) OCR — ocr_pagina com o RecognitionPredictor real, o chat_completions_batch real e um cliente")
        print("    roteirizado por tipo de pedido:")
        for nome, roteiros in ROTEIROS_DO_OCR:
            cliente = _ClientePorTipoDePedido(roteiros)
            resultado = ocr_pagina(_pagina_com_linhas(), 0, RecognitionPredictor(_GerenciadorComClienteReal(cliente)), dpi=72)
            geracoes = ", ".join(f"{_NOME_DO_PEDIDO[tipo]} {n}" for tipo, n in cliente.geracoes.items())
            print()
            print(f"  {nome}")
            print(f"    gerações por pedido: {geracoes}")
            print(f"    blocos devolvidos: {len(resultado.blocos)}; falhas: {len(resultado.falhas)}")
            for bloco in resultado.blocos:
                if bloco.conteudo:
                    print(f"    conteúdo de OCR aceito: {bloco.conteudo[:40]}… ({len(bloco.conteudo)} caracteres)")
            for falha in resultado.falhas:
                _mostrar_falha(falha, marcador_de_falha(falha, Proveniencia.OCR))
    finally:
        openai_client.time = espera_original
        descricao_vlm._ambiente_configurado = configurado_original

    print()
    print("(3) Reconciliação e orquestrador:")
    glifo = ObjetoGeometrico(bbox=BoundingBox(500, 500, 510, 510), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)
    # Um bloco em outra região: numa página sem bloco nenhum, a falha é da
    # página (frente A4), não `VAZIO`.
    em_outro_lugar = BlocoOCR(BoundingBox(0, 0, 50, 20), "Text", "<p>outra região</p>", False)
    finais, _ = reconciliar_pagina(
        0, [ObjetoRoteado(glifo, Roteamento.ABSORVIDO_OCR)], ResultadoOCRPagina((em_outro_lugar,))
    )
    [sem_bloco] = [objeto for objeto in finais if objeto.falhas]
    print()
    print("  glifo roteado ao OCR sem bloco por cima, numa página com bloco em outra região:")
    [falha] = sem_bloco.falhas
    _mostrar_falha(falha, serializar_falha(sem_bloco))
    imagem = _imagem_sem_texto()
    falha = _falha_servidor_indisponivel(imagem, Proveniencia.VLM, 0)
    print()
    print("  imagem com o servidor do VLM fora do ar:")
    _mostrar_falha(falha, serializar_falha(imagem))


_TAG_HTML = re.compile(r"<[^>]+>")
_SEM_LETRA_NEM_DIGITO_NO_FIM = re.compile(r"[\W_]+$")


def _sem_tags(conteudo: str) -> str:
    return html.unescape(_TAG_HTML.sub("", conteudo)).strip()


def _tags_por_espaco(conteudo: str) -> str:
    return " ".join(html.unescape(_TAG_HTML.sub(" ", conteudo)).split())


def _sem_tags_nem_espaco(conteudo: str) -> str:
    return "".join(html.unescape(_TAG_HTML.sub("", conteudo)).split())


# Variantes do texto a que o detector de loop é aplicado, medidas antes do
# desenho da frente A4 (2026-11-16). "guarda": tira do fim tudo que não é
# letra nem dígito antes de testar.
VARIANTES_DO_DETECTOR = {
    "HTML (hoje)": lambda h: h,
    "sem tags": _sem_tags,
    "tags→espaço": _tags_por_espaco,
    "sem tags nem espaço": _sem_tags_nem_espaco,
    "sem tags + guarda": lambda h: _SEM_LETRA_NEM_DIGITO_NO_FIM.sub("", _sem_tags(h)),
    "sem tags nem espaço + guarda": lambda h: _SEM_LETRA_NEM_DIGITO_NO_FIM.sub("", _sem_tags_nem_espaco(h)),
}


def _em_loop(conteudo: str, variante) -> bool:
    texto = variante(conteudo)
    return bool(texto) and detect_repeat_token(texto)


def _casos_do_detector(tabela_p47: str) -> dict[str, str]:
    """Casos montados: os três loops fechados por tag que o detector sobre o
    HTML não vê, dois que ele vê, e as classes de conteúdo legítimo com
    repetição no fim — inclusive a tabela real do cronograma da p.47 do
    manual (modelo do Anexo H), vazia, preenchida com "X" e com as linhas
    iguais."""
    partes = tabela_p47.split("<tr>")
    ultima = partes[:-1] + [partes[-1].replace("<td></td>", "<td>X</td>")]
    todas = partes[:2] + [p.replace("<td></td>", "<td>X</td>") for p in partes[2:]]
    return {
        "loop fechado por tag": "<p>" + "17" * 300 + "</p>",
        "item de lista repetido": "<ul>\n" + "<li>Fiscal do contrato</li>\n" * 40 + "</ul>",
        "linha de tabela repetida": "<table>\n<tr><td>a</td><td>b</td></tr>\n" + "<tr>\n<td>1</td>\n<td>2</td>\n</tr>\n" * 30 + "</table>",
        "HTML truncado em loop": "<p>" + "17" * 300,
        "células vazias truncadas": "<table><tr>" + "<td></td>" * 60,
        "p.47 real, modelo vazio": tabela_p47,
        "p.47 real, X na última linha": "<tr>".join(ultima),
        "p.47 real, X em todas": "<tr>".join(todas),
        "p.47 real, linhas iguais": re.sub(r"<td>\d+\.\(descrever tarefas\)</td>", "<td>(descrever tarefas)</td>", tabela_p47),
        "assinatura, 20 sublinhados": "<p>Assinatura: " + "_" * 20 + "</p>",
        "pontilhado no fim": "<p>1. APRESENTAÇÃO " + "." * 60 + "</p>",
        "pontilhado e número": "<p>1. APRESENTAÇÃO " + "." * 60 + " 4</p>",
        "12 X numa linha": "<table>\n<tr>\n" + "<td>X</td>\n" * 12 + "</tr>\n</table>",
        "24 X numa linha": "<table>\n<tr>\n" + "<td>X</td>\n" * 24 + "</tr>\n</table>",
    }


def _falha_de_ocr_pagina(conteudo: str) -> FalhaRegistrada | None:
    """A falha que `ocr_pagina` (produção) grava para um bloco com este HTML."""
    resultado = PageOCRResult(
        blocks=[BlockOCRResult(polygon=[[0, 0], [10, 0], [10, 10], [0, 10]], label="Text", reading_order=0, html=conteudo)],
        image_bbox=[0, 0, 100, 100],
    )
    [bloco] = ocr_pagina(Image.new("RGB", (100, 100), "white"), 0, lambda imagens, full_page=True: [resultado], dpi=72).blocos
    return bloco.falha


def _cobertura(objeto: ObjetoGeometrico, blocos: tuple[BlocoOCR, ...]) -> str:
    """O que cobre um objeto sem conteúdo, pela geometria: nenhum bloco,
    bloco pulado pelo OCR, bloco `Table`, bloco vazio ou com falha. Mesmo
    predicado da reconciliação (sobreposição com área maior que zero): um
    objeto de altura zero — uma régua roteada ao OCR — nunca é coberto."""
    from pdf_extractor.fase2.reconciliacao import _sobrepoe

    cobrem = [b for b in blocos if _sobrepoe(objeto.bbox, b.bbox)]
    if not cobrem:
        return "nenhum bloco"
    tipos = set()
    for b in cobrem:
        if b.skipped:
            tipos.add(f"pulado ({b.rotulo})")
        elif b.rotulo == "Table":
            tipos.add("Table")
        elif not b.conteudo:
            tipos.add(f"vazio ou com falha ({b.rotulo})")
        else:
            tipos.add(f"utilizável ({b.rotulo})")
    return " + ".join(sorted(tipos))


def _fase1_de_producao(nome: str) -> list[list[ObjetoGeometrico]]:
    """`mapear_geometria` (com o detector do Surya, em CPU), em cache fora do
    repositório: o manual leva ~10 min. O sufixo `_linhas` marca a Fase 1
    da frente A2 em diante (texto nativo com `linhas`): um pickle anterior
    seria lido sem elas, e a reconciliação cairia em silêncio no caminho
    "bloco sem linhas" (achado da revisão da frente A2)."""
    from pdf_extractor.fase1.orquestrador import mapear_geometria

    cache = Path(tempfile.gettempdir()) / "pdf_extractor_validacao" / f"fase1_producao_{nome}_linhas.pkl"
    cache.parent.mkdir(exist_ok=True)
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    inicio = time.perf_counter()
    paginas = mapear_geometria(PDFS_DA_COLETA[nome])
    cache.write_bytes(pickle.dumps(paginas))
    print(f"  ({nome}: Fase 1 de produção em {time.perf_counter() - inicio:.0f} s, guardada em {cache})")
    return paginas


def parte_a4() -> None:
    _cabecalho("PARTE A4 — falha do bloco do OCR propagada; detector de loop sobre o texto sem tags")
    coletas = {nome: carregar_coleta(nome) for nome in ("do", "manual", "cinco")}
    if not all(coletas.values()):
        print("OCR real não gravado: rode scripts/coletar_ocr_real.py na máquina canônica.")
        return
    blocos_reais = [
        (nome, int(indice) + 1, bloco)
        for nome, coleta in coletas.items()
        for indice, registro in coleta.items()
        for bloco in registro["blocos"]
    ]
    print(
        f"OCR real gravado: {sum(len(c) for c in coletas.values())} páginas, {len(blocos_reais)} blocos; "
        f"com erro: {sum(b['error'] for *_, b in blocos_reais)}; "
        f"páginas sem bloco: {sum(1 for c in coletas.values() for r in c.values() if not r['blocos'])}; "
        f"páginas com regeneração ou modo bloco: "
        f"{sum(1 for c in coletas.values() for r in c.values() if any('regenerat' in m or 'fallback' in m for m in r['mensagens']))}"
    )

    print()
    print("(1) Detector de loop (`detect_repeat_token` do Surya) por variante do texto testado:")
    com_html = [(n, p, b) for n, p, b in blocos_reais if b["html"] and not b["error"]]
    for variante, funcao in VARIANTES_DO_DETECTOR.items():
        positivos = [(n, p, b["label"]) for n, p, b in com_html if _em_loop(b["html"], funcao)]
        print(f"  {variante:30s} {len(positivos)} de {len(com_html)} blocos reais {positivos or ''}")
    tabela_p47 = next(b["html"] for b in coletas["manual"]["46"]["blocos"] if b["label"] == "Table")
    print()
    print("  casos montados (True = vira LOOP e o bloco inteiro é descartado):")
    print("  (colunas: as variantes acima, e `ocr_pagina` como ficou — HTML ou texto sem tags nem espaço, com a guarda)")
    print(f"  {'':30s}" + "".join(f"{v[:14]:>15s}" for v in VARIANTES_DO_DETECTOR) + f"{'PRODUÇÃO':>12s}")
    for caso, conteudo in _casos_do_detector(tabela_p47).items():
        print(
            f"  {caso:30s}"
            + "".join(f"{str(_em_loop(conteudo, f)):>15s}" for f in VARIANTES_DO_DETECTOR.values())
            + f"{str(_falha_de_ocr_pagina(conteudo) is not None):>12s}"
        )
    em_producao = [(n, p, b["label"]) for n, p, b in com_html if _falha_de_ocr_pagina(b["html"]) is not None]
    print(f"  produção sobre os {len(com_html)} blocos reais: {len(em_producao)} em loop {em_producao or ''}")

    print()
    print("(2) Falhas dos objetos da Fase 2 com o OCR real (Fase 1 de produção, OCR gravado traduzido por")
    print("    `ocr_pagina`, reconciliação): tipo, mensagem e o que cobre o objeto.")
    for nome in ("cinco", "do", "manual"):
        doc = fitz.open(PDFS_DA_COLETA[nome])
        contagem: dict[tuple[str, str, str], list[int]] = {}
        for indice, objetos in enumerate(_fase1_de_producao(nome)):
            pagina = doc[indice]
            roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
            for roteado in roteados:
                if roteado.roteamento is Roteamento.PARSER_TABELA:
                    reconstruir_ou_registrar_falha(roteado, indice)
            pixmap = pagina.get_pixmap(dpi=DPI_OCR)
            imagem = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            resultado = ocr_pagina(imagem, indice, PreditorGravado(coletas[nome][str(indice)]), dpi=DPI_OCR)
            finais, _ = reconciliar_pagina(indice, roteados, resultado)
            for objeto in finais:
                for falha in objeto.falhas:
                    chave = (falha.tipo.name, falha.mensagem, _cobertura(objeto, resultado.blocos))
                    contagem.setdefault(chave, []).append(indice + 1)
        doc.close()
        print()
        print(f"  {PDFS_DA_COLETA[nome].name}:")
        for (tipo, mensagem, cobertura), paginas in sorted(contagem.items(), key=lambda kv: -len(kv[1])):
            print(f"    {len(paginas):3d} × {tipo} sob {cobertura} — p. {sorted(set(paginas))}")
            print(f"          mensagem: {mensagem}")

    print()
    print("(3) Propagação da falha do OCR, pela reconciliação até o marcador do item 10 da Fase 3 (nenhum caso real:")
    print("    nenhum bloco do corpus voltou com erro).")
    print()
    print("  (a) Com o RecognitionPredictor real e o cliente roteirizado da Parte E; um glifo sob o bloco do")
    print("      layout (20–380 pt) e um fora dele:")
    espera_original = openai_client.time
    openai_client.time = SimpleNamespace(sleep=lambda segundos: None)
    try:
        for nome, roteiros in ROTEIROS_DO_OCR:
            gerenciador = _GerenciadorComClienteReal(_ClientePorTipoDePedido(roteiros))
            resultado = ocr_pagina(_pagina_com_linhas(), 0, RecognitionPredictor(gerenciador), dpi=72)
            glifos = [_glifo(BoundingBox(100, 100, 110, 110)), _glifo(BoundingBox(385, 385, 395, 395))]
            finais, falhas = reconciliar_pagina(0, [ObjetoRoteado(g, Roteamento.ABSORVIDO_OCR) for g in glifos], resultado)
            print()
            print(f"    {nome}")
            print(
                f"      blocos: {len(resultado.blocos)}, com falha: {sum(b.falha is not None for b in resultado.blocos)}; "
                f"falha da página: {'sim' if resultado.falha_da_pagina else 'não'}"
            )
            _mostrar_objetos_finais(finais, falhas)
    finally:
        openai_client.time = espera_original

    print()
    print("  (b) Página montada, sem servidor:")
    caixa_erro = BoundingBox(40, 40, 300, 80)
    caixa_bom = BoundingBox(200, 40, 400, 80)
    caixa_loop = BoundingBox(38, 118, 502, 152)
    caixa_sozinho = BoundingBox(40, 200, 300, 220)
    blocos = (
        BlocoOCR(caixa_erro, "Text", None, False, falha=FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 4, 0, caixa_erro, "bloco 'Text' retornou com error=True")),
        BlocoOCR(caixa_bom, "Text", "<p>lido pelo bloco bom</p>", False),
        BlocoOCR(caixa_loop, "SectionHeader", None, False, falha=FalhaRegistrada(TipoFalha.LOOP, None, 0, caixa_loop, "texto do bloco 'SectionHeader', sem as tags, em loop de repetição")),
        BlocoOCR(caixa_sozinho, "Text", None, False, falha=FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 4, 0, caixa_sozinho, "bloco 'Text' retornou com error=True")),
        BlocoOCR(BoundingBox(40, 300, 200, 400), "Picture", None, True),
        BlocoOCR(BoundingBox(300, 300, 560, 500), "Table", "<table><tr><td>a</td></tr></table>", False),
    )
    paragrafo = ObjetoGeometrico(
        bbox=BoundingBox(40, 120, 500, 150), tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.NATIVO, conteudo="1. TÍTULO NATIVO"
    )
    roteados = [
        ObjetoRoteado(_glifo(BoundingBox(50, 50, 60, 60)), Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(_glifo(BoundingBox(70, 50, 80, 60)), Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(_glifo(BoundingBox(250, 50, 260, 60)), Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(paragrafo, Roteamento.NENHUMA),
        ObjetoRoteado(_glifo(BoundingBox(100, 350, 110, 360)), Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(_glifo(BoundingBox(400, 400, 410, 410)), Roteamento.ABSORVIDO_OCR),
        ObjetoRoteado(_glifo(BoundingBox(580, 700, 590, 710)), Roteamento.ABSORVIDO_OCR),
    ]
    print("      blocos: 'Text' com erro (40–300 × 40–80) sobre dois glifos e sobre um terceiro (250) que o bloco")
    print("      bom (200–400) também cobre; 'SectionHeader' em loop sobre um título nativo; 'Text' com erro sem nada")
    print("      por baixo; 'Picture' pulado, 'Table' e nenhum bloco, cada um sobre um glifo.")
    finais, falhas = reconciliar_pagina(0, roteados, ResultadoOCRPagina(blocos))
    _mostrar_objetos_finais(finais, falhas)


def _glifo(bbox: BoundingBox) -> ObjetoGeometrico:
    return ObjetoGeometrico(bbox=bbox, tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)


def _mostrar_objetos_finais(finais: list[ObjetoGeometrico], falhas: list[FalhaRegistrada]) -> None:
    anexadas = {id(f) for objeto in finais for f in objeto.falhas}
    for objeto in finais:
        b = objeto.bbox
        caixa = f"({b.x0:.0f}, {b.y0:.0f}, {b.x1:.0f}, {b.y1:.0f})"
        if objeto.falhas:
            [falha] = objeto.falhas
            print(f"      objeto {caixa}, {objeto.glifos_absorvidos} glifo(s), rótulo {objeto.rotulo_semantico}: {serializar_falha(objeto)}")
            print(f"        {falha.tipo.name}, tentativas {falha.tentativas}; mensagem: {falha.mensagem}")
        else:
            print(f"      objeto {caixa}, {objeto.proveniencia.value}, rótulo {objeto.rotulo_semantico}: {objeto.conteudo}")
    sozinhas = [f for f in falhas if id(f) not in anexadas]
    print(
        f"      lista do documento: {len(falhas)} falha(s), {len({id(f) for f in falhas})} distinta(s); "
        f"{len(sozinhas)} sem objeto: {[(f.tipo.name, f.mensagem) for f in sozinhas]}"
    )


def parte_c() -> None:
    from pdf_extractor.fase2.orquestrador import classificar_e_extrair
    from pdf_extractor.fase3.ordem_leitura import e_no_de_leitura

    _cabecalho("PARTE C — grade não reconstruível registra ERRO_FERRAMENTA (orquestrador, item 7 da Fase 2)")

    print("(1) Tabelas do corpus: quantas a classificação manda ao parser e quantas saem sem estrutura.")
    print("    Sem modelo (introspecção nativa, sem o detector do Surya):")
    total = sem_estrutura = 0
    for nome, caminho in CORPUS.items():
        if caminho == CAMINHO_SAIDA_PADRAO and not caminho.exists():
            gerar_pdf_tabela_continuada(caminho)
        doc = fitz.open(caminho)
        tabelas = falhas = 0
        for numero, pagina in enumerate(doc):
            objetos = fundir_nativo_e_visual(introspectar_pagina_nativa(pagina), [])
            for roteado in classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]):
                if roteado.roteamento is Roteamento.PARSER_TABELA:
                    tabelas += 1
                    falhas += reconstruir_ou_registrar_falha(roteado, numero) is not None
        doc.close()
        total += tabelas
        sem_estrutura += falhas
        print(f"      {nome:32s} {tabelas:3d} tabela(s), {falhas} sem estrutura")
    print("    Com a Fase 1 de produção (detector do Surya, em cache):")
    for nome in ("cinco", "do", "manual"):
        doc = fitz.open(PDFS_DA_COLETA[nome])
        tabelas = falhas = 0
        for indice, (objetos, pagina) in enumerate(zip(_fase1_de_producao(nome), doc)):
            for roteado in classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()]):
                if roteado.roteamento is Roteamento.PARSER_TABELA:
                    tabelas += 1
                    falhas += reconstruir_ou_registrar_falha(roteado, indice) is not None
        doc.close()
        total += tabelas
        sem_estrutura += falhas
        print(f"      {PDFS_DA_COLETA[nome].name:32s} {tabelas:3d} tabela(s), {falhas} sem estrutura")
    print(
        f"    {total} reconstruções (o DO e o manual contados pelas duas Fases 1; 38 tabelas distintas), "
        f"{sem_estrutura} sem estrutura — pela rota normal, `forma_grade` aceita a grade pelo mesmo"
        " `_calcular_grade` da reconstrução, com ao menos três fronteiras em cada direção."
    )

    print()
    print("(2) A rota pela qual o caso é alcançável: uma `TABELA_NATIVA` (tipo que a Fase 1 nunca emite) numa")
    print("    página sem traço nenhum, por `classificar_e_extrair` com OCR e VLM falsos, até o Markdown da Fase 3.")
    caminho = Path(tempfile.gettempdir()) / "pdf_extractor_validacao" / "pagina_sem_tracos.pdf"
    caminho.parent.mkdir(exist_ok=True)
    doc = fitz.open()
    doc.new_page(width=200, height=200)
    doc.save(caminho)
    doc.close()
    tabela_nativa = ObjetoGeometrico(
        bbox=BoundingBox(10, 10, 150, 150), tipo_preliminar=TipoObjeto.TABELA_NATIVA, origem=Origem.NATIVO
    )
    ocr_sem_blocos = lambda imagens, full_page=True: [PageOCRResult(blocks=[], image_bbox=[0, 0, 1, 1])]  # noqa: E731
    [[final]], falhas = classificar_e_extrair([[tabela_nativa]], caminho, ocr_sem_blocos, SimpleNamespace())
    print(
        f"    objeto final: estrutura {final.estrutura_tabela}, proveniência {final.proveniencia.value}, "
        f"falhas {[(f.tipo.name, f.tentativas, f.mensagem) for f in final.falhas]}"
    )
    print(f"    lista do documento: {[(f.tipo.name, f.mensagem) for f in falhas]}")
    print(f"    nó de leitura na Fase 3: {e_no_de_leitura(final)}; Markdown: {serializar_falha(final)}")
    sem_falha = dataclasses.replace(final, falhas=[])
    print(
        f"    o mesmo objeto sem a falha (como saía antes da frente C): nó de leitura {e_no_de_leitura(sem_falha)}"
        " — a ordem de leitura o descartava e o Markdown não tinha nada no lugar dele."
    )

    print()
    print("(3) A reconciliação recusa tabela sem estrutura e sem falha (quem monta a página chamou")
    print("    `reconstruir_tabela` direto, em vez de `reconstruir_ou_registrar_falha`):")
    sem_registro = ObjetoGeometrico(
        bbox=BoundingBox(10, 10, 150, 150), tipo_preliminar=TipoObjeto.TABELA_NATIVA, origem=Origem.NATIVO
    )
    try:
        reconciliar_pagina(0, [ObjetoRoteado(sem_registro, Roteamento.PARSER_TABELA)], ResultadoOCRPagina(()))
        print("    (aceitou — inesperado)")
    except ValueError as erro:
        print(f"    ValueError: {erro}")


def _linhas_da_grade(estrutura) -> list[str]:
    linhas = []
    for indice in range(estrutura.n_linhas):
        celulas = sorted((c for c in estrutura.celulas if c.linha == indice), key=lambda c: c.coluna)
        partes = []
        for c in celulas:
            marca = f"{c.coluna}" + (f"+{c.colspan}" if c.colspan > 1 else "") + (f"^{c.rowspan}" if c.rowspan > 1 else "")
            texto = " ".join(html.unescape(_TAG_HTML.sub(" ", c.conteudo or "")).split())
            partes.append(f"[{marca}] {texto}" if texto else f"[{marca}]")
        linhas.append(f"L{indice:02d}: " + (" | ".join(partes) if partes else "(sem célula ancorada)"))
    return linhas


def parte_a2() -> None:
    from pdf_extractor.fase2.reconciliacao import _repartir_texto_nativo, _unidades

    _cabecalho("PARTE A2 — repartição do texto nativo por célula (reconciliação, item 5 da Fase 2)")

    print("\n----- (1) por página com tabela: células com conteúdo, blocos repartidos e textos soltos sobre a grade\n")
    resultados = {}
    for nome in ("manual (48 p.)", "sintético de tabela continuada", "sintético da Fase 1"):
        caminho = CORPUS[nome]
        if caminho == CAMINHO_SAIDA_PADRAO and not caminho.exists():
            gerar_pdf_tabela_continuada(caminho)
        doc = fitz.open(caminho)
        paginas_finais = []
        totais = {"inteiros": 0, "com parte fora": 0, "atravessados": 0, "linhas": 0, "palavras": 0}
        for numero, pagina in enumerate(doc):
            objetos = fundir_nativo_e_visual(introspectar_pagina_nativa(pagina), [])
            roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
            tabelas = [r for r in roteados if r.roteamento is Roteamento.PARSER_TABELA]
            for roteado in tabelas:
                reconstruir_ou_registrar_falha(roteado, numero)
            nativos = [r.objeto for r in roteados if r.roteamento is Roteamento.NENHUMA and r.objeto.conteudo and r.objeto.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO]
            estruturas = [r.objeto.estrutura_tabela for r in tabelas]
            celulas = [(i, j, c) for i, e in enumerate(estruturas) if e for j, c in enumerate(e.celulas)]
            reparticao = _repartir_texto_nativo(estruturas, nativos)
            envoltorias = [_envoltoria(r.objeto) for r in tabelas if r.objeto.estrutura_tabela]
            atravessados = [
                n.conteudo for n in nativos
                if any(_toca(n.bbox, e) for e in envoltorias) and celulas and _unidades(n, celulas) is None
            ]
            remanescentes = {id(n): n for n in nativos if id(n) in reparticao.remanescentes}
            for unidades in (u for blocos in reparticao.por_celula.values() for _, u in blocos):
                for unidade in unidades:
                    totais["palavras" if unidade.palavra else "linhas"] += 1
            finais, _ = reconciliar_pagina(numero, roteados, ResultadoOCRPagina(()))
            paginas_finais.append(finais)
            if not tabelas:
                continue
            totais["inteiros"] += len(reparticao.consumidos)
            totais["com parte fora"] += len(remanescentes)
            totais["atravessados"] += len(atravessados)
            soltos = [
                o for o in finais
                if o.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO and o.conteudo and any(_toca(o.bbox, e) for e in envoltorias)
            ]
            com_conteudo = sum(1 for r in tabelas if r.objeto.estrutura_tabela for c in r.objeto.estrutura_tabela.celulas if c.conteudo)
            if nome != "sintético de tabela continuada":
                print(
                    f"{nome} p.{numero + 1}: {com_conteudo} célula(s) com conteúdo; {len(reparticao.consumidos)} bloco(s) "
                    f"inteiro(s) nas células, {len(remanescentes)} com parte fora, {len(atravessados)} atravessado(s) "
                    f"por divisória; {len(soltos)} texto(s) solto(s) sobre a grade"
                    + "".join(f"\n      solto: {html.unescape(_TAG_HTML.sub(' ', o.conteudo)).strip()[:60]!r}" for o in soltos)
                )
        doc.close()
        resultados[nome] = paginas_finais
        print(
            f"  {nome}, total: {totais['inteiros']} bloco(s) inteiro(s) nas células, {totais['com parte fora']} com parte fora, "
            f"{totais['atravessados']} atravessado(s); unidades nas células: {totais['linhas']} linha(s), {totais['palavras']} palavra(s)\n"
        )

    print("----- (2) checklist G1, p.43: as primeiras linhas da grade, já repartidas ([coluna+colspan^rowspan] texto)\n")
    tabela_p43 = next(o for o in resultados["manual (48 p.)"][42] if o.estrutura_tabela)
    for linha in _linhas_da_grade(tabela_p43.estrutura_tabela)[:12]:
        print(f"  {linha[:150]}")

    print("\n----- (3) ligações do item 6 da Fase 3\n")
    ordenadas = {}
    for nome in ("manual (48 p.)", "sintético de tabela continuada"):
        ordenadas_doc, continuidades = _corpo_ordenado(resultados[nome])
        ordenadas[nome] = (ordenadas_doc, continuidades)
        indice_por_id = {id(o): n for n, pagina in enumerate(ordenadas_doc) for o in pagina}
        descricao = ", ".join(
            f"p.{indice_por_id[id(c.anterior)] + 1}→p.{indice_por_id[id(c.continuacao)] + 1} ({c.linhas_cabecalho_repetidas} repetida(s))"
            for c in continuidades
        )
        print(f"{nome}: {len(continuidades)} ligação(ões): {descricao}")

    print("\n----- (4) Markdown de tabelas do manual (item 8 da Fase 3)")
    ordenadas_manual, continuidades_manual = ordenadas["manual (48 p.)"]
    _mostrar_tabela("manual, Anexo D (p.40)", ordenadas_manual, 39, continuidades_manual)
    _mostrar_tabela("manual, checklist G1 cortado entre as páginas 43 e 44", ordenadas_manual, 42, continuidades_manual)
    _mostrar_tabela("manual, cronograma em paisagem (p.47)", ordenadas_manual, 46, continuidades_manual)


def _palavras_do_html(conteudo: str | None) -> int:
    return len(html.unescape(_TAG_HTML.sub(" ", conteudo or "")).split())


def _folga(dentro_de: BoundingBox, ponto: tuple[float, float]) -> float:
    """Menor distância do ponto às bordas da caixa; negativa se fora."""
    x, y = ponto
    return min(x - dentro_de.x0, dentro_de.x1 - x, y - dentro_de.y0, dentro_de.y1 - y)


def _censo_dos_table(nome: str, indice: int, roteados: list[ObjetoRoteado], resultado: ResultadoOCRPagina) -> list[str]:
    """A decisão de `_destino_dos_blocos_table` para cada bloco `Table` da
    página, sobre uma cópia (a reconciliação escapa e preenche no lugar)."""
    from pdf_extractor.fase2 import reconciliacao as rec

    tables = [b for b in resultado.blocos if rec._e_bloco_de_tabela(b) and not b.skipped and b.conteudo]
    if not tables:
        return []
    copia = copy.deepcopy(roteados)
    tabelas = [r for r in copia if r.roteamento is Roteamento.PARSER_TABELA]
    nativos = rec._textos_nativos(copia)
    rec._escapar_texto_nativo(nativos)
    reparticao = rec._repartir_texto_nativo([r.objeto.estrutura_tabela for r in tabelas], nativos)
    grades = []
    for i, r in enumerate(tabelas):
        if r.objeto.estrutura_tabela is not None:
            r.objeto.estrutura_tabela = rec._estrutura_preenchida(i, r.objeto.estrutura_tabela, reparticao)
            grades.append(r.objeto)
    destino = rec._destino_dos_blocos_table(resultado.blocos, grades)
    absorvidos = [r.objeto for r in copia if r.roteamento is Roteamento.ABSORVIDO_OCR]
    linhas = []
    for bloco in tables:
        k = resultado.blocos.index(bloco)
        correspondentes = []
        for grade in grades:
            envoltoria = rec._envoltoria_das_celulas(grade.estrutura_tabela)
            if rec._corresponde(bloco, envoltoria):
                com_texto = sum(1 for c in grade.estrutura_tabela.celulas if c.conteudo)
                correspondentes.append(
                    f"{grade.estrutura_tabela.n_linhas}×{grade.estrutura_tabela.n_colunas} com {com_texto} célula(s) com texto "
                    f"(folga {_folga(envoltoria, rec._centro(bloco.bbox)):+.1f} / {_folga(bloco.bbox, rec._centro(envoltoria)):+.1f} pt)"
                )
        if id(bloco) in destino.descartados:
            decisao = "descartado"
        elif k in destino.grades_do_bloco:
            decisao = f"substitui {len(destino.grades_do_bloco[k])} grade(s), inteiro"
        elif k in destino.inteiros:
            decisao = "inteiro, ao lado das grades"
        else:
            decisao = "bloco como os outros"
        sob_nativo = [n for n in nativos if rec._sobrepoe(n.bbox, bloco.bbox)]
        lidos = sum(alinhamento_texto.bloco_le_o_texto(bloco.conteudo, n.conteudo) for n in sob_nativo)
        b = bloco.bbox
        linhas.append(
            f"  {nome} p.{indice + 1} {bloco.rotulo} ({b.x0:.0f}, {b.y0:.0f}, {b.x1:.0f}, {b.y1:.0f}), {_palavras_do_html(bloco.conteudo)} palavras: "
            f"grade {', '.join(correspondentes) or 'nenhuma'}; {len(sob_nativo)} texto(s) nativo(s) sob ele ({lidos} lido(s)), "
            f"{sum(rec._sobrepoe(a.bbox, b) for a in absorvidos)} absorvido(s) → {decisao.upper()}"
        )
    return linhas


def _reivindicacoes_divergentes(roteados: list[ObjetoRoteado], resultado: ResultadoOCRPagina) -> int:
    """Absorvidos em que o primeiro bloco na ordem do OCR que toca (a regra
    mantida) e o de maior fração contida (a da anatomia) divergem."""
    from pdf_extractor.fase2 import reconciliacao as rec

    uteis = [(k, b) for k, b in enumerate(resultado.blocos) if not b.skipped and b.conteudo and b.rotulo != "Table"]
    divergentes = 0
    for r in roteados:
        if r.roteamento is not Roteamento.ABSORVIDO_OCR:
            continue
        tocam = [(k, b) for k, b in uteis if rec._sobrepoe(r.objeto.bbox, b.bbox)]
        if len(tocam) < 2:
            continue
        area = rec._area(r.objeto.bbox)
        maior = max(tocam, key=lambda kb: (rec._area_de_sobreposicao(r.objeto.bbox, kb[1].bbox) / area, -kb[0]))
        divergentes += maior[0] != tocam[0][0]
    return divergentes


def parte_a1() -> None:
    from pdf_extractor.fase2.descricao import _consolidar_imagens_adjacentes
    from pdf_extractor.fase3.ordem_leitura import ordenar_pagina
    from scripts.validar_ordem_leitura import discordancia, referencia_ocr

    _cabecalho("PARTE A1 — bloco Table do OCR sem grade nossa vira conteúdo (reconciliação, item 5 da Fase 2)")
    coletas = {nome: carregar_coleta(nome) for nome in ("do", "manual", "cinco")}
    if not all(coletas.values()):
        print("OCR real não gravado: rode scripts/coletar_ocr_real.py na máquina canônica.")
        return

    finais_por_doc: dict[str, list[tuple[list[ObjetoGeometrico], list[FalhaRegistrada], ResultadoOCRPagina]]] = {}
    censo: list[str] = []
    divergencias: dict[str, int] = {}
    for nome in ("do", "manual", "cinco"):
        doc = fitz.open(PDFS_DA_COLETA[nome])
        finais_por_doc[nome] = []
        divergencias[nome] = 0
        for indice, (objetos, pagina) in enumerate(zip(_fase1_de_producao(nome), doc)):
            roteados = classificar_pagina(objetos, [BoundingBox(*d["rect"]) for d in pagina.get_drawings()])
            for roteado in roteados:
                if roteado.roteamento is Roteamento.PARSER_TABELA:
                    reconstruir_ou_registrar_falha(roteado, indice)
            pixmap = pagina.get_pixmap(dpi=DPI_OCR)
            imagem = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            resultado = ocr_pagina(imagem, indice, PreditorGravado(coletas[nome][str(indice)]), dpi=DPI_OCR)
            censo.extend(_censo_dos_table(nome, indice, roteados, resultado))
            divergencias[nome] += _reivindicacoes_divergentes(roteados, resultado)
            finais, falhas = reconciliar_pagina(indice, roteados, resultado)
            finais_por_doc[nome].append((finais, falhas, resultado))
        doc.close()

    print("(1) Os blocos de tabela do OCR real (rótulo `Table` ou HTML que começa por `<table>`) e a decisão de cada")
    print("    um (grade que ele lê, com a folga das duas")
    print("    condições do critério — centro do bloco na envoltória / centro da envoltória no bloco):")
    for linha in censo:
        print(linha)

    print()
    print("(2) Totais por documento, com o OCR real e a Fase 1 de produção:")
    for nome, paginas in finais_por_doc.items():
        objetos = [o for finais, _, _ in paginas for o in finais]
        falhas = [f for _, falhas, _ in paginas for f in falhas]
        tabelas_ocr = [o for o in objetos if o.proveniencia is Proveniencia.OCR and o.conteudo and "<table" in o.conteudo]
        print(
            f"    {PDFS_DA_COLETA[nome].name}: {len(objetos)} objetos; {sum(f.tipo is TipoFalha.VAZIO for f in falhas)} VAZIO "
            f"({sum(f.tipo is TipoFalha.VAZIO and 'descartado na reconciliação' in f.mensagem for f in falhas)} sob bloco de tabela descartado); "
            f"{sum(o.estrutura_tabela is not None for o in objetos)} grade(s); {len(tabelas_ocr)} tabela(s) do OCR; "
            f"{sum(_palavras_do_html(o.conteudo) for o in objetos if o.proveniencia is Proveniencia.OCR)} palavras de OCR"
        )

    print()
    print("(3) Diário Oficial: as tabelas do OCR no Markdown (item 7 da Fase 3, primeiras linhas) e a ordem de leitura")
    print("    (item 5 da Fase 3) contra a ordem dos blocos do OCR, por página:")
    for indice, (finais, _, resultado) in enumerate(finais_por_doc["do"]):
        imagens = [o for o in finais if o.tipo_preliminar is TipoObjeto.IMAGEM]
        pagina = [o for o in finais if o.tipo_preliminar is not TipoObjeto.IMAGEM] + list(_consolidar_imagens_adjacentes(imagens))
        ordem = ordenar_pagina(pagina)
        ruins, pares, _ = discordancia(referencia_ocr(ordem, resultado.blocos), len(ordem))
        print(f"\n  p.{indice + 1}: {len(ordem)} nós, {ruins}/{pares} pares fora da ordem do OCR")
        for objeto in finais:
            if objeto.proveniencia is Proveniencia.OCR and objeto.conteudo and "<table" in objeto.conteudo:
                b = objeto.bbox
                markdown = html_para_markdown(objeto.conteudo)
                print(
                    f"    tabela do OCR ({b.x0:.0f}, {b.y0:.0f}, {b.x1:.0f}, {b.y1:.0f}), origem {objeto.origem.value}, "
                    f"{objeto.glifos_absorvidos} glifo(s); Markdown com {len(markdown.splitlines())} linha(s):"
                )
                for linha in markdown.splitlines()[:6]:
                    print(f"      {linha[:150]}{' …' if len(linha) > 150 else ''}")

    print()
    print("(4) Manual: o quadro de uma coluna da p.41 e a região órfã da p.47 (objetos no alto da p.41; de OCR na p.47):")
    finais_41 = finais_por_doc["manual"][40][0]
    for objeto in sorted((o for o in finais_41 if o.bbox.y1 < 125), key=lambda o: o.bbox.y0):
        marca = f"falha {objeto.falhas[0].tipo.name}" if objeto.falhas else f"{_palavras_do_html(objeto.conteudo)} palavras"
        print(
            f"    p.41 ({objeto.bbox.x0:.0f}, {objeto.bbox.y0:.0f}): {objeto.proveniencia.value if objeto.proveniencia else '-'}, "
            f"rótulo {objeto.rotulo_semantico}, {objeto.glifos_absorvidos} glifo(s), {marca} "
            f"{html.unescape(_TAG_HTML.sub(' ', objeto.conteudo or '')).strip()[:50]!r}"
        )
    de_ocr_47 = [o for o in finais_por_doc["manual"][46][0] if o.proveniencia is Proveniencia.OCR and o.conteudo]
    print(f"    p.47: {len(de_ocr_47)} objeto(s) de OCR {[_TAG_HTML.sub('', o.conteudo)[:50] for o in de_ocr_47]}")

    print()
    print("(5) Regra de reivindicação: absorvidos em que o primeiro bloco na ordem do OCR (mantida) e o de maior")
    print(f"    fração contida (da anatomia, recusada) divergem: {divergencias}")

    print()
    print("(6) Página montada com as regras sem caso no corpus, até o Markdown (itens 5, 7, 8 e 10 da Fase 3):")
    tabela_ocr = "<table><tr><td>Programa</td><td>Valor</td></tr><tr><td>10.3001</td><td>666.132,25</td></tr></table>"

    def grade_roteada(colunas: list[float], linhas: list[float]) -> ObjetoRoteado:
        from pdf_extractor.modelos import CelulaTabela, EstruturaTabela

        celulas = tuple(
            CelulaTabela(linha=i, coluna=j, bbox=BoundingBox(colunas[j], linhas[i], colunas[j + 1], linhas[i + 1]))
            for i in range(len(linhas) - 1) for j in range(len(colunas) - 1)
        )
        vetor = _glifo(BoundingBox(colunas[0], linhas[0], colunas[-1], linhas[-1]))
        vetor.estrutura_tabela = EstruturaTabela(n_linhas=len(linhas) - 1, n_colunas=len(colunas) - 1, celulas=celulas)
        return ObjetoRoteado(vetor, Roteamento.PARSER_TABELA)

    def texto(caixa: BoundingBox, conteudo: str) -> ObjetoRoteado:
        objeto = ObjetoGeometrico(bbox=caixa, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.NATIVO, conteudo=conteudo)
        return ObjetoRoteado(objeto, Roteamento.NENHUMA)

    falhada = ObjetoRoteado(_glifo(BoundingBox(320, 140, 580, 200)), Roteamento.PARSER_TABELA)
    reconstruir_ou_registrar_falha(falhada, 0)
    roteados = [
        grade_roteada([20, 100, 180], [20, 40, 60]), ObjetoRoteado(_glifo(BoundingBox(30, 45, 60, 55)), Roteamento.ABSORVIDO_OCR),
        texto(BoundingBox(20, 8, 180, 16), "Quadro de Programa e Valor"),
        grade_roteada([220, 300, 380], [20, 40, 60]),
        grade_roteada([420, 500, 580], [20, 40, 60]), texto(BoundingBox(425, 24, 450, 36), "Item"),
        ObjetoRoteado(_glifo(BoundingBox(520, 45, 540, 55)), Roteamento.ABSORVIDO_OCR),
        texto(BoundingBox(20, 100, 280, 115), "Texto nativo vizinho"),
        texto(BoundingBox(320, 100, 580, 115), "Texto nativo à direita"),
        texto(BoundingBox(20, 140, 280, 152), "Programa Valor"),
        falhada,
        grade_roteada([20, 150, 280], [220, 250, 280]),
        grade_roteada([320, 450, 580], [220, 240, 260]), texto(BoundingBox(325, 224, 380, 236), "Programa"),
        grade_roteada([320, 450, 580], [265, 275, 285]),
        grade_roteada([20, 150, 280], [300, 320, 340]),
    ]
    blocos = (
        BlocoOCR(BoundingBox(18, 15, 182, 62), "Table", tabela_ocr, False),
        BlocoOCR(BoundingBox(218, 15, 382, 62), "Table", "<table><tr><td></td><td>-</td></tr><tr><td>...</td><td></td></tr></table>", False),
        BlocoOCR(BoundingBox(418, 15, 582, 62), "Table", tabela_ocr, False),
        BlocoOCR(BoundingBox(20, 70, 280, 105), "Table", "<table><tr><td>Anexo</td><td>Quantidade</td></tr><tr><td>II</td><td>12</td></tr></table>", False),
        BlocoOCR(BoundingBox(320, 70, 580, 103), "SectionHeader", "<h2>2. ENCERRAMENTO</h2>", False),
        BlocoOCR(BoundingBox(20, 140, 280, 180), "Table", tabela_ocr, False),
        BlocoOCR(BoundingBox(320, 140, 580, 200), "Table", "<table><tr><td>Total</td><td>12</td></tr></table>", False),
        BlocoOCR(BoundingBox(20, 215, 280, 255), "Table", "<table><tr><td>Primeira metade</td></tr></table>", False),
        BlocoOCR(BoundingBox(20, 245, 280, 285), "Table", "<table><tr><td>Segunda metade</td></tr></table>", False),
        BlocoOCR(BoundingBox(318, 215, 582, 287), "Table", tabela_ocr, False),
        BlocoOCR(BoundingBox(18, 295, 282, 342), "Form", "<table><tr><td>Nome:</td><td>Fulano</td></tr></table>", False),
    )
    print("    no alto, três grades com um `Table` cada: vazia com tabela lida (substitui; a caixa do bloco encosta numa")
    print("    legenda nativa com palavras em comum, que não é subtraída), vazia com tabela sem palavra")
    print("    (fica), com texto nativo (descartado; o que só ele leu sai como sobra, com o glifo sob ele); no meio, um `Table` e um título do OCR")
    print("    sobre texto nativo que eles não leem (saem inteiros), um `Table` que lê parte do nativo (sobra achatada) e")
    print("    um sobre a grade não reconstruível (conteúdo ao lado do marcador); embaixo, dois `Table` sobre a mesma")
    print("    grade vazia (a grade vai ao primeiro); à direita, um `Table` sobre uma grade com texto e outra sem (sai")
    print("    inteiro, ao lado das duas); e um `Form` com HTML de tabela sobre uma grade vazia (substitui).")
    finais, falhas = reconciliar_pagina(0, roteados, ResultadoOCRPagina(blocos))
    _mostrar_objetos_finais([o for o in finais if o.estrutura_tabela is None], falhas)
    for objeto in finais:
        if objeto.estrutura_tabela is not None:
            b = objeto.bbox
            print(f"      grade ({b.x0:.0f}, {b.y0:.0f}, {b.x1:.0f}, {b.y1:.0f}): {_linhas_da_grade(objeto.estrutura_tabela)}")
    serializar_pagina(0, finais)


PARTES = {
    "B": parte_b, "A3": parte_a3, "A3S": parte_a3s, "D": parte_d, "E": parte_e, "A4": parte_a4, "C": parte_c, "A2": parte_a2,
    "A1": parte_a1,
}


def main() -> None:
    sem_servidor_local()
    pedidas = [p.upper() for p in sys.argv[1:]] or list(PARTES)
    for parte in pedidas:
        PARTES[parte]()


if __name__ == "__main__":
    main()
