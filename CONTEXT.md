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

**Remanescente**: parte de um bloco de texto nativo que ficou fora das células da tabela que o bloco toca, e que segue sendo o próprio Objeto Geométrico depois que o resto do bloco foi repartido entre as células.
_Avoid_: sobra, resto, fragmento, bloco parcial

**Nó de Leitura**: Objeto Geométrico que a serialização emite e que, por isso, recebe posição na ordem de leitura da sua página.
_Avoid_: bloco, elemento, item

**Separador**: objeto de uma página que fica entre dois Nós de Leitura lado a lado e impede que o da esquerda preceda o da direita.
_Avoid_: obstáculo, barreira, divisor

**Toco de Falha**: Objeto Geométrico pequeno, roteado ao OCR, que nenhum bloco do OCR de página inteira cobriu e que por isso carrega uma falha `VAZIO`.
_Avoid_: fragmento, resíduo, resto

**Trecho de Tabela**: Objeto Geométrico com estrutura de tabela que é uma das partes de uma tabela cortada pela quebra de página; dois trechos de páginas consecutivas são ligados por uma Continuidade de Tabela.
_Avoid_: fragmento, pedaço, parte de tabela, tabela parcial

**Texto de Corpo**: Objeto Geométrico com conteúdo nativo ou de OCR cujo rótulo semântico não é cabeçalho nem rodapé de página — o texto que o documento diz, fora das margens.
_Avoid_: texto normal, parágrafo (legenda e título também são texto de corpo), conteúdo

**Marca de Proveniência**: trecho em itálico, entre parênteses, que precede no Markdown um conteúdo cuja Proveniência não é nativa e diz qual ferramenta o produziu.
_Avoid_: aviso, etiqueta, tag, nota de rodapé

**Nota de Página**: Marca de Proveniência emitida uma única vez no topo de uma página cujo texto é inteiramente de OCR, no lugar das marcas por Objeto Geométrico.
_Avoid_: cabeçalho de página, banner, aviso de página

**Marca de Páginas**: trecho em itálico que segue um Bloco Repetido no Markdown e lista as páginas reais em que ele aparece e, quando as ocorrências variam por contador, o intervalo do contador.
_Avoid_: contagem de páginas, rodapé, referência

**Marcador de Falha**: trecho em itálico entre colchetes que ocupa, no Markdown, a posição de um Objeto Geométrico cujo conteúdo não pôde ser extraído e diz o tipo da falha.
_Avoid_: erro, aviso, placeholder, lacuna

**Abertura de Página**: trecho em itálico, entre parênteses, que começa cada página no Markdown e diz o número dela — a Nota de Página, quando a página é inteiramente de OCR.
_Avoid_: cabeçalho de página, separador de página, quebra de página

**Marca de Continuação**: trecho em itálico, entre parênteses, que ocupa no Markdown a posição de um Trecho de Tabela que não abre sua cadeia de Continuidade de Tabela, e diz a página onde as linhas dele saem.
_Avoid_: tabela continuada, referência cruzada, link

**Golden-file**: arquivo de saída aprovado manualmente por um humano e versionado, contra o qual execuções futuras são comparadas automaticamente.
_Avoid_: fixture, snapshot, baseline

## Relacionamentos
- A ordem de leitura de uma página é uma ordenação de todos os seus **Nós de Leitura**; qualquer Objeto Geométrico da página, nó ou não, pode ser **Separador** entre dois deles.

