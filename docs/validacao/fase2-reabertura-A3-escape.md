# Validação da frente A3 da reabertura da Fase 2 — escape de `<`, `>` e `&` do texto nativo

- **Data:** 2026-11-07
- **Módulo:** `src/pdf_extractor/fase2/reconciliacao.py` (item 5 da Fase 2, reconciliação). `_escapar_texto_nativo` aplica `html.escape(texto, quote=False)` uma vez, na entrada de `reconciliar_pagina`, a todo texto nativo com proveniência ainda não decidida — antes de `_rotular_pelo_bloco` (que escreve `<hN>` em volta do texto) e do preenchimento das células; o texto consumido por célula recebe `Proveniencia.NATIVA`, para a guarda valer também para ele; a sobra do OCR é escapada ao virar `<p>` (o alinhamento a devolve sem entidades). Segunda frente da reabertura da Fase 2 que precede o item 11 da Fase 3; lugar do escape aprovado pelo usuário em 2026-11-05 sobre a pesquisa (`fase2-reabertura-pesquisa.md`, relatórios 2 e 3).
- **Script:** `scripts/validar_reabertura_fase2.py A3`, rodado com a reconciliação antiga (mudança guardada com `git stash`) e com a nova, sem modelo algum.

> Artefato de inspeção humana. NÃO é golden-file.

## Resultado

- **Corpus:** nenhum dos seis PDFs tem `<`, `>` ou `&` em texto nativo (13, 421, 54 e 623 textos nativos nos três sintéticos e no manual; o PDF de 5 páginas e o Diário Oficial não têm texto nativo). A assinatura de todo o conteúdo final da Fase 2, de objeto e de célula, é **idêntica antes e depois** nos seis — a parte (1) das duas saídas abaixo. Nenhum golden-file muda.
- **Página montada** com os três caracteres num título que o OCR rotula como heading, em parágrafos e em células, com blocos de OCR falsos sobre o título e um parágrafo (parte 2). Antes, quatro defeitos:
  - o título "Custo < Receita" ganhava um segundo objeto, de OCR, com a palavra "Receita" — o `<` cru dentro do `<h2>` era lido como tag pelo alinhamento, que devolvia o resto como sobra;
  - o parágrafo "Se a<b então c, e Tom & Jerry > zero." saía no Markdown como "Se a **zero.**" (`<b então c, e Tom & Jerry >` lido como a tag `<b>`);
  - o bloco do OCR sobre esse parágrafo não o explicava (sem rótulo `Text`) e quase todo o parágrafo voltava como sobra, duplicado e quebrado ("a");
  - "<5 itens no estoque" saía sem `<p>`, tomado por HTML.
- Depois: o título sai uma vez, como `## Custo \< Receita`; o parágrafo sai inteiro, com rótulo `Text`; a sobra traz só a frase que o nativo não tem, escapada (`Nota: x\<y vale.`); o parágrafo que começa por `<` ganha `<p>`; as células saem `Valor \< 5` e `A & B > C`. A sobra aparece antes do parágrafo porque sua bbox é a estimativa do bloco, que começa 1 pt acima — comportamento anterior a esta frente.

## Revisão adversarial (mesmo dia)

Um agente independente: busca de todo ponto da Fase 2 onde texto vira HTML, a guarda contra escapar duas vezes, contraexemplos rodados, docstrings contra o código de antes, mutantes. Nada grave. Verificado: os pontos onde texto vira HTML na Fase 2 são `_normalizar_para_html` (finalização e células), o `<hN>` de `_rotular_pelo_bloco`, a sobra e a resposta do VLM em `descricao.py`, que já escapava — os três da reconciliação vêm depois da chamada de entrada; o caminho de OCR indisponível passa pela reconciliação e escapa (executado com um preditor que levanta `SpawnError`); `classificar_e_extrair` duas vezes sobre o mesmo mapa não escapa duas vezes; os leitores da Fase 3 (cabeçalho/rodapé repetido, alinhamento, continuidade de tabela, `html_para_markdown`) leem o texto escapado corretamente; "AT&T", "P&D", "&copy 2020", "&amp;" literal, "<" sozinho e "<p>Olá</p>" literal no texto do PDF saem como estão (antes, os quatro últimos eram decodificados ou tomados por marcação em silêncio). Aplicado:

