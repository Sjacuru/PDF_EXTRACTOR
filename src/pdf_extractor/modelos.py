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
condicional. Ver `docs/fases/fase2.md` > "Onde vivem os tipos novos".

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
    sobreposição" em `docs/fases/fase1.md`).
    """

    bbox_alternativo: BoundingBox
    origem_alternativa: Origem
    tipo_alternativo: TipoObjeto


class Proveniencia(StrEnum):
    """Ferramenta que produziu o **conteúdo** de um objeto.

    Não confundir com `Origem` (acima), que diz quem achou a **geometria**.
    São eixos independentes: uma imagem sem texto tem `origem=NATIVO` (o
    PyMuPDF a encontrou na estrutura do PDF) e `proveniencia=VLM` (a
    descrição veio do modelo de visão); um glifo vetorial tem
    `origem=NATIVO` e o texto que o lê vem com `proveniencia=OCR`. A imagem
    com texto é transcrita pelo OCR de página inteira e a reconciliação a
    re-tipa como texto corrido de OCR — só chega adiante como imagem quando
    ficou sem OCR, com falha. A distinção está registrada em CONTEXT.md >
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

    Vazio é resposta determinada e não se repete: repetir devolve o mesmo
    vazio e só queima tempo, que é o recurso mais escasso deste pipeline
    (Ramo 8 do grill-me da Fase 2). Nenhuma camada nossa repete coisa
    alguma (item 4 da Fase 2: o adaptador de OCR não tem laço de retry
    próprio); quem repete é o Surya. O cliente (`chat_completions_batch`)
    repete erro e loop até três vezes, e nunca a resposta vazia — a só de
    espaços ele repete quando a vê como loop (vinte quebras de linha) —,
    sem contar os reenvios de conexão que a biblioteca `openai` faz por
    baixo. O modo
    página inteira do OCR ainda regenera e cai no modo bloco quando a
    saída da página veio com erro, em loop ou vazia sem a página estar em
    branco. O que chega aqui já é o estado depois dessas repetições.
    `ERRO_FERRAMENTA` é o tipo genérico: inclui timeout esgotado e conexão
    recusada, que são passageiros, e erro que se repetiria sempre — o
    cliente do Surya devolve todos como o mesmo `error=True`, e daqui não há
    como distingui-los. Também é o tipo da grade de tabela que o parser não
    reconstrói (`orquestrador.reconstruir_ou_registrar_falha`, frente C da
    reabertura, 2026-11-30), o único produtor que não é modelo.

    `LOOP` precisa ser detectado por nós. A validação empírica mostrou o
    motor devolvendo 2009 caracteres de `171717...` com `error=False` — o
    contrato de erro do Surya não distingue lixo de sucesso. O pacote usa
    `detect_repeat_token` (`surya/inference/util.py`) para decidir repetir,
    mas a resposta que continua em loop depois das repetições sai com
    `error=False`; por isso o OCR e o VLM aplicam a mesma função ao que
    recebem.

    `SERVIDOR_INDISPONIVEL` é diferente de `VAZIO`: aquela é "a ferramenta
    rodou e não achou nada", esta é "a ferramenta nem chegou a rodar"
    (`SpawnError` do Surya — binário ausente, download de GGUF incompleto,
    processo que não sobe). Item 7 (orquestrador) captura isso por passada
    inteira, não por objeto — um spawn que falha para a primeira página
    tende a falhar para todas as seguintes da mesma passada.

    **`TIMEOUT` existiu até 2026-11-11** (frente D da reabertura da Fase 2),
    com a propriedade `merece_retry`, verdadeira para `TIMEOUT` e `LOOP`.
    Entrou no item 1 da Fase 2, quando estava prevista uma camada nossa de
    timeout de transporte, com até cinco tentativas; o item 4 decidiu não
    escrevê-la, porque o Surya já repete, e o valor ficou sem produtor —
    `_generate_one`, no cliente do Surya, captura qualquer exceção, inclusive
    o timeout da biblioteca `openai`, e devolve `error=True`. O VLM grava
    isso como `ERRO_FERRAMENTA`; o OCR também, quando o erro é de um bloco
    do modo bloco. Com o servidor em erro persistente (timeout que se
    repete, servidor travado), o layout do modo bloco também falha e a
    página volta do Surya sem bloco nenhum e sem erro: `ocr_pagina` não a
    distingue de uma página em branco, e os objetos dela viram `VAZIO` na
    reconciliação (achado da revisão da frente D, para a frente A4). Nos
    dois casos a causa "tempo" não chega a nós. `merece_retry` também
    ficou sem leitor: nenhum código nosso decide repetir. Valor que nenhum
    código emite é placeholder (mesmo precedente do DAN-0005, que removeu
    `TEXTO_ORIENTACAO_ATIPICA`); volta, junto com o produtor, se um dia
    houver uma camada nossa que saiba que a causa da falha foi o tempo.
    """

    LOOP = "loop"
    VAZIO = "vazio"
    ERRO_FERRAMENTA = "erro_ferramenta"
    SERVIDOR_INDISPONIVEL = "servidor_indisponivel"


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

    `tentativas` é o número de gerações que o cliente do Surya pediu ao
    modelo no pedido que produziu o resultado registrado — no OCR, o pedido
    do bloco no modo bloco; as rodadas de página inteira que falharam antes
    dele não entram —, sem os reenvios HTTP da biblioteca `openai` por
    baixo de cada uma (definição e derivação em `fase2/cliente_surya.py`).
    `None` é valor final, não pendência: o número não é observável (o
    cliente aceitou a resposta depois de uma ou mais gerações, e não diz
    quantas; o loop do OCR pode vir do resultado de página inteira) ou não
    se aplica (nenhuma geração foi pedida para este objeto: servidor que
    não subiu; objeto roteado ao OCR que nenhum bloco cobriu nem com
    leitura nem com falha — sob um bloco com falha, o objeto leva o número
    do bloco desde a frente A4 da reabertura, 2026-11-24). Quando é inteiro,
    é exato e ao menos 1. Exceção, por não haver modelo: a grade de tabela
    não reconstruível (`orquestrador.reconstruir_ou_registrar_falha`, frente
    C, 2026-11-30) grava 1 — o parser é geometria determinística e roda uma
    vez. Até a
    frente E da reabertura da Fase 2 (2026-11-13) o campo era `int`, e os
    produtores gravavam 1 ou o número de rodadas de página do OCR, que não
    contavam gerações.
    """

    tipo: TipoFalha
    tentativas: int | None
    pagina: int
    bbox: BoundingBox
    mensagem: str

    def __post_init__(self) -> None:
        if self.tentativas is not None and self.tentativas < 1:
            raise ValueError(
                "FalhaRegistrada exige ao menos uma tentativa quando o número é "
                f"conhecido (recebido tentativas={self.tentativas})"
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


@dataclass(frozen=True)
class PalavraNativa:
    """Uma palavra de texto nativo: o texto, sem espaço, e a caixa exata.

    A caixa é a união das caixas dos caracteres que o PyMuPDF dá para ela
    (`get_text("rawdict")`). Existe para a reconciliação da Fase 2 repartir
    entre as células de uma tabela o texto de uma linha que atravessa uma
    divisória — "1.1 A contratada iniciou…" com o número numa coluna e a
    descrição na outra, que o PyMuPDF entrega numa linha só (frente A2 da
    reabertura da Fase 2, 2026-11-30). A palavra é a unidade que nunca
    atravessa uma grade correta: no manual, a divisória cai entre
    caracteres ou num espaço, nunca dentro de uma letra.
    """

    bbox: BoundingBox
    texto: str

    def __post_init__(self) -> None:
        if not self.texto or any(caractere.isspace() for caractere in self.texto):
            raise ValueError(f"PalavraNativa exige texto sem espaço e não vazio (recebido {self.texto!r})")


@dataclass(frozen=True)
class LinhaNativa:
    """Uma linha de texto nativo como o PyMuPDF a dá (`line` do
    `rawdict`): o texto, a caixa exata e as palavras.

    A unidade da repartição por célula é a linha; só quando ela atravessa
    uma divisória a reconciliação desce às palavras (frente A2 da
    reabertura da Fase 2). Invariante, verificada aqui: as palavras são o
    texto da linha separado por espaço — nada some nem aparece entre a
    linha e as palavras.
    """

    bbox: BoundingBox
    texto: str
    palavras: tuple[PalavraNativa, ...]

    def __post_init__(self) -> None:
        if [palavra.texto for palavra in self.palavras] != self.texto.split():
            raise ValueError(
                "as palavras de uma LinhaNativa precisam reconstituir o texto dela "
                f"(texto {self.texto!r}, palavras {[p.texto for p in self.palavras]!r})"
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

    `linhas` guarda as linhas e palavras do texto nativo, com a caixa de
    cada uma, e só existe em texto nativo (`TEXTO_CORRIDO` da introspecção
    da Fase 1). Quem lê é a reconciliação da Fase 2, para repartir entre as
    células de uma tabela o texto que o PyMuPDF funde num bloco só — a
    linha de rótulos "Item Procedimento de verificação Sim/Não/NA
    Observação", que caía inteira numa célula, e "1.1 A contratada…",
    número e descrição juntos (DAN-0006; frente A2 da reabertura,
    2026-11-30). Invariante na construção, enquanto a proveniência não foi
    decidida (saída da Fase 1): as linhas reconstituem `conteudo` palavra
    por palavra. Depois, a reconciliação escapa e embrulha `conteudo` em
    HTML e as linhas continuam o texto cru — por isso a verificação não
    roda em objeto já reconciliado, e um `dataclasses.replace` nele não
    quebra (achado da revisão da frente A2). Num bloco que ficou com parte
    nas células, conteúdo e linhas passam a ser só o que ficou de fora.
    Vazio é o valor de todo objeto que não é texto nativo, e de texto
    montado à mão sem linhas — a reconciliação toma então o bloco inteiro
    como unidade.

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
    linhas: tuple[LinhaNativa, ...] = ()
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
        if self.linhas:
            if self.tipo_preliminar is not TipoObjeto.TEXTO_CORRIDO:
                raise ValueError(
                    "linhas só é aplicável a texto corrido "
                    f"(recebido tipo_preliminar={self.tipo_preliminar!r})"
                )
            palavras_das_linhas = " ".join(linha.texto for linha in self.linhas).split()
            if self.proveniencia is None and palavras_das_linhas != (self.conteudo or "").split():
                raise ValueError(
                    "as linhas de um texto nativo precisam reconstituir o conteúdo "
                    f"(conteudo {self.conteudo!r}, linhas {[linha.texto for linha in self.linhas]!r})"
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
