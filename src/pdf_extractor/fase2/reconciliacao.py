"""Reconciliação híbrida da Fase 2 (item 5): funde a saída do OCR (item 4)
e do parser de tabela (item 3) de volta no mapa geométrico da Fase 1.

Princípio único, aplicado a todo lugar que precisa de conteúdo: **preferir
texto nativo já existente (exato, gratuito) e usar o bloco do OCR só para o
que não há nativo por baixo.** "Nativo por baixo" inclui texto nativo com
conteúdo — não só os objetos roteados a `ABSORVIDO_OCR`. A primeira versão
deste módulo só olhava os absorvidos, e um bloco do OCR sobre um parágrafo
nativo virava um segundo objeto com o mesmo texto (achado ao desenhar a
hierarquia de heading da Fase 3; o golden-file da Fase 2 mostrava o
sintoma como um objeto "fantasma" cobrindo a página 2 inteira). Com texto
nativo por baixo, o bloco contribui duas coisas, nenhuma delas o texto:

- **Rótulo semântico e nível de heading, transferidos ao texto nativo.**
  O OCR de página inteira é também um modelo de leiaute: decide
  `SectionHeader`, `Text`, `ListGroup`, `PageHeader` olhando negrito, caixa
  alta, tamanho e posição ao mesmo tempo. Texto nativo coberto pelo bloco
  recebe o rótulo e, se o bloco é `<hN>`, o conteúdo nativo vira `<hN>`
  em vez de `<p>` — texto exato da Fase 1, julgamento do OCR. É a decisão
  do modo híbrido ("o OCR fornece texto e rótulos semânticos; o mapa da
  Fase 1 é a verdade espacial") levada ao texto nativo; antes valia só
  para glifo vetorial. Decidido quando a medição no manual real mostrou
  todos os títulos de seção no tamanho do corpo, só em negrito — ranking
  de tamanho de fonte (Ramo 4 da Fase 3, revisto) não os encontraria.
  Estrutura de lista (`<ul><li>`) e negrito inline não são transferidos:
  estão distribuídos pelo HTML do bloco, e reparti-lo entre N objetos
  nativos é o alinhamento que o DAN-0006 recusou para tabela.
- **A sobra** — o que o OCR leu no bloco e o nativo não explica
  (`alinhamento_texto.sobra_do_ocr`): marcador de lista desenhado como
  vetor não deixa sobra; legenda numa imagem, texto desenhado como contorno
  vetorial ao lado de um parágrafo nativo, carimbo, deixam. Só a sobra
  vira objeto de OCR, nunca o bloco inteiro.

Vagas que precisam de conteúdo, na ordem em que são resolvidas:

1. Célula de tabela (objeto roteado a `PARSER_TABELA`): conteúdo só de
   texto nativo — nunca do bloco `Table` do OCR de página inteira. Ver
   DAN-0006 para o porquê (o bloco `Table` traz uma segmentação de
   linha/coluna própria do VLM, que pode discordar da grade geométrica
   exata do item 3, sobretudo em mescla — sem evidência no corpus de que
   vale a pena resolver esse alinhamento agora). O bloco de tabela do OCR
   (rótulo `Table`, ou HTML que começa por `<table>`) só é descartado
   quando todas as grades nossas que ele lê têm texto nativo; sem grade
   correspondente, é um bloco como os outros; sobre grades sem texto
   nenhum, ele as substitui pelo `<table>` inteiro; sobre uma grade com
   texto e outra sem, sai inteiro ao lado delas (`_destino_dos_blocos_table`;
   frente A1 da reabertura, 2026-12-01 e 2026-12-07). Até então todo bloco `Table` era
   descartado, e o que só o OCR leu numa tabela — o organograma e o
   sumário da p.2 do Diário Oficial, 1.027 palavras; as três tabelas da
   p.3, cujo texto é contorno vetorial fundido à grade — sumia sem falha.
   O texto da região órfã de uma tabela (`EstruturaTabela.orfaos`, item 3:
   a parte da caixa do objeto fora da grade reconstruída) é lido pelo
   caminho geral dos blocos, uma vez: até a frente A1 uma passada própria
   emitia de novo, inteiro, todo bloco que a tocasse, e o título e o
   "Processo:" da p.47 do manual saíam duas vezes.
2. Objeto roteado a `ABSORVIDO_OCR` (glifo vetorial, imagem com texto, ou
   texto nativo/visual sem conteúdo): casa contra os blocos do OCR. Sem
   nativo por baixo do bloco, o conteúdo é o bloco inteiro e a bbox final
   é a união exata dos objetos da Fase 1 contidos nele — nunca a
   estimativa do VLM — porque é isso que a Fase 1 inteira existe para
   fornecer. Com nativo por baixo, o conteúdo é a sobra; sem sobra, o
   absorvido é contado em `glifos_absorvidos` do nativo que representa o
   bloco e não gera objeto; se o bloco não explica palavra nenhuma do
   nativo por baixo, é como se não houvesse nativo, e o bloco sai inteiro
   (frente A1). Bloco sem nenhum objeto da Fase 1 por baixo (texto que só
   o OCR viu) ainda vira objeto, com a bbox do próprio bloco: por
   fidelidade, não descarta.
3. Texto nativo roteado a `NENHUMA`: finalizado no próprio objeto, com o
   rótulo e o nível que algum bloco lhe transferiu.

Um bloco nativo que atravessa células — o PyMuPDF funde num bloco só o
texto da mesma linha de base, e um cabeçalho de tabela inteiro
("Responsável Tarefas Janeiro Fevereiro…") ou "1.1 A contratada…", número
e descrição, chegam assim — é repartido entre elas: cada linha, ou cada
palavra de uma linha que atravessa uma divisória, vai para a célula que
contém o seu centro (`_repartir_texto_nativo`; frente A2 da reabertura,
2026-11-30). Até então a regra era de área: o bloco ia inteiro para a
célula que contivesse 60% dele, ou ficava solto dentro da tabela. Só a
palavra que atravessa uma divisória (grade errada, DAN-0003) deixa o
bloco inteiro de fora.

Texto vira HTML aqui, e só depois de escapado. A Fase 1 entrega texto puro;
o contrato da Fase 2 é HTML (`conteudo` sempre HTML). Os caracteres `<`,
`>` e `&` do texto precisam virar entidades antes que qualquer tag seja
escrita em volta dele — uma vez, na entrada de `reconciliar_pagina`
(`_escapar_texto_nativo`), antes de `_rotular_pelo_bloco` (que escreve
`<hN>` em volta do texto nativo) e do preenchimento das células. Sem
isso, quem lê o HTML depois toma o texto por marcação: sob um `<h2>` do
OCR, o título nativo "Custo < Receita" ganhava um segundo objeto, de OCR,
com a palavra "Receita" (o alinhamento lia `< Receita</h2>` como tag e a
devolvia como sobra), e "Se a<b então c" virava "Se a" na serialização
(item 7 da Fase 3, medido em 2026-10-28). Escapar
dentro de `_normalizar_para_html` não serve: destruiria o `<hN>` já escrito,
e o escape não é idempotente (`&` → `&amp;` → `&amp;amp;`). Pela mesma
razão a sobra é escapada ao virar `<p>`: o alinhamento devolve palavras do
OCR já sem entidades. Mesma regra que `descricao.py` aplica à resposta do
VLM desde 2026-11-04 — texto é texto, a marcação é nossa. Reabertura da
Fase 2, frente A3 (2026-11-07).

O que nenhum bloco leu leva a causa certa (frente A4 da reabertura,
2026-11-17): objeto sob um bloco que o OCR devolveu com erro ou em loop
recebe a falha do bloco, com o tipo e o número de tentativas dele, num
objeto só por bloco; com a página inteira sem bloco, a falha da página;
o `VAZIO` fica para o resto, com a mensagem pelo que cobre o objeto. Até
então tudo virava `VAZIO` com a mensagem "nenhum bloco cobriu esta
região", falsa sob bloco com falha, pulado ou `Table`. Ver
`_consolidar_absorvidos`.

Qual texto nativo um bloco rotula é decidido por **texto**, não por fração
de área (`alinhamento_texto.bloco_le_o_texto`): o bloco explica todas as
palavras do nativo. Geometria entra só como pré-filtro (o nativo toca o
bloco). A primeira versão desta reabertura usava a mesma fração das
células, e a validação contra o manual real a derrubou: a bbox do bloco do
OCR é estimativa do VLM, deslocada até ~12 pt, e uma linha de título tem
~12 pt de altura — "1. APRESENTAÇÃO" ficou com 0,54 de cobertura,
"2. CONCEITOS..." com 0,49, a nota de rodapé com 0,42, e nenhum virou
heading. O título fundido ao parágrafo de baixo (DAN-0002) continua sem
rótulo pelo critério de texto: o bloco `SectionHeader` não explica as
palavras do parágrafo.
"""

from __future__ import annotations

import dataclasses
import re
from collections import Counter
from dataclasses import dataclass, field
from html import escape, unescape

from pdf_extractor.fase1.geometria import PISO_RUIDO_EXTRACAO, sobrepoe_na_horizontal, uniao_bbox
from pdf_extractor.fase2.alinhamento_texto import (
    bloco_le_o_texto,
    explica_alguma_palavra,
    sobra_do_ocr,
    tem_palavra,
)
from pdf_extractor.fase2.classificacao import ObjetoRoteado, Roteamento
from pdf_extractor.modelos import (
    BoundingBox,
    CelulaTabela,
    EstruturaTabela,
    FalhaRegistrada,
    LinhaNativa,
    ObjetoGeometrico,
    Origem,
    PalavraNativa,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)
