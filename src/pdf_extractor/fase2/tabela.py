"""Parser de tabela da Fase 2 (item 3): reconstrói a grade de uma tabela a
partir dos traços vetoriais que a compõem.

Contém também a definição geométrica de "isto é uma grade ortogonal
regular" (`forma_grade`), usada pela classificação (item 2) para decidir se
um `VETOR_GRAFICO` é tabela. Existe uma única definição para os dois módulos
não poderem divergir no primeiro caso estranho: item 2 decide se é tabela,
item 3 reconstrói a mesma coisa que decidiu.

## Histórico da heurística (duas versões anteriores falharam contra o corpus real)

A primeira versão contava traços com orientação dominante, sem mais nada.
Falso positivo em qualquer bloco de texto com borda: num documento cujo
texto é contorno vetorial, a haste de uma letra conta como traço vertical.

A segunda versão exigia que o traço atravessasse >=50% da bbox do objeto —
corrigia esse falso positivo, mas criava falso negativo em tabela com
células mescladas: numa linha totalmente mesclada não existe divisória
vertical alguma cobrindo aquele trecho, e a tabela real do Anexo D (manual
de 48 páginas, página 40) é majoritariamente mesclada — título, "Contrato
n°", "Processo de contratação" e as 7 instruções atravessam todas as
colunas. A bbox do grupo, inflada por desenhos decorativos que a Fase 1
fundiu ao mesmo componente conectado, piorava a conta.

A versão atual conta **cruzamentos reais** entre traço horizontal e
vertical. Linha de grade cruza repetidamente outras linhas de grade; borda
de moldura só cruza nos 4 cantos; haste de letra não cruza nada. Testada
contra os 6 casos reais conhecidos (2 tabelas do PDF sintético, 2 falsos
positivos do PDF de glifo vetorial, 2 tabelas do manual com mescla) — única
das três que acerta as 6. Ver `docs/fases/fase2.md` > "Validação do item 3
(parser de tabela) contra o manual real" para o
histórico completo, incluindo o caso espelhado (lista com bordas, 1 coluna)
que motivou o limiar ser simétrico entre as duas direções.

## Sombreado não é traço (reabertura da Fase 2, 2026-11-05)

As três versões acima decidiam *quais traços formam grade*; a reabertura
corrigiu *o que é um traço*. Até então, todo retângulo com orientação
dominante contava, pelo centro — inclusive o sombreado de célula, que o PDF
do manual (impresso em PDF pelo doPDF a partir do Word) desenha exatamente
como desenha a borda: retângulo preenchido, `type='f'`, sem `width`; entre
os atributos que o PyMuPDF devolve, só a cor os distingue, e cor é
conteúdo. O sombreado vem em dois retângulos por célula: o interior da
célula, entre as bordas, e a caixa da linha de texto, recuada uns 3 pt na
horizontal e com a base que nem sempre coincide com a borda de baixo. Cada
um virava uma fronteira horizontal no meio da linha: 30 das 212 fronteiras
das 10 tabelas do manual, com linhas-fatia de 2 a 9 pt, `rowspan` espúrio
(o cabeçalho de meses da p.47, que a validação do item 3 atribuiu a uma
"moldura decorativa", era isso) e títulos soltos fora da célula. A regra
nova está em `_orientacao`; a alternativa "contar as duas arestas do
retângulo" foi medida e reprovada (só desloca a fronteira fantasma para a
base da caixa da linha, que não coincide com borda alguma). Medição completa
em `docs/validacao/fase2-reabertura-pesquisa.md`, relatório 4, e
`docs/validacao/fase2-reabertura-B-sombreado.md`.
"""

from __future__ import annotations

from pdf_extractor.modelos import BoundingBox, CelulaTabela, EstruturaTabela

# Quanto uma dimensão precisa superar a outra para o traço contar como reta
# orientada. Traços de tabela costumam ser degenerados (espessura zero), mas
# bordas com espessura real também precisam passar — daí um fator, não uma
# exigência de espessura exatamente zero.
RAZAO_MINIMA_RETA = 4.0

