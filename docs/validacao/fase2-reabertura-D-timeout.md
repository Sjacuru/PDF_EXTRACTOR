# Validação da frente D da reabertura da Fase 2 — `TipoFalha.TIMEOUT` e `merece_retry` removidos

- **Data:** 2026-11-11
- **Módulos:** `src/pdf_extractor/modelos.py` (`TipoFalha`, modelo compartilhado pelas três fases) e `src/pdf_extractor/fase3/serializacao.py` (`_motivo`, marcador de falha do item 10 da Fase 3)
- **Script:** `scripts/validar_reabertura_fase2.py D` — sem PDF nem modelo
- **Origem:** frente 3 das oito da reabertura da Fase 2 que precede o item 11 da Fase 3 (anatomia aprovada em 2026-11-05); a validação do item 10 da Fase 3 (`fase3-item10-marcador-falha.md`) mostrou que `TIMEOUT` não tinha produtor.

> Artefato de inspeção humana. NÃO é golden-file.

## O que foi lido antes de desenhar

- **Cliente do Surya** (`surya/inference/backends/openai_client.py`, pacote instalado): `_generate_one` captura qualquer exceção, inclusive o timeout da biblioteca `openai`, e devolve `error=True`; `_should_retry` repete erro e loop até `max_retries=3` (o backend `llamacpp.py` não muda o padrão) e nunca o vazio. A causa "tempo" não chega a nós.
- **Produtores e leitores:** nenhum código grava `TIMEOUT`; nenhum código de produção lê `merece_retry` (só dois testes). Nenhum golden-file, pickle ou saída de script contém o valor; os scripts só citam `SURYA_INFERENCE_TIMEOUT_SECONDS`, uma configuração do Surya.

## Decisão (usuário, 2026-11-11)

A anatomia aprovou preservar na docstring de `TipoFalha` o contrato "só loop é transitório, vazio é resposta determinada". A frase seria falsa para `ERRO_FERRAMENTA`, que agora leva o timeout esgotado e também é repetido pelo cliente do Surya. Aprovada no lugar: vazio é resposta determinada e não se repete; loop e erro são repetidos pelo Surya, e o que chega já é o estado depois das repetições, sem camada nossa por cima; `ERRO_FERRAMENTA` é o tipo genérico, passageiro ou não. A docstring guarda o histórico do valor (por que entrou, por que saiu, quando voltaria); sem DAN novo, precedente DAN-0005.

## Resultado

- **Parte D** (abaixo): os quatro valores restantes, cada um com produtor em `src/` e com a frase do marcador; zero referências a `TIMEOUT` ou a `merece_retry` em `src/`, `tests/` e `scripts/`.
- **`scripts/validar_serializacao.py`** (todo o HTML real registrado, até o Markdown): idêntico antes e depois, salvo a linha de tempo de execução.
- **Suíte:** 592/592, golden-files das Fases 1 e 2 intactos. Saíram os dois testes de `merece_retry`; entraram `test_tipo_falha_tem_so_os_valores_revistos` (fotografia dos valores, com o produtor de cada um na docstring) e `test_tipo_sem_frase_e_recusado`.

## Revisão adversarial (mesmo dia)

Um agente independente: conformidade com o desenho, cada afirmação das docstrings contra o pacote instalado (sondas com cliente e gerenciador falsos, e com o cliente real contra um socket mudo), busca de leitores esquecidos (inclusive construção por string, golden-files e artefatos) e 14 mutantes. Nada grave; a remoção se sustenta. Aplicados:

