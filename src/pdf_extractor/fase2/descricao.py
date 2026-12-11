"""Adaptador de descrição de imagem da Fase 2 (item 6): VLM de uso geral via
backend llamacpp local, servindo Qwen2.5-VL-3B-Instruct — segundo modelo GGUF
no mesmo runtime já decidido no ramo 3 (Ramo 5 da Fase 2).

Cumpre a decisão fechada na Fase 1: imagem sem texto (`contem_texto=False`)
recebe descrição contextual breve via VLM, nunca elisão pura.

**Modelo diferente do OCR, classe diferente do OCR.** `RecognitionPredictor`
é específico para prompts de transcrição (`BLOCK_PROMPT`/`TABLE_REC_PROMPT`
de `surya.inference.prompts.PROMPT_MAPPING`) e não aceita prompt livre — este
módulo usa a camada abaixo dele (`LlamaCppBackend` + `BatchInputItem.prompt`,
que sobrepõe `prompt_type` quando fornecido), reaproveitando só o runtime
(spawn de servidor, cliente OpenAI-compatível, retry) — não a classe de OCR.

**Achado ao desenhar: sentinela compartilhada por nome de backend, não por
modelo.** `attach_or_spawn` (`surya/inference/backends/spawn.py`) lê um único
arquivo `~/.cache/datalab/surya/llamacpp_server.json` por nome de backend
(`"llamacpp"`), não por modelo. Como o item 4 mantém o servidor de OCR de pé
entre páginas (`SURYA_INFERENCE_KEEP_ALIVE=True`), só trocar os settings do
GGUF e instanciar um `LlamaCppBackend` novo faria o pacote achar a sentinela
do servidor de OCR ainda viva. Como o alias (`SURYA_MODEL_CHECKPOINT`)
também muda aqui, o pacote não anexaria nele por engano — levantaria
`SpawnError` pedindo para parar o servidor existente antes. Em vez de
depender de intervenção manual entre as passadas, `configurar_ambiente_descricao`
derruba esse servidor explicitamente (mesmo formato de sentinela que o
pacote usa internamente, tratado como API privada: best-effort, nunca
bloqueia a passada se o formato mudar — o pior caso é o `SpawnError` do
próprio pacote na tentativa seguinte, nunca um resultado errado silencioso).
Isso é a implementação concreta do que a Anatomia da Fase 2 já decidiu
("um modelo na memória por vez, troca por passada").
"""

from __future__ import annotations

import json
import os
import re
import socket
import time
from html import escape, unescape
from pathlib import Path

from PIL import Image
from surya.inference.backends.llamacpp import LlamaCppBackend
from surya.inference.schema import BatchInputItem
from surya.inference.util import detect_repeat_token
from surya.settings import settings

from pdf_extractor.fase1.geometria import agrupar_por_conectividade, uniao_bbox
from pdf_extractor.fase2.cliente_surya import tentativas_da_saida, verificar_cliente_surya
from pdf_extractor.modelos import BoundingBox, FalhaRegistrada, ObjetoGeometrico, Proveniencia, TipoFalha, TipoObjeto

# Tolerância de `agrupar_por_conectividade` para fundir fragmentos de imagem
# antes da descrição (ver `_consolidar_imagens_adjacentes`) — mesmo default
# já usado na Fase 1 para vetores; fragmentos de uma mesma imagem fatiada
# pela extração nativa se tocam ou se sobrepõem diretamente, sem o
# espaçamento natural que inviabiliza reusar isto para glifos de texto.
TOLERANCIA_CONSOLIDACAO_IMAGENS = 2.0

# Recorte para descrição não precisa da nitidez que o OCR exige (não há texto
# a ler, contem_texto=False já garantido pela Fase 1) — mesmo DPI da detecção
# da Fase 1, mais leve que os 300 DPI do item 4.
DPI_DESCRICAO = 150

MAX_TOKENS_DESCRICAO = 150

PROMPT_DESCRICAO = (
    "Esta imagem foi extraída de um documento administrativo brasileiro e "
    "sabidamente não contém texto legível. Descreva em português, em uma ou "
    "duas frases, o que ela mostra (por exemplo: gráfico, diagrama, foto, "
    "ícone, assinatura, logotipo, carimbo). Não invente texto nem tente "
    "transcrever nada."
)

