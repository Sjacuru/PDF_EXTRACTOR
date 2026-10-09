# PDF_Extractor
Glossário do domínio: conversão de documentos visuais complexos em Markdown fiel ao layout original.

## Linguagem

**Objeto Geométrico**: unidade central do mapa produzido pela Fase 1 — uma região da página com classificação preliminar, origem de leitura e, quando já conhecido, conteúdo.
_Avoid_: elemento, bloco, item

**Bounding Box**: retângulo delimitador de um Objeto Geométrico, sempre em pontos no referencial nativo do PDF.
_Avoid_: caixa, bbox em pixels

**Origem**: motor que produziu a **geometria** de um Objeto Geométrico — nativo (introspecção do PDF) ou visual (detecção sobre a página rasterizada).
_Avoid_: fonte, proveniência

**Proveniência**: ferramenta que produziu o **conteúdo textual** de um Objeto Geométrico — extração nativa, OCR, VLM ou parser de tabela.
_Avoid_: origem

**Conflito Registrado**: leitura alternativa de uma região, preservada anexada ao objeto primário em vez de descartada, quando duas origens discordam sobre a mesma área.
_Avoid_: divergência, duplicata

**Cobertura Nativa**: união geométrica exata das Bounding Boxes que a introspecção nativa mapeou em uma página.
_Avoid_: máscara, área coberta

**Glifo Vetorial**: caractere desenhado como contorno vetorial, em vez de texto selecionável ou de imagem rasterizada.
_Avoid_: letra vetorizada, curva de texto

**Bloco Repetido**: conjunto de Objetos Geométricos que ocupam a mesma posição em duas ou mais páginas com o mesmo conteúdo, ou variando só por um contador de página.
_Avoid_: cabeçalho, rodapé (são os casos comuns, mas a detecção não presume margem), boilerplate

**Continuidade de Tabela**: ligação entre dois Objetos Geométricos de páginas consecutivas que são trechos de uma mesma tabela.
_Avoid_: tabela fundida, tabela mesclada, tabela multipágina

**Sobra do OCR**: texto de um bloco do OCR de página inteira que o texto nativo por baixo do bloco não explica.
_Avoid_: resto, diferença, texto extra, fantasma

**Golden-file**: arquivo de saída aprovado manualmente por um humano e versionado, contra o qual execuções futuras são comparadas automaticamente.
_Avoid_: fixture, snapshot, baseline

## Relacionamentos

- Uma **Página** produz zero ou mais **Objeto Geométrico**
- Um **Objeto Geométrico** tem exatamente uma **Bounding Box** e exatamente uma **Origem**
- Um **Objeto Geométrico** tem zero ou mais **Conflito Registrado**
- Um **Objeto Geométrico** que tenha conteúdo tem exatamente uma **Proveniência**
- Um ou mais **Glifo Vetorial** compõem uma linha de texto
- As Bounding Boxes de origem nativa de uma Página compõem sua **Cobertura Nativa**
- Um **Bloco Repetido** reúne dois ou mais **Objeto Geométrico**, no máximo um por página
- Uma **Continuidade de Tabela** liga exatamente dois **Objeto Geométrico**, um em cada página de um par consecutivo
- Um bloco do OCR com texto nativo por baixo produz zero ou uma **Sobra do OCR**; sem texto nativo por baixo, o bloco inteiro é conteúdo

## Exemplo de diálogo

> — Esse cabeçalho saiu duplicado no mapa?
> — Não. É um Objeto Geométrico só, de Origem nativa. O detector visual também viu texto ali, mas como a área já estava dentro da Cobertura Nativa, a leitura dele virou Conflito Registrado, anexado ao objeto — não um segundo objeto.
> — E o texto da página 3, que não é selecionável?
> — Aquilo é Glifo Vetorial: cada letra é um contorno desenhado. A Origem continua nativa, porque foi a introspecção que achou os traços. Mas a Proveniência do conteúdo vai ser OCR, não extração nativa — a marcação precisa deixar isso explícito no Markdown final.

## Ambiguidades sinalizadas

- **"origem"** vinha sendo usada tanto para "quem achou a geometria" quanto para "quem produziu o texto" — resolvido: **Origem** é exclusivamente sobre geometria; conteúdo usa **Proveniência**. São eixos independentes: uma imagem tem Origem nativa e Proveniência de OCR.
- **"vetor gráfico"** vinha sendo usado indistintamente para tabela, glifo e desenho decorativo — resolvido: é a classificação **preliminar** da Fase 1, deliberadamente indiferenciada; distinguir os três é trabalho da Fase 2.
- **"golden-file"** vinha sendo confundido com os arquivos `saida_exemplo_*.md` — resolvido: só é Golden-file o que foi aprovado por um humano e é comparado automaticamente; arquivo que apenas se regenera para inspeção não é Golden-file.
- **"rótulo semântico"** vinha sendo lido como atributo exclusivo de objeto cujo conteúdo veio do OCR — resolvido: é o julgamento de leiaute do OCR sobre uma região, carregado por qualquer Objeto Geométrico que represente a região, inclusive texto nativo (a Proveniência continua nativa).