- quatro trechos de documentação que ainda descreviam o escape como pendente (docstring de `fase3/serializacao.py`, duas vezes; DAN-0006; plano no CLAUDE.md);
- a docstring de `_normalizar_para_html` voltou a dizer que conteúdo de uma reconciliação anterior também começa por `<` e passa intacto;
- docstrings de dois testes exageravam o comportamento antigo ("o título saía duas vezes" — só a palavra "Receita" se repetia; "o parágrafo inteiro voltava como sobra" — quase todo);
- um mutante sobrevivia (guarda `is not NATIVA` no lugar de `is None`): teste novo com objeto de proveniência OCR reinjetado;
- a guarda é estado do objeto, decidido no fim da função: `_escapar_texto_nativo` passou a deduplicar por identidade (o mesmo objeto repetido na lista era escapado duas vezes).

Doze mutantes rodados contra a versão final (sem escape de entrada; sem escape da sobra; escape depois de rotular; escape depois das tabelas; sem proveniência nos consumidos; sem guarda; escape dentro de `_normalizar_para_html`; `quote=True`; escape só na finalização; só `<`; sem `>`; guarda `is not NATIVA`): todos morrem.

Anteriores a esta frente, levados ao usuário: a sobra descarta tokens sem caractere alfanumérico (decisão documentada em `sobra_do_ocr`, contra marcador de lista desenhado como vetor), e com isso "Tom & Jerry", "2 + 2 = 4" e "2204/2010 - Plenário" perdem `&`, `+`, `=` e o hífen quando são sobra — a docstring do módulo de alinhamento diz que a única perda silenciosa restante é outra; e uma entidade literal no texto do PDF ("&amp;") sai certa no Markdown bruto, mas um renderizador CommonMark a mostra como "&". Registrado: no modo bloco (fallback do OCR de página inteira) o Surya devolve o HTML do modelo sem reserializar, então `<` e `&` podem chegar crus ao `BlocoOCR` — a afirmação da pesquisa "o Surya entrega entidades" vale só para página inteira; e duas consequências para a frente A2 (o invariante "as palavras reconstituem `conteudo`" vale na saída da Fase 1, antes do escape; o remanescente de um bloco parcial, montado das palavras cruas, precisa ser escapado).

## Saída antes da mudança

```text
==============================================================================
PARTE A3 — escape de <, > e & do texto nativo (reconciliação, item 5 da Fase 2)
==============================================================================

----- (1) o corpus: textos nativos com <, > ou &, e assinatura de todo o conteúdo da Fase 2 (sem OCR)

sintético da Fase 1: 13 texto(s) nativo(s), 0 com <, > ou &; 55 conteúdo(s) de objeto e de célula, sha1 8c82f337a28e
sintético de tabela continuada: 421 texto(s) nativo(s), 0 com <, > ou &; 1341 conteúdo(s) de objeto e de célula, sha1 68a250d660ff
sintético de duas colunas: 54 texto(s) nativo(s), 0 com <, > ou &; 58 conteúdo(s) de objeto e de célula, sha1 adf963659d19
manual (48 p.): 623 texto(s) nativo(s), 0 com <, > ou &; 1940 conteúdo(s) de objeto e de célula, sha1 bcea07b17ec1
PDF de 5 páginas: 0 texto(s) nativo(s), 0 com <, > ou &; 906 conteúdo(s) de objeto e de célula, sha1 45396e11e5ce
Diário Oficial (5 p.): 0 texto(s) nativo(s), 0 com <, > ou &; 2015 conteúdo(s) de objeto e de célula, sha1 fed511a837a9

----- (2) página montada com <, > e & no título, em parágrafos e em células, com blocos de OCR falsos

Fase 2, conteúdo final de cada objeto (e de cada célula):
     parser_tabela  rótulo=None  None
            célula  (0,0)  '<p>Valor < 5</p>'
            célula  (0,1)  None
            célula  (1,0)  None
            célula  (1,1)  '<p>A & B > C</p>'
               ocr  rótulo=SectionHeader  '<p>Receita</p>'
               ocr  rótulo=Text  '<p>a<b então c, e Tom Jerry Nota: x<y vale.</p>'
            nativa  rótulo=SectionHeader  '<h2>Custo < Receita</h2>'
            nativa  rótulo=None  '<p>Se a<b então c, e Tom & Jerry > zero.</p>'
            nativa  rótulo=None  '<5 itens no estoque'

Fase 3, Markdown da página (itens 5, 7 e 8):

----- página 1 (índice 0): 6 nó(s), toda_ocr=False

*(texto extraído via OCR)*

Receita

## Custo \< Receita

*(texto extraído via OCR)*

a

Se a **zero.**

\<5 itens no estoque

| Valor \< 5 |  |
| --- | --- |
|  | A & B > C |
```

