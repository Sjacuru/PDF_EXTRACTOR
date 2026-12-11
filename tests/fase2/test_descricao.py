"""Testes do adaptador de descrição de imagem da Fase 2 (item 6).

Nenhum destes testes sobe um servidor real nem baixa o modelo GGUF do VLM de
descrição — `LlamaCppBackend` é substituído por um objeto falso que devolve
`BatchOutputItem`s construídos à mão. O que se testa é a tradução (recorte,
loop/erro/vazio/conteúdo válido) e a configuração de ambiente.

IMPORTANTE: `_SENTINELA_LLAMACPP` é redirecionada para um arquivo temporário
em todo teste (fixture `isolar_ambiente_descricao`) — sem isso,
`configurar_ambiente_descricao()` tentaria ler/matar um servidor `llamacpp`
REAL desta máquina (ex.: o do item 4, se estiver de pé por
`SURYA_INFERENCE_KEEP_ALIVE`), o que seria destrutivo rodar durante `pytest`.
"""

from __future__ import annotations

import json
import os

import pytest
from PIL import Image
from surya.inference.schema import BatchOutputItem
from surya.settings import settings

import pdf_extractor.fase2.descricao as descricao_module
from pdf_extractor.fase2.descricao import (
    MAX_TOKENS_DESCRICAO,
    PROMPT_DESCRICAO,
    _recortar,
    configurar_ambiente_descricao,
    descrever_pagina,
)
from pdf_extractor.modelos import BoundingBox, ObjetoGeometrico, Origem, Proveniencia, TipoFalha, TipoObjeto

TEXTO_EM_LOOP = "17" * 500


class FalsoBackend:
    """Substitui `LlamaCppBackend`: devolve uma lista de `BatchOutputItem`
    pré-fabricada, na mesma ordem do batch recebido."""

    def __init__(self, saidas: list[BatchOutputItem]) -> None:
        self._saidas = saidas
        self.batches_recebidos: list[list] = []

    def generate(self, batch):
        self.batches_recebidos.append(batch)
        return self._saidas


def objeto_imagem(bbox: BoundingBox = BoundingBox(0, 0, 100, 100)) -> ObjetoGeometrico:
    return ObjetoGeometrico(
        bbox=bbox, tipo_preliminar=TipoObjeto.IMAGEM, origem=Origem.NATIVO, contem_texto=False
    )


def saida(raw: str = "uma descrição qualquer", error: bool = False) -> BatchOutputItem:
    return BatchOutputItem(raw=raw, token_count=10, error=error)


@pytest.fixture(autouse=True)
def isolar_ambiente_descricao(tmp_path, monkeypatch):
    """Redireciona a sentinela para um caminho temporário (nunca a real desta
    máquina) e salva/restaura tudo que `configurar_ambiente_descricao` mexe
    em estado global do pacote."""
    monkeypatch.setattr(descricao_module, "_SENTINELA_LLAMACPP", tmp_path / "llamacpp_server.json")

    campos = [
        "LLAMA_CPP_NGL",
        "LLAMA_CPP_NO_MMPROJ_OFFLOAD",
        "LLAMA_CPP_EXTRA_ARGS",
        "SURYA_INFERENCE_PARALLEL",
        "SURYA_INFERENCE_BACKEND",
        "SURYA_INFERENCE_KEEP_ALIVE",
        "SURYA_MODEL_CHECKPOINT",
        "SURYA_GGUF_REPO",
        "SURYA_GGUF_MODEL_FILE",
        "SURYA_GGUF_MMPROJ_FILE",
    ]
    valores_originais = {campo: getattr(settings, campo) for campo in campos}
    ambiente_configurado_original = descricao_module._ambiente_configurado
    ngl_env_original = os.environ.get("PDF_EXTRACTOR_LLAMA_NGL")

    descricao_module._ambiente_configurado = False
    os.environ.pop("PDF_EXTRACTOR_LLAMA_NGL", None)

    yield

    for campo, valor in valores_originais.items():
        setattr(settings, campo, valor)
    descricao_module._ambiente_configurado = ambiente_configurado_original
    if ngl_env_original is None:
        os.environ.pop("PDF_EXTRACTOR_LLAMA_NGL", None)
    else:
        os.environ["PDF_EXTRACTOR_LLAMA_NGL"] = ngl_env_original


# --- _recortar ----------------------------------------------------------------


def test_recorta_bbox_em_pontos_para_pixels_no_dpi_certo() -> None:
    pagina = Image.new("RGB", (300, 300))
    recorte = _recortar(pagina, BoundingBox(0, 0, 72, 72), dpi=150)

    assert recorte.size == (150, 150)


