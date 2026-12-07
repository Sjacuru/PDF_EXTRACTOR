# DAN-0011 — Fase 2: Viés Sistemático da Caixa do Bloco do OCR

**Status:** Active
**ADR Relacionado:** (nenhum)
**Última atualização:** 2026-12-01

## Contexto

O OCR de página inteira (item 4 da Fase 2; Surya com backend llama.cpp) devolve, para cada bloco, o HTML lido e uma caixa estimada pelo próprio modelo, em coordenadas normalizadas de 0 a 1000. A reconciliação (item 5 da Fase 2) usa essa caixa para decidir quais objetos da Fase 1 o bloco cobre: os glifos vetoriais que ele reivindica, o texto nativo que ele pode rotular e de que subtrai a sobra, a grade de tabela que um bloco `Table` lê. A geometria final vem sempre da Fase 1; a caixa do bloco só decide quem é de quem — salvo quando não há objeto da Fase 1 sob o bloco, e ela vira a caixa do objeto.

Desde a reabertura do item 5 da Fase 2 (2026-10-08), o projeto tratava essa caixa como estimativa imprecisa do VLM, "deslocada 6–12 pt": foi o motivo de rotular o texto nativo por texto (`bloco_le_o_texto`) e não por fração de área. A pesquisa da frente A1 da reabertura (2026-11-30) mostrou que o deslocamento não é imprecisão, é um **viés sistemático**, que depende da altura na página.

## Medida (`scripts/medir_vies_caixa_ocr.py`, OCR real gravado em `docs/validacao/ocr_real/`)

Contra o texto nativo que o próprio bloco lê, em 368 blocos do manual (Carta):

| Altura do texto | Borda de cima do bloco − do texto | Borda de baixo |
|---|---|---|
| y < 200 pt | −7,4 pt | −4,4 pt |
| 200–400 pt | −5,3 pt | −2,2 pt |
| 400–600 pt | −2,7 pt | +0,5 pt |
| ≥ 600 pt | −0,4 pt | +2,9 pt |

Reta de mínimos quadrados: borda de cima = 0,0132·y − 8,86 pt, de baixo = 0,0132·y − 6,00 pt, resíduo mediano absoluto 0,39 e 0,38 pt. Na horizontal a medida é fraca: quase todo texto do manual começa na mesma margem, e a reta da borda esquerda (−0,0181·x − 3,20 pt) se apoia em poucos pontos; a mediana é −5,5 pt à esquerda e +2,0 pt à direita, onde a borda do texto é irregular. Nos documentos de glifo vetorial, contra os glifos que a regra de produção dá ao bloco (referência mais ruidosa, porque depende da própria reivindicação), as medianas por faixa da borda de cima repetem o padrão: Diário Oficial (A4) −7,1 / −5,4 / −2,9 / −0,4 pt, borda de cima 0,0118·y − 8,85 pt, resíduo 0,58 pt; PDF de 5 páginas (Carta) −7,0 / −5,2 / −2,6 / −0,8 pt. As retas por mínimos quadrados não se repetem fora do manual: no PDF de 5 páginas, a da borda de cima dá 0,0035·y − 4,25 pt com resíduo de 2,28 pt, e as da borda de baixo têm resíduo de 2,98 pt (DO) e 10,1 pt (PDF de 5 páginas) — 34 blocos, com referência contaminada pela reivindicação.

Onde não está a causa: a imagem que o OCR recebe tem o tamanho certo (2550×3300 e 2481×3508 px a 300 dpi, `image_bbox` igual); o Surya só multiplica a coordenada normalizada pelo tamanho da imagem (`recognition/__init__.py`, `item.bbox[k] / BBOX_SCALE * w`); o `scale_to_fit` do cliente do Surya estica a página para múltiplos de 28 px, sem acrescentar margem, e esticar não desloca coordenada normalizada. Sobram o pré-processamento da imagem no llama.cpp (redimensionamento, margem ou corte para a grade de patches do projetor multimodal) e o próprio modelo. Não determinada.

## Efeitos conhecidos

