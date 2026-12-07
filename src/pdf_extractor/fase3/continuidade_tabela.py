"""Continuidade de tabela entre páginas (Ramo 3 da Fase 3, item 6).

Segunda passada em nível de documento da fase, depois da detecção de
cabeçalho/rodapé repetido (item 3, que tira do corpo o que se repete na
mesma posição entre páginas) e da ordem de leitura por página (item 5):
percorre os pares de páginas consecutivas e descobre quando a última tabela
de uma página e a primeira da seguinte são dois trechos de uma mesma tabela
cortada pela quebra de página. Não funde nada — cada trecho continua preso
à sua página, como todo objeto desde a Fase 1 — e devolve só a ligação
(`ContinuidadeTabela`), com o número de linhas iniciais da continuação que
repetem o cabeçalho e devem ser descartadas ao serializar (item 8 da
Fase 3, serialização de tabela). Tabela em três ou mais páginas vira uma
cadeia de ligações par a par.

Prática consultada antes de desenhar
------------------------------------

- Heurística da Microsoft para o Azure Document Intelligence (blog da
  comunidade, abril de 2024; código em microsoft/Form-Recognizer-Toolkit):
  páginas adjacentes, só parágrafos com papel de cabeçalho, rodapé ou
  número de página entre as duas tabelas, mesmo número de colunas,
  cabeçalho repetido removido antes de concatenar. Sem limiar numérico. É
  a formulação mais próxima desta.
- Marker (`marker/processors/llm/llm_table_merge.py`): páginas
  consecutivas, a maior das duas tabelas com mais de 60% da altura da
  página, uma só tabela numa das páginas, diferença de colunas menor que 2
  ou de linhas menor que 5 — seis constantes numéricas — e um LLM decide no
  fim.
- PubTables-v2 (arXiv 2512.10888, dezembro de 2025): classificador treinado
  para "a última tabela da página continua na seguinte?" (F1 0,99 no
  próprio dataset); funde quando o número de colunas coincide.
- super.AI, LlamaParse, Tensorlake, Unstructured: número de colunas igual
  e, nos três últimos, um modelo decide. Docling não funde (issues 2976 e
  2060 abertas em outubro de 2026).

Todos trabalham com bbox estimada por modelo, então nenhum compara largura
de coluna nem cabeçalho de forma exata. Aqui as fronteiras vêm do parser da
Fase 2 (`fase2/tabela.py`), exatas até o piso de ruído, e o conteúdo das
células é texto nativo — o que permite testes exatos, sem limiar.

As quatro verificações, na ordem em que rodam
---------------------------------------------

Candidato de um par de páginas (N, N+1): a última tabela na ordem de
leitura de N e a primeira na de N+1 — o pré-filtro do Ramo 3, que
reaproveita a ordem do item 5 em vez de olhar qualquer par de tabelas do
documento. Tabela com falha registrada não é candidata: a serialização a
emite como marcador de falha (item 10), e uma ligação com ela deixaria as
linhas do outro trecho sem lugar para sair.

1. **Nada que a serialização emita como texto entre os trechos.** Na
   página N, nenhum texto de corpo nem objeto com falha registrada cujo
   centro vertical fique abaixo da borda inferior da tabela anterior; na
   N+1, nenhum cujo centro fique acima da borda superior da continuação —
   contando só os objetos cuja faixa horizontal se sobrepõe à da grade,
   para uma coluna vizinha não bloquear uma tabela que continua dentro da
   sua própria coluna. Texto de corpo é objeto com conteúdo nativo ou de
   OCR, sem falha, cujo rótulo semântico não é `PageHeader` nem
   `PageFooter`. Objeto com falha registrada conta porque a serialização
   emite um marcador de falha no lugar dele (Ramo 7 da Fase 3, marcador
   por tipo de falha) e porque o detector viu texto ali. Imagem descrita
   por VLM e vetor decorativo não contam (a transcrição de uma imagem com
   texto chega da Fase 2 como texto de OCR, e conta como tal). Uma
   legenda, um título ou campos de assinatura entre as duas tabelas são o
   único sinal que separa duas tabelas de mesmo modelo (no manual real:
   "ANEXO F" acima da tabela seguinte, "Preenchido por: Data:" abaixo da
   anterior). A verificação é geométrica, não "nada depois na ordem de
   leitura": o texto nativo que atravessava duas células ficava solto
   dentro da tabela e vinha depois dela na ordem, sem estar abaixo dela.
   Desde a frente A2 da reabertura da Fase 2 (2026-11-30) esse texto é
   repartido entre as células, e só sobra solto o que a grade errada não
   reparte (DAN-0003) — a verificação continua geométrica. As
   exclusões vêm do que o pipeline já produz: o cabeçalho de página do
   manual chega como texto de OCR rotulado `PageHeader`, com bbox que varia
   entre páginas e que o item 3 nem sempre agrupa; o fundo decorativo ganha
   descrição de VLM, que não é texto do documento. Excluir um objeto desta
   verificação não o tira da saída — ele continua sendo emitido onde está
   (ou, agrupado pelo item 3, no topo do documento); só não impede a
   ligação.

   A borda da tabela é a envoltória exata das células, não a bbox do
   objeto da Fase 1, que pode vir inflada por decoração fundida ao mesmo
   grupo vetorial (DAN-0003; no manual, 16 pt a mais à direita na p.47).
   "Abaixo" e "acima" valem pelo centro vertical do objeto, não pela caixa
   inteira: a caixa de texto do PyMuPDF invade a borda de uma tabela
   vizinha por fração de ponto (no manual, o título "G1 – CONTRATO…" fica
   a 1,8 pt da tabela), e exigir a caixa inteira fora deixaria uma legenda
   encostada passar; o texto solto entre duas células tem o centro dentro
   da tabela.

   Os blocos que o item 3 tirou do corpo podem ser devolvidos a esta
   verificação (`blocos_repetidos`): um título numerado na mesma posição
   em páginas consecutivas ("Quadro 1", "Quadro 2") tem a assinatura de um
   contador de página e sai do corpo como se fosse rodapé — sem vê-lo, duas
   tabelas distintas de mesmo modelo seriam ligadas. Com OCR, cabeçalho e
   rodapé de verdade chegam rotulados `PageHeader`/`PageFooter` e seguem
   não bloqueando (o critério da heurística da Microsoft). Sem rótulo, como
   no pipeline de validação sem modelo, um número de página devolvido
   bloqueia — por isso o parâmetro é opcional, e o orquestrador (item 11 da
   Fase 3) decide passá-lo.
2. **Mesma estrutura.** Mesmo `n_colunas` e mesmas larguras de coluna,
   cada uma dentro de `PISO_RUIDO_EXTRACAO`. Larguras, não posições:
   margens espelhadas deslocam a continuação na horizontal sem mudar
   largura alguma (a NBR 14724 prescreve anverso e verso com margens
   trocadas; o Word tem "margens espelho"; o LaTeX, `twoside`). As larguras
   saem das arestas das células que o parser entrega, colapsadas quando
   distam menos que o piso.
3. **Cabeçalho repetido.** Linhas da continuação comparadas com as da
   anterior a partir do topo, célula a célula (coluna, colspan, rowspan e
   tokens sem tag — `cabecalho_rodape.tokens_sem_tags`), parando na
   primeira linha diferente. Comparação exata, sem `difflib` nem
   porcentagem, pelo mesmo motivo do item 3: cabeçalho repetido por um
   gerador de documento é idêntico ao original. O número devolvido é o da
   última linha com conteúdo dentro dessa corrida, mais um: linha vazia no
   fim da corrida não é reivindicada, porque não diz nada. Uma linha tem
   conteúdo quando alguma célula com texto a cobre — ancorada nela ou
   atravessando-a por `rowspan` (cabeçalho do Anexo H do manual:
   "Responsável" e "Tarefas" com rowspan 2 ao lado dos meses empilhados) —,
   e o corte nunca cai dentro de uma célula mesclada: se cairia, recua até
   a âncora dela.
4. **Regra da cópia.** Se a corrida cobre a continuação inteira e a última
   linha dela tem conteúdo, a segunda tabela é uma cópia da primeira, ou
   do começo dela (o mesmo formulário impresso duas vezes), não
   continuação: nenhuma ligação. Sem isso a serialização descartaria a
   segunda tabela inteira como cabeçalho repetido — perda silenciosa, a
   pior categoria do projeto. Linhas vazias no fim não contam como
   evidência de cópia: um formulário em branco cortado pela página repete o
   cabeçalho e segue com linhas vazias, e deve ligar.

Revisões ao texto do Ramo 3 (aprovadas em 2026-10-27)
-----------------------------------------------------

O Ramo 3 do grill-me da Fase 3 (continuidade de conteúdo entre páginas:
parágrafo adiado no DAN-0007, tabela tratada aqui) previa só o pré-filtro
por ordem de leitura, a confirmação estrutural por "fronteiras de coluna
alinhadas" e o cabeçalho por `difflib.SequenceMatcher`. Três mudanças,
medidas antes de propor: (1) a verificação de texto entre os trechos
(acima), que no manual é redundante com a estrutura, mas é o único sinal
entre tabelas de mesmo modelo com legenda entre elas; (2) larguras em vez
de posições, pelas margens espelhadas; (3) comparação exata de cabeçalho,
com a regra da linha vazia e a regra da cópia.

Refinamentos impostos pela revisão adversarial (2026-10-27)
-----------------------------------------------------------

Dois agentes independentes revisaram o módulo contra o desenho aprovado,
com contraexemplos rodados. O que mudou, cada item reversível ao desenho:
centro vertical em vez de caixa inteira na verificação 1; envoltória exata
das células em vez da bbox da Fase 1; objeto com falha registrada passa a
bloquear (o desenho dizia que não contava — invertido pelo argumento do
marcador de falha e do detector); `blocos_repetidos` opcional; o corte do
cabeçalho nunca dentro de célula mesclada; arestas colapsadas dentro do
piso; `ContinuidadeTabela` com igualdade por identidade.

Limitações (erro visível, nunca perda)
---------------------------------------

- Duas tabelas de mesmo modelo com conteúdo diferente e nada entre elas
  são ligadas; só o conteúdo (numeração que recomeça) as distingue, e
  decidir por conteúdo é a categoria que o DAN-0007 adia.
- Duas cópias em branco de um formulário, em páginas consecutivas, são
  ligadas (linha vazia não é evidência de cópia).
- Uma linha de dados idêntica, célula a célula, à linha de mesma posição
  da tabela anterior, logo depois do cabeçalho repetido, é descartada como
  parte do cabeçalho.
- Legenda, nota ou linha "continua na próxima página" sob o primeiro
  trecho impede a ligação: a tabela sai em dois pedaços. Toco de falha
  entre os trechos também impede (DAN-0009: região que o OCR omitiu).
- Linha cortada ao meio pela página sai como duas linhas.
- Gerador que reajusta a largura das colunas em cada página não liga.
- Tabelas lado a lado na mesma página: a última na ordem de leitura é a da
  direita; se a cortada pela página é a da esquerda, a continuação é
  ligada à da direita (mesma estrutura) ou fica sem ligação (estrutura
  diferente). Não há regra sem constante que separe "lado a lado" de
  "fluxo em duas colunas", onde a última na ordem é a certa.
- Continuação só com as linhas do cabeçalho é cópia: sai como tabela
  própria, sem ligação.
- "Entre os trechos" é geométrico: numa página de duas colunas, a coluna
  esquerda inteira de texto, que vem antes da tabela na ordem de leitura,
  não bloqueia uma tabela no topo da coluna direita.
- Sem `blocos_repetidos`, um título numerado na mesma posição em páginas
  consecutivas, removido pelo item 3, não é visto por esta verificação.
- Só tabela com `estrutura_tabela` (grade vetorial) é candidata. A tabela
  que a reconciliação da Fase 2 emite como HTML do OCR (bloco `Table` sem
  grade nossa, ou no lugar de uma grade sem texto nativo; frente A1 da
  reabertura, DAN-0006) fica fora, e conta como texto de corpo entre os
  trechos: um `<table>` do OCR entre duas tabelas nossas impede a ligação.

Custo: linear no número de objetos por página, mais a ordenação das células
das tabelas candidatas. Medido com o pipeline sem modelo — introspecção
nativa, parser de tabela, reconciliação com OCR vazio
(`scripts/validar_continuidade_tabela.py`); a exclusão por `PageHeader` e
por descrição de VLM vem das validações da Fase 2 e dos testes unitários,
não desta medição — e registrado em
docs/validacao/fase3-item6-continuidade-tabela-real.md: manual real, 8
pares com tabela nas duas páginas → 1 ligação (checklist G1, páginas 43→44
contadas de 1, cinco linhas de cabeçalho repetidas, larguras idênticas a
0,0 pt); os outros 7 rejeitados por título acima da segunda tabela ou
campos de assinatura abaixo da primeira. Sintético de 11 casos e 23 páginas
(`tests/fixtures/gerar_pdf_tabela_continuada.py`): todos os pares como
esperado, exceto o caso que codifica a primeira limitação acima.
"""

