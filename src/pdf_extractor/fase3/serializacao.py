"""Serialização para Markdown — texto, heading, marca de proveniência, tabela, imagem e falha (itens 7 a 10 da Fase 3).

As quatro partes do módulo de serialização da fase: a conversão do HTML
que a Fase 2 grava em `conteudo` para Markdown (Ramo 4 do grill-me da Fase
3, "conversão HTML→Markdown com `markdownify`, não conversor próprio"), a
marca de proveniência de texto (Ramo 8, "nativo é padrão implícito sem
marca; OCR é marcado; página 100% OCR recebe uma nota única"), o bloco
repetido do item 3 (cabeçalho/rodapé repetido entre páginas, Ramo 2), que o
Markdown mostra uma vez com a lista real de páginas, a tabela (item 8, Ramo
5 — pipe-table sem célula mesclada, HTML com `rowspan`/`colspan` quando há,
tabela cortada entre páginas emitida uma vez; ver a seção "Tabela" abaixo),
a imagem (item 9, Ramo 6 — descrição do VLM sempre com marca; ver a seção
"Imagem") e o marcador de falha registrada (item 10, Ramo 7 — uma frase por
tipo de falha, na posição do objeto; ver a seção "Falha"). O despacho por
tipo de objeto — falha primeiro, depois tabela, imagem e texto, cada um
pelo seu predicado — é do orquestrador (item 11), que percorre o documento.

O que a Fase 2 realmente grava em `conteudo`
--------------------------------------------

Inventário feito sobre todo conteúdo real registrado nos artefatos de
validação e nos golden-files, mais o vocabulário do Surya: `<p>` (texto
nativo embrulhado por `fase2/reconciliacao.py::_normalizar_para_html` e
parágrafos do OCR), `<h2>`–`<h4>` (do OCR, transferidos ao texto nativo na
reconciliação), `<b>`, `<i>`, `<br/>`, `<ul>`/`<li>`, `<input
type="checkbox">` nos checklists, `<sup>`/`<sub>`, `<math>` (fórmulas, com
`display="block"` para as destacadas) e `<table>` — o bloco `Table` do OCR
que a reconciliação emite como conteúdo desde a frente A1 da reabertura da
Fase 2 (2026-12-01; DAN-0006): sem grade nossa por baixo, ou no lugar de
uma grade que não recebeu texto nativo nenhum. As cinco tabelas do OCR do
Diário Oficial (p.2 e p.3) passam por aqui iguais no cmark-gfm e no
markdown-it: as duas com `colspan` (os Anexos I e II) em HTML, as três
outras em pipe-table, com a primeira linha como cabeçalho (não há `<th>`
na pipe-table do GFM sem ela). O vocabulário do
Surya (`surya/debug/render_html.py`) ainda tem `<u>`, `<mark>`, `<small>`
(perdem a formatação, mantêm o texto), `<del>` (vira `~~…~~`) e `<code>`
(vira crase, sem escape dentro), não vistos no corpus. Nenhuma entidade
HTML no corpus. O texto nativo chega com `<`, `>` e `&` escapados desde a
reabertura da Fase 2 (frente A3, 2026-11-07, `reconciliacao.py`); antes,
medido aqui, `<p>Se a<b então c</p>` perdia o resto do parágrafo, porque
`<b então…` era lido como tag.

Conversões, e por que cada uma
------------------------------

`markdownify` 1.2.3 (MIT; depende só de `beautifulsoup4` e `six`) com
opções fixas numa subclasse de `MarkdownConverter`, medidas contra 78
trechos reais antes de decidir:

- heading em estilo ATX (`## Título`), nunca sublinhado: um nível só de
  sinal, igual para `<h1>`–`<h6>`; heading vazio não é emitido; `#` no fim
  de um título ganha barra (CommonMark apagaria a sequência de fechamento);
- `<br/>` vira barra invertida no fim da linha, não "dois espaços": a
  quebra fica visível no texto bruto — um golden-file da Fase 1 já perdeu
  uma quebra por espaço invisível. `<br/>` sem texto ou tag inline antes
  ou depois, dentro do mesmo pai, não emite quebra (a biblioteca deixaria
  uma barra invertida solta no fim do parágrafo ou, quando o `<br/>` é o
  último filho de um `<b>`, colada ao fechamento do negrito, quebrando a
  ênfase);
- `<sup>` e `<sub>` viram `^…^` e `~…~` (a biblioteca, por padrão, só
  apaga a tag e cola o texto: "51.629/2022<sup>1</sup>" viraria
  "51.629/20221", exatamente a colagem que a Fase 2 teve de contornar na
  reabertura do item 5). Convenção do pandoc; o GitHub renderiza um til
  simples como tachado (ver limitações);
- `<input type="checkbox">` vira `[x]`/`[ ]` de lista de tarefas GFM: a
  biblioteca apaga a tag vazia, então o estado da caixa é reposto por nós
  antes da conversão, via marcador temporário; só `checked` como atributo
  próprio conta (`aria-checked="false"` não);
- `<math>` vira `$…$`, ou `$$…$$` em bloco quando `display="block"`
  (mesma leitura de atributo que o próprio Surya faz ao renderizar), com o
  LaTeX protegido da conversão — senão cada `_` e `*` da fórmula seria
  escapado. O espaço em branco do LaTeX é colapsado (LaTeX não o
  distingue; uma quebra de linha dentro da fórmula partiria o heading ou o
  item de lista que a contém) e `$` nas pontas é removido;
- `<table>` sem célula mesclada vira pipe-table GFM com a primeira linha
  como cabeçalho; com `rowspan`/`colspan` (ou `rowspan="0"`, que vai até o
  fim da seção) fica em HTML — o mesmo HTML, com espaço em branco
  colapsado, `<br/>` normalizado para `<br>` e, dentro das células, fórmula
  e caixa de seleção já convertidas — porque a biblioteca perde o `rowspan`
  e dilui o `colspan` em células vazias. É a regra do Ramo 5 da Fase 3
  (pipe sem mescla, HTML com mescla) aplicada à tabela que chega como HTML
  dentro do conteúdo; a tabela com `EstruturaTabela` é do item 8. A mescla
  é lida do atributo da célula, não do texto. Também fica em HTML a tabela
  com linhas de números diferentes de células ou com `<caption>`, que a
  pipe-table não representa (`_exige_html`). Tabela cuja célula tem uma
  fórmula com `|` também fica em HTML: dentro de `$…$` o `|` não pode ser
  escapado sem mudar a fórmula, e solto partiria a linha da pipe-table;
- dentro de célula de pipe-table, `<br>` vira `<br>` literal (GFM tolera
  isso em pipe-table; uma quebra de linha real quebraria a linha da
  tabela) — também decisão do Ramo 5 —, dois parágrafos saem separados
  por `<br>` (a biblioteca os colaria com dois espaços) e `|` do texto
  vira `\\|`, senão abriria uma coluna a mais em silêncio;
- a tabela que fica em HTML sai com uma `<tr>` por linha e nenhuma linha em
  branco dentro: o bloco HTML do CommonMark (condição 6, `<table>`) termina
  na primeira linha em branco, e um parágrafo colado ao `</table>` seria
  engolido pelo bloco — por isso o Markdown de uma tabela nunca é colado
  ao bloco seguinte;
- dentro de célula de pipe-table, `|` é escapado também dentro de `<code>`,
  `<kbd>` e `<samp>` (a biblioteca não escapa nada em code span; o GFM
  exige `\\|` ali também), e tabela aninhada ou linha sem célula levam a
  tabela externa a HTML — em pipe, os pipes da interna e o `|` da linha
  vazia quebrariam a tabela externa;
- `*`, `_`, `$` e `<` do texto são escapados com barra invertida: `*` e
  `_` para não virarem ênfase; `$` porque este módulo introduz `$…$` como
  delimitador de fórmula e "R$ 1.000,00" ficaria ambíguo; `<` porque,
  seguido de letra, é lido como tag por qualquer renderizador (um
  `&lt;nome&gt;` do HTML viraria `<nome>` no Markdown e sumiria ao
  renderizar). `&` também, mas só quando começa uma referência de
  entidade que o CommonMark reconhece — `&nome;` com nome de entidade do
  HTML5 (`html.entities.html5`, a mesma lista que a especificação cita),
  `&#` com dígitos e `;`, `&#x` com dígitos hexadecimais e `;`: um texto
  do documento que diga "&amp;" ou "&#60;" (escrito assim no PDF, como num
  manual de HTML) sairia certo no Markdown bruto e apareceria como "&" ou
  "<" para quem lê renderizado. A referência numérica é escapada de
  qualquer tamanho porque os renderizadores divergem — medido: a
  especificação atual e o markdown-it aceitam até 7 dígitos decimais e 6
  hexadecimais, o cmark-gfm do GitHub aceita 8 dos dois —, e a barra a
  mais não muda o texto renderizado. O `&` solto ("Tom & Jerry", "P&D",
  "&foo;", "&amp" sem ponto e vírgula) fica sem barra, porque o CommonMark
  o mostra como está; com barra, seria ruído para o LLM.
  Decisão do usuário, 2026-11-09, sobre achado da revisão da frente A3 da
  reabertura da Fase 2. Os demais caracteres (`escape_misc`) **não**: nos 78
  trechos reais o escape só acrescentou ruído (`## 1\\. APRESENTAÇÃO`,
  `Acórdão 2204/2010 \\- Plenário`) e nenhum parágrafo real começava por
  marcador de estrutura. O risco que fica, aceito pelo usuário
  (2026-10-28; `$` e `<` acrescentados em 2026-10-30): um parágrafo que
  comece por "1. " ou "- " é lido como lista por um renderizador — o
  consumidor deste projeto é um LLM lendo o texto bruto, e o revisor
  humano vê o parágrafo com o texto certo;
- no início de cada linha do Markdown, depois do recuo e dos prefixos de
  bloco que abrem a linha — citação (`>`), marcador de lista (`-`, `+`,
  `*`, `1.`, `1)`) e de tarefa (`[x]`, `[ ]`), porque o conteúdo de um
  item ou de uma citação também abre bloco —, as construções do Markdown
  que **escondem** texto ao renderizar ganham barra antes do primeiro
  caractere: cerca de código (```` ``` ````, `~~~`), que engole tudo até
  o fim do documento; definição de link (`[rótulo]: destino`), que some do
  texto renderizado; e linha só de `-` ou `=`, que vira régua ou sublinha a
  linha de cima e a transforma em título (`<li>---</li>` sairia `- ---`,
  que é uma régua). Medido com o cmark-gfm do GitHub e o markdown-it. O
  risco aceito acima não valia para elas: o revisor humano não vê o texto.
  Lista, citação e título continuam sem barra, porque o texto aparece (o
  prefixo vira estrutura, e o que vem depois dele, se esconderia texto,
  ganha a barra). É uma passada sobre as linhas do Markdown já convertido,
  antes de os trechos protegidos voltarem, e não um escape nó a nó: assim
  pega a construção partida entre tags (`<span>[x]</span>: y`), depois de
  um comentário HTML que a biblioteca descarta, depois de espaço
  inseparável que a biblioteca apara, depois de uma quebra de linha no fim
  do nó anterior, e a que a própria conversão monta (`<del>~nota</del>`
  sairia `~~~nota~~`, uma cerca) — todos casos da revisão adversarial
  (2026-11-10). A régua (`<hr>`) e o bloco `<pre>` que a conversão emite
  passam protegidos. A quebra de linha no meio de um conteúdo vem da
  resposta do VLM e do HTML do OCR; o texto nativo chega da Fase 1 com as
  linhas do bloco unidas por espaço. Decisão do usuário, 2026-11-10, sobre
  achado da revisão da frente A3 da reabertura da Fase 2;
- URL solta no texto não passa por nenhum dos escapes acima, salvo o `|`
  em célula, que é cortada antes de o link ser lido: o GitHub a transforma
  em link tomando o texto cru, e uma barra dentro dela ficaria visível no
  link e corromperia o endereço (`exibe\\_conteudo` virava
  `exibe%5C_conteudo`, medido com o cmark-gfm). URL é o que o cmark-gfm do
  GitHub reconhece: `http://` ou `https://`, em qualquer caixa, não colado
  a uma letra (o cmark-gfm é mais largo que a especificação do GFM e pega
  "Disponível em: <https://…>", o formato de referência da ABNT, e
  "“https://…”"); `www.` no início, depois de espaço ou de `*`, `_`, `~`,
  `(`; com letra ou dígito logo depois de `://` ou de `www.` (sem domínio,
  ele não faz link); até o primeiro espaço ou `<`. A pontuação colada ao
  fim da URL também fica crua: o GitHub a tira do link sozinho, e
  escapada a barra entraria no link (`x\\_` virava `href=".../x%5C"`); por
  isso um `&amp;` colado ao fim sai como `&` renderizado. Decisão do
  usuário, 2026-11-10;
- espaço em branco é colapsado, espaço no fim de linha e mais de uma linha
  em branco seguida são removidos, e bloco vazio não é emitido; tag
  desconhecida perde a tag e mantém o texto.

Os trechos que não podem passar pela biblioteca (fórmula, estado da caixa
de seleção, tabela em HTML) são trocados por marcadores temporários antes
da conversão e devolvidos depois. O marcador usa dois caracteres de uso
privado do Unicode e um número de série escolhido para não ocorrer no
texto de entrada: fontes simbólicas mapeiam glifos nessa faixa (o manual
real tem 36 caracteres de uso privado do Wingdings — marcadores de lista e
sinais de visto), então "nenhum texto real contém esses caracteres" não é
premissa aceitável; com o número de série, um marcador pré-existente no
texto passa intacto e nunca é confundido com um nosso.

Marca de proveniência (Ramo 8)
------------------------------

Texto nativo sai sem marca. Texto de OCR recebe `*(texto extraído via
OCR)*` como parágrafo próprio, antes do bloco — e não colado ao parágrafo:
colado, a marca quebraria um heading (`## *(...)* 1. APRESENTAÇÃO`) e um
item de lista, e se fundiria ao texto do documento. Página em que todo
objeto de texto com conteúdo e sem falha é de OCR recebe uma nota única
no topo (`nota_de_pagina_ocr`) e nenhuma marca por bloco: não há exceção
a esconder. O teste é exato ("todo texto desta página é OCR?"), nunca uma
fração; página sem texto algum não recebe nota. Tabela com alguma célula
com texto conta como texto **nativo** no teste (célula só recebe texto
nativo, DAN-0006), embora a tabela em si não leve marca: sem isso, uma
página com um formulário e um logotipo transcrito pelo OCR receberia a
nota "todo o texto desta página foi extraído via OCR", que seria falsa.
Objeto com falha fica fora da conta porque não tem texto e será
representado pelo marcador de falha (item 10). A página é numerada a
partir de 1 no Markdown — o que o leitor humano vê no PDF — enquanto todo
índice do código segue a partir de 0.

Tabela (Ramo 5, item 8)
-----------------------

`serializar_tabela` monta um `<table>` em HTML a partir da grade
(`EstruturaTabela`: só células âncora, com `rowspan`/`colspan`) e o entrega
a `html_para_markdown`, que já decide entre pipe-table e HTML pela
presença de célula mesclada e já trata o que o GFM exige dentro de célula
(`\\|`, `<br>`, escape). Assim a grade reconstruída pelo parser da Fase 2 e
o `<table>` que o OCR emite como conteúdo (frente A1 da reabertura da Fase
2, DAN-0006) seguem **uma única** regra. A regra é a mesma do MinerU atual (qualquer
`rowspan`/`colspan` leva a tabela a HTML) e do lado HTML do Azure Document
Intelligence e do LlamaParse; Docling e PyMuPDF duplicam o texto nas
posições mescladas, que a própria documentação deles chama de
aproximação com perda — rejeitado pelo Ramo 5 porque o leitor entenderia
mais células do que existem. Pesquisa e medições em
`docs/validacao/fase3-item8-tabela-pesquisa.md`.

Forma do HTML montado: uma `<tr>` por linha da grade, inclusive `<tr></tr>`
vazio para linha sem célula ancorada — caso real do manual (p.43, linha 7,
coberta só por `rowspan` vindo de cima); sem ela todo `rowspan` seguinte
deslocaria uma linha, corrupção silenciosa da estrutura. `<td>` por âncora,
na ordem das colunas, com `rowspan`/`colspan` só quando maiores que 1;
célula vazia (`conteudo=None`) é `<td></td>`, sem texto inventado; um `<p>`
único é desembrulhado (`<td>Item</td>`), vários `<p>` ficam como a Fase 2
gravou. O que o modelo não garante e o parser garante é verificado aqui:
grade sem linha ou sem coluna e posição coberta por duas células levantam
`ValueError` (nenhum produtor emite isso; falhar alto é melhor que
serializar estrutura inventada); posição que nenhuma célula cobre vira
célula vazia, para toda linha ter `n_colunas` células — a pipe-table exige
que o cabeçalho e a linha delimitadora tenham o mesmo número de células,
senão não é reconhecida. Na pipe-table a primeira linha é o cabeçalho, por
convenção (Ramo 5: não há sinal de `<th>`), sem alinhamento.

Tabela cortada entre páginas: a ligação do item 6 (`ContinuidadeTabela`)
diz quantas linhas iniciais da continuação repetem o cabeçalho. O trecho
que é cabeça da cadeia emite a tabela inteira — as suas linhas e, de cada
continuação, as linhas a partir de `linhas_cabecalho_repetidas` —, na sua
posição na ordem de leitura; o trecho de continuação não emite a tabela
(`serializar_tabela` o recusa): no lugar dele sai a marca de continuação,
`*(continuação da tabela da página N: as linhas desta página saem lá)*`
(`marca_de_continuacao`, com a página da cabeça por `cabeca_da_cadeia`;
item 11, decisão do usuário em 2026-12-08) — sem ela, a página que só
tinha a continuação saía só com a abertura, e parecia vazia, com as linhas
dela sob outra página. A escolha pipe/HTML vale para a tabela combinada: mescla em
qualquer linha **mantida** leva tudo a HTML (mescla só nas linhas de
cabeçalho descartadas não conta). Cadeias são mapeadas por identidade
(`id`), nunca por igualdade de campos — duas tabelas iguais em páginas
diferentes são objetos distintos —, e o corte nunca cai dentro de célula
mesclada (`ContinuidadeTabela` verifica), então nenhuma célula descartada
se estende até as linhas mantidas. O que ficou entre os trechos (imagem,
cabeçalho de página não agrupado, texto que a grade não reparte — desde
a frente A2 da reabertura da Fase 2, só o de grade errada, DAN-0003) sai
na própria posição, depois da tabela combinada.

O HTML preservado é reescrito pelo BeautifulSoup: `<` e `&` do texto saem
como entidades (`&lt;`, `&amp;`) e os atributos em ordem alfabética
(`colspan` antes de `rowspan`); o espaço em branco do conteúdo é colapsado
nos dois modos. A continuação conta como texto nativo na página **dela**
no teste de página 100% OCR, onde o texto está fisicamente, embora as
linhas saiam na página da cabeça. Tabela com falha registrada não é
candidata a ligação (item 6) nem passa por aqui: vira marcador de falha
(item 10).

Imagem (Ramo 6, item 9)
-----------------------

O que a Fase 2 entrega como imagem é só a imagem **sem texto**, descrita
pelo VLM: `tipo_preliminar=IMAGEM`, `proveniencia=VLM`, `conteudo` com um
`<p>` de uma ou duas frases em português (é o que o prompt pede; o modelo
não transcreve). A imagem **com** texto nunca chega aqui como imagem com
conteúdo: a classificação a roteia ao OCR de página inteira junto com os
glifos, e a reconciliação cria um objeto novo de texto corrido com
proveniência OCR — que o item 7 serializa com a marca genérica de OCR. A
única imagem com proveniência OCR que chega é a que ficou sem OCR por
servidor indisponível: sem conteúdo, com falha, do item 10. Por isso o ramo
"transcrição de imagem" do Ramo 6 (marca própria, `*(texto extraído de
imagem via OCR)*`) **não tem código**: nenhum produtor emite imagem com
conteúdo de OCR, e este projeto não escreve ramo para estado que ninguém
produz (precedente: DAN-0005). Decisão do usuário em 2026-10-30; se a
reabertura da Fase 2 um dia preservar a origem em imagem, o ramo entra —
hoje esse estado seria recusado pelos dois serializadores, com
`ValueError`, não aceito em silêncio.

`serializar_imagem` emite `*(descrição de imagem gerada por VLM)*` como
parágrafo próprio e, depois de uma linha em branco, a descrição convertida
por `html_para_markdown`. A marca sai **sempre**, mesmo em página 100% OCR:
a nota de página fala do texto do documento; a descrição é o que nós
dizemos sobre a figura, e sem marca se leria como afirmação do documento
(Ramo 6: "o conteúdo de uma imagem sem marca é enganoso"). Imagem com falha
registrada é do item 10; imagem sem conteúdo e sem falha, ou com descrição
vazia, é estado que nenhum produtor emite e levanta `ValueError` — a
resposta vazia do VLM vira falha `VAZIO` na Fase 2, anexada ao objeto
(correção feita no item 9: até então `descrever_pagina` só devolvia a
falha na lista do documento, e a imagem chegava aqui sem conteúdo e sem
falha). O bloco repetido cuja representante é imagem (descrição idêntica
em várias páginas) sai pelo mesmo caminho, seguido da marca de páginas.

Limitação registrada no DAN-0010: em cinco das nove descrições reais do
PDF de 5 páginas, o VLM afirma que a imagem tem texto visível ("O que diz
a... Legislação", diagonal, em laranja) que o detector da Fase 1 não viu —
o texto sobrevive só parafraseado dentro da descrição, marcado como
descrição. A serialização não tenta distinguir isso: emite a descrição que
recebeu. Outras consequências de a descrição ser saída de um modelo de
linguagem, todas visíveis: Markdown cru na resposta (`**negrito**`) sai
escapado (`\\*\\*negrito\\*\\*`), e descrição que comece por marcador de
estrutura ("- ", "1. ", "# ") é renderizada como estrutura — as nove
descrições reais começam todas por "A imagem mostra"; uma eventual tag de
raciocínio do modelo (`<think>`) perderia a tag e manteria o texto, a
observar na validação com modelo real. Dois achados da revisão do item 9
na Fase 2, corrigidos em 2026-11-04 por decisão do usuário:
`descrever_pagina` passou a gravar a resposta do VLM com `<`, `>` e `&`
escapados (a resposta do modelo é texto; um "a<b" nela era lido como tag
e perdia palavras — mesma família do DAN-0006) e a decidir "resposta
vazia" por "tem alguma palavra fora de tag e de entidade", de modo que
uma resposta só de `<br>` ou `&nbsp;` vira falha `VAZIO` na Fase 2, e não
chega aqui como descrição vazia.

Falha (Ramo 7, item 10)
-----------------------

Objeto com falha registrada vira um marcador na posição que a ordem de
leitura lhe deu, em itálico entre colchetes — visível no texto bruto (o que
o LLM lê) e na renderização (o que o revisor humano vê), ao contrário de um
comentário HTML. Uma frase por `TipoFalha` (tabela do Ramo 7), nunca uma
marca genérica: `*[Conteúdo não extraído — motivo]*`, com o motivo
"ferramenta não encontrou nada nesta região" (`VAZIO`), "ferramenta entrou
em loop de repetição após N tentativa(s)" (`LOOP`; sem o "após" quando o
número não é observável), "erro da ferramenta: mensagem"
(`ERRO_FERRAMENTA`, o único que expõe a mensagem livre — numa linha só,
com `*`, `_`, `[`, `]`, `<` e barra invertida escapados, para não romper o
itálico nem o colchete, e `&` de referência de entidade, pela regra do
texto) e "servidor de OCR/VLM indisponível"
(`SERVIDOR_INDISPONIVEL`, ferramenta pela proveniência do objeto). Página e
bbox da falha não entram na marca: a posição já é a do objeto.

O que a Fase 2 produz hoje (lido no código): toda falha anexada a um objeto
é única (`objeto.falhas = [falha]` em todos os produtores); `VAZIO` vem da
reconciliação (glifo ou imagem com texto sem bloco do OCR por cima) e do
VLM (resposta vazia), `ERRO_FERRAMENTA` e `LOOP` do VLM, e
`SERVIDOR_INDISPONIVEL` do orquestrador, para OCR e para VLM. Erro e loop
do OCR de página inteira são falhas do bloco, não do objeto — os objetos
sob o bloco viram `VAZIO`, com a mensagem "nenhum bloco cobriu esta
região", que nesse caso é falsa: um bloco cobriu, e errou. Propagar o tipo
da falha do bloco aos objetos sob ele é decisão para a reabertura da Fase 2
(achado da revisão do item 10), não deste módulo. Também da Fase 2: o `N`
de "tentativa(s)" é o que o produtor gravou. Até a frente E da reabertura
(2026-11-13) o VLM gravava 1 embora o cliente do Surya faça até quatro
gerações antes de desistir; desde então o número é exato quando existe (o
loop do VLM que o cliente também viu como loop sai com 4, as gerações do
pedido) e `None` quando não é observável (o loop do OCR, que pode vir do
resultado de página inteira), e aí a frase sai sem ele. O mapeamento
cobre o tipo inteiro (um valor sem frase seria buraco no contrato, e
`_motivo` levanta `ValueError`). A frase de `TIMEOUT` da tabela do Ramo 7,
"tempo esgotado após N tentativa(s)", saiu junto com o valor em 2026-11-11
(frente D da reabertura da Fase 2): ele não tinha produtor — o cliente do
Surya devolve o timeout esgotado como `error=True` genérico, que os
adaptadores gravam como `ERRO_FERRAMENTA` (ver `TipoFalha`).

Objeto com conteúdo **e** falha é estado que nenhum produtor emite
(`ValueError`, como nos outros serializadores): escolher entre marcador e
conteúdo seria decisão nova, e a Anatomia diz que a falha encerra o
tratamento do objeto. Tabela com falha e imagem com falha recebem o mesmo
marcador — o item 6 já não liga tabela com falha, e `e_imagem_serializavel`
a recusa. Falha não conta para o teste de página 100% OCR nem para o bloco
repetido (o item 3 não a agrupa).

Variante com contagem, para o item 11 (decisão do usuário, 2026-11-04): a
coluna que o OCR omitiu na página 3 do Diário Oficial (DAN-0009) gera 250
falhas `VAZIO` consecutivas na ordem de leitura, e 250 marcadores iguais em
sequência são saída inútil para quem lê. `marcador_de_falha(falha,
proveniencia, quantidade=N)` emite `*[Conteúdo não extraído em N regiões
consecutivas — motivo]*`; dois marcadores são "iguais" quando o texto da
variante singular coincide, que é o critério que o orquestrador usa para
colapsar uma sequência.

Limitações (visíveis): texto nativo que a grade não reparte (grade errada,
DAN-0003) sai solto, depois da tabela — o que atravessava células e os
rótulos de coluna fundidos numa célula só são repartidos desde a frente A2
da reabertura da Fase 2 (2026-11-30); cabeçalho de
várias linhas numa pipe-table vira linhas de corpo, com o texto intacto (só
HTML tem cabeçalho de várias linhas, e tabela com cabeçalho repetido de
várias linhas tende a ter título mesclado e sair em HTML); linha de dados
idêntica à última linha do cabeçalho é descartada pelo item 6; `|` dentro
de fórmula numa célula leva a tabela a HTML. `<` seguido de letra no texto
nativo de uma célula, que era lido como tag (em pipe o resto da célula e a
célula seguinte se fundiam, em HTML o resto virava atributo), chega
escapado desde a frente A3 da reabertura da Fase 2 e sai `\\<`.

Bloco repetido (Ramo 2)
-----------------------

Mostra a representante (primeira ocorrência) pelo mesmo caminho do texto e
anexa a marca de páginas: faixa contígua (`*(repetido nas páginas 1–48)*`),
páginas não contíguas listadas (`*(repetido nas páginas 1, 3 e 5)*`) ou
faixas mistas (`1–3 e 5`) — formas diferentes para coisas diferentes, como
o Ramo 2 exigiu, porque ocorrência não contígua é sinal de que talvez não
seja um cabeçalho de verdade. Quando as ocorrências variam por contador, o
intervalo de cada contador fica exposto (`*(repetido nas páginas 10–11;
contador de 1 a 2)*`): é a mitigação prometida no item 3 para a
ambiguidade "ANEXO 1"/"ANEXO 2" agrupados como contador de página — o
mapeamento valor↔página continua recuperável pelo leitor. Dois contadores
("Página 1 de 4 1", caso real do item 3) saem como dois intervalos.

Limitações, todas visíveis
--------------------------

- Parágrafo que começa por marcador de estrutura ("1. ", "1) ", "- ",
  "+ ", "# ", "> ") é renderizado como estrutura, com o texto certo
  (escape desligado; as construções que escondem texto são escapadas, ver
  acima); linhas de texto com `|` seguidas de uma linha de hifens e `|`
  podem ser lidas como tabela; a barra invertida do texto não é escapada,
  então um "a \\| b" do documento é lido como "a | b" (zero ocorrências no
  corpus).
- Referência de entidade montada através de nós de texto não é escapada:
  `&amp;<small>copy</small>;` (a biblioteca descarta a tag) sai `&copy;` e
  é renderizado "©". Só HTML do OCR chegaria a isso; o texto nativo é um
  nó só.
- URL solta, no GitHub: o link inclui o que o cmark-gfm não tira do fim —
  o `>` de "<https://…>" e as aspas curvas de "“https://…”" entram no
  endereço (o texto aparece certo); um `<` logo depois da URL perde a
  barra que o escapa (o link do cmark-gfm a inclui), e o que vem depois
  pode virar HTML; `ftp://`, que o GitHub também liga, não está na regra
  e é escapado como texto. Num renderizador sem autolink: `_` depois de
  `/` ou `*` no meio da URL, com outro adiante na linha, abrem ênfase; um
  `&amp;` no meio da URL é mostrado como `&`; a URL que abre um nó de
  texto colado a uma letra de outro nó (`ver<span>https://…</span>`) fica
  crua, embora o GitHub não a ligue. Nenhum caso no corpus (as quatro URLs
  do manual não têm `_`, `*`, `&` nem `<` por perto).
- `~…~` de subscrito é renderizado como tachado pelo GitHub (que aceita
  um til simples); `^…^` não é CommonMark. Nos dois casos o texto está
  inteiro e um LLM lê a convenção (pandoc); o usuário manteve a convenção
  ciente disso (2026-10-30). A troca por `<sup>`/`<sub>` literais continua
  reversível.
- Caixa de seleção fora de item de lista sai como `[x]`/`[ ]` sem o
  marcador `- `, que só existe em lista; fórmula em bloco no meio de um
  parágrafo fica `$$…$$` onde o `<math>` estava; duas fórmulas coladas
  saem `$a$$b$`.
- A conversão de `<table>` em HTML do conteúdo não tem distinção de
  cabeçalho: a primeira linha é o cabeçalho da pipe-table por convenção da
  biblioteca, como o Ramo 5 já aceitou para a tabela sem `<th>`; lista
  dentro de célula de pipe-table é achatada em texto corrido pela
  biblioteca (parágrafos saem separados por `<br>`); numa tabela
  aninhada, as `<tr>` internas também saem uma por linha. Tabela com
  `<caption>` ou com linhas de tamanhos diferentes fica em HTML (desde a
  frente A1 da reabertura da Fase 2; antes, a pipe-table saía sem a linha
  delimitadora, ou o renderizador cortava as células a mais).
- Tag HTML desconhecida (fora do inventário acima) perde a formatação,
  mantém o texto.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from html import unescape
from html.entities import html5

from bs4 import BeautifulSoup, NavigableString, Tag
from markdownify import ATX, BACKSLASH, STRIP, MarkdownConverter, should_remove_whitespace_outside

from pdf_extractor.fase3.cabecalho_rodape import tokens_sem_tags
from pdf_extractor.fase3.modelos import BlocoRepetido, ContinuidadeTabela
from pdf_extractor.modelos import (
    CelulaTabela,
    EstruturaTabela,
    FalhaRegistrada,
    ObjetoGeometrico,
    Proveniencia,
    TipoFalha,
    TipoObjeto,
)

MARCA_OCR = "*(texto extraído via OCR)*"
MARCA_DESCRICAO_VLM = "*(descrição de imagem gerada por VLM)*"
_ESCAPE_NA_MENSAGEM = re.compile(r"([\\*_\[\]<])")
# `&` seguido do que o CommonMark lê como referência: numérica decimal,
# numérica hexadecimal (de qualquer tamanho; os renderizadores divergem no
# limite), ou nome (grupo 1, com o `;`) — o nome só conta se estiver na
# lista de entidades do HTML5, conferida em `_escapar_referencia_de_entidade`.
_REFERENCIA_DE_ENTIDADE = re.compile(r"&(?=#[0-9]+;|#[xX][0-9a-fA-F]+;|([A-Za-z][A-Za-z0-9]*;))")
# Construção do Markdown que esconde texto quando abre a linha: cerca de
# código, definição de link, linha só de `-` ou `=` (régua ou sublinhado de
# título). O padrão completo, com o recuo e os prefixos de bloco que podem
# vir antes, é montado por `html_para_markdown` (precisa do marcador de
# trecho protegido daquela chamada).
_CONSTRUCAO_QUE_ESCONDE_TEXTO = r"`{3}|~{3}|\[[^\n]*\]:|[-=][-= \t]*$"
# URL solta como o cmark-gfm do GitHub a reconhece (autolink estendido):
# `http://`/`https://` em qualquer caixa, não colado a uma letra; `www.`
# no início, depois de espaço ou de `*`, `_`, `~`, `(`; letra ou dígito logo
# depois; até o espaço ou o `<`, com o que vier colado ao fim (ver a
# docstring do módulo).
_URL_SOLTA = re.compile(r"(?:(?<![A-Za-z])(?i:https?)://|(?<![^\s*_~(])www\.)(?=[^\W_])[^\s<]*")
_NOME_DA_FERRAMENTA = {Proveniencia.OCR: "OCR", Proveniencia.VLM: "VLM"}

_INICIO_PROTEGIDO = ""
_FIM_PROTEGIDO = ""
_MATH = re.compile(r"<math\b([^>]*)>(.*?)</math>", re.DOTALL | re.IGNORECASE)
_DISPLAY_BLOCK = re.compile(r"""display\s*=\s*["']?block""", re.IGNORECASE)
_CHECKBOX = re.compile(r"<input\b([^>]*)/?>", re.IGNORECASE)
_TIPO_CHECKBOX = re.compile(r"""type\s*=\s*["']?checkbox""", re.IGNORECASE)
_MARCADA = re.compile(r"(?:^|\s)checked(?=[\s=/>]|$)", re.IGNORECASE)
_BR_EM_CELULA = re.compile(r"<br\s*/?>", re.IGNORECASE)
_FECHAMENTO_DE_HEADING = re.compile(r"(\s)(#+)$")
_ESPACO_NO_FIM_DA_LINHA = re.compile(r"[ \t]+(?=\n)")
_LINHAS_EM_BRANCO_SEGUIDAS = re.compile(r"\n{3,}")
_ABRE_LINHA_DE_TABELA = re.compile(r"\s*(<tr\b)", re.IGNORECASE)
_FECHA_LINHA_DE_TABELA = re.compile(r"(</tr>)\s*", re.IGNORECASE)
_ESPACO_EM_VOLTA_DE_QUEBRA = re.compile(r"[ \t]*\n[ \t]*")
_P_UNICO = re.compile(r"^\s*<p>((?:(?!</?p\b).)*)</p>\s*$", re.DOTALL | re.IGNORECASE)