# Alias distinto do OCR (settings.SURYA_MODEL_CHECKPOINT="datalab-to/surya-ocr-2")
# — é o que faz attach_or_spawn recusar (SpawnError) anexar por engano no
# servidor de OCR ainda vivo, em vez de aceitar silenciosamente.
MODEL_CHECKPOINT_DESCRICAO = "qwen2.5-vl-3b-instruct"
GGUF_REPO_DESCRICAO = "Mungert/Qwen2.5-VL-3B-Instruct-GGUF"
GGUF_MODEL_FILE_DESCRICAO = "Qwen2.5-VL-3B-Instruct-q4_k_m.gguf"
GGUF_MMPROJ_FILE_DESCRICAO = "Qwen2.5-VL-3B-Instruct-mmproj-f16.gguf"

_SENTINELA_LLAMACPP = Path("~/.cache/datalab/surya/llamacpp_server.json").expanduser()

_ambiente_configurado = False


def _porta_esta_livre(host: str, porta: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, porta)) != 0


def _parar_servidor_llamacpp_existente() -> None:
    """Derruba um servidor `llamacpp` que porventura esteja de pé (ex.: o de
    OCR do item 4). Best-effort: sentinela ausente, malformada, ou processo
    já morto são todos "nada a fazer" — nunca um erro que bloqueie a passada
    de descrição. Ver docstring do módulo para o porquê disto ser necessário.

    O processo só é morto se a porta registrada na sentinela responde; senão
    só a sentinela é apagada (revisão do item 11 da Fase 3, 2026-12-10). Com
    `SURYA_INFERENCE_KEEP_ALIVE` a sentinela sobrevive ao processo que a
    escreveu e até a um reinício da máquina, e o PID registrado pode ter
    sido reaproveitado por outro processo — o Windows recicla PIDs, e
    `os.kill` vira `TerminateProcess`. Porta que não responde é servidor que
    já não existe; o próprio Surya testa a saúde antes de confiar numa
    sentinela (`attach_or_spawn`). Sentinela sem porta também não mata
    nada: o Surya sempre a grava. Fica de fora um servidor vivo e travado
    que não aceita conexão: não é morto, e o Surya sobe outro numa porta
    livre — um processo a mais, nunca um processo errado morto.
    """
    if not _SENTINELA_LLAMACPP.exists():
        return
    try:
        dados = json.loads(_SENTINELA_LLAMACPP.read_text())
        pid = dados.get("pid")
        porta = dados.get("port")
    except Exception:
        return
    if pid and porta and not _porta_esta_livre(settings.SURYA_INFERENCE_HOST, porta):
        try:
            os.kill(pid, 15)  # SIGTERM; no Windows o CPython mapeia para TerminateProcess
        except OSError:
            pass
        else:
            for _ in range(20):
                if _porta_esta_livre(settings.SURYA_INFERENCE_HOST, porta):
                    break
                time.sleep(0.5)
    try:
        _SENTINELA_LLAMACPP.unlink()
    except OSError:
        pass


def parar_servidor_llamacpp_de_outro_modelo(modelo: str) -> None:
    """Derruba o servidor `llamacpp` de pé cuja sentinela registra um modelo
    diferente de `modelo`; o do mesmo modelo fica, para ser reaproveitado.

    O lado do OCR do que `configurar_ambiente_descricao` faz no lado da
    descrição (decisão do usuário, 2026-12-10, achado da revisão das
    decisões do item 11 da Fase 3). As duas configurações ligam
    `SURYA_INFERENCE_KEEP_ALIVE`, e o Surya então não registra a parada do
    servidor na saída do processo (`attach_or_spawn`, em
    `surya/inference/backends/spawn.py`): o servidor do VLM que a passada de
    descrição de um documento subiu continua de pé depois do processo. No
    processo seguinte, o OCR achava esse servidor pela sentinela, via que ele
    serve outro modelo e recusava (`SpawnError`: "Stop it before
    continuing") — todo objeto do OCR saía `SERVIDOR_INDISPONIVEL`, e "um
    documento por processo" não funcionava. Parar só quando o modelo
    registrado difere mantém o reaproveitamento do servidor de OCR que um
    processo anterior, sem imagem a descrever, deixou de pé.

    Best-effort, como `_parar_servidor_llamacpp_existente`: sentinela
    ausente, malformada, ou sem o modelo registrado é "nada a fazer" — no
    último caso o Surya ainda pergunta o modelo ao servidor e, se for outro,
    recusa, e os objetos saem marcados; nunca um resultado errado em
    silêncio. Com servidor externo (`SURYA_INFERENCE_URL`), o Surya não usa
    a sentinela local, e nada é tocado — um servidor local de outro modelo
    não atrapalha o OCR. O processo só é morto se a porta da sentinela
    responde (ver `_parar_servidor_llamacpp_existente`). Validado com
    sentinela, processo e servidor falsos; a validação com o servidor real
    fica pendente.
    """
    if settings.SURYA_INFERENCE_URL:
        return
    if not _SENTINELA_LLAMACPP.exists():
        return
    try:
        registrado = json.loads(_SENTINELA_LLAMACPP.read_text()).get("model")
    except Exception:
        return
    if registrado and registrado != modelo:
        _parar_servidor_llamacpp_existente()