- Uma **Página** produz zero ou mais **Objeto Geométrico**
- Um **Objeto Geométrico** tem exatamente uma **Bounding Box** e exatamente uma **Origem**
- Um **Objeto Geométrico** tem zero ou mais **Conflito Registrado**
- Um **Objeto Geométrico** que tenha conteúdo tem exatamente uma **Proveniência**
- Um ou mais **Glifo Vetorial** compõem uma linha de texto
- As Bounding Boxes de origem nativa de uma Página compõem sua **Cobertura Nativa**
- Um **Bloco Repetido** reúne dois ou mais **Objeto Geométrico**, no máximo um por página
- Uma **Continuidade de Tabela** liga exatamente dois **Objeto Geométrico**, um em cada página de um par consecutivo
- Entre os dois **Trecho de Tabela** de uma **Continuidade de Tabela** não há **Texto de Corpo** nem objeto com falha registrada; imagem descrita por VLM e vetor decorativo podem haver
- Uma cadeia de **Continuidade de Tabela** é serializada como uma única tabela, emitida na posição do primeiro **Trecho de Tabela** na ordem de leitura; no lugar de cada trecho seguinte sai uma **Marca de Continuação**, com a página do primeiro
- Toda página do Markdown começa por exatamente uma **Abertura de Página**
- Um bloco do OCR com texto nativo por baixo produz zero ou uma **Sobra do OCR**; sem texto nativo por baixo, ou com texto nativo do qual não explica palavra nenhuma, o bloco inteiro é conteúdo
- Um bloco de texto nativo que toca uma tabela tem as linhas, ou as palavras de uma linha que atravessa uma divisória, repartidas entre as células; o que não cai em célula é o seu **Remanescente**, e o bloco sem Remanescente não é emitido como objeto
- Um **Objeto Geométrico** de texto com Proveniência OCR recebe uma **Marca de Proveniência**, salvo quando sua página recebe uma **Nota de Página**; texto de Proveniência nativa não recebe marca
- Um **Bloco Repetido** é emitido uma vez no Markdown, seguido de exatamente uma **Marca de Páginas**
- Toda imagem com descrição recebe uma **Marca de Proveniência**, mesmo numa página com **Nota de Página**; imagem com texto chega à serialização como texto de Proveniência OCR, não como imagem
- Um **Objeto Geométrico** com falha registrada é emitido como um **Marcador de Falha** por falha, na sua posição na ordem de leitura; Marcadores de Falha iguais e consecutivos na mesma página são colapsados num só, com a contagem

## Exemplo de diálogo

> — Esse cabeçalho saiu duplicado no mapa?
> — Não. É um Objeto Geométrico só, de Origem nativa. O detector visual também viu texto ali, mas como a área já estava dentro da Cobertura Nativa, a leitura dele virou Conflito Registrado, anexado ao objeto — não um segundo objeto.
> — E o texto da página 3, que não é selecionável?
> — Aquilo é Glifo Vetorial: cada letra é um contorno desenhado. A Origem continua nativa, porque foi a introspecção que achou os traços. Mas a Proveniência do conteúdo vai ser OCR, não extração nativa — a marcação precisa deixar isso explícito no Markdown final.

## Ambiguidades sinalizadas

- **"origem"** vinha sendo usada tanto para "quem achou a geometria" quanto para "quem produziu o texto" — resolvido: **Origem** é exclusivamente sobre geometria; conteúdo usa **Proveniência**. São eixos independentes: uma imagem sem texto tem Origem nativa e Proveniência VLM; um Glifo Vetorial tem Origem nativa e o texto que o lê tem Proveniência OCR.
- **"vetor gráfico"** vinha sendo usado indistintamente para tabela, glifo e desenho decorativo — resolvido: é a classificação **preliminar** da Fase 1, deliberadamente indiferenciada; distinguir os três é trabalho da Fase 2.
- **"golden-file"** vinha sendo confundido com os arquivos `saida_exemplo_*.md` — resolvido: só é Golden-file o que foi aprovado por um humano e é comparado automaticamente; arquivo que apenas se regenera para inspeção não é Golden-file.
- **"esquerda antes de descer"** vinha sendo lido como regra de desempate da ordem de leitura — resolvido: é consequência da regra horizontal (coluna da esquerda inteira antes da da direita); entre Nós de Leitura sem relação entre si, o desempate é por topo.
- **"nada entre as tabelas"** vinha sendo lido como "nada depois da primeira tabela na ordem de leitura" — resolvido: é geometria (centro vertical abaixo de um Trecho de Tabela ou acima do outro, na mesma faixa horizontal) e só **Texto de Corpo** e objeto com falha registrada contam; o texto solto dentro da tabela vem depois dela na ordem, mas não está entre os trechos.
- **"rótulo semântico"** vinha sendo lido como atributo exclusivo de objeto cujo conteúdo veio do OCR — resolvido: é o julgamento de leiaute do OCR sobre uma região, carregado por qualquer Objeto Geométrico que represente a região, inclusive texto nativo (a Proveniência continua nativa).
- **"sobra"** vinha sendo usada também para o texto nativo que fica fora das células de uma tabela — resolvido: **Sobra do OCR** é texto que o OCR leu e o nativo não explica; **Remanescente** é texto nativo que não coube em célula. Os dois saem como objeto, mas um tem Proveniência OCR e o outro, nativa.
- **"página 100% OCR"** vinha sendo lida como "página sem nenhum objeto nativo" — resolvido: é página em que tudo o que sai como texto tem Proveniência OCR — Objetos Geométricos de texto com conteúdo e sem falha, e tabelas com alguma célula com texto (que contam como nativas, porque célula só recebe texto nativo); imagem, objeto com falha, texto vazio e tabela vazia não entram na conta, e a Nota de Página fala só do texto.
