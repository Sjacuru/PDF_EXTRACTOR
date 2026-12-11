"""Testes do orquestrador da Fase 2 (item 7) — inclui o primeiro golden-file
real da Fase 2, mesmo padrão do golden-file da Fase 1 (`tests/fase1/test_orquestrador.py`):
comparado, não só gerado para inspeção; falha se a saída divergir do
arquivo aprovado, autogera na primeira execução para revisão humana.

OCR e VLM usam backends FALSOS, determinísticos — mesma filosofia já
adotada em `test_ocr.py`/`test_descricao.py`: um golden-file precisa ser
estável entre execuções, e um modelo de IA de verdade introduziria
exatamente o tipo de variação que golden-file nenhum tolera. A qualidade
do conteúdo de um modelo real já é validada separadamente em
`docs/validacao/*.md`, contra documentos reais — não é isto que este teste
prova. O que este teste prova é que a FIAÇÃO do orquestrador (classificação
→ tabela → OCR → reconciliação → descrição, com consolidação de imagem e
substituição de fragmentos) é estável e correta.

`FalsoRecognitionPredictor` devolve um único bloco cobrindo a página
inteira — suficiente para consolidar qualquer objeto `ABSORVIDO_OCR` real
da página num resultado determinístico, sem precisar prever de antemão
bboxes exatas de segmentação (que só um modelo real produziria). No
golden-file, o texto desse bloco é o que um OCR perfeito leria: o texto
nativo da própria página, mais a transcrição do que está desenhado nos
pixels da imagem com texto (`ocr_perfeito_por_pagina`). Desde a reabertura
do item 5, o bloco que cobre texto nativo não vira objeto — transfere o
rótulo ao nativo e só a *sobra* (o que o nativo não explica) vira conteúdo
de OCR; um texto falso sem relação com a página seria todo sobra e o
golden-file não exercitaria essa subtração.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from surya.detection import DetectionPredictor
from surya.inference.backends.spawn import SpawnError
from surya.inference.schema import BatchOutputItem
from surya.recognition.schema import BlockOCRResult, PageOCRResult
from surya.settings import settings

import pdf_extractor.fase2.descricao as descricao_module
import pdf_extractor.fase2.ocr as ocr_module
import surya.recognition as _surya_recognition_module
from pdf_extractor.fase1.orquestrador import mapear_geometria
from pdf_extractor.modelos import BoundingBox, ObjetoGeometrico, Origem, Proveniencia, TipoFalha, TipoObjeto
from pdf_extractor.fase2.classificacao import ObjetoRoteado, Roteamento
from pdf_extractor.fase2.orquestrador import (
    MENSAGEM_GRADE_NAO_RECONSTRUIVEL,
    classificar_e_extrair,
    reconstruir_ou_registrar_falha,
)
from tests.fase2.apoio import (  # noqa: F401 — isolar_ambiente_fase2 é fixture autouse
    FalsoBackendDescricao,
    FalsoRecognitionPredictor,
    isolar_ambiente_fase2,
    ocr_perfeito_por_pagina,
    renderizar_resumo_fase2_md,
)

CAMINHO_PDF_SINTETICO = (
    Path(__file__).resolve().parents[2] / "docs" / "Testes_PDF" / "sintetico_fase1.pdf"
)
CAMINHO_GOLDEN_SINTETICO = Path(__file__).resolve().parent / "golden" / "sintetico_fase2.md"


# --- fakes -------------------------------------------------------------------


class RecognitionPredictorQuebrado:
    """Simula servidor que nunca sobe: toda chamada levanta SpawnError."""

    def __call__(self, images, full_page=None):
        raise SpawnError("simulado: llama-server nao subiu")


class FalsoRecognitionPredictorVazio:
    """Devolve página sem bloco algum — usado em testes que não têm nenhum
    objeto `ABSORVIDO_OCR` de propósito: o bloco "página inteira" de
    `FalsoRecognitionPredictor` acionaria o fallback de fidelidade do item 5
    ("OCR achou texto que ninguém mapeou", `_consolidar_absorvidos`),
    criando um objeto fantasma que não tem relação com o que o teste quer
    isolar."""

    def __call__(self, images, full_page=None):
        return [PageOCRResult(blocks=[], image_bbox=[0, 0, 100, 100])]


class BackendDescricaoQuebrado:
    def generate(self, batch):
        raise SpawnError("simulado: llama-server nao subiu")


def objeto_imagem(bbox: BoundingBox, contem_texto: bool = False) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=bbox, tipo_preliminar=TipoObjeto.IMAGEM, origem=Origem.NATIVO, contem_texto=contem_texto
    )


def objeto_texto_visual(bbox: BoundingBox) -> ObjetoGeometrico:
    """TEXTO_CORRIDO sem conteúdo e origem visual -> classificar_pagina roteia
    a ABSORVIDO_OCR (ver `classificacao.py`)."""
    return ObjetoGeometrico(bbox=bbox, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.VISUAL)


# --- golden-file ---------------------------------------------------------------


def test_fase2_completa_do_sintetico_bate_com_golden_file(det_predictor: DetectionPredictor) -> None:
    paginas = mapear_geometria(CAMINHO_PDF_SINTETICO, det_predictor)

    recognition_predictor = FalsoRecognitionPredictor(ocr_perfeito_por_pagina(paginas, {0: "TEXTO DENTRO DA IMAGEM"}))
    backend = FalsoBackendDescricao("uma imagem qualquer, sem texto legível")

    paginas_finais, falhas = classificar_e_extrair(
        paginas, CAMINHO_PDF_SINTETICO, recognition_predictor, backend
    )

    saida_atual = renderizar_resumo_fase2_md("sintetico_fase1.pdf (Fase 2 completa)", paginas_finais)
    saida_atual += f"\n\nTotal de falhas: {len(falhas)}\n"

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
        "Saída da Fase 2 divergiu do golden-file aprovado. Se for uma melhoria "
        "legítima (não uma regressão), revise e sobrescreva "
        f"{CAMINHO_GOLDEN_SINTETICO} deliberadamente."
    )


# --- regra dos defaults ---------------------------------------------------------


def test_nenhum_objeto_termina_com_proveniencia_none(det_predictor: DetectionPredictor) -> None:
    paginas = mapear_geometria(CAMINHO_PDF_SINTETICO, det_predictor)

    paginas_finais, _ = classificar_e_extrair(
        paginas,
        CAMINHO_PDF_SINTETICO,
        FalsoRecognitionPredictor(),
        FalsoBackendDescricao(),
    )

    for objetos in paginas_finais:
        for objeto in objetos:
            assert objeto.proveniencia is not None, (
                f"objeto {objeto.tipo_preliminar} em {objeto.bbox} terminou sem proveniência"
            )


# --- degradação graciosa: servidor indisponível ---------------------------------


def test_ocr_indisponivel_marca_objetos_sem_derrubar_documento(tmp_path) -> None:
    import fitz

    caminho_pdf = tmp_path / "duas_paginas.pdf"
    documento = fitz.open()
    documento.new_page(width=200, height=200)
    documento.new_page(width=200, height=200)
    documento.save(caminho_pdf)
    documento.close()

    paginas = [
        [objeto_texto_visual(BoundingBox(10, 10, 100, 30))],
        [objeto_texto_visual(BoundingBox(10, 10, 100, 30))],
    ]

    paginas_finais, falhas = classificar_e_extrair(
        paginas, caminho_pdf, RecognitionPredictorQuebrado(), FalsoBackendDescricao()
    )

    assert len(paginas_finais) == 2
    for objetos in paginas_finais:
        [objeto] = objetos
        assert objeto.proveniencia is Proveniencia.OCR
        [falha] = objeto.falhas
        assert falha.tipo is TipoFalha.SERVIDOR_INDISPONIVEL
        assert falha.tentativas is None  # o servidor não subiu: nenhuma geração (frente E)
    assert sum(f.tipo is TipoFalha.SERVIDOR_INDISPONIVEL for f in falhas) == 2


def test_vlm_indisponivel_marca_objetos_sem_derrubar_documento(tmp_path) -> None:
    import fitz

    caminho_pdf = tmp_path / "duas_paginas.pdf"
    documento = fitz.open()
    documento.new_page(width=200, height=200)
    documento.new_page(width=200, height=200)
    documento.save(caminho_pdf)
    documento.close()

    paginas = [
        [objeto_imagem(BoundingBox(10, 10, 100, 100), contem_texto=False)],
        [objeto_imagem(BoundingBox(10, 10, 100, 100), contem_texto=False)],
    ]

    paginas_finais, falhas = classificar_e_extrair(
        paginas, caminho_pdf, FalsoRecognitionPredictorVazio(), BackendDescricaoQuebrado()
    )

    assert len(paginas_finais) == 2
    for objetos in paginas_finais:
        [objeto] = objetos
        assert objeto.proveniencia is Proveniencia.VLM
        [falha] = objeto.falhas
        assert falha.tipo is TipoFalha.SERVIDOR_INDISPONIVEL
        assert falha.tentativas is None  # o servidor não subiu: nenhuma geração (frente E)
    assert sum(f.tipo is TipoFalha.SERVIDOR_INDISPONIVEL for f in falhas) == 2


# --- um documento por processo (decisão do usuário, 2026-12-08) --------------------


class _OCRQueConta(FalsoRecognitionPredictorVazio):
    def __init__(self) -> None:
        self.chamadas = 0

    def __call__(self, images, full_page=None):
        self.chamadas += 1
        return super().__call__(images, full_page)


def _pdf_de_uma_pagina(caminho: Path) -> Path:
    import fitz

    documento = fitz.open()
    documento.new_page(width=200, height=200)
    documento.save(caminho)
    documento.close()
    return caminho


def test_segundo_documento_depois_da_descricao_e_recusado(tmp_path) -> None:
    """Achado da revisão do item 11 da Fase 3: a passada de descrição para o
    servidor de OCR e troca o ambiente para o VLM, e a configuração do OCR,
    idempotente, não a desfazia — o segundo documento do processo mandava o
    OCR ao servidor parado ou ao VLM. Agora o OCR do segundo recusa alto,
    antes de chamar o preditor."""
    caminho_pdf = _pdf_de_uma_pagina(tmp_path / "uma_pagina.pdf")
    ocr = _OCRQueConta()

    primeira, _ = classificar_e_extrair(
        [[objeto_imagem(BoundingBox(10, 10, 100, 100))]], caminho_pdf, ocr, FalsoBackendDescricao()
    )
    [descrita] = primeira[0]
    assert descrita.proveniencia is Proveniencia.VLM
    assert ocr.chamadas == 1

    with pytest.raises(RuntimeError, match="um documento por processo"):
        classificar_e_extrair([[objeto_imagem(BoundingBox(10, 10, 100, 100))]], caminho_pdf, ocr, FalsoBackendDescricao())
    assert ocr.chamadas == 1


def test_recusa_vem_antes_de_tocar_nos_objetos(tmp_path, monkeypatch) -> None:
    """A recusa vem no começo de `classificar_e_extrair`, antes de a
    classificação gravar a estrutura das tabelas nos objetos de entrada
    (achado da revisão das decisões de 2026-12-08: só vinha na passada de
    OCR)."""
    from pdf_extractor.fase2.descricao import MODEL_CHECKPOINT_DESCRICAO

    caminho_pdf = _pdf_de_uma_pagina(tmp_path / "uma_pagina.pdf")
    monkeypatch.setattr(settings, "SURYA_MODEL_CHECKPOINT", MODEL_CHECKPOINT_DESCRICAO)
    paginas = [[ObjetoGeometrico(bbox=BoundingBox(10, 10, 100, 100), tipo_preliminar=TipoObjeto.TABELA_NATIVA, origem=Origem.NATIVO)]]

    with pytest.raises(RuntimeError, match="um documento por processo"):
        classificar_e_extrair(paginas, caminho_pdf, _OCRQueConta(), FalsoBackendDescricao())

    [[tabela]] = paginas
    assert tabela.proveniencia is None
    assert tabela.falhas == []


def test_segundo_documento_sem_descricao_no_primeiro_roda(tmp_path) -> None:
    """Sem imagem a descrever, a passada de descrição não troca nada, e o
    segundo documento roda com o mesmo preditor de OCR: a guarda olha o
    estado que estraga o OCR, não a contagem de documentos."""
    caminho_pdf = _pdf_de_uma_pagina(tmp_path / "uma_pagina.pdf")
    ocr = _OCRQueConta()

    for _ in range(2):
        classificar_e_extrair(
            [[objeto_texto_visual(BoundingBox(10, 10, 100, 30))]], caminho_pdf, ocr, FalsoBackendDescricao()
        )

    assert ocr.chamadas == 2


# --- grade não reconstruível (frente C da reabertura, 2026-11-30) ------------------


def _grade_2x2() -> tuple[BoundingBox, ...]:
    """Três traços horizontais e três verticais de 100 pt: grade 2x2."""
    horizontais = tuple(BoundingBox(0, y, 100, y) for y in (0, 50, 100))
    verticais = tuple(BoundingBox(x, 0, x, 100) for x in (0, 50, 100))
    return horizontais + verticais


def test_reconstruir_ou_registrar_falha_com_grade_grava_a_estrutura() -> None:
    """A bbox do objeto, maior que a grade à direita, vira região órfã: a
    função passa a bbox ao parser (mutante que a omitia sobrevivia à suíte;
    revisão da frente C)."""
    objeto = ObjetoGeometrico(bbox=BoundingBox(0, 0, 120, 100), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)
    roteado = ObjetoRoteado(objeto, Roteamento.PARSER_TABELA, _grade_2x2())

    assert reconstruir_ou_registrar_falha(roteado, 3) is None
    assert (objeto.estrutura_tabela.n_linhas, objeto.estrutura_tabela.n_colunas) == (2, 2)
    assert objeto.estrutura_tabela.orfaos == (BoundingBox(100, 0, 120, 100),)
    assert objeto.falhas == []
    assert objeto.proveniencia is None  # a reconciliação decide, depois de preencher as células


def test_reconstruir_ou_registrar_falha_sem_grade_registra_erro_da_ferramenta() -> None:
    objeto = ObjetoGeometrico(bbox=BoundingBox(10, 20, 110, 220), tipo_preliminar=TipoObjeto.TABELA_NATIVA, origem=Origem.NATIVO)
    roteado = ObjetoRoteado(objeto, Roteamento.PARSER_TABELA, ())

    falha = reconstruir_ou_registrar_falha(roteado, 3)

    assert objeto.estrutura_tabela is None
    assert objeto.falhas == [falha]
    assert objeto.proveniencia is Proveniencia.PARSER_TABELA
    assert falha.tipo is TipoFalha.ERRO_FERRAMENTA
    assert falha.tentativas == 1  # geometria determinística, uma execução
    assert falha.pagina == 3
    assert falha.bbox == objeto.bbox
    assert falha.mensagem == MENSAGEM_GRADE_NAO_RECONSTRUIVEL == "grade de tabela não reconstruível a partir dos traços vetoriais"


def test_reconstruir_ou_registrar_falha_recusa_objeto_que_nao_e_tabela() -> None:
    objeto = ObjetoGeometrico(bbox=BoundingBox(0, 0, 10, 10), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO)
    with pytest.raises(ValueError, match="não roteado a tabela"):
        reconstruir_ou_registrar_falha(ObjetoRoteado(objeto, Roteamento.NENHUMA), 0)


def test_grade_nao_reconstruivel_chega_com_falha_no_objeto_e_no_documento(tmp_path) -> None:
    """A rota pela qual o caso é alcançável hoje: `TABELA_NATIVA`, que a
    classificação manda ao parser sem checar grade, numa página sem traço
    nenhum. Antes da frente C, o objeto saía sem estrutura, sem conteúdo e
    sem falha — e sumia do Markdown da Fase 3 sem aviso."""
    import fitz

    caminho_pdf = tmp_path / "duas_paginas.pdf"
    documento = fitz.open()
    documento.new_page(width=200, height=200)
    documento.new_page(width=200, height=200)
    documento.save(caminho_pdf)
    documento.close()
    tabela = ObjetoGeometrico(bbox=BoundingBox(10, 10, 150, 150), tipo_preliminar=TipoObjeto.TABELA_NATIVA, origem=Origem.NATIVO)

    # Na segunda página: a falha grava o índice da página (mutante que
    # gravava 0 sobrevivia; revisão da frente C).
    paginas_finais, falhas = classificar_e_extrair(
        [[], [tabela]], caminho_pdf, FalsoRecognitionPredictorVazio(), FalsoBackendDescricao()
    )

    [[], [final]] = paginas_finais
    assert final is tabela
    assert final.estrutura_tabela is None
    assert final.proveniencia is Proveniencia.PARSER_TABELA
    [falha] = final.falhas
    assert falha.tipo is TipoFalha.ERRO_FERRAMENTA
    assert falha.mensagem == MENSAGEM_GRADE_NAO_RECONSTRUIVEL
    assert falha.pagina == 1
    assert [id(f) for f in falhas] == [id(falha)]