def configurar_ambiente_descricao() -> None:
    """Aplica os mesmos ajustes de ambiente do item 4 (mesmo hardware, mesmo
    runtime llamacpp, mesma família Qwen-VL por trás do modelo — o
    `--image-min-tokens 1024` vale aqui pelo mesmo motivo) e aponta o
    servidor para o modelo de descrição em vez do de OCR.

    Idempotente (guarda `_ambiente_configurado`), mesmo padrão de
    `fase2.ocr.configurar_ambiente_ocr` — inclusive a mesma ressalva: isto
    assume que, dentro de um processo, a passada de descrição roda por
    inteiro (todas as imagens que precisam dela) antes de qualquer nova
    passada de OCR ser necessária de novo. O item 7 (orquestrador) não
    orquestrou a volta entre documentos: depois desta troca, o OCR se
    recusa a rodar no mesmo processo (`configurar_ambiente_ocr` levanta
    `RuntimeError` com o `settings` apontado para `MODEL_CHECKPOINT_DESCRICAO`;
    decisão do usuário, 2026-12-08), e voltar ao OCR é pendência da camada
    de lote.
    """
    global _ambiente_configurado
    if _ambiente_configurado:
        return

    # Primeiro, antes de qualquer efeito: o número de tentativas das falhas
    # depende do cliente do Surya, e uma versão que mudou é recusada aqui, não
    # depois de mexer no ambiente (`fase2/cliente_surya.py`).
    verificar_cliente_surya()

    _parar_servidor_llamacpp_existente()

    settings.LLAMA_CPP_NGL = int(os.environ.get("PDF_EXTRACTOR_LLAMA_NGL", "0"))
    settings.LLAMA_CPP_NO_MMPROJ_OFFLOAD = True

    extra_args_existentes = settings.LLAMA_CPP_EXTRA_ARGS or ""
    if "--image-min-tokens" not in extra_args_existentes:
        settings.LLAMA_CPP_EXTRA_ARGS = (
            f"{extra_args_existentes} --image-min-tokens 1024".strip()
        )

    if settings.SURYA_INFERENCE_PARALLEL is None:
        settings.SURYA_INFERENCE_PARALLEL = 1
    if settings.SURYA_INFERENCE_BACKEND is None:
        settings.SURYA_INFERENCE_BACKEND = "llamacpp"
    settings.SURYA_INFERENCE_KEEP_ALIVE = True

    settings.SURYA_MODEL_CHECKPOINT = MODEL_CHECKPOINT_DESCRICAO
    settings.SURYA_GGUF_REPO = GGUF_REPO_DESCRICAO
    settings.SURYA_GGUF_MODEL_FILE = GGUF_MODEL_FILE_DESCRICAO
    settings.SURYA_GGUF_MMPROJ_FILE = GGUF_MMPROJ_FILE_DESCRICAO

    _ambiente_configurado = True


def _bbox_para_pixels(bbox: BoundingBox, dpi: int) -> tuple[int, int, int, int]:
    fator = dpi / 72.0
    return (
        int(bbox.x0 * fator),
        int(bbox.y0 * fator),
        int(bbox.x1 * fator),
        int(bbox.y1 * fator),
    )


_TAG_HTML = re.compile(r"<[^>]+>")


