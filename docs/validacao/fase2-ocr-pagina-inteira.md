# Saída bruta do OCR — modo página inteira

- **Documento:** `Cinco_Pag_teste_inicial..pdf`, página 1
- **Raster:** 2550x3300 px @ 300 DPI
- **Config:** backend llamacpp, `parallel=1`, `NGL=0`, `--image-min-tokens 1024`
- **Tempo:** 185.3s (CPU pura, sem GPU)
- **Blocos:** 12

> Artefato de inspeção humana da validação do gate do Ramo 3.
> NÃO é golden-file — não há gabarito aprovado.

---

## Bloco 0 — `PageHeader`

- bbox (px @ 300 DPI): `[1058, 125, 1448, 211]`
- skipped: `False` | error: `False` | chars: 59

```html
<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
```

## Bloco 1 — `SectionHeader`

- bbox (px @ 300 DPI): `[428, 238, 2083, 300]`
- skipped: `False` | error: `False` | chars: 71

```html
<h2>2. CONCEITOS E OBJETIVOS DA GESTÃO E FISCALIZAÇÃO DE CONTRATOS</h2>
```

## Bloco 2 — `Text`

- bbox (px @ 300 DPI): `[428, 337, 1453, 733]`
- skipped: `False` | error: `False` | chars: 263

```html
<p>A Gestão e a Fiscalização de contratos são atividades complementares e têm como objetivo zelar pelo emprego adequado dos recursos públicos e têm definições e atribuições distintas, não sendo adequada a acumulação dessas atividades por um único responsável.</p>
```

## Bloco 3 — `Picture`

- bbox (px @ 300 DPI): `[1466, 370, 2507, 812]`
- skipped: `True` | error: `False` | chars: 0

_(sem conteúdo textual)_

## Bloco 4 — `Text`

- bbox (px @ 300 DPI): `[428, 828, 2175, 950]`
- skipped: `False` | error: `False` | chars: 84

```html
<p>Os principais objetivos do acompanhamento e da fiscalização de contratos são:</p>
```

## Bloco 5 — `ListGroup`

- bbox (px @ 300 DPI): `[436, 990, 2175, 1610]`
- skipped: `False` | error: `False` | chars: 630

```html
<ul style="list-style-type: none;"><li><input checked="" type="checkbox"/> Assegurar que os recursos públicos serão aplicados em conformidade com o interesse público;</li><li><input checked="" type="checkbox"/> Assegurar que o objeto contratado será entregue na quantidade, qualidade, na forma e tempo devidos;</li><li><input checked="" type="checkbox"/> Assegurar que os contratos administrativos sejam fielmente executados pelas partes, buscando a finalidade pública; e</li><li><input checked="" type="checkbox"/> Aferir o cumprimento das obrigações acessórias pelo contratado em conformidade com a legislação vigente.</li></ul>
```

## Bloco 6 — `Text`

- bbox (px @ 300 DPI): `[428, 1713, 2168, 1838]`
- skipped: `False` | error: `False` | chars: 95

```html
<p>A INSTRUÇÃO NORMATIVA Nº 05/2017 editada pelo Governo Federal traz a seguinte definição:</p>
```

## Bloco 7 — `Picture`

- bbox (px @ 300 DPI): `[400, 1868, 882, 2422]`
- skipped: `True` | error: `False` | chars: 0

_(sem conteúdo textual)_

## Bloco 8 — `SectionHeader`

- bbox (px @ 300 DPI): `[1311, 1845, 1930, 1901]`
- skipped: `False` | error: `False` | chars: 36

```html
<h3>Instrução Normativa 05/2017</h3>
```

## Bloco 9 — `Text`

- bbox (px @ 300 DPI): `[1007, 1937, 2244, 2419]`
- skipped: `False` | error: `False` | chars: 430

```html
<p>art. 39. As atividades de gestão e fiscalização da execução contratual são o conjunto de ações que tem por objetivo <b>aferir o cumprimento dos resultados previstos pela Administração</b> para os serviços contratados, <b>verificar a regularidade</b> das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a <b>assegurar o cumprimento das cláusulas</b> avençadas e a solução de problemas relativos ao objeto.</p>
```

## Bloco 10 — `Text`

- bbox (px @ 300 DPI): `[428, 2468, 2175, 2729]`
- skipped: `False` | error: `False` | chars: 271

```html
<p>Verifica-se, portanto, que a Administração Pública tem o papel de exercer a fiscalização de seus contratos como atividade de controle, buscando acompanhar o cumprimento das cláusulas acordadas e também verificando os resultados alcançados face ao que era esperado.</p>
```

## Bloco 11 — `Text`

- bbox (px @ 300 DPI): `[428, 2762, 2175, 2954]`
- skipped: `False` | error: `False` | chars: 180

```html
<p>O desempenho das atividades de Gestão e Fiscalização, além dos aspectos legais, deve levar em consideração as dimensões de economicidade, eficiência, eficácia e efetividade.</p>
```
