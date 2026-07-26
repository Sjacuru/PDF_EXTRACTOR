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


class TipoObjeto(StrEnum):
    """Classificação preliminar de um objeto geométrico detectado na página.

    "Imagem decorativa" e "imagem com texto" (categorias distintas na ideia
    original do projeto) foram deliberadamente unificadas em um único valor,
    IMAGEM — a distinção entre as duas vive no campo `contem_texto` de
    `ObjetoGeometrico`, não em tipos separados aqui.
    """

    TEXTO_CORRIDO = "texto_corrido"
    TABELA_NATIVA = "tabela_nativa"
    IMAGEM = "imagem"
    VETOR_GRAFICO = "vetor_grafico"
    TEXTO_ORIENTACAO_ATIPICA = "texto_orientacao_atipica"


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
    """

    x0: float
    y0: float
    x1: float
    y1: float

    def __post_init__(self) -> None:
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            raise ValueError(
                "BoundingBox inválido: x1 e y1 devem ser maiores que x0 e "
                f"y0 respectivamente (recebido x0={self.x0}, y0={self.y0}, "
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
    """

    bbox: BoundingBox
    tipo_preliminar: TipoObjeto
    origem: Origem
    contem_texto: bool | None = None
    conteudo: str | None = None
    conflitos: list[ConflitoRegistrado] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.tipo_preliminar is not TipoObjeto.IMAGEM and self.contem_texto is not None:
            raise ValueError(
                "contem_texto só é aplicável a objetos do tipo IMAGEM "
                f"(recebido tipo_preliminar={self.tipo_preliminar!r}, "
                f"contem_texto={self.contem_texto!r})"
            )
