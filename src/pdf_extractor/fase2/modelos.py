"""Tipos que a Fase 2 acrescenta ao modelo de dados do projeto.

`ObjetoGeometrico` continua morando em `fase1/modelos.py` — é o contrato
que atravessa as fases — e ganha campos novos que referenciam os tipos
definidos aqui. Esse import é declarado apenas sob `TYPE_CHECKING` lá, de
modo que **não existe dependência de runtime da Fase 1 para a Fase 2**:
`fase1/modelos.py` usa `from __future__ import annotations`, então as
anotações permanecem como string e este módulo nunca é carregado por
causa delas.

Ver CLAUDE.md > "Onde vivem os tipos novos" para a decisão e o gatilho
que obriga a promover o modelo para um módulo compartilhado quando a
Fase 3 precisar de campos próprios.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pdf_extractor.fase1.modelos import BoundingBox


class Proveniencia(StrEnum):
    """Ferramenta que produziu o **conteúdo** de um objeto.

    Não confundir com `Origem` (em `fase1/modelos.py`), que diz quem achou
    a **geometria**. São eixos independentes: uma imagem tem
    `origem=NATIVO` (o PyMuPDF a encontrou na estrutura do PDF) e
    `proveniencia=OCR` (o texto dela veio de transcrição). A distinção
    está registrada em CONTEXT.md > "Ambiguidades sinalizadas".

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
