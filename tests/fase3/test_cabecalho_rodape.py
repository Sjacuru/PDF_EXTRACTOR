"""Testes de pdf_extractor.fase3.cabecalho_rodape (item 3).

Só objetos construídos à mão — a detecção opera sobre o mapa já pronto da
Fase 2, então não precisa de PDF nem de modelo. Os casos cobrem as duas
etapas (posição com âncora de alinhamento; conteúdo idêntico ou contador de
página) e o que a regra deve recusar: identificador de seção na mesma
posição, texto igual em posição diferente, ocorrência única, objeto com
falha.
"""

import pytest

from pdf_extractor.fase3.cabecalho_rodape import detectar_cabecalhos_rodapes
from pdf_extractor.modelos import (
    BoundingBox,
    FalhaRegistrada,
    ObjetoGeometrico,
    Origem,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)

TOPO = BoundingBox(50.0, 20.0, 300.0, 32.0)
CORPO = BoundingBox(50.0, 100.0, 500.0, 400.0)
RODAPE = BoundingBox(50.0, 780.0, 110.0, 792.0)


def texto(conteudo: str, bbox: BoundingBox = CORPO, **kwargs) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=bbox,
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.NATIVO,
        conteudo=f"<p>{conteudo}</p>",
        proveniencia=Proveniencia.NATIVA,
        **kwargs,
    )


def test_cabecalho_identico_em_tres_paginas_vira_um_bloco_e_sai_do_corpo() -> None:
    cabecalhos = [texto("MANUAL DE<br/>GESTÃO", TOPO) for _ in range(3)]
    corpos = [texto(f"parágrafo {palavra}") for palavra in ("um", "dois", "três")]
    paginas = [[c, p] for c, p in zip(cabecalhos, corpos)]

    blocos, paginas_corpo = detectar_cabecalhos_rodapes(paginas)

    [bloco] = blocos
    assert bloco.ocorrencias == tuple(cabecalhos)
    assert bloco.paginas == (0, 1, 2)
    assert paginas_corpo == [[p] for p in corpos]


@pytest.mark.parametrize(
    "bboxes",
    [
        pytest.param(
            [BoundingBox(50, 780, 100, 792), BoundingBox(50, 780, 106, 792), BoundingBox(50, 780, 106, 792)],
            id="alinhado à esquerda: x1 cresce com o dígito a mais",
        ),
        pytest.param(
            [BoundingBox(500, 780, 550, 792), BoundingBox(494, 780, 550, 792), BoundingBox(494, 780, 550, 792)],
            id="alinhado à direita: x0 recua",
        ),
        pytest.param(
            [BoundingBox(275, 780, 325, 792), BoundingBox(272, 780, 328, 792), BoundingBox(272, 780, 328, 792)],
            id="centralizado: os dois lados crescem",
        ),
    ],
)
def test_contador_de_pagina_agrupa_em_qualquer_ancora_de_alinhamento(bboxes: list[BoundingBox]) -> None:
    """"Página 9", "Página 10", "Página 11": o token numérico avança o mesmo
    que a página, e a largura muda quando entra um dígito a mais."""
    rodapes = [texto(f"Página {9 + i}", bbox) for i, bbox in enumerate(bboxes)]
    corpos = [texto(f"parágrafo {palavra}") for palavra in ("um", "dois", "três")]
    paginas = [[r, c] for r, c in zip(rodapes, corpos)]

    blocos, paginas_corpo = detectar_cabecalhos_rodapes(paginas)

    [bloco] = blocos
    assert bloco.ocorrencias == tuple(rodapes)
    assert all(len(pagina) == 1 for pagina in paginas_corpo)


def test_numero_de_pagina_puro_agrupa() -> None:
    paginas = [[texto(str(numero), RODAPE)] for numero in (1, 2, 3)]

    blocos, paginas_corpo = detectar_cabecalhos_rodapes(paginas)

    assert len(blocos) == 1
    assert blocos[0].paginas == (0, 1, 2)
    assert paginas_corpo == [[], [], []]


