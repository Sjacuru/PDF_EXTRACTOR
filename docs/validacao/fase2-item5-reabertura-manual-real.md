# Validação real da reabertura do item 5 da Fase 2 (rótulo/heading do OCR no texto nativo + sobra) — manual, páginas 4 e 5

**Data:** 2026-10-08. **Artefato de inspeção, não golden-file.**

## O que se validou

A reabertura do item 5 (`fase2/reconciliacao.py` + `fase2/alinhamento_texto.py`): bloco do OCR de página inteira sobre texto nativo **não** vira objeto; transfere rótulo semântico e nível de heading ao texto nativo, e só a *sobra* (o que o OCR leu e o nativo não explica) vira conteúdo de OCR. Motivação: o bug de duplicação (todo parágrafo nativo coberto por um bloco saía duas vezes) e a hierarquia de heading nativo do Ramo 4 da Fase 3 (títulos no tamanho do corpo, só em negrito, invisíveis ao ranking por tamanho).

Páginas 4 e 5 do `Manual CGM - Gestão e Fisc de Contratos 2023.pdf` — as primeiras com título de seção em texto nativo ("1. APRESENTAÇÃO", "2. CONCEITOS E OBJETIVOS..."), com parágrafos, lista com marcadores vetoriais, nota de rodapé com sobrescrito, imagem com texto (cabeçalho da página) e figuras.

## Montagem

- Fase 1 por página na máquina de desenvolvimento (introspecção nativa + `DetectionPredictor` do Surya em CPU + fusão).
- Classificação + `reconstruir_tabela` (nenhuma tabela nessas páginas) → `ocr_pagina` **real** no servidor da máquina canônica (porta 8082, `surya-2.gguf`, GPU) via `settings.SURYA_INFERENCE_URL`, pela rota pública → `reconciliar_pagina`.
- VLM não rodou (uma ferramenta por vez na GPU): objetos `IMAGEM` ficam sem proveniência nesta rodada, de propósito.
- Operação: SSH pela rota pública passou a responder na porta 443 (a 22 não), `conexao.py` ganhou porta por rota; a máquina tinha reiniciado e nenhum servidor estava no ar — `alternar.py ocr` subiu o OCR (a primeira subida após o reboot estourou os 150 s de espera do script; o processo subiu de qualquer forma, saudável segundos depois). Ao final, o servidor foi parado, devolvendo a máquina ao estado em que foi encontrada.

| Página | Fase 1 | classificação+tabela | OCR (rota pública) | reconciliação |
|---|---|---|---|---|
| 4 | 7,7 s | 0,0 s | 22,1 s | 0,01 s |
| 5 | 7,7 s | 0,0 s | 21,4 s | 0,01 s |

## Primeira rodada — critério geométrico de rótulo (≥ 60% da área do nativo dentro do bloco): reprovado

O bug de duplicação sumiu: a versão anterior teria criado **4 objetos** (p.4) e **3 objetos** (p.5) repetindo texto nativo; agora nenhum. Mas:

| Nativo | bloco do OCR | fração da área dentro do bloco | resultado |
|---|---|---|---|
| "1. APRESENTAÇÃO" (106,56,209,68) | `SectionHeader` `<h2>` (100,48,206,63) | **0,54** | sem rótulo, sem heading |
| "2. CONCEITOS E OBJETIVOS..." (106,56,501,68) | `SectionHeader` `<h2>` (100,48,502,62) | **0,49** | sem rótulo, sem heading |
| "1 Publicado no Diário oficial..." (106,689,352,724) | `Footnote` (100,701,351,716) | **0,42** | sem rótulo |
| "Instrução Normativa 05/2017" (318,447,461,457) | `SectionHeader` `<h3>` (315,444,465,457) | 0,99 | `<h3>` ✓ |
| parágrafos (60–100 pt de altura) | `Text` | 0,68–1,00 | `Text` ✓ |