from pdf_extractor.fase2.ocr import BlocoOCR, ResultadoOCRPagina

# Falha de uma página que o OCR devolveu sem bloco nenhum, quando o critério
# do Surya a deu como em branco mas a Fase 1 mandou objetos dela ao OCR (ver
# `_consolidar_absorvidos`, passo 2; frente A4 da reabertura, 2026-11-24).
MENSAGEM_DE_PAGINA_SEM_BLOCO_COM_OBJETOS = (
    "o OCR devolveu a página sem nenhum bloco, e ela tem objetos roteados ao OCR"
)

_HEADING_HTML = re.compile(r"\s*<h([1-6])\b", re.IGNORECASE)


def _area(bbox: BoundingBox) -> float:
    return max(0.0, bbox.x1 - bbox.x0) * max(0.0, bbox.y1 - bbox.y0)


def _area_de_sobreposicao(a: BoundingBox, b: BoundingBox) -> float:
    x0, y0 = max(a.x0, b.x0), max(a.y0, b.y0)
    x1, y1 = min(a.x1, b.x1), min(a.y1, b.y1)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0)


def _sobrepoe(a: BoundingBox, b: BoundingBox) -> bool:
    return _area_de_sobreposicao(a, b) > 0.0


def _escapar_texto_nativo(nativos: list[ObjetoGeometrico]) -> None:
    """Escapa `<`, `>` e `&` do texto nativo, no próprio objeto, antes de
    qualquer tag ser escrita em volta dele (ver a docstring do módulo).

    Só toca objeto com proveniência ainda não decidida: o escape não é
    idempotente, e a proveniência decidida é o sinal de que este objeto já
    passou pela reconciliação (todo nativo que entra aqui sai com
    `Proveniencia.NATIVA`, inclusive o que virou célula). Aspas ficam como
    estão (`quote=False`): só têm significado dentro de atributo, e o texto
    nunca vai para atributo.

    Deduplica por identidade: a guarda é estado do objeto e só fica
    decidida no fim da reconciliação, então o mesmo objeto repetido na
    lista seria escapado duas vezes na mesma chamada. Nenhum produtor
    repete objeto hoje; a deduplicação custa um conjunto.
    """
    vistos: set[int] = set()
    for nativo in nativos:
        if id(nativo) in vistos:
            continue
        vistos.add(id(nativo))
        if nativo.proveniencia is None and nativo.conteudo:
            nativo.conteudo = escape(nativo.conteudo, quote=False)


def _normalizar_para_html(texto: str) -> str:
    """Embrulha texto nativo em `<p>`, se ainda não for HTML.

    Decisão do contrato de saída (item 1): `conteudo` é sempre HTML — texto
    nativo da Fase 1 (que sai como string pura de `introspeccao_nativa.py`)
    precisa ser normalizado aqui, na Fase 2, sem reabrir a Fase 1. O texto
    chega já escapado (`_escapar_texto_nativo`), então nunca começa por
    `<`; o que começa por `<` já é HTML e passa intacto — o `<hN>` que
    `_rotular_pelo_bloco` escreveu, ou o conteúdo que uma reconciliação
    anterior da mesma página já normalizou. Antes do escape o teste era
    ambíguo — "<5 itens" saía sem `<p>`, tomado por HTML.
    """
    texto = texto.strip()
    return texto if texto.startswith("<") else f"<p>{texto}</p>"


def _bloco_utilizavel(bloco: BlocoOCR, descartados: set[int] | frozenset[int] = frozenset()) -> bool:
    """Bloco que pode fornecer conteúdo ou rótulo: não pulado, com ao menos
    uma palavra (`alinhamento_texto.tem_palavra`), e não descartado nesta
    página (`descartados`, ids dos blocos de tabela que
    `_destino_dos_blocos_table` descartou).

    Bloco sem palavra é tratado como o que voltou vazio (decisão do usuário,
    2026-12-08, achado da revisão do item 11 da Fase 3): os objetos sob ele
    ficam com quem mais os ler, ou viram `VAZIO`. O caso real é o bloco cujo
    HTML é só `<img/>` — o cabeçalho do Diário Oficial nas cinco páginas e
    uma faixa da capa do manual, os seis únicos sem palavra entre os 715
    blocos com conteúdo do OCR gravado: o OCR viu uma figura e não leu texto
    nela. Antes ele reivindicava as imagens com texto e os vetores sob ele e
    virava um objeto de OCR que a Fase 3 escrevia `![]()` — a imagem sumia,
    e o que sobrava não dizia nada. Mandar essas imagens ao VLM resolveria
    também os objetos sob blocos pulados (`Picture`, `Diagram`), e ficou
    registrado como pendência. O critério é o do bloco de tabela que
    substitui uma grade (`_destino_dos_blocos_table`); o da resposta vazia
    do VLM (`descricao._tem_texto_util`) é mais frouxo — aceita um símbolo
    solto, como "—", "§" ou "✓".

    Consequências declaradas, sem caso no corpus (achado da revisão das
    decisões de 2026-12-08): deixa de ser conteúdo, e os objetos sob ele
    saem como marcador, também o bloco só de pontuação ("* * *", "—"), só
    de caixa de seleção (`<input checked type="checkbox"/>`, que a Fase 3
    escreveria `- [x]`), só de régua (`<hr/>`, que sairia `---`), só de
    fórmula sem letra nem dígito (`<math>+</math>`) e a imagem com texto
    alternativo (`<img alt="Logo"/>`: o alt se perde). Um bloco com `<img>`
    e palavras continua conteúdo, e a Fase 3 escreve o `<img>` como
    `![]()`; nenhum dos 715 blocos do OCR gravado tem os dois."""
    return (
        not bloco.skipped
        and bool(bloco.conteudo)
        and tem_palavra(bloco.conteudo)
        and id(bloco) not in descartados
    )


def _texto_visto_e_o_nativo(objeto: ObjetoGeometrico, nativos: list[ObjetoGeometrico]) -> bool:
    """O objeto tem detecção de texto registrada (o `ConflitoRegistrado`
    visual de texto da fusão da Fase 1, o que o mandou ao OCR) e toda ela
    toca algum dos textos nativos — o texto que o detector viu nele é o
    nativo impresso por cima, não um texto dele. Sem detecção registrada,
    nada prova isso. Usado só para o bloco de tabela descartado verificar
    o que está por baixo (`_consolidar_absorvidos`; segunda revisão
    adversarial da frente A1, 2026-12-07)."""
    deteccoes = [
        conflito.bbox_alternativo
        for conflito in objeto.conflitos
        if conflito.origem_alternativa is Origem.VISUAL and conflito.tipo_alternativo is TipoObjeto.TEXTO_CORRIDO
    ]
    return bool(deteccoes) and all(
        any(_sobrepoe(deteccao, nativo.bbox) for nativo in nativos) for deteccao in deteccoes
    )


def _contido_com_piso(caixa: BoundingBox, envoltoria: BoundingBox) -> bool:
    """A caixa dentro da envoltória, com o piso de ruído de extração."""
    return (
        caixa.x0 >= envoltoria.x0 - PISO_RUIDO_EXTRACAO
        and caixa.y0 >= envoltoria.y0 - PISO_RUIDO_EXTRACAO
        and caixa.x1 <= envoltoria.x1 + PISO_RUIDO_EXTRACAO
        and caixa.y1 <= envoltoria.y1 + PISO_RUIDO_EXTRACAO
    )


def _envoltoria_das_celulas(estrutura: EstruturaTabela) -> BoundingBox:
    """A caixa exata das células da grade — não a bbox do objeto da Fase 1,
    que a decoração fundida ao grupo vetorial infla (DAN-0003). Mesma
    medida da envoltória que a continuidade de tabela usa (item 6 da Fase
    3), reescrita aqui porque a Fase 2 não importa a Fase 3."""
    return uniao_bbox([celula.bbox for celula in estrutura.celulas])


def _corresponde(bloco: BlocoOCR, envoltoria: BoundingBox) -> bool:
    """O bloco de tabela do OCR é a leitura desta grade: o centro do bloco cai
    na envoltória das células, ou o centro da envoltória cai no bloco
    (critério da anatomia da reabertura, 2026-11-05).

    Pelos centros e não por sobreposição: a caixa do bloco é estimada, e
    um bloco que só encosta numa grade vizinha não é a leitura dela.
    Medido no corpus (frente A1, 2026-11-30): as oito grades com bloco
    `Table` por cima casam com folga de 24 a 210 pt; a nona, a "Relação dos
    Produtos" da p.3 do Diário Oficial, uma tabela de duas linhas e 13 pt
    de altura, casa por 0,7 pt, porque a caixa que o OCR devolve fica
    alguns pontos acima do texto que ele leu (DAN-0011). Se uma grade
    assim deixar de casar, nenhum texto se perde: a grade vazia fica, e o
    `<table>` do OCR sai ao lado dela como bloco sem grade (decisão do
    usuário, 2026-12-01)."""
    cx, cy = _centro(bloco.bbox)
    ex, ey = _centro(envoltoria)
    return (envoltoria.x0 <= cx <= envoltoria.x1 and envoltoria.y0 <= cy <= envoltoria.y1) or (
        bloco.bbox.x0 <= ex <= bloco.bbox.x1 and bloco.bbox.y0 <= ey <= bloco.bbox.y1
    )


