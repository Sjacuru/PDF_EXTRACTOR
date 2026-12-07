"""Introspecção nativa da Fase 1: extrai objetos direto da estrutura do PDF.

Cobre a metade "nativo sempre" da Anatomia aprovada — texto, imagens e
vetores agrupados por conectividade — via PyMuPDF, sem nenhum motor visual
envolvido. Cobertura (Shapely), verificação de presença de texto em
imagens, detecção visual (Surya) e fusão espacial são passos seguintes,
ainda não implementados.
"""

from __future__ import annotations

import fitz

from pdf_extractor.fase1.geometria import agrupar_por_conectividade, uniao_bbox
from pdf_extractor.modelos import (
    BoundingBox,
    LinhaNativa,
    ObjetoGeometrico,
    Origem,
    PalavraNativa,
    TipoObjeto,
)


def _palavra_nativa(caracteres: list[dict]) -> PalavraNativa:
    return PalavraNativa(
        bbox=BoundingBox(
            min(caractere["bbox"][0] for caractere in caracteres),
            min(caractere["bbox"][1] for caractere in caracteres),
            max(caractere["bbox"][2] for caractere in caracteres),
            max(caractere["bbox"][3] for caractere in caracteres),
        ),
        texto="".join(caractere["c"] for caractere in caracteres),
    )


def _linha_nativa(linha: dict) -> LinhaNativa | None:
    """A linha do `rawdict` com texto, ou `None` se ela é só de espaço.

    Palavra é a sequência de caracteres entre espaços (o mesmo critério de
    `str.split`), com a caixa da união das caixas dos caracteres — sem
    segunda chamada ao PyMuPDF nem casamento por geometria."""
    caracteres = [caractere for span in linha["spans"] for caractere in span["chars"]]
    texto = "".join(caractere["c"] for caractere in caracteres)
    if not texto.strip():
        return None
    palavras: list[PalavraNativa] = []
    atual: list[dict] = []
    for caractere in caracteres:
        if caractere["c"].isspace():
            if atual:
                palavras.append(_palavra_nativa(atual))
                atual = []
        else:
            atual.append(caractere)
    if atual:
        palavras.append(_palavra_nativa(atual))
    return LinhaNativa(bbox=BoundingBox(*linha["bbox"]), texto=texto, palavras=tuple(palavras))


def _extrair_blocos_de_texto(pagina: fitz.Page) -> list[ObjetoGeometrico]:
    """Extrai blocos de texto nativo da página, com as linhas e as palavras.

    Usa `page.get_text("rawdict")` (PyMuPDF) e mantém só blocos type==0
    (texto; type==1 é imagem, tratada separadamente). O texto de cada linha
    é a concatenação dos caracteres dos seus spans (o espaçamento real já
    está neles); linhas diferentes são unidas com espaço, para não colar a
    última palavra de uma linha com a primeira da próxima. Linha só de
    espaço fica de fora — o PyMuPDF dá uma por célula vazia atravessada
    (645 no manual) e ela não tem palavra a repartir; muda o conteúdo de 12
    dos 623 textos do manual. O espaço duplo que 354 deles têm vem do
    espaço no fim de uma linha somado ao espaço de junção, e fica.

    Cada objeto leva também `linhas`: a caixa e o texto de cada linha, e
    as palavras dela com a caixa de cada uma (união das caixas dos
    caracteres). A reconciliação da Fase 2 usa isso para repartir entre as
    células de uma tabela o texto que o PyMuPDF funde num bloco só (frente
    A2 da reabertura da Fase 2, 2026-11-30). `rawdict`, e não o `dict`
    com uma segunda chamada `get_text("words")` casada às linhas por
    geometria, como a anatomia previa: as palavras saem dos caracteres da
    própria linha, sem casamento a errar — medido igual nas duas formas em
    todo o corpus (3.027 linhas, 14.924 palavras, o mesmo texto e as mesmas
    caixas de linha e de bloco que o `dict` dá), e a chamada sai mais
    rápida (0,9 s contra 1,1 s de `dict` mais `words` no manual inteiro).
    Palavra é separada por `str.isspace`, o critério de `str.split`: o
    espaço não separável (U+00A0) separa, como no `split`.

    O dicionário traz também tamanho e nome da fonte de cada span, e eles
    são deliberadamente ignorados: hierarquia de título em texto nativo
    vem do rótulo semântico do OCR de página inteira, transferido na
    reconciliação da Fase 2 (ver `modelos.ObjetoGeometrico`), não de
    ranking de tamanho — título no tamanho do corpo, só em negrito, é
    comum demais para o tamanho decidir.

    Limitação conhecida (DAN-0002): se dois blocos de texto nativos se
    sobrepõem espacialmente na página, o próprio PyMuPDF já os funde em um
    único bloco antes desta função rodar — não há aqui nenhuma tentativa
    de detectar ou desfazer essa fusão.
    """
    objetos = []
    for bloco in pagina.get_text("rawdict")["blocks"]:
        if bloco["type"] != 0:
            continue

        linhas = tuple(
            linha_nativa
            for linha in bloco["lines"]
            if (linha_nativa := _linha_nativa(linha)) is not None
        )
        texto = " ".join(linha.texto for linha in linhas).strip()
        if not texto:
            continue

        objetos.append(
            ObjetoGeometrico(
                bbox=BoundingBox(*bloco["bbox"]),
                tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
                origem=Origem.NATIVO,
                conteudo=texto,
                linhas=linhas,
            )
        )
    return objetos