def _tem_texto_util(resposta: str) -> bool:
    """A resposta do VLM tem alguma palavra fora de tag HTML e de entidade?

    `<br>` ou `&nbsp;` sozinhos são resposta vazia, não conteúdo (decisão do
    usuário, 2026-11-04, a partir da revisão do item 9 da Fase 3): gravados
    como conteúdo, chegariam à serialização como descrição que não produz
    Markdown. Mesma normalização de `fase3/cabecalho_rodape.tokens_sem_tags`,
    reescrita aqui porque a Fase 2 não importa a Fase 3.
    """
    return bool(unescape(_TAG_HTML.sub(" ", resposta)).split())


def _recortar(imagem_pagina: Image.Image, bbox: BoundingBox, dpi: int) -> Image.Image:
    x0, y0, x1, y1 = _bbox_para_pixels(bbox, dpi)
    x0 = max(0, min(x0, imagem_pagina.width - 1))
    y0 = max(0, min(y0, imagem_pagina.height - 1))
    x1 = max(x0 + 1, min(x1, imagem_pagina.width))
    y1 = max(y0 + 1, min(y1, imagem_pagina.height))
    return imagem_pagina.crop((x0, y0, x1, y1))


def _consolidar_imagens_adjacentes(
    objetos: list[ObjetoGeometrico],
    tolerancia: float = TOLERANCIA_CONSOLIDACAO_IMAGENS,
) -> list[ObjetoGeometrico]:
    """Agrupa fragmentos de `IMAGEM` que se tocam/sobrepõem num só objeto,
    antes de gerar descrição — mesmo algoritmo de conectividade da Fase 1
    (`agrupar_por_conectividade`), aplicado a fragmentos de imagem em vez de
    vetores.

    Motivo: a introspecção nativa pode extrair uma única imagem visual como
    múltiplos objetos `IMAGEM` adjacentes (fatias/máscaras separadas do
    mesmo XObject) — achado real na validação end-to-end do item 6 (45
    imagens numa só página, várias manifestamente fragmentos do mesmo
    conteúdo), gerando chamadas de VLM redundantes para o que é, na
    prática, uma única imagem.

    Mesmo padrão de `_consolidar_absorvidos` (item 5, `reconciliacao.py`):
    grupo de 1 fragmento passa intacto (mesma identidade do objeto
    original); grupo de N>1 vira um `ObjetoGeometrico` **novo** (bbox =
    união exata via `uniao_bbox`, `imagens_absorvidas=N`) — os fragmentos
    originais não seguem adiante, mesma regra já estabelecida para glifos
    absorvidos pelo OCR ("o objeto resultante registra quantos absorveu; os
    fragmentos individuais não seguem para a Fase 3").
    """
    if not objetos:
        return []

    grupos_indices = agrupar_por_conectividade(
        [o.bbox for o in objetos], tolerancia=tolerancia
    )

    consolidados: list[ObjetoGeometrico] = []
    for indices in grupos_indices:
        membros = [objetos[i] for i in indices]
        if len(membros) == 1:
            consolidados.append(membros[0])
            continue
        consolidados.append(
            ObjetoGeometrico(
                bbox=uniao_bbox([m.bbox for m in membros]),
                tipo_preliminar=TipoObjeto.IMAGEM,
                origem=membros[0].origem,
                contem_texto=False,
                imagens_absorvidas=len(membros),
            )
        )
    return consolidados


