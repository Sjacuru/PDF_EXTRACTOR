"""Testes de pdf_extractor.fase2.cliente_surya — contagem de tentativas
(frente E da reabertura da Fase 2).

O teste central roda o `chat_completions_batch` **real** do Surya com um
cliente OpenAI falso que segue um roteiro de respostas (erro, loop, vazio,
texto) e conta as gerações pedidas. Ele prova a derivação do módulo contra
o laço de verdade, não contra uma cópia dele: sempre que
`tentativas_da_saida` devolve um número, é o número de gerações feitas; e
devolve `None` exatamente nos roteiros em que o número não é dedutível da
saída final. Sem servidor, sem modelo; a espera entre repetições do
cliente é desligada.

Os testes de `verificar_cliente_surya` trocam, um de cada vez, as peças do
pacote de que a contagem depende — o padrão de `max_retries`, o `generate`
dos dois backends, a função que o módulo do backend chama, a assinatura de
`_should_retry` — e conferem que a mudança é recusada com `RuntimeError`,
não engolida. Como o bytecode só vê `max_retries` por palavra-chave, um
teste chama o `generate` real do backend do llama.cpp com um espião no
lugar do cliente e confere os argumentos de verdade.
"""

from __future__ import annotations

import functools
import inspect
from types import SimpleNamespace

import pytest
from PIL import Image
from surya.inference.backends import llamacpp, openai_client
from surya.inference.backends.llamacpp import LlamaCppBackend
from surya.inference.backends.openai_client import chat_completions_batch
from surya.inference.backends.vllm import VllmBackend
from surya.inference.schema import BatchInputItem, BatchOutputItem

from pdf_extractor.fase2.cliente_surya import (
    geracoes_por_pedido,
    tentativas_da_saida,
    verificar_cliente_surya,
)

LOOP = "17" * 400
ERRO = None  # no roteiro, a geração levanta exceção (como um timeout)


class FalsoClienteOpenAI:
    """Substitui o `OpenAI()` que o backend cria: cada geração consome a
    próxima resposta do roteiro (a última se repete), e `geracoes` conta
    quantas o cliente do Surya pediu."""

    def __init__(self, roteiro: list[str | None]) -> None:
        self._roteiro = roteiro
        self.geracoes = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._criar))

    def _criar(self, **kwargs):
        resposta = self._roteiro[min(self.geracoes, len(self._roteiro) - 1)]
        self.geracoes += 1
        if resposta is ERRO:
            raise TimeoutError("servidor não respondeu")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=resposta), logprobs=None)],
            usage=SimpleNamespace(completion_tokens=len(resposta)),
        )


@pytest.fixture
def sem_espera(monkeypatch):
    """O cliente espera 1,5 s × n entre repetições depois de um erro."""
    monkeypatch.setattr(openai_client, "time", SimpleNamespace(sleep=lambda segundos: None))


def rodar_cliente(roteiro: list[str | None]) -> tuple[BatchOutputItem, int]:
    cliente = FalsoClienteOpenAI(roteiro)
    item = BatchInputItem(image=Image.new("RGB", (8, 8)), prompt_type="descricao", prompt="Descreva.")
    [saida] = chat_completions_batch([item], client=cliente, model_name="falso", max_workers=1)
    return saida, cliente.geracoes


@pytest.mark.parametrize(
    ("roteiro", "geracoes_esperadas", "tentativas_esperadas"),
    [
        pytest.param([ERRO], 4, 4, id="erro-sempre"),
        pytest.param([LOOP], 4, 4, id="loop-sempre"),
        pytest.param([ERRO, LOOP], 4, 4, id="erro-depois-loop"),
        pytest.param([""], 1, None, id="vazio-na-primeira"),
        pytest.param([ERRO, ERRO, ""], 3, None, id="erro-erro-vazio"),
        pytest.param(["a" * 20 + "\n"], 1, None, id="loop-so-para-o-vlm"),
        pytest.param([LOOP, "Uma descrição."], 2, None, id="loop-depois-aceita"),
        pytest.param(["\n" * 20], 4, 4, id="so-quebras-de-linha-sao-loop-para-o-cliente"),
        pytest.param([" " * 30], 4, 4, id="so-espacos-sao-loop-para-o-cliente"),
    ],
)
def test_tentativas_batem_com_as_geracoes_do_cliente_real(
    sem_espera, roteiro, geracoes_esperadas, tentativas_esperadas
) -> None:
    saida, geracoes = rodar_cliente(roteiro)

    assert geracoes == geracoes_esperadas
    assert tentativas_da_saida(saida) == tentativas_esperadas
    if tentativas_esperadas is not None:
        assert tentativas_esperadas == geracoes, "número gravado tem de ser o de gerações feitas"