from __future__ import annotations

from collections.abc import Sequence

from pdf_extractor.fase3.cabecalho_rodape import tokens_sem_tags
from pdf_extractor.fase3.geometria import (
    PISO_RUIDO_EXTRACAO,
    mesma_coordenada,
    sobrepoe_na_horizontal,
)
from pdf_extractor.fase3.modelos import BlocoRepetido, ContinuidadeTabela
from pdf_extractor.modelos import BoundingBox, EstruturaTabela, ObjetoGeometrico, Proveniencia

# Rótulos do OCR de página inteira (surya/layout/label.py) para o que o
# documento repete por página e não pertence ao corpo. Um objeto com um
# destes rótulos entre dois trechos de tabela não impede a ligação — e
# continua sendo emitido pela serialização, onde estiver.
ROTULOS_DE_MARGEM = frozenset({"PageHeader", "PageFooter"})

Linha = tuple[tuple[int, int, int, tuple[str, ...]], ...]


def detectar_continuidade_tabelas(
    paginas_ordenadas: Sequence[Sequence[ObjetoGeometrico]],
    blocos_repetidos: Sequence[BlocoRepetido] = (),
) -> list[ContinuidadeTabela]:
    """Liga os trechos de uma mesma tabela em páginas consecutivas.

    `paginas_ordenadas` são as páginas do corpo, cada uma já na ordem de
    leitura (`ordem_leitura.ordenar_pagina`), depois de o item 3 ter tirado
    cabeçalho/rodapé repetido. `blocos_repetidos`, se passado, devolve as
    ocorrências desses blocos à verificação de texto entre os trechos (ver
    a verificação 1 no módulo); elas nunca entram na saída.

    Devolve as ligações na ordem das páginas, no máximo uma por par
    consecutivo; nada é alterado, e os objetos referenciados são os mesmos
    da entrada — quem consome mapeia por `id`, nunca por igualdade de
    campos (duas tabelas iguais em páginas diferentes são objetos
    distintos). Numa cadeia, o trecho do meio é a `continuacao` de uma
    ligação e o `anterior` da seguinte.
    """
    devolvidos = _ocorrencias_por_pagina(blocos_repetidos)
    ligacoes: list[ContinuidadeTabela] = []
    for numero in range(len(paginas_ordenadas) - 1):
        pagina, pagina_seguinte = paginas_ordenadas[numero], paginas_ordenadas[numero + 1]
        tabelas, tabelas_seguinte = _tabelas(pagina), _tabelas(pagina_seguinte)
        if not tabelas or not tabelas_seguinte:
            continue
        anterior, continuacao = tabelas[-1], tabelas_seguinte[0]
        if _ha_bloqueio_abaixo([*pagina, *devolvidos.get(numero, [])], anterior) or _ha_bloqueio_acima(
            [*pagina_seguinte, *devolvidos.get(numero + 1, [])], continuacao
        ):
            continue
        estrutura_anterior = anterior.estrutura_tabela
        estrutura_continuacao = continuacao.estrutura_tabela
        assert estrutura_anterior is not None and estrutura_continuacao is not None
        if not _mesma_estrutura(estrutura_anterior, estrutura_continuacao):
            continue
        repetidas = _linhas_de_cabecalho_repetidas(estrutura_anterior, estrutura_continuacao)
        if repetidas is None:
            continue
        ligacoes.append(ContinuidadeTabela(anterior, continuacao, repetidas))
    return ligacoes