# Duas posições dentro desta distância (pt) são a mesma fronteira. Mesmo
# valor que `agrupar_por_conectividade` usa na Fase 1 — duas tolerâncias
# diferentes para a mesma escala de ruído de desenho tendem a divergir em
# algum caso sem que ninguém lembre por quê. É também, pela mesma razão, a
# espessura máxima de uma linha (`_orientacao`): as duas arestas de uma
# linha caem na mesma fronteira; um retângulo cujas arestas cairiam em duas
# fronteiras é região preenchida, não linha.
TOLERANCIA_COLAPSO = 2.0

# Mínimos para considerar que os traços formam grade: cruzamentos reais e
# fronteiras distintas em cada direção. Simétrico de propósito — um limiar
# maior numa direção só que na outra passou a heurística num caso espelhado
# construído para testar exatamente essa assimetria (lista com bordas,
# 1 coluna, 6 linhas), que não é tabela.
CRUZAMENTOS_MINIMOS = 6
FRONTEIRAS_MINIMAS = 3  # por direção: exige ao menos 2 linhas e 2 colunas reais


def _orientacao(caixa: BoundingBox) -> str | None:
    """Classifica um traço como 'h' (horizontal), 'v' (vertical) ou None.

    None cobre três casos: bloco sem orientação dominante (um retângulo
    cheio, uma curva, o quadradinho de canto de uma grade desenhada célula
    a célula); o ponto degenerado de dimensão zero nos dois eixos, que não
    é reta em direção alguma; e o retângulo orientado mais espesso que
    `TOLERANCIA_COLAPSO`, que é área preenchida — sombreado de célula,
    barra de fundo de título —, não linha.

    O terceiro caso entrou na reabertura da Fase 2 (ver a docstring do
    módulo). O critério é estrutural, não um limiar medido no corpus: um
    traço é linha quando suas duas arestas cairiam na mesma fronteira, e
    "mesma fronteira" já é definida por `TOLERANCIA_COLAPSO` em
    `_colapsar`. Nas 10 tabelas do manual as bordas têm de 0,24 a 0,96 pt e
    os sombreados de 8,4 a 16,8 pt; a regra não depende desse vão, e
    qualquer documento cujo sombreado fosse mais fino que 2 pt o teria
    contado como linha antes e depois dela (erro visível: linha-fatia).

    Pontos cegos, aceitos e fixados em teste (nenhum caso no corpus: as
    bordas do manual vão de 0,24 a 0,96 pt e as do Diário Oficial são
    traços degenerados). Em todos eles nenhum texto se perde, só estrutura,
    e nenhuma falha é registrada:

    - Tabela só com bordas mais grossas que 2 pt deixa de ser grade. O texto
      sai como parágrafos (em documento de glifo vetorial, como o OCR o
      entregar — ver a frente A1 da reabertura); a estrutura se perde sem
      aviso, a família do DAN-0004. Desenhada célula a célula, essa tabela
      já falhava antes desta regra, em `_cobre_intervalo` (mescla espúria:
      a lacuna entre segmentos consecutivos é o quadradinho do canto, da
      espessura da borda perpendicular, e passava da tolerância).
    - Moldura externa mais grossa que 2 pt sobre bordas internas finas: a
      grade encolhe para o miolo de bordas finas, e o texto das linhas e
      colunas externas sai como parágrafo fora da tabela.
    - Separador mais grosso que 2 pt entre bordas finas (o traço sob o
      cabeçalho, por exemplo): as duas linhas que ele separa saem fundidas
      numa só, com o texto das duas dentro das mesmas células.

    Antes desta regra os dois últimos casos saíam certos. A troca foi
    aceita com a medição na mão: o sombreado quebrava cinco das dez
    tabelas reais do corpus; a borda grossa não aparece em nenhuma.

    `get_drawings()` entrega um caminho por desenho, e o orquestrador passa
    a caixa do caminho inteiro: uma linha de um segmento só, com `width`,
    chega degenerada e não é afetada; um retângulo traçado (célula
    desenhada como contorno) ou um caminho com vários segmentos (grade
    inteira num desenho só) chega como a caixa do conjunto. Isso nunca foi
    reconhecido como borda — antes desta regra virava fronteira fantasma no
    meio da caixa, agora é área. Limitação do contrato entre orquestrador e
    parser, anterior a esta regra, registrada no DAN-0004.
    """
    largura = caixa.x1 - caixa.x0
    altura = caixa.y1 - caixa.y0

    if min(largura, altura) > TOLERANCIA_COLAPSO:
        return None
    if largura > 0 and largura >= altura * RAZAO_MINIMA_RETA:
        return "h"
    if altura > 0 and altura >= largura * RAZAO_MINIMA_RETA:
        return "v"
    return None


