"""Testes do adaptador de OCR da Fase 2 (item 4).

Nenhum destes testes sobe um servidor real nem carrega o modelo GGUF (~1,2
GB) — isso já é coberto por `scripts/validar_ocr_local.py`, que é o
instrumento de medição para o gate do Ramo 3, não parte da suíte automática.
Aqui o `RecognitionPredictor` é substituído por um objeto falso que devolve
um `PageOCRResult` construído à mão, e o que se testa é só a tradução:
conversão pixel→ponto, distinção loop/erro/conteúdo válido, e a configuração
do ambiente do Surya (que mexe em estado global do pacote — daí o fixture de
isolamento abaixo).
"""

from __future__ import annotations

import json
import os
import socket

import pytest
import surya.recognition as _surya_recognition_module
from PIL import Image
from surya.recognition.schema import BlockOCRResult, PageOCRResult
from surya.settings import settings

import pdf_extractor.fase2.descricao as descricao_module
import pdf_extractor.fase2.ocr as ocr_module
from pdf_extractor.fase2.cliente_surya import geracoes_por_pedido
from pdf_extractor.modelos import BoundingBox, FalhaRegistrada, TipoFalha
from pdf_extractor.fase2.ocr import (
    RODADAS_DE_REGENERACAO,
    BlocoOCR,
    ResultadoOCRPagina,
    _capar_rodadas_de_regeneracao,
    _pixels_para_pontos,
    configurar_ambiente_ocr,
    ocr_pagina,
)

TEXTO_EM_LOOP = "17" * 500  # mesmo padrão observado na validação empírica


class FalsoRecognitionPredictor:
    """Substitui `RecognitionPredictor` nos testes: devolve um resultado
    pré-fabricado em vez de chamar um servidor de verdade."""

    def __init__(self, resultado: PageOCRResult) -> None:
        self._resultado = resultado
        self.chamadas: list[tuple] = []

    def __call__(self, images, full_page=None):
        self.chamadas.append((images, full_page))
        return [self._resultado]


def bloco(
    bbox_pixels: list[float],
    label: str = "Text",
    html: str = "<p>ola</p>",
    skipped: bool = False,
    error: bool = False,
    reading_order: int = 0,
) -> BlockOCRResult:
    return BlockOCRResult(
        polygon=bbox_pixels,
        label=label,
        reading_order=reading_order,
        html=html,
        skipped=skipped,
        error=error,
    )


@pytest.fixture(autouse=True)
def isolar_ambiente_surya(tmp_path, monkeypatch):
    """Salva e restaura tudo que `configurar_ambiente_ocr` mexe: é estado
    global do pacote (singleton `settings` + constante de módulo
    `_REGEN_ROUNDS`), então um teste que o altera vazaria para os seguintes
    sem isto — inclusive para testes de outros arquivos na mesma sessão.

    Também desvia a sentinela do llama.cpp para um arquivo temporário: a
    configuração do OCR para o servidor de pé com outro modelo
    (`descricao.parar_servidor_llamacpp_de_outro_modelo`, 2026-12-10), e sem
    o desvio um teste leria a sentinela de verdade desta máquina."""
    monkeypatch.setattr(descricao_module, "_SENTINELA_LLAMACPP", tmp_path / "llamacpp_server.json")
    campos = [
        "LLAMA_CPP_NGL",
        "LLAMA_CPP_NO_MMPROJ_OFFLOAD",
        "LLAMA_CPP_EXTRA_ARGS",
        "SURYA_INFERENCE_PARALLEL",
        "SURYA_INFERENCE_BACKEND",
        "SURYA_INFERENCE_KEEP_ALIVE",
        "SURYA_FULLPAGE_REGEN",
    ]
    valores_originais = {campo: getattr(settings, campo) for campo in campos}
    rodadas_originais = _surya_recognition_module._REGEN_ROUNDS
    ambiente_configurado_original = ocr_module._ambiente_configurado
    ngl_env_original = os.environ.get("PDF_EXTRACTOR_LLAMA_NGL")

    ocr_module._ambiente_configurado = False
    os.environ.pop("PDF_EXTRACTOR_LLAMA_NGL", None)

    yield

    for campo, valor in valores_originais.items():
        setattr(settings, campo, valor)
    _surya_recognition_module._REGEN_ROUNDS = rodadas_originais
    ocr_module._ambiente_configurado = ambiente_configurado_original
    if ngl_env_original is None:
        os.environ.pop("PDF_EXTRACTOR_LLAMA_NGL", None)
    else:
        os.environ["PDF_EXTRACTOR_LLAMA_NGL"] = ngl_env_original


