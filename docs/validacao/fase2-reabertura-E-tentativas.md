# Validação da frente E da reabertura da Fase 2 — número real de tentativas

- **Data:** 2026-11-13
- **Módulos:** `src/pdf_extractor/fase2/cliente_surya.py` (novo), `src/pdf_extractor/modelos.py` (`FalhaRegistrada.tentativas: int | None`), `fase2/ocr.py` (item 4), `fase2/descricao.py` (item 6), `fase2/reconciliacao.py` (item 5), `fase2/orquestrador.py` (item 7) e `fase3/serializacao.py` (marcador de falha, item 10 da Fase 3)
- **Script:** `scripts/validar_reabertura_fase2.py E` — sem PDF nem modelo: o `chat_completions_batch` e o `RecognitionPredictor` reais do Surya, com um cliente OpenAI roteirizado no lugar do servidor
- **Origem:** frente 4 das oito da reabertura da Fase 2 que precede o item 11 da Fase 3 (anatomia aprovada em 2026-11-05); achado da revisão do item 10 da Fase 3 — o `N` de "após N tentativa(s)" era o número que o produtor gravava, e estava errado.

> Artefato de inspeção humana. NÃO é golden-file.

## O que foi lido antes de desenhar

- **Cliente do Surya** (`surya/inference/backends/openai_client.py`): o laço `while _should_retry(resultado, repeticoes, max_retries)` repete erro e loop (pelo `detect_repeat_token` sobre a resposta crua) até `max_retries=3`, e nunca a resposta vazia; não devolve quantas gerações fez. Saída final que ainda pediria repetição só sai no teto: exatamente `1 + max_retries` = 4 gerações.
- **OCR:** `BlockOCRResult.error=True` só nasce no modo bloco, que herda o `error` do pedido daquele bloco; o OCR gravava `RODADAS_DE_REGENERACAO` (2), que conta rodadas de página. O loop pode vir de um bloco do resultado de página inteira, cujas gerações não são observáveis.
- **Divergência de critério:** o VLM testa loop sobre a resposta sem os espaços das pontas, o cliente sobre a resposta crua. Vinte "a" e uma quebra de linha são loop para o VLM e não para o cliente, que não repetiu.
- **Reenvios HTTP:** o `OpenAI()` que o backend cria repete cada geração até duas vezes (timeout, conexão, 408, 409, 429, 5xx), por baixo do cliente do Surya.

## Decisões (usuário, 2026-11-13)

Desenho da anatomia, com dois refinamentos aprovados: (1) o número sai do critério do próprio cliente (`_should_retry` sobre a saída final, sem o teto) — exato quando ele ainda repetiria, `None` quando não; a anatomia previa gravar sempre 4 no loop do VLM, o que seria falso no caso dos vinte "a"; (2) um módulo novo, `fase2/cliente_surya.py`, com a verificação do pacote, `geracoes_por_pedido()` e `tentativas_da_saida()`, compartilhado pelo OCR e pelo VLM. Uma tentativa é uma geração pedida pelo cliente no pedido que produziu o resultado registrado, sem os reenvios HTTP; `None` é valor final ("não observável" ou "não se aplica").

| Produtor | Antes | Depois |
|---|---|---|
| VLM, erro | 1 | 4 |
| VLM, loop | 1 | 4 se o cliente também o vê como loop; senão `None` |
| VLM, vazio | 1 | `None`; 4 se era só de espaços que o cliente viu como loop |
| OCR, erro de bloco | 2 (rodadas de página) | 4 (gerações do pedido do bloco) |
| OCR, loop | 2 | `None` |
| Reconciliação, `VAZIO` | 1 | `None` |
| Orquestrador, servidor indisponível | 1 | `None` |

O marcador de `LOOP` do item 10 da Fase 3 sai sem "após N tentativa(s)" quando o número é `None`.

## Resultado

- **Parte E** (abaixo): nos sete roteiros do VLM, o número gravado é sempre o de gerações feitas pelo cliente real, e `None` aparece só onde o número não é dedutível da saída final. No OCR, pelo `RecognitionPredictor` real: o erro do bloco vem depois de 8 gerações de página, 1 de layout e 4 do bloco, e a falha grava 4.
- **`scripts/validar_serializacao.py`:** idêntico antes e depois, salvo a linha de tempo de execução (o marcador de `VAZIO` e de servidor indisponível não mostra o número).
- **Suíte:** 622/622, golden-files das Fases 1 e 2 intactos (nenhum mostra `tentativas`).

## Revisão adversarial (mesmo dia)

Um agente independente (a primeira execução travou por inatividade e foi retomada), com sondas contra o pacote instalado — o `chat_completions_batch` real sob 7.519 roteiros aleatórios de erro, vazio, texto, loop e espaços, em lotes de 1 a 4 e com 1 a 8 trabalhadores, sem nenhuma divergência entre o número derivado e as gerações feitas; o `RecognitionPredictor` real com um gerenciador falso; o `OpenAI()` real contra um socket mudo (12 requisições HTTP para um pedido: 4 gerações × 3) — e 25 mutantes. Nada grave. Aplicados:

- **Médio — a docstring de `ocr_pagina` prometia uma proteção que o detector não dá.** O `detect_repeat_token` e o `_detect_repeat_loop` do Surya só olham o fim do texto: um loop fechado por tag (`<p>1717…</p>`) não é pego por nenhum dos dois, a página é aceita depois de 4 gerações e o lixo segue como texto de OCR válido, sem falha (roteiro 3 do OCR, abaixo). Anterior à frente E; a docstring passou a declarar o limite, e aplicar o detector ao texto sem tags ficou como decisão do usuário.
- **Menores, de código:** a verificação passou a cobrir os dois backends (o ambiente pode escolher o vLLM) e a identidade da `chat_completions_batch` que o módulo do backend chama (um `functools.partial` rebatido ali escapava ao bytecode); passou a rodar antes de qualquer efeito da configuração (antes, o OCR já tinha mexido no `settings` e o VLM já tinha derrubado o servidor de pé) e de novo a cada número pedido, independente da guarda `_ambiente_configurado` que um script de validação liga por fora; o padrão negativo de `max_retries` ganhou teste (o mutante sobrevivia).
- **Menores, de texto:** "o cliente nunca repete o vazio" é falso para resposta só de espaços (vinte quebras de linha são loop para ele, e o número é exato — teste novo); a definição de tentativa no OCR (o pedido do bloco; as rodadas de página antes dele não entram); o `VAZIO` da reconciliação também cai sob bloco com erro, pulado ou `Table`, cujo número é da frente A4; a docstring do módulo do OCR passou a contar a terceira camada de repetição, os reenvios HTTP.
- **Declarado:** o bytecode só vê `max_retries` por palavra-chave — um teste chama o `generate` real com um espião e confere os argumentos de verdade; o `None` do loop do OCR descarta um número que às vezes existe (modo bloco), mas o `raw` se perde na limpeza do HTML, e o critério sobre o HTML não equivale ao do `raw`.
- **Para o CLAUDE.md:** o pior caso de timeout conferido — 2 rodadas × 4 gerações × 3 requisições × 600 s ≈ 4 h por página de OCR antes do modo bloco; com o servidor mudo, o layout do modo bloco soma ≈ 2 h e a página termina com zero blocos e zero falhas (≈ 6 h); cada bloco e cada imagem somam até 2 h, em sequência (`SURYA_INFERENCE_PARALLEL=1`).

## Saída do script — Parte E

```text
==============================================================================
PARTE E — número real de tentativas (VLM e OCR da Fase 2; marcador do item 10 da Fase 3)
==============================================================================
Cliente do Surya verificado; gerações de um pedido que termina em erro ou loop: 4

(1) VLM — descrever_pagina com o chat_completions_batch real e um cliente roteirizado:

  erro sempre (servidor mudo): 4 geração(ões) feita(s)
    falha ERRO_FERRAMENTA, tentativas gravadas: 4; mensagem: VLM de descrição retornou erro para este recorte
    *[Conteúdo não extraído — erro da ferramenta: VLM de descrição retornou erro para este recorte]*

  loop sempre: 4 geração(ões) feita(s)
    falha LOOP, tentativas gravadas: 4; mensagem: descrição do VLM em loop de repetição
    *[Conteúdo não extraído — ferramenta entrou em loop de repetição após 4 tentativas]*

  erro, depois loop: 4 geração(ões) feita(s)
    falha LOOP, tentativas gravadas: 4; mensagem: descrição do VLM em loop de repetição
    *[Conteúdo não extraído — ferramenta entrou em loop de repetição após 4 tentativas]*

  vazio na primeira: 1 geração(ões) feita(s)
    falha VAZIO, tentativas gravadas: None; mensagem: VLM de descrição devolveu resposta vazia
    *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

  erro, erro, depois vazio: 3 geração(ões) feita(s)
    falha VAZIO, tentativas gravadas: None; mensagem: VLM de descrição devolveu resposta vazia
    *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

  vinte "a" e uma quebra de linha: 1 geração(ões) feita(s)
    falha LOOP, tentativas gravadas: None; mensagem: descrição do VLM em loop de repetição
    *[Conteúdo não extraído — ferramenta entrou em loop de repetição]*

  loop, depois uma descrição aceita: 2 geração(ões) feita(s)
    descrição aceita, sem falha: <p>Uma descrição.</p>

(2) OCR — ocr_pagina com o RecognitionPredictor real, o chat_completions_batch real e um cliente
    roteirizado por tipo de pedido:

  página com erro sempre; layout respondendo; bloco com erro sempre
    gerações por pedido: página inteira 8, layout 1, bloco 4
    blocos devolvidos: 1; falhas: 1
    falha ERRO_FERRAMENTA, tentativas gravadas: 4; mensagem: bloco 'Text' retornou com error=True
    *[Conteúdo não extraído — erro da ferramenta: bloco 'Text' retornou com error=True]*

  página com erro sempre; layout respondendo; bloco em loop sempre
    gerações por pedido: página inteira 8, layout 1, bloco 4
    blocos devolvidos: 1; falhas: 1
    falha LOOP, tentativas gravadas: None; mensagem: HTML do bloco 'Text' em loop de repetição
    *[Conteúdo não extraído — ferramenta entrou em loop de repetição]*

  página aceita com um bloco em loop fechado por tag (limite anterior à frente E)
    gerações por pedido: página inteira 4
    blocos devolvidos: 1; falhas: 0
    conteúdo de OCR aceito: <p>1717171717171717171717171717171717171… (807 caracteres)

  página e layout com erro sempre (servidor mudo; caso registrado para a frente A4)
    gerações por pedido: página inteira 8, layout 4
    blocos devolvidos: 0; falhas: 0

(3) Reconciliação e orquestrador:

  glifo roteado ao OCR sem bloco por cima:
    falha VAZIO, tentativas gravadas: None; mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
    *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

  imagem com o servidor do VLM fora do ar:
    falha SERVIDOR_INDISPONIVEL, tentativas gravadas: None; mensagem: servidor de vlm inacessível
    *[Conteúdo não extraído — servidor de VLM indisponível]*
```