def _colapsar(posicoes: list[float], tolerancia: float = TOLERANCIA_COLAPSO) -> list[float]:
    """Agrupa posições próximas numa única fronteira.

    Cobre duas fontes de duplicação: uma borda desenhada como retângulo fino
    gera dois traços quase coincidentes, e uma linha com espessura real vira
    um retângulo, não uma reta ideal — os dois lados desse retângulo não
    podem contar como duas fronteiras.
    """
    if not posicoes:
        return []
    ordenadas = sorted(posicoes)
    fronteiras = [ordenadas[0]]
    for posicao in ordenadas[1:]:
        if posicao - fronteiras[-1] > tolerancia:
            fronteiras.append(posicao)
    return fronteiras


def _calcular_grade(
    retas: tuple[BoundingBox, ...] | list[BoundingBox],
) -> tuple[int, list[float], list[float]]:
    """Conta cruzamentos e calcula as fronteiras candidatas de uma grade.

    Devolve `(n_cruzamentos, fronteiras_h, fronteiras_v)`. Um cruzamento é
    contado quando um traço horizontal e um vertical se tocam dentro da
    tolerância de colapso — não exige coordenadas exatas, porque o próprio
    PyMuPDF não garante que os extremos de duas primitivas desenhadas
    separadamente coincidam ao bit.
    """
    horizontais = [r for r in retas if _orientacao(r) == "h"]
    verticais = [r for r in retas if _orientacao(r) == "v"]

    n_cruzamentos = 0
    for h in horizontais:
        centro_y = (h.y0 + h.y1) / 2
        for v in verticais:
            centro_x = (v.x0 + v.x1) / 2
            if (
                h.x0 - TOLERANCIA_COLAPSO <= centro_x <= h.x1 + TOLERANCIA_COLAPSO
                and v.y0 - TOLERANCIA_COLAPSO <= centro_y <= v.y1 + TOLERANCIA_COLAPSO
            ):
                n_cruzamentos += 1

    fronteiras_h = _colapsar([(h.y0 + h.y1) / 2 for h in horizontais])
    fronteiras_v = _colapsar([(v.x0 + v.x1) / 2 for v in verticais])
    return n_cruzamentos, fronteiras_h, fronteiras_v


def forma_grade(retas: tuple[BoundingBox, ...] | list[BoundingBox]) -> bool:
    """Decide se um conjunto de traços forma grade ortogonal regular.

    Heurística deliberadamente enviesada para um lado: sob o modo híbrido,
    classificar tabela como texto perde estrutura, mas o inverso não perde
    conteúdo — o OCR de página inteira cobre o texto de qualquer forma. Na
    dúvida, portanto, o resultado é **não** é tabela.
    """
    n_cruzamentos, fronteiras_h, fronteiras_v = _calcular_grade(retas)

    return (
        n_cruzamentos >= CRUZAMENTOS_MINIMOS
        and len(fronteiras_h) >= FRONTEIRAS_MINIMAS
        and len(fronteiras_v) >= FRONTEIRAS_MINIMAS
    )