# --- _pixels_para_pontos ----------------------------------------------------


def test_conversao_pixel_para_ponto_usa_fator_72_sobre_dpi() -> None:
    resultado = _pixels_para_pontos([300.0, 600.0, 900.0, 1200.0], dpi=300)

    assert resultado == BoundingBox(72.0, 144.0, 216.0, 288.0)


def test_conversao_respeita_dpi_diferente() -> None:
    resultado = _pixels_para_pontos([150.0, 150.0, 300.0, 300.0], dpi=150)

    assert resultado == BoundingBox(72.0, 72.0, 144.0, 144.0)


# --- _capar_rodadas_de_regeneracao ------------------------------------------


def test_capar_rodadas_produz_lista_do_tamanho_pedido() -> None:
    _capar_rodadas_de_regeneracao(3)

    assert len(_surya_recognition_module._REGEN_ROUNDS) == 3
    assert _surya_recognition_module._REGEN_ROUNDS[0] == (0.0, None)


def test_capar_em_uma_rodada_e_so_a_gulosa() -> None:
    _capar_rodadas_de_regeneracao(1)

    assert _surya_recognition_module._REGEN_ROUNDS == [(0.0, None)]


def test_capar_rodadas_rejeita_valor_menor_que_um() -> None:
    with pytest.raises(ValueError, match=">= 1"):
        _capar_rodadas_de_regeneracao(0)


def test_capar_rodadas_verifica_dependencia_no_bytecode_do_metodo() -> None:
    """Garante que a checagem é contra o método consumidor, não contra o
    resultado da própria atribuição (que nunca falharia sozinha)."""
    metodo = _surya_recognition_module.RecognitionPredictor._full_page_ocr
    assert "_REGEN_ROUNDS" in metodo.__code__.co_names, (
        "Se este teste falhar, o surya-ocr instalado mudou de versão e o "
        "patch de rodadas de regeneração pode ter parado de funcionar — "
        "revise fase2/ocr.py."
    )


# --- configurar_ambiente_ocr -------------------------------------------------


def test_configura_ngl_com_default_seguro_sem_variavel_de_ambiente() -> None:
    configurar_ambiente_ocr()

    assert settings.LLAMA_CPP_NGL == 0


def test_configura_ngl_respeita_variavel_propria_do_projeto() -> None:
    os.environ["PDF_EXTRACTOR_LLAMA_NGL"] = "99"

    configurar_ambiente_ocr()

    assert settings.LLAMA_CPP_NGL == 99


def test_nao_sobrescreve_parallel_ja_configurado_explicitamente() -> None:
    """Simula alguém (ex.: a máquina canônica) já tendo configurado
    paralelismo maior antes de chamar o adaptador."""
    settings.SURYA_INFERENCE_PARALLEL = 4

    configurar_ambiente_ocr()

    assert settings.SURYA_INFERENCE_PARALLEL == 4


def test_usa_parallel_1_quando_nao_configurado() -> None:
    settings.SURYA_INFERENCE_PARALLEL = None

    configurar_ambiente_ocr()

    assert settings.SURYA_INFERENCE_PARALLEL == 1


def test_extra_args_ganha_image_min_tokens_sem_apagar_o_que_ja_existia() -> None:
    settings.LLAMA_CPP_EXTRA_ARGS = "--outro-flag valor"

    configurar_ambiente_ocr()

    assert "--outro-flag valor" in settings.LLAMA_CPP_EXTRA_ARGS
    assert "--image-min-tokens 1024" in settings.LLAMA_CPP_EXTRA_ARGS


