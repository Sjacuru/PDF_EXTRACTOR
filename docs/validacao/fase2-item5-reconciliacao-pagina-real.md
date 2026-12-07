# Validação real do item 5 — `reconciliar_pagina()` contra o manual

- **Documento:** `Manual CGM - Gestão e Fisc de Contratos 2023.pdf`, páginas 40 (Anexo D, tabela mesclada) e 47 (Cronograma, tabela cortada na borda direita)
- **Pipeline exercitado:** Fase 1 completa (introspecção nativa + detecção visual + fusão) → `classificar_pagina` → `reconstruir_tabela` → `ocr_pagina` real (servidor `llama-server` de verdade, não mock) → `reconciliar_pagina`
- **Máquina:** notebook de desenvolvimento, CPU pura (Intel Core Ultra 5 125H, sem CUDA), GPU integrada não usada pelo motor de OCR (`ngl=0`)

> Artefato de inspeção humana. NÃO é golden-file — não há gabarito aprovado.

---

## Tempo por sub-etapa (pedido do usuário, para decisão de arquitetura)

| Página | Fase 1 (introspecção+detecção+fusão) | Classificação+tabela | **OCR página inteira** | Reconciliação | **Total** |
|---|---|---|---|---|---|
| 40 | ~11,9s | ~0,0s | **213,4s** | ~0,0s | **225,4s** |
| 47 | ~3,0s | ~0,1s | **808,9s** | ~0,0s | **812,2s** |

O OCR domina >94% do tempo em ambas as páginas; todo o resto do pipeline (Fase 1 inteira + classificação + reconstrução de grade + reconciliação) soma menos de 12s por página. A diferença de 3,8× entre as páginas é densidade de conteúdo, não anomalia — nenhuma tentativa esbarrou em timeout (`SURYA_INFERENCE_TIMEOUT_SECONDS` elevado a 3600s só nesta validação; ver nota abaixo).

**Variância observada em reexecução:** uma segunda rodada da página 47 (depois da correção do bug abaixo) levou 2705,4s — a rodada gulosa não convergiu de primeira e precisou da regeneração completa. Variação normal de amostragem em CPU, não regressão.

**Achado de timeout, corrigido só nesta validação:** o timeout padrão do Surya (`SURYA_INFERENCE_TIMEOUT_SECONDS=600s`) é curto demais para páginas densas em CPU — a decodificação de até `max_tokens=12288` a ~9,5 tok/s pode passar de 1300s. Pior: `chat_completions_batch` tem `max_retries=3` interno (não configurável), em cima das rodadas de regeneração já capadas em 2 — pior caso, 2×4×600s ≈ 80 min só de timeout antes do fallback a modo bloco. Elevado para 3600s só neste script de validação; **não alterado em `fase2/ocr.py`** — ainda sem evidência de que a máquina canônica (GPU) precise do mesmo ajuste.

> Nota (2026-11-13, frente E da reabertura da Fase 2): o pior caso acima não contava os reenvios HTTP da biblioteca `openai` (até dois por geração, cada um com o próprio timeout). Conferido contra o pacote: 2 × 4 × 3 × 600 s ≈ 4 h por página antes do modo bloco; ver `docs/validacao/fase2-reabertura-E-tentativas.md`.

**Lacuna em aberto:** esta validação não exercitou o modo bloco (full-page teve sucesso em toda tentativa computada até o fim) — o único dado de modo bloco disponível é o do item 4 (página simples, ~17,3s/bloco).

---

## Conteúdo — página 40 (Anexo D)

Tabela reconstruída: **21×7**, **8 células com conteúdo**, 73 vazias, 0 regiões órfãs.

```
[0,0] colspan=7 rowspan=1: <p>Mapa consolidado de ocorrências da execução do contrato</p>
[1,0] colspan=7 rowspan=1: <p>Contrato n°:</p>
[2,0] colspan=7 rowspan=1: <p>Processo de contratação:</p>
[3,0] colspan=1 rowspan=1: <p>Data da  ocorrência</p>
[3,1] colspan=1 rowspan=1: <p>Natureza (Técnica  ou Administrativa)</p>
[3,2] colspan=1 rowspan=1: <p>Descrição da  ocorrência</p>
[3,3] colspan=1 rowspan=1: <p>Providências adotadas  pelo órgão/entidade</p>
[3,4] colspan=1 rowspan=1: <p>Providências  adotadas  pela empresa</p>
```

As 73 células vazias são as linhas de dados do formulário (preenchimento manual) — estado esperado, não falha.

**1 falha `VAZIO` real:** objeto pequeno no topo da página (bbox `y=14–27`) roteado para `ABSORVIDO_OCR` sem nenhum bloco do OCR de página inteira cobrindo a região — mecanismo do item 5 funcionando como projetado (falha visível, não perda silenciosa).

## Conteúdo — página 47 (Cronograma)

Tabela reconstruída: **14×13**, **2 células com conteúdo** (título mesclado + "Processo:"), 145 vazias, **1 região órfã** — bate com o `'D'` truncado de "Dezembro" já mapeado no item 3 (`orfaos = [(728.5, 195.8, 744.7, 427.7)]`).

---

## Bug real encontrado e corrigido: bloco `Table` do OCR vazando para fora da estrutura

Ao investigar o que aconteceu com a região órfã do `'D'`, o dump completo dos objetos finais da página 47 mostrou **dois objetos com 2361 caracteres idênticos** — o HTML inteiro da tabela (`<table>...</table>`, devolvido pelo bloco `Table` do OCR de página inteira), um bbox vindo da união de glifos absorvidos e outro sendo a própria "região órfã".

**Causa:** o DAN-0006 já tinha decidido que o bloco `Table` do OCR nunca deveria virar conteúdo (a grade geométrica do item 3 é a fonte de verdade), mas o código só filtrava blocos `skipped` (Picture/Figure/etc.) — `"Table"` não é `skipped` pelo Surya, então passava normal por `_consolidar_absorvidos` e `_orfaos_para_objetos`. Como a bbox do bloco `Table` cobre a tabela **inteira**, qualquer objeto ou região órfã que caísse dentro dela "casava" por sobreposição trivial e herdava o HTML inteiro.

A imagem abaixo (recorte real da página 47) mostra o descompasso: a caixa **vermelha** é a bbox do bloco `Table` (2361 caracteres); a caixa **azul** é a região órfã de verdade (~16pt, só a coluna "D" cortada). A azul está inteiramente contida na vermelha — daí a sobreposição trivial.

![Bloco Table do OCR (vermelho) vs. região órfã real (azul), página 47](assets/fase2-item5-pagina47-bloco-table-vs-orfao.png)

**Correção:** `ROTULOS_IGNORADOS_NA_RECONCILIACAO = {"Table"}` em `reconciliacao.py`, aplicado tanto em `_consolidar_absorvidos` quanto em `_orfaos_para_objetos` — extensão direta do que o DAN-0006 já tinha decidido, só fechando a lacuna de onde o descarte não estava implementado. Dois testes de regressão adicionados (`test_bloco_table_nao_absorve_objeto_que_cai_dentro_dele`, `test_regiao_orfa_nao_herda_bloco_table_inteiro`).

**Revalidado contra a mesma página real após a correção:** nenhum dos 40 objetos finais carrega mais o HTML da tabela inteira; a região órfã fica genuinamente sem objeto (perda já aceita pelo DAN-0006, e bem melhor que conteúdo errado); 6 objetos que antes eram "absorvidos" pela bbox gigante do bloco `Table` por acidente agora corretamente viram falha `VAZIO`.