def _e_bloco_de_tabela(bloco: BlocoOCR) -> bool:
    """O bloco do OCR é uma tabela: rótulo `Table`, ou HTML que começa por
    `<table>`. O Surya devolve tabela também com outros rótulos — no
    manual, quatro `Form` (p.38, 40, 42 e 45, todos sobre grade nossa com
    texto nativo), dois `TableOfContents` (o sumário, p.2 e 3) e um
    `SectionHeader` (p.31) —, e decidir pelo rótulo deixaria um `Form`
    sobre uma grade vazia sair ao lado dela, com a grade vazia no lugar
    (achado da revisão da frente A1; decisão do usuário em 2026-12-07)."""
    return bloco.rotulo == "Table" or (bloco.conteudo or "").lstrip().lower().startswith("<table")


@dataclass(frozen=True)
class _DestinoDosBlocosDeTabela:
    """Resultado de `_destino_dos_blocos_table` para uma página.

    `descartados`: ids dos blocos que não fornecem nada. `inteiros`:
    índices (em `blocos`) dos blocos que saem com o HTML inteiro, sem
    subtrair nem rotular texto nativo. `grades_do_bloco`: pelo índice do
    bloco, as grades vazias que ele substitui (todo índice aqui também está
    em `inteiros`)."""

    descartados: frozenset[int] = frozenset()
    inteiros: frozenset[int] = frozenset()
    grades_do_bloco: dict[int, list[ObjetoGeometrico]] = field(default_factory=dict)


def _destino_dos_blocos_table(
    blocos: tuple[BlocoOCR, ...], grades: list[ObjetoGeometrico]
) -> _DestinoDosBlocosDeTabela:
    """O que fazer com cada bloco de tabela do OCR desta página
    (`_e_bloco_de_tabela`: rótulo `Table` ou HTML que começa por
    `<table>`), pelas grades nossas que ele lê (`_corresponde`). `grades`
    são os objetos de tabela com estrutura, já com as células preenchidas
    pelo texto nativo.

    - **Nenhuma grade:** bloco como os outros — reivindica os absorvidos
      sob ele, rotula o texto nativo que lê, e o que só ele leu vira
      conteúdo, com o `<table>` inteiro quando não explica palavra nenhuma
      do nativo por baixo. Caso do organograma e do sumário da p.2 do
      Diário Oficial (a Fase 1 funde as letras de cada quadro num grupo
      vetorial só, que não forma grade; o `SectionHeader` acima de cada
      quadro vem antes na ordem do OCR e reivindica o grupo, e o `<table>`
      sai com a caixa estimada pelo VLM — DAN-0003) e do quadro de uma coluna da p.41
      do manual (moldura de duas verticais, que não é grade; o bloco lê os
      três textos nativos dentro dela e os rotula `Table` — o sinal de
      auditoria do DAN-0004, tabela que a geometria não viu).
    "Com texto" é ter, em alguma célula, uma palavra (`tem_palavra`): uma
    grade cujo único texto nativo é "–" conta como vazia — senão o bloco
    seria descartado e a tabela inteira sumiria (segunda revisão da frente
    A1; nenhuma grade do corpus muda).

    - **Todas as grades com texto nativo em alguma célula:** descartado. A
      grade com o texto nativo é a leitura exata (DAN-0006); a do OCR é a
      segmentação do VLM, e a caixa dela cobre a tabela inteira — o
      absorvido ou o texto que caísse dentro herdaria o HTML da tabela
      inteira (achado da validação real do item 5 da Fase 2, p.47 do
      manual). É o que vale para as seis tabelas do manual com bloco
      `Table` por cima e para os quatro `Form`. Descartado não quer dizer
      ignorado: o que ele leu e o texto nativo não explica sai como a
      sobra de qualquer bloco, e sem sobra a leitura dele verifica o que
      está por baixo (`_consolidar_absorvidos`, a passada dos blocos de
      tabela descartados).
    - **Grades com texto e grades sem texto, e o bloco tem palavra:** o
      bloco sai inteiro, como conteúdo ao lado das grades, que ficam — a
      grade com texto mantém as células, a vazia continua vazia. O texto
      que a grade com texto já tem aparece duas vezes, de forma visível;
      descartar o bloco perderia em silêncio o que só ele leu da grade
      vazia, e repartir o HTML entre as duas grades é o alinhamento que
      o DAN-0006 adia (achado da revisão da frente A1; decisão do usuário
      em 2026-12-07, a opção sem perder texto). Descartado sem palavra, ou
      quando o texto das células explica a leitura inteira — não há o que
      perder, e sair ao lado só duplicaria a tabela (formulário em branco
      ao lado de uma grade preenchida; segunda revisão).
    - **Só grades sem texto nenhum, e o bloco tem palavra
      (`alinhamento_texto.tem_palavra`):** o bloco as substitui e as trata
      como dele. Cada grade vai para o primeiro desses blocos na ordem do
      OCR (a mesma regra dos absorvidos; ver `_consolidar_absorvidos`),
      entra na união que dá a caixa do objeto — a geometria continua a da
      Fase 1 — e sai do resultado. O bloco sai sempre com o `<table>`
      inteiro, sem subtrair nem rotular texto nativo nenhum, e reivindica
      antes de todos os outros blocos os absorvidos contidos na grade
      (com o piso de ruído). Texto nativo dentro da grade mas fora de
      célula — o que atravessa uma divisória dentro de uma palavra, frente
      A2 — sai também como parágrafo, duplicado, de forma visível (segunda
      revisão); subtraí-lo devolveria a perda. Achados da revisão da frente A1, decisão do usuário
      em 2026-12-07: a caixa do bloco, deslocada para cima pelo viés do
      DAN-0011, encosta numa legenda nativa acima da tabela; a subtração
      tirava da tabela as palavras em comum com a legenda ("Crédito
      suplementar por Programa de Trabalho" levava o cabeçalho "Programa
      de Trabalho" do Anexo I), e o glifo da última linha, abaixo da caixa
      enviesada, ficava `VAZIO`. No pior caso agora, uma legenda que o OCR
      pôs dentro da tabela sai duas vezes, de forma visível. Decisão do usuário em 2026-11-07, da validação da frente B:
      as três tabelas da p.3 do Diário Oficial têm grade nossa e nenhum
      texto nativo (as letras são contorno vetorial fundido à grade), as
      colunas saem multiplicadas por pedaços de letra (37 no Anexo I, que
      tem 9), e as três saíam vazias e sem falha. O `<table>` do OCR é
      leitura do VLM, com os erros dele — no Anexo I, uma linha repetida,
      dígitos trocados e três linhas a menos (`docs/validacao/
      fase2-reabertura-A1-table.md`) —, marcado como OCR, no lugar de uma
      grade de 23×37 células vazias.
    - **Só grades sem texto, e o bloco sem palavra:** descartado; a grade
      fica. Um formulário em branco de documento nativo continua sendo a
      grade exata, não a estimativa do VLM de uma grade vazia.

    Bloco pulado, sem conteúdo ou com falha não entra: o pulado e o vazio
    já não fornecem nada, e o com falha segue o caminho das falhas (frente
    A4). Um segundo bloco sobre uma grade que o primeiro já substitui não
    a substitui de novo: sai inteiro, ao lado, como o bloco sobre grades
    mistas.
    """
    envoltorias = [
        (grade, _envoltoria_das_celulas(grade.estrutura_tabela))
        for grade in grades
        if grade.estrutura_tabela is not None and grade.estrutura_tabela.celulas
    ]
    descartados: set[int] = set()
    inteiros: set[int] = set()
    grades_do_bloco: dict[int, list[ObjetoGeometrico]] = {}
    atribuidas: set[int] = set()
    for indice, bloco in enumerate(blocos):
        if not _e_bloco_de_tabela(bloco) or bloco.skipped or not bloco.conteudo:
            continue
        correspondentes = [grade for grade, envoltoria in envoltorias if _corresponde(bloco, envoltoria)]
        if not correspondentes:
            continue
        com_texto = [
            any(celula.conteudo and tem_palavra(celula.conteudo) for celula in grade.estrutura_tabela.celulas)
            for grade in correspondentes
        ]
        if all(com_texto) or not tem_palavra(bloco.conteudo):
            descartados.add(id(bloco))
            continue
        if any(com_texto):
            textos_das_celulas = [
                celula.conteudo
                for grade in correspondentes
                for celula in grade.estrutura_tabela.celulas
                if celula.conteudo
            ]
            if not sobra_do_ocr(textos_das_celulas, bloco.conteudo):
                # Grades mistas, mas o bloco não leu nada além do texto das
                # células: não há o que perder; sair ao lado só duplicaria a
                # tabela (formulário em branco ao lado de uma grade
                # preenchida; segunda revisão da frente A1).
                descartados.add(id(bloco))
                continue
            inteiros.add(indice)
            continue
        inteiros.add(indice)
        for grade in correspondentes:
            if id(grade) not in atribuidas:
                atribuidas.add(id(grade))
                grades_do_bloco.setdefault(indice, []).append(grade)
    return _DestinoDosBlocosDeTabela(frozenset(descartados), frozenset(inteiros), grades_do_bloco)