## Saída depois da mudança

```text
==============================================================================
PARTE A3 — escape de <, > e & do texto nativo (reconciliação, item 5 da Fase 2)
==============================================================================

----- (1) o corpus: textos nativos com <, > ou &, e assinatura de todo o conteúdo da Fase 2 (sem OCR)

sintético da Fase 1: 13 texto(s) nativo(s), 0 com <, > ou &; 55 conteúdo(s) de objeto e de célula, sha1 8c82f337a28e
sintético de tabela continuada: 421 texto(s) nativo(s), 0 com <, > ou &; 1341 conteúdo(s) de objeto e de célula, sha1 68a250d660ff
sintético de duas colunas: 54 texto(s) nativo(s), 0 com <, > ou &; 58 conteúdo(s) de objeto e de célula, sha1 adf963659d19
manual (48 p.): 623 texto(s) nativo(s), 0 com <, > ou &; 1940 conteúdo(s) de objeto e de célula, sha1 bcea07b17ec1
PDF de 5 páginas: 0 texto(s) nativo(s), 0 com <, > ou &; 906 conteúdo(s) de objeto e de célula, sha1 45396e11e5ce
Diário Oficial (5 p.): 0 texto(s) nativo(s), 0 com <, > ou &; 2015 conteúdo(s) de objeto e de célula, sha1 fed511a837a9

----- (2) página montada com <, > e & no título, em parágrafos e em células, com blocos de OCR falsos

Fase 2, conteúdo final de cada objeto (e de cada célula):
     parser_tabela  rótulo=None  None
            célula  (0,0)  '<p>Valor &lt; 5</p>'
            célula  (0,1)  None
            célula  (1,0)  None
            célula  (1,1)  '<p>A &amp; B &gt; C</p>'
               ocr  rótulo=Text  '<p>Nota: x&lt;y vale.</p>'
            nativa  rótulo=SectionHeader  '<h2>Custo &lt; Receita</h2>'
            nativa  rótulo=Text  '<p>Se a&lt;b então c, e Tom &amp; Jerry &gt; zero.</p>'
            nativa  rótulo=None  '<p>&lt;5 itens no estoque</p>'

Fase 3, Markdown da página (itens 5, 7 e 8):

----- página 1 (índice 0): 5 nó(s), toda_ocr=False

## Custo \< Receita

*(texto extraído via OCR)*

Nota: x\<y vale.

Se a\<b então c, e Tom & Jerry > zero.

\<5 itens no estoque

| Valor \< 5 |  |
| --- | --- |
|  | A & B > C |
```

---

# Seguimento (2026-11-09 e 2026-11-10) — símbolo isolado na sobra do OCR; entidade, início de linha e URL no Markdown

- **Módulos:** `src/pdf_extractor/fase2/alinhamento_texto.py` (item 5 da Fase 2, a sobra do OCR) e `src/pdf_extractor/fase3/serializacao.py` (item 7 da Fase 3, `html_para_markdown`).
- **Origem:** os dois achados anteriores à frente A3 que a revisão dela levantou (acima), decididos pelo usuário em 2026-11-09; a primeira revisão do seguimento levou a mais duas decisões, em 2026-11-10.
- **Script:** `scripts/validar_reabertura_fase2.py A3S`. O "antes" foi rodado com o módulo de alinhamento da HEAD (sem mudança desde o commit) e com as três mudanças da serialização trocadas pela identidade, por monkey-patch num script do scratchpad — sem tocar no repositório.

> Artefato de inspeção humana. NÃO é golden-file.

## Decisões

