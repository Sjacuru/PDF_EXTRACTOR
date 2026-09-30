"""Testes do orquestrador da Fase 1 (item 8) — inclui o primeiro
golden-file real do projeto (decisão do grill-me de arquitetura geral:
golden-files editáveis e versionados como espinha dorsal da validação de
fidelidade).

Diferente de tests/fase1/saida_exemplo_*.md (que sempre se regeneram,
só para inspeção visual), o golden-file aqui É comparado: o teste falha
se a saída divergir do arquivo aprovado, e só é atualizado quando um
humano revisa e reaprova deliberadamente a mudança.

Risco conhecido: a saída inclui resultado do Surya (item 6), um modelo de
IA. Coordenadas são arredondadas para ponto inteiro na renderização para
reduzir ruído numérico entre execuções, mas divergência entre hardwares
diferentes (CPU aqui vs. GPU na máquina canônica, ADR-0002) não está
totalmente descartada — se acontecer, é motivo para revisar o golden-file
de novo, não necessariamente um bug.
"""

from pathlib import Path

import pytest
from surya.detection import DetectionPredictor

from pdf_extractor.fase1.orquestrador import mapear_geometria
from tests.fase1.apoio import renderizar_resumo_md

CAMINHO_PDF_SINTETICO = (
    Path(__file__).resolve().parents[2] / "docs" / "Testes_PDF" / "sintetico_fase1.pdf"
)
CAMINHO_GOLDEN_SINTETICO = Path(__file__).resolve().parent / "golden" / "sintetico_fase1.md"

CAMINHO_PDF_CINCO_PAGINAS = (
    Path(__file__).resolve().parents[2] / "docs" / "Testes_PDF" / "Cinco_Pag_teste_inicial..pdf"
)


def test_fusao_completa_do_sintetico_bate_com_golden_file(
    det_predictor: DetectionPredictor,
) -> None:
    paginas = mapear_geometria(CAMINHO_PDF_SINTETICO, det_predictor)
    saida_atual = renderizar_resumo_md("sintetico_fase1.pdf (Fase 1 completa)", paginas)

    if not CAMINHO_GOLDEN_SINTETICO.exists():
        CAMINHO_GOLDEN_SINTETICO.parent.mkdir(parents=True, exist_ok=True)
        CAMINHO_GOLDEN_SINTETICO.write_text(saida_atual, encoding="utf-8")
        pytest.fail(
            f"Golden-file não existia — criado agora em {CAMINHO_GOLDEN_SINTETICO}. "
            "Revise o conteúdo manualmente e rode os testes de novo para validar "
            "que a saída é estável."
        )

    esperado = CAMINHO_GOLDEN_SINTETICO.read_text(encoding="utf-8")
    assert saida_atual == esperado, (
        "Saída da Fase 1 divergiu do golden-file aprovado. Se for uma melhoria "
        "legítima (não uma regressão), revise e sobrescreva "
        f"{CAMINHO_GOLDEN_SINTETICO} deliberadamente."
    )


def test_mapear_geometria_processa_todas_as_paginas(det_predictor: DetectionPredictor) -> None:
    paginas = mapear_geometria(CAMINHO_PDF_SINTETICO, det_predictor)

    assert len(paginas) == 2
    assert all(len(objetos) > 0 for objetos in paginas)


def test_gera_resumo_da_fase1_completa_no_cinco_paginas_para_inspecao(
    det_predictor: DetectionPredictor,
) -> None:
    """PDF real de 5 páginas, sem texto nativo (só imagens fatiadas) — não
    tem gabarito conhecido como o sintético, então não é golden-file
    ainda. Roda o pipeline completo (nativo + Surya + fusão) e salva o
    resultado para revisão humana, no mesmo formato do golden-file."""
    paginas = mapear_geometria(CAMINHO_PDF_CINCO_PAGINAS, det_predictor)

    resumo = renderizar_resumo_md(
        "Cinco_Pag_teste_inicial..pdf (Fase 1 completa: nativo + Surya + fusão)", paginas
    )

    caminho_saida = Path(__file__).resolve().parent / "saida_exemplo_cinco_paginas_fase1_completa.md"
    caminho_saida.write_text(resumo, encoding="utf-8")

    assert caminho_saida.exists()
    assert len(paginas) == 5