def _rotular_pelo_bloco(objeto: ObjetoGeometrico, bloco: BlocoOCR) -> None:
    """Transfere ao texto nativo o rótulo semântico do bloco que o cobre e,
    quando o HTML do bloco é um heading, o nível: o conteúdo nativo passa a
    `<hN>texto</hN>`, que `_normalizar_para_html` depois deixa intacto. O
    texto em si, nunca — o nativo é exato, o do bloco é leitura."""
    objeto.rotulo_semantico = bloco.rotulo
    heading = _HEADING_HTML.match(bloco.conteudo)
    if heading and objeto.conteudo:
        nivel = heading.group(1)
        objeto.conteudo = f"<h{nivel}>{objeto.conteudo.strip()}</h{nivel}>"


def _consolidar_absorvidos(
    absorvidos: list[ObjetoRoteado],
    blocos: tuple[BlocoOCR, ...],
    numero_pagina: int,
    nativos: list[ObjetoGeometrico] = (),
    ids_consumidos_por_tabela: set[int] | frozenset[int] = frozenset(),
    falha_da_pagina: FalhaRegistrada | None = None,
    textos_para_rotulo: dict[int, str] | None = None,
    descartados: set[int] | frozenset[int] = frozenset(),
    grades_do_bloco: dict[int, list[ObjetoGeometrico]] | None = None,
    inteiros: set[int] | frozenset[int] = frozenset(),
) -> tuple[list[ObjetoGeometrico], list[FalhaRegistrada]]:
    """Resolve os blocos do OCR contra os objetos da Fase 1: absorvidos
    (roteados a ABSORVIDO_OCR) e texto nativo com conteúdo.

    Casamento de absorvido por sobreposição (não contenção estrita): um
    glifo cuja bbox escape por uma fração de ponto da bbox estimada pelo
    bloco ainda deve contar como coberto — contenção estrita arriscaria
    falsos "vazio" só por imprecisão de borda. Rotular texto nativo, ao
    contrário, exige que o bloco explique todas as palavras do nativo
    (`bloco_le_o_texto`): rótulo errado reescreve estrutura, e a bbox do
    bloco não é confiável o bastante para decidir sozinha. Para a sobra,
    basta sobreposição de novo — todo nativo que toca o bloco pode ter texto
    dentro dele, e subtrair texto que não está lá não custa nada (vira
    exclusão no alinhamento). Risco residual conhecido: bloco cuja bbox
    estimada nem toca o nativo que lê (deslocamento maior que a altura da
    linha; o maior medido foi ~12 pt) volta a ser tratado como texto sem
    nativo por baixo — o parágrafo sai duplicado, marcado como OCR:
    visível, não silencioso.

    Um objeto que se sobrepõe a mais de um bloco fica com o primeiro que o
    reivindicar, na ordem de leitura devolvida pelo OCR. Mesma regra para o
    rótulo de um texto nativo coberto por dois blocos. A anatomia da
    reabertura (2026-11-05) previa trocá-la pelo bloco que contém a maior
    fração do objeto; a medição da frente A1 (2026-11-30, OCR real gravado)
    a manteve, por decisão do usuário em 2026-12-01: as duas regras
    discordam em 236 objetos do corpus, e a da maior fração piora a ordem
    de leitura do Diário Oficial (p.4 de 1 para 8 pares fora da ordem do
    OCR, p.3 de 252 para 271). A caixa que o OCR devolve fica alguns pontos
    acima do texto que ele leu — perto do topo da página, uma linha inteira
    de corpo pequeno (DAN-0011) —, e a caixa de um título toca o título só
    pela borda de baixo, enquanto a do parágrafo seguinte o contém inteiro:
    a maior fração dá o título ao parágrafo, a ordem do OCR o dá ao título.
    Mesmo com as caixas corrigidas pela reta do viés, a ordem do OCR
    continuou melhor (p.4: 0 contra 17 pares).

    `descartados`, `inteiros` e `grades_do_bloco` vêm de
    `_destino_dos_blocos_table` (frente A1). Os descartados não fornecem
    nada. Os inteiros saem com o HTML do bloco, sem subtrair nem rotular o
    texto nativo por baixo — o bloco de tabela que substitui uma grade
    vazia, e o que lê uma grade com texto e outra sem. `grades_do_bloco`
    são, pelo índice do bloco, as grades vazias que ele substitui: o bloco
    é tratado como inteiro, reivindica antes de todos os outros os
    absorvidos contidos nelas, e elas entram na união que dá a
    caixa do objeto e não voltam. Sem os argumentos, nenhum bloco é de
    tabela.

    Bloco com texto nativo por baixo que não explica palavra nenhuma dele
    (`alinhamento_texto.explica_alguma_palavra`): o nativo não é o que o
    bloco leu — a caixa estimada só encosta num parágrafo vizinho — e o
    bloco sai inteiro, com o HTML dele, como se não houvesse nativo por
    baixo; nada a subtrair, nada a rotular (frente A1, 2026-12-01, para
    qualquer rótulo por decisão do usuário). Até então a sobra era o
    bloco inteiro achatado num `<p>`, sem título, lista, negrito ou a
    estrutura de uma tabela. Nenhum caso no corpus.

    `nativos` são todos os textos nativos com conteúdo da página, inclusive
    os já consumidos por célula de tabela: o texto deles também está no
    bloco e precisa ser subtraído; só o rótulo é que não se transfere a
    quem virou célula (`ids_consumidos_por_tabela`), e um absorvido sem
    sobra é contado de preferência num nativo que ainda vai aparecer. O
    bloco nativo com parte nas células é rotulado pelo texto que ficou de
    fora (`textos_para_rotulo`, frente A2), que é o que ele vai mostrar —
    pelo texto inteiro, um bloco do OCR que lê só "Preenchido por:" não o
    rotulava (achado da revisão, com o OCR real da p.44 do manual); a sobra
    continua subtraindo o texto inteiro.

    **O que nenhum bloco utilizável leu** (frente A4 da reabertura,
    2026-11-17), em três passos, nesta ordem — antes deles, o bloco de
    tabela descartado cuja leitura, com alguma palavra, o texto nativo por
    baixo explica inteira conta no nativo os absorvidos que só ele cobre
    (frente A1, 2026-12-07; ver o comentário da passada):

    1. *Bloco com falha* (`BlocoOCR.falha`, erro ou loop): reivindica, por
       sobreposição e na ordem do OCR, os absorvidos que nenhum bloco
       utilizável reivindicou — numa passada **depois** de todos os
       utilizáveis, para um glifo sob um bloco bom e sob um bloco com falha
       ser lido pelo bom qualquer que seja a ordem dos dois. Os que ele
       reivindica viram **um** objeto de falha, como os de um bloco bom
       viram um objeto de conteúdo: bbox da união deles, `glifos_absorvidos`
       contando-os, o rótulo do bloco, e uma `FalhaRegistrada` nova com o
       tipo, as tentativas e a mensagem da falha do bloco e a bbox do
       objeto. Sem absorvido nem texto nativo por baixo, o objeto tem a
       bbox do bloco e leva a própria falha do bloco — o mesmo caminho do
       bloco bom sem nada disso por baixo, que vira objeto com o conteúdo.
       "Nada por baixo" só olha absorvidos e texto nativo: uma grade de
       tabela sem texto nativo, uma imagem roteada ao VLM ou uma régua
       decorativa sob o bloco não contam, e o marcador sai ali. Sobre uma
       grade vazia, o `Table` com falha deixa o marcador ao lado da grade;
       o lido a substitui pelo `<table>` dele (frente A1). Só
       com texto nativo por baixo, nenhum objeto: o texto nativo está lá, e
       perde-se só o rótulo e uma eventual sobra; um marcador de "conteúdo
       não extraído" ao lado de um parágrafo intacto seria alarme falso
       (decisão do usuário, 2026-11-16). Também nenhum quando todos os
       absorvidos sob ele já foram reivindicados — por um bloco utilizável,
       e o conteúdo está no objeto dele, ou por um bloco com falha
       anterior, e o marcador já existe. Nesses casos a falha do bloco vai
       só para a lista do documento. Com texto nativo **e** absorvidos por
       baixo, o objeto de falha sai: a regra não distingue um marcador de
       lista desenhado como vetor (que um bloco bom não deixaria como
       sobra) de texto vetorial ao lado do nativo, como carimbo ou legenda.

       O objeto de falha leva o rótulo do bloco; nada na Fase 3 lê rótulo
       de objeto com falha, e todo objeto com falha impede a ligação de
       tabela entre páginas (item 6 da Fase 3) — o de bloco sem nada por
       baixo é novo e passa a impedir onde antes nada impedia. Absorvido de
       área zero (régua) nunca é coberto, pelo predicado de sobreposição
       (`_sobrepoe`, área maior que zero): sob um bloco com falha sem outro
       absorvido, sai um marcador do bloco e um `VAZIO` da régua.
    2. *Página sem bloco nenhum* com absorvidos: viram **um** objeto de
       falha, como os de um bloco com falha (decisão do usuário, 2026-11-24,
       achado da revisão da frente A4 — com uma cópia por absorvido, a p.4
       do Diário Oficial daria 886 objetos e 232 s de ordenação para um
       marcador só), com a bbox da união deles e a contagem. A falha é a da
       página (`falha_da_pagina`: o OCR a devolveu sem bloco, e ela não está
       em branco pelo critério do Surya, `is_blank_region`) ou, sem ela, uma
       `ERRO_FERRAMENTA` nova (`MENSAGEM_DE_PAGINA_SEM_BLOCO_COM_OBJETOS`): o
       critério do Surya é de pixels (mais de 99% quase brancos), e uma
       página com um título só ou um parágrafo de três linhas passa por
       página em branco; que a Fase 1 tenha mandado objetos dela ao OCR
       prova que não está (mesma decisão). Sem absorvido, a falha da página
       vai só para a lista.
    3. O resto é `VAZIO`, com a mensagem pelo que cobre o objeto
       (`_mensagem_de_vazio`): nenhum bloco, bloco pulado pelo OCR, bloco
       de tabela descartado na reconciliação ou bloco que voltou sem texto
       (vazio, ou sem palavra, como o `<img/>`; ver `_bloco_utilizavel`). Até
       a frente A4 todos diziam "nenhum bloco cobriu", e no corpus real só
       15 das 66 falhas eram isso (30 sob `Picture`/`Diagram`, 21 sob
       `Table`). Com a frente A1, os 4 sob o quadro de uma coluna da p.41
       do manual passam a ser lidos por ele; dos 17 restantes sob `Table`,
       14 são verificados pela leitura do bloco descartado (p.44, 46 e 47;
       e os 17 sob os quatro `Form`, que só passaram a descartados com a
       mesma frente) e ficam os 3 da p.43, onde a leitura dele tem
       "CHECKLIST", que o texto nativo sob ele não tem.

    Devolve os objetos e as falhas da página, cada falha uma vez: as
    anexadas aos objetos daqui, mais as falhas do OCR que não chegaram a
    objeto nenhum.
    """
    pendentes = list(absorvidos)
    rotulados: set[int] = set()
    resultado: list[ObjetoGeometrico] = []
    falhas: list[FalhaRegistrada] = []
    grades_do_bloco = grades_do_bloco or {}

    # O bloco que substitui uma grade vazia reivindica primeiro o que está
    # dentro dela: a caixa dele, deslocada para cima pelo viés do DAN-0011,
    # pode não tocar a última linha, e o bloco seguinte na ordem do OCR, ou
    # nenhum, ficaria com ela (revisão da frente A1). Contido, com o piso de
    # ruído, e não só o centro: pelo centro, um grupo vetorial que cobre a
    # página e tem o centro na grade iria para a tabela, que herdaria a
    # caixa dele (segunda revisão).
    da_grade: dict[int, list[ObjetoRoteado]] = {}
    for indice, grades in grades_do_bloco.items():
        if not _bloco_utilizavel(blocos[indice], descartados):
            continue
        envoltorias = [_envoltoria_das_celulas(grade.estrutura_tabela) for grade in grades]
        for r in list(pendentes):
            if any(_contido_com_piso(r.objeto.bbox, e) for e in envoltorias):
                da_grade.setdefault(indice, []).append(r)
                pendentes.remove(r)

    for indice, bloco in enumerate(blocos):
        grades = grades_do_bloco.get(indice, [])
        if not _bloco_utilizavel(bloco, descartados):
            # `_destino_dos_blocos_table` só dá grade a bloco utilizável;
            # se outro chamador der, a grade não some.
            resultado.extend(grades)
            continue

        tocados = [r for r in pendentes if _sobrepoe(r.objeto.bbox, bloco.bbox)]
        for r in tocados:
            pendentes.remove(r)
        contidos = da_grade.get(indice, []) + tocados

        inteiro = indice in inteiros or bool(grades)
        nativos_sob_o_bloco = sorted(
            (nativo for nativo in nativos if not inteiro and _sobrepoe(nativo.bbox, bloco.bbox)),
            key=lambda nativo: (nativo.bbox.y0, nativo.bbox.x0),
        )
        textos_sob_o_bloco = [nativo.conteudo for nativo in nativos_sob_o_bloco]
        if nativos_sob_o_bloco and explica_alguma_palavra(textos_sob_o_bloco, bloco.conteudo):
            for nativo in nativos_sob_o_bloco:
                if (
                    id(nativo) not in ids_consumidos_por_tabela
                    and id(nativo) not in rotulados
                    and bloco_le_o_texto(bloco.conteudo, (textos_para_rotulo or {}).get(id(nativo), nativo.conteudo))
                ):
                    _rotular_pelo_bloco(nativo, bloco)
                    rotulados.add(id(nativo))

            sobra = sobra_do_ocr(textos_sob_o_bloco, bloco.conteudo)
            if not sobra:
                representante = next(
                    (n for n in nativos_sob_o_bloco if id(n) not in ids_consumidos_por_tabela),
                    nativos_sob_o_bloco[0],
                )
                representante.glifos_absorvidos += len(contidos)
                continue
            # A sobra são palavras do OCR já sem entidades (o alinhamento as
            # resolve para comparar): escapa de novo ao virar HTML.
            conteudo = f"<p>{escape(sobra, quote=False)}</p>"
        else:
            # Sem nativo por baixo, com nativo que o bloco não lê em palavra
            # nenhuma, ou bloco de tabela inteiro (frente A1): o bloco
            # inteiro, com o HTML dele.
            conteudo = bloco.conteudo

        geometria = [r.objeto for r in contidos] + grades
        if geometria:
            bbox_final = uniao_bbox([objeto.bbox for objeto in geometria])
            origem_final = (
                Origem.NATIVO
                if any(objeto.origem is Origem.NATIVO for objeto in geometria)
                else Origem.VISUAL
            )
        else:
            # OCR achou texto que nem a introspecção nativa nem a detecção
            # visual da Fase 1 mapearam — ou, com nativo por baixo, leu
            # mais do que o nativo diz. Por fidelidade, ainda vira objeto —
            # único caso em que a geometria vem da estimativa do bloco, não
            # de um objeto da Fase 1.
            bbox_final = bloco.bbox
            origem_final = Origem.VISUAL

        resultado.append(
            ObjetoGeometrico(
                bbox=bbox_final,
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=origem_final,
                conteudo=conteudo,
                proveniencia=Proveniencia.OCR,
                rotulo_semantico=bloco.rotulo,
                glifos_absorvidos=len(contidos),
            )
        )

    for bloco in blocos:
        if bloco.falha is None:
            continue
        contidos = [r for r in pendentes if _sobrepoe(r.objeto.bbox, bloco.bbox)]
        for r in contidos:
            pendentes.remove(r)
        if contidos:
            bbox_final = uniao_bbox([r.objeto.bbox for r in contidos])
            origem_final = (
                Origem.NATIVO
                if any(r.objeto.origem is Origem.NATIVO for r in contidos)
                else Origem.VISUAL
            )
            falha = FalhaRegistrada(
                tipo=bloco.falha.tipo,
                tentativas=bloco.falha.tentativas,
                pagina=numero_pagina,
                bbox=bbox_final,
                mensagem=bloco.falha.mensagem,
            )
        elif any(_sobrepoe(r.objeto.bbox, bloco.bbox) for r in absorvidos) or any(
            _sobrepoe(nativo.bbox, bloco.bbox) for nativo in nativos
        ):
            falhas.append(bloco.falha)
            continue
        else:
            bbox_final = bloco.bbox
            origem_final = Origem.VISUAL
            falha = bloco.falha
        falhas.append(falha)
        resultado.append(
            ObjetoGeometrico(
                bbox=bbox_final,
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=origem_final,
                proveniencia=Proveniencia.OCR,
                rotulo_semantico=bloco.rotulo,
                glifos_absorvidos=len(contidos),
                falhas=[falha],
            )
        )

    # O bloco de tabela descartado não vira conteúdo — a grade com o texto
    # nativo é a leitura exata (DAN-0006) —, mas a leitura dele ainda serve
    # (frente A1; decisões do usuário em 2026-12-07), quando ele tem alguma
    # palavra (a sobra de um bloco sem palavra é vazia por definição) e
    # texto nativo por baixo:
    #
    # - O que ele leu e o texto nativo sob ele não explica (a sobra, contra
    #   o texto inteiro, antes do remanescente da frente A2) sai como texto
    #   de OCR, num `<p>`, como a sobra de qualquer bloco, e reivindica os
    #   absorvidos sob ele. Até então sumia sem falha: o texto que só o OCR
    #   leu numa grade com texto nativo — a perda que o DAN-0006 aceitava para
    #   `Table`, e que a decisão de tratar `Form` e `TableOfContents` como
    #   tabela estendia. O usuário escolheu ruído visível no lugar da perda
    #   silenciosa: a sobra sai achatada, e uma grafia diferente entre o OCR
    #   e o nativo pode virar parágrafo espúrio. No corpus, um caso: o
    #   "CHECKLIST" do título da tabela da p.43 do manual. Nunca o `<table>`
    #   inteiro, que repetiria as células, e nunca rótulo transferido.
    # - Sem sobra, a leitura verifica o que está por baixo: o absorvido cuja
    #   detecção de texto registrada (`ConflitoRegistrado` visual de texto)
    #   cai toda sobre esse texto nativo é contado no nativo, sem marcador —
    #   o texto que o detector viu nele é o nativo. No manual, 31 dos 34
    #   marcadores `VAZIO` sob bloco de tabela descartado eram faixas de
    #   imagem de fundo, 565 pt de largura, com o texto nativo impresso por
    #   cima. Um carimbo ou um logotipo cuja detecção é só dele continua
    #   `VAZIO`: a tabela do OCR pode simplesmente não o ter lido. Limite
    #   declarado: uma detecção de linha que cubra o texto nativo e o
    #   carimbo na mesma linha passa pela guarda.
    #
    # Depois da passada dos blocos com falha, para o objeto sob um bloco
    # com erro ou em loop sair com a falha dele (frente A4). A guarda da
    # detecção e a ordem vêm da segunda revisão adversarial da frente A1:
    # sem elas, a verificação apagava marcadores que não eram dela.
    for bloco in blocos:
        if id(bloco) not in descartados or not bloco.conteudo or not tem_palavra(bloco.conteudo):
            continue
        nativos_sob_o_bloco = sorted(
            (nativo for nativo in nativos if _sobrepoe(nativo.bbox, bloco.bbox)),
            key=lambda nativo: (nativo.bbox.y0, nativo.bbox.x0),
        )
        if not nativos_sob_o_bloco:
            continue
        sob_o_bloco = [r for r in pendentes if _sobrepoe(r.objeto.bbox, bloco.bbox)]
        sobra = sobra_do_ocr([nativo.conteudo for nativo in nativos_sob_o_bloco], bloco.conteudo)
        if sobra:
            for r in sob_o_bloco:
                pendentes.remove(r)
            if sob_o_bloco:
                bbox_final = uniao_bbox([r.objeto.bbox for r in sob_o_bloco])
                origem_final = (
                    Origem.NATIVO if any(r.objeto.origem is Origem.NATIVO for r in sob_o_bloco) else Origem.VISUAL
                )
            else:
                bbox_final, origem_final = bloco.bbox, Origem.VISUAL
            resultado.append(
                ObjetoGeometrico(
                    bbox=bbox_final,
                    tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                    origem=origem_final,
                    conteudo=f"<p>{escape(sobra, quote=False)}</p>",
                    proveniencia=Proveniencia.OCR,
                    rotulo_semantico=bloco.rotulo,
                    glifos_absorvidos=len(sob_o_bloco),
                )
            )
            continue
        contidos = [r for r in sob_o_bloco if _texto_visto_e_o_nativo(r.objeto, nativos_sob_o_bloco)]
        if not contidos:
            continue
        for r in contidos:
            pendentes.remove(r)
        representante = next(
            (n for n in nativos_sob_o_bloco if id(n) not in ids_consumidos_por_tabela),
            nativos_sob_o_bloco[0],
        )
        representante.glifos_absorvidos += len(contidos)

    if falha_da_pagina is not None and not pendentes:
        falhas.append(falha_da_pagina)
    elif pendentes and not blocos:
        # Página sem bloco nenhum: a falha da página que o OCR registrou
        # (pelo critério do Surya, `is_blank_region`), ou, sem ela, a que a
        # própria Fase 1 prova — ela mandou objetos desta página ao OCR, então
        # a página não está em branco, por rala que seja.
        bbox_final = uniao_bbox([r.objeto.bbox for r in pendentes])
        falha = FalhaRegistrada(
            tipo=TipoFalha.ERRO_FERRAMENTA if falha_da_pagina is None else falha_da_pagina.tipo,
            tentativas=None if falha_da_pagina is None else falha_da_pagina.tentativas,
            pagina=numero_pagina,
            bbox=bbox_final,
            mensagem=MENSAGEM_DE_PAGINA_SEM_BLOCO_COM_OBJETOS if falha_da_pagina is None else falha_da_pagina.mensagem,
        )
        falhas.append(falha)
        resultado.append(
            ObjetoGeometrico(
                bbox=bbox_final,
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=(
                    Origem.NATIVO
                    if any(r.objeto.origem is Origem.NATIVO for r in pendentes)
                    else Origem.VISUAL
                ),
                proveniencia=Proveniencia.OCR,
                glifos_absorvidos=len(pendentes),
                falhas=[falha],
            )
        )
        pendentes = []

    for r in pendentes:
        # Nenhum bloco cobriu este objeto com leitura nem com falha: sem
        # geração pedida para ele, `tentativas` não se aplica (definição em
        # `fase2/cliente_surya.py`; frente E, 2026-11-13).
        falha = FalhaRegistrada(
            tipo=TipoFalha.VAZIO,
            tentativas=None,
            pagina=numero_pagina,
            bbox=r.objeto.bbox,
            mensagem=_mensagem_de_vazio(r.objeto.bbox, blocos, descartados),
        )
        falhas.append(falha)
        resultado.append(
            ObjetoGeometrico(
                bbox=r.objeto.bbox,
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=r.objeto.origem,
                proveniencia=Proveniencia.OCR,
                falhas=[falha],
            )
        )

    return resultado, falhas