- **Reivindicação de glifo entre dois blocos.** Perto do topo da página, a caixa de um título fica uma linha acima dele, e a do parágrafo seguinte contém o título inteiro (Diário Oficial p.4, `docs/validacao/fase2-reabertura-A1-caixa-do-ocr-do-p4.png`). A regra "primeiro bloco na ordem do OCR que toca" acerta porque o bloco de cima vem antes; a "maior fração contida", prevista na anatomia da reabertura, erra e foi recusada (frente A1: 236 divergências no corpus; ordem de leitura do DO p.4 de 1 para 8 pares fora da ordem do OCR).
- **Rótulo do texto nativo.** Por isso é decidido por texto; a geometria entra só como pré-filtro (o nativo toca o bloco). Um título de uma linha no topo da página, com corpo pequeno, pode não tocar o bloco que o lê — o risco residual já declarado em `_consolidar_absorvidos` (o parágrafo sai duplicado, marcado como OCR).
- **Correspondência `Table` × grade** (frente A1): a "Relação dos Produtos" da p.3 do DO, uma tabela de 13 pt de altura no alto da página, casa com a grade por 0,7 pt. Se deixar de casar, a grade vazia fica e o `<table>` do OCR sai ao lado dela — nenhum texto se perde (decisão do usuário, 2026-12-01).
- **Caixa de objeto sem nada da Fase 1 por baixo** (texto que só o OCR viu, tabela do OCR sem grade): é a caixa do bloco, com o viés, e a ordem de leitura (item 5 da Fase 3) a usa.

## Diretrizes Estáveis

- Nenhuma reta ajustada aos dados em produção. Medido: inverter a reta do manual nas caixas faz a reivindicação das duas regras convergir (236 → 79 divergências), mas cria 42 `VAZIO` a mais no próprio manual (51 → 93; de onde vêm não foi investigado — a correção ficou só como diagnóstico). Correção, se houver, vem da causa.
- A geometria final continua da Fase 1; a caixa do bloco decide pertença, não posição.
- Decisões de pertença que dependem da caixa do bloco preferem critérios que o viés não inverte (ordem do OCR, texto lido, centros com folga) a frações de área.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Achar a causa: pré-processamento do llama.cpp ou o modelo | Exige experimentos na máquina canônica — a mesma página com margem acrescentada, cortada, em tamanhos e proporções diferentes, e comparar a reta; e ler o pré-processamento do projetor multimodal no código do llama.cpp da versão instalada. Decisão do usuário (2026-12-01): depois da frente A1, sem bloquear o item 11 da Fase 3, cujo golden-file usa OCR falso |
| Corrigir as caixas na saída de `ocr_pagina` | Depende da causa: uma correção derivada do mecanismo (por exemplo, a margem que o pré-processamento acrescenta) vale para qualquer página; uma reta ajustada não vale, e já mostrou efeito colateral |
| Reavaliar a regra de reivindicação e o critério de correspondência com as caixas corrigidas | Com as caixas corrigidas pela reta, a ordem do OCR ainda venceu a maior fração (DO p.4: 0 contra 17 pares); a reavaliação só faz sentido com a correção de verdade |

## Não-Objetivos

- Ajustar constantes de deslocamento por documento, por tamanho de página ou por faixa de altura.
- Trocar a caixa do bloco por outra fonte de geometria (o detector de linha da Fase 1 já é a fonte da geometria final).

## Gatilhos Futuros

- Máquina canônica disponível para os experimentos acima.
- Mudança da versão do llama.cpp, do `surya-ocr` ou do modelo `surya-2.gguf` (a reta pode mudar ou sumir: medir de novo com `scripts/medir_vies_caixa_ocr.py` sobre uma coleta nova).
- Um erro real de pertença rastreado ao viés: rótulo, sobra ou glifo dado ao bloco errado, ou objeto fora da ordem de leitura por causa da caixa do bloco.
- Documento com corpo pequeno no alto da página (como o Diário Oficial) em que um título nativo deixe de tocar o bloco que o lê.
