# Saída real do item 4 — `ocr_pagina()`, não chamada crua ao Surya

- **Documento:** `Cinco_Pag_teste_inicial..pdf`, página 1
- **Raster:** 300 DPI (via `DPI_OCR` do adaptador)
- **Config aplicada por `configurar_ambiente_ocr()`:** backend llamacpp, `NGL=0` (`PDF_EXTRACTOR_LLAMA_NGL` não definida → default seguro), `parallel=1`, `--image-min-tokens 1024`, `SURYA_FULLPAGE_REGEN=True` com `_REGEN_ROUNDS` capado em 2
- **Tempo:** 189.5s (CPU pura, sem GPU) — segunda rodada; primeira rodada (mesma página, mesma config) deu 238.7s, 12 blocos, 0 falhas — mesmo resultado, variação só de tempo
- **Blocos:** 12 — **Falhas:** 0
- **Diferença para o artefato do Ramo 3** (`fase2-ocr-pagina-inteira.md`): aqui a bbox já sai **em pontos**, não pixels — é a conversão que o item 4 faz na própria borda onde a leitura em pixel entra no sistema (mesma regra da Fase 1: Fases 2 e 3 nunca lidam com pixel). Conteúdo idêntico, formato de saída é o que a Fase 2 realmente consome.

> Artefato de inspeção humana da validação do item 4 (adaptador de OCR). NÃO é golden-file — não há gabarito aprovado. Acentuação conferida byte a byte antes deste arquivo ser gerado (gravação em UTF-8 explícito + checagem programática `"Gestão" in texto`), não só visualmente — os caracteres `�` que apareceram ao imprimir no console do terminal eram exibição, não corrupção de dado.

---

## Bloco 0 — `PageHeader`

- bbox (pt): `BoundingBox(x0=253.98, y0=30.10, x1=347.62, y1=50.69)`
- skipped: `False`

```html
<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
```

## Bloco 1 — `SectionHeader`

- bbox (pt): `BoundingBox(x0=102.82, y0=57.02, x1=500.00, y1=72.07)`
- skipped: `False`

```html
<h2>2. CONCEITOS E OBJETIVOS DA GESTÃO E FISCALIZAÇÃO DE CONTRATOS</h2>
```

## Bloco 2 — `Text`

- bbox (pt): `BoundingBox(x0=102.82, y0=80.78, x1=348.84, y1=175.82)`
- skipped: `False`

```html
<p>A Gestão e a Fiscalização de contratos são atividades complementares e têm como objetivo zelar pelo emprego adequado dos recursos públicos e têm definições e atribuições distintas, não sendo adequada a acumulação dessas atividades por um único responsável.</p>
```

## Bloco 3 — `Picture`

- bbox (pt): `BoundingBox(x0=351.90, y0=88.70, x1=601.60, y1=194.83)`
- skipped: `True`

_(sem conteúdo — roteado para o VLM de descrição no item 6)_

## Bloco 4 — `Text`

- bbox (pt): `BoundingBox(x0=102.82, y0=198.79, x1=522.04, y1=228.10)`
- skipped: `False`

```html
<p>Os principais objetivos do acompanhamento e da fiscalização de contratos são:</p>
```

## Bloco 5 — `ListGroup`

- bbox (pt): `BoundingBox(x0=104.65, y0=237.60, x1=522.04, y1=386.50)`
- skipped: `False`

```html
<ul style="list-style-type: none;"><li><input checked="" type="checkbox"/> Assegurar que os recursos públicos serão aplicados em conformidade com o interesse público;</li><li><input checked="" type="checkbox"/> Assegurar que o objeto contratado será entregue na quantidade, qualidade, na forma e tempo devidos;</li><li><input checked="" type="checkbox"/> Assegurar que os contratos administrativos sejam fielmente executados pelas partes, buscando a finalidade pública; e</li><li><input checked="" type="checkbox"/> Aferir o cumprimento das obrigações acessórias pelo contratado em conformidade com a legislação vigente.</li></ul>
```

## Bloco 6 — `Text`

- bbox (pt): `BoundingBox(x0=102.82, y0=411.05, x1=520.20, y1=441.14)`
- skipped: `False`

```html
<p>A INSTRUÇÃO NORMATIVA Nº 05/2017 editada pelo Governo Federal traz a seguinte definição:</p>
```

## Bloco 7 — `Picture`

- bbox (pt): `BoundingBox(x0=96.08, y0=448.27, x1=211.75, y1=581.33)`
- skipped: `True`

_(sem conteúdo — roteado para o VLM de descrição no item 6)_

## Bloco 8 — `SectionHeader`

- bbox (pt): `BoundingBox(x0=314.57, y0=442.73, x1=463.28, y1=456.19)`
- skipped: `False`

```html
<h3>Instrução Normativa 05/2017</h3>
```

## Bloco 9 — `Text`

- bbox (pt): `BoundingBox(x0=241.74, y0=464.90, x1=538.56, y1=580.54)`
- skipped: `False`

```html
<p>art. 39. As atividades de gestão e fiscalização da execução contratual são o conjunto de ações que tem por objetivo <b>aferir o cumprimento dos resultados previstos pela Administração</b> para os serviços contratados, <b>verificar a regularidade</b> das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a <b>assegurar o cumprimento das cláusulas</b> avençadas e a solução de problemas relativos ao objeto.</p>
```

## Bloco 10 — `Text`

- bbox (pt): `BoundingBox(x0=102.82, y0=592.42, x1=522.04, y1=654.98)`
- skipped: `False`

```html
<p>Verifica-se, portanto, que a Administração Pública tem o papel de exercer a fiscalização de seus contratos como atividade de controle, buscando acompanhar o cumprimento das cláusulas acordadas e também verificando os resultados alcançados face ao que era esperado.</p>
```

## Bloco 11 — `Text`

- bbox (pt): `BoundingBox(x0=102.82, y0=662.90, x1=522.04, y1=708.84)`
- skipped: `False`

```html
<p>O desempenho das atividades de Gestão e Fiscalização, além dos aspectos legais, deve levar em consideração as dimensões de economicidade, eficiência, eficácia e efetividade.</p>
```