1. **Símbolo isolado na sobra** (token sem caractere alfanumérico). Até aqui todo símbolo era descartado (contra o marcador de lista desenhado como vetor que o OCR lê como "•"), e com ele `&`, `+`, `=`, `§` e aspas de texto novo, em silêncio. Aprovado em 2026-11-09: entra entre duas palavras novas. Implementei uma variante que eu não tinha medido no renderizado ("ao menos uma vizinha nova"); a primeira revisão adversarial a reprovou — a sobra passava a começar por "- " (lista), "[...]:" (definição de link, que some) e "~~~~~" (cerca de código, que engole o resto), e trazia o marcador do item nativo ("Legenda nova •"), contra a cláusula aprovada. Aprovado em 2026-11-10 (regra U+, 22 de 22 nos casos da revisão, contra 15 da regra 1 sozinha): (1) entre duas palavras novas, sempre; (2) na fronteira com o nativo e na ponta do bloco, pelo lado a que o sinal se prende — abertura (Unicode Ps, Pi), "§" e "¶" com a palavra seguinte; fechamento (Pe, Pf), "%" e "‰" com a anterior, mesmo com pontuação de frase colada ("”.", "[...]:"); token que abre e fecha com qualquer vizinha nova; (3) o resto fica fora na fronteira — hífen, travessão, "&", marcadores de qualquer glifo.
2. **`&` que começa referência de entidade** sai `\&` no Markdown (2026-11-09): "&amp;" escrito no PDF aparecia "&" renderizado. Nome conferido na lista do HTML5; referência numérica de qualquer tamanho (a especificação e o markdown-it aceitam 7 dígitos decimais e 6 hexadecimais, o cmark-gfm do GitHub aceita 8).
3. **Construção que esconde texto no início da linha** ganha barra (2026-11-10): cerca de código, definição de link, linha só de `-` ou `=`. Lista, citação e título seguem no risco aceito em 2026-10-28 (o texto aparece). Implementado como uma passada sobre as linhas do Markdown já convertido, depois do recuo e dos prefixos de bloco (`>`, marcadores de lista e de tarefa), antes de os trechos protegidos voltarem; a régua e o bloco `<pre>` da conversão passam protegidos.
4. **URL solta sem escape** (2026-11-10): a barra aparecia no link do GitHub e corrompia o endereço (`exibe\_conteudo` → `exibe%5C_conteudo`). URL como o cmark-gfm a reconhece: `http(s)://` em qualquer caixa, não colado a uma letra (pega "Disponível em: <https://…>", da ABNT); `www.` depois de início, espaço, `*`, `_`, `~` ou `(`; letra ou dígito logo depois; até o espaço ou `<`, com a pontuação colada ao fim.

## Resultado

- **Corpus:** o `scripts/validar_serializacao.py` inteiro (o HTML real do OCR do PDF de 5 páginas, as páginas 4–5 do manual, as tabelas reais, as imagens descritas pelo VLM, as falhas reais) sai idêntico com e sem as mudanças da serialização — só o tempo de execução difere. Nenhum golden-file muda. Sobra só existe em bloco misto, que o corpus sem OCR real não exercita; por isso a parte (1) monta blocos mistos com blocos reais do OCR.
- **Blocos reais do OCR** com símbolo isolado ("–", "-", "”", "(§", "[...]"): antes, todos perdiam o símbolo — "(§ 4º, art.17 …)" virava "4º, art.17 …)", sem o parágrafo e com o parêntese desbalanceado; "[...]" e o "”" final sumiam. Depois, a citação sai inteira; nenhuma sobra começa por "-" (o hífen de "Economicidade - é…" com "Economicidade" nativa fica fora, regra 3).
- **Página montada:** "&amp;" e "&lt;b&gt;" literais saem `\&amp;` e `\&lt;b\&gt;`; a URL com sublinhado sai crua (antes `exibe\_conteudo`); a linha "---" de uma descrição de VLM em três linhas sai `\---` (antes sublinhava a primeira linha e a transformava em título).
- **Renderizado:** cmark-gfm e markdown-it mostram o texto do documento em todos os casos novos, salvo as limitações declaradas na docstring de `serializacao.py` (sem autolink, `&amp;` no meio da URL aparece `&`; no GitHub, o `>` de "<https://…>" e a aspa curva final entram no link; um `\<` logo depois da URL perde a barra).

## Revisões adversariais

**Primeira (2026-11-09), sobre a variante "ao menos uma vizinha nova" e o escape de entidade.** Achado grave, confirmado no renderizador: a variante criava estrutura Markdown e contrariava a cláusula aprovada — levado ao usuário, que aprovou a regra U+ e as decisões 3 e 4. Também: a lista de limitações da serialização não citava a cerca de código (engole o resto) nem a definição de link (some); a barra a mais dentro de URL corrompia o link; entidade montada através de nós de texto não é escapada (declarada); testes faltando para "°" sozinho e para nomes de entidade com maiúscula e dígito (sete mutantes sobreviviam).