def _mensagem_de_vazio(
    bbox: BoundingBox, blocos: tuple[BlocoOCR, ...], descartados: set[int] | frozenset[int] = frozenset()
) -> str:
    """Por que um objeto roteado ao OCR ficou sem leitura, pelo que o cobre.

    Chamada depois das passadas dos blocos utilizáveis e dos blocos com
    falha: o que ainda cobre o objeto só pode ser bloco pulado pelo OCR
    (`skipped`, como `Picture` e `Diagram`, que o Surya não lê), bloco de
    tabela descartado nesta página (`descartados`, de
    `_destino_dos_blocos_table`: sobre grades nossas com texto nativo,
    DAN-0006, ou sobre uma grade vazia sem palavra nenhuma — com o rótulo
    dele, `Table` ou `Form`) ou bloco que voltou sem texto e sem falha —
    vazio, ou sem palavra, como o `<img/>` (`_bloco_utilizavel`; até
    2026-12-08 só o vazio, e a frase dizia "voltou vazio"). Frase da
    mensagem do bloco `Table` aprovada pelo usuário em 2026-11-16; da
    frente A1 em diante ela só vale para o bloco de tabela que a página
    descartou. A frase do marcador no Markdown não
    muda, porque é fixa por tipo (Ramo 7 da Fase 3); esta mensagem é a da
    auditoria.
    """
    cobrem = [bloco for bloco in blocos if _sobrepoe(bbox, bloco.bbox)]
    if not cobrem:
        return "roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região"

    def rotulos(blocos_do_motivo: list[BlocoOCR]) -> str:
        return ", ".join(f"'{rotulo}'" for rotulo in sorted({bloco.rotulo for bloco in blocos_do_motivo}))

    pulados = [bloco for bloco in cobrem if bloco.skipped]
    descartados_que_cobrem = [bloco for bloco in cobrem if id(bloco) in descartados]
    sem_texto = [
        bloco
        for bloco in cobrem
        if not bloco.skipped
        and id(bloco) not in descartados
        and not (bloco.conteudo and tem_palavra(bloco.conteudo))
    ]
    motivos = []
    if pulados:
        motivos.append(f"bloco pulado pelo OCR ({rotulos(pulados)})")
    if descartados_que_cobrem:
        motivos.append(f"bloco {rotulos(descartados_que_cobrem)} do OCR, descartado na reconciliação (DAN-0006)")
    if sem_texto:
        motivos.append(f"bloco do OCR que voltou sem texto ({rotulos(sem_texto)})")
    return "roteado para OCR (ABSORVIDO_OCR), mas coberto só por " + " e por ".join(motivos)