- **Médio — o OCR não grava o timeout como `ERRO_FERRAMENTA` em geral.** Vale para o VLM e, no OCR, só para um bloco do modo bloco. Com o servidor em erro persistente, o layout do modo bloco também falha (`LayoutPredictor` devolve zero caixas quando `out.error`), e `ocr_pagina` recebe uma página sem bloco nenhum e sem erro (0 blocos, 0 falhas, confirmado com gerenciador falso). Ela não distingue isso de uma página em branco, e os objetos da página viram `VAZIO` na reconciliação, com a mensagem "nenhum bloco cobriu", falsa. Docstring corrigida; o caso é anterior a esta frente e fica registrado para a frente A4 (falha do bloco do OCR propagada).
- **Menores, de texto:** o modo página inteira do Surya repete também a saída vazia de página que não está em branco (o cliente não); o parágrafo de `LOOP` dizia que o pacote não aplica `detect_repeat_token`, mas o cliente o usa para decidir repetir — o que vale é que o loop final sai com `error=False`; os reenvios de conexão da biblioteca `openai` (mais dois por geração) mencionados, o número de tentativas é da frente E; a docstring de `marcador_de_falha` dizia "ferramenta" onde o código diz "inferência" (anterior a esta frente).
- **Menores, de teste:** o teste novo prometia conferir produtores e só fotografa os valores — renomeado; o `ValueError` de `_motivo` para tipo sem frase não tinha teste (o mutante que o trocava por texto sobrevivia) — teste novo, o mutante morre.
- **Parte D:** a docstring prometia "toda construção de `FalhaRegistrada`"; o varredor só vê a forma escrita hoje (alias de import, `TipoFalha("valor")`, `getattr`, `**kwargs`, `dataclasses.replace` e tipo por variável escapam — nenhum existe hoje). Declarado, com o aviso de que o produtor da frente A4, com o tipo vindo do bloco, não aparecerá; cabeçalho fixo "sem TIMEOUT" trocado por um neutro.
- **Aceito:** recolocar `merece_retry` como código morto passa na suíte; só a Parte D o mostra.

Mutantes (numa cópia de `src/` no scratchpad): `TIMEOUT` de volta, com ou sem frase, morre; frase removida de cada um dos quatro tipos, morre; três quebras do plural, morrem; `LOOP` renomeado, morre; produtor de `SERVIDOR_INDISPONIVEL` ou de `LOOP` do VLM removido, morre na suíte (testes do orquestrador e da descrição); `ValueError` de `_motivo` trocado por texto, morre depois do teste novo; `merece_retry` de volta, sobrevive (aceito).

## Saída do script — Parte D

```text
==============================================================================
PARTE D — TipoFalha: valores, produtores e frase do marcador (modelo compartilhado)
==============================================================================
Valores de TipoFalha: LOOP, VAZIO, ERRO_FERRAMENTA, SERVIDOR_INDISPONIVEL
TipoFalha.LOOP tem merece_retry: False

Por valor: produtores em src/ (construção de FalhaRegistrada), outras referências e a frase do marcador:

  LOOP
    produz: src/pdf_extractor/fase2/descricao.py:336 (descrever_pagina)
    produz: src/pdf_extractor/fase2/ocr.py:223 (ocr_pagina)
    outras referências (consumidores, testes, scripts): 11
    marcador: *[Conteúdo não extraído — ferramenta entrou em loop de repetição após 2 tentativas]*

  VAZIO
    produz: src/pdf_extractor/fase2/descricao.py:348 (descrever_pagina)
    produz: src/pdf_extractor/fase2/reconciliacao.py:341 (_consolidar_absorvidos)
    outras referências (consumidores, testes, scripts): 21
    marcador: *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

  ERRO_FERRAMENTA
    produz: src/pdf_extractor/fase2/descricao.py:322 (descrever_pagina)
    produz: src/pdf_extractor/fase2/ocr.py:212 (ocr_pagina)
    outras referências (consumidores, testes, scripts): 7
    marcador: *[Conteúdo não extraído — erro da ferramenta: mensagem do produtor]*

  SERVIDOR_INDISPONIVEL
    produz: src/pdf_extractor/fase2/orquestrador.py:53 (_falha_servidor_indisponivel)
    outras referências (consumidores, testes, scripts): 10
    marcador: *[Conteúdo não extraído — servidor de OCR indisponível]*

Referências a nome que TipoFalha não tem, ou a merece_retry: 0
```