def _cobre_intervalo(
    segmentos: list[tuple[float, float]], inicio: float, fim: float
) -> bool:
    """True se os segmentos, juntos, cobrem [inicio, fim] sem lacuna maior
    que `TOLERANCIA_COLAPSO`.

    Existe porque uma divisória real de tabela raramente é um traço
    contínuo: PyMuPDF frequentemente devolve a borda de cada célula como
    primitiva própria, então a divisória entre duas linhas aparece como
    vários segmentos curtos lado a lado — um por coluna — em vez de um
    traço só cobrindo a largura inteira. Medido no manual (Anexo D,
    página 40): a divisória sob o cabeçalho da tabela é literalmente 7
    segmentos de ~0.5pt de distância entre si, um por coluna. Exigir um
    único traço cobrindo o intervalo inteiro (versão anterior) fazia a
    detecção de mescla nunca encontrar essa divisória e fundir o
    cabeçalho com a linha de dados abaixo — falso positivo de mescla.
    """
    relevantes = sorted(
        s for s in segmentos if s[1] >= inicio - TOLERANCIA_COLAPSO and s[0] <= fim + TOLERANCIA_COLAPSO
    )
    if not relevantes or relevantes[0][0] > inicio + TOLERANCIA_COLAPSO:
        return False

    coberto_ate = relevantes[0][1]
    for inicio_segmento, fim_segmento in relevantes[1:]:
        if inicio_segmento > coberto_ate + TOLERANCIA_COLAPSO:
            return False
        coberto_ate = max(coberto_ate, fim_segmento)

    return coberto_ate >= fim - TOLERANCIA_COLAPSO


def _tem_traco_horizontal(
    retas: tuple[BoundingBox, ...] | list[BoundingBox], y: float, x0: float, x1: float
) -> bool:
    """True se, juntos, os traços horizontais na posição `y` cobrem [x0, x1].

    "Juntos cobrem", não "um traço cobre": ver `_cobre_intervalo`. Usado
    para decidir se uma célula continua mesclada com a de baixo.
    """
    segmentos = [
        (reta.x0, reta.x1)
        for reta in retas
        if _orientacao(reta) == "h" and abs((reta.y0 + reta.y1) / 2 - y) <= TOLERANCIA_COLAPSO
    ]
    return _cobre_intervalo(segmentos, x0, x1)


def _tem_traco_vertical(
    retas: tuple[BoundingBox, ...] | list[BoundingBox], x: float, y0: float, y1: float
) -> bool:
    """True se, juntos, os traços verticais na posição `x` cobrem [y0, y1].

    Espelha `_tem_traco_horizontal`; usado para decidir se uma célula
    continua mesclada com a da direita.
    """
    segmentos = [
        (reta.y0, reta.y1)
        for reta in retas
        if _orientacao(reta) == "v" and abs((reta.x0 + reta.x1) / 2 - x) <= TOLERANCIA_COLAPSO
    ]
    return _cobre_intervalo(segmentos, y0, y1)


def _margens_orfas(
    bbox: BoundingBox | None,
    grade_x0: float,
    grade_y0: float,
    grade_x1: float,
    grade_y1: float,
) -> tuple[BoundingBox, ...]:
    """Calcula as faixas da bbox original do objeto que ficam fora da grade.

    `bbox` costuma ser maior que a grade reconstruída porque a Fase 1
    funde ao mesmo `VETOR_GRAFICO` qualquer desenho que toque o mesmo
    componente conectado — inclusive decoração sem relação com a tabela
    (527 setinhas soltas pela página, no caso real que motivou isto) ou,
    no caso do Anexo H do manual, uma última coluna cujo texto de cabeçalho
    (`'D'` de "Dezembro") sobrevive no PDF mesmo sem a divisória vetorial
    que a delimitaria.

    Cada lado que extrapola vira uma faixa retangular própria — não uma
    tentativa de recortar a forma exata do que sobra, que exigiria saber
    onde está o conteúdo (trabalho do item 5, que ainda não rodou aqui).
    """
    if bbox is None:
        return ()

    margens = []
    if bbox.x1 > grade_x1 + TOLERANCIA_COLAPSO:
        margens.append(BoundingBox(grade_x1, grade_y0, bbox.x1, grade_y1))
    if bbox.x0 < grade_x0 - TOLERANCIA_COLAPSO:
        margens.append(BoundingBox(bbox.x0, grade_y0, grade_x0, grade_y1))
    if bbox.y1 > grade_y1 + TOLERANCIA_COLAPSO:
        margens.append(BoundingBox(bbox.x0, grade_y1, bbox.x1, bbox.y1))
    if bbox.y0 < grade_y0 - TOLERANCIA_COLAPSO:
        margens.append(BoundingBox(bbox.x0, bbox.y0, bbox.x1, grade_y0))
    return tuple(margens)


