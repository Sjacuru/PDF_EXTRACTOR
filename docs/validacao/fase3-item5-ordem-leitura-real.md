# Validação do item 5 da Fase 3 (ordem de leitura por página) — Diário Oficial real, manual e sintéticos

**Datas:** protótipo e medições em 2026-10-10; módulo de produção, revisão adversarial e revalidação local em 2026-10-21. **Artefato de inspeção, não golden-file.** Páginas do DO contadas de 1 (o script `scripts/validar_ordem_leitura.py` imprime o índice a partir de 0).

## O que se validou

`fase3/ordem_leitura.py::ordenar_pagina` (Ramo 1): ordenação topológica por par (Breuel, 2003), sem constante de leiaute. O desenho não foi escrito a partir do texto do ramo: foi escolhido entre **oito variantes** de um protótipo, medidas contra três referências externas de ordem, e só depois transcrito para o módulo de produção. As três revisões ao texto do Ramo 1 que a medição impôs (desempate por topo; vetor decorativo só como separador; moldura ignorada só quando contém os dois objetos do par) estão no CLAUDE.md, "Revisto no item 5".

## Corpus e referências

| Documento | Páginas | O que chega à ordenação | Referência de ordem |
|---|---|---|---|
| `DO_paginas_teste.pdf` (Diário Oficial do Município do Rio, inserido pelo usuário) | 5 | **saída real da Fase 2**: Fase 1 local (53 s para as 5 páginas) + OCR de página inteira na máquina canônica pela rota pública + `reconciliar_pagina`; imagens consolidadas como no item 6 da Fase 2 | a ordem em que o OCR (Surya) devolveu os blocos — o modelo foi treinado para ler na ordem certa; blocos de texto idêntico ("RESOLVE" em 18 portarias) casados por texto **e** sobreposição de bbox |
| `sintetico_duas_colunas.pdf` (`tests/fixtures/gerar_pdf_duas_colunas.py`) | 7 | Fase 1 local + classificação da Fase 2 como proxy (tabela vira nó; glifo roteado ao OCR some; decorativo só separa) | rótulo `Bnn` gravado em cada bloco na ordem humana |
| `sintetico_fase1.pdf` | 2 | idem | ordem do fluxo de conteúdo do PDF |
| Manual CGM (p. 1, 4, 5, 11, 26, 40, 47) | 7 | idem | ordem do fluxo de conteúdo do PDF — **reprovada como gabarito** (abaixo) |

O DO **não tem texto nativo**: 6.700–7.500 desenhos vetoriais por página (texto como contorno de glifo, mesma classe do PDF de 5 páginas). Tudo que a Fase 3 recebe nele vem da Fase 2.

Prior art lido no código, não na memória: `ocrolib/psegutils.py::reading_order` do repositório ocropus/ocropy (implementação do próprio Breuel: "acima" pela borda superior; "à esquerda" por `u.x1 < v.x0`; separador que cruza a faixa vertical conjunta e vai de dentro de u até dentro de v; ordenação por DFS em ordem de varredura) e o `ReadingOrderPredictor` atual do Docling (`docling/models/postprocessing/reading_order_rb.py`), que chega à mesma família com **uma dúzia de constantes numéricas** (`main` de outubro de 2026), sete delas de leiaute (dilatação até 15% da largura, IoU vertical 0,8, separador mínimo 8% da largura, régua de até 3,5 pt...) e as demais tolerâncias e tetos. Dois PRs recentes do Docling documentam falhas do método: #4438 (cabeças ordenadas por `x` quando um título centralizado quebra a cadeia) e #4398 (fusão de fragmentos através da calha).

## Variantes medidas (protótipo, 2026-10-10)

Métrica: pares de nós com referência cuja ordem obtida contradiz a referência (distância de Kendall), por página. "Ciclos" = vezes em que a ordenação topológica não tinha nó disponível e rompeu pelo critério de desempate.

