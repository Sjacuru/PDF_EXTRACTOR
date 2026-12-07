"""Testes do modelo de dados da Fase 3 (itens 1 e 3).

Cobrem os invariantes dos tipos — o que `ResultadoExtracao` exige de quem
o constrói, o que torna uma `ContinuidadeTabela` ou um `BlocoRepetido`
inválidos — e a direção de dependência entre as fases: uma fase anterior
não pode carregar a seguinte.
"""

import dataclasses
import subprocess
import sys

import pytest

from pdf_extractor.fase3.modelos import BlocoRepetido, ContinuidadeTabela, ResultadoExtracao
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


def tabela(n_linhas: int = 3, n_colunas: int = 2) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BBOX,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.PARSER_TABELA,
        estrutura_tabela=EstruturaTabela(n_linhas=n_linhas, n_colunas=n_colunas),
    )


def sem_tabela() -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BBOX, tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO
    )


# --- ResultadoExtracao -------------------------------------------------------


def test_resultado_guarda_markdown_e_falhas() -> None:
    falha = FalhaRegistrada(
        tipo=TipoFalha.VAZIO, tentativas=1, pagina=0, bbox=BBOX, mensagem=""
    )

    resultado = ResultadoExtracao(markdown="# Título", falhas=(falha,))

    assert resultado.markdown == "# Título"
    assert resultado.falhas == (falha,)


def test_resultado_e_imutavel() -> None:
    resultado = ResultadoExtracao(markdown="", falhas=())

    with pytest.raises(dataclasses.FrozenInstanceError):
        resultado.markdown = "outro"  # type: ignore[misc]


def test_resultado_exige_falhas_explicitas() -> None:
    with pytest.raises(TypeError):
        ResultadoExtracao(markdown="")  # type: ignore[call-arg]


# --- ContinuidadeTabela ------------------------------------------------------


def test_continuidade_liga_duas_tabelas() -> None:
    anterior, continuacao = tabela(), tabela()

    ligacao = ContinuidadeTabela(
        anterior=anterior, continuacao=continuacao, linhas_cabecalho_repetidas=1
    )

    assert ligacao.anterior is anterior
    assert ligacao.continuacao is continuacao
    assert ligacao.linhas_cabecalho_repetidas == 1


@pytest.mark.parametrize("lado_sem_tabela", ["anterior", "continuacao"])
def test_continuidade_rejeita_objeto_sem_tabela(lado_sem_tabela: str) -> None:
    objetos = {"anterior": tabela(), "continuacao": tabela()}
    objetos[lado_sem_tabela] = sem_tabela()

    with pytest.raises(ValueError, match="estrutura_tabela nos dois objetos"):
        ContinuidadeTabela(**objetos, linhas_cabecalho_repetidas=0)


def test_continuidade_rejeita_numero_de_colunas_diferente() -> None:
    with pytest.raises(ValueError, match="mesmo número de colunas"):
        ContinuidadeTabela(
            anterior=tabela(n_colunas=2),
            continuacao=tabela(n_colunas=3),
            linhas_cabecalho_repetidas=0,
        )


@pytest.mark.parametrize("linhas", [-1, 4])
def test_continuidade_rejeita_linhas_repetidas_fora_do_intervalo(linhas: int) -> None:
    with pytest.raises(ValueError, match="fora do intervalo"):
        ContinuidadeTabela(
            anterior=tabela(),
            continuacao=tabela(n_linhas=3),
            linhas_cabecalho_repetidas=linhas,
        )


@pytest.mark.parametrize("linhas", [0, 3])
def test_continuidade_aceita_os_limites_do_intervalo(linhas: int) -> None:
    ligacao = ContinuidadeTabela(
        anterior=tabela(),
        continuacao=tabela(n_linhas=3),
        linhas_cabecalho_repetidas=linhas,
    )

    assert ligacao.linhas_cabecalho_repetidas == linhas


def test_continuidade_rejeita_trecho_que_continua_a_si_mesmo() -> None:
    unico = tabela()
    with pytest.raises(ValueError, match="dois trechos distintos"):
        ContinuidadeTabela(anterior=unico, continuacao=unico, linhas_cabecalho_repetidas=0)


