"""Adaptador de OCR da Fase 2 (item 4): motor de página inteira do Surya via
backend llamacpp local.

Encapsula o que a validação empírica do gate do Ramo 3 descobriu (ver
`docs/fases/fase2.md` > "Validação do gate do Ramo 3"): quatro ajustes obrigatórios ao
ambiente do Surya, nenhum deles o padrão de fábrica do pacote, sem os quais
o motor trava (`device lost` na GPU integrada), degenera em loop de
repetição, ou silenciosamente devolve lixo a partir da segunda requisição.

**Sem laço de retry próprio.** Timeout de transporte e loop de repetição já
são reexecutados em duas camadas dentro do próprio Surya —
`chat_completions_batch` (`max_retries=3`, interno, não configurável) e
`RecognitionPredictor._full_page_ocr` (rodadas de regeneração em temperatura
escalonada, aqui capadas em `RODADAS_DE_REGENERACAO`) —, e o timeout e a
conexão recusada em mais uma, por baixo delas: os dois reenvios HTTP
padrão da biblioteca `openai` a cada geração (ver
`fase2/cliente_surya.py`). Escrever uma terceira
camada de retry por cima duplicaria lógica já testada dentro da dependência
e arriscaria divergir dela. Ver `docs/fases/fase2.md` > "Achado ao desenhar o
item 4".
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from html import unescape

import surya.recognition as _surya_recognition_module
from PIL import Image
from surya.common.blank import is_blank_region
from surya.inference.util import detect_repeat_token
from surya.recognition import RecognitionPredictor
from surya.settings import settings

from pdf_extractor.fase2.cliente_surya import geracoes_por_pedido, verificar_cliente_surya
from pdf_extractor.fase2.descricao import MODEL_CHECKPOINT_DESCRICAO, parar_servidor_llamacpp_de_outro_modelo
from pdf_extractor.modelos import BoundingBox, FalhaRegistrada, TipoFalha

# DPI de OCR. A Fase 1 rasteriza a 150 DPI para *detectar* onde há texto;
# ler é outro requisito e ganha parâmetro próprio (testado: 150 e 300 deram
# o mesmo resultado depois que o bug real — contaminação de slot com
# parallel>1 — foi corrigido; a resolução nunca foi o problema).
DPI_OCR = 300

# Rodadas totais do modo página inteira: 1 gulosa + (N-1) de regeneração em
# temperatura escalonada. Padrão do Surya é 7; capado aqui por decisão do
# usuário. "2" == 1 gulosa + 1 regeneração antes do fallback a modo bloco.
RODADAS_DE_REGENERACAO = 2

_ambiente_configurado = False

_TAG_HTML = re.compile(r"<[^>]+>")
_SEM_LETRA_NEM_DIGITO_NO_FIM = re.compile(r"[\W_]+$")


def _capar_rodadas_de_regeneracao(total_de_rodadas: int) -> None:
    """Substitui `_REGEN_ROUNDS` (constante privada do Surya) por uma lista
    com `total_de_rodadas` entradas, mantendo a mesma fórmula de
    escalonamento de temperatura do pacote — só truncada em tamanho.

    `_REGEN_ROUNDS` não é configuração pública: é um atributo de módulo
    prefixado com `_`, sem garantia de compatibilidade entre versões.
    Verificado empiricamente (não assumido) que `_full_page_ocr` o lê via
    `LOAD_GLOBAL` em tempo de chamada — um `import surya.recognition as m;
    m._REGEN_ROUNDS = ...` feito antes da chamada é visto normalmente,
    porque Python resolve nomes globais no namespace do módulo, não por
    valor capturado no bind do método.

    Antes de aplicar, confere se a versão instalada do pacote ainda
    referencia esse nome exatamente — se uma atualização do surya-ocr tiver
    renomeado ou removido o atributo, um `m._REGEN_ROUNDS = ...` não geraria
    erro nenhum (módulo aceita atributo novo silenciosamente), só deixaria
    de ter qualquer efeito, e o motor voltaria ao padrão de 7 rodadas sem
    aviso. Por isso a checagem é no bytecode do método consumidor, não no
    resultado da própria atribuição.
    """
    if total_de_rodadas < 1:
        raise ValueError(f"total_de_rodadas deve ser >= 1 (recebido {total_de_rodadas})")

    metodo = _surya_recognition_module.RecognitionPredictor._full_page_ocr
    if "_REGEN_ROUNDS" not in metodo.__code__.co_names:
        raise RuntimeError(
            "surya.recognition.RecognitionPredictor._full_page_ocr não referencia "
            "mais _REGEN_ROUNDS como global — a versão instalada do surya-ocr "
            "provavelmente mudou. O patch de rodadas de regeneração não tem "
            "efeito garantido; revise fase2/ocr.py contra o pacote instalado "
            "antes de confiar no resultado do OCR."
        )

    _surya_recognition_module._REGEN_ROUNDS = [(0.0, None)] + [
        (min(0.2 * (n + 1), 0.8), 0.95) for n in range(total_de_rodadas - 1)
    ]


def verificar_ambiente_do_ocr() -> None:
    """Levanta `RuntimeError` se o `settings` do Surya aponta para o modelo
    de descrição de imagem — a passada de descrição já rodou neste processo,
    e o OCR sairia errado (ver "Um documento por processo" em
    `configurar_ambiente_ocr`). Sem efeito nenhum.

    Pública porque os orquestradores a chamam antes do trabalho caro
    (achado da revisão das decisões de 2026-12-08): `configurar_ambiente_ocr`
    só roda na passada de OCR, depois da Fase 1 inteira — minutos por
    documento — e depois de a classificação gravar a estrutura das tabelas
    nos objetos de entrada. `extrair_para_markdown` a chama antes da Fase 1;
    `classificar_e_extrair`, antes de tocar nos objetos.
    """
    if settings.SURYA_MODEL_CHECKPOINT == MODEL_CHECKPOINT_DESCRICAO:
        raise RuntimeError(
            "a passada de descrição da Fase 2 já rodou neste processo: o ambiente do Surya aponta para "
            f"o modelo de descrição ({MODEL_CHECKPOINT_DESCRICAO}) e o servidor de OCR foi parado. A Fase 2 "
            "processa um documento por processo depois da descrição de imagem: rode o próximo documento "
            "num processo novo (voltar ao OCR no mesmo processo é pendência da camada de lote)."
        )


def configurar_ambiente_ocr() -> None:
    """Aplica ao `settings` do Surya os ajustes que a validação exigiu.

    Idempotente (guarda `_ambiente_configurado`) e feita por **mutação
    direta do singleton já construído**, não por `os.environ.setdefault`:
    verificado empiricamente que qualquer módulo do Surya importado antes
    deste (o detector da Fase 1, por exemplo) já instancia
    `surya.settings.settings` na primeira importação transitiva —
    `os.environ` definido depois chega tarde demais, porque pydantic-settings
    lê o ambiente na construção, não a cada acesso. A mutação funciona
    porque `Settings` é um `BaseModel` mutável comum, e todo módulo do Surya
    faz `from surya.settings import settings`, vinculando o mesmo objeto —
    alterar um atributo aqui é visto por todos eles.

    `LLAMA_CPP_NGL` é o único ajuste que depende do perfil de hardware
    (ADR-0002): o próprio default do Surya (99, "tudo na GPU") é exatamente
    o que a máquina canônica (RTX 5070 Ti, CUDA real) quer, então "ainda no
    default" não serve para distinguir "ninguém configurou" de "a máquina
    canônica quer isto mesmo". Por isso usa uma variável de ambiente própria
    do projeto (`PDF_EXTRACTOR_LLAMA_NGL`, default "0" — seguro para GPU
    integrada via Vulkan ou para CPU pura), não a leitura nativa do Surya.

    **Um documento por processo depois da passada de descrição** (decisão do
    usuário, 2026-12-08, achado da revisão do item 11 da Fase 3). A passada
    de descrição (`descricao.configurar_ambiente_descricao`) aponta o
    `settings` para o modelo do VLM e para o servidor que ele sobe, depois
    de parar o servidor de OCR; esta configuração é idempotente e não a
    desfaz. Um segundo documento no mesmo processo mandaria os pedidos de
    OCR ao servidor parado — tudo viraria marcador de falha —, ou, com um
    `RecognitionPredictor` novo, ao modelo do VLM, sem falha nenhuma: texto
    errado em silêncio. Por isso, com o `settings` apontado para o modelo de
    descrição, isto levanta `RuntimeError` (`verificar_ambiente_do_ocr`)
    antes de qualquer efeito, a cada chamada (inclusive com o ambiente já
    configurado, porque `ocr_pagina` a chama por página); os orquestradores
    fazem a mesma verificação antes, no começo. O teste é sobre o estado que estraga o OCR, não sobre
    a contagem de chamadas: um primeiro documento sem imagem a descrever não
    troca nada, e o segundo roda certo. Voltar do VLM ao OCR no mesmo
    processo (refazer este ambiente, parar o servidor de descrição, largar a
    conexão guardada) é pendência da camada de lote, e precisa de validação
    com o servidor real.

    **O processo novo** (decisão do usuário, 2026-12-10, achado da revisão
    das decisões de 2026-12-08): o servidor do VLM que o documento anterior
    subiu continua de pé depois do processo (`SURYA_INFERENCE_KEEP_ALIVE`),
    e o Surya recusaria anexar o OCR a ele. A primeira configuração do
    processo derruba o servidor `llamacpp` cuja sentinela registra outro
    modelo (`descricao.parar_servidor_llamacpp_de_outro_modelo`), como a
    configuração da descrição já fazia do lado dela; o de OCR que um
    processo anterior deixou de pé fica, e é reaproveitado.
    """
    global _ambiente_configurado
    verificar_ambiente_do_ocr()
    if _ambiente_configurado:
        return

    # Primeiro, antes de qualquer efeito: o número de tentativas das falhas
    # depende do cliente do Surya, e uma versão que mudou é recusada aqui, não
    # depois de mexer no ambiente (`fase2/cliente_surya.py`).
    verificar_cliente_surya()

    # O servidor do VLM que um processo anterior deixou de pé: com outro
    # modelo, o Surya recusaria anexar o OCR a ele.
    parar_servidor_llamacpp_de_outro_modelo(settings.SURYA_MODEL_CHECKPOINT)

    settings.LLAMA_CPP_NGL = int(os.environ.get("PDF_EXTRACTOR_LLAMA_NGL", "0"))

    # Não depende de perfil de hardware — corrige um comportamento do
    # modelo/servidor, não da GPU. Sempre aplicado.
    settings.LLAMA_CPP_NO_MMPROJ_OFFLOAD = True

    extra_args_existentes = settings.LLAMA_CPP_EXTRA_ARGS or ""
    if "--image-min-tokens" not in extra_args_existentes:
        settings.LLAMA_CPP_EXTRA_ARGS = (
            f"{extra_args_existentes} --image-min-tokens 1024".strip()
        )

    # CRÍTICO: >1 contaminou o KV-cache entre requisições e devolveu lixo a
    # partir da segunda chamada, silenciosamente (sem erro). Só suba isto
    # depois de revalidar — o bug pode não ser específico desta máquina.
    if settings.SURYA_INFERENCE_PARALLEL is None:
        settings.SURYA_INFERENCE_PARALLEL = 1

    if settings.SURYA_INFERENCE_BACKEND is None:
        settings.SURYA_INFERENCE_BACKEND = "llamacpp"

    # Evita recarregar ~1,2 GB de modelo a cada página de um lote.
    settings.SURYA_INFERENCE_KEEP_ALIVE = True

    settings.SURYA_FULLPAGE_REGEN = True
    _capar_rodadas_de_regeneracao(RODADAS_DE_REGENERACAO)

    _ambiente_configurado = True


@dataclass(frozen=True)
class BlocoOCR:
    """Um bloco do OCR de página inteira, já em pontos.

    Nunca pixels: mesma decisão já fechada na Fase 1 (`deteccao_visual.py`)
    de que a conversão pixel→ponto acontece na borda onde a leitura de um
    motor entra no sistema — Fases 2 e 3 nunca lidam com pixel.

    `conteudo` é HTML (`<h2>`, `<ul>`, `<b>`...), como todo texto da Fase 2;
    `None` para bloco sem conteúdo — pulado (`skipped=True`, ex. `Picture`,
    que segue para o VLM de descrição no item 6), que voltou vazio, ou com
    falha.

    `falha` é a falha que o bloco gerou (erro ou loop), a mesma instância
    que `ResultadoOCRPagina.falhas` lista; `None` em bloco sem falha. Fica
    no bloco, e não só na lista da página, para a reconciliação (item 5)
    saber qual bloco falhou e passar a falha aos objetos sob ele (frente A4
    da reabertura, 2026-11-17) — casar falha e bloco pela bbox funcionaria
    hoje por acidente (as duas saem da mesma conversão), mas seria um
    acoplamento invisível.
    """

    bbox: BoundingBox
    rotulo: str
    conteudo: str | None
    skipped: bool
    falha: FalhaRegistrada | None = None

    def __post_init__(self) -> None:
        # Bloco com falha não tem leitura: se tivesse conteúdo, a reconciliação
        # o usaria na primeira passada e mandaria a falha só para a lista.
        if self.falha is not None and (self.conteudo is not None or self.skipped):
            raise ValueError(
                "bloco com falha não tem conteúdo nem é pulado "
                f"(rótulo {self.rotulo!r}, conteudo={self.conteudo is not None}, skipped={self.skipped})"
            )


@dataclass(frozen=True)
class ResultadoOCRPagina:
    """Saída de `ocr_pagina`: os blocos lidos, cada um com a falha que
    sobrou depois de todo o retry interno do Surya, e a falha da página
    inteira, quando o OCR a devolveu sem bloco nenhum sem ela estar em
    branco (ver `ocr_pagina`).

    `falhas` é derivada — a de cada bloco, na ordem dos blocos, e a da
    página —, para não haver duas listas a manter iguais. Falha de página
    só existe em página sem bloco: com bloco, a falha é do bloco.
    """

    blocos: tuple[BlocoOCR, ...]
    falha_da_pagina: FalhaRegistrada | None = None

    def __post_init__(self) -> None:
        if self.falha_da_pagina is not None and self.blocos:
            raise ValueError(
                "falha de página só existe em página sem bloco "
                f"(recebidos {len(self.blocos)} blocos)"
            )

    @property
    def falhas(self) -> tuple[FalhaRegistrada, ...]:
        falhas_dos_blocos = tuple(bloco.falha for bloco in self.blocos if bloco.falha is not None)
        if self.falha_da_pagina is None:
            return falhas_dos_blocos
        return (*falhas_dos_blocos, self.falha_da_pagina)


def _pixels_para_pontos(bbox_pixels: list[float], dpi: int) -> BoundingBox:
    fator = 72.0 / dpi
    x0, y0, x1, y1 = bbox_pixels
    return BoundingBox(x0 * fator, y0 * fator, x1 * fator, y1 * fator)


def _texto_para_o_detector_de_loop(conteudo: str) -> str:
    """O texto do bloco em que se procura loop além do HTML: sem tags, com
    as entidades resolvidas, sem espaço em branco nenhum, e sem o que não é
    letra nem dígito no fim.

    Por quê (frente A4 da reabertura, decisão do usuário em 2026-11-16, com
    a medição em `docs/validacao/fase2-reabertura-A4-propagacao.md`): o
    `detect_repeat_token` do Surya só olha o fim do texto, e o fim do HTML
    de um bloco é sempre uma tag de fechamento — um loop fechado por tag
    (`<p>1717…17</p>`, um item de lista repetido dentro de `</li></ul>`,
    uma linha de tabela repetida) passava como texto válido. Sem as tags, o
    loop fica no fim.

    - **Sem espaço em branco:** o HTML real do OCR tem quebra de linha entre
      as tags; sem elas, uma linha de cronograma com "X" em doze meses vira
      "\\nX" doze vezes, e uma unidade de dois caracteres repetida mais de
      dez vezes já é loop para o detector (medido com a tabela real da p.47
      do manual). Juntando tudo, os doze "X" são uma unidade de um
      caractere, que precisa de mais de dezesseis. O loop de verdade não
      depende de espaço para ser visto.
    - **Sem o que não é letra nem dígito no fim:** linha de assinatura de
      sublinhados e pontilhado de sumário no fim do bloco são conteúdo, e
      uma sequência de dezessete caracteres iguais já é loop. Um loop cuja
      unidade tem letra ou dígito continua periódico depois de perder a
      pontuação do fim — perde no máximo uma repetição.

    **Falsos positivos que continuam, declarados** — o mesmo valor repetido
    no fim do bloco, o bastante para o limiar do pacote
    (`int(4 * (1 + 3 / n))` repetições a mais, para uma unidade de `n`
    caracteres contados sem espaço): mais de dezesseis para um caractere,
    mais de dez para dois, oito para uma unidade de três, sete para quatro,
    seis para cinco ou seis, cinco para sete a doze, e quatro a partir de
    treze. Exemplos medidos na revisão da frente A4: vinte e quatro "X"
    numa linha; "Total" seguido de oito "0,00"; nove "Sim"; sete
    "R$ 0,00"; seis itens "( ) Sim ( ) Não"; cinco linhas "Assinatura do
    fiscal"; linhas idênticas no fim de uma tabela (um modelo sem
    numeração) — que só pela repetição não se distinguem de uma linha de
    tabela em loop. O bloco inteiro vira `LOOP` e o conteúdo sai. A classe
    é custo de olhar o texto sem tags (o fim do HTML, a tag de fechamento,
    protegia esses blocos), não desta junção: as outras variantes medidas
    disparam nos mesmos casos. No corpus real (58 páginas, 715 blocos com
    HTML, 2026-11-16) nenhum bloco dispara.

    **Falsos negativos, declarados:** loop no meio do bloco, com texto
    normal depois (o detector é o do pacote, que só olha o fim); e loop
    fechado por tag cuja unidade não tem letra nem dígito — pontuação,
    `&nbsp;`, `<br/>`, células ou tags vazias —, que a guarda esvazia e o
    detector sobre o HTML não vê, porque o fim é a tag de fechamento.
    """
    texto = "".join(unescape(_TAG_HTML.sub("", conteudo)).split())
    return _SEM_LETRA_NEM_DIGITO_NO_FIM.sub("", texto)


def ocr_pagina(
    imagem: Image.Image,
    numero_pagina: int,
    recognition_predictor: RecognitionPredictor,
    dpi: int = DPI_OCR,
) -> ResultadoOCRPagina:
    """Roda o OCR de página inteira sobre uma página já rasterizada a `dpi`.

    `recognition_predictor` é recebido já instanciado, não criado aqui —
    mesmo padrão de `detectar_texto_visual` na Fase 1: carregar o modelo é
    a parte mais lenta, então quem processa várias páginas cria o
    predictor uma vez e reaproveita entre chamadas.

    Não há retry aqui (ver docstring do módulo). O que resta depois de todo
    o retry interno do Surya é tratado como estado final: bloco com
    `error=True` vira `FalhaRegistrada(ERRO_FERRAMENTA)`; bloco em loop de
    repetição pelo `detect_repeat_token` vira `FalhaRegistrada(LOOP)` e seu
    conteúdo não é propagado como válido. A falha fica no próprio bloco
    (`BlocoOCR.falha`), para a reconciliação passá-la aos objetos sob ele.
    O Surya não filtra o loop por completo: o modo página inteira recusa
    uma saída em loop pelo detector dele (`_detect_repeat_loop`) e regenera,
    e o modo bloco entrega o que o cliente devolveu, mesmo em loop.

    **Loop em dois textos (frente A4 da reabertura, 2026-11-17):** o HTML do
    bloco, como sempre — pega a saída truncada no meio do loop, inclusive
    tags vazias repetidas, que sem as tags não deixariam nada —, **ou** o
    texto sem tags de `_texto_para_o_detector_de_loop` — pega o loop fechado
    por tag (`<p>1717…17</p>`, item de lista ou linha de tabela repetidos),
    que até então passava pelos dois detectores, o nosso e o do Surya,
    porque os dois só olham o fim do texto e o fim do HTML é a tag de
    fechamento (achado da revisão da frente E). A mensagem diz qual dos
    dois disparou. Os falsos positivos que sobram e o loop no meio do bloco
    estão na docstring de `_texto_para_o_detector_de_loop`.

    **Página sem bloco nenhum que não está em branco** vira a falha da
    página (`ResultadoOCRPagina.falha_da_pagina`, `ERRO_FERRAMENTA`). É o
    que o Surya devolve com o servidor em erro persistente (timeout que se
    repete, servidor travado): o modo página inteira desiste, o layout do
    modo bloco também falha e devolve zero caixas, e a página volta sem
    bloco e sem erro — indistinguível, pelo resultado, de uma página em
    branco (achado da revisão da frente D). "Em branco" é o critério do
    próprio pacote, `is_blank_region`, o mesmo com que `_full_page_ocr`
    aceita uma página vazia como resultado válido; sem constante nossa.
    O critério é de pixels — mais de 99% quase brancos, ou cor uniforme —,
    e uma página com um título só ou um parágrafo de três linhas passa por
    em branco (medido na revisão da frente A4). Por isso ele não é a
    palavra final: a reconciliação (item 5) trata como falha de página
    também a página sem bloco de que a Fase 1 mandou objetos ao OCR, prova
    mais forte de que ela tem conteúdo (decisão do usuário, 2026-11-24).
    Nenhuma página do corpus real volta sem bloco (2026-11-16), e nenhuma
    das 90 páginas do corpus está em branco pelo critério do Surya.

    `tentativas` (definição em `fase2/cliente_surya.py`): o erro só nasce
    no modo bloco, que herda o `error` do cliente para o pedido daquele
    bloco, e o cliente só devolve erro no teto das repetições — o número é
    exato, `geracoes_por_pedido()`. O loop pode vir de um bloco do
    resultado de página inteira (gerações e rodadas da página não
    observáveis) ou do modo bloco, e o `BlockOCRResult` não diz de qual —
    `None`. Até 2026-11-13 os dois gravavam `RODADAS_DE_REGENERACAO`, que
    conta rodadas de página, não gerações. A falha da página também é
    `None`: as gerações da página, do layout e dos blocos não são
    observáveis.

    `VAZIO` não nasce aqui: página genuinamente em branco não é falha, e
    "este objeto devia ter tido conteúdo e não teve" só é decidível no item
    5, que sabe o que a classificação esperava.
    """
    configurar_ambiente_ocr()

    resultado = recognition_predictor([imagem], full_page=True)[0]

    blocos: list[BlocoOCR] = []

    for bloco in resultado.blocks:
        bbox = _pixels_para_pontos(bloco.bbox, dpi)
        conteudo = bloco.html if bloco.html else None
        falha = None

        if bloco.error:
            falha = FalhaRegistrada(
                tipo=TipoFalha.ERRO_FERRAMENTA,
                tentativas=geracoes_por_pedido(),
                pagina=numero_pagina,
                bbox=bbox,
                mensagem=f"bloco '{bloco.label}' retornou com error=True",
            )
        elif conteudo and detect_repeat_token(conteudo):
            falha = FalhaRegistrada(
                tipo=TipoFalha.LOOP,
                tentativas=None,
                pagina=numero_pagina,
                bbox=bbox,
                mensagem=f"HTML do bloco '{bloco.label}' em loop de repetição",
            )
        elif conteudo and (texto := _texto_para_o_detector_de_loop(conteudo)) and detect_repeat_token(texto):
            falha = FalhaRegistrada(
                tipo=TipoFalha.LOOP,
                tentativas=None,
                pagina=numero_pagina,
                bbox=bbox,
                mensagem=f"texto do bloco '{bloco.label}', sem as tags, em loop de repetição",
            )

        blocos.append(
            BlocoOCR(
                bbox=bbox,
                rotulo=bloco.label,
                conteudo=None if falha is not None else conteudo,
                skipped=bloco.skipped,
                falha=falha,
            )
        )

    falha_da_pagina = None
    if not blocos and not is_blank_region(imagem):
        largura, altura = imagem.size
        falha_da_pagina = FalhaRegistrada(
            tipo=TipoFalha.ERRO_FERRAMENTA,
            tentativas=None,
            pagina=numero_pagina,
            bbox=_pixels_para_pontos([0, 0, largura, altura], dpi),
            mensagem="o OCR devolveu a página sem nenhum bloco, e ela não está em branco",
        )

    return ResultadoOCRPagina(blocos=tuple(blocos), falha_da_pagina=falha_da_pagina)