| Variante | DO capa (18 nós) | DO p.4 (92 nós) | DO p.5 (35) | DO p.3 degradada (282) | sint. zonas c/ régua | sint. moldura | sint. figura |
|---|---|---|---|---|---|---|---|
| **C adotada**: decorativo separa; moldura só se contém os dois; acima = topo; desempate `(y0, x0)` | **0/55** | **1/4005**, 0 ciclos | **0/496** | 0/325, 103 ciclos, 3,0 s | **0/36** | **0/15** | **0/36** |
| "contém um já exclui" (primeira versão) | 1/55 | 1/4005, **3 ciclos** | 0/496 | 0/325, **251 ciclos**, 4,8 s | 0/36 | 0/15 | 0/36 |
| contidos sempre separam | 1/55 | 1/4005 | 0/496 | **14/325** (4,3%) | 0/36 | 0/15 | 0/36 |
| decorativo como nó | 0/55 | 1/4005, **2 ciclos** | 0/496, **2 ciclos** | 0/325, 105 ciclos | 0/36 | 0/15 | 0/36 |
| sem decorativo | 0/55 | 1/4005 | 0/496 | 0/325 | **4/36** (11,1%) | 0/15 | 0/36 |
| desempate `(x0, y0)` ("esquerda antes de descer") | 1/55 | **4/4005, 8 ciclos** | 0/496 | **13/325**, 122 ciclos | **4/36** (11,1%) | 0/15 | 0/36 |
| imagem não separa | 0/55 | 1/4005 | 0/496 | 0/325 | 0/36 | 0/15 | 0/36, **2 ciclos** |
| acima = caixa inteira | 0/55 | 1/4005 | 0/496 | **7/325** (2,2%) | 0/36 | 0/15 | 0/36 |

Leituras:

- **Desempate por topo, não por esquerda.** Com duas zonas de colunas separadas por régua, o desempate por `x0` lê o primeiro bloco da zona de baixo antes da coluna direita da de cima; por topo, 0%. "Esquerda antes de descer" já está garantido pela regra horizontal (coluna da esquerda inteira antes da da direita). O ocropy desempata por varredura, isto é, por topo.
- **A regra de contenção certa é "contém os dois".** Todos os ciclos do DO p.4 na primeira versão vinham de um toco de falha (22,159,30,163) dentro da bbox-união do bloco "A SUBSECRETÁRIA…" (22,151,287,163): por conter o toco, o bloco deixava de separá-lo do cabeçalho da página, e o toco ganhava "está à esquerda do cabeçalho" — ciclo com "cabeçalho acima do bloco acima do toco". Virou teste de regressão com as coordenadas reais.
- **Decorativo separa, não entra no grafo.** Como nó, só cria ciclos. Sem ele, a régua entre duas zonas deixa de existir e a ordem quebra.
- **Imagem e tabela separam** (como todo nó): sem isso, a figura atravessando as colunas gera ciclo.
- O único par discordante do DO p.4 ("Partes:" antes de "Objeto:" no despacho final) é artefato da reconciliação: a bbox-união dos dois blocos ficou com a mesma borda superior (696) porque os grupos de glifos de linhas vizinhas se fundiram.

## Página 4 do DO na ordem obtida (92 nós; a referência `ref=` é a ordem do OCR)

