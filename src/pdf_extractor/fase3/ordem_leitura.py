"""Ordem de leitura por página (Ramo 1 da Fase 3).

Passada por página da fase: recebe os objetos de corpo de uma página — o que
sobrou depois que `cabecalho_rodape` tirou o que se repete entre páginas — e
devolve, em ordem de leitura, os objetos que a serialização vai emitir.

Ordenação topológica por par (Breuel, "High Performance Document Layout
Analysis", 2003; implementação original em `ocrolib/psegutils.py` do
repositório ocropus/ocropy, função `reading_order`): para cada par de
objetos decide-se, só pela geometria dos dois, se um precede o outro, e a
ordem final é uma ordenação topológica dessas precedências. Nenhuma
constante de leiaute — nem vão mínimo de coluna, nem fração da largura da
página, nem limiar de sobreposição; a única tolerância é o piso de ruído de
coordenada (`geometria.PISO_RUIDO_EXTRACAO`). O `ReadingOrderPredictor` do
Docling, que chega à mesma família de algoritmo, carrega uma dúzia de
constantes numéricas (ramo `main` de outubro de 2026), sete delas de leiaute
— dilatação até 15% da largura da página, IoU vertical de 0,8, separador
mínimo de 8% da largura, régua preenchida de até 3,5 pt de espessura... — e
as demais tolerâncias e tetos; serviu de referência para a estrutura, não
para os números.

Duas regras de precedência entre dois nós u e v:

1. **Vertical.** As faixas horizontais se sobrepõem e a borda superior de u
   está acima da de v. Borda superior, como no código do Breuel, e não "u
   termina antes de v começar": assim dois objetos que se sobrepõem
   verticalmente (bbox-união da reconciliação que avança sobre o vizinho,
   texto sobre figura) continuam ordenados, em vez de ficarem sem relação.

2. **Horizontal.** Sem sobreposição horizontal, u inteiramente à esquerda de
   v, e nenhum **separador** entre os dois — qualquer outro objeto da página
   cuja faixa vertical cruza a faixa vertical conjunta de u e v e cuja faixa
   horizontal começa antes da borda direita de u e termina depois da borda
   esquerda de v: atravessa a calha entre os dois, venha de onde vier. É o
   que impede a coluna da esquerda de uma zona de "furar" por baixo de um
   título, de uma régua ou de uma figura de largura total e preceder a
   coluna da direita da zona de cima. Um separador que contém os dois
   (moldura desenhada em volta da zona) não conta: está em volta do par, não
   entre ele. Ignorar também o que contém só um dos dois foi testado e cria
   ciclos: um toco — fragmento de glifo vetorial que nenhum bloco do OCR
   cobriu e ficou com falha `VAZIO` — dentro da bbox-união de um objeto
   nascido de um bloco do OCR deixava de ser separado por ele do cabeçalho
   da página e ganhava "está à esquerda do cabeçalho" (página 4 do Diário
   Oficial de teste, páginas contadas de 1 — `scripts/validar_ordem_leitura.py`
   imprime o índice a partir de 0: 3 ciclos; 0 com a regra atual).

**Nó** é o que a serialização vai emitir: objeto com conteúdo, com
estrutura de tabela, com falha registrada (o marcador de falha sai na
posição certa) ou imagem (sempre leva marca — descrição ou
falha). Vetor decorativo — sem conteúdo, sem tabela, sem falha — não é nó:
nada é emitido dele; entra só como separador, e uma régua horizontal de
largura total é o separador mais comum entre duas zonas de colunas. Pô-lo
no grafo foi testado e só criou ciclos: 2 contra 0 na página 4 do Diário
Oficial, 2 contra 0 na página 5, 105 contra 103 na página 3 degradada (sob
a regra de contenção anterior, 10 e 253). Imagem e tabela são nós e, como
todo nó, separadores: uma figura atravessando as duas colunas de uma zona
separa o que está acima dela do que está abaixo, e a leitura sai por bandas
— coluna esquerda e direita de cima, figura, esquerda e direita de baixo. O
Docling faz o mesmo (figura e tabela bloqueiam a relação esquerda-direita);
o ocropy, que só põe linhas de texto no grafo, leria as colunas inteiras —
as duas leituras são defensáveis, e saber se a figura interrompe um artigo
ou separa dois é conteúdo, não geometria.

**Ordenação e desempate.** Ordenação topológica de Kahn: a cada passo sai,
entre os nós sem predecessor pendente, o de menor `(y0, x0)` — o mais alto
e, à mesma altura, o mais à esquerda. Coordenadas exatas, sem o piso de
ruído: entre dois nós que as regras não ordenaram, qualquer diferença é a
melhor informação disponível; um empate de verdade cai para `(y1, x1)` e,
só entre caixas idênticas, para a posição na sequência de entrada. O
grill-me tinha fixado o desempate como "ler da esquerda para a direita
antes de descer"; medido no protótipo, isso erra justamente onde o desempate
decide: com duas zonas de colunas separadas por uma régua, o desempate por
`x0` lê o primeiro objeto da zona de baixo antes da coluna direita da zona
de cima (4 de 36 pares invertidos; 0 por topo). "Esquerda antes de descer"
já está garantido pela regra horizontal — coluna da esquerda inteira antes
da da direita — e não precisa, nem pode, estar no desempate. A
implementação do próprio Breuel percorre as linhas na ordem em que o
chamador as numerou (varredura de cima para baixo) e puxa à frente de cada
uma só o que a precede — onde as regras não decidem, vale o topo, por um
mecanismo diferente do de Kahn. Se em algum passo não há nó sem
predecessor (as duas regras formaram um ciclo — possível com caixas que se
sobrepõem de formas incomuns, como as centenas de tocos de falha de uma
página em que o OCR perdeu uma coluna), sai o menor pela mesma chave entre
os restantes: resultado determinístico, nunca uma exceção, e a ordem só se
degrada localmente.

Limitações conhecidas — em todas o erro é visível (ordem trocada), nunca
perda de conteúdo:

- rodapé ou legenda curto, alinhado à esquerda, abaixo de uma zona de
  colunas e sem cruzar a coluna da direita: é lido antes dela, porque para
  a geometria é indistinguível do fim da coluna da esquerda (o Docling
  tende ao mesmo: liga cima/baixo só o que se sobrepõe na horizontal, e o
  rodapé curto se prende ao fim da coluna da esquerda). Rodapé repetido
  entre páginas já saiu do corpo no Ramo 2;
- duas zonas de colunas empilhadas sem nenhum separador entre elas: a
  geometria é a de duas colunas longas, e a coluna esquerda de baixo é
  lida antes da direita de cima — só conteúdo decide (DAN-0008);
- linha curta centralizada sobre linha curta alinhada à esquerda, como
  objetos separados: a regra horizontal dispara entre objetos
  verticalmente disjuntos e a linha de baixo sai primeiro (manual real,
  "Lei 14.133/2021" sobre "Art. 7º [...]:"). Na granularidade de bloco do
  OCR de página inteira não ocorreu;
- figura atravessando as colunas: leitura por bandas, descrita acima.

Custo: pares de nós vezes separadores, O(n²·m). Página normal (dezenas de
nós) sai em milissegundos; a página do Diário Oficial em que o OCR perdeu
uma coluna (282 nós, quase todos tocos de falha) levou 3 s no protótipo, e
um teste adversarial com 300 caixas pequenas aleatórias levou 10–17 s (o
custo cresce ao cubo) — fora do perfil de qualquer página real, registrado
aqui para não surpreender. Aceitável sob "fidelidade acima de velocidade",
e sem valor ser rápido numa página cuja saída já é majoritariamente
marcador de falha.
"""

