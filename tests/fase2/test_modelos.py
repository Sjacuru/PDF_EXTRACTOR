"""Testes do modelo de dados da Fase 2 (item 1).

Cobrem três coisas distintas: os invariantes dos tipos novos, a regra dos
defaults acordada no grill-me (o que pode e o que não pode terminar a fase
no valor default), e — o mais importante — a garantia de que a Fase 1 não
passou a depender da Fase 2 em runtime.
"""

import subprocess
import sys

import pytest

from pdf_extractor.modelos import (
    BoundingBox,
    CelulaTabela,
    EstruturaTabela,
    FalhaRegistrada,
    ObjetoGeometrico,
    Origem,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)

BBOX = BoundingBox(x0=10.0, y0=20.0, x1=110.0, y1=220.0)


# --- Independência entre as fases -----------------------------------------


def test_importar_fase1_nao_carrega_logica_da_fase2_em_runtime() -> None:
    """Fase 1 não pode depender da lógica da Fase 2 em runtime.

    Antes da promoção do modelo compartilhado (`pdf_extractor/modelos.py`),
    esta garantia era sobre `fase1/modelos.py` não carregar `fase2/modelos.py`
    por causa da anotação de tipo dos campos que a Fase 2 acrescentava a
    `ObjetoGeometrico`. Com o modelo compartilhado, `pdf_extractor.modelos`
    é importado pelos dois lados de propósito — não é isso que se audita
    mais. O que continua importando é que a **lógica** da Fase 1
    (introspecção nativa, geometria, detecção visual, fusão, orquestrador)
    não carregue a **lógica** da Fase 2 (classificação, tabela, OCR,
    reconciliação, descrição, orquestrador).

    Roda em subprocesso limpo pelo mesmo motivo de sempre: no processo de
    teste, outros imports já teriam carregado a Fase 2 de qualquer forma,
    e o teste não teria como falhar mesmo se a regressão existisse.
    """
    codigo = (
        "import sys; "
        "import pdf_extractor.fase1.orquestrador; "
        "modulos_fase2 = sorted(m for m in sys.modules if m.startswith('pdf_extractor.fase2')); "
        "print(modulos_fase2)"
    )
    resultado = subprocess.run(
        [sys.executable, "-c", codigo], capture_output=True, text=True, check=True
    )
    assert resultado.stdout.strip() == "[]", (
        "Importar a Fase 1 carregou módulo(s) de lógica da Fase 2: "
        f"{resultado.stdout.strip()} — a dependência deixou de ser só do "
        "modelo compartilhado."
    )


def test_objeto_da_fase1_e_construivel_sem_conhecer_a_fase2() -> None:
    objeto = ObjetoGeometrico(
        bbox=BBOX, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.NATIVO
    )

    assert objeto.proveniencia is None
    assert objeto.rotulo_semantico is None
    assert objeto.estrutura_tabela is None
    assert objeto.glifos_absorvidos == 0
    assert objeto.imagens_absorvidas == 0
    assert objeto.falhas == []


# --- Proveniencia: NENHUMA é decisão, None é ausência de decisão ------------


def test_nenhuma_e_um_valor_decidido_distinto_de_none() -> None:
    """Sem NENHUMA, um vetor decorativo terminaria a fase indistinguível de
    um objeto que ninguém processou."""
    decorativo = ObjetoGeometrico(
        bbox=BBOX,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.NENHUMA,
    )

    assert decorativo.proveniencia is not None
    assert decorativo.proveniencia is Proveniencia.NENHUMA
    assert decorativo.conteudo is None


def test_proveniencia_cobre_todas_as_ferramentas_do_grill_me() -> None:
    assert {p.value for p in Proveniencia} == {
        "nativa",
        "ocr",
        "vlm",
        "parser_tabela",
        "nenhuma",
    }


# --- TipoFalha: só timeout e loop dão retry (Ramo 8) -----------------------


@pytest.mark.parametrize("tipo", [TipoFalha.TIMEOUT, TipoFalha.LOOP])
def test_falhas_transitorias_merecem_retry(tipo: TipoFalha) -> None:
    assert tipo.merece_retry is True


@pytest.mark.parametrize("tipo", [TipoFalha.VAZIO, TipoFalha.ERRO_FERRAMENTA])
def test_vazio_e_erro_de_ferramenta_nao_repetem(tipo: TipoFalha) -> None:
    """Vazio é resposta determinada, não falha transitória: repetir devolve
    o mesmo vazio e só queima tempo."""
    assert tipo.merece_retry is False


# --- FalhaRegistrada -------------------------------------------------------


def test_falha_registrada_guarda_o_contexto_da_tentativa() -> None:
    falha = FalhaRegistrada(
        tipo=TipoFalha.TIMEOUT,
        tentativas=5,
        pagina=3,
        bbox=BBOX,
        mensagem="llama-server nao respondeu em 600s",
    )

    assert falha.tentativas == 5
    assert falha.pagina == 3
    assert falha.bbox == BBOX


def test_falha_registrada_exige_ao_menos_uma_tentativa() -> None:
    with pytest.raises(ValueError, match="ao menos uma tentativa"):
        FalhaRegistrada(
            tipo=TipoFalha.VAZIO, tentativas=0, pagina=1, bbox=BBOX, mensagem=""
        )