def reconstruir_tabela(
    retas: tuple[BoundingBox, ...] | list[BoundingBox],
    bbox: BoundingBox | None = None,
) -> EstruturaTabela | None:
    """Reconstrói a grade de uma tabela a partir dos traços que a compõem.

    Devolve `None` quando a grade não é reconstruível: o colapso de
    fronteiras próximas (`_colapsar`) pode reduzir duas linhas quase
    coincidentes a uma só e deixar menos de uma linha ou coluna utilizável.
    Preferível a devolver uma tabela 0x0, que passaria adiante em silêncio
    — quem registra isso como `FalhaRegistrada(ERRO_FERRAMENTA)` no objeto é
    `orquestrador.reconstruir_ou_registrar_falha` (item 7; frente C da
    reabertura, 2026-11-30 — até ali, ninguém registrava). Pela rota normal
    o `None` não acontece: `forma_grade` aceita a grade pelo mesmo
    `_calcular_grade`, com ao menos três fronteiras em cada direção.

    Detecta célula mesclada por varredura em ordem de leitura: para cada
    célula ainda não ocupada, expande o colspan enquanto não houver traço
    vertical dividindo-a da próxima coluna, depois expande o rowspan
    enquanto não houver traço horizontal dividindo-a da próxima linha **e**
    a linha de baixo, naquela faixa de colunas, ainda não estiver ocupada
    por outra mescla. Cobre o caso real do Anexo D (manual, página 40):
    título, "Contrato n°" e as 7 instruções, cada um sem divisória alguma,
    atravessando as 8 colunas da tabela.

    Suficiente para os merges observados no corpus (mescla de linha
    inteira, retangular); não resolve mescla não-retangular arbitrária —
    nenhuma foi observada até agora.

    `bbox` é opcional e serve só para calcular `orfaos` (ver
    `_margens_orfas`): a bbox do objeto antes da Fase 2, tipicamente maior
    que a grade porque a Fase 1 funde ao componente conectado qualquer
    desenho que o toque, decorativo ou não. Sem `bbox`, `orfaos` fica
    sempre vazio — a reconstrução da grade em si não depende dele.
    """
    _, fronteiras_h, fronteiras_v = _calcular_grade(retas)

    n_linhas = len(fronteiras_h) - 1
    n_colunas = len(fronteiras_v) - 1
    if n_linhas < 1 or n_colunas < 1:
        return None

    ocupado = [[False] * n_colunas for _ in range(n_linhas)]
    celulas: list[CelulaTabela] = []

    for i in range(n_linhas):
        y0, y1 = fronteiras_h[i], fronteiras_h[i + 1]
        for j in range(n_colunas):
            if ocupado[i][j]:
                continue
            x0 = fronteiras_v[j]

            colspan = 1
            while (
                j + colspan < n_colunas
                and not ocupado[i][j + colspan]
                and not _tem_traco_vertical(retas, fronteiras_v[j + colspan], y0, y1)
            ):
                colspan += 1
            x1 = fronteiras_v[j + colspan]

            rowspan = 1
            while (
                i + rowspan < n_linhas
                and not any(ocupado[i + rowspan][j : j + colspan])
                and not _tem_traco_horizontal(retas, fronteiras_h[i + rowspan], x0, x1)
            ):
                rowspan += 1

            for deslocamento_linha in range(rowspan):
                for deslocamento_coluna in range(colspan):
                    ocupado[i + deslocamento_linha][j + deslocamento_coluna] = True

            celulas.append(
                CelulaTabela(
                    linha=i,
                    coluna=j,
                    bbox=BoundingBox(x0, y0, x1, fronteiras_h[i + rowspan]),
                    colspan=colspan,
                    rowspan=rowspan,
                )
            )

    orfaos = _margens_orfas(bbox, fronteiras_v[0], fronteiras_h[0], fronteiras_v[-1], fronteiras_h[-1])

    return EstruturaTabela(
        n_linhas=n_linhas, n_colunas=n_colunas, celulas=tuple(celulas), orfaos=orfaos
    )
