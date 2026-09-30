# DAN-0006 — Fase 2: Conteúdo de Célula de Tabela Só a Partir de Texto Nativo

**Status:** Active
**ADR Relacionado:** nenhum
**Última atualização:** 2026-08-21

## Contexto

Ao desenhar o item 5 (reconciliação híbrida), verificou-se que `SKIP_OCR_LABELS = {"Figure", "Image", "Diagram", "Blank-Page"}` no Surya — `"Table"` não está na lista, então o OCR de página inteira **não pula** regiões de tabela: devolve um bloco `Table` com seu próprio HTML `<table>`, segmentado pela leitura semântica do VLM.

Esse HTML não é usado. O parser de tabela do item 3 reconstrói a grade por geometria vetorial exata (`colspan`/`rowspan` a partir dos traços) — cruzar essa estrutura com a segmentação de linha/coluna que o VLM "entendeu" no bloco `Table` exigiria resolver alinhamento entre duas estruturas que podem discordar, sobretudo em regiões com mescla. Decisão: **célula de tabela recebe conteúdo só de texto nativo da Fase 1** (objetos `TEXTO_CORRIDO` já extraídos, exatos e gratuitos) que caiam dentro da bbox da célula; o bloco `Table` do OCR é descartado para esse propósito.

Sem evidência de necessidade de resolver o alinhamento: as duas tabelas reais validadas (Anexo D e Cronograma, manual de 48 páginas) têm cabeçalhos e rótulos em texto nativo. O único documento do corpus sem texto nativo (`Cinco_Pag_teste_inicial..pdf`, texto todo em glifo vetorial) não tem tabela nenhuma.

## O que fica silenciosamente perdido

Uma tabela cujo conteúdo de célula fosse **só** glifo vetorial (sem nenhum texto nativo por baixo) teria todas as células vazias — indistinguível de célula legitimamente em branco. As tabelas reais do corpus têm várias linhas propositalmente em branco (preenchimento manual), então "célula vazia" já é um estado esperado e frequente — o que torna esta perda **particularmente silenciosa**, mais parecida com o DAN-0004 (tabela sem bordas) do que com o DAN-0002/0003 (fusão ruidosa, visível).

## Diretrizes Estáveis

- `reconciliar_pagina` (item 5) só cruza célula de tabela contra objetos `TEXTO_CORRIDO` nativos da Fase 1 — nunca contra blocos do OCR de página inteira.
- O bloco `Table` do resultado de `ocr_pagina()`, quando existir sobre uma região já roteada a `PARSER_TABELA`, é ignorado pela reconciliação de tabela (mas ainda pode contar para `orfaos`, se cair fora da grade reconstruída — ver `EstruturaTabela.orfaos`).

## Restrições Conhecidas

- Limitação documentada na docstring de `reconciliacao.py`.
- **Diferente do DAN-0002/0003, mais parecido com o DAN-0004**: a falha é silenciosa (célula vazia é estado esperado no corpus), não ruidosa. Sem sinal de auditoria dedicado nesta versão — ao contrário do DAN-0004, aqui não há um mecanismo barato equivalente a `find_tables(strategy="text")` para levantar suspeita, porque o problema não é "existe tabela sem detectar", é "célula de tabela já detectada ficou vazia por falta de fonte de conteúdo". Um sinal de auditoria possível (contagem de células vazias por tabela vs. total) fica registrado como área adiada, não implementado agora.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Alinhar a estrutura HTML do bloco `Table` do OCR de página inteira com a grade geométrica do item 3, para preencher células sem texto nativo | Sem evidência de necessidade no corpus; problema de alinhamento não trivial (a segmentação do VLM pode discordar da grade geométrica em número de linhas/colunas, sobretudo com mescla) |
| Sinal de auditoria: contagem de células vazias por tabela reconstruída, para distinguir "provavelmente branco de propósito" de "provavelmente devia ter conteúdo" | Precisaria de um limiar (ex. % de células vazias) calibrado contra mais exemplos reais do que os dois hoje disponíveis |

## Não-Objetivos da Fase Atual

- Qualquer parsing do HTML `<table>` que o OCR de página inteira devolve.
- Qualquer heurística de "esta célula vazia é suspeita".

## Gatilhos Futuros

- **Primeira tabela real confirmada no corpus com conteúdo de célula em glifo vetorial ou imagem** (sem texto nativo por baixo) — hoje inexistente nos três documentos de teste.
- **Golden-file revelando o erro** — célula que deveria ter conteúdo e saiu vazia.
- **Ao reabrir:** primeiro considerar o sinal de auditoria (contagem de células vazias) antes de tentar o alinhamento OCR↔grade, que é o problema mais caro dos dois.