A bbox do bloco é estimativa do VLM, deslocada de 6 a 12 pt na vertical em relação ao texto nativo. Num parágrafo de 90 pt isso é ~10% da área; numa linha de título de 12 pt é metade. A fração de área recusava **justamente os títulos** — o objeto que a reabertura existe para rotular.

Duas sobras espúrias, ambas de normalização:

- `<p>1</p>` (p.4): o OCR escreve `Decreto Rio nº 51.629/2022<sup>1</sup>,` e o PyMuPDF entrega `51.629/20221,` (sobrescrito colado); a tag `<sup>` virava espaço e separava o "1".
- `<p>Nº</p>` (p.5): o documento tem `N° 05/2017` com **sinal de grau** (U+00B0); o OCR lê `Nº` com **indicador ordinal** (U+00BA).

## Refinamento (reversível, aplicado antes da segunda rodada)

1. **Rótulo por texto, não por fração de área:** o bloco rotula o nativo se **explica todas as palavras dele** (`alinhamento_texto.bloco_le_o_texto`, o mesmo alinhamento da sobra com os papéis invertidos). Geometria só como pré-filtro (o nativo toca o bloco). `COBERTURA_MINIMA_CELULA` volta a valer só para célula de tabela, onde a geometria dos dois lados é exata.
2. Tag inline (`<sup>`, `<sub>`, `<b>`, `<i>`...) removida sem inserir espaço; tag de bloco continua virando espaço.
3. Sinal de grau igualado ao indicador ordinal na chave de comparação (antes da limpeza de pontuação — "°" é símbolo, "º" é letra).

## Segunda rodada — critério de texto: aprovado

**Página 4** — 42 objetos finais, 0 falhas. Texto nativo: 6 objetos, **6 com rótulo**, 1 heading. Objetos de OCR com conteúdo: 1 (o cabeçalho da página, que é imagem com texto — 4 fragmentos absorvidos).

```
texto_corrido ocr     PageHeader    abs=4 (26,14,591,53)   <p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
texto_corrido nativa  SectionHeader abs=2 (106,56,209,68)  <h2>1. APRESENTAÇÃO</h2>
texto_corrido nativa  Text          abs=5 (106,80,522,172) <p>Este Manual tem o objetivo de servir como instrumento de aperfeiçoamento ...
texto_corrido nativa  Text          abs=0 (106,184,522,228) <p>De uma forma simples são apresentados os conceitos e procedimentos ...
texto_corrido nativa  Text          abs=0 (106,240,522,300) <p>O Manual representa um documento dinâmico, com previsão de atualização ...
texto_corrido nativa  Text          abs=0 (106,313,522,405) <p>Por fim, ressalta-se que embora o presente Manual esteja voltado ...
texto_corrido nativa  Footnote      abs=0 (106,689,352,724) <p>1 Publicado no Diário oficial do Município em 10/09/2022.</p>
vetor_grafico nenhuma -             abs=0 (106,694,241,695) (linha da nota de rodapé, decorativa)
+ 34 fragmentos IMAGEM da figura (bloco Picture do OCR, pulado), sem proveniência nesta rodada
```

**Página 5** — 40 objetos finais, 4 falhas. Texto nativo: 12 objetos, **12 com rótulo**, 2 headings. Objetos de OCR com conteúdo: 1 (cabeçalho da página, 3 fragmentos absorvidos).