```
  1 ref=0    PageHeader    ( 233,  97, 340, 130)
  2 ref=1    SectionHeader (  85, 145, 220, 156) PORTARIA "P" Nº 2971 DE 8 DE OUTUBRO DE 2026
  3 ref=2    Text          (  22, 151, 287, 163) A SUBSECRETÁRIA DE GESTÃO, DA SECRETARIA MUNICIP
  4          texto_corrido (  22, 159,  30, 163)                         ← toco VAZIO dentro do bloco
  5 ref=3    SectionHeader (  22, 171,  47, 175) RESOLVE
  6 ref=4    Text          (  22, 178, 287, 189) Nomear APHONSO HENRIQUES ROCHA VIEIRA , para exe
  7 ref=5    SectionHeader (  85, 197, 220, 215) PORTARIA "P" Nº 2972 DE 8 DE OUTUBRO DE 2026
  ... (coluna esquerda: 10 portarias, cada uma em 4 blocos, nas posições 2–42)
 42 ref=40   Text          (  22, 709, 287, 727) Designar FRUCA APARECIDA DOS SANTOS COELHO , com
 43 ref=41   SectionHeader ( 361, 145, 497, 156) PORTARIA "P" Nº 2981 DE 8 DE OUTUBRO DE 2026   ← coluna direita começa só depois da esquerda inteira
 44 ref=42   Text          ( 298, 151, 564, 163) A SUBSECRETÁRIA DE GESTÃO, DA SECRETARIA MUNICIP
 45          texto_corrido ( 298, 159, 307, 163)                         ← toco VAZIO dentro do bloco
 46 ref=43   SectionHeader ( 298, 172, 323, 176) RESOLVE
  ... (coluna direita: 8 portarias nas posições 43–75)
 75 ref=72   Text          ( 298, 579, 564, 597) Nomear BRUNO LORRAN DE OLIVEIRA HINGEL , com val
 76 ref=73   SectionHeader ( 326, 603, 474, 629) SUBSECRETARIA DE GESTÃO DESPACHO DA SUBSECRETÁRI
 77 ref=74   Text          ( 298, 624, 442, 641) Processo: 000100.005699/2026-13 - AUTORIZO a Des
 78 ref=75   Text          ( 318, 637, 420, 654) Objeto: Ressarcimento de Servidor Cedido ao Muni
 79 ref=76   Text          ( 298, 637, 467, 647) Partes: Secretaria Municipal da Casa Civil e Fun
 80 ref=77   Text          ( 298, 650, 315, 654) Fundamento: Não sujeito à Legislação Vigente
 81 ref=78   Text          ( 298, 656, 347, 661) Razão: Ressarcimento de Servidor Cedido
 82 ref=79   Text          ( 298, 663, 377, 668) Valor: R$ 64.412,49
 83 ref=80   Text          ( 379, 663, 396, 667) Autorização: Ana Paula Teixeira Pereira
 84 ref=81   SectionHeader ( 326, 676, 466, 688) EXPEDIENTE DE 08/10/2026
 85 ref=82   Text          ( 298, 683, 414, 713) Processo: CVL-PRO-2023/00538 - AUTORIZO a Despes
 86 ref=84   Text          ( 298, 696, 524, 714) Partes: Secretaria Municipal da Casa Civil e Ger   ← único par discordante
 87 ref=83   Text          ( 318, 696, 434, 700) Objeto: Sistema Descentralizado de Pagamento
 88 ref=85   Text          ( 298, 709, 348, 720) Fundamento: Não sujeito à Legislação Vigente
 89 ref=86   Text          ( 298, 715, 321, 720) Valor: R$ 50.000,00
 90 ref=87   Text          ( 298, 722, 396, 727) Autorização: Ana Paula Teixeira Pereira
 91 ref=88   PageFooter    ( 174, 733, 412, 744) Ano XL • Nº 142 • Rio de Janeiro 4 Sexta-feira,
 92 ref=89   PageFooter    (  25, 752, 498, 759) Assinado Digitalmente por EMPRESA MUNICIPAL DE A
```

Capa (18 nós): cabeçalho (logotipo, "DIÁRIO OFICIAL", linha de data), crédito da foto, foto, manchete, subtítulo, as três colunas na ordem (esquerda, meio, direita) e o rodapé por último — 0/55. O rodapé da capa é curto e alinhado à esquerda, o caso da limitação (A) abaixo; só saiu depois da terceira coluna porque o objeto "Foto: Marcos de Paula" ficou com bbox quase da página (artefato da Fase 2, achado 3) e separou o par. No sintético equivalente (página 1), sem esse artefato, a limitação aparece: 3/36.

## Limitações confirmadas na medição (erro visível, nunca perda)

- **(A)** rodapé/legenda curto alinhado à esquerda sob colunas, sem cruzar a coluna da direita: lido antes dela (sintético p.1, 3/36). O Docling tende ao mesmo (liga cima/baixo só o que se sobrepõe na horizontal; o rodapé curto se prende ao fim da coluna da esquerda). Rodapé repetido entre páginas já sai no Ramo 2.
- **(C)** duas zonas de colunas sem nenhum separador: coluna esquerda de baixo antes da direita de cima (sintético p.3, 4/36). Geometricamente igual a duas colunas longas — **DAN-0008**.
- **(D)** linha curta centralizada sobre linha curta alinhada à esquerda como objetos separados (manual p.11, "Lei 14.133/2021" sobre "Art. 7º [...]:"). Não ocorreu na granularidade de bloco do OCR.
- **(E)** figura atravessando as colunas lê por bandas (sintético p.4: 0/36 contra a referência que codifica essa decisão; Docling idem — o ocropy, que só põe linhas de texto no grafo, leria por colunas).