def test_extra_args_nao_duplica_image_min_tokens_se_ja_presente() -> None:
    settings.LLAMA_CPP_EXTRA_ARGS = "--image-min-tokens 1024"

    configurar_ambiente_ocr()

    assert settings.LLAMA_CPP_EXTRA_ARGS.count("--image-min-tokens") == 1


def test_liga_fullpage_regen_e_capa_rodadas() -> None:
    configurar_ambiente_ocr()

    assert settings.SURYA_FULLPAGE_REGEN is True
    assert len(_surya_recognition_module._REGEN_ROUNDS) == RODADAS_DE_REGENERACAO


def test_idempotente_segunda_chamada_nao_refaz_trabalho() -> None:
    configurar_ambiente_ocr()
    settings.SURYA_INFERENCE_PARALLEL = 7  # simula algo mudando o valor depois

    configurar_ambiente_ocr()  # guard deve pular tudo, inclusive o "if None"

    assert settings.SURYA_INFERENCE_PARALLEL == 7


# --- ocr_pagina: tradução de resultado --------------------------------------


def test_bloco_normal_vira_blocoocr_com_conteudo() -> None:
    resultado = PageOCRResult(
        blocks=[bloco([100, 200, 500, 300], html="<p>texto lido</p>")],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    [b] = saida.blocos
    assert b.conteudo == "<p>texto lido</p>"
    assert b.rotulo == "Text"
    assert b.skipped is False
    assert saida.falhas == ()


def test_chama_predictor_em_modo_pagina_inteira() -> None:
    resultado = PageOCRResult(blocks=[], image_bbox=[0, 0, 10, 10])
    predictor = FalsoRecognitionPredictor(resultado)

    ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    [(_, full_page)] = predictor.chamadas
    assert full_page is True


def test_bloco_pulado_fica_sem_conteudo_mas_sem_falha() -> None:
    """Picture (roteado para o VLM de descrição no item 6) não é falha."""
    resultado = PageOCRResult(
        blocks=[bloco([0, 0, 100, 100], label="Picture", html="", skipped=True)],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    [b] = saida.blocos
    assert b.conteudo is None
    assert b.skipped is True
    assert saida.falhas == ()


def test_bloco_com_erro_vira_falha_erro_ferramenta() -> None:
    resultado = PageOCRResult(
        blocks=[bloco([10, 20, 110, 220], html="", error=True)],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=7, recognition_predictor=predictor)

    assert saida.blocos[0].conteudo is None
    [falha] = saida.falhas
    assert saida.blocos[0].falha is falha  # a reconciliação a passa aos objetos sob o bloco (frente A4)
    assert falha.tipo is TipoFalha.ERRO_FERRAMENTA
    assert falha.pagina == 7
    # Erro só nasce no modo bloco, no teto das repetições do cliente: as 4
    # gerações do pedido do bloco, não as rodadas de página (frente E).
    assert falha.tentativas == geracoes_por_pedido() == 4


def test_bloco_em_loop_vira_falha_loop_e_conteudo_nao_e_propagado() -> None:
    resultado = PageOCRResult(
        blocks=[bloco([10, 20, 110, 220], html=TEXTO_EM_LOOP)],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=3, recognition_predictor=predictor)

    assert saida.blocos[0].conteudo is None, "lixo em loop não pode virar conteúdo válido"
    [falha] = saida.falhas
    assert saida.blocos[0].falha is falha
    assert falha.tipo is TipoFalha.LOOP
    assert falha.pagina == 3
    # Pode vir do resultado de página inteira, cujas gerações não são
    # observáveis; a mensagem não afirma regeneração nem fallback (frente E).
    assert falha.tentativas is None
    assert falha.mensagem == "HTML do bloco 'Text' em loop de repetição"


# --- detector de loop sobre o texto sem tags (frente A4 da reabertura) -----------


def _tabela_com_linhas(linhas: list[list[str]]) -> str:
    """Tabela como o OCR real a escreve: uma tag por linha (HTML real do
    cronograma da p.47 do manual, `docs/validacao/ocr_real/manual.json`)."""
    corpo = "".join("<tr>\n" + "".join(f"<td>{c}</td>\n" for c in linha) + "</tr>\n" for linha in linhas)
    return f"<table border=\"1\">\n<tbody>\n{corpo}</tbody>\n</table>"


@pytest.mark.parametrize(
    "html",
    [
        pytest.param("<p>" + "17" * 300 + "</p>", id="loop-fechado-por-tag"),
        pytest.param("<ul>\n" + "<li>Fiscal do contrato</li>\n" * 40 + "</ul>", id="item-de-lista-repetido"),
        pytest.param(_tabela_com_linhas([["a", "b"]] + [["1", "2"]] * 30), id="linha-de-tabela-repetida"),
    ],
)
def test_loop_fechado_por_tag_vira_loop_pelo_texto_sem_tags(html: str) -> None:
    """O fim do HTML é a tag de fechamento, e o detector do Surya só olha o
    fim: até a frente A4 esses blocos passavam como texto de OCR válido."""
    predictor = FalsoRecognitionPredictor(
        PageOCRResult(blocks=[bloco([10, 20, 110, 220], html=html)], image_bbox=[0, 0, 2550, 3300])
    )

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=2, recognition_predictor=predictor)

    assert saida.blocos[0].conteudo is None
    [falha] = saida.falhas
    assert saida.blocos[0].falha is falha
    assert falha.tipo is TipoFalha.LOOP
    assert falha.tentativas is None
    assert falha.mensagem == "texto do bloco 'Text', sem as tags, em loop de repetição"


def test_tags_vazias_repetidas_so_o_html_pega() -> None:
    """Sem as tags não sobra nada; por isso o detector sobre o HTML continua."""
    predictor = FalsoRecognitionPredictor(
        PageOCRResult(
            blocks=[bloco([10, 20, 110, 220], label="Table", html="<table><tr>" + "<td></td>" * 60)],
            image_bbox=[0, 0, 2550, 3300],
        )
    )

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=2, recognition_predictor=predictor)

    [falha] = saida.falhas
    assert falha.mensagem == "HTML do bloco 'Table' em loop de repetição"