class _Protecao:
    """Trechos que atravessam o markdownify intactos, no lugar de marcadores.

    O marcador é `U+E000 série:índice U+E001`; a série é o menor inteiro
    cujo prefixo `U+E000 série:` não ocorre no texto de entrada (já sem
    entidades), então nenhum caractere pré-existente do documento pode ser
    confundido com um marcador nosso, e nenhum índice sai do intervalo.
    """

    def __init__(self, html: str) -> None:
        self.trechos: list[str] = []
        texto = unescape(html)
        self.serie = 0
        while f"{_INICIO_PROTEGIDO}{self.serie}:" in texto:
            self.serie += 1
        self.padrao = re.compile(f"{_INICIO_PROTEGIDO}{self.serie}:(\\d+){_FIM_PROTEGIDO}")

    def proteger(self, texto: str) -> str:
        """Guarda `texto` e devolve o marcador que o representa."""
        self.trechos.append(texto)
        return f"{_INICIO_PROTEGIDO}{self.serie}:{len(self.trechos) - 1}{_FIM_PROTEGIDO}"

    def trechos_em(self, texto: str) -> list[str]:
        """Os trechos cujos marcadores aparecem em `texto`."""
        return [self.trechos[int(m.group(1))] for m in self.padrao.finditer(texto)]

    def restaurar(self, markdown: str) -> str:
        """Devolve os trechos ao lugar dos marcadores.

        Em laço, porque um trecho protegido pode conter outro marcador (uma
        fórmula dentro de uma tabela em HTML): `re.sub` não reexamina o que
        acabou de inserir. Termina porque nenhum trecho contém o próprio
        marcador.
        """
        while self.padrao.search(markdown):
            markdown = self.padrao.sub(lambda m: self.trechos[int(m.group(1))], markdown)
        return markdown