A referência "fluxo do PDF" do manual se mostrou errada nas caixas flutuantes do Word: na p.5, a citação em quadro (y 447–584) vem no fluxo **depois** dos parágrafos abaixo dela (y 599+); na p.11, os dois acórdãos em quadro (y 140–342) vêm depois do parágrafo seguinte (y 397); na p.26, o rótulo "IMPORTANTE" à esquerda do texto vem depois dele. Em todos, a ordem geométrica é a visualmente certa. Esses "erros" (4/66, 5/36, 1/45) não são do algoritmo.

## Revisão adversarial do módulo (2026-10-21)

Doze agentes independentes antes de fechar o item: quatro lentes (conformidade com o desenho aprovado, contraexemplos geométricos, documentação, testes) e um cético por achado. 35 achados; 5 confirmados e aplicados — o teste do toco de falha passava por acidente (com a regra rejeitada o rompimento do ciclo escolhia o próprio cabeçalho e a ordem saía igual; ganhou um número de página no canto superior direito, que a regra rejeitada emitiria primeiro), os números de ciclos "10 e 253" da docstring tinham sido medidos sob a regra de contenção anterior (com a atual: 2 e 105), o caminho do ocropy é `ocrolib/psegutils.py`, a contagem "onze constantes" do Docling é frágil (uma dúzia no `main`, sete de leiaute), e a chave de desempate passou a `(y0, x0, y1, x1, índice)` para o índice de entrada só decidir entre caixas idênticas; 3 refutados por descreverem limitações já declaradas (entre eles o custo cúbico: 300 caixas pequenas aleatórias levam 10–17 s, fora do perfil de qualquer página real, registrado na docstring); dos 27 menores, aplicados os de texto e os testes faltantes (fronteira do piso de ruído, caixas idênticas, texto sem conteúdo, coluna direita mais longa e mais alta, teste da borda superior que dependia só do desempate). O revisor de conformidade escreveu um verificador diferencial só a partir do texto do desenho e rodou 60.000 páginas aleatórias (caixas degeneradas, idênticas, tocos, molduras): 0 diferenças em relação ao módulo.

## Revalidação com o módulo de produção (2026-10-21, modo `local` de `scripts/validar_ordem_leitura.py`)

Números idênticos aos do protótipo em todas as 16 páginas locais: sintético de duas colunas 3/36, 0/36, 4/36, 0/36, 0/15, 0/6, 0/28; sintético da Fase 1 0/1, 0/1; manual 0/15, 4/66, 5/36, 1/45, 0/3 (p.1 e p.40 sem referência). Tempo por página: 0,0–0,6 ms. **Pendente:** o modo `do` (Fase 1 + Fase 2 com OCR real + `ordenar_pagina`) sobre o DO, porque a máquina canônica estava fora de alcance em 2026-10-21 e os pickles de 2026-10-10 se perderam com a limpeza do diretório temporário da sessão. O script fica no repositório para isso.

## Revalidação com o OCR real e o módulo de produção (2026-11-16, modo `do`)

A pendência acima, fechada. O OCR de página inteira do DO rodou uma vez na máquina canônica, com a configuração de produção (`configurar_ambiente_ocr`: regeneração ligada, duas rodadas), por `scripts/coletar_ocr_real.py`, que grava a saída crua do Surya em `docs/validacao/ocr_real/do.json`; o modo `do` lê essa gravação e a traduz por `ocr_pagina`, como em produção. (Até esta data o modo `do` chamava o servidor e pulava `configurar_ambiente_ocr`, isto é, rodava sem a regeneração de produção.) Fase 1 de produção, com o detector do Surya em CPU: 81 s para as 5 páginas.

O script imprime as páginas por índice, a partir de 0 ("do p.2" é a página 3); aqui, páginas como no PDF, a partir de 1.

| Página | OCR (coleta) | Blocos | Objetos finais | Falhas | Nós | Discordantes com a ordem do OCR |
|---|---|---|---|---|---|---|
| 1 (capa) | 25,9 s | 12 | 20 | 3 | 18 | **0/55** |
| 2 | 86,6 s | 7 | 12 | 0 | 5 | **0/10** |
| 3 | 318,1 s | 67 | 74 | 0 | 67 | 252/1953 (ver abaixo) |
| 4 | 102,8 s | 90 | 99 | 2 | 92 | **1/4005** |
| 5 | 334,2 s | 18 | 36 | 5 | 23 | **0/153** |