from __future__ import annotations

from collections.abc import Sequence

from pdf_extractor.fase3.geometria import PISO_RUIDO_EXTRACAO, sobrepoe_na_horizontal
from pdf_extractor.modelos import BoundingBox, ObjetoGeometrico, TipoObjeto


def e_no_de_leitura(objeto: ObjetoGeometrico) -> bool:
    """Objeto que a serialização emite e que, por isso, recebe posição na ordem.

    Texto (conteúdo), tabela (estrutura), qualquer objeto com falha
    registrada e toda imagem. O que fica de fora é vetor decorativo.
    """
    return (
        objeto.tipo_preliminar is TipoObjeto.IMAGEM
        or bool(objeto.conteudo)
        or objeto.estrutura_tabela is not None
        or bool(objeto.falhas)
    )


def _acima(a: BoundingBox, b: BoundingBox) -> bool:
    """Borda superior de a acima da de b — vale mesmo que as caixas se
    sobreponham verticalmente (ocropy)."""
    return a.y0 < b.y0 - PISO_RUIDO_EXTRACAO


def _inteiramente_a_esquerda(a: BoundingBox, b: BoundingBox) -> bool:
    """a termina antes de b começar, encostar dentro do piso incluso —
    o lado esquerdo do complemento de `geometria.sobrepoe_na_horizontal`."""
    return a.x1 <= b.x0 + PISO_RUIDO_EXTRACAO