def _conteudo_inline(no) -> bool:
    """Texto não vazio ou tag que não é de bloco — o que uma quebra de linha separa."""
    if isinstance(no, Tag):
        return not should_remove_whitespace_outside(no)
    return bool(str(no).strip())


def _quebra_separa_algo(el: Tag) -> bool:
    """`<br>` com conteúdo inline antes e depois, dentro do mesmo pai."""
    antes = any(_conteudo_inline(irmao) for irmao in el.previous_siblings)
    depois = any(_conteudo_inline(irmao) for irmao in el.next_siblings)
    return antes and depois


def _ha_conteudo_antes(el: Tag) -> bool:
    """Algum irmão anterior com texto, de bloco ou inline (um `<p></p>` vazio
    ou um `<br>` solto antes do primeiro parágrafo não contam)."""
    return any(
        (irmao.get_text(strip=True) if isinstance(irmao, Tag) else str(irmao).strip()) for irmao in el.previous_siblings
    )


def _texto_solto_depois(el: Tag) -> bool:
    """Depois do parágrafo vem texto, ou tag inline com texto, que não é outro
    `<p>` (esse põe a própria quebra antes de si)."""
    for irmao in el.next_siblings:
        if isinstance(irmao, Tag):
            return irmao.name != "p" and bool(irmao.get_text(strip=True))
        if str(irmao).strip():
            return True
    return False


