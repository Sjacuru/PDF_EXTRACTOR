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
indicador ordinal; tokens só de pontuação descartados (marcador de lista
desenhado como vetor chega ao OCR como "•" e não é conteúdo).

A única fração aqui é "maioria" (mais da metade dos caracteres iguais) —
desempate natural, não limiar calibrado contra corpus. Limitações, todas
visíveis na saída (a sobra sai marcada como OCR), nenhuma silenciosa:
palavra que o OCR partiu em duas vira fragmento de sobra; palavra lida
errada em mais da metade dos caracteres vira sobra. A única perda
silenciosa que resta é palavra nova parecida com uma nativa não lida na
mesma lacuna. Referência externa: `dinglehopper` (avaliação de OCR,
Staatsbibliothek zu Berlin) alinha OCR com texto de referência pelo mesmo
`rapidfuzz.distance.Levenshtein.editops`.
"""

from __future__ import annotations

import html
import re
from collections import Counter
from collections.abc import Iterable, Iterator

from rapidfuzz.distance import Indel, Levenshtein

# Mais da metade dos caracteres iguais: é o que faz duas palavras de uma
# mesma lacuna contarem como a mesma palavra lida com erro.
SIMILARIDADE_MINIMA_POR_PALAVRA = 0.5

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
    string vazia quando o nativo explica o bloco inteiro. Palavra sem
    nenhum caractere alfanumérico nunca entra na sobra.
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
    é "lido" por bloco nenhum.
    """
    if not any(_chave(palavra) for palavra in _palavras(texto_nativo)):
        return False
    return not palavras_nao_explicadas([texto_bloco], texto_nativo)


def palavras_nao_explicadas(textos_referencia: Iterable[str], texto: str) -> str:
    """Palavras de `texto` que nenhum dos `textos_referencia` explica, pelo
    alinhamento descrito na docstring do módulo — na forma original,
    separadas por espaço; só as que têm algum caractere alfanumérico."""
    palavras_ocr = [palavra for palavra in _palavras(texto) if _chave(palavra)]
    chaves_ocr = [_chave(palavra) for palavra in palavras_ocr]
    chaves_nativas = [
        chave for texto_referencia in textos_referencia for chave in map(_chave, _palavras(texto_referencia)) if chave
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

    return " ".join(
        palavra
        for palavra, foi_explicada in zip(palavras_ocr, explicada)
        if not foi_explicada and any(caractere.isalnum() for caractere in palavra)
    )
