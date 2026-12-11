"""Tipos próprios da Fase 3.

Ao contrário dos tipos de `pdf_extractor/modelos.py`, nenhum destes é campo
de `ObjetoGeometrico`: são valores que a Fase 3 produz sobre o documento
inteiro e que só ela consome (`BlocoRepetido`, `ContinuidadeTabela`), ou
que ela entrega a quem chama a biblioteca (`ResultadoExtracao`).
"""

from __future__ import annotations

from dataclasses import dataclass

from pdf_extractor.modelos import FalhaRegistrada, ObjetoGeometrico


@dataclass(frozen=True)
class ResultadoExtracao:
    """Saída pública de `extrair_para_markdown`.

    Tipo nomeado, e não um par solto como `classificar_e_extrair` devolve
    internamente, porque esta é a porta de saída do Módulo Piloto inteiro.

    `falhas` é a lista do documento, em forma estruturada: quem processa
    vários documentos precisa montar um relatório sem reler o Markdown.
    Toda falha anexada a um objeto que a Fase 3 emite aparece também como
    marcador no `markdown`, na posição do objeto; a falha que não chegou a
    objeto nenhum (bloco do OCR com falha só sobre texto nativo, falha de
    página sem nada roteado ao OCR — frente A4 da reabertura da Fase 2)
    existe só aqui. A primeira versão desta docstring dizia que toda falha
    era visível no texto, o que deixou de valer com a frente A4.
    Não tem default, para nenhuma chamada descartá-las por omissão, e é
    tupla, como todo resultado congelado do projeto (`ResultadoOCRPagina`).
    """

    markdown: str
    falhas: tuple[FalhaRegistrada, ...]


@dataclass(frozen=True)
class BlocoRepetido:
    """Trecho que se repete na mesma posição em duas ou mais páginas.

    É o que o grill-me chamou de cabeçalho/rodapé repetido (Ramo 2), sem
    presumir margem: qualquer objeto com conteúdo que reapareça no mesmo
    lugar — idêntico, ou variando só por um contador de página — entra
    aqui. Ver `cabecalho_rodape.py` para a regra.

    Guarda todas as ocorrências, não só a primeira, embora o Markdown final
    mostre o bloco uma única vez (decisão do Ramo 2): o que varia entre as
    ocorrências (o número da página, tipicamente) só é recuperável se as
    ocorrências continuarem existindo, e a decisão de mostrar a primeira
    tal qual ou expor o intervalo do que varia é da serialização, não deste
    registro.

    `paginas` são índices de página a partir de zero, um por ocorrência, na
    mesma ordem — mesma convenção de `FalhaRegistrada.pagina`.
    """

    ocorrencias: tuple[ObjetoGeometrico, ...]
    paginas: tuple[int, ...]

    @property
    def representante(self) -> ObjetoGeometrico:
        """A primeira ocorrência — a que a serialização exibe."""
        return self.ocorrencias[0]

    def __post_init__(self) -> None:
        if len(self.ocorrencias) < 2:
            raise ValueError(
                "BlocoRepetido exige ao menos duas ocorrências "
                f"(recebido {len(self.ocorrencias)})"
            )
        if len(self.paginas) != len(self.ocorrencias):
            raise ValueError(
                "BlocoRepetido exige uma página por ocorrência "
                f"(recebido {len(self.ocorrencias)} ocorrência(s) e {len(self.paginas)} página(s))"
            )
        if any(anterior >= seguinte for anterior, seguinte in zip(self.paginas, self.paginas[1:])):
            raise ValueError(
                "BlocoRepetido exige páginas em ordem crescente, uma ocorrência por página "
                f"(recebido {self.paginas})"
            )


@dataclass(frozen=True, eq=False)
class ContinuidadeTabela:
    """Ligação entre dois trechos de uma mesma tabela em páginas consecutivas.

    Os dois objetos não são fundidos: cada um continua preso à página onde
    a Fase 1 o encontrou, e esta ligação é o que permite à serialização
    emitir uma tabela só, sem abrir tabela nova nem repetir o cabeçalho.
    `linhas_cabecalho_repetidas` diz quantas linhas iniciais de
    `continuacao` repetem o cabeçalho de `anterior` e devem ser descartadas
    ao serializar.

    É um registro à parte, com referência direta aos objetos (mesmo padrão
    de `ObjetoRoteado` na Fase 2), e não um campo de `ObjetoGeometrico`:
    continuidade é uma relação entre dois objetos, não propriedade de um.
    Guardar posições (página + índice) em vez de referências tornaria o
    registro dependente de qual lista da página se está olhando, e não
    permitiria verificar na construção que os dois lados são tabelas.

    Uma tabela que atravessa três ou mais páginas é uma cadeia destas
    ligações, par a par. Igualdade por identidade (`eq=False`), não por
    campos: `ObjetoGeometrico` é mutável e igual campo a campo entre duas
    tabelas iguais de páginas diferentes, então uma ligação só é a mesma
    quando é o mesmo registro — e assim ela pode ir num `set` ou ser chave
    de `dict`. Os invariantes são verificados na construção
    porque a serialização concatena linhas supondo que eles valem — em
    especial o mesmo número de colunas, condição obrigatória da detecção, e
    o corte do cabeçalho fora de qualquer célula mesclada da continuação
    (o detector já recua o corte até a âncora; aqui a garantia vale também
    para ligação montada à mão, senão a serialização descartaria metade de
    uma célula e o `rowspan` restante deslocaria as linhas seguintes).
    """

    anterior: ObjetoGeometrico
    continuacao: ObjetoGeometrico
    linhas_cabecalho_repetidas: int

    def __post_init__(self) -> None:
        if self.anterior is self.continuacao:
            raise ValueError("ContinuidadeTabela exige dois trechos distintos (um trecho não continua a si mesmo)")
        tabela_anterior = self.anterior.estrutura_tabela
        tabela_continuacao = self.continuacao.estrutura_tabela
        if tabela_anterior is None or tabela_continuacao is None:
            raise ValueError(
                "ContinuidadeTabela exige estrutura_tabela nos dois objetos "
                f"(anterior={'ausente' if tabela_anterior is None else 'presente'}, "
                f"continuacao={'ausente' if tabela_continuacao is None else 'presente'})"
            )
        if tabela_anterior.n_colunas != tabela_continuacao.n_colunas:
            raise ValueError(
                "ContinuidadeTabela exige o mesmo número de colunas nos dois trechos "
                f"(anterior={tabela_anterior.n_colunas}, "
                f"continuacao={tabela_continuacao.n_colunas})"
            )
        if not 0 <= self.linhas_cabecalho_repetidas <= tabela_continuacao.n_linhas:
            raise ValueError(
                "linhas_cabecalho_repetidas fora do intervalo da continuação "
                f"(recebido {self.linhas_cabecalho_repetidas}, "
                f"continuação tem {tabela_continuacao.n_linhas} linha(s))"
            )
        for celula in tabela_continuacao.celulas:
            if celula.linha < self.linhas_cabecalho_repetidas < celula.linha + celula.rowspan:
                raise ValueError(
                    "linhas_cabecalho_repetidas corta uma célula mesclada da continuação "
                    f"(corte na linha {self.linhas_cabecalho_repetidas}, célula ocupa as linhas "
                    f"{celula.linha} a {celula.linha + celula.rowspan - 1})"
                )