def test_recorte_nao_ultrapassa_limites_da_pagina() -> None:
    pagina = Image.new("RGB", (100, 100))
    recorte = _recortar(pagina, BoundingBox(90, 90, 200, 200), dpi=72)

    assert recorte.size == (10, 10)


def test_recorte_de_bbox_degenerada_nao_quebra() -> None:
    pagina = Image.new("RGB", (100, 100))
    recorte = _recortar(pagina, BoundingBox(50, 50, 50, 50), dpi=72)

    assert recorte.size == (1, 1)


# --- configurar_ambiente_descricao --------------------------------------------


def test_aponta_settings_para_o_modelo_de_descricao() -> None:
    configurar_ambiente_descricao()

    assert settings.SURYA_MODEL_CHECKPOINT == descricao_module.MODEL_CHECKPOINT_DESCRICAO
    assert settings.SURYA_GGUF_REPO == descricao_module.GGUF_REPO_DESCRICAO
    assert settings.SURYA_GGUF_MODEL_FILE == descricao_module.GGUF_MODEL_FILE_DESCRICAO
    assert settings.SURYA_GGUF_MMPROJ_FILE == descricao_module.GGUF_MMPROJ_FILE_DESCRICAO


def test_idempotente_segunda_chamada_nao_refaz_trabalho() -> None:
    configurar_ambiente_descricao()
    settings.SURYA_INFERENCE_PARALLEL = 7

    configurar_ambiente_descricao()

    assert settings.SURYA_INFERENCE_PARALLEL == 7


def test_sem_sentinela_nao_gera_erro() -> None:
    assert not descricao_module._SENTINELA_LLAMACPP.exists()

    configurar_ambiente_descricao()  # não deve levantar


def test_sentinela_malformada_nao_gera_erro(monkeypatch) -> None:
    descricao_module._SENTINELA_LLAMACPP.write_text("{ nao é json valido")

    configurar_ambiente_descricao()  # não deve levantar


def test_sentinela_sem_pid_nao_tenta_matar_nada() -> None:
    descricao_module._SENTINELA_LLAMACPP.write_text(json.dumps({"port": 12345}))

    configurar_ambiente_descricao()  # não deve levantar

    assert not descricao_module._SENTINELA_LLAMACPP.exists()  # limpa mesmo assim


def test_sentinela_com_pid_inexistente_e_limpa_sem_erro() -> None:
    """PID improvável de existir — simula processo já morto."""
    descricao_module._SENTINELA_LLAMACPP.write_text(
        json.dumps({"pid": 999_999, "port": 12345})
    )

    configurar_ambiente_descricao()

    assert not descricao_module._SENTINELA_LLAMACPP.exists()


def test_so_mata_o_pid_quando_a_porta_da_sentinela_responde(monkeypatch) -> None:
    """Revisão do item 11 da Fase 3 (2026-12-10): a sentinela sobrevive ao
    servidor, e o PID dela pode ser de outro processo hoje. Porta que não
    responde: só a sentinela é apagada; porta que responde: o PID é morto."""
    import socket

    mortos: list[int] = []
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.bind(("127.0.0.1", 0))
    servidor.listen()
    porta_de_pe = servidor.getsockname()[1]

    def matar(pid: int, sinal: int) -> None:
        mortos.append(pid)
        servidor.close()  # o processo morto libera a porta

    monkeypatch.setattr(descricao_module.os, "kill", matar)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            porta_livre = s.getsockname()[1]
        descricao_module._SENTINELA_LLAMACPP.write_text(json.dumps({"pid": 111, "port": porta_livre}))
        descricao_module._parar_servidor_llamacpp_existente()
        assert mortos == []
        assert not descricao_module._SENTINELA_LLAMACPP.exists()

        descricao_module._SENTINELA_LLAMACPP.write_text(json.dumps({"pid": 222, "port": porta_de_pe}))
        descricao_module._parar_servidor_llamacpp_existente()
        assert mortos == [222]
        assert not descricao_module._SENTINELA_LLAMACPP.exists()
    finally:
        servidor.close()


# --- descrever_pagina: tradução de resultado ----------------------------------


def test_objeto_com_descricao_valida_recebe_conteudo_html() -> None:
    obj = objeto_imagem()
    backend = FalsoBackend([saida("um gráfico de barras")])

    objetos_finais, falhas = descrever_pagina(
        Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1
    )

    assert obj.conteudo == "<p>um gráfico de barras</p>"
    assert obj.proveniencia is Proveniencia.VLM
    assert objetos_finais == [obj]
    assert falhas == []
    assert obj.falhas == []