def test_geracoes_por_pedido_e_um_mais_o_padrao_de_max_retries() -> None:
    padrao = inspect.signature(chat_completions_batch).parameters["max_retries"].default
    assert geracoes_por_pedido() == 1 + padrao == 4


def test_versao_instalada_passa_na_verificacao() -> None:
    verificar_cliente_surya()


def _cliente_sem_max_retries(batch, client, model_name):
    return []


def _cliente_com_max_retries_sem_padrao(batch, client, model_name, max_retries):
    return []


def _cliente_com_max_retries_booleano(batch, client, model_name, max_retries=True):
    return []


def _cliente_com_max_retries_negativo(batch, client, model_name, max_retries=-1):
    return []


@pytest.mark.parametrize(
    "substituto",
    [
        _cliente_sem_max_retries,
        _cliente_com_max_retries_sem_padrao,
        _cliente_com_max_retries_booleano,
        _cliente_com_max_retries_negativo,
    ],
)
def test_max_retries_sem_padrao_inteiro_e_recusado(monkeypatch, substituto) -> None:
    monkeypatch.setattr(openai_client, "chat_completions_batch", substituto)
    with pytest.raises(RuntimeError, match="max_retries com padrão inteiro"):
        verificar_cliente_surya()
    with pytest.raises(RuntimeError, match="max_retries com padrão inteiro"):
        geracoes_por_pedido()


def _generate_que_repassa_max_retries(self, batch):
    return chat_completions_batch(batch, client=None, model_name="falso", max_retries=0)


def _generate_sem_o_cliente(self, batch):
    return []


@pytest.mark.parametrize("classe", [LlamaCppBackend, VllmBackend], ids=["llamacpp", "vllm"])
@pytest.mark.parametrize("substituto", [_generate_que_repassa_max_retries, _generate_sem_o_cliente])
def test_backend_que_nao_usa_o_padrao_do_cliente_e_recusado(monkeypatch, classe, substituto) -> None:
    """Os dois backends: o ambiente pode escolher o vLLM
    (`SURYA_INFERENCE_BACKEND`), e os adaptadores só põem o llama.cpp
    quando nada foi escolhido."""
    monkeypatch.setattr(classe, "generate", substituto)
    with pytest.raises(RuntimeError, match=f"{classe.__name__}.generate"):
        verificar_cliente_surya()


def test_cliente_trocado_no_modulo_do_backend_e_recusado(monkeypatch) -> None:
    """Um `partial` com outro `max_retries` rebatido no módulo do backend não
    aparece no bytecode do `generate`; a identidade da função o pega."""
    monkeypatch.setattr(llamacpp, "chat_completions_batch", functools.partial(chat_completions_batch, max_retries=0))
    with pytest.raises(RuntimeError, match="LlamaCppBackend.generate"):
        verificar_cliente_surya()


def test_generate_real_nao_repassa_max_retries(monkeypatch) -> None:
    """O bytecode só vê `max_retries` por palavra-chave; este teste chama o
    `generate` real do backend do llama.cpp com um espião no lugar do
    cliente e confere os argumentos de verdade, inclusive por posição."""
    chamadas = []

    def espiao(*args, **kwargs):
        chamadas.append(inspect.signature(chat_completions_batch).bind(*args, **kwargs).arguments)
        return []

    monkeypatch.setattr(llamacpp, "chat_completions_batch", espiao)
    backend = LlamaCppBackend.__new__(LlamaCppBackend)
    backend.handle = SimpleNamespace(model_name="falso")
    backend._client = object()

    backend.generate([])

    [argumentos] = chamadas
    assert "max_retries" not in argumentos


def test_contagem_verifica_o_cliente_mesmo_sem_a_configuracao(monkeypatch) -> None:
    """Um script de validação pode ligar `_ambiente_configurado` por fora e
    pular a configuração; a verificação roda de novo a cada número pedido,
    com o `RuntimeError` explicativo em vez de um `AttributeError`."""
    monkeypatch.delattr(openai_client, "_should_retry")
    with pytest.raises(RuntimeError, match="_should_retry"):
        tentativas_da_saida(BatchOutputItem(raw="", token_count=0, error=True))
    with pytest.raises(RuntimeError, match="_should_retry"):
        geracoes_por_pedido()


def _should_retry_com_outra_assinatura(resultado, repeticoes):
    return False


def test_should_retry_com_outra_assinatura_e_recusado(monkeypatch) -> None:
    monkeypatch.setattr(openai_client, "_should_retry", _should_retry_com_outra_assinatura)
    with pytest.raises(RuntimeError, match="_should_retry"):
        verificar_cliente_surya()


def test_should_retry_ausente_e_recusado(monkeypatch) -> None:
    monkeypatch.delattr(openai_client, "_should_retry")
    with pytest.raises(RuntimeError, match="_should_retry"):
        verificar_cliente_surya()