def test_continuidade_rejeita_corte_dentro_de_celula_mesclada() -> None:
    """O detector recua o corte até a âncora; o modelo garante o mesmo para
    ligação montada à mão — a serialização descarta linhas inteiras e um
    `rowspan` cortado deslocaria as linhas seguintes."""
    continuacao = ObjetoGeometrico(
        bbox=BBOX,
        tipo_preliminar=TipoObjeto.VETOR_GRAFICO,
        origem=Origem.NATIVO,
        proveniencia=Proveniencia.PARSER_TABELA,
        estrutura_tabela=EstruturaTabela(
            n_linhas=4,
            n_colunas=2,
            celulas=(CelulaTabela(linha=1, coluna=0, bbox=BBOX, rowspan=2), CelulaTabela(linha=1, coluna=1, bbox=BBOX)),
        ),
    )
    with pytest.raises(ValueError, match="corta uma célula mesclada"):
        ContinuidadeTabela(anterior=tabela(), continuacao=continuacao, linhas_cabecalho_repetidas=2)
    for corte_valido in (1, 3):  # na âncora, ou logo depois da célula
        ContinuidadeTabela(anterior=tabela(), continuacao=continuacao, linhas_cabecalho_repetidas=corte_valido)


# --- BlocoRepetido -----------------------------------------------------------


def texto(conteudo: str) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=BBOX, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.NATIVO, conteudo=conteudo
    )


def test_bloco_repetido_guarda_todas_as_ocorrencias_e_a_primeira_e_a_representante() -> None:
    primeira, segunda = texto("<p>Página 1</p>"), texto("<p>Página 2</p>")

    bloco = BlocoRepetido(ocorrencias=(primeira, segunda), paginas=(0, 1))

    assert bloco.representante is primeira
    assert bloco.ocorrencias == (primeira, segunda)
    assert bloco.paginas == (0, 1)


def test_bloco_repetido_exige_ao_menos_duas_ocorrencias() -> None:
    with pytest.raises(ValueError, match="ao menos duas ocorrências"):
        BlocoRepetido(ocorrencias=(texto("<p>x</p>"),), paginas=(0,))


def test_bloco_repetido_exige_uma_pagina_por_ocorrencia() -> None:
    with pytest.raises(ValueError, match="uma página por ocorrência"):
        BlocoRepetido(ocorrencias=(texto("<p>x</p>"), texto("<p>x</p>")), paginas=(0,))


@pytest.mark.parametrize("paginas", [(1, 1), (2, 1)])
def test_bloco_repetido_exige_paginas_crescentes(paginas: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="ordem crescente"):
        BlocoRepetido(ocorrencias=(texto("<p>x</p>"), texto("<p>x</p>")), paginas=paginas)


# --- Direção de dependência entre as fases -----------------------------------


def test_importar_fases_1_e_2_nao_carrega_a_fase_3() -> None:
    """Fase anterior não pode depender da seguinte.

    Mesma guarda que a Fase 2 já tem em relação à Fase 1, um degrau acima:
    as Fases 1 e 2 são usadas pela Fase 3, nunca o contrário.

    Roda em subprocesso limpo porque, neste processo, os imports do topo
    deste arquivo já carregaram a Fase 3 — o teste não teria como falhar
    mesmo se a regressão existisse.
    """
    codigo = (
        "import sys; "
        "import pdf_extractor.fase1.orquestrador; "
        "import pdf_extractor.fase2.orquestrador; "
        "print(sorted(m for m in sys.modules if m.startswith('pdf_extractor.fase3')))"
    )

    resultado = subprocess.run(
        [sys.executable, "-c", codigo], capture_output=True, text=True, check=True
    )

    assert resultado.stdout.strip() == "[]", (
        "Importar as Fases 1 e 2 carregou módulo(s) da Fase 3: "
        f"{resultado.stdout.strip()} — fase anterior não pode depender da seguinte."
    )