def test_lista_vazia_nao_chama_backend() -> None:
    backend = FalsoBackend([])

    objetos_finais, falhas = descrever_pagina(
        Image.new("RGB", (100, 100)), [], backend, numero_pagina=1
    )

    assert objetos_finais == []
    assert falhas == []
    assert backend.batches_recebidos == []


def test_objeto_que_nao_e_imagem_levanta_erro() -> None:
    obj = ObjetoGeometrico(
        bbox=BoundingBox(0, 0, 10, 10), tipo_preliminar=TipoObjeto.VETOR_GRAFICO, origem=Origem.NATIVO
    )
    backend = FalsoBackend([saida()])

    with pytest.raises(ValueError, match="IMAGEM"):
        descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)


def test_erro_do_backend_vira_falha_erro_ferramenta() -> None:
    obj = objeto_imagem()
    backend = FalsoBackend([saida(error=True)])

    _, falhas = descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=5)

    assert obj.conteudo is None
    assert obj.proveniencia is Proveniencia.VLM
    [falha] = falhas
    assert falha.tipo is TipoFalha.ERRO_FERRAMENTA
    assert falha.pagina == 5
    assert falha.tentativas == 4  # o cliente só devolve erro no teto: 1 + max_retries
    assert obj.falhas == [falha]  # a Fase 3 emite o marcador a partir do objeto, não da lista


def test_resposta_em_loop_vira_falha_loop_sem_propagar_conteudo() -> None:
    obj = objeto_imagem()
    backend = FalsoBackend([saida(TEXTO_EM_LOOP)])

    _, falhas = descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)

    assert obj.conteudo is None
    [falha] = falhas
    assert falha.tipo is TipoFalha.LOOP
    assert falha.tentativas == 4  # loop também para o cliente: saiu no teto
    assert obj.falhas == [falha]


def test_loop_que_o_cliente_nao_ve_fica_sem_numero_de_tentativas() -> None:
    """O detector do VLM testa a resposta sem os espaços das pontas; o do
    cliente, a resposta crua. Vinte "a" e uma quebra de linha são loop só
    para o VLM — o cliente não repetiu, e gravar 4 seria falso (frente E)."""
    obj = objeto_imagem()
    backend = FalsoBackend([saida("a" * 20 + "\n")])

    _, falhas = descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)

    [falha] = falhas
    assert falha.tipo is TipoFalha.LOOP
    assert falha.tentativas is None


def test_resposta_vazia_vira_falha_vazio() -> None:
    obj = objeto_imagem()
    backend = FalsoBackend([saida("   ")])

    _, falhas = descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)

    assert obj.conteudo is None
    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO
    assert falha.tentativas is None  # três espaços não são loop para o cliente, que não os repetiu
    assert obj.falhas == [falha]


def test_resposta_so_de_quebras_de_linha_e_vazia_com_numero_exato() -> None:
    """Vazia para nós (nada depois do strip), loop para o cliente, que a
    repetiu até o teto: o número é exato (achado da revisão da frente E)."""
    obj = objeto_imagem()
    backend = FalsoBackend([saida("\n" * 20)])

    _, falhas = descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)

    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO
    assert falha.tentativas == 4


@pytest.mark.parametrize("resposta", ["<br>", "&nbsp;", "<p> </p>", "<b></b>\n"])
def test_resposta_so_de_tag_ou_entidade_e_vazia(resposta: str) -> None:
    """Decisão do usuário (2026-11-04): o que não tem palavra fora de tag e de
    entidade é resposta vazia, não conteúdo — senão chegaria à Fase 3 como
    descrição que não produz Markdown."""
    obj = objeto_imagem()
    backend = FalsoBackend([saida(resposta)])

    _, falhas = descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)

    assert obj.conteudo is None
    [falha] = falhas
    assert falha.tipo is TipoFalha.VAZIO
    assert obj.falhas == [falha]


def test_texto_do_vlm_e_gravado_como_texto_nao_como_html() -> None:
    """A resposta do modelo é texto: `<`, `>` e `&` viram entidades, para um
    "a<b" não ser lido como tag e perder palavras na serialização (mesma
    família do DAN-0006). Decisão do usuário, 2026-11-04."""
    obj = objeto_imagem()
    backend = FalsoBackend([saida("Gráfico com a<b e c>d, P&B")])

    descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)

    assert obj.conteudo == "<p>Gráfico com a&lt;b e c&gt;d, P&amp;B</p>"
    assert obj.falhas == []