def test_falha_pode_ser_anexada_a_objeto_existente() -> None:
    """Mesma forma do ConflitoRegistrado: o objeto já existe quando a
    ferramenta falha, então a lista é mutada no lugar."""
    objeto = ObjetoGeometrico(
        bbox=BBOX, tipo_preliminar=TipoObjeto.IMAGEM, origem=Origem.NATIVO
    )
    objeto.falhas.append(
        FalhaRegistrada(
            tipo=TipoFalha.LOOP, tentativas=5, pagina=1, bbox=BBOX, mensagem="171717..."
        )
    )

    assert len(objeto.falhas) == 1
    assert objeto.falhas[0].tipo is TipoFalha.LOOP


# --- EstruturaTabela -------------------------------------------------------


def test_estrutura_tabela_aceita_grade_valida() -> None:
    estrutura = EstruturaTabela(
        n_linhas=2,
        n_colunas=2,
        celulas=(
            CelulaTabela(linha=0, coluna=0, bbox=BBOX, conteudo="<p>a</p>"),
            CelulaTabela(linha=1, coluna=1, bbox=BBOX, conteudo=None),
        ),
    )

    assert estrutura.n_linhas == 2
    assert len(estrutura.celulas) == 2


def test_estrutura_tabela_vazia_e_valida() -> None:
    assert EstruturaTabela(n_linhas=0, n_colunas=0).celulas == ()


@pytest.mark.parametrize(
    "linha,coluna",
    [(2, 0), (0, 2), (-1, 0), (0, -1)],
)
def test_celula_fora_da_grade_e_rejeitada(linha: int, coluna: int) -> None:
    """Erro de indexação numa tabela vira erro de fidelidade silencioso na
    Fase 3 — melhor falhar na construção."""
    with pytest.raises(ValueError, match="fora da grade"):
        EstruturaTabela(
            n_linhas=2,
            n_colunas=2,
            celulas=(CelulaTabela(linha=linha, coluna=coluna, bbox=BBOX),),
        )


def test_dimensao_negativa_e_rejeitada() -> None:
    with pytest.raises(ValueError, match="dimensão negativa"):
        EstruturaTabela(n_linhas=-1, n_colunas=2)


# --- Campos novos em ObjetoGeometrico --------------------------------------


def test_objeto_aceita_estrutura_de_tabela_e_proveniencia_de_parser() -> None:
    objeto = ObjetoGeometrico(
        bbox=BBOX,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.PARSER_TABELA,
        estrutura_tabela=EstruturaTabela(n_linhas=1, n_colunas=1),
    )

    assert objeto.estrutura_tabela is not None
    assert objeto.estrutura_tabela.n_linhas == 1


def test_objeto_de_ocr_guarda_html_e_rotulo_semantico() -> None:
    """Conteúdo é HTML normalizado (decisão do contrato de saída): o negrito
    do original é fidelidade real e não pode ser achatado em texto puro."""
    objeto = ObjetoGeometrico(
        bbox=BBOX,
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.VISUAL,
        conteudo="<h2>2. CONCEITOS E OBJETIVOS</h2>",
        proveniencia=Proveniencia.OCR,
        rotulo_semantico="SectionHeader",
    )

    assert objeto.conteudo.startswith("<h2>")
    assert objeto.rotulo_semantico == "SectionHeader"
    assert objeto.proveniencia is Proveniencia.OCR


def test_glifos_absorvidos_registra_a_consolidacao() -> None:
    """841 fragmentos viram ~12 blocos; o objeto resultante registra quantos
    absorveu, já que os glifos individuais não seguem para a Fase 3."""
    objeto = ObjetoGeometrico(
        bbox=BBOX,
        tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
        origem=Origem.VISUAL,
        proveniencia=Proveniencia.OCR,
        glifos_absorvidos=37,
    )

    assert objeto.glifos_absorvidos == 37


def test_glifos_absorvidos_negativo_e_rejeitado() -> None:
    with pytest.raises(ValueError, match="não pode ser negativo"):
        ObjetoGeometrico(
            bbox=BBOX,
            tipo_preliminar=TipoObjeto.TEXTO_CORRIDO,
            origem=Origem.VISUAL,
            glifos_absorvidos=-1,
        )


def test_imagens_absorvidas_registra_a_consolidacao() -> None:
    """Fragmentos de imagem adjacentes viram um só objeto antes da descrição
    via VLM (item 6); o objeto resultante registra quantos absorveu, mesmo
    princípio de `glifos_absorvidos` mas para uma consolidação diferente."""
    objeto = ObjetoGeometrico(
        bbox=BBOX,
        tipo_preliminar=TipoObjeto.IMAGEM,
        origem=Origem.NATIVO,
        contem_texto=False,
        proveniencia=Proveniencia.VLM,
        imagens_absorvidas=3,
    )

    assert objeto.imagens_absorvidas == 3


def test_imagens_absorvidas_negativo_e_rejeitado() -> None:
    with pytest.raises(ValueError, match="não pode ser negativo"):
        ObjetoGeometrico(
            bbox=BBOX,
            tipo_preliminar=TipoObjeto.IMAGEM,
            origem=Origem.NATIVO,
            contem_texto=False,
            imagens_absorvidas=-1,
        )