- **p.3, os 252 pares são do gabarito, não do módulo.** Conferido na página renderizada: duas colunas (à esquerda os atos do prefeito e os Anexos I e II; à direita a Casa Civil, com seis portarias) e, abaixo das duas, uma faixa com o expediente do D.O. à esquerda e o aviso de preços à direita. O módulo lê coluna esquerda, coluna direita, faixa de baixo; o OCR lê o expediente logo depois da coluna esquerda, antes da coluna direita. A ordem do módulo é a visual. Os 252 pares são exatamente os 28 nós da coluna direita contra os 9 do expediente (28 × 9); nenhum dentro de uma coluna nem da faixa de baixo.
- **p.3, a coluna direita voltou inteira** — 67 blocos, as duas colunas, 0 falhas, numa passada só (nenhuma mensagem de regeneração do Surya na coleta). Em 2026-10-10 a mesma página veio duas vezes sem a coluna (30 e 31 blocos, 250 `VAZIO`; achado 1 abaixo). Não reproduzido; a causa (variância do modelo ou do servidor × configuração daquela rodada, que se perdeu com o protótipo) não está determinada. Registrado no DAN-0009.
- **p.4 e p.5:** o `llama-server` respondeu `500 failed to process image` uma vez em cada; o cliente do Surya repetiu e a página saiu normal (mesmo achado operacional de 2026-10-10).
- **p.5** volta com 18 blocos (antes, ~32 nós): a coluna direita, uma lista de empresas, veio como um bloco `Text` só (309–473 × 145–726). Segmentação diferente do modelo, não do módulo.
- A p.2 continua com o problema do achado 2 abaixo (quadros como blocos `Table` descartados, zero falhas) — frente A1 da reabertura da Fase 2.

## Achados da Fase 2 no Diário Oficial (fora do item 5, decisões do usuário em 2026-10-21)

Tempos de OCR por página pela rota pública: 26 s, 77 s, 394 s, 95 s, 296 s.

1. **p.3: o OCR de página inteira omitiu a coluna direita inteira** — 30 blocos só da coluna esquerda e da faixa inferior; a seção com dezenas de portarias (x 309–575, y 145–571) não recebeu bloco algum. Repetido: 31 blocos, mesma omissão (285 s). Determinístico. Resultado: **250 falhas `VAZIO`**, uma por palavra; 282 nós na ordenação (3,0 s, 103 ciclos entre os tocos, 0/325 nos blocos existentes). Na p.4, de leiaute igual, 90 blocos nas duas colunas. **DAN-0009**; fallback em modo bloco depois da Fase 3.
2. **p.2: os dois quadros (organograma com três colunas de nomes; sumário com duas) voltaram como blocos `Table`**, descartados pela reconciliação (DAN-0006); o grupo vetorial gigante de cada quadro foi absorvido pelo `SectionHeader` vizinho ("PREFEITURA DA CIDADE DO RIO DE JANEIRO" com bbox 22–564 × 141–535; "SUMÁRIO" com 22–564 × 540–726), que ficou só com o título. **Todo o texto dos quadros sumiu em silêncio, zero falhas.** Nosso classificador não viu tabela ali (`parser_tabela: 0`), então o HTML do OCR era a única leitura. Gatilho do DAN-0006 disparado; **reabrir o item 5 da Fase 2 antes do primeiro golden-file da Fase 3**: bloco `Table` sem `EstruturaTabela` nossa por baixo vira conteúdo de OCR.
3. **Fase 1 funde a página em poucos grupos vetoriais**: 36 objetos para a p.2 (7.231 desenhos); na capa, foto e três colunas num único grupo, absorvido pelo bloco "Foto: Marcos de Paula" (bbox final 22–575 × 163–742). Primeiro caso real do DAN-0003; separação ativa depois da Fase 3, salvo se a correção do DAN-0006 precisar.
4. Tocos `VAZIO` de 1–2 glifos dentro da bbox-união de um bloco (2 na p.4, 3 na capa): refinamento pequeno da reconciliação (absorver o que cai dentro da união final).
5. Operacional: `500 failed to process image` do `llama-server` na p.5, recuperado pelo pacote; ao fim, `alternar.py padrao` devolveu a máquina ao estado encontrado (havia um `llama-server` rodando).