@pytest.mark.parametrize(
    "html",
    [
        pytest.param("<p>Assinatura: " + "_" * 20 + "</p>", id="linha-de-assinatura"),
        pytest.param("<p>1. APRESENTAÇÃO " + "." * 60 + "</p>", id="pontilhado-no-fim"),
        pytest.param("<p>1. APRESENTAÇÃO " + "." * 60 + " 4</p>", id="pontilhado-e-numero"),
        pytest.param(
            _tabela_com_linhas([["(Nome do responsável)", f"{n}.(descrever tarefas)"] + ["X"] * 12 for n in range(1, 11)]),
            id="cronograma-com-X-nos-doze-meses",
        ),
        pytest.param(_tabela_com_linhas([["Mês"] + ["X"] * 16]), id="dezesseis-X-numa-linha"),
        # As entidades são resolvidas antes do teste: `&nbsp;` é espaço e sai
        # na junção; sem resolver, vinte "&nbsp;" no fim seriam loop
        # (mutante sobrevivente da revisão da frente A4).
        pytest.param("<p>Assinatura do fiscal" + "&nbsp;" * 20 + "</p>", id="espacos-por-entidade"),
    ],
)
def test_conteudo_com_repeticao_no_fim_nao_e_loop(html: str) -> None:
    """Falsos positivos medidos com a variante literal (texto sem tags) e
    eliminados pela junção sem espaço e pela guarda do fim (decisão do
    usuário, 2026-11-16; `docs/validacao/fase2-reabertura-A4-propagacao.md`):
    o conteúdo segue, sem falha."""
    predictor = FalsoRecognitionPredictor(
        PageOCRResult(blocks=[bloco([10, 20, 110, 220], html=html)], image_bbox=[0, 0, 2550, 3300])
    )

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=2, recognition_predictor=predictor)

    assert saida.blocos[0].conteudo == html
    assert saida.falhas == ()


