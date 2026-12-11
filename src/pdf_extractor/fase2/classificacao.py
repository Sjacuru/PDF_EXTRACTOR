"""Classificação da Fase 2 (item 2): decide qual ferramenta processa cada objeto.

Primeira etapa da fase e a única puramente decisória — não extrai conteúdo,
não carrega modelo, não abre PDF. Recebe o mapa da Fase 1 e devolve, para
cada objeto, o roteamento escolhido.

Deliberadamente sem dependência de `fitz`: os traços vetoriais chegam como
lista de `BoundingBox` já extraída por quem chamou (o orquestrador). Isso
mantém o módulo testável em milissegundos, com objetos construídos à mão e
sem PDF nenhum — relevante numa fase em que as outras etapas custam minutos
por rodada.

Ver `docs/fases/fase2.md` > "Roteamento do `VETOR_GRAFICO`" para a cascata e,
especialmente, para a correção da ordem descoberta ao desenhar este módulo.

A definição de "isto é uma grade" mora em `fase2.tabela` (`forma_grade`),
não aqui, porque o item 3 (reconstrução da tabela) precisa exatamente da
mesma definição para não divergir da classificação no primeiro caso
estranho.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pdf_extractor.modelos import BoundingBox, ObjetoGeometrico, Origem, TipoObjeto
from pdf_extractor.fase2.tabela import forma_grade

# Folga ao testar se um traço está contido na bbox de um objeto. A união de
# bbox da Fase 1 é exata (min/max dos membros), então a folga cobre apenas
# ruído de ponto flutuante, não imprecisão de modelo.
FOLGA_CONTENCAO = 0.01


class Roteamento(StrEnum):
    """Ferramenta que vai processar um objeto na etapa de execução.

    `ABSORVIDO_OCR` não significa "recortar e mandar ao OCR": sob o modo
    híbrido o OCR de página inteira roda uma vez por página de qualquer
    forma, então este roteamento quer dizer "o conteúdo deste objeto vai
    aparecer no resultado daquela passada, e ele será consolidado na
    reconciliação".

    `NENHUMA` é decisão, não omissão — o objeto foi classificado e não
    precisa de ferramenta alguma (um vetor decorativo, ou um texto nativo
    cujo conteúdo a Fase 1 já extraiu).
    """

    PARSER_TABELA = "parser_tabela"
    ABSORVIDO_OCR = "absorvido_ocr"
    DESCRICAO_VLM = "descricao_vlm"
    NENHUMA = "nenhuma"


@dataclass(frozen=True)
class ObjetoRoteado:
    """Um objeto do mapa da Fase 1 com sua decisão de roteamento.

    `retas` só é preenchido para `PARSER_TABELA`, e existe para não jogar
    fora trabalho: descobrir quais traços formam a grade é exatamente o que
    a classificação já fez para tomar a decisão, e é exatamente o que o
    parser de tabela (item 3) precisa receber. Sem isso, o item 3 teria de
    reabrir o PDF e refazer a mesma seleção.
    """

    objeto: ObjetoGeometrico
    roteamento: Roteamento
    retas: tuple[BoundingBox, ...] = ()


def _tem_conflito_de_texto(objeto: ObjetoGeometrico) -> bool:
    """True se algum conflito registrado indica texto visto pelo detector.

    Só conta detecção classificada como texto e vinda do motor visual — a
    exigência (b) preservada quando o item 4 da Fase 1 foi absorvido pelo
    item 7: a comparação usa apenas detecções de texto, não qualquer
    detecção.
    """
    return any(
        conflito.origem_alternativa is Origem.VISUAL
        and conflito.tipo_alternativo is TipoObjeto.TEXTO_CORRIDO
        for conflito in objeto.conflitos
    )


def _retas_contidas(
    bbox: BoundingBox, caixas_vetoriais: list[BoundingBox]
) -> tuple[BoundingBox, ...]:
    """Seleciona os traços da página que caem dentro da bbox de um objeto.

    Casamento por contenção geométrica, não por ordem da lista. A ordem
    funcionaria — o agrupamento da Fase 1 é determinístico — mas criaria
    acoplamento invisível entre módulos de fases diferentes, que quebraria
    em silêncio se a ordenação de lá mudasse.

    Efeito colateral aceito: quando duas bboxes de objetos se sobrepõem
    (situação do DAN-0003), um mesmo traço pode ser atribuído aos dois. Para
    um sinal de classificação isso é inofensivo — no pior caso os dois são
    considerados grade.
    """
    return tuple(
        caixa
        for caixa in caixas_vetoriais
        if caixa.x0 >= bbox.x0 - FOLGA_CONTENCAO
        and caixa.y0 >= bbox.y0 - FOLGA_CONTENCAO
        and caixa.x1 <= bbox.x1 + FOLGA_CONTENCAO
        and caixa.y1 <= bbox.y1 + FOLGA_CONTENCAO
    )


def _rotear_imagem(objeto: ObjetoGeometrico) -> Roteamento:
    """Imagem com texto vai para o OCR; sem texto, para a descrição do VLM.

    `contem_texto=None` é erro, não caso a tratar: a fusão da Fase 1 garante
    que toda imagem termine decidida em True ou False. Se chegou None aqui,
    o mapa não passou pela fusão — falhar alto é melhor que escolher um
    default e mascarar o problema.
    """
    if objeto.contem_texto is None:
        raise ValueError(
            "IMAGEM chegou à Fase 2 com contem_texto=None. A fusão da Fase 1 "
            "garante esse campo decidido; um mapa sem fusão não é entrada "
            f"válida (bbox={objeto.bbox})"
        )
    return Roteamento.ABSORVIDO_OCR if objeto.contem_texto else Roteamento.DESCRICAO_VLM


def _rotear_vetor(
    objeto: ObjetoGeometrico, caixas_vetoriais: list[BoundingBox]
) -> tuple[Roteamento, tuple[BoundingBox, ...]]:
    """Cascata do ramo 1, na ordem corrigida: grade → conflito → decorativo.

    Grade é avaliada primeiro porque uma tabela nativa **tem texto dentro
    dela**, e portanto também dispara o sinal de conflito. Checar conflito
    antes tornaria o teste de grade inalcançável e o parser de tabela código
    morto. Ver `docs/fases/fase2.md` > "Correção da ordem da cascata".
    """
    retas = _retas_contidas(objeto.bbox, caixas_vetoriais)

    if forma_grade(retas):
        return Roteamento.PARSER_TABELA, retas
    if _tem_conflito_de_texto(objeto):
        return Roteamento.ABSORVIDO_OCR, ()
    return Roteamento.NENHUMA, ()


def classificar_pagina(
    objetos: list[ObjetoGeometrico], caixas_vetoriais: list[BoundingBox]
) -> list[ObjetoRoteado]:
    """Roteia todos os objetos de uma página.

    `caixas_vetoriais` são os retângulos de `page.get_drawings()` da mesma
    página, na ordem em que o PyMuPDF os devolve. Precisam ser passados
    porque a Fase 1 os funde em bbox de grupo e descarta os individuais
    (`introspeccao_nativa._extrair_vetores_agrupados`) — sem eles não há
    como avaliar grade.

    A ordem da lista de saída espelha a de entrada; linearização continua
    sendo assunto da Fase 3.
    """
    roteados: list[ObjetoRoteado] = []

    for objeto in objetos:
        if objeto.tipo_preliminar is TipoObjeto.IMAGEM:
            roteados.append(ObjetoRoteado(objeto, _rotear_imagem(objeto)))

        elif objeto.tipo_preliminar is TipoObjeto.VETOR_GRAFICO:
            roteamento, retas = _rotear_vetor(objeto, caixas_vetoriais)
            roteados.append(ObjetoRoteado(objeto, roteamento, retas))

        elif objeto.tipo_preliminar is TipoObjeto.TABELA_NATIVA:
            # A Fase 1 nunca emite este tipo hoje (todo vetor sai como
            # VETOR_GRAFICO, por decisão registrada), mas o valor existe no
            # enum e um mapa construído à mão pode usá-lo.
            retas = _retas_contidas(objeto.bbox, caixas_vetoriais)
            roteados.append(ObjetoRoteado(objeto, Roteamento.PARSER_TABELA, retas))

        else:
            # TEXTO_CORRIDO: se veio da introspecção nativa o conteúdo já
            # está extraído e nenhuma ferramenta é necessária; se veio do
            # detector visual, é uma região de texto sem conteúdo, que a
            # passada de OCR da página cobre.
            necessita_ocr = objeto.origem is Origem.VISUAL or objeto.conteudo is None
            roteados.append(
                ObjetoRoteado(
                    objeto,
                    Roteamento.ABSORVIDO_OCR if necessita_ocr else Roteamento.NENHUMA,
                )
            )

    return roteados


def agrupar_por_ferramenta(
    roteados: list[ObjetoRoteado],
) -> dict[Roteamento, list[ObjetoRoteado]]:
    """Reorganiza os objetos roteados por ferramenta.

    Existe porque a Fase 2 **executa agrupada por ferramenta, não objeto a
    objeto** (decisão do ramo 5): o `llama-server` serve um modelo por
    processo e dois VLMs simultâneos não cabem na máquina de
    desenvolvimento, então cada ferramenta roda em sua própria passada, com
    um modelo na memória por vez.

    Todas as chaves aparecem sempre, mesmo vazias, para que quem consome
    não precise checar existência antes de iterar.
    """
    agrupado: dict[Roteamento, list[ObjetoRoteado]] = {
        roteamento: [] for roteamento in Roteamento
    }
    for roteado in roteados:
        agrupado[roteado.roteamento].append(roteado)
    return agrupado