def _textos_nativos(roteados: list[ObjetoRoteado]) -> list[ObjetoGeometrico]:
    """Objetos com texto nativo já extraído — só os roteados a NENHUMA (os
    únicos que chegam à reconciliação já com conteúdo pronto, sem passar
    por ferramenta nenhuma). Preenchem célula de tabela e são o que os
    blocos do OCR precisam explicar."""
    return [
        r.objeto
        for r in roteados
        if r.roteamento is Roteamento.NENHUMA
        and r.objeto.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO
        and r.objeto.conteudo
    ]


@dataclass(frozen=True)
class _Unidade:
    """O que vai, inteiro, para uma célula: uma linha do texto nativo, uma
    palavra dela, ou o bloco todo quando ele não tem linhas. `texto` é cru
    (a Fase 1 entrega texto puro); `linha` é a linha de origem, para
    remontar o que sobra fora das células."""

    bbox: BoundingBox
    texto: str
    linha: LinhaNativa | None = None
    palavra: bool = False


@dataclass
class _Reparticao:
    """Resultado de `_repartir_texto_nativo` para uma página.

    `por_celula`: para cada célula (índice da tabela, índice da célula), os
    blocos nativos que caíram nela, cada um com as suas unidades na ordem
    do PDF. `consumidos`: ids dos blocos com todas as unidades em células.
    `remanescentes`: para cada bloco com parte fora, as unidades de fora.
    """

    por_celula: dict[tuple[int, int], list[tuple[ObjetoGeometrico, list[_Unidade]]]] = field(default_factory=dict)
    consumidos: set[int] = field(default_factory=set)
    remanescentes: dict[int, list[_Unidade]] = field(default_factory=dict)


def _centro(bbox: BoundingBox) -> tuple[float, float]:
    return (bbox.x0 + bbox.x1) / 2, (bbox.y0 + bbox.y1) / 2