**Segunda (2026-11-10), sobre a regra U+, o escape de início de linha nó a nó e a URL.** Dois achados médios, aplicados: (1) o cmark-gfm reconhece `https://` depois de `:`, `<`, aspas ou dígito, e a regra da especificação do GFM o escapava — a referência ABNT "Disponível em: <https://…>" saía com `%5C` no endereço; (2) fechamento seguido de pontuação de frase ("”.", "),", "[...]:") sumia da sobra. Menores, aplicados: construção escondida depois de prefixo de bloco ("> ```", "- [x]:", a nossa caixa de seleção seguida de "[...]:"), depois de quebra de linha no nó anterior, partida entre nós, depois de comentário HTML, depois de espaço inseparável, e a montada pela própria conversão (`<del>~nota</del>` → "~~~nota~~") — todos resolvidos trocando o escape nó a nó pela passada sobre as linhas; URL sem domínio válido; frase da docstring do alinhamento que prometia demais; limitações declaradas (barra do `\<` depois da URL, duplicação de "[...]" que o nativo também tem, `ftp://`). Três mutantes sobreviviam por bug real (recuo, corte no `<`, `(` antes da URL); com os testes novos, os 25 mutantes rodados morrem (regras 2 e 3, cada alternativa da construção, recuo, prefixos, passada desligada, régua e `<pre>` sem proteção, sete variantes da URL, entidade desligada).

## Saída antes

```text
==============================================================================
PARTE A3S — símbolo isolado na sobra do OCR (item 5 da Fase 2); entidade, início de linha e URL no Markdown (item 7 da Fase 3)
==============================================================================

----- (1) sobra de blocos reais do OCR com símbolo isolado, em dois blocos mistos montados com eles, e o Markdown dela

bloco real: 'Economicidade - é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
    (a) depois de um parágrafo nativo: sobra 'Economicidade é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
        Markdown 'Economicidade é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
    (b) com 'Economicidade' nativo: sobra 'é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
        Markdown 'é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
bloco real: 'Eficiência – é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
    (a) depois de um parágrafo nativo: sobra 'Eficiência é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
        Markdown 'Eficiência é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
    (b) com 'Eficiência' nativo: sobra 'é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
        Markdown 'é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
bloco real: 'III - fiscalizar sua execução. ”'
    (a) depois de um parágrafo nativo: sobra 'III fiscalizar sua execução.'
        Markdown 'III fiscalizar sua execução.'
    (b) com 'III' nativo: sobra 'fiscalizar sua execução.'
        Markdown 'fiscalizar sua execução.'
bloco real: 'Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação. (§ 4º, art.17 do Decreto Rio nº 51.629/2022).'
    (a) depois de um parágrafo nativo: sobra 'Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação. 4º, art.17 do Decreto Rio nº 51.629/2022).'
        Markdown 'Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação. 4º, art.17 do Decreto Rio nº 51.629/2022).'
    (b) com 'Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação.' nativo: sobra '4º, art.17 do Decreto Rio nº 51.629/2022).'
        Markdown '4º, art.17 do Decreto Rio nº 51.629/2022).'
bloco real: 'verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a assegurar o cumprimento das cláusulas avençadas'
    (a) depois de um parágrafo nativo: sobra 'verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas com vista a assegurar o cumprimento das cláusulas avençadas'
        Markdown 'verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas com vista a assegurar o cumprimento das cláusulas avençadas'
    (b) com 'verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas' nativo: sobra 'com vista a assegurar o cumprimento das cláusulas avençadas'
        Markdown 'com vista a assegurar o cumprimento das cláusulas avençadas'

----- (2) página montada: citação real sob um bloco do OCR; entidades literais; URL; descrição de VLM em linhas

Fase 2, conteúdo final de cada objeto (a imagem acrescentada como `descrever_pagina` a deixaria):
               ocr  rótulo=Text  '<p>4º, art.17 do Decreto Rio nº 51.629/2022).</p>'
            nativa  rótulo=Text  '<p>Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação.</p>'
            nativa  rótulo=None  '<p>Em HTML, escreva &amp;amp; para o e comercial e &amp;lt;b&amp;gt; para abrir o negrito.</p>'
            nativa  rótulo=None  '<p>Consulte https://prefeitura.rio/exibe_conteudo?id=4_5 para o modelo_de_termo.</p>'
               vlm  rótulo=None  '<p>A imagem mostra um quadro com dois campos.\n---\nNo rodapé, a assinatura do fiscal.</p>'

Fase 3, Markdown da página (itens 5 e 7):

----- página 1 (índice 0): 5 nó(s), toda_ocr=False

*(texto extraído via OCR)*

4º, art.17 do Decreto Rio nº 51.629/2022).

Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação.

Em HTML, escreva &amp; para o e comercial e &lt;b&gt; para abrir o negrito.

Consulte https://prefeitura.rio/exibe\_conteudo?id=4\_5 para o modelo\_de\_termo.

*(descrição de imagem gerada por VLM)*

A imagem mostra um quadro com dois campos.
---
No rodapé, a assinatura do fiscal.
```