def test_contador_tolera_pagina_sem_ocorrencia() -> None:
    """Página 2 sem rodapé: "Página 3" ainda avança o mesmo que a página."""
    primeira, terceira = texto("Página 1", RODAPE), texto("Página 3", RODAPE)
    paginas = [[primeira], [texto("sem rodapé")], [terceira]]

    blocos, _ = detectar_cabecalhos_rodapes(paginas)

    [bloco] = blocos
    assert bloco.ocorrencias == (primeira, terceira)
    assert bloco.paginas == (0, 2)


def test_identificador_de_secao_na_mesma_posicao_nao_agrupa() -> None:
    """Caso real do manual (páginas 38, 39 e 42): "ANEXO B", "ANEXO F",
    "ANEXO C" no mesmo bbox. Letras não são contador; agrupar removeria
    dois títulos do documento."""
    titulos = [texto(f"ANEXO {letra}", TOPO) for letra in "BFC"]
    paginas = [[t] for t in titulos]

    blocos, paginas_corpo = detectar_cabecalhos_rodapes(paginas)

    assert blocos == []
    assert paginas_corpo == [[t] for t in titulos]


def test_numero_que_nao_acompanha_a_pagina_nao_e_contador() -> None:
    """Anexo 1 ocupa duas páginas, Anexo 2 vem depois: "ANEXO 1" repete
    idêntico (agrupa), "ANEXO 2" avança 1 enquanto a página avança 2."""
    anexo1_a, anexo1_b, anexo2 = texto("ANEXO 1", TOPO), texto("ANEXO 1", TOPO), texto("ANEXO 2", TOPO)

    blocos, paginas_corpo = detectar_cabecalhos_rodapes([[anexo1_a], [anexo1_b], [anexo2]])

    [bloco] = blocos
    assert bloco.ocorrencias == (anexo1_a, anexo1_b)
    assert paginas_corpo == [[], [], [anexo2]]


def test_token_nao_numerico_diferente_nao_agrupa_mesmo_com_contador_junto() -> None:
    paginas = [[texto("Capítulo 1 – Introdução", TOPO)], [texto("Capítulo 2 – Métodos", TOPO)]]

    blocos, _ = detectar_cabecalhos_rodapes(paginas)

    assert blocos == []


def test_dois_contadores_na_mesma_linha_agrupam() -> None:
    """O PyMuPDF funde texto na mesma linha de base num bloco só: rodapé à
    esquerda e número à direita chegam como "Página 1 de 4 1". Os dois
    tokens avançam com a página — caso visto no PDF de demonstração."""
    rodapes = [texto(f"Página {n} de 4 {n}", RODAPE) for n in (1, 2, 3, 4)]

    blocos, paginas_corpo = detectar_cabecalhos_rodapes([[r] for r in rodapes])

    [bloco] = blocos
    assert bloco.ocorrencias == tuple(rodapes)
    assert paginas_corpo == [[], [], [], []]


def test_dois_numeros_que_nao_avancam_juntos_nao_agrupam() -> None:
    """Todo token que varia precisa ser contador: "1"→"2" acompanha a página,
    mas "2021"→"2023" avança 2 enquanto a página avança 1."""
    paginas = [[texto("Edição 1 de 2021", RODAPE)], [texto("Edição 2 de 2023", RODAPE)]]

    blocos, _ = detectar_cabecalhos_rodapes(paginas)

    assert blocos == []


def test_digito_sobrescrito_nao_e_contador_nem_quebra() -> None:
    """`"²".isdigit()` é True mas `int("²")` falha — a regra usa `isdecimal`."""
    paginas = [[texto("Nota ²", RODAPE)], [texto("Nota ³", RODAPE)]]

    blocos, _ = detectar_cabecalhos_rodapes(paginas)

    assert blocos == []


def test_mesmo_texto_em_posicao_diferente_nao_agrupa() -> None:
    paginas = [[texto("Aviso legal", TOPO)], [texto("Aviso legal", CORPO)]]

    blocos, _ = detectar_cabecalhos_rodapes(paginas)

    assert blocos == []