@pytest.mark.parametrize(
    "html",
    [
        pytest.param(_tabela_com_linhas([["Mês"] + ["X"] * 24]), id="vinte-e-quatro-X-numa-linha"),
        pytest.param(
            _tabela_com_linhas([["(Nome do responsável)", "(descrever tarefas)"] + [""] * 12] * 10),
            id="linhas-iguais-no-fim",
        ),
        pytest.param(_tabela_com_linhas([["Total"] + ["0,00"] * 8]), id="total-e-oito-zeros"),
    ],
)
def test_falsos_positivos_declarados_do_detector(html: str) -> None:
    """Limitação declarada, não comportamento desejado: dezessete ou mais
    letras ou dígitos iguais no fim do bloco, e linhas idênticas no fim de
    uma tabela, que só pela repetição não se distinguem de uma linha em
    loop. Nenhum caso no corpus real (715 blocos, 2026-11-16)."""
    predictor = FalsoRecognitionPredictor(
        PageOCRResult(blocks=[bloco([10, 20, 110, 220], html=html)], image_bbox=[0, 0, 2550, 3300])
    )

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=2, recognition_predictor=predictor)

    [falha] = saida.falhas
    assert falha.tipo is TipoFalha.LOOP


# --- página sem bloco (frente A4 da reabertura) --------------------------------


def _pagina_com_conteudo() -> Image.Image:
    """Página branca com um retângulo preto: não está em branco pelo
    critério do Surya (`is_blank_region`)."""
    imagem = Image.new("RGB", (100, 100), "white")
    imagem.paste((0, 0, 0), (10, 10, 40, 40))
    return imagem


def test_pagina_sem_bloco_que_nao_esta_em_branco_vira_falha_da_pagina() -> None:
    """O que o Surya devolve com o servidor em erro persistente: zero blocos
    e nenhum erro (achado da revisão da frente D)."""
    predictor = FalsoRecognitionPredictor(PageOCRResult(blocks=[], image_bbox=[0, 0, 100, 100]))

    saida = ocr_pagina(_pagina_com_conteudo(), numero_pagina=5, recognition_predictor=predictor, dpi=72)

    assert saida.blocos == ()
    falha = saida.falha_da_pagina
    assert saida.falhas == (falha,)
    assert falha.tipo is TipoFalha.ERRO_FERRAMENTA
    assert falha.tentativas is None
    assert falha.pagina == 5
    assert falha.bbox == BoundingBox(0, 0, 100, 100)
    assert falha.mensagem == "o OCR devolveu a página sem nenhum bloco, e ela não está em branco"


@pytest.mark.parametrize("cor", ["white", "black"], ids=["branca", "cor-uniforme"])
def test_pagina_em_branco_sem_bloco_nao_e_falha(cor: str) -> None:
    predictor = FalsoRecognitionPredictor(PageOCRResult(blocks=[], image_bbox=[0, 0, 100, 100]))

    saida = ocr_pagina(Image.new("RGB", (100, 100), cor), numero_pagina=5, recognition_predictor=predictor, dpi=72)

    assert saida.falha_da_pagina is None
    assert saida.falhas == ()


def test_pagina_com_bloco_nao_tem_falha_de_pagina() -> None:
    predictor = FalsoRecognitionPredictor(
        PageOCRResult(blocks=[bloco([10, 10, 40, 40])], image_bbox=[0, 0, 100, 100])
    )

    saida = ocr_pagina(_pagina_com_conteudo(), numero_pagina=5, recognition_predictor=predictor, dpi=72)

    assert saida.falha_da_pagina is None


@pytest.mark.parametrize(
    ("conteudo", "skipped"), [("<p>a</p>", False), (None, True)], ids=["com-conteudo", "pulado"]
)
def test_bloco_com_falha_nao_tem_conteudo_nem_e_pulado(conteudo, skipped) -> None:
    """Com conteúdo, a reconciliação usaria o bloco na primeira passada e a
    falha iria só para a lista (achado da revisão da frente A4)."""
    falha = FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 4, 0, BoundingBox(0, 0, 1, 1), "erro")
    with pytest.raises(ValueError, match="bloco com falha não tem conteúdo nem é pulado"):
        BlocoOCR(BoundingBox(0, 0, 1, 1), "Text", conteudo, skipped, falha=falha)