def _celula_do_centro(
    bbox: BoundingBox, celulas: list[tuple[int, int, CelulaTabela]]
) -> tuple[int, int] | None:
    """A célula que contém o centro da caixa, em intervalos semiabertos.

    As células de uma tabela ladrilham a grade, então numa tabela há no
    máximo uma. Com uma tabela dentro da célula de outra, o centro cai numa
    célula de cada, e vale a menor — a da tabela de dentro (achado da
    revisão da frente A2: somadas, as duas tabelas saíam vazias e o texto
    da de dentro, solto). Centro exatamente na borda direita ou de baixo da
    última célula fica fora, pelo intervalo semiaberto."""
    x, y = _centro(bbox)
    contem = [
        (indice_tabela, indice_celula, celula)
        for indice_tabela, indice_celula, celula in celulas
        if celula.bbox.x0 <= x < celula.bbox.x1 and celula.bbox.y0 <= y < celula.bbox.y1
    ]
    if not contem:
        return None
    indice_tabela, indice_celula, _ = min(contem, key=lambda item: _area(item[2].bbox))
    return indice_tabela, indice_celula


def _atravessa_divisoria(bbox: BoundingBox, celulas: list[tuple[int, int, CelulaTabela]]) -> bool:
    """A caixa toca, além do piso de ruído, mais de uma célula de uma mesma
    tabela na altura do seu centro.

    Só a direção horizontal: uma linha de texto que invade a célula de
    baixo pelo ascendente ou pelo descendente da fonte não atravessa nada.
    Na pesquisa da reabertura, antes da frente B, a formulação em qualquer
    direção contava 43 blocos do manual como atravessando; na grade atual
    as duas dão 32, e a restrição só protege do caso. Por tabela, não
    somando as células de todas: com uma tabela dentro da célula de outra,
    a palavra da de dentro toca uma célula de cada e não atravessa nada
    (achado da revisão da frente A2)."""
    _, y = _centro(bbox)
    tocadas = Counter(
        indice_tabela
        for indice_tabela, _, celula in celulas
        if celula.bbox.y0 <= y < celula.bbox.y1 and sobrepoe_na_horizontal(bbox, celula.bbox)
    )
    return any(quantidade >= 2 for quantidade in tocadas.values())


def _unidades(nativo: ObjetoGeometrico, celulas: list[tuple[int, int, CelulaTabela]]) -> list[_Unidade] | None:
    """As unidades de um bloco nativo, ou `None` se alguma atravessa uma
    divisória que nem as palavras resolvem.

    A linha é a unidade; a que atravessa uma divisória desce às palavras.
    Palavra que atravessa é grade errada (só acontece no corpus com duas
    tabelas sobrepostas fundidas numa grade, DAN-0003): o bloco fica
    inteiro fora, como antes da frente A2 — erro visível, não perda. Bloco
    sem linhas (montado à mão, sem passar pela Fase 1) é uma unidade só,
    com o texto cru tirado do `conteudo` já escapado."""
    if not nativo.linhas:
        unidade = _Unidade(nativo.bbox, unescape(nativo.conteudo or ""))
        return None if _atravessa_divisoria(unidade.bbox, celulas) else [unidade]
    unidades: list[_Unidade] = []
    for linha in nativo.linhas:
        if not _atravessa_divisoria(linha.bbox, celulas):
            unidades.append(_Unidade(linha.bbox, linha.texto, linha))
            continue
        for palavra in linha.palavras:
            if _atravessa_divisoria(palavra.bbox, celulas):
                return None
            unidades.append(_Unidade(palavra.bbox, palavra.texto, linha, palavra=True))
    return unidades


def _repartir_texto_nativo(
    estruturas: list[EstruturaTabela | None], nativos: list[ObjetoGeometrico]
) -> _Reparticao:
    """Reparte o texto nativo da página entre as células de todas as suas
    tabelas (ver DAN-0006: célula só recebe texto nativo, nunca o OCR).

    O PyMuPDF funde num bloco só o texto que está na mesma linha de base,
    mesmo quando ele cruza colunas de uma tabela: a linha de rótulos "Item
    Procedimento de verificação Sim/Não/NA Observação" chegava inteira numa
    célula, e "1.1 A contratada iniciou…", número e descrição, ficava solta
    dentro da tabela (validação do item 6 da Fase 3). Até a frente A2 da
    reabertura da Fase 2 (2026-11-30) a regra era de área — o bloco ia para
    a célula que contivesse 60% dele, ou para nenhuma. Agora cada unidade
    (`_unidades`) vai para a célula que contém o seu centro, em qualquer
    tabela da página. Medido no manual: 144 dos 146 blocos que tocam uma
    grade ficam inteiros nas células (288 linhas inteiras, 33 descendo às
    palavras), e os textos soltos sobre as grades vão de 35 a zero; os
    dois blocos com parte fora são o "Preenchido por:" abaixo da tabela da
    p.44 e o "D" de "Dezembro" na região órfã da p.47.

    Limitações declaradas (revisão da frente A2; nenhuma no manual): a
    linha que toca uma célula só e sai da tabela vai inteira para dentro
    ou para fora, pelo centro ("Total: 1000" com o número fora da grade);
    texto girado (DAN-0005) chega como caixa alinhada e vai inteiro para a
    célula do centro; o custo é quadrático em unidades × células (0,4 s
    para 2.000 células). Reconciliar de novo uma página já reconciliada não
    é suportado quando houve bloco com parte fora — o bloco já é só o
    remanescente, e o texto que foi para as células se perderia; o
    orquestrador reconcilia cada página uma vez.

    Bloco com todas as unidades em células é consumido (não sai como
    objeto); com parte fora, o mesmo objeto continua com o que ficou de
    fora (`remanescentes`, aplicado por `reconciliar_pagina` depois da
    passada do OCR, para o OCR subtrair o texto inteiro do bloco); sem
    nenhuma unidade em célula, intocado.
    """
    celulas = [
        (indice_tabela, indice_celula, celula)
        for indice_tabela, estrutura in enumerate(estruturas)
        if estrutura is not None
        for indice_celula, celula in enumerate(estrutura.celulas)
    ]
    reparticao = _Reparticao()
    if not celulas:
        return reparticao
    vistos: set[int] = set()
    for nativo in nativos:
        if id(nativo) in vistos:
            continue
        vistos.add(id(nativo))
        unidades = _unidades(nativo, celulas)
        if unidades is None:
            continue
        dentro: dict[tuple[int, int], list[_Unidade]] = {}
        fora: list[_Unidade] = []
        for unidade in unidades:
            destino = _celula_do_centro(unidade.bbox, celulas)
            if destino is None:
                fora.append(unidade)
            else:
                dentro.setdefault(destino, []).append(unidade)
        if not dentro:
            continue
        for destino, unidades_na_celula in dentro.items():
            reparticao.por_celula.setdefault(destino, []).append((nativo, unidades_na_celula))
        if fora:
            reparticao.remanescentes[id(nativo)] = fora
        else:
            reparticao.consumidos.add(id(nativo))
    return reparticao


def _texto_das_unidades(unidades: list[_Unidade]) -> str:
    """Texto cru das unidades, unidas por um espaço, na ordem do PDF."""
    return " ".join(texto for unidade in unidades if (texto := unidade.texto.strip()))


def _estrutura_preenchida(
    indice_tabela: int, estrutura: EstruturaTabela, reparticao: _Reparticao
) -> EstruturaTabela:
    """A estrutura com o conteúdo de cada célula: um `<p>` por bloco
    nativo, os blocos em ordem de topo e esquerda das suas unidades naquela
    célula (não do bloco inteiro, que pode começar noutra célula, mais
    acima), o texto das unidades de cada bloco junto na ordem do PDF e
    escapado — as linhas são texto cru (frente A3)."""
    novas_celulas: list[CelulaTabela] = []
    for indice_celula, celula in enumerate(estrutura.celulas):
        blocos = reparticao.por_celula.get((indice_tabela, indice_celula))
        if not blocos:
            novas_celulas.append(celula)
            continue
        blocos = sorted(blocos, key=lambda item: min((u.bbox.y0, u.bbox.x0) for u in item[1]))
        html = "".join(
            f"<p>{escape(texto, quote=False)}</p>"
            for _, unidades in blocos
            if (texto := _texto_das_unidades(unidades))
        )
        novas_celulas.append(dataclasses.replace(celula, conteudo=html or None))
    return EstruturaTabela(
        n_linhas=estrutura.n_linhas,
        n_colunas=estrutura.n_colunas,
        celulas=tuple(novas_celulas),
        orfaos=estrutura.orfaos,
    )