def _extrair_imagens(pagina: fitz.Page) -> list[ObjetoGeometrico]:
    """Extrai imagens nativas (XObjects) da página.

    `contem_texto` fica None deliberadamente — classificar se uma imagem
    contém texto é o item 4 da lista de implementação (detector de
    presença de texto), ainda não construído. Esta função só mapeia
    geometria.

    Uma mesma imagem (mesmo xref) pode aparecer em mais de um retângulo se
    for reutilizada em múltiplos lugares da página; cada ocorrência vira
    um ObjetoGeometrico próprio, porque a Fase 1 mapeia posições na
    página, não recursos únicos do PDF.
    """
    objetos = []
    for imagem in pagina.get_images():
        xref = imagem[0]
        for retangulo in pagina.get_image_rects(xref):
            objetos.append(
                ObjetoGeometrico(
                    bbox=BoundingBox(retangulo.x0, retangulo.y0, retangulo.x1, retangulo.y1),
                    tipo_preliminar=TipoObjeto.IMAGEM,
                    origem=Origem.NATIVO,
                    contem_texto=None,
                )
            )
    return objetos


def _extrair_vetores_agrupados(pagina: fitz.Page) -> list[ObjetoGeometrico]:
    """Extrai desenhos vetoriais da página, agrupados por conectividade.

    `get_drawings()` retorna um caminho vetorial por primitiva (uma grade
    de tabela 3x3, por exemplo, vira várias linhas retas separadas) — sem
    agrupamento, cada linha viraria um objeto próprio, sem sentido visual.
    Usa `agrupar_por_conectividade` (geometria.py) para juntar primitivas
    próximas/sobrepostas num único objeto por componente conectado.

    Todo grupo vira TipoObjeto.VETOR_GRAFICO, nunca TABELA_NATIVA —
    decidido com o usuário: distinguir "isto é uma tabela" de outros
    desenhos vetoriais é classificação de conteúdo, responsabilidade da
    Fase 2, não desta função.

    Limitação conhecida (DAN-0003): se duas tabelas nativas se sobrepõem e
    suas linhas se cruzam geometricamente, o agrupamento por conectividade
    as funde em um único VETOR_GRAFICO — não há aqui nenhuma tentativa de
    detectar ou desfazer essa fusão.
    """
    caixas = [BoundingBox(*desenho["rect"]) for desenho in pagina.get_drawings()]
    if not caixas:
        return []

    grupos_de_indices = agrupar_por_conectividade(caixas)

    return [
        ObjetoGeometrico(
            bbox=uniao_bbox([caixas[indice] for indice in grupo]),
            tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
            origem=Origem.NATIVO,
        )
        for grupo in grupos_de_indices
    ]


def introspectar_pagina_nativa(pagina: fitz.Page) -> list[ObjetoGeometrico]:
    """Introspecção nativa completa de uma página: texto + imagens + vetores.

    Interface pública deste módulo. A ordem dos objetos retornados não
    tem significado de leitura — linearização é responsabilidade da
    Fase 3, não desta função, que só mapeia geometria.
    """
    return (
        _extrair_blocos_de_texto(pagina)
        + _extrair_imagens(pagina)
        + _extrair_vetores_agrupados(pagina)
    )