def test_falha_de_pagina_so_existe_em_pagina_sem_bloco() -> None:
    falha = FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, None, 0, BoundingBox(0, 0, 1, 1), "página")
    with pytest.raises(ValueError, match="falha de página só existe em página sem bloco"):
        ResultadoOCRPagina(
            blocos=(BlocoOCR(BoundingBox(0, 0, 1, 1), "Text", "<p>a</p>", False),), falha_da_pagina=falha
        )


def test_falhas_da_pagina_sao_as_dos_blocos_e_a_da_pagina() -> None:
    erro = FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, 4, 0, BoundingBox(0, 0, 1, 1), "erro")
    loop = FalhaRegistrada(TipoFalha.LOOP, None, 0, BoundingBox(2, 2, 3, 3), "loop")
    blocos = (
        BlocoOCR(BoundingBox(0, 0, 1, 1), "Text", None, False, falha=erro),
        BlocoOCR(BoundingBox(1, 1, 2, 2), "Text", "<p>a</p>", False),
        BlocoOCR(BoundingBox(2, 2, 3, 3), "Text", None, False, falha=loop),
    )

    assert ResultadoOCRPagina(blocos=blocos).falhas == (erro, loop)
    pagina = FalhaRegistrada(TipoFalha.ERRO_FERRAMENTA, None, 0, BoundingBox(0, 0, 9, 9), "página")
    assert ResultadoOCRPagina(blocos=(), falha_da_pagina=pagina).falhas == (pagina,)


def test_configurar_ambiente_verifica_o_cliente_do_surya(monkeypatch) -> None:
    """A contagem de tentativas depende do cliente do Surya; uma versão que
    mudou é recusada na configuração, antes de qualquer efeito — nem o
    `settings` nem `_REGEN_ROUNDS` mudam."""

    def cliente_mudou() -> None:
        raise RuntimeError("cliente do Surya mudou")

    rodadas_antes = _surya_recognition_module._REGEN_ROUNDS
    regen_antes = settings.SURYA_FULLPAGE_REGEN
    monkeypatch.setattr(ocr_module, "verificar_cliente_surya", cliente_mudou)
    with pytest.raises(RuntimeError, match="cliente do Surya mudou"):
        configurar_ambiente_ocr()
    assert ocr_module._ambiente_configurado is False
    assert _surya_recognition_module._REGEN_ROUNDS is rodadas_antes
    assert settings.SURYA_FULLPAGE_REGEN == regen_antes


def test_bbox_do_bloco_e_convertida_para_pontos() -> None:
    resultado = PageOCRResult(
        blocks=[bloco([300, 600, 900, 1200])], image_bbox=[0, 0, 2550, 3300]
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(
        Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor, dpi=300
    )

    assert saida.blocos[0].bbox == BoundingBox(72.0, 144.0, 216.0, 288.0)


def test_multiplos_blocos_mantem_ordem_de_leitura() -> None:
    resultado = PageOCRResult(
        blocks=[
            bloco([0, 0, 100, 20], html="<p>um</p>", reading_order=0),
            bloco([0, 20, 100, 40], html="<p>dois</p>", reading_order=1),
        ],
        image_bbox=[0, 0, 2550, 3300],
    )
    predictor = FalsoRecognitionPredictor(resultado)

    saida = ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    assert [b.conteudo for b in saida.blocos] == ["<p>um</p>", "<p>dois</p>"]


def test_ocr_pagina_configura_o_ambiente_automaticamente() -> None:
    """Não deveria ser preciso chamar configurar_ambiente_ocr() à parte."""
    assert ocr_module._ambiente_configurado is False
    resultado = PageOCRResult(blocks=[], image_bbox=[0, 0, 10, 10])
    predictor = FalsoRecognitionPredictor(resultado)

    ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=1, recognition_predictor=predictor)

    assert ocr_module._ambiente_configurado is True