def _aplicar_remanescente(nativo: ObjetoGeometrico, fora: list[_Unidade]) -> None:
    """O bloco nativo com parte fora das células passa a ser só essa parte:
    bbox da união das unidades de fora, conteúdo delas (escapado; num
    `<hN>` se o OCR rotulou o bloco como título) e as linhas remontadas com
    elas, para o objeto seguir coerente. Chamado depois da passada do OCR
    — antes dela, o OCR subtrairia só o remanescente do bloco que leu, e o
    texto que foi para as células voltaria como sobra de OCR (medido na
    pesquisa da reabertura)."""
    texto = escape(_texto_das_unidades(fora), quote=False)
    heading = _HEADING_HTML.match(nativo.conteudo or "")
    nativo.conteudo = f"<h{heading.group(1)}>{texto}</h{heading.group(1)}>" if heading else texto
    nativo.bbox = uniao_bbox([unidade.bbox for unidade in fora])
    linhas: list[LinhaNativa] = []
    grupos: list[tuple[LinhaNativa, list[_Unidade]]] = []
    for unidade in fora:
        if unidade.linha is None:
            continue
        if grupos and grupos[-1][0] is unidade.linha:
            grupos[-1][1].append(unidade)
        else:
            grupos.append((unidade.linha, [unidade]))
    for origem, unidades in grupos:
        if len(unidades) == 1 and not unidades[0].palavra:
            linhas.append(origem)
            continue
        palavras = tuple(PalavraNativa(unidade.bbox, unidade.texto) for unidade in unidades)
        linhas.append(
            LinhaNativa(
                bbox=uniao_bbox([palavra.bbox for palavra in palavras]),
                texto=" ".join(palavra.texto for palavra in palavras),
                palavras=palavras,
            )
        )
    nativo.linhas = tuple(linhas)


def _finalizar_sem_ferramenta(objeto: ObjetoGeometrico) -> ObjetoGeometrico:
    """Fecha a proveniência de um objeto roteado a NENHUMA.

    Duas leituras bem distintas escondidas atrás do mesmo `Roteamento.NENHUMA`
    (que só diz "nenhuma ferramenta processa isto"): o objeto já tem
    conteúdo nativo (`Proveniencia.NATIVA` — texto que a Fase 1 já extraiu
    de graça) ou nunca teve conteúdo algum (`Proveniencia.NENHUMA` — vetor
    decorativo, por exemplo). Não confundir os dois enums de mesmo nome:
    este é `Proveniencia` (o que produziu o *conteúdo*), não `Roteamento`
    (qual ferramenta processa).
    """
    if objeto.conteudo:
        objeto.conteudo = _normalizar_para_html(objeto.conteudo)
        objeto.proveniencia = Proveniencia.NATIVA
    else:
        objeto.proveniencia = Proveniencia.NENHUMA
    return objeto


def reconciliar_pagina(
    numero_pagina: int,
    roteados: list[ObjetoRoteado],
    resultado_ocr: ResultadoOCRPagina,
) -> tuple[list[ObjetoGeometrico], list[FalhaRegistrada]]:
    """Funde items 2 (classificação), 3 (tabela) e 4 (OCR) num único mapa
    final de objetos para a página.

    Espera que qualquer `ObjetoRoteado` com `roteamento is PARSER_TABELA` já
    tenha passado por `orquestrador.reconstruir_ou_registrar_falha` (item 7)
    — a reconstrução é geometria pura, não depende do OCR, então roda antes
    desta função ser chamada. `estrutura_tabela is None` nesse roteamento
    significa que a reconstrução falhou (grade insuficiente), e o objeto
    traz a falha registrada; sem falha, `ValueError` (frente C da
    reabertura, 2026-11-30): seria uma tabela que some do Markdown sem
    aviso.

    Tabelas são resolvidas antes dos blocos do OCR: o texto nativo que vira
    célula precisa ser conhecido para não receber rótulo de bloco (uma
    célula não é heading), embora continue sendo subtraído do bloco que o
    cobre; e o destino de cada bloco de tabela do OCR (rótulo `Table` ou
    HTML que começa por `<table>`) depende de a grade que ele lê ter
    recebido texto nativo (`_destino_dos_blocos_table`, frente A1):
    descartado sobre grade com texto, substituto da grade sem texto,
    conteúdo ao lado sobre grades mistas, bloco como os outros sem grade.
    A grade substituída não sai na lista; o objeto do bloco, de
    proveniência OCR e com o rótulo dele, a cobre.

    Objetos roteados a `DESCRICAO_VLM` atravessam sem alteração — é
    trabalho do item 6, que ainda não rodou quando esta função é chamada.

    Devolve `(objetos_finais_da_pagina, falhas)` — falhas separadas para o
    chamador poder agregar num relatório de auditoria por documento, sem
    precisar vasculhar `falhas` de cada objeto de novo. Cada falha aparece
    uma vez: anexada ao objeto que dependia dela, ou sozinha quando nenhum
    objeto dependia (falha de bloco do OCR só sobre texto nativo, falha de
    página sem nada roteado ao OCR — ver `_consolidar_absorvidos`). Toda
    falha anexada a um objeto devolvido aqui está na lista, inclusive a da
    grade de tabela não reconstruível, que chega no objeto (frente C). As
    falhas do OCR chegam por `resultado_ocr.blocos` e
    `resultado_ocr.falha_da_pagina`, não por `resultado_ocr.falhas`, que é
    só a soma das duas.
    """
    absorvidos = [r for r in roteados if r.roteamento is Roteamento.ABSORVIDO_OCR]
    tabelas = [r for r in roteados if r.roteamento is Roteamento.PARSER_TABELA]
    vlm_pendentes = [r for r in roteados if r.roteamento is Roteamento.DESCRICAO_VLM]
    sem_ferramenta = [r for r in roteados if r.roteamento is Roteamento.NENHUMA]
    nativos = _textos_nativos(roteados)
    _escapar_texto_nativo(nativos)

    resultado: list[ObjetoGeometrico] = []
    todas_falhas: list[FalhaRegistrada] = []

    reparticao = _repartir_texto_nativo([roteado.objeto.estrutura_tabela for roteado in tabelas], nativos)
    for indice_tabela, roteado in enumerate(tabelas):
        estrutura = roteado.objeto.estrutura_tabela
        if estrutura is None:
            # Reconstrução falhou no item 3, e a falha está no objeto
            # (`orquestrador.reconstruir_ou_registrar_falha`, frente C da
            # reabertura). O objeto aparece com ela, a Fase 3 emite o marcador
            # no lugar dele, e a falha entra na lista desta página como toda
            # falha anexada a um objeto devolvido aqui. Sem falha, seria a
            # tabela que some do Markdown em silêncio: quem montou a página
            # chamou `reconstruir_tabela` direto.
            if not roteado.objeto.falhas:
                raise ValueError(
                    "objeto roteado a tabela sem estrutura e sem falha registrada: "
                    "use orquestrador.reconstruir_ou_registrar_falha, não reconstruir_tabela "
                    f"(bbox {roteado.objeto.bbox})"
                )
            roteado.objeto.proveniencia = Proveniencia.PARSER_TABELA
            resultado.append(roteado.objeto)
            todas_falhas.extend(roteado.objeto.falhas)
            continue

        roteado.objeto.estrutura_tabela = _estrutura_preenchida(indice_tabela, estrutura, reparticao)
        roteado.objeto.proveniencia = Proveniencia.PARSER_TABELA
        resultado.append(roteado.objeto)

    # Com as células preenchidas, o destino de cada bloco de tabela do OCR
    # (frente A1). A grade vazia que um deles vai substituir sai daqui e
    # passa a ser da passada dos blocos, que a funde ao objeto do bloco.
    destino = _destino_dos_blocos_table(
        resultado_ocr.blocos,
        [roteado.objeto for roteado in tabelas if roteado.objeto.estrutura_tabela is not None],
    )
    pendentes_de_substituicao = {id(grade) for grades in destino.grades_do_bloco.values() for grade in grades}
    resultado = [objeto for objeto in resultado if id(objeto) not in pendentes_de_substituicao]

    ids_consumidos_por_tabela = reparticao.consumidos
    # O texto que virou célula não sai como objeto, mas sua proveniência
    # está decidida — é o que impede `_escapar_texto_nativo` de escapá-lo
    # de novo se esta página for reconciliada outra vez.
    for nativo in nativos:
        if id(nativo) in ids_consumidos_por_tabela:
            nativo.proveniencia = Proveniencia.NATIVA

    consolidados, falhas_absorvidos = _consolidar_absorvidos(
        absorvidos,
        resultado_ocr.blocos,
        numero_pagina,
        nativos,
        ids_consumidos_por_tabela,
        resultado_ocr.falha_da_pagina,
        {
            id_nativo: escape(_texto_das_unidades(fora), quote=False)
            for id_nativo, fora in reparticao.remanescentes.items()
        },
        destino.descartados,
        destino.grades_do_bloco,
        destino.inteiros,
    )
    resultado.extend(consolidados)
    # Já inclui as falhas do OCR que não chegaram a objeto nenhum; as que
    # chegaram estão nos objetos, com a bbox deles. Até a frente A4 a lista
    # do OCR era copiada inteira aqui, e um bloco com erro aparecia duas
    # vezes — `ERRO_FERRAMENTA` com a bbox do bloco e `VAZIO` em cada
    # objeto sob ele.
    todas_falhas.extend(falhas_absorvidos)

    # Só agora, depois da passada do OCR: o bloco com parte nas células
    # passa a ser só o que ficou de fora (ver `_aplicar_remanescente`).
    for nativo in nativos:
        fora = reparticao.remanescentes.pop(id(nativo), None)
        if fora is not None:
            _aplicar_remanescente(nativo, fora)

    for r in sem_ferramenta:
        if id(r.objeto) in ids_consumidos_por_tabela:
            # Conteúdo já apareceu dentro de uma célula — não duplica como
            # objeto solto também.
            continue
        resultado.append(_finalizar_sem_ferramenta(r.objeto))

    for r in vlm_pendentes:
        resultado.append(r.objeto)  # intocado; item 6 finaliza

    return resultado, todas_falhas