def test_ocorrencia_unica_nao_e_bloco_repetido() -> None:
    unico = texto("Só aqui", TOPO)

    blocos, paginas_corpo = detectar_cabecalhos_rodapes([[unico], [texto("outra coisa")]])

    assert blocos == []
    assert paginas_corpo[0] == [unico]


def test_objeto_com_falha_fica_no_corpo() -> None:
    """A serialização precisa dele na posição original para emitir o
    marcador de falha."""
    falha = FalhaRegistrada(tipo=TipoFalha.VAZIO, tentativas=1, pagina=1, bbox=TOPO, mensagem="")
    com_falha = ObjetoGeometrico(
        bbox=TOPO, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.NATIVO,
        proveniencia=Proveniencia.OCR, falhas=[falha],
    )
    paginas = [[texto("MANUAL", TOPO)], [com_falha], [texto("MANUAL", TOPO)]]

    blocos, paginas_corpo = detectar_cabecalhos_rodapes(paginas)

    [bloco] = blocos
    assert bloco.paginas == (0, 2)
    assert paginas_corpo[1] == [com_falha]


def test_objetos_sem_conteudo_nao_sao_candidatos() -> None:
    decorativo = ObjetoGeometrico(
        bbox=TOPO, tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO,
        proveniencia=Proveniencia.NENHUMA,
    )
    paginas = [[decorativo], [ObjetoGeometrico(
        bbox=TOPO, tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO,
        proveniencia=Proveniencia.NENHUMA,
    )]]

    blocos, paginas_corpo = detectar_cabecalhos_rodapes(paginas)

    assert blocos == []
    assert paginas_corpo[0] == [decorativo]


def test_blocos_saem_na_ordem_da_primeira_pagina_e_de_cima_para_baixo() -> None:
    """Rodapé listado antes do cabeçalho na página 1, e um bloco que só
    começa na página 2: a saída ordena por primeira página, depois por y."""
    paginas = [
        [texto("Página 1", RODAPE), texto("MANUAL", TOPO)],
        [texto("Página 2", RODAPE), texto("MANUAL", TOPO), texto("Nota", CORPO)],
        [texto("Página 3", RODAPE), texto("MANUAL", TOPO), texto("Nota", CORPO)],
    ]

    blocos, _ = detectar_cabecalhos_rodapes(paginas)

    assert [b.representante.conteudo for b in blocos] == ["<p>MANUAL</p>", "<p>Página 1</p>", "<p>Nota</p>"]
    assert [b.paginas for b in blocos] == [(0, 1, 2), (0, 1, 2), (1, 2)]


def test_corpo_preserva_os_demais_objetos_na_ordem_e_nao_altera_a_entrada() -> None:
    cabecalho_a, cabecalho_b = texto("MANUAL", TOPO), texto("MANUAL", TOPO)
    corpo_a1, corpo_a2, corpo_b = texto("a1"), texto("a2"), texto("b")
    paginas = [[corpo_a1, cabecalho_a, corpo_a2], [cabecalho_b, corpo_b]]
    copia_da_entrada = [list(pagina) for pagina in paginas]

    _, paginas_corpo = detectar_cabecalhos_rodapes(paginas)

    assert paginas_corpo == [[corpo_a1, corpo_a2], [corpo_b]]
    assert paginas_corpo[0][0] is corpo_a1
    assert paginas == copia_da_entrada


def test_tokens_sem_tags_resolve_entidades() -> None:
    """`&nbsp;` não é palavra e `&amp;` compara como `&` — a mesma normalização
    serve ao item 6 (cabeçalho repetido) e aos itens 7 e 9 (há texto?)."""
    from pdf_extractor.fase3.cabecalho_rodape import tokens_sem_tags

    assert tokens_sem_tags("<p>&nbsp;</p>") == []
    assert tokens_sem_tags("<p>P&amp;D <b>e</b> C&amp;A</p>") == ["P&D", "e", "C&A"]
    assert detectar_cabecalhos_rodapes([[texto("&nbsp;", TOPO)], [texto("&nbsp;", TOPO)]])[0] == []
