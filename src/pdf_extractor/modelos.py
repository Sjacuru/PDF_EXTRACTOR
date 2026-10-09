"""Modelo de dados compartilhado pelas três fases do pipeline.

`ObjetoGeometrico` é o contrato que atravessa as fases: a Fase 1 o cria
(geometria exata, classificação preliminar e texto nativo quando existe), a
Fase 2 preenche proveniência, conteúdo, estrutura de tabela e falhas, e a
Fase 3 lê tudo isso para linearizar e serializar. As demais classes deste
módulo existem porque `ObjetoGeometrico` as referencia, direta ou
indiretamente.

Até a Fase 2 esses tipos viviam divididos em `fase1/modelos.py` (geometria)
e `fase2/modelos.py` (conteúdo), ligados por um import sob `TYPE_CHECKING`
que evitava dependência de runtime da Fase 1 para a Fase 2. Foram reunidos
aqui no item 0 da Fase 3. O motivo registrado na época — a Fase 3 precisaria
acrescentar campos próprios a `ObjetoGeometrico` — não se confirmou: a
ligação de continuidade de tabela acabou sendo um registro separado
(`fase3/modelos.py::ContinuidadeTabela`). O que a reunião de fato entrega é
um módulo só para o contrato que as três fases leem, sem o import
condicional. Ver CLAUDE.md > "Onde vivem os tipos novos".

O isolamento entre fases continua valendo e é auditado por teste: este
módulo não importa nada de `fase1/`, `fase2/` ou `fase3/`, e a lógica de
uma fase anterior nunca carrega a de uma fase seguinte.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class TipoObjeto(StrEnum):
    """Classificação preliminar de um objeto geométrico detectado na página.

    "Imagem decorativa" e "imagem com texto" (categorias distintas na ideia
    original do projeto) foram deliberadamente unificadas em um único valor,
    IMAGEM — a distinção entre as duas vive no campo `contem_texto` de
    `ObjetoGeometrico`, não em tipos separados aqui.

    Não há valor para texto rotacionado: `deteccao_visual.py` consome
    `PolygonBox.bbox` (envolvente alinhada aos eixos) e descarta o polígono
    de 4 cantos do Surya, então nenhuma camada tem como saber que um texto
    está inclinado. Um valor de enum que nenhum código pode emitir seria
    placeholder, proibido pelo CLAUDE.md — limitação conhecida, ver
    DAN-0005.
    """

    TEXTO_CORRIDO = "texto_corrido"
    TABELA_NATIVA = "tabela_nativa"
    IMAGEM = "imagem"
    VETOR_GRAFICO = "vetor_grafico"


class Origem(StrEnum):
    """Motor que produziu uma leitura geométrica.

    NATIVO: introspecção direta do PDF via PyMuPDF (bboxes exatas, sempre
    executada). VISUAL: detecção sobre a página rasterizada via Surya,
    convertida para o referencial de pontos antes de chegar até aqui.
    """

    NATIVO = "nativo"
    VISUAL = "visual"


@dataclass(frozen=True)
class BoundingBox:
    """Retângulo delimitador de um objeto na página.

    Sempre em pontos (1/72 polegada), no referencial de coordenadas nativo
    do PDF (origem conforme PyMuPDF) — o único sistema de coordenadas usado
    no mapa geométrico da Fase 1. Qualquer detecção vinda de um motor que
    opere em outro espaço (ex.: pixels de uma página rasterizada) deve ser
    convertida para pontos antes de instanciar este objeto; essa conversão
    é responsabilidade de quem produz a detecção, não deste tipo.

    Permite caixas degeneradas (largura ou altura zero) — uma linha reta
    pura (ex. um traço vetorial de borda de tabela) tem, legitimamente,
    altura ou largura zero em `get_drawings()`. Só coordenadas invertidas
    (x1<x0 ou y1<y0) são rejeitadas.
    """

    x0: float
    y0: float
    x1: float
    y1: float

    def __post_init__(self) -> None:
        if self.x1 < self.x0 or self.y1 < self.y0:
            raise ValueError(
                "BoundingBox inválido: x1 e y1 não podem ser menores que x0 "
                f"e y0 respectivamente (recebido x0={self.x0}, y0={self.y0}, "
                f"x1={self.x1}, y1={self.y1})"
            )


@dataclass(frozen=True)
class ConflitoRegistrado:
    """Leitura alternativa de uma região da página, preservada em vez de
    descartada.

    Produzido pela fusão espacial da Fase 1 quando uma detecção visual se
    sobrepõe a uma região com cobertura nativa: a leitura nativa vence como
    primária (vira o `ObjetoGeometrico`), mas a leitura do Surya não é
    descartada — fica anexada como conflito aqui, visível apenas em log de
    auditoria interno, nunca no Markdown final (decisão "Resolução de
    sobreposição" em CLAUDE.md).
    """

    bbox_alternativo: BoundingBox
    origem_alternativa: Origem
    tipo_alternativo: TipoObjeto


class Proveniencia(StrEnum):
    """Ferramenta que produziu o **conteúdo** de um objeto.

    Não confundir com `Origem` (acima), que diz quem achou a **geometria**.
    São eixos independentes: uma imagem tem `origem=NATIVO` (o PyMuPDF a
    encontrou na estrutura do PDF) e `proveniencia=OCR` (o texto dela veio
    de transcrição). A distinção está registrada em CONTEXT.md >
    "Ambiguidades sinalizadas".

    `NENHUMA` não é ausência de decisão — é a decisão de que aquele objeto
    não tem conteúdo a extrair (um vetor decorativo, por exemplo). Existe
    justamente para que `proveniencia=None` ao fim da Fase 2 signifique
    sempre "objeto não processado", isto é, um bug. Mesmo padrão do
    `contem_texto` da Fase 1, onde a fusão garante que nenhuma imagem
    termine indefinida.
    """

    NATIVA = "nativa"
    OCR = "ocr"
    VLM = "vlm"
    PARSER_TABELA = "parser_tabela"
    NENHUMA = "nenhuma"


class TipoFalha(StrEnum):
    """Motivo pelo qual uma ferramenta não produziu conteúdo para um objeto.

    A distinção existe porque só duas dessas falhas merecem nova
    tentativa. `TIMEOUT` e `LOOP` são condições de execução — o mesmo
    pedido pode ter sorte diferente. `VAZIO` é uma resposta determinada:
    repetir devolve o mesmo vazio e só queima tempo, que é o recurso mais
    escasso deste pipeline.

    `LOOP` precisa ser detectado por nós. A validação empírica mostrou o
    motor devolvendo 2009 caracteres de `171717...` com `error=False` — o
    contrato de erro do Surya não distingue lixo de sucesso. O próprio
    pacote tem `detect_repeat_token` em `surya/inference/util.py`, apenas
    não o aplica nesse caminho.

    `SERVIDOR_INDISPONIVEL` é diferente de `VAZIO`: aquela é "a ferramenta
    rodou e não achou nada", esta é "a ferramenta nem chegou a rodar"
    (`SpawnError` do Surya — binário ausente, download de GGUF incompleto,
    processo que não sobe). Item 7 (orquestrador) captura isso por passada
    inteira, não por objeto — um spawn que falha para a primeira página
    tende a falhar para todas as seguintes da mesma passada.
    """

    TIMEOUT = "timeout"
    LOOP = "loop"
    VAZIO = "vazio"
    ERRO_FERRAMENTA = "erro_ferramenta"
    SERVIDOR_INDISPONIVEL = "servidor_indisponivel"

    @property
    def merece_retry(self) -> bool:
        """True para as falhas transitórias, que justificam nova tentativa."""
        return self in (TipoFalha.TIMEOUT, TipoFalha.LOOP)


@dataclass(frozen=True)
class FalhaRegistrada:
    """Registro de uma tentativa de extração que não produziu conteúdo.

    Espelha o `ConflitoRegistrado` da Fase 1 na intenção — preservar em
    vez de descartar — mas tem destino diferente no output final:
    conflito significa que havia **duas** leituras e uma foi escolhida,
    então fica só no log de auditoria; falha significa **zero** leituras,
    e omitir em silêncio um trecho que falhou é perda silenciosa. O
    objeto chega à Fase 3 marcado de forma que ela **possa** emitir um
    marcador naquela posição; como renderizar continua sendo decisão dela.

    `pagina` é redundante com a posição do objeto na estrutura por página,
    mas é guardado aqui de propósito: o relatório de lote precisa apontar
    a falha sem ter o contexto da lista que a continha.
    """

    tipo: TipoFalha
    tentativas: int
    pagina: int
    bbox: BoundingBox
    mensagem: str

    def __post_init__(self) -> None:
        if self.tentativas < 1:
            raise ValueError(
                "FalhaRegistrada exige ao menos uma tentativa "
                f"(recebido tentativas={self.tentativas})"
            )


@dataclass(frozen=True)
class CelulaTabela:
    """Uma célula de tabela, com posição na grade e posição na página.

    `linha` e `coluna` são índices baseados em zero na grade reconstruída,
    e apontam para a célula-âncora (canto superior esquerdo) de uma célula
    mesclada. `colspan`/`rowspan` maiores que 1 dizem quantas colunas/linhas
    ela ocupa — default 1 é valor final legítimo (célula comum), não
    pendência: a maioria das células de uma tabela real não é mesclada.

    `conteudo` é HTML, como todo conteúdo textual da Fase 2, e é `None`
    para célula vazia — distinto de string vazia, que indicaria uma
    tentativa de extração que resultou em nada.
    """

    linha: int
    coluna: int
    bbox: BoundingBox
    conteudo: str | None = None
    colspan: int = 1
    rowspan: int = 1

    def __post_init__(self) -> None:
        if self.colspan < 1 or self.rowspan < 1:
            raise ValueError(
                "colspan e rowspan não podem ser menores que 1 "
                f"(recebido colspan={self.colspan}, rowspan={self.rowspan})"
            )


@dataclass(frozen=True)
class EstruturaTabela:
    """Grade de uma tabela: dimensões, células e regiões órfãs.

    Estrutura, nunca string já serializada. A Fase 3 chama-se
    "Reconstrução Espacial e Serialização Semântica" — se a Fase 2
    gravasse Markdown pronto aqui, invadiria a fase seguinte e destruiria
    as opções dela (não daria mais para decidir alinhamento, nem para
    lidar com uma tabela dentro de fluxo de duas colunas, porque
    receberia texto cristalizado).

    `celulas` é uma tupla, não lista, para manter o objeto imutável e
    hashável junto com o resto do dataclass congelado.

    `orfaos` marca regiões dentro da bbox original do objeto que a grade
    reconstruída não cobre — só geometria, nunca conteúdo. Existe porque o
    parser de tabela (item 3) só vê traços vetoriais, não texto: quando ele
    descobre que a bbox do objeto se estende além da grade (caso real
    medido no Anexo H do manual — a última coluna, "Dezembro", chega
    truncada em `'D'` no próprio PDF, fora de qualquer célula
    reconstruída), marca a região aqui, mas não tenta adivinhar o que tem
    dentro dela. Quem casa texto com posição é o item 5 (reconciliação),
    que já faz esse trabalho para o resto da página; um bloco de OCR que
    caia numa região órfã não é forçado para dentro da estrutura da
    tabela — vira um `ObjetoGeometrico` independente, do jeito que a Fase 1
    já trata detecção visual sem sobreposição. Nenhum tipo novo de
    fragmento carregando conteúdo próprio é criado para isso.
    """

    n_linhas: int
    n_colunas: int
    celulas: tuple[CelulaTabela, ...] = ()
    orfaos: tuple[BoundingBox, ...] = ()

    def __post_init__(self) -> None:
        if self.n_linhas < 0 or self.n_colunas < 0:
            raise ValueError(
                "EstruturaTabela não aceita dimensão negativa "
                f"(recebido n_linhas={self.n_linhas}, n_colunas={self.n_colunas})"
            )
        for celula in self.celulas:
            if not (0 <= celula.linha and celula.linha + celula.rowspan <= self.n_linhas):
                raise ValueError(
                    f"CelulaTabela fora da grade: linha={celula.linha} "
                    f"rowspan={celula.rowspan} não cabe em n_linhas={self.n_linhas}"
                )
            if not (0 <= celula.coluna and celula.coluna + celula.colspan <= self.n_colunas):
                raise ValueError(
                    f"CelulaTabela fora da grade: coluna={celula.coluna} "
                    f"colspan={celula.colspan} não cabe em n_colunas={self.n_colunas}"
                )


@dataclass
class ObjetoGeometrico:
    """Um objeto detectado em uma página do PDF.

    Unidade central de dados do pipeline: posição exata, classificação
    preliminar de conteúdo e proveniência da leitura primária. Mutável
    (diferente de BoundingBox e ConflitoRegistrado) porque conflitos podem
    ser anexados a um objeto já existente durante a fusão espacial, depois
    que o objeto primário já foi criado a partir da introspecção nativa ou
    de uma detecção visual sem sobreposição.

    `conteudo` não estava na Anatomia originalmente aprovada da Fase 1 —
    foi adicionado ao tentar produzir uma primeira saída Markdown de
    verdade e perceber que não havia onde guardar o texto já extraído.
    Populado na própria Fase 1 apenas para TEXTO_CORRIDO (a extração é
    trivial e gratuita via PyMuPDF, sem exigir escolha de ferramenta). Para
    TABELA_NATIVA e IMAGEM, o conteúdo depende de uma ferramenta ainda não
    escolhida (parser de tabela, OCR, VLM) — permanece None até a Fase 2
    preenchê-lo.

    Não há tamanho de fonte aqui, e isso foi decidido duas vezes: o campo
    chegou a existir (item 2 da Fase 3, para hierarquia de heading por
    ranking de tamanho) e foi retirado quando a medição no documento real
    mostrou que título no tamanho do corpo, só em negrito, é comum — o
    tamanho sozinho não encontra o título, e o rótulo semântico do OCR de
    página inteira (que já olha negrito, caixa alta, tamanho e posição ao
    mesmo tempo) passou a ser transferido ao texto nativo na reconciliação
    da Fase 2. Um campo capturado e não lido por ninguém seria dado morto.

    Os campos a partir de `proveniencia` são populados pela Fase 2. Eles
    têm valor default para que a Fase 1 siga construindo objetos sem
    conhecê-los, mas atenção à distinção — ela é o que faz "continua no
    default" funcionar como sinal de pendência:

    - `proveniencia` **tem que terminar a Fase 2 decidida**, inclusive
      como `Proveniencia.NENHUMA` quando o objeto legitimamente não tem
      conteúdo. `None` depois da Fase 2 é bug, não estado válido, e o
      teste do orquestrador verifica isso.
    - `rotulo_semantico`, `estrutura_tabela`, `glifos_absorvidos`,
      `imagens_absorvidas` e `falhas` podem terminar no default de forma
      legítima: nem todo objeto é coberto por um bloco do OCR, nem toda
      coisa é tabela, absorver zero glifos/imagens é resultado correto e
      lista de falhas vazia é o caso feliz.

    `rotulo_semantico` não é exclusivo de objeto de OCR: texto nativo
    coberto por um bloco do OCR de página inteira recebe o rótulo do bloco
    na reconciliação (texto exato da Fase 1, julgamento de leiaute do OCR
    — ver `fase2/reconciliacao.py`), e um bloco `<hN>` reescreve o
    `conteudo` nativo de `<p>` para `<hN>`. `glifos_absorvidos` num texto
    nativo conta os objetos sem conteúdo que estavam sob o mesmo bloco e
    cujo texto o nativo já explica.

    `imagens_absorvidas` espelha `glifos_absorvidos`, mas para consolidação
    de fragmentos de `IMAGEM` antes da descrição via VLM (item 6): a
    introspecção nativa pode extrair uma única imagem visual como múltiplos
    objetos `IMAGEM` adjacentes (fatias do mesmo XObject) — achado real na
    validação (45 imagens numa só página, várias fragmentos do mesmo
    conteúdo). Campo separado de `glifos_absorvidos`, não reaproveitado,
    porque contam consolidações de naturezas diferentes (glifo vetorial
    virando texto via OCR vs. fragmento de imagem virando um só recorte
    para o VLM) — misturar os dois no mesmo contador impediria saber, só
    olhando o objeto final, qual das duas consolidações aconteceu.
    """

    bbox: BoundingBox
    tipo_preliminar: TipoObjeto
    origem: Origem
    contem_texto: bool | None = None
    conteudo: str | None = None
    conflitos: list[ConflitoRegistrado] = field(default_factory=list)

    # --- Preenchidos pela Fase 2 (ver docstring acima) ---------------------
    proveniencia: Proveniencia | None = None
    rotulo_semantico: str | None = None
    estrutura_tabela: EstruturaTabela | None = None
    glifos_absorvidos: int = 0
    imagens_absorvidas: int = 0
    falhas: list[FalhaRegistrada] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.tipo_preliminar is not TipoObjeto.IMAGEM and self.contem_texto is not None:
            raise ValueError(
                "contem_texto só é aplicável a objetos do tipo IMAGEM "
                f"(recebido tipo_preliminar={self.tipo_preliminar!r}, "
                f"contem_texto={self.contem_texto!r})"
            )
        if self.glifos_absorvidos < 0:
            raise ValueError(
                "glifos_absorvidos não pode ser negativo "
                f"(recebido {self.glifos_absorvidos})"
            )
        if self.imagens_absorvidas < 0:
            raise ValueError(
                "imagens_absorvidas não pode ser negativo "
                f"(recebido {self.imagens_absorvidas})"
            )