def test_multiplas_imagens_distantes_mantem_correspondencia_por_ordem() -> None:
    obj1 = objeto_imagem(BoundingBox(0, 0, 10, 10))
    obj2 = objeto_imagem(BoundingBox(20, 20, 30, 30))  # longe o bastante p/ não consolidar
    backend = FalsoBackend([saida("primeira"), saida("segunda")])

    objetos_finais, _ = descrever_pagina(
        Image.new("RGB", (100, 100)), [obj1, obj2], backend, numero_pagina=1
    )

    assert obj1.conteudo == "<p>primeira</p>"
    assert obj2.conteudo == "<p>segunda</p>"
    assert objetos_finais == [obj1, obj2]


def test_batch_usa_prompt_e_max_tokens_configurados() -> None:
    obj = objeto_imagem()
    backend = FalsoBackend([saida()])

    descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)

    [batch] = backend.batches_recebidos
    [item] = batch
    assert item.prompt == PROMPT_DESCRICAO
    assert item.max_tokens == MAX_TOKENS_DESCRICAO


def test_configurar_ambiente_verifica_o_cliente_do_surya(monkeypatch) -> None:
    """A contagem de tentativas depende do cliente do Surya; uma versão que
    mudou é recusada na configuração, antes de qualquer efeito — nenhum
    servidor de pé é derrubado."""

    def cliente_mudou() -> None:
        raise RuntimeError("cliente do Surya mudou")

    derrubados = []
    monkeypatch.setattr(descricao_module, "verificar_cliente_surya", cliente_mudou)
    monkeypatch.setattr(descricao_module, "_parar_servidor_llamacpp_existente", lambda: derrubados.append(True))
    with pytest.raises(RuntimeError, match="cliente do Surya mudou"):
        configurar_ambiente_descricao()
    assert descricao_module._ambiente_configurado is False
    assert derrubados == []


def test_descrever_pagina_configura_o_ambiente_automaticamente() -> None:
    assert descricao_module._ambiente_configurado is False
    obj = objeto_imagem()
    backend = FalsoBackend([saida()])

    descrever_pagina(Image.new("RGB", (100, 100)), [obj], backend, numero_pagina=1)

    assert descricao_module._ambiente_configurado is True


# --- _consolidar_imagens_adjacentes -------------------------------------------


def test_consolidacao_lista_vazia_devolve_lista_vazia() -> None:
    assert descricao_module._consolidar_imagens_adjacentes([]) == []


def test_imagens_distantes_nao_sao_agrupadas() -> None:
    obj1 = objeto_imagem(BoundingBox(0, 0, 10, 10))
    obj2 = objeto_imagem(BoundingBox(50, 50, 60, 60))

    consolidados = descricao_module._consolidar_imagens_adjacentes([obj1, obj2])

    assert consolidados == [obj1, obj2]
    assert consolidados[0] is obj1
    assert consolidados[1] is obj2


def test_grupo_de_um_preserva_identidade_do_objeto_original() -> None:
    obj = objeto_imagem()

    [consolidado] = descricao_module._consolidar_imagens_adjacentes([obj])

    assert consolidado is obj
    assert consolidado.imagens_absorvidas == 0


def test_imagens_adjacentes_viram_um_objeto_novo_com_bbox_unida() -> None:
    obj1 = objeto_imagem(BoundingBox(0, 0, 10, 10))
    obj2 = objeto_imagem(BoundingBox(10, 0, 20, 10))  # toca obj1 na borda direita

    [consolidado] = descricao_module._consolidar_imagens_adjacentes([obj1, obj2])

    assert consolidado.bbox == BoundingBox(0, 0, 20, 10)
    assert consolidado.imagens_absorvidas == 2
    assert consolidado.contem_texto is False
    assert consolidado.tipo_preliminar is TipoObjeto.IMAGEM
    assert consolidado is not obj1
    assert consolidado is not obj2


def test_descrever_pagina_consolida_antes_de_chamar_backend() -> None:
    """Duas fatias adjacentes viram uma chamada só ao VLM, não duas — o
    achado que motivou a consolidação (45 chamadas redundantes/página)."""
    obj1 = objeto_imagem(BoundingBox(0, 0, 10, 10))
    obj2 = objeto_imagem(BoundingBox(10, 0, 20, 10))
    backend = FalsoBackend([saida("uma foto")])

    objetos_finais, falhas = descrever_pagina(
        Image.new("RGB", (100, 100)), [obj1, obj2], backend, numero_pagina=1
    )

    [batch] = backend.batches_recebidos
    assert len(batch) == 1
    [objeto_final] = objetos_finais
    assert objeto_final.imagens_absorvidas == 2
    assert objeto_final.conteudo == "<p>uma foto</p>"
    assert objeto_final.proveniencia is Proveniencia.VLM
    assert falhas == []