def _ocorrencias_por_pagina(blocos_repetidos: Sequence[BlocoRepetido]) -> dict[int, list[ObjetoGeometrico]]:
    por_pagina: dict[int, list[ObjetoGeometrico]] = {}
    for bloco in blocos_repetidos:
        for ocorrencia, pagina in zip(bloco.ocorrencias, bloco.paginas):
            por_pagina.setdefault(pagina, []).append(ocorrencia)
    return por_pagina


def _tabelas(pagina: Sequence[ObjetoGeometrico]) -> list[ObjetoGeometrico]:
    """Trechos candidatos: estrutura de tabela e nenhuma falha registrada.

    Objeto com falha vira marcador de falha na serialização (item 10), não
    tabela — ligá-lo faria as linhas da continuação não sair em lugar
    nenhum. Hoje a Fase 2 não produz tabela com estrutura e falha juntas —
    a grade que o parser não reconstrói chega sem estrutura e com falha
    (frente C da reabertura da Fase 2), e não é candidata de qualquer jeito;
    é guarda de contrato entre os itens 6 e 8 (achado da revisão do item 8).
    """
    return [objeto for objeto in pagina if objeto.estrutura_tabela is not None and not objeto.falhas]


def e_texto_de_corpo(objeto: ObjetoGeometrico) -> bool:
    """Texto que o documento diz, fora de cabeçalho e rodapé de página.

    Conteúdo nativo ou de OCR, de objeto que não é tabela nem tem falha
    registrada, com rótulo semântico fora de `ROTULOS_DE_MARGEM`. Descrição
    de VLM é o que nós dizemos sobre uma imagem, não texto do documento;
    vetor decorativo nem chega aqui (não é nó de leitura). A transcrição de
    uma imagem com texto chega da Fase 2 como texto de OCR e conta.
    """
    return (
        bool(objeto.conteudo)
        and not objeto.falhas
        and objeto.estrutura_tabela is None
        and objeto.proveniencia in (Proveniencia.NATIVA, Proveniencia.OCR)
        and objeto.rotulo_semantico not in ROTULOS_DE_MARGEM
    )