def _em_celula(parent_tags) -> bool:
    return "td" in parent_tags or "th" in parent_tags


def _escapar_inicio_de_linha(markdown: str, protecao: _Protecao) -> str:
    """Barra antes da construção que esconde texto (ver a docstring do
    módulo) no início de cada linha do Markdown já convertido, depois do
    recuo e dos prefixos de bloco que abrem a linha: citação (`>`),
    marcador de lista (`-`, `+`, `*`, `1.`, `1)`) e de tarefa (`[x]`,
    `[ ]`), ou o marcador de um trecho protegido — a caixa de seleção ainda
    está protegida neste ponto. Roda antes de os trechos protegidos
    voltarem, para nunca tocar fórmula, tabela em HTML, régua nem bloco
    `<pre>` da própria conversão."""
    prefixo = rf"(?:>|(?:[-+*]|\d{{1,9}}[.)]|\[[ xX]\]|{protecao.padrao.pattern})(?=[^\S\n]))"
    padrao = re.compile(
        rf"^((?:[^\S\n]*{prefixo})*[^\S\n]*)(?={_CONSTRUCAO_QUE_ESCONDE_TEXTO})",
        re.MULTILINE,
    )
    return padrao.sub(lambda ocorrencia: ocorrencia.group(1) + "\\", markdown)


