"""O que a Fase 2 sabe do cliente de inferência do Surya para contar
tentativas (frente E da reabertura da Fase 2, 2026-11-13).

Os dois adaptadores de modelo da Fase 2 — o OCR de página inteira (item 4,
`ocr.py`) e o VLM de descrição (item 6, `descricao.py`) — chegam ao
servidor de inferência pelo mesmo caminho: o `generate` do backend
(`LlamaCppBackend`, ou `VllmBackend` se o ambiente o escolher) chama
`chat_completions_batch` (`surya/inference/backends/openai_client.py`). É
esse cliente que repete um pedido que deu erro ou loop; nenhuma camada
nossa repete (ver a docstring de `TipoFalha`, em `modelos.py`).

**O que é uma tentativa.** Uma geração do modelo pedida pelo cliente do
Surya (`_generate_one`) para o pedido que produziu o resultado registrado.
No OCR, o erro de um bloco vem do pedido daquele bloco no modo bloco; as
rodadas de página inteira que falharam antes dele também cobriram o
recorte, mas são outros pedidos e não entram. Não conta os reenvios HTTP
da biblioteca `openai` por baixo de cada geração — o `OpenAI()` que o
backend cria usa o padrão de dois reenvios, em timeout, erro de conexão,
408, 409, 429 e 5xx: são o mesmo pedido reenviado, invisíveis ao Surya e a
nós.

**Por que derivar, e não contar.** O cliente não devolve quantas gerações
fez (`BatchOutputItem` não tem esse campo). Mas o laço dele,
`while _should_retry(resultado, repeticoes, max_retries)`, só sai de duas
formas: o resultado deixou de pedir repetição, ou as repetições chegaram a
`max_retries`. Logo, quando o resultado final ainda pediria repetição pelo
critério do próprio cliente — erro, ou loop pelo `detect_repeat_token` que
ele aplica à resposta crua —, o laço só pode ter saído no teto, e o número
é exato: `1 + max_retries`. Quando não pediria (resposta aceita, inclusive
a vazia, que o cliente nunca repete), houve de 1 a `1 + max_retries`
gerações — a primeira pode ter vindo com erro e a segunda vazia —, e daqui
não há como saber quantas: `None`. Uma resposta só de espaços não é vazia
para o cliente: vinte quebras de linha são loop pelo critério dele, que
repete até o teto, e aí o número é exato. Contar de verdade exigiria
envolver `_generate_one` num contador, instrumentação que a pesquisa da
reabertura mostrou viável mas invasiva no OCR, cujos itens de lote não
voltam até nós; a anatomia da reabertura a recusou. A derivação foi
conferida na revisão da frente E contra 7.519 saídas do
`chat_completions_batch` real, com roteiros aleatórios, sem divergência.

**O critério é o do cliente, não o nosso.** O VLM decide "loop" com
`detect_repeat_token` sobre a resposta sem os espaços das pontas; o
cliente, sobre a resposta crua, e com uma segunda leitura que ignora os
últimos 50 caracteres. Os dois divergem: vinte letras "a" seguidas de uma
quebra de linha são loop para o VLM e não para o cliente, que não repetiu
— gravar `1 + max_retries` ali seria falso. Por isso `tentativas_da_saida`
pergunta ao próprio `_should_retry`, em vez de reescrever o critério aqui
(uma cópia divergiria em silêncio se o pacote mudasse o dele).

**API privada, checada.** `max_retries` é lido do valor padrão da
assinatura de `chat_completions_batch` (hoje 3, logo 4 gerações), e
`_should_retry` é função privada do pacote. `verificar_cliente_surya`
levanta `RuntimeError` explícito se o parâmetro sumir ou deixar de ter
padrão inteiro não negativo, se algum dos dois backends deixar de chamar a
mesma `chat_completions_batch` ou passar a repassar `max_retries` **por
palavra-chave** (aí o padrão não valeria mais — conferido no bytecode do
`generate`, como `_REGEN_ROUNDS` em `ocr.py`), ou se `_should_retry` mudar
de assinatura. Mesma classe de risco, e mesma defesa, do patch de
`_REGEN_ROUNDS`. O bytecode não vê `max_retries` passado por posição, por
um `**opcoes` montado fora da chamada nem por um `functools.partial`
rebatido no módulo do backend — nenhum existe hoje, e um teste chama o
`generate` real com um espião no lugar do cliente para conferir os
argumentos de verdade. A verificação roda na configuração dos dois
adaptadores, antes de qualquer outra coisa, e de novo a cada número
pedido a este módulo — barato, e independente da guarda
`_ambiente_configurado`, que um script de validação pode ligar por fora
para não derrubar um servidor de pé.
"""