def _bloqueia(objeto: ObjetoGeometrico) -> bool:
    """O que a serialização emitiria entre os trechos como texto ou como
    marcador de falha — e que, por isso, impede a ligação."""
    return e_texto_de_corpo(objeto) or bool(objeto.falhas)


def envoltoria_da_grade(tabela: ObjetoGeometrico) -> BoundingBox:
    """Caixa exata das células; a bbox do objeto só quando não há célula."""
    estrutura = tabela.estrutura_tabela
    if estrutura is None or not estrutura.celulas:
        return tabela.bbox
    caixas = [celula.bbox for celula in estrutura.celulas]
    return BoundingBox(
        min(caixa.x0 for caixa in caixas),
        min(caixa.y0 for caixa in caixas),
        max(caixa.x1 for caixa in caixas),
        max(caixa.y1 for caixa in caixas),
    )


def _centro_vertical(caixa: BoundingBox) -> float:
    return (caixa.y0 + caixa.y1) / 2


def _ha_bloqueio_abaixo(objetos: Sequence[ObjetoGeometrico], tabela: ObjetoGeometrico) -> bool:
    """Algum objeto que bloqueia, na mesma faixa horizontal, com o centro
    abaixo da borda inferior da grade."""
    caixa = envoltoria_da_grade(tabela)
    return any(
        _bloqueia(objeto)
        and sobrepoe_na_horizontal(objeto.bbox, caixa)
        and _centro_vertical(objeto.bbox) >= caixa.y1 - PISO_RUIDO_EXTRACAO
        for objeto in objetos
    )