def _separar_urls(texto: str) -> list[tuple[str, bool]]:
    """`texto` em trechos `(trecho, é URL)`, na ordem. A URL vai até o espaço
    ou o `<`, com a pontuação colada ao fim: o GFM a tira do link sozinho,
    e uma barra de escape ali entraria no link."""
    trechos: list[tuple[str, bool]] = []
    posicao = 0
    for ocorrencia in _URL_SOLTA.finditer(texto):
        trechos.append((texto[posicao : ocorrencia.start()], False))
        trechos.append((ocorrencia.group(), True))
        posicao = ocorrencia.end()
    trechos.append((texto[posicao:], False))
    return [trecho for trecho in trechos if trecho[0]]


class _Conversor(MarkdownConverter):
    """As opções fixas do projeto e o tratamento de célula, quebra e heading.

    Uma instância por chamada de `html_para_markdown`; o cache de funções de
    conversão é por instância e barato, e nenhum estado de documento fica
    na classe. Recebe a proteção da chamada para guardar a régua e o bloco
    `<pre>` que ela mesma emite.
    """

    def __init__(self, protecao: _Protecao, **options) -> None:
        super().__init__(**options)
        self._protecao = protecao

    class Options(MarkdownConverter.DefaultOptions):
        heading_style = ATX
        newline_style = BACKSLASH
        bullets = "-"
        sup_symbol = "^"
        sub_symbol = "~"
        escape_misc = False
        escape_asterisks = True
        escape_underscores = True
        table_infer_header = True
        strip_document = STRIP

    def convert_br(self, el, text, parent_tags):
        # Quebra sem texto de um dos lados não quebra nada: a biblioteca
        # deixaria uma barra invertida solta (`a\`), ou colada ao `**` de
        # fechamento quando o `<br>` é o último filho de um `<b>`. O espaço
        # devolvido separa as palavras dos dois lados da tag inline e é
        # removido nas pontas de um bloco.
        if not _quebra_separa_algo(el):
            return " " + text if text else " "
        # Dentro de célula (`_inline` vem de td/th e de heading), a
        # biblioteca troca a quebra por espaço; o Ramo 5 quer `<br>`
        # literal, que o GFM aceita em pipe-table. Heading continua com
        # espaço: `<br>` em título é quebra visual, não conteúdo.
        if _em_celula(parent_tags):
            return "<br>" + text
        return super().convert_br(el, text, parent_tags)

    def convert_p(self, el, text, parent_tags):
        # Parágrafos dentro de célula de pipe-table: separados por `<br>`
        # (Ramo 5), em vez do espaço duplo com que a biblioteca os cola —
        # também do texto solto que venha antes ou depois do parágrafo.
        if _em_celula(parent_tags):
            texto = text.strip()
            if not texto:
                return ""
            antes = "<br>" if _ha_conteudo_antes(el) else ""
            depois = "<br>" if _texto_solto_depois(el) else ""
            return antes + texto + depois
        return super().convert_p(el, text, parent_tags)

    def convert_code(self, el, text, parent_tags):
        # O GFM exige `\|` também dentro de code span numa célula; a
        # biblioteca pula o escape em `_noformat`, então o `|` é escapado aqui.
        if _em_celula(parent_tags):
            text = text.replace("|", "\\|")
        return super().convert_code(el, text, parent_tags)

    convert_kbd = convert_code
    convert_samp = convert_code

    def convert_hN(self, n, el, text, parent_tags):
        if not text.strip():
            return ""
        # "## Tópico #": CommonMark apaga o `#` final como sequência de
        # fechamento; com a barra ele volta a ser texto.
        return super().convert_hN(n, el, _FECHAMENTO_DE_HEADING.sub(r"\1\\\2", text.strip()), parent_tags)

    def convert_hr(self, el, text, parent_tags):
        # A régua que a própria conversão emite (`---`) passa protegida pela
        # passada que escapa a linha só de hifens do texto (ver
        # `_escapar_inicio_de_linha`).
        return "\n\n" + self._protecao.proteger(super().convert_hr(el, text, parent_tags).strip()) + "\n\n"

    def convert_pre(self, el, text, parent_tags):
        # O bloco `<pre>` vira cerca de código pela biblioteca; a cerca é
        # nossa, não do texto, e passa protegida pela mesma passada. Fora do
        # vocabulário do Surya e do corpus — defesa, não caso medido.
        bloco = super().convert_pre(el, text, parent_tags)
        if not bloco.strip():
            return bloco
        return "\n\n" + self._protecao.proteger(bloco.strip("\n")) + "\n\n"

    def escape(self, text, parent_tags):
        # URL solta fica crua: o GFM a transforma em link tomando o texto
        # como está, e uma barra dentro dela apareceria no link e corromperia
        # o endereço (decisão do usuário, 2026-11-10).
        text = "".join(
            trecho if e_url else self._escapar_fora_de_url(trecho, parent_tags) for trecho, e_url in _separar_urls(text)
        )
        # `|` dentro de célula de pipe-table abriria uma coluna a mais e
        # desalinharia a tabela do cabeçalho em silêncio; o GFM aceita `\|`
        # — também dentro de URL, porque a célula é cortada antes de o link
        # ser lido. Fora de célula o caractere não é estrutural
        # (escape_misc desligado).
        if _em_celula(parent_tags):
            text = text.replace("|", "\\|")
        return text

    def _escapar_fora_de_url(self, text, parent_tags):
        text = super().escape(text, parent_tags)
        # `$`: este módulo introduz `$…$` como delimitador de fórmula, e
        # "R$ 1.000,00" ficaria ambíguo. `<`: seguido de letra é lido como
        # tag por qualquer renderizador, e um `&lt;nome&gt;` do HTML viraria
        # `<nome>` no Markdown. CommonMark aceita barra antes de qualquer
        # pontuação ASCII. Fórmula e tabela em HTML não passam por aqui
        # (trechos protegidos). Decisão do usuário, 2026-10-30.
        text = text.replace("$", "\\$").replace("<", "\\<")
        # `&` que começa referência de entidade: "&amp;" do texto seria
        # mostrado como "&" ao renderizar (decisão do usuário, 2026-11-09).
        return _escapar_referencia_de_entidade(text)


def _escapar_referencia_de_entidade(texto: str) -> str:
    """Barra antes de todo `&` que o CommonMark leria como referência de
    entidade (ver a docstring do módulo); `&` solto e `&nome;` com nome que
    não é entidade do HTML5 ficam como estão."""
    return _REFERENCIA_DE_ENTIDADE.sub(
        lambda ocorrencia: "&" if ocorrencia.group(1) is not None and ocorrencia.group(1) not in html5 else "\\&",
        texto,
    )


def _formula(protecao: _Protecao, ocorrencia: re.Match[str]) -> str:
    atributos, latex = ocorrencia.group(1), unescape(ocorrencia.group(2))
    latex = " ".join(latex.split()).strip("$ ")
    if not latex:
        return ""
    if _DISPLAY_BLOCK.search(atributos):
        return protecao.proteger(f"$${latex}$$")
    return protecao.proteger(f"${latex}$")


def _caixa_de_selecao(protecao: _Protecao, ocorrencia: re.Match[str]) -> str:
    atributos = ocorrencia.group(1)
    if not _TIPO_CHECKBOX.search(atributos):
        return ""
    marcada = _MARCADA.search(atributos) is not None
    return protecao.proteger("[x]" if marcada else "[ ]") + " "


def _tem_celula_mesclada(tabela: Tag) -> bool:
    """`rowspan`/`colspan` maior que 1, ou `rowspan="0"` (até o fim da seção),
    em alguma célula — lido do atributo, não do texto (uma célula que diga
    "colspan=2" não é mescla)."""
    for celula in tabela.find_all(["td", "th"]):
        for atributo in ("rowspan", "colspan"):
            valor = celula.get(atributo)
            if not isinstance(valor, str) or not valor.strip().isdigit():
                continue
            numero = int(valor)
            if numero > 1 or (atributo == "rowspan" and numero == 0):
                return True
    return False