@pytest.mark.parametrize("ja_configurado", [False, True])
def test_ocr_recusa_rodar_com_o_ambiente_da_descricao(monkeypatch, ja_configurado: bool) -> None:
    """Depois da passada de descrição, o `settings` aponta para o modelo do
    VLM (`configurar_ambiente_descricao`): o OCR recusa antes de chamar o
    preditor e antes de qualquer efeito, também com o ambiente de OCR já
    configurado, porque `ocr_pagina` reconfigura por página (decisão do
    usuário, 2026-12-08, achado da revisão do item 11 da Fase 3)."""
    from pdf_extractor.fase2.descricao import MODEL_CHECKPOINT_DESCRICAO

    monkeypatch.setattr(settings, "SURYA_MODEL_CHECKPOINT", MODEL_CHECKPOINT_DESCRICAO)
    ocr_module._ambiente_configurado = ja_configurado
    # Retrato de tudo que `configurar_ambiente_ocr` toca: uma guarda posta
    # depois de algum efeito, só no caminho não configurado, sobrevivia a
    # um teste que olhava dois campos (revisão das decisões de 2026-12-08).
    campos = [
        "LLAMA_CPP_NGL",
        "LLAMA_CPP_NO_MMPROJ_OFFLOAD",
        "LLAMA_CPP_EXTRA_ARGS",
        "SURYA_INFERENCE_PARALLEL",
        "SURYA_INFERENCE_BACKEND",
        "SURYA_INFERENCE_KEEP_ALIVE",
        "SURYA_FULLPAGE_REGEN",
    ]
    antes = {campo: getattr(settings, campo) for campo in campos}
    rodadas_antes = _surya_recognition_module._REGEN_ROUNDS
    predictor = FalsoRecognitionPredictor(PageOCRResult(blocks=[], image_bbox=[0, 0, 10, 10]))

    with pytest.raises(RuntimeError, match="um documento por processo"):
        ocr_pagina(Image.new("RGB", (10, 10)), numero_pagina=0, recognition_predictor=predictor)

    assert predictor.chamadas == []
    assert ocr_module._ambiente_configurado is ja_configurado
    assert {campo: getattr(settings, campo) for campo in campos} == antes
    assert _surya_recognition_module._REGEN_ROUNDS is rodadas_antes


def _registrar_paradas(monkeypatch, servidor: socket.socket | None = None) -> list[int]:
    """Troca `os.kill` por um registro: nenhum processo de verdade morre. Se
    `servidor` vem, o "kill" o fecha, como o processo morto liberaria a porta."""
    mortos: list[int] = []

    def matar(pid: int, sinal: int) -> None:
        mortos.append(pid)
        if servidor is not None:
            servidor.close()

    monkeypatch.setattr(descricao_module.os, "kill", matar)
    return mortos


def _sentinela(conteudo: str) -> None:
    descricao_module._SENTINELA_LLAMACPP.write_text(conteudo)


@pytest.fixture
def servidor_de_pe():
    """Uma porta local que aceita conexão, no papel do servidor de pé."""
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.bind(("127.0.0.1", 0))
    servidor.listen()
    yield servidor
    servidor.close()


def _porta_livre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_configuracao_para_o_servidor_de_outro_modelo(monkeypatch, servidor_de_pe) -> None:
    """O processo novo depois de um documento com imagem descrita: o
    servidor do VLM, de pé pelo `KEEP_ALIVE`, é parado, e a sentinela some,
    para o Surya subir o de OCR em vez de recusar anexar (decisão do
    usuário, 2026-12-10)."""
    from pdf_extractor.fase2.descricao import MODEL_CHECKPOINT_DESCRICAO

    mortos = _registrar_paradas(monkeypatch, servidor_de_pe)
    porta = servidor_de_pe.getsockname()[1]
    _sentinela(json.dumps({"pid": 4242, "port": porta, "model": MODEL_CHECKPOINT_DESCRICAO}))

    configurar_ambiente_ocr()

    assert mortos == [4242]
    assert not descricao_module._SENTINELA_LLAMACPP.exists()