def descrever_pagina(
    imagem_pagina: Image.Image,
    objetos: list[ObjetoGeometrico],
    backend: LlamaCppBackend,
    numero_pagina: int,
    dpi: int = DPI_DESCRICAO,
) -> tuple[list[ObjetoGeometrico], list[FalhaRegistrada]]:
    """Gera descrição contextual breve para cada `IMAGEM` de `objetos`.

    `objetos` deve conter só objetos já roteados a `DESCRICAO_VLM` (imagem
    com `contem_texto=False`) — mesmo contrato de confiança no chamador já
    usado em `_consolidar_absorvidos`/`_repartir_texto_nativo` (item 5):
    quem filtra é o roteamento (item 2) e o orquestrador (item 7),
    não este adaptador.

    Consolida fragmentos adjacentes antes de descrever (ver
    `_consolidar_imagens_adjacentes`) — por isso **não muta mais os objetos
    de entrada em vista**: um grupo fundido produz um objeto novo, que não
    existe na lista `objetos` recebida. Devolve a lista final de objetos
    (pós-consolidação, já com `conteudo`/`proveniencia` preenchidos) junto
    com as falhas novas — cada falha também anexada ao objeto a que se
    refere, para a Fase 3 emitir o marcador na posição dele; o chamador
    (item 7) usa a lista devolvida no lugar dos fragmentos originais, não a
    lista que passou como argumento. A descrição é gravada como texto
    dentro de `<p>` (`<`, `>` e `&` escapados), e resposta sem palavra fora
    de tag e de entidade é falha `VAZIO` (ver `_tem_texto_util`).

    Uma requisição por imagem consolidada (não uma por página, ao contrário
    do OCR): são conteúdos semanticamente distintos, cada um precisa da
    própria resposta. `backend.generate(batch)` já paraleliza internamente
    (mesmo mecanismo do OCR), então N imagens da mesma página viram uma
    chamada só à camada de transporte, não N chamadas sequenciais.
    """
    for objeto in objetos:
        if objeto.tipo_preliminar is not TipoObjeto.IMAGEM:
            raise ValueError(
                f"descrever_pagina recebeu objeto tipo={objeto.tipo_preliminar}, "
                "esperado apenas TipoObjeto.IMAGEM (roteamento DESCRICAO_VLM)"
            )

    if not objetos:
        return [], []

    objetos_consolidados = _consolidar_imagens_adjacentes(objetos)

    configurar_ambiente_descricao()

    batch = [
        BatchInputItem(
            image=_recortar(imagem_pagina, objeto.bbox, dpi),
            prompt_type="descricao",  # não usado: `prompt` abaixo tem prioridade
            prompt=PROMPT_DESCRICAO,
            max_tokens=MAX_TOKENS_DESCRICAO,
        )
        for objeto in objetos_consolidados
    ]

    # ThreadPoolExecutor.map preserva ordem de entrada mesmo com conclusão
    # fora de ordem — zip direto é seguro, sem precisar de metadata/índice.
    saidas = backend.generate(batch)

    falhas: list[FalhaRegistrada] = []
    for objeto, saida in zip(objetos_consolidados, saidas):
        objeto.proveniencia = Proveniencia.VLM

        # A falha vai para a lista do documento E para o objeto: é o objeto que
        # chega à Fase 3, e o marcador de falha (Ramo 7 da Fase 3) só tem o que
        # disparar se ela estiver nele — mesmo padrão de `_consolidar_absorvidos`
        # e de `_falha_servidor_indisponivel`. Até 2026-10-30 só a lista recebia
        # a falha, e uma imagem com VLM falho chegava à Fase 3 sem conteúdo e sem
        # falha (achado do item 9 da Fase 3).
        #
        # `tentativas_da_saida` nos três casos (frente E, 2026-11-13): o erro dá
        # o número exato; o loop também, quando o critério do cliente o vê como
        # loop, senão `None` (o nosso testa sem os espaços das pontas e pode ver
        # loop onde o cliente não repetiu); o vazio dá `None` quando o cliente
        # não o repetiu (pode ter repetido erros antes dele) e o número exato
        # quando era só de espaços que o cliente viu como loop.
        if saida.error:
            falha = FalhaRegistrada(
                tipo=TipoFalha.ERRO_FERRAMENTA,
                tentativas=tentativas_da_saida(saida),
                pagina=numero_pagina,
                bbox=objeto.bbox,
                mensagem="VLM de descrição retornou erro para este recorte",
            )
            falhas.append(falha)
            objeto.falhas = [falha]
            continue

        texto = saida.raw.strip()

        if texto and detect_repeat_token(texto):
            falha = FalhaRegistrada(
                tipo=TipoFalha.LOOP,
                tentativas=tentativas_da_saida(saida),
                pagina=numero_pagina,
                bbox=objeto.bbox,
                mensagem="descrição do VLM em loop de repetição",
            )
            falhas.append(falha)
            objeto.falhas = [falha]
            continue

        if not _tem_texto_util(texto):
            falha = FalhaRegistrada(
                tipo=TipoFalha.VAZIO,
                tentativas=tentativas_da_saida(saida),
                pagina=numero_pagina,
                bbox=objeto.bbox,
                mensagem="VLM de descrição devolveu resposta vazia",
            )
            falhas.append(falha)
            objeto.falhas = [falha]
            continue

        # A resposta do modelo é texto, não HTML: `<`, `>` e `&` viram
        # entidades, senão um "a<b" na descrição seria lido como tag na
        # serialização e perderia palavras (mesma família do DAN-0006).
        objeto.conteudo = f"<p>{escape(texto, quote=False)}</p>"

    return objetos_consolidados, falhas