def _tem_barra_protegida(tabela: Tag, protecao: _Protecao) -> bool:
    """Alguma célula com fórmula (trecho protegido) que contém `|`."""
    return any(
        "|" in trecho for celula in tabela.find_all(["td", "th"]) for trecho in protecao.trechos_em(celula.get_text())
    )


def _exige_html(tabela: Tag, protecao: _Protecao) -> bool:
    """O que uma pipe-table não representa: célula mesclada; fórmula com `|`
    numa célula; tabela aninhada (os pipes da interna vazariam para a linha
    da externa); linha sem célula (sairia um `|` solto, que encerra a
    pipe-table); linhas com números diferentes de células; `<caption>`.

    Os dois últimos vêm da revisão da frente A1 da reabertura da Fase 2
    (decisão do usuário, 2026-12-07), quando o `<table>` do OCR passou a
    chegar aqui como conteúdo: uma linha com mais células que o cabeçalho
    fica no Markdown cru, mas o cmark-gfm e o markdown-it descartam as
    células a mais ao renderizar (o GFM corta a linha no número de colunas
    do cabeçalho); e o `<caption>` sai como parágrafo antes da primeira
    linha, que deixa a pipe-table sem a linha delimitadora — não vira
    tabela em nenhum dos dois. A grade do parser sem mescla nunca cai
    aqui por isso — toda linha tem `n_colunas` células
    (`serializar_tabela`); com mescla, já vai a HTML pela mescla."""
    larguras = {len(linha.find_all(["td", "th"], recursive=False)) for linha in tabela.find_all("tr")}
    return (
        _tem_celula_mesclada(tabela)
        or _tem_barra_protegida(tabela, protecao)
        or tabela.find("table") is not None
        or 0 in larguras
        or len(larguras) > 1
        or tabela.find("caption") is not None
    )


def _proteger_tabelas_em_html(protecao: _Protecao, html: str) -> str:
    """Tabela que fica em HTML (Ramo 5) é trocada pelo marcador; as outras
    seguem para o markdownify, que as converte em pipe-table.

    Fica em HTML a tabela com célula mesclada, com fórmula contendo `|` numa
    célula, com tabela aninhada, com linha sem célula, com linhas de
    números diferentes de células ou com `<caption>` (`_exige_html`). O
    HTML preservado é o da própria tabela com o espaço em
    branco colapsado, `<br/>` normalizado para `<br>` e uma `<tr>` por
    linha — legível para o revisor humano e, sem linha em branco dentro,
    um único bloco HTML para o CommonMark —, entre linhas em branco para
    sair como bloco. Só a tabela mais externa decide — uma aninhada vai
    junto com a que a contém. Fórmula e caixa de seleção já foram
    convertidas antes desta etapa, então dentro do HTML preservado elas
    aparecem como `$…$` e `[x]`.
    """
    soup = BeautifulSoup(html, "html.parser")
    externas = [tabela for tabela in soup.find_all("table") if tabela.find_parent("table") is None]
    if not externas:
        return html
    for tabela in externas:
        if _exige_html(tabela, protecao):
            # As linhas em branco vão dentro do trecho protegido: fora dele a
            # biblioteca colapsaria o espaço em branco do nó de texto.
            tabela.replace_with(NavigableString(protecao.proteger(f"\n\n{_formatar_tabela_html(str(tabela))}\n\n")))
    return str(soup)


def _formatar_tabela_html(html: str) -> str:
    """Espaço em branco colapsado, `<br/>` normalizado, uma `<tr>` por linha,
    nenhuma linha em branco."""
    plano = _BR_EM_CELULA.sub("<br>", " ".join(html.split()))
    plano = _FECHA_LINHA_DE_TABELA.sub(r"\1\n", _ABRE_LINHA_DE_TABELA.sub(r"\n\1", plano))
    return _ESPACO_EM_VOLTA_DE_QUEBRA.sub("\n", plano).strip()


def html_para_markdown(html: str) -> str:
    """Converte o HTML de um `conteudo` da Fase 2 em Markdown.

    Devolve o Markdown sem quebras de linha nas pontas; string vazia para
    conteúdo vazio ou só de espaço. Feita para servir também célula de
    tabela (item 8) e descrição de imagem (item 9), que passam pelo mesmo
    caminho. As conversões e os motivos estão na docstring do módulo.
    """
    if not html or not html.strip():
        return ""
    protecao = _Protecao(html)
    preparado = _MATH.sub(lambda m: _formula(protecao, m), html)
    preparado = _CHECKBOX.sub(lambda m: _caixa_de_selecao(protecao, m), preparado)
    preparado = _proteger_tabelas_em_html(protecao, preparado)
    markdown = _escapar_inicio_de_linha(_Conversor(protecao).convert(preparado), protecao)
    markdown = protecao.restaurar(markdown)
    markdown = _ESPACO_NO_FIM_DA_LINHA.sub("", markdown)
    return _LINHAS_EM_BRANCO_SEGUIDAS.sub("\n\n", markdown).strip()


@dataclass(frozen=True)
class ContextoPagina:
    """O que a serialização de um objeto precisa saber sobre a página dele.

    `numero` é o índice da página a partir de zero (convenção do código);
    a nota e as marcas mostram `numero + 1`. `toda_ocr` é o teste exato do
    Ramo 8: a página tem ao menos um objeto de texto com conteúdo e sem
    falha, e todos eles têm proveniência OCR.
    """

    numero: int
    toda_ocr: bool

    def __post_init__(self) -> None:
        if self.numero < 0:
            raise ValueError(f"ContextoPagina exige numero >= 0 (recebido {self.numero})")


def e_texto_serializavel(objeto: ObjetoGeometrico) -> bool:
    """Objeto que `serializar_texto` aceita: texto com conteúdo, sem falha
    registrada e sem estrutura de tabela, de proveniência nativa ou de OCR,
    que não seja imagem. Imagem descrita pelo VLM é do item 9; objeto com
    falha, inclusive imagem, do item 10; tabela, do item 8. A transcrição de
    uma imagem com texto absorvida por um bloco do OCR chega da Fase 2 como
    texto corrido de OCR (ver a validação da reabertura do item 5 da Fase 2)
    e entra aqui como qualquer texto de OCR."""
    return (
        bool(objeto.conteudo)
        and not objeto.falhas
        and objeto.estrutura_tabela is None
        and objeto.tipo_preliminar is not TipoObjeto.IMAGEM
        and objeto.proveniencia in (Proveniencia.NATIVA, Proveniencia.OCR)
    )


def _tem_tokens(html: str | None) -> bool:
    """Ao menos um token fora das tags, com as entidades resolvidas (`<p></p>`
    e `<p>&nbsp;</p>` não contam para nada)."""
    return bool(tokens_sem_tags(html or ""))


def _tem_texto(objeto: ObjetoGeometrico) -> bool:
    """Texto serializável que produz algo."""
    return e_texto_serializavel(objeto) and _tem_tokens(objeto.conteudo)


def _proveniencias_do_texto(objetos: Sequence[ObjetoGeometrico]) -> list[Proveniencia]:
    """A proveniência de cada coisa que a página emite como texto: objetos de
    texto com conteúdo e tabelas com alguma célula com texto (sempre
    nativa — célula só recebe texto nativo, DAN-0006)."""
    proveniencias: list[Proveniencia] = []
    for objeto in objetos:
        if _tem_texto(objeto):
            proveniencias.append(objeto.proveniencia)
        elif (
            objeto.estrutura_tabela is not None
            and not objeto.falhas
            and any(_tem_tokens(celula.conteudo) for celula in objeto.estrutura_tabela.celulas)
        ):
            proveniencias.append(Proveniencia.NATIVA)
    return proveniencias


def contexto_da_pagina(numero: int, objetos: Sequence[ObjetoGeometrico]) -> ContextoPagina:
    """Decide, pelo critério binário do Ramo 8, se a página é 100% OCR.

    `objetos` são os objetos do corpo da página — depois de o item 3 ter
    tirado cabeçalho/rodapé repetido, que saem no topo do documento com
    marca própria. Conta o que a página emite como texto: objetos de texto
    com conteúdo e tabelas com alguma célula com texto (nativo, por
    construção); imagem, vetor decorativo, objeto com falha, texto vazio e
    tabela vazia não entram na conta — a nota fala do texto da página, e um
    `*(texto extraído via OCR)*` por bloco só faz sentido quando existe
    texto nativo na mesma página para contrastar.
    """
    proveniencias = _proveniencias_do_texto(objetos)
    toda_ocr = bool(proveniencias) and all(p is Proveniencia.OCR for p in proveniencias)
    return ContextoPagina(numero=numero, toda_ocr=toda_ocr)


def nota_de_pagina_ocr(contexto: ContextoPagina) -> str:
    """A nota única do topo de uma página 100% OCR; vazia para as demais."""
    if not contexto.toda_ocr:
        return ""
    return f"*(Página {contexto.numero + 1}: todo o texto desta página foi extraído via OCR)*"