def test_sentinela_de_servidor_que_ja_nao_existe_e_apagada_sem_matar(monkeypatch) -> None:
    """A sentinela sobrevive ao servidor (um reinício, uma queda) e o PID
    dela pode ser de outro processo hoje — o Windows recicla PIDs. Porta que
    não responde: só a sentinela é apagada, nada é morto (revisão do item 11
    da Fase 3, 2026-12-10)."""
    from pdf_extractor.fase2.descricao import MODEL_CHECKPOINT_DESCRICAO

    mortos = _registrar_paradas(monkeypatch)
    _sentinela(json.dumps({"pid": 4242, "port": _porta_livre(), "model": MODEL_CHECKPOINT_DESCRICAO}))

    configurar_ambiente_ocr()

    assert mortos == []
    assert not descricao_module._SENTINELA_LLAMACPP.exists()


def test_com_servidor_externo_nada_e_tocado(monkeypatch, servidor_de_pe) -> None:
    """Com `SURYA_INFERENCE_URL`, o Surya não usa a sentinela local: um
    servidor local de outro modelo não atrapalha o OCR e fica."""
    mortos = _registrar_paradas(monkeypatch, servidor_de_pe)
    monkeypatch.setattr(settings, "SURYA_INFERENCE_URL", "http://192.0.2.1:8082/v1")
    porta = servidor_de_pe.getsockname()[1]
    _sentinela(json.dumps({"pid": 4242, "port": porta, "model": "outro-modelo"}))

    configurar_ambiente_ocr()

    assert mortos == []
    assert descricao_module._SENTINELA_LLAMACPP.exists()


def test_configuracao_mantem_o_servidor_do_mesmo_modelo(monkeypatch) -> None:
    """O servidor de OCR que um processo anterior deixou de pé é
    reaproveitado: nada é parado."""
    mortos = _registrar_paradas(monkeypatch)
    _sentinela(json.dumps({"pid": 4242, "model": settings.SURYA_MODEL_CHECKPOINT}))

    configurar_ambiente_ocr()

    assert mortos == []
    assert descricao_module._SENTINELA_LLAMACPP.exists()


@pytest.mark.parametrize(
    "conteudo",
    [
        pytest.param("{ nao é json", id="malformada"),
        pytest.param("[1, 2]", id="nao-e-objeto"),
        pytest.param(json.dumps({"pid": 4242, "port": 12345}), id="sem-modelo"),
    ],
)
def test_sentinela_sem_modelo_legivel_nao_para_nada(monkeypatch, conteudo: str) -> None:
    """Best-effort: sem o modelo registrado, nada a fazer — o Surya ainda
    pergunta o modelo ao servidor e recusa se for outro (marcador, não
    resultado errado)."""
    mortos = _registrar_paradas(monkeypatch)
    _sentinela(conteudo)

    configurar_ambiente_ocr()

    assert mortos == []
    assert descricao_module._SENTINELA_LLAMACPP.exists()


def test_recusa_vem_antes_de_parar_servidor(monkeypatch) -> None:
    """No mesmo processo, depois da descrição, a recusa vem antes de tudo: o
    servidor do VLM, que este processo ainda usa, não é parado."""
    from pdf_extractor.fase2.descricao import MODEL_CHECKPOINT_DESCRICAO

    mortos = _registrar_paradas(monkeypatch)
    monkeypatch.setattr(settings, "SURYA_MODEL_CHECKPOINT", MODEL_CHECKPOINT_DESCRICAO)
    _sentinela(json.dumps({"pid": 4242, "model": "outro-modelo"}))

    with pytest.raises(RuntimeError, match="um documento por processo"):
        configurar_ambiente_ocr()

    assert mortos == []


def test_blocoocr_e_imutavel() -> None:
    b = BlocoOCR(bbox=BoundingBox(0, 0, 1, 1), rotulo="Text", conteudo=None, skipped=False)
    with pytest.raises(AttributeError):
        b.conteudo = "outro"  # type: ignore[misc]
