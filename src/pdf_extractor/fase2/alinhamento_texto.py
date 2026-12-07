"""Alinhamento de texto do OCR com texto nativo (Fase 2, reabertura do item 5).

Responde a uma pergunta só: do que o OCR de página inteira leu num bloco,
o que **não** está no texto nativo que a Fase 1 já extraiu por baixo desse
bloco? Essa parte — a *sobra* — é o único conteúdo que o bloco pode
acrescentar ao documento; o resto já existe no objeto nativo, exato e de
graça, e repetir o bloco inteiro o duplicaria (o bug que reabriu o item 5:
cada parágrafo nativo coberto por um bloco saía duas vezes, uma nativa e
uma marcada como OCR).

A posição do texto dentro do bloco não é conhecida — o Surya devolve uma
bbox por bloco, não por palavra — então a única forma de separar o que é
nativo do que é novo é comparar os textos. A comparação tem que tolerar o
ruído normal do OCR (acento, caixa, pontuação, hifenização de fim de
linha, uma letra trocada) sem jamais "explicar" texto novo com texto
nativo que o OCR não leu. Duas formulações anteriores falharam nisso de
forma silenciosa, medidas antes de escolher esta: Levenshtein por
caractere no bloco inteiro gasta os caracteres nativos que não casam como
substituições em cima do texto novo (a legenda de uma figura desaparece
atrás de um parágrafo que o bloco só cobria em parte); Levenshtein por
palavra com substituição livre pareia palavras parecidas mas diferentes
("segunda", nativa e não lida, com "Legenda", nova). A regra usa
Levenshtein em duas granularidades, cada uma onde é segura:

1. **Palavras, só inserção e exclusão** (distância Indel: substituir custa
   o mesmo que excluir e inserir). O alinhamento ancora apenas em palavras
   idênticas, nunca pareia palavras diferentes; o que fica entre âncoras
   forma lacunas, com palavras nativas de um lado e do OCR do outro.
2. **Caracteres, dentro de cada lacuna.** Palavra do OCR é pareada com a
   palavra nativa mais parecida ainda livre da mesma lacuna se a maioria
   dos caracteres coincide — tolera "Acordao", "2O1O", "Plenario". Como o
   pareamento nunca cruza lacunas, uma palavra nativa que o OCR não leu
   não explica texto novo em outro ponto do bloco.
3. **Ordem.** Palavra do OCR ainda sem par cuja chave sobra entre as
   nativas não casadas conta como explicada: o OCR pode ler dois objetos
   nativos em ordem diferente da geométrica. É um multiconjunto — cada
   palavra nativa explica uma ocorrência; se o OCR leu três cópias de uma
   linha e há duas nativas, uma sobra.

Os dois lados passam pela mesma normalização: tags HTML e entidades
removidas (o OCR devolve `<b>`, `<li>`, `<input .../>`) — tag de bloco
vira espaço, tag inline (`<sup>`, `<sub>`, `<b>`, `<i>`...) some sem deixar
espaço, porque o PyMuPDF cola o sobrescrito à palavra ("51.629/20221,")
enquanto o OCR o marca ("51.629/2022<sup>1</sup>,"; caso real do manual,
que deixava um "1" solto na sobra); hifenização de fim de linha juntada
(token terminado em hífen seguido de palavra em minúscula — o PyMuPDF
preserva o hífen e une as linhas com espaço, o OCR costuma juntar); chave
em `casefold` sem pontuação nas pontas, com sinal de grau igualado ao
indicador ordinal.

**Símbolo isolado** — token sem nenhum caractere alfanumérico ("•", "&",
"+", "–", "§", "”", "[...]") — não entra no alinhamento: não há o que
comparar nele, e o mesmo sinal pode não existir dos dois lados (o
marcador de lista do manual é, no texto nativo, um caractere de uso
privado da fonte Wingdings, U+F0B7 ou U+F0FC, que o OCR lê como "•"; um
marcador desenhado como vetor nem chega ao texto nativo). Entra na sobra
por três regras, olhando a palavra mais próxima antes dele e a mais
próxima depois, na leitura do OCR:

1. entre duas palavras novas, sempre: "Tom & Jerry", "2 + 2 = 4";
2. na fronteira com o texto nativo e na ponta do bloco, só pelo lado a
   que o sinal se prende por natureza: pontuação de abertura (parêntese,
   colchete, aspas — classes Unicode Ps e Pi) e os sinais que precedem o
   número que introduzem ("§", "¶") acompanham a palavra seguinte;
   pontuação de fechamento (Pe, Pf) e os sinais que seguem o número ("%",
   "‰") acompanham a anterior — o fechamento conta mesmo com pontuação de
   frase colada depois ("”.", "),", "[...]:"); token que abre e fecha
   ("[...]", "(…)") é uma unidade e acompanha qualquer vizinha nova. Recupera o "(§ 4º,
   art.17 …)" de uma citação nova logo depois de uma frase nativa, o "§
   1º" que abre um parágrafo novo, o "”" e o "%" que fecham texto novo;
3. fora disso, fica fora: hífen, travessão, "&", "+", "#", "~", ">", aspas
   retas, "..." e marcadores de lista de qualquer glifo, que não dizem de
   que lado estão. O marcador antes de uma palavra que o nativo explica
   fica fora, e nenhum símbolo isolado "-", "~", ">" ou "#" abre a sobra —
   que no Markdown viraria lista, cerca de código, citação ou título (uma
   palavra pode: "-5 graus", ">5 itens" abrem a sobra como abririam o
   texto do documento).

Uma sobra feita só de símbolos não existe: todo símbolo que entra tem uma
palavra nova ao lado. Uma que comece por "[...]:" seria definição de link
no Markdown, e some do texto renderizado; a serialização escapa isso no
início da linha (item 7 da Fase 3), para qualquer texto.

Até 2026-11-09 todo símbolo era descartado, e com ele `&`, `+`, `=`, `§`
e aspas de texto novo, em silêncio (achado da revisão da frente A3 da
reabertura da Fase 2). A regra 1 sozinha, aprovada primeiro, perdia os
casos da 2 — onde símbolo isolado de fato aparece em texto pt-BR: no
texto nativo do manual, "§ 1º" abre parágrafo, "(§" cita artigo seis
vezes, "”" e "[...]" fecham citação. Uma versão intermediária, "ao menos
uma vizinha nova", foi reprovada pela revisão adversarial: começava a
sobra por "- ", "[...]:" e "~~~~~", e trazia o marcador do item nativo
("Legenda nova •"). As regras 2 e 3 foram aprovadas pelo usuário em
2026-11-10, medidas contra outras três em 22 casos da revisão (com os
desfechos escolhidos pelo revisor): a regra 1 sozinha acertava 15; uma
direcional com lista de marcadores acertava os 22, como esta, ao custo de
uma lista de glifos que nunca fecha. A lista da regra 2 é fechada e
definicional — sinais que por definição vêm antes ou depois do que
acompanham —, não constante de leiaute.

A única fração aqui é "maioria" (mais da metade dos caracteres iguais) —
desempate natural, não limiar calibrado contra corpus. Limitações
visíveis na saída (a sobra sai marcada como OCR): palavra que o OCR
partiu em duas vira fragmento de sobra; palavra lida errada em mais da
metade dos caracteres vira sobra; símbolo nunca é casado com o do
nativo, então um "[...]" que o nativo também tem sai de novo quando
acompanha texto novo (nativo "trabalhistas [...]", OCR "trabalhistas
[...] com vista": sobra "[...] com vista"). Perdas silenciosas que restam: palavra
nova parecida com uma nativa não lida na mesma lacuna; símbolo da regra
3 na fronteira com o nativo ("Termo – definição nova", com "Termo"
nativo, perde o travessão, que liga as duas partes; aspas retas, que não
dizem se abrem ou fecham); e símbolo que o OCR leu entre duas palavras
que o nativo explica, tratado como desenho do texto nativo — como o
marcador —, mesmo quando é um símbolo de conteúdo desenhado como vetor no
meio de um parágrafo nativo. E a perda que a revisão da frente A1 da
reabertura da Fase 2 mediu (2026-12-01): o alinhamento não sabe qual
ocorrência de uma palavra o nativo explica. Uma palavra do bloco igual a
uma do nativo — ou parecida na maioria dos caracteres, dentro de uma
lacuna — conta como explicada mesmo quando é outra ocorrência, e sai da
sobra; pelo multiconjunto (regra 3), basta estar em qualquer lugar do
nativo. Um bloco do OCR que lê uma tabela e um parágrafo nativo vizinho
com "de" e "Valor" perde "de" e o rótulo de coluna "Valor". A
alternativa medida — subtrair só o nativo de que o bloco explica a
maioria das palavras — faria 31 blocos do manual saírem inteiros,
duplicando texto: um parágrafo nativo que cobre vários blocos do OCR é
lido em minoria por cada um deles. Fica como limitação (decisão do
usuário, 2026-12-07); o bloco de tabela que substitui uma grade não
subtrai nada (`reconciliacao._destino_dos_blocos_table`), e é onde o
risco era maior. Referência externa: `dinglehopper` (avaliação de OCR,
Staatsbibliothek zu Berlin) alinha OCR com texto de referência pelo mesmo
`rapidfuzz.distance.Levenshtein.editops`.
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator

from rapidfuzz.distance import Indel, Levenshtein

# Mais da metade dos caracteres iguais: é o que faz duas palavras de uma
# mesma lacuna contarem como a mesma palavra lida com erro.
SIMILARIDADE_MINIMA_POR_PALAVRA = 0.5

# Regra 2 do símbolo isolado: sinais que por definição precedem o número
# que introduzem ("§ 1º", "¶ 3") ou o seguem ("50 %", "3 ‰").
_PRECEDEM_O_NUMERO = frozenset("§¶")
_SEGUEM_O_NUMERO = frozenset("%‰")
# Pontuação de frase que pode vir colada depois de um fechamento ("”.").
_PONTUACAO_DE_FRASE = ".,;:!?…"

_TAG_INLINE = re.compile(r"</?(?:sup|sub|b|i|u|s|em|strong)\b[^>]*>", re.IGNORECASE)
_TAG_HTML = re.compile(r"<[^>]+>")
_PONTUACAO_NAS_PONTAS = re.compile(r"^[\W_]+|[\W_]+$")


def _palavras(conteudo: str) -> list[str]:
    """Tokens do texto sem HTML, com hifenização de fim de linha juntada.

    Tag inline some sem deixar espaço (sobrescrito fica colado à palavra,
    como o PyMuPDF o entrega); qualquer outra tag vira espaço. "fisca-"
    seguido de "lização" vira "fiscalização"; um hífen sozinho ("a - b") ou
    um token seguido de palavra em maiúscula ("Guarda-" "Chuva" não ocorre
    como hifenização de linha) ficam como estão.
    """
    sem_inline = _TAG_INLINE.sub("", conteudo)
    tokens = html.unescape(_TAG_HTML.sub(" ", sem_inline)).split()
    palavras: list[str] = []
    for token in tokens:
        anterior = palavras[-1] if palavras else ""
        if len(anterior) > 1 and anterior.endswith("-") and token[:1].islower():
            palavras[-1] = anterior[:-1] + token
        else:
            palavras.append(token)
    return palavras


def _chave(palavra: str) -> str:
    """Forma comparável da palavra: sinal de grau (°) igualado ao indicador
    ordinal (º) — "N° 05/2017" digitado com grau no documento, "Nº" lido
    pelo OCR, caso real do manual —, depois sem pontuação nas pontas e em
    `casefold`. A troca vem antes da limpeza porque "°" é símbolo (seria
    removido como pontuação) e "º" é letra (fica). Vazia para token só de
    pontuação."""
    return _PONTUACAO_NAS_PONTAS.sub("", palavra.replace("°", "º")).casefold()


def _lacunas(opcodes: list) -> Iterator[tuple[int, int, int, int]]:
    """Trechos não-iguais consecutivos do alinhamento, fundidos num só:
    `(i1, i2, j1, j2)` — palavras nativas `[i1:i2]` e do OCR `[j1:j2]`."""
    lacuna: tuple[int, int, int, int] | None = None
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            if lacuna is not None:
                yield lacuna
                lacuna = None
        elif lacuna is None:
            lacuna = (i1, i2, j1, j2)
        else:
            lacuna = (lacuna[0], i2, lacuna[2], j2)
    if lacuna is not None:
        yield lacuna


def sobra_do_ocr(textos_nativos: Iterable[str], texto_ocr: str) -> str:
    """O que o OCR leu no bloco e o texto nativo por baixo não explica.

    `textos_nativos` na ordem geométrica de leitura (de cima para baixo,
    da esquerda para a direita); a regra 3 da docstring do módulo cobre o
    caso em que o OCR leu em outra ordem. Devolve as palavras não
    explicadas na forma em que o OCR as escreveu, separadas por espaço —
    string vazia quando o nativo explica o bloco inteiro. Símbolo isolado
    entra pelas três regras da docstring do módulo: entre duas palavras
    novas, ou pelo lado a que se prende por natureza.
    """
    return palavras_nao_explicadas(textos_nativos, texto_ocr)


def bloco_le_o_texto(texto_bloco: str, texto_nativo: str) -> bool:
    """O bloco do OCR explica todas as palavras do texto nativo — é este
    objeto que o OCR leu ali. Mesmo alinhamento de `sobra_do_ocr`, nos
    papéis invertidos: o bloco é a referência, o nativo é o texto a
    explicar. É o critério da reconciliação para transferir rótulo e nível
    de heading ao texto nativo, no lugar de fração de área: a bbox do bloco
    é estimativa do VLM (deslocada até ~12 pt na validação contra o manual
    real) e uma linha de título tem ~12 pt de altura — fração de área
    recusava justamente os títulos. Texto nativo sem nenhuma palavra não
    é "lido" por bloco nenhum. Símbolo isolado do nativo não decide: só
    entra no resultado de `palavras_nao_explicadas` ao lado de uma palavra
    não explicada, que já basta para recusar.
    """
    if not any(_e_palavra(token) for token in _palavras(texto_nativo)):
        return False
    return not palavras_nao_explicadas([texto_bloco], texto_nativo)


def tem_palavra(conteudo: str) -> bool:
    """O texto, sem as tags e com as entidades resolvidas, tem ao menos uma
    palavra — um token com caractere alfanumérico, a mesma definição do
    alinhamento. Um `<table>` só de células vazias, de traços ou de
    reticências não tem. É o critério da reconciliação para um bloco
    `Table` do OCR substituir uma grade sem texto (frente A1 da reabertura
    da Fase 2, 2026-12-01): sem palavra, a leitura do OCR não diz mais que a
    grade vazia, que é geometria exata, e a grade fica — um formulário em
    branco de documento nativo continua formulário em branco."""
    return any(_e_palavra(token) for token in _palavras(conteudo))


def explica_alguma_palavra(textos_referencia: Iterable[str], texto: str) -> bool:
    """Algum dos `textos_referencia` explica ao menos uma palavra de `texto`,
    pelo alinhamento de `sobra_do_ocr`.

    Quando nenhuma é explicada, o texto nativo sob um bloco do OCR não é o
    que o bloco leu (a caixa estimada do bloco só encosta num parágrafo
    vizinho), e a reconciliação emite o bloco inteiro, com o HTML dele, em
    vez da sobra achatada num `<p>` — títulos, listas, negrito e a
    estrutura de uma tabela do OCR preservados (frente A1 da reabertura da
    Fase 2, decisão do usuário em 2026-12-01: para qualquer rótulo, não só
    `Table`). Contado por palavra, não pela string da sobra: os símbolos
    isolados entram ou não na sobra pelas regras de vizinhança da docstring
    do módulo, e um símbolo junto do nativo não decide nada.

    Limitação, a mesma do alinhamento (docstring do módulo): dentro de uma
    lacuna, uma palavra do bloco e uma do nativo com a maioria dos
    caracteres em comum contam como a mesma lida com erro ("Programa" e
    "parágrafo"), e uma palavra igual conta mesmo sendo outra ocorrência;
    um bloco sem relação com o nativo vizinho passa a explicar uma palavra,
    sai pela sobra achatada, sem a estrutura, e **sem as palavras que o
    alinhamento deu ao nativo** — "Programa" some da sobra. É perda, não
    só estrutura (a primeira versão desta docstring dizia o contrário;
    achado da revisão da frente A1)."""
    palavras_do_texto = sum(_e_palavra(token) for token in _palavras(texto))
    palavras_na_sobra = sum(
        _e_palavra(token) for token in palavras_nao_explicadas(textos_referencia, texto).split()
    )
    return palavras_na_sobra < palavras_do_texto


def _e_palavra(token: str) -> bool:
    """Token com ao menos um caractere alfanumérico; o resto é símbolo
    isolado, que não entra no alinhamento."""
    return any(caractere.isalnum() for caractere in token)


def _lados_do_simbolo(token: str) -> tuple[bool, bool]:
    """Regra 2 da docstring do módulo: `(acompanha a seguinte, acompanha a
    anterior)`. Abertura (Ps, Pi) ou sinal que precede o número no começo
    do token; fechamento (Pe, Pf) ou sinal que segue o número no fim, sem
    contar a pontuação de frase que vem depois dele ("”.", "),", "[...]:"
    — achado da revisão adversarial: olhando só o último caractere, esses
    fechamentos saíam da sobra). Token que abre e fecha acompanha os dois
    lados; token só de pontuação de frase ("...") e o que não abre nem
    fecha são a regra 3."""
    nucleo = token.rstrip(_PONTUACAO_DE_FRASE)
    if not nucleo:
        return False, False
    seguinte = unicodedata.category(nucleo[0]) in ("Ps", "Pi") or nucleo[0] in _PRECEDEM_O_NUMERO
    anterior = unicodedata.category(nucleo[-1]) in ("Pe", "Pf") or nucleo[-1] in _SEGUEM_O_NUMERO
    return seguinte, anterior


def _palavra_vizinha_anterior(status: list[bool | None]) -> list[bool | None]:
    """Para cada posição, o status da palavra mais próxima antes dela
    (`True` nova, `False` explicada; `None` se não há palavra antes).
    Símbolos têm status `None` e são pulados."""
    vizinhas: list[bool | None] = []
    ultima: bool | None = None
    for estado in status:
        vizinhas.append(ultima)
        if estado is not None:
            ultima = estado
    return vizinhas


def palavras_nao_explicadas(textos_referencia: Iterable[str], texto: str) -> str:
    """Palavras de `texto` que nenhum dos `textos_referencia` explica, pelo
    alinhamento descrito na docstring do módulo — na forma original,
    separadas por espaço, com os símbolos isolados que as três regras da
    docstring do módulo fazem acompanhar uma palavra que sai, na posição
    em que estavam."""
    tokens = _palavras(texto)
    indices_de_palavra = [k for k, token in enumerate(tokens) if _e_palavra(token)]
    chaves_ocr = [_chave(tokens[k]) for k in indices_de_palavra]
    chaves_nativas = [
        _chave(token)
        for texto_referencia in textos_referencia
        for token in _palavras(texto_referencia)
        if _e_palavra(token)
    ]

    explicada = [False] * len(chaves_ocr)
    casada = [False] * len(chaves_nativas)
    opcodes = list(Indel.opcodes(chaves_nativas, chaves_ocr))
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            explicada[j1:j2] = [True] * (j2 - j1)
            casada[i1:i2] = [True] * (i2 - i1)

    for i1, i2, j1, j2 in _lacunas(opcodes):
        livres = list(range(i1, i2))
        for j in range(j1, j2):
            if not livres:
                break
            similaridade = {
                i: Levenshtein.normalized_similarity(chaves_nativas[i], chaves_ocr[j]) for i in livres
            }
            melhor = max(livres, key=similaridade.__getitem__)
            if similaridade[melhor] > SIMILARIDADE_MINIMA_POR_PALAVRA:
                explicada[j] = True
                casada[melhor] = True
                livres.remove(melhor)

    nao_casadas = Counter(chave for chave, foi_casada in zip(chaves_nativas, casada) if not foi_casada)
    for j, chave in enumerate(chaves_ocr):
        if not explicada[j] and nao_casadas[chave] > 0:
            explicada[j] = True
            nao_casadas[chave] -= 1

    # Status por token: palavra nova (True), palavra explicada (False),
    # símbolo isolado (None) — decidido pelas palavras vizinhas.
    status: list[bool | None] = [None] * len(tokens)
    for j, k in enumerate(indices_de_palavra):
        status[k] = not explicada[j]
    antes = _palavra_vizinha_anterior(status)
    depois = _palavra_vizinha_anterior(status[::-1])[::-1]

    def sai(k: int) -> bool:
        if status[k] is not None:
            return status[k]
        if antes[k] is True and depois[k] is True:
            return True
        seguinte, anterior = _lados_do_simbolo(tokens[k])
        return (seguinte and depois[k] is True) or (anterior and antes[k] is True)

    return " ".join(token for k, token in enumerate(tokens) if sai(k))
