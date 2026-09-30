"""Modelo de dados central da Fase 1 (Mapeamento Geométrico e Layout).

Define a estrutura de dados que a Fase 1 produz por página e entrega como
contrato de interface para a Fase 2 (Classificação e Seleção Dinâmica de
Ferramentas): uma lista de `ObjetoGeometrico`, cada um com sua posição
exata, classificação preliminar e proveniência da leitura.

Corresponde 1:1 à Anatomia aprovada em CLAUDE.md (seção "Fase 1"): nenhum
campo aqui foi adicionado além do que a Anatomia especifica.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Import só para anotação: `from __future__ import annotations` (acima)
    # mantém as anotações como string, então este módulo NUNCA é carregado
    # em runtime por causa delas — não há dependência da Fase 1 para a
    # Fase 2. Ver CLAUDE.md > "Onde vivem os tipos novos".
    from pdf_extractor.fase2.modelos import (
        EstruturaTabela,
        FalhaRegistrada,
        Proveniencia,
    )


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


@dataclass
class ObjetoGeometrico:
    """Um objeto detectado em uma página do PDF.

    Unidade central de dados da Fase 1: posição exata, classificação
    preliminar de conteúdo e proveniência da leitura primária. Mutável
    (diferente de BoundingBox e ConflitoRegistrado) porque conflitos podem
    ser anexados a um objeto já existente durante a fusão espacial, depois
    que o objeto primário já foi criado a partir da introspecção nativa ou
    de uma detecção visual sem sobreposição.

    `conteudo` não estava na Anatomia originalmente aprovada — foi
    adicionado ao tentar produzir uma primeira saída Markdown de verdade e
    perceber que não havia onde guardar o texto já extraído. Populado na
    própria Fase 1 apenas para TEXTO_CORRIDO (a extração é trivial e
    gratuita via PyMuPDF, sem exigir escolha de ferramenta). Para
    TABELA_NATIVA e IMAGEM, o conteúdo depende de uma ferramenta ainda não
    escolhida (parser de tabela, OCR, VLM) — permanece None até a Fase 2
    preenchê-lo.

    Os cinco últimos campos são populados pela Fase 2. Eles têm valor
    default para que a Fase 1 siga construindo objetos sem conhecê-los,
    mas atenção à distinção — ela é o que faz "continua no default"
    funcionar como sinal de pendência:

    - `proveniencia` **tem que terminar a Fase 2 decidida**, inclusive
      como `Proveniencia.NENHUMA` quando o objeto legitimamente não tem
      conteúdo. `None` depois da Fase 2 é bug, não estado válido, e o
      teste do orquestrador verifica isso.
    - `rotulo_semantico`, `estrutura_tabela`, `glifos_absorvidos`,
      `imagens_absorvidas` e `falhas` podem terminar no default de forma
      legítima: nem todo objeto vem do OCR, nem toda coisa é tabela,
      absorver zero glifos/imagens é resultado correto e lista de falhas
      vazia é o caso feliz.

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