def _contem(w: BoundingBox, u: BoundingBox) -> bool:
    """w contém u com folga do piso para dentro: uma moldura desenhada
    rente ao texto ainda o contém."""
    return (
        w.x0 <= u.x0 + PISO_RUIDO_EXTRACAO
        and w.y0 <= u.y0 + PISO_RUIDO_EXTRACAO
        and w.x1 >= u.x1 - PISO_RUIDO_EXTRACAO
        and w.y1 >= u.y1 - PISO_RUIDO_EXTRACAO
    )


def _separa(w: BoundingBox, u: BoundingBox, v: BoundingBox) -> bool:
    """w fica entre u (à esquerda) e v: cruza a faixa vertical conjunta dos
    dois e atravessa a calha entre eles — começa antes da borda direita de
    u e termina depois da borda esquerda de v, venha de onde vier. Moldura
    em volta do par (contém os dois) não está entre eles."""
    if _contem(w, u) and _contem(w, v):
        return False
    if w.y1 <= min(u.y0, v.y0) + PISO_RUIDO_EXTRACAO:
        return False
    if w.y0 >= max(u.y1, v.y1) - PISO_RUIDO_EXTRACAO:
        return False
    return w.x0 < u.x1 - PISO_RUIDO_EXTRACAO and w.x1 > v.x0 + PISO_RUIDO_EXTRACAO


def _precede(i: int, j: int, caixas: Sequence[BoundingBox]) -> bool:
    """As duas regras para o par (i, j): vertical se as faixas horizontais se
    sobrepõem; senão horizontal — u inteiramente à esquerda de v e nenhum dos
    outros objetos separa os dois."""
    u, v = caixas[i], caixas[j]
    if sobrepoe_na_horizontal(u, v):
        return _acima(u, v)
    if not _inteiramente_a_esquerda(u, v):
        return False
    return not any(k != i and k != j and _separa(w, u, v) for k, w in enumerate(caixas))


def ordenar_pagina(objetos: Sequence[ObjetoGeometrico]) -> list[ObjetoGeometrico]:
    """Ordem de leitura dos nós de uma página.

    Devolve lista nova com os objetos que a serialização vai emitir (ver
    `e_no_de_leitura`), na ordem de leitura; vetor decorativo não aparece
    na saída, mas participa como separador. A sequência de entrada não é
    alterada; os objetos são os mesmos, não cópias.
    """
    caixas = [objeto.bbox for objeto in objetos]
    nos = [k for k, objeto in enumerate(objetos) if e_no_de_leitura(objeto)]
    sucessores: dict[int, list[int]] = {k: [] for k in nos}
    pendentes: dict[int, int] = {k: 0 for k in nos}  # predecessores ainda não emitidos
    for i in nos:
        for j in nos:
            if i != j and _precede(i, j, caixas):
                sucessores[i].append(j)
                pendentes[j] += 1

    def chave(k: int) -> tuple[float, float, float, float, int]:
        # o mais alto, depois o mais à esquerda, depois o resto da caixa;
        # o índice de entrada só desempata caixas idênticas
        caixa = caixas[k]
        return (caixa.y0, caixa.x0, caixa.y1, caixa.x1, k)

    restantes = set(nos)
    ordem: list[int] = []
    while restantes:
        # sem nó disponível, as regras formaram um ciclo: rompe pelo mesmo critério do desempate
        disponiveis = [k for k in restantes if pendentes[k] == 0] or list(restantes)
        proximo = min(disponiveis, key=chave)
        ordem.append(proximo)
        restantes.remove(proximo)
        for sucessor in sucessores[proximo]:
            pendentes[sucessor] -= 1
    return [objetos[k] for k in ordem]