```
texto_corrido ocr     PageHeader    abs=3 (26,14,591,44)   <p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
texto_corrido nativa  SectionHeader abs=2 (106,56,501,68)  <h2>2. CONCEITOS E OBJETIVOS DA GESTÃO E FISCALIZAÇÃO DE CONTRATOS</h2>
texto_corrido nativa  Text          abs=5 (106,80,349,172) <p>A Gestão e a Fiscalização de contratos são atividades complementares ...
texto_corrido nativa  Text          abs=0 (106,184,522,227) <p>Os principais objetivos do acompanhamento e da fiscalização de contratos são:</p>
texto_corrido nativa  ListGroup     abs=6 (139,239,522,267) <p>Assegurar que os recursos públicos serão aplicados em conformidade ...
texto_corrido nativa  ListGroup     abs=0 (139,279,522,307) <p>Assegurar que o objeto contratado será entregue na quantidade, qualidade, ...
texto_corrido nativa  ListGroup     abs=0 (139,319,522,347) <p>Assegurar que os contratos administrativos sejam fielmente executados ...
texto_corrido nativa  ListGroup     abs=0 (139,359,522,387) <p>Aferir o cumprimento das obrigações acessórias pelo contratado ...
texto_corrido nativa  Text          abs=1 (106,399,520,442) <p>A INSTRUÇÃO NORMATIVA N° 05/2017 editada pelo Governo Federal traz a seguinte definição:</p>
texto_corrido nativa  SectionHeader abs=0 (318,447,461,457) <h3>Instrução Normativa 05/2017</h3>
texto_corrido nativa  Text          abs=0 (245,469,537,584) <p>art. 39. As atividades de gestão e fiscalização da execução contratual ...
texto_corrido nativa  Text          abs=0 (106,599,522,659) <p>Verifica-se, portanto, que a Administração Pública tem o papel ...
texto_corrido nativa  Text          abs=0 (106,671,522,715) <p>O desempenho das atividades de Gestão e Fiscalização, além dos aspectos ...
vetor_grafico nenhuma (×2)  marcadores da lista desenhados como vetor sem conflito (decorativos)
texto_corrido ocr (×4) sem conteúdo, falha VAZIO  (99,485..551,210) — ver abaixo
+ fragmentos IMAGEM das duas figuras, sem proveniência nesta rodada
```

**Leituras:**

- **Nenhum parágrafo nativo duplicado** nas duas páginas; a versão anterior teria criado 7 objetos de OCR repetindo texto nativo.
- **Os três títulos reais viraram heading** com o nível que o OCR deu (`<h2>`, `<h2>`, `<h3>`), e a nota de rodapé ganhou `Footnote` — todos com o texto exato da Fase 1, não a leitura do OCR.
- A lista com marcadores vetoriais: o bloco `ListGroup` cobre quatro itens nativos; os seis marcadores com conflito (checkboxes) foram absorvidos e contados no primeiro item (`abs=6`), sem objeto de OCR; os dois marcadores sem conflito seguem como vetor decorativo. Nenhum "•"/"☐" vazou para a sobra. A estrutura `<ul><li>` **não** é transferida (decisão registrada): os itens saem como `<p>` rotulados `ListGroup`.
- Imagem com texto (cabeçalho da página, `contem_texto=True`): absorvida pelo bloco `PageHeader` e emitida como objeto de OCR com a transcrição — o caminho antigo, inalterado. Na Fase 3 o Ramo 2 vai deduplicá-lo entre páginas.
- **4 falhas `VAZIO` na página 5, pré-existentes a esta reabertura:** detecções visuais do Surya (texto dentro de uma figura, região (94,450,210,585)) roteadas a `ABSORVIDO_OCR`, cobertas só pelo bloco `Picture` (pulado pelo OCR). Mesma classe das 5 falhas do PDF de 5 páginas no item 7; registradas, não escondidas.
- Sobras espúrias: zero depois do refinamento.

## Risco residual registrado

O pré-filtro de rótulo e de sobra é geométrico (o nativo **toca** o bloco). Um bloco cuja bbox estimada nem encoste no nativo que lê (deslocamento maior que a altura da linha; o maior medido aqui foi ~12 pt, em linhas de 12 pt) seria tratado como texto sem nativo por baixo, e o parágrafo sairia duplicado, marcado como OCR — visível, não silencioso. Não ocorreu nas duas páginas.