def _ha_bloqueio_acima(objetos: Sequence[ObjetoGeometrico], tabela: ObjetoGeometrico) -> bool:
    """Algum objeto que bloqueia, na mesma faixa horizontal, com o centro
    acima da borda superior da grade."""
    caixa = envoltoria_da_grade(tabela)
    return any(
        _bloqueia(objeto)
        and sobrepoe_na_horizontal(objeto.bbox, caixa)
        and _centro_vertical(objeto.bbox) <= caixa.y0 + PISO_RUIDO_EXTRACAO
        for objeto in objetos
    )


def larguras_de_coluna(estrutura: EstruturaTabela) -> list[float]:
    """Larguras entre arestas verticais consecutivas das células, da esquerda
    para a direita — a assinatura da grade, invariante a deslocamento.
    Arestas a menos que o piso de ruído uma da outra são a mesma aresta."""
    arestas: list[float] = []
    for x in sorted({celula.bbox.x0 for celula in estrutura.celulas} | {celula.bbox.x1 for celula in estrutura.celulas}):
        if not arestas or x - arestas[-1] > PISO_RUIDO_EXTRACAO:
            arestas.append(x)
    return [direita - esquerda for esquerda, direita in zip(arestas, arestas[1:])]


def _mesma_estrutura(a: EstruturaTabela, b: EstruturaTabela) -> bool:
    if a.n_colunas != b.n_colunas:
        return False
    larguras_a, larguras_b = larguras_de_coluna(a), larguras_de_coluna(b)
    return len(larguras_a) == len(larguras_b) and all(
        mesma_coordenada(x, y) for x, y in zip(larguras_a, larguras_b)
    )