## Saída depois

```text
==============================================================================
PARTE A3S — símbolo isolado na sobra do OCR (item 5 da Fase 2); entidade, início de linha e URL no Markdown (item 7 da Fase 3)
==============================================================================

----- (1) sobra de blocos reais do OCR com símbolo isolado, em dois blocos mistos montados com eles, e o Markdown dela

bloco real: 'Economicidade - é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
    (a) depois de um parágrafo nativo: sobra 'Economicidade - é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
        Markdown 'Economicidade - é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
    (b) com 'Economicidade' nativo: sobra 'é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
        Markdown 'é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.'
bloco real: 'Eficiência – é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
    (a) depois de um parágrafo nativo: sobra 'Eficiência – é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
        Markdown 'Eficiência – é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
    (b) com 'Eficiência' nativo: sobra 'é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
        Markdown 'é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.'
bloco real: 'III - fiscalizar sua execução. ”'
    (a) depois de um parágrafo nativo: sobra 'III - fiscalizar sua execução. ”'
        Markdown 'III - fiscalizar sua execução. ”'
    (b) com 'III' nativo: sobra 'fiscalizar sua execução. ”'
        Markdown 'fiscalizar sua execução. ”'
bloco real: 'Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação. (§ 4º, art.17 do Decreto Rio nº 51.629/2022).'
    (a) depois de um parágrafo nativo: sobra 'Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação. (§ 4º, art.17 do Decreto Rio nº 51.629/2022).'
        Markdown 'Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação. (§ 4º, art.17 do Decreto Rio nº 51.629/2022).'
    (b) com 'Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação.' nativo: sobra '(§ 4º, art.17 do Decreto Rio nº 51.629/2022).'
        Markdown '(§ 4º, art.17 do Decreto Rio nº 51.629/2022).'
bloco real: 'verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a assegurar o cumprimento das cláusulas avençadas'
    (a) depois de um parágrafo nativo: sobra 'verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a assegurar o cumprimento das cláusulas avençadas'
        Markdown 'verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a assegurar o cumprimento das cláusulas avençadas'
    (b) com 'verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas' nativo: sobra '[...] com vista a assegurar o cumprimento das cláusulas avençadas'
        Markdown '[...] com vista a assegurar o cumprimento das cláusulas avençadas'

----- (2) página montada: citação real sob um bloco do OCR; entidades literais; URL; descrição de VLM em linhas

Fase 2, conteúdo final de cada objeto (a imagem acrescentada como `descrever_pagina` a deixaria):
               ocr  rótulo=Text  '<p>(§ 4º, art.17 do Decreto Rio nº 51.629/2022).</p>'
            nativa  rótulo=Text  '<p>Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação.</p>'
            nativa  rótulo=None  '<p>Em HTML, escreva &amp;amp; para o e comercial e &amp;lt;b&amp;gt; para abrir o negrito.</p>'
            nativa  rótulo=None  '<p>Consulte https://prefeitura.rio/exibe_conteudo?id=4_5 para o modelo_de_termo.</p>'
               vlm  rótulo=None  '<p>A imagem mostra um quadro com dois campos.\n---\nNo rodapé, a assinatura do fiscal.</p>'

Fase 3, Markdown da página (itens 5 e 7):

----- página 1 (índice 0): 5 nó(s), toda_ocr=False

*(texto extraído via OCR)*

(§ 4º, art.17 do Decreto Rio nº 51.629/2022).

Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação.

Em HTML, escreva \&amp; para o e comercial e \&lt;b\&gt; para abrir o negrito.

Consulte https://prefeitura.rio/exibe_conteudo?id=4_5 para o modelo\_de\_termo.

*(descrição de imagem gerada por VLM)*

A imagem mostra um quadro com dois campos.
\---
No rodapé, a assinatura do fiscal.
```