from __future__ import annotations

import inspect

from surya.inference.backends import llamacpp as _modulo_llamacpp
from surya.inference.backends import openai_client as _cliente
from surya.inference.backends import vllm as _modulo_vllm
from surya.inference.schema import BatchOutputItem, GenerationResult

_PARAMETROS_DE_SHOULD_RETRY = ["result", "retries", "max_retries"]
_BACKENDS = (
    (_modulo_llamacpp, "LlamaCppBackend"),
    (_modulo_vllm, "VllmBackend"),
)


def _max_retries_padrao() -> int:
    """O padrão de `max_retries` na assinatura de `chat_completions_batch`,
    que é o valor em vigor porque nenhum backend o repassa (ver
    `verificar_cliente_surya`)."""
    parametro = inspect.signature(_cliente.chat_completions_batch).parameters.get("max_retries")
    padrao = None if parametro is None else parametro.default
    if isinstance(padrao, bool) or not isinstance(padrao, int) or padrao < 0:
        raise RuntimeError(
            "surya.inference.backends.openai_client.chat_completions_batch não tem "
            "mais o parâmetro max_retries com padrão inteiro — a versão instalada do "
            "surya-ocr provavelmente mudou. O número de tentativas das falhas do OCR "
            "e do VLM deixa de ser derivável; revise fase2/cliente_surya.py contra o "
            "pacote instalado."
        )
    return padrao


def verificar_cliente_surya() -> None:
    """Confere, na versão instalada do Surya, as três coisas de que a
    contagem de tentativas depende (ver a docstring do módulo); levanta
    `RuntimeError` se alguma mudou."""
    _max_retries_padrao()

    for modulo, nome_da_classe in _BACKENDS:
        codigo = getattr(modulo, nome_da_classe).generate.__code__
        nomes_por_palavra_chave = {
            nome for constante in codigo.co_consts if isinstance(constante, tuple) for nome in constante
        }
        if (
            getattr(modulo, "chat_completions_batch", None) is not _cliente.chat_completions_batch
            or "chat_completions_batch" not in codigo.co_names
            or "max_retries" in nomes_por_palavra_chave
        ):
            raise RuntimeError(
                f"{modulo.__name__}.{nome_da_classe}.generate deixou de chamar o "
                "chat_completions_batch do cliente do Surya com o max_retries padrão — a "
                "versão instalada do surya-ocr provavelmente mudou. O número de tentativas "
                "das falhas do OCR e do VLM deixa de ser derivável; revise "
                "fase2/cliente_surya.py contra o pacote instalado."
            )

    funcao = getattr(_cliente, "_should_retry", None)
    if funcao is None or list(inspect.signature(funcao).parameters) != _PARAMETROS_DE_SHOULD_RETRY:
        raise RuntimeError(
            "surya.inference.backends.openai_client._should_retry sumiu ou mudou de "
            "assinatura — a versão instalada do surya-ocr provavelmente mudou. O número "
            "de tentativas das falhas do VLM deixa de ser derivável; revise "
            "fase2/cliente_surya.py contra o pacote instalado."
        )


def geracoes_por_pedido() -> int:
    """Quantas gerações o cliente do Surya faz para um pedido que termina em
    erro ou em loop pelo critério dele: a primeira mais `max_retries`
    repetições (hoje 4)."""
    verificar_cliente_surya()
    return 1 + _max_retries_padrao()


def tentativas_da_saida(saida: BatchOutputItem) -> int | None:
    """O número de tentativas por trás de uma saída do cliente do Surya:
    `geracoes_por_pedido()` quando o critério do próprio cliente ainda
    repetiria essa saída final — o laço dele só sai assim no teto —, `None`
    quando não repetiria (o cliente a aceitou depois de 1 a
    `geracoes_por_pedido()` gerações, e quantas não é observável).

    `_should_retry` é chamado com `retries=0` e `max_retries=1` para fazer
    só a pergunta "isto pede repetição?", sem o teto, que é justamente o que
    não sabemos daqui.
    """
    verificar_cliente_surya()
    final = GenerationResult(
        raw=saida.raw,
        token_count=saida.token_count,
        error=saida.error,
        mean_token_prob=saida.mean_token_prob,
        logprobs=saida.logprobs,
    )
    if _cliente._should_retry(final, 0, 1):
        return geracoes_por_pedido()
    return None