def _linhas(estrutura: EstruturaTabela) -> list[Linha]:
    """Uma assinatura por linha da grade: as células que começam nela, da
    esquerda para a direita, cada uma como (coluna, colspan, rowspan, tokens)."""
    por_linha: list[list[tuple[int, int, int, tuple[str, ...]]]] = [[] for _ in range(estrutura.n_linhas)]
    for celula in estrutura.celulas:
        tokens = tuple(tokens_sem_tags(celula.conteudo)) if celula.conteudo else ()
        por_linha[celula.linha].append((celula.coluna, celula.colspan, celula.rowspan, tokens))
    return [tuple(sorted(celulas)) for celulas in por_linha]


def _linhas_com_conteudo(estrutura: EstruturaTabela) -> list[bool]:
    """Para cada linha, se alguma célula com texto a cobre — ancorada nela ou
    atravessando-a por `rowspan`."""
    cobertas = [False] * estrutura.n_linhas
    for celula in estrutura.celulas:
        if celula.conteudo and tokens_sem_tags(celula.conteudo):
            for linha in range(celula.linha, celula.linha + celula.rowspan):
                cobertas[linha] = True
    return cobertas


def _linhas_de_cabecalho_repetidas(anterior: EstruturaTabela, continuacao: EstruturaTabela) -> int | None:
    """Quantas linhas iniciais da continuação repetem as da anterior; `None`
    quando a continuação é uma cópia (ver a regra da cópia no módulo)."""
    linhas_anterior, linhas_continuacao = _linhas(anterior), _linhas(continuacao)
    if not linhas_continuacao:
        return 0
    corrida = 0
    while (
        corrida < min(len(linhas_anterior), len(linhas_continuacao))
        and linhas_anterior[corrida] == linhas_continuacao[corrida]
    ):
        corrida += 1
    com_conteudo = _linhas_com_conteudo(continuacao)
    ultima_com_conteudo = max((indice for indice in range(corrida) if com_conteudo[indice]), default=-1)
    if corrida == len(linhas_continuacao) and ultima_com_conteudo == len(linhas_continuacao) - 1:
        return None
    repetidas = ultima_com_conteudo + 1
    # Nunca cortar uma célula mesclada ao meio: recua até a âncora dela.
    while True:
        atravessadas = [
            celula.linha
            for celula in continuacao.celulas
            if celula.linha < repetidas < celula.linha + celula.rowspan
        ]
        if not atravessadas:
            return repetidas
        repetidas = min(atravessadas)