def serializar_texto(objeto: ObjetoGeometrico, contexto: ContextoPagina) -> str:
    """Markdown de um objeto de texto, com a marca de OCR quando a página é mista.

    Só aceita o que `e_texto_serializavel` aprova — os outros tipos têm
    serializador próprio nos itens seguintes, e aceitá-los aqui esconderia
    um despacho errado. A marca sai como parágrafo próprio antes do bloco
    (ver docstring do módulo); nativo sai sem marca; em página 100% OCR a
    nota de página substitui todas as marcas; texto que não produz Markdown
    não emite nada, nem a marca.
    """
    if not e_texto_serializavel(objeto):
        raise ValueError(
            "serializar_texto só aceita objeto de texto com conteúdo, sem falha e sem tabela, "
            f"de proveniência nativa ou OCR (recebido tipo_preliminar={objeto.tipo_preliminar!r}, "
            f"proveniencia={objeto.proveniencia!r}, falhas={len(objeto.falhas)}, estrutura_tabela="
            f"{'presente' if objeto.estrutura_tabela is not None else 'ausente'}, "
            f"conteudo={'presente' if objeto.conteudo else 'ausente'})"
        )
    markdown = html_para_markdown(objeto.conteudo or "")
    if markdown and objeto.proveniencia is Proveniencia.OCR and not contexto.toda_ocr:
        return f"{MARCA_OCR}\n\n{markdown}"
    return markdown


def _faixas(paginas: tuple[int, ...]) -> list[tuple[int, int]]:
    """Agrupa páginas consecutivas em faixas (início, fim), já a partir de 1."""
    faixas: list[tuple[int, int]] = []
    for pagina in paginas:
        numero = pagina + 1
        if faixas and faixas[-1][1] == numero - 1:
            faixas[-1] = (faixas[-1][0], numero)
        else:
            faixas.append((numero, numero))
    return faixas


def _lista_em_portugues(itens: list[str]) -> str:
    if len(itens) == 1:
        return itens[0]
    return ", ".join(itens[:-1]) + " e " + itens[-1]


def descrever_paginas(paginas: tuple[int, ...]) -> str:
    """"1–48", "1, 3 e 5" ou "1–3 e 5": faixa contígua com travessão curto,
    páginas isoladas listadas, nunca uma forma mascarada como a outra."""
    return _lista_em_portugues(
        [f"{inicio}–{fim}" if inicio != fim else f"{inicio}" for inicio, fim in _faixas(paginas)]
    )


def _intervalos_dos_contadores(bloco: BlocoRepetido) -> list[tuple[int, int]]:
    """Para cada token que varia entre as ocorrências, (menor, maior) valor
    entre todas elas, comparando token a token, na ordem.

    O item 3 garante que todo token que varia é numérico; o mínimo e o
    máximo são tomados sobre todas as ocorrências, e não só sobre a
    primeira e a última, para o intervalo valer também para um bloco
    construído fora do detector.
    """
    tokens_por_ocorrencia = [tokens_sem_tags(ocorrencia.conteudo or "") for ocorrencia in bloco.ocorrencias]
    intervalos: list[tuple[int, int]] = []
    for posicao, token_representante in enumerate(tokens_por_ocorrencia[0]):
        valores = {tokens[posicao] for tokens in tokens_por_ocorrencia if posicao < len(tokens)}
        if len(valores) > 1 and all(valor.isdecimal() for valor in valores):
            numeros = [int(valor) for valor in valores]
            intervalos.append((min(numeros), max(numeros)))
    return intervalos


def marca_de_paginas(bloco: BlocoRepetido) -> str:
    """A marca que acompanha um bloco repetido: páginas reais e, se as
    ocorrências variam por contador, o intervalo de cada contador."""
    descricao = f"repetido nas páginas {descrever_paginas(bloco.paginas)}"
    intervalos = _intervalos_dos_contadores(bloco)
    if intervalos:
        descricao += "; " + _lista_em_portugues([f"contador de {menor} a {maior}" for menor, maior in intervalos])
    return f"*({descricao})*"


def serializar_bloco_repetido(bloco: BlocoRepetido) -> str:
    """Markdown de um cabeçalho/rodapé repetido: a representante, pelo
    mesmo caminho do texto ou da imagem, seguida da marca de páginas.

    O bloco sai no topo do documento, fora de qualquer página, então a
    nota de página 100% OCR nunca o cobre: representante de OCR leva a
    marca por bloco (Ramo 8, "OCR é marcado"), nativa sai sem marca, imagem
    (descrição de VLM idêntica em duas ou mais páginas) leva a marca de
    descrição. Objeto com falha não é candidato a bloco (item 3), então não
    chega aqui.
    """
    representante = bloco.representante
    if e_imagem_serializavel(representante):
        markdown = serializar_imagem(representante)
    elif e_texto_serializavel(representante):
        markdown = serializar_texto(representante, ContextoPagina(numero=bloco.paginas[0], toda_ocr=False))
    else:
        raise ValueError(
            "serializar_bloco_repetido só aceita bloco cuja representante é texto nativo ou de OCR, "
            f"ou imagem descrita pelo VLM (recebido tipo_preliminar={representante.tipo_preliminar!r}, "
            f"proveniencia={representante.proveniencia!r})"
        )
    return f"{markdown}\n\n{marca_de_paginas(bloco)}" if markdown else marca_de_paginas(bloco)


# --- Imagem (Ramo 6, item 9) ----------------------------------------------------


def e_imagem_serializavel(objeto: ObjetoGeometrico) -> bool:
    """Imagem sem texto (`contem_texto=False`, como a Fase 2 garante para toda
    imagem que vai ao VLM, inclusive a consolidada), descrita pelo VLM, sem
    falha registrada: o que `serializar_imagem` aceita. Imagem com falha é do
    item 10 — inclusive a imagem com texto que ficou sem OCR por servidor
    indisponível, única forma de uma imagem chegar com proveniência OCR;
    imagem com texto transcrita chega da Fase 2 como texto corrido de OCR,
    não como imagem (ver a seção "Imagem")."""
    return (
        objeto.tipo_preliminar is TipoObjeto.IMAGEM
        and objeto.contem_texto is False
        and objeto.proveniencia is Proveniencia.VLM
        and bool(objeto.conteudo)
        and not objeto.falhas
    )


def serializar_imagem(objeto: ObjetoGeometrico) -> str:
    """Markdown de uma imagem descrita pelo VLM: a marca de descrição, como
    parágrafo próprio, e a descrição.

    Sempre com a marca, em qualquer página (Ramo 6). Recusa o que não é
    imagem descrita pelo VLM sem falha (`e_imagem_serializavel`) e descrição
    que não produz Markdown — estados que nenhum produtor emite; falhar alto
    é melhor que emitir uma marca sem conteúdo ou uma figura sem marca.
    """
    if not e_imagem_serializavel(objeto):
        raise ValueError(
            "serializar_imagem só aceita imagem descrita pelo VLM, com conteúdo e sem falha registrada "
            f"(recebido tipo_preliminar={objeto.tipo_preliminar!r}, proveniencia={objeto.proveniencia!r}, "
            f"conteudo={'presente' if objeto.conteudo else 'ausente'}, falhas={len(objeto.falhas)})"
        )
    descricao = html_para_markdown(objeto.conteudo or "")
    if not descricao:
        raise ValueError("imagem com descrição vazia: a resposta vazia do VLM é falha VAZIO na Fase 2, não conteúdo")
    return f"{MARCA_DESCRICAO_VLM}\n\n{descricao}"


# --- Tabela (Ramo 5, item 8) ----------------------------------------------------


def _conteudo_de_celula(conteudo: str | None) -> str:
    """O HTML que vai dentro do `<td>`: vazio para célula vazia; um `<p>`
    único desembrulhado; o resto como a Fase 2 gravou."""
    if not conteudo:
        return ""
    unico = _P_UNICO.match(conteudo)
    return unico.group(1).strip() if unico else conteudo.strip()


def _linhas_html(estrutura: EstruturaTabela, a_partir_de: int = 0) -> list[str]:
    """Uma string `<tr>…</tr>` por linha da grade, da linha `a_partir_de` até a última.

    Verifica o que o modelo não garante e o parser garante: grade com ao
    menos uma linha e uma coluna, e nenhuma posição coberta por duas células
    (`ValueError` nos dois casos — nenhum produtor emite isso). Posição que
    nenhuma célula cobre vira `<td></td>`, para toda linha ter `n_colunas`
    células. Linha sem célula ancorada sai `<tr></tr>`: o `rowspan` de cima
    a ocupa, e sem ela todo `rowspan` seguinte deslocaria uma linha.
    """
    if estrutura.n_linhas < 1 or estrutura.n_colunas < 1:
        raise ValueError(
            "tabela sem linha ou sem coluna não pode ser serializada "
            f"(n_linhas={estrutura.n_linhas}, n_colunas={estrutura.n_colunas})"
        )
    ancoras: dict[tuple[int, int], CelulaTabela] = {}
    coberto = [[False] * estrutura.n_colunas for _ in range(estrutura.n_linhas)]
    for celula in estrutura.celulas:
        for i in range(celula.linha, celula.linha + celula.rowspan):
            for j in range(celula.coluna, celula.coluna + celula.colspan):
                if coberto[i][j]:
                    raise ValueError(f"células sobrepostas na posição (linha {i}, coluna {j}) da tabela")
                coberto[i][j] = True
        ancoras[(celula.linha, celula.coluna)] = celula

    linhas: list[str] = []
    for i in range(a_partir_de, estrutura.n_linhas):
        tds: list[str] = []
        for j in range(estrutura.n_colunas):
            celula = ancoras.get((i, j))
            if celula is not None:
                atributos = (f' rowspan="{celula.rowspan}"' if celula.rowspan > 1 else "") + (
                    f' colspan="{celula.colspan}"' if celula.colspan > 1 else ""
                )
                tds.append(f"<td{atributos}>{_conteudo_de_celula(celula.conteudo)}</td>")
            elif not coberto[i][j]:
                tds.append("<td></td>")
        linhas.append("<tr>" + "".join(tds) + "</tr>")
    return linhas


def e_continuacao(objeto: ObjetoGeometrico, continuidades: Sequence[ContinuidadeTabela]) -> bool:
    """Trecho de tabela que continua uma tabela da página anterior: as
    linhas dele já saem com ela, e na própria posição o orquestrador emite
    a marca de continuação (`marca_de_continuacao`)."""
    return any(ligacao.continuacao is objeto for ligacao in continuidades)


def cabeca_da_cadeia(objeto: ObjetoGeometrico, continuidades: Sequence[ContinuidadeTabela]) -> ObjetoGeometrico:
    """O trecho que abre a cadeia de que `objeto` faz parte — o que emite a
    tabela inteira —, seguindo as ligações para trás, por identidade; o
    próprio `objeto` se nada chega a ele.

    Recusa, como `_cadeia`, duas ligações chegando ao mesmo trecho, e
    também o ciclo, que andando para trás não é impossível: uma ligação
    montada à mão pode fechar a volta sem duas chegarem a um trecho. O
    detector não produz nenhum dos dois. A entrada é materializada e sem
    repetição, como em `serializar_tabela`: um gerador seria esgotado na
    primeira volta e a cabeça sairia errada em silêncio, e uma ligação
    repetida contaria como duas chegando (achado da revisão das decisões de
    2026-12-08).
    """
    continuidades = tuple({id(ligacao): ligacao for ligacao in continuidades}.values())
    atual = objeto
    vistos = {id(atual)}
    while True:
        chegando = [ligacao for ligacao in continuidades if ligacao.continuacao is atual]
        if not chegando:
            return atual
        if len(chegando) > 1:
            raise ValueError("duas ligações de continuidade chegam ao mesmo trecho de tabela")
        atual = chegando[0].anterior
        if id(atual) in vistos:
            raise ValueError("ligações de continuidade de tabela em ciclo")
        vistos.add(id(atual))


def marca_de_continuacao(pagina_da_cabeca: int) -> str:
    """A marca que a página de um trecho de continuação emite no lugar dele:
    as linhas desse trecho saem com a tabela que começa na página
    `pagina_da_cabeca` (contada de 0, como no código; a marca a mostra
    contada de 1). Texto aprovado pelo usuário em 2026-12-08 (item 11):
    sem ela, a página só de continuação saía só com a abertura — no manual,
    a p.44 trazia só "Preenchido por:", com as 18 linhas dela sob a p.43.
    Mesmo estilo das outras marcas, em parágrafo próprio."""
    return f"*(continuação da tabela da página {pagina_da_cabeca + 1}: as linhas desta página saem lá)*"


def _cadeia(
    objeto: ObjetoGeometrico, continuidades: Sequence[ContinuidadeTabela]
) -> list[tuple[EstruturaTabela, int]]:
    """Os trechos da tabela a partir da cabeça `objeto`, cada um com o número
    de linhas iniciais a descartar; mapeados por identidade.

    Só a cadeia percorrida é verificada (uma ligação saindo de cada trecho,
    uma chegando a cada trecho): uma ligação malformada noutro ponto do
    documento não deve impedir esta tabela de sair. Ciclo é impossível
    depois dessas duas verificações e da recusa de cabeça que é continuação
    (entrar num ciclo exigiria um trecho com duas ligações chegando). O
    detector nunca produz nada disso — é guarda para ligação montada à mão.
    """
    trechos: list[tuple[EstruturaTabela, int]] = [(objeto.estrutura_tabela, 0)]
    atual = objeto
    while True:
        saindo = [ligacao for ligacao in continuidades if ligacao.anterior is atual]
        if not saindo:
            return trechos
        if len(saindo) > 1:
            raise ValueError("duas ligações de continuidade partem do mesmo trecho de tabela")
        ligacao = saindo[0]
        if sum(1 for outra in continuidades if outra.continuacao is ligacao.continuacao) > 1:
            raise ValueError("duas ligações de continuidade chegam ao mesmo trecho de tabela")
        atual = ligacao.continuacao
        trechos.append((atual.estrutura_tabela, ligacao.linhas_cabecalho_repetidas))


def serializar_tabela(objeto: ObjetoGeometrico, continuidades: Sequence[ContinuidadeTabela] = ()) -> str:
    """Markdown de uma tabela: pipe-table sem célula mesclada, HTML com mescla.

    `objeto` é um trecho de tabela que não é continuação de outro (a cabeça
    da cadeia, ou uma tabela inteira numa página só); `continuidades` são
    as ligações do item 6, de onde saem as linhas das continuações, sem as
    que repetem o cabeçalho. Recusa objeto sem estrutura ou com falha
    registrada (são do item 10) e trecho de continuação (já emitido com o
    anterior) — um despacho errado não passa em silêncio. A entrada não é
    alterada.
    """
    if objeto.estrutura_tabela is None or objeto.falhas:
        raise ValueError(
            "serializar_tabela só aceita objeto com estrutura de tabela e sem falha registrada "
            f"(estrutura_tabela={'presente' if objeto.estrutura_tabela is not None else 'ausente'}, "
            f"falhas={len(objeto.falhas)})"
        )
    # Materializada e sem repetição: um gerador seria esgotado por
    # `e_continuacao` e a cadeia sairia sem as continuações, em silêncio.
    continuidades = tuple({id(ligacao): ligacao for ligacao in continuidades}.values())
    if e_continuacao(objeto, continuidades):
        raise ValueError("trecho de continuação de tabela: já é emitido junto com o trecho anterior")
    linhas = [linha for estrutura, repetidas in _cadeia(objeto, continuidades) for linha in _linhas_html(estrutura, repetidas)]
    return html_para_markdown("<table>" + "".join(linhas) + "</table>")


# --- Falha (Ramo 7, item 10) ----------------------------------------------------


def _tentativas(quantas: int) -> str:
    return f"{quantas} tentativa" if quantas == 1 else f"{quantas} tentativas"


def _mensagem_segura(mensagem: str) -> str:
    """Mensagem livre dentro do marcador: numa linha só (todo espaço em
    branco colapsado), com `*`, `_`, `[`, `]`, `<` e barra invertida
    escapados — os quatro primeiros e a barra para não romper o itálico nem o
    colchete que delimitam o marcador; `<` pelo mesmo motivo do texto do
    documento (seguido de letra, é lido como tag, e um `</em>` ou um
    comentário HTML na mensagem fecharia o itálico ou esconderia texto); e
    `&` de referência de entidade, também pela regra do texto — depois das
    outras, para a barra acrescentada não ser escapada de novo."""
    return _escapar_referencia_de_entidade(_ESCAPE_NA_MENSAGEM.sub(r"\\\1", " ".join(mensagem.split())))


def _motivo(falha: FalhaRegistrada, proveniencia: Proveniencia | None, quantidade: int) -> str:
    """A frase do Ramo 7 para o tipo da falha (ver a seção "Falha")."""
    if falha.tipo is TipoFalha.VAZIO:
        regiao = "nesta região" if quantidade == 1 else "nestas regiões"
        return f"ferramenta não encontrou nada {regiao}"
    if falha.tipo is TipoFalha.LOOP:
        if falha.tentativas is None:
            return "ferramenta entrou em loop de repetição"
        return f"ferramenta entrou em loop de repetição após {_tentativas(falha.tentativas)}"
    if falha.tipo is TipoFalha.ERRO_FERRAMENTA:
        return f"erro da ferramenta: {_mensagem_segura(falha.mensagem)}"
    if falha.tipo is TipoFalha.SERVIDOR_INDISPONIVEL:
        # Proveniência fora de OCR/VLM não é produzida com esta falha; se
        # vier montada à mão, "inferência" é verdadeiro para qualquer servidor.
        return f"servidor de {_NOME_DA_FERRAMENTA.get(proveniencia, 'inferência')} indisponível"
    raise ValueError(f"TipoFalha sem frase de marcador: {falha.tipo!r}")


def marcador_de_falha(falha: FalhaRegistrada, proveniencia: Proveniencia | None, quantidade: int = 1) -> str:
    """O marcador do Ramo 7 para uma falha: `*[Conteúdo não extraído — motivo]*`.

    `proveniencia` é a do objeto que carrega a falha — nomeia a ferramenta
    em `SERVIDOR_INDISPONIVEL` (OCR ou VLM; "inferência" se outra). Com
    `quantidade` > 1 sai a variante para marcadores iguais consecutivos,
    `*[Conteúdo não extraído em N regiões consecutivas — motivo]*`, que o
    orquestrador (item 11) usa para colapsar uma sequência: dois marcadores
    são iguais quando o texto da variante singular coincide.
    """
    if quantidade < 1:
        raise ValueError(f"marcador_de_falha exige quantidade >= 1 (recebido {quantidade})")
    prefixo = "Conteúdo não extraído" if quantidade == 1 else f"Conteúdo não extraído em {quantidade} regiões consecutivas"
    return f"*[{prefixo} — {_motivo(falha, proveniencia, quantidade)}]*"


def serializar_falha(objeto: ObjetoGeometrico) -> str:
    """Markdown de um objeto com falha registrada: um marcador por falha, na
    posição do objeto, separados por linha em branco.

    Vale para qualquer tipo de objeto — texto, imagem, tabela (com ou sem
    estrutura). Recusa objeto sem falha (é de outro serializador) e objeto
    com conteúdo **e** falha (estado que nenhum produtor emite; a Anatomia
    encerra o objeto na falha, e escolher entre marcador e conteúdo seria
    decisão nova).
    """
    if not objeto.falhas:
        raise ValueError("serializar_falha só aceita objeto com falha registrada")
    if objeto.conteudo:
        raise ValueError(
            "objeto com conteúdo e falha registrada: estado que nenhum produtor emite "
            f"(falhas={[falha.tipo.value for falha in objeto.falhas]})"
        )
    return "\n\n".join(marcador_de_falha(falha, objeto.proveniencia) for falha in objeto.falhas)
