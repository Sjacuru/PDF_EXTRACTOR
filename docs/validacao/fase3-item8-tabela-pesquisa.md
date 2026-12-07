# Pesquisa para o desenho do item 8 da Fase 3 — serialização de tabela (Ramo 5)

- **Data:** 2026-10-30
- **O que é:** os quatro relatórios de pesquisa produzidos antes de desenhar o item 8 (serialização de tabela: pipe-table GFM sem célula mesclada, HTML com `rowspan`/`colspan` quando há, tabela continuada pelo item 6 serializada como uma só). Quatro agentes independentes rodaram em paralelo, cada um com uma lente: contrato de dados (o que `EstruturaTabela`/`CelulaTabela`/`ContinuidadeTabela` garantem, verificado por código e por execução), prática dos conversores existentes (código-fonte e documentação, URLs com data), medição das 33 tabelas do corpus com um protótipo descartável, e crítica adversarial do desenho (casos de borda com entrada e saída desejada, lista de testes).
- **Por que está no repositório:** o diretório temporário da sessão evapora; os números e as fontes abaixo são citados na anatomia do item 8 e no CLAUDE.md. Os caminhos de `scratchpad` citados nos relatórios eram temporários e não existem mais.
- **Status:** artefato de inspeção. Texto bruto dos agentes, sem edição além do rebaixamento dos títulos; as conclusões incorporadas ao desenho estão no CLAUDE.md (item 8 da Fase 3).

> Artefato de inspeção humana. NÃO é golden-file.

## Relatório 1 — contrato de dados

### Levantamento do contrato de dados do serializador de tabela (item 8 da Fase 3)

Pipeline medido: `scripts/validar_continuidade_tabela.py::fase2_sem_ocr` (introspecção nativa → classificação → `reconstruir_tabela` → `reconciliar_pagina` com OCR vazio) + itens 3, 5 e 6 da Fase 3, sobre `docs/Testes_PDF/sintetico_tabela_continuada.pdf` (23 tabelas, 1.297 células) e o manual inteiro (10 tabelas, 660 células; p.40, 43, 44, 47 detalhadas). Script e saída bruta em `C:\Users\sjacu\AppData\Local\Temp\claude\c--Users-sjacu-GitHub-PDF-Extractor\e9fec9c9-b815-4192-819f-47c2e1e92e3b\scratchpad\levantar_contrato_tabela.py` e `saida_levantamento.txt`. Nada no repositório foi modificado.

#### 1. Contrato — invariantes

##### O objeto de tabela (`ObjetoGeometrico`)
- **`estrutura_tabela is not None` é o único sinal de "isto é tabela"** — `ordem_leitura.e_no_de_leitura` (`fase3/ordem_leitura.py:124-135`), `e_texto_serializavel` (`fase3/serializacao.py:416-422`) e `_tabelas` (`fase3/continuidade_tabela.py:270-271`) usam só esse campo. [verificado por código]
- `tipo_preliminar` é sempre `VETOR_GRAFICO`: a Fase 1 nunca emite `TABELA_NATIVA` (`fase1/introspeccao_nativa.py:99`; `fase2/classificacao.py:172-177` só trata o valor para mapa montado à mão). 33/33 tabelas. [verificado por código + execução]
- `proveniencia = PARSER_TABELA`, atribuída em `fase2/reconciliacao.py:464` (e `:456` quando a estrutura é `None`). 33/33. [verificado por execução]
- `conteudo = None`, `rotulo_semantico = None`, `glifos_absorvidos = 0`, `falhas = []` em 33/33 — a tabela nunca recebe rótulo do OCR (`_rotular_pelo_bloco` só roda sobre texto nativo, `reconciliacao.py:241-248`). [verificado por execução; o `falhas=[]` é também consequência do item 4 abaixo]
- `objeto.bbox` ≠ envoltória da grade: p.47 bbox x1=744,7 vs envoltória 728,5 (DAN-0003, decoração fundida). Use `envoltoria_da_grade` se precisar da caixa; para serializar não precisa de bbox. [verificado por execução]

##### `EstruturaTabela` / `CelulaTabela` (`src/pdf_extractor/modelos.py:204-284`)
- `__post_init__` só garante: `n_linhas, n_colunas >= 0`; `colspan, rowspan >= 1`; cada célula cabe na grade (`linha+rowspan <= n_linhas`, `coluna+colspan <= n_colunas`). **Não** garante cobertura, ausência de sobreposição, unicidade de posição nem `celulas` não vazia (`celulas=()` é default; `EstruturaTabela(0, 3)` é legal — `tests/fase3/test_continuidade_tabela.py:410-417`). [verificado por código]
- **Do parser, toda posição (linha, coluna) é coberta por exatamente uma célula contando spans**: o laço de `reconstruir_tabela` (`fase2/tabela.py:280-319`) cria uma célula para cada posição não ocupada e marca o retângulo do span como ocupado. Medido: 0 buracos, 0 posições duplas nas 33 tabelas. [verificado por código + execução]
- **Só âncoras são emitidas** (canto superior esquerdo; `colspan`/`rowspan` dizem a extensão). [verificado por código]
- **`celulas` vem em ordem (linha, coluna) crescente**, row-major, e a reconciliação preserva a ordem (`reconciliacao.py:344-361` reconstrói na mesma sequência). 33/33, posições únicas. [verificado por código + execução]
- **`celulas` nunca é vazia quando a estrutura existe**: `reconstruir_tabela` devolve `None` se `n_linhas < 1 or n_colunas < 1` (`tabela.py:275-278`) e, caso contrário, o laço produz ≥1 célula. [verificado por código]
- **Linha da grade sem nenhuma célula ancorada existe em dados reais** (toda ela coberta por `rowspan` de cima): manual p.38 linha 18, p.43 linha 7, p.44 linha 21. Em p.43 a linha 7 é coberta por `(5,0,rs=3)` e `(6,1..3,rs=2)`. [verificado por execução]
- `n_colunas` igual entre `anterior` e `continuacao` (`fase3/modelos.py:121-126`); `n_linhas` e o padrão de mescla **diferem** (p.43: 10 mescladas; p.44: 15, em linhas diferentes). [verificado por código + execução]
- Mescla observada: sintético 10/23 (só `colspan=3` no título, linha 0); manual 9/10 (colspan de linha inteira e rowspan 2–3, inclusive `rowspan` em células **vazias**, p.43 `(5,0,1,3)`). Sem mescla não retangular. [verificado por execução]

##### `CelulaTabela.conteudo`
- `None` = célula vazia (parser nunca preenche; só a reconciliação preenche). Sintético 896 None / 401 com texto; manual 559 / 101. [verificado por execução]
- String presente é **sempre `<p>texto</p>`** vindo de texto nativo cru (`_normalizar_para_html`, `reconciliacao.py:150-160`); 502/502 células com conteúdo começam por `<p>`. Nunca `<hN>`: a célula é montada antes da rotulagem (`:460-462` vs `:471`) e o nativo consumido por célula é excluído da rotulagem (`:243`). Nunca `<b>`, `<ul>`, `<input>`, `<math>`, nunca HTML do OCR (DAN-0006, `:36-41`). 0 ocorrências de tag além de `<p>`. [verificado por código + execução]
- **Vários `<p>` concatenados são possíveis por código**: `"".join(_normalizar_para_html(c.conteudo) for ...)` sobre todos os nativos com ≥60% da área dentro da célula (`COBERTURA_MINIMA_CELULA`, `:107`; `:345-361`), ordenados por `(y0, x0)`. **0 ocorrências nos 33 casos.** [verificado por código; execução: 0]
- String vazia / `<p></p>`: inalcançável a partir da Fase 1 (`introspeccao_nativa.py:47-49` descarta bloco sem texto; `_textos_nativos` exige conteúdo truthy, `reconciliacao.py:320-326`). Só por objeto montado à mão. 0 ocorrências. [verificado por código + execução]
- Caracteres sensíveis à pipe-table (`|`, `$`, `*`, `_`, `<`, `>`, `&`, `\n`, uso privado U+E000–F8FF, texto começando por marcador Markdown): **0 ocorrências nas 502 células com conteúdo** dos dois documentos. [verificado por execução]
- Cada texto nativo entra em no máximo uma célula de uma tabela da página (`ja_consumidos` compartilhado, `:336-340`); ≥60% em células disjuntas é impossível. [verificado por código]

##### Texto que não cai em célula alguma
- Fica como `TEXTO_CORRIDO` independente, `proveniencia=NATIVA` (`_finalizar_sem_ferramenta`, `reconciliacao.py:478-483`), dentro da envoltória da tabela. **Todas as 10 tabelas do manual têm texto solto** (sintético: 0): p.40 3 ("Ocorrência saneada? (S/N) Observação" — rótulos fundidos; "Instruções de preenchimento: 1. Todas…" — bloco que atravessa 8 linhas mescladas); p.43 4 ("1 Início dos serviços", "1.7 A contratada…", "2.1…", "2.9…"); p.44 7; p.47 11 (cabeçalho "Responsável Tarefas Janeiro…" e as 10 linhas "(Nome do responsável) N.(descrever tarefas)"). [verificado por execução]
- Na ordem de leitura esses objetos vêm **depois** da tabela (regra vertical: faixas se sobrepõem e `y0` da tabela é menor): p.40 tabela na posição 8/16, soltos em 12, 14, 15; p.43 11/18 → 14–17; p.44 5/20 → 12–18; p.47 14/40 → 16–32 **intercalados com fragmentos de imagem** (faixas de fundo dentro da região da tabela, posições 20, 22, 24…). Tabela é nó e separador (`ordem_leitura.py:47-62`). [verificado por execução]
- O mesmo mecanismo põe os rótulos de coluna fundidos numa célula só: no sintético a linha de rótulos sai como `(0,'')`, `(1,'Item Descrição Valor')`, `(2,'')` em todas as 23 tabelas. É o achado do DAN-0006 (2026-10-27), já decidido para a reabertura do item 5 da Fase 2 antes do item 11. [verificado por execução]

##### `orfaos`
- Faixas retangulares da **bbox do objeto** fora da grade, uma por lado que extrapola mais de `TOLERANCIA_COLAPSO=2pt` (`tabela.py:206-239`); só geometria; só existem quando `bbox` é passada (orquestrador passa sempre, `fase2/orquestrador.py:73-75`). Manual: 1 caso, p.47 `(728.5, 195.8, 744.7, 427.7)` (o `'D'` de "Dezembro"); sintético: 0. Com OCR real, bloco que cai na região órfã já virou objeto independente na reconciliação (`:371-391`) — **o serializador não precisa ler `orfaos`.** [verificado por código + execução]

##### `reconstruir_tabela` → `None`
- Devolve `None` só com `n_linhas < 1 or n_colunas < 1`; não levanta. Para `VETOR_GRAFICO` roteado por `forma_grade` é **inalcançável**: `forma_grade` exige ≥3 fronteiras em cada direção (`tabela.py:135-139`) sobre o mesmo `_calcular_grade(retas)` com as mesmas `retas` (`ObjetoRoteado.retas`, `classificacao.py:139-142`; orquestrador `:74`). Só alcançável via `TABELA_NATIVA` montado à mão. 0 casos no corpus. [verificado por código + execução]
- Quando acontece: objeto fica com `proveniencia=PARSER_TABELA`, `estrutura_tabela=None`, `conteudo=None`, **`falhas=[]`** — ver surpresa 1.

##### `ContinuidadeTabela` (`fase3/modelos.py:80-132`) e `detectar_continuidade_tabelas`
- Lista na ordem das páginas; **no máximo uma ligação por par consecutivo**; `anterior` = última tabela na ordem de leitura de N, `continuacao` = primeira de N+1 (`continuidade_tabela.py:240-259`). Logo um objeto é `anterior` de ≤1 ligação e `continuacao` de ≤1 — cadeias são lineares, sem bifurcação. [verificado por código]
- **Cadeia = mesmo objeto por identidade**: sintético caso 3, ligações idx 4→5 e 5→6 compartilham `id=3212751106448` como `continuacao` da primeira e `anterior` da segunda (`test_continuidade_tabela.py:178-187`). `ContinuidadeTabela` é `eq=False` (hasheável); `ObjetoGeometrico` é igual por campos — e o sintético tem tabelas idênticas em páginas diferentes (caso 5), então `==`/`in` erram; **mapear por `id()`**. [verificado por código + execução]
- **`linhas_cabecalho_repetidas` = número de linhas iniciais da grade de `continuacao` a descartar.** Cálculo (`:381-407`): corrida de linhas idênticas à `anterior` (assinatura por linha), `repetidas = última linha com conteúdo na corrida + 1`, recuada até não cortar célula mesclada (nenhuma célula com `linha < repetidas < linha+rowspan`). Consequência para quem serializa: **descartar toda célula com `celula.linha < repetidas` e subtrair `repetidas` das demais** — nenhuma célula descartada se estende além do corte. [verificado por código]
- Faixa vinda do detector: `0 ≤ repetidas ≤ n_linhas−1` — o caso "todas as linhas repetem e a última tem conteúdo" é a **cópia** e **não gera ligação** (`:395-396`; `test_copia_identica_nao_liga`, `:549`). A dataclass aceita `== n_linhas` só para registro montado à mão (`modelos.py:127`). O serializador nunca vê cópia: ela é a ausência de ligação (sintético idx 9→10 ausente da lista). [verificado por código + execução]
- `repetidas = 0` ocorre: sintético idx 2→3 (continuação sem cabeçalho repetido). Observado também 1, 2 e, no manual, **5** (p.43→44: título mesclado, "Processo de contratação:", "Favorecido:", "Mês de competência:", rótulos). [verificado por execução]
- `_mesma_estrutura` garante `n_colunas` e larguras iguais, **não** `n_linhas` nem o padrão de mescla. [verificado por código + execução]
- Sintético: 9 ligações (8 se os blocos do item 3 forem devolvidos — o rodapé "Página 18" sem rótulo bloqueia o caso 9); manual: 1 (p.43→44). [verificado por execução]

#### 2. O que o serializador precisa tratar

| Caso | Status no corpus | Fonte |
|---|---|---|
| Buraco na grade / posição coberta por duas células | Impossível do parser; possível em estrutura montada à mão (sem invariante) | código + 0/33 |
| Zero células / `n_linhas = 0` | Só montado à mão; **pode aparecer numa ligação** (`test_estrutura_sem_celulas…`) | código + teste |
| Linha da grade sem célula ancorada (só rowspan de cima) | **Real**: p.38 l.18, p.43 l.7, p.44 l.21 — na forma HTML exige `<tr></tr>` vazio para a aritmética do rowspan; na pipe não ocorre (sem mescla não há rowspan) | execução |
| Órfãos | 1 caso (p.47); informativos, já resolvidos pela reconciliação | execução |
| Célula com vários `<p>` | Possível por código; 0 observados; `html_para_markdown` isolado devolve `'a\n\nb'` (quebra a linha da pipe); dentro de `<td>` devolve `'a  b'` (dois espaços) | execução |
| Célula com `<br/>` | Isolado → `'a\\\nb'` (quebra); dentro de `<td>` → `a<br>b` (regra do Ramo 5 já implementada, `serializacao.py:278-279`) | execução |
| Célula com heading/lista/checkbox/math | **Impossível hoje** (só `<p>` de texto nativo); medido para o futuro, dentro de `<td>`: `<h2>` perde o `##`, lista vira `- a - b`, checkbox `[x] ok`, math `$…$`; math com `\|` força a tabela inteira para HTML (`:339-343`) | código + execução |
| `None` vs `''` vs `<p></p>` | `None` = vazia (único caso real); os outros só à mão; `tokens_sem_tags('<p></p>') == []` serve de teste de vazio | código + execução |
| `|`, `$`, `*`, `_`, `<` no texto | 0 no corpus; dentro de `<td>` a conversão já escapa `\|`, `\$`, `\*`, `\_`, `\<` (`:289-303`) | execução |
| `<` cru do texto nativo (não escapado, DAN-0006) | Perde texto nas duas formas: pipe `\| Se a \|`, HTML preservado vira `<b c<="" então="" p="">`; e texto que **começa** por `<` nem é embrulhado em `<p>` (`reconciliacao.py:160`) | execução |
| Cadeia | Linear, por identidade; emitir a tabela uma vez no lugar do primeiro `anterior`, anexar cada `continuacao` sem as `repetidas` primeiras linhas; cada trecho continua na sua página | código + execução |
| Cópia | Não chega: sem ligação, duas tabelas independentes | código + execução |
| Decisão pipe × HTML na tabela ligada | Padrão de mescla difere entre trechos (p.43 ≠ p.44) — decidir sobre o conjunto final (anterior + linhas mantidas) | execução |
| Texto solto e imagens dentro da região da tabela | Saem como nós próprios **depois** da tabela, intercalados por `y0`; não são da tabela | execução |
| Linha com menos células que colunas (HTML montado com buraco) | markdownify emite a linha curta sem avisar (`\| 1 \|`); primeira linha vira cabeçalho mesmo em tabela de 1 linha | execução |

#### 3. Helpers reutilizáveis e visibilidade

- **`fase3/serializacao.py::html_para_markdown(html)`** (público) — já implementa o Ramo 5 para `<table>` em HTML: pipe quando não há `rowspan`/`colspan` > 1 (`_tem_celula_mesclada`, lido do atributo; `colspan="1"` não é mescla), HTML preservado quando há (espaço colapsado, `<br/>`→`<br>`, `&lt;` mantido, `<tr></tr>` preservado, `<p>` dentro de `<td>` **mantido**); `\|` em célula; célula vazia `|  |`; `strip` final. **Rota testada sobre 3 tabelas reais** (montar `<table>` com um `<tr>` por linha da grade e um `<td colspan rowspan>` por âncora): sintético idx 3 → pipe correta; idx 1 → HTML idêntico (733 chars); manual p.43 → HTML com `<tr></tr>` na posição 491. A primeira linha é sempre cabeçalho da pipe (`table_infer_header=True`, `:263`; markdownify 1.2.3 `convert_tr`). Chamar por célula isolada **não** é pipe-safe (quebras de linha, `|` não escapado — o escape de `|` só ocorre com `td` em `parent_tags`).
- Privados em `serializacao.py`: `_Protecao` (marcadores U+E000/U+E001 com série, `:193-229`), `_Conversor` (opções fixas, `convert_br`, `convert_hN`, `escape`, `:246-303`), `_formula`, `_caixa_de_selecao`, `_tem_celula_mesclada`, `_tem_barra_protegida`, `_proteger_tabelas_em_html`, `_tem_texto`, `_faixas`, `_lista_em_portugues`, `_intervalos_dos_contadores`. Públicos: `ContextoPagina`, `e_texto_serializavel`, `contexto_da_pagina`, `nota_de_pagina_ocr`, `serializar_texto`, `descrever_paginas`, `marca_de_paginas`, `serializar_bloco_repetido`, `MARCA_OCR`.
- **`fase3/continuidade_tabela.py`**: públicos `detectar_continuidade_tabelas`, `e_texto_de_corpo`, `envoltoria_da_grade`, `larguras_de_coluna`, `ROTULOS_DE_MARGEM`, alias `Linha`. **Privados** (o script de validação os importa, precedente de script, não de produção): `_tabelas`, `_linhas` (assinatura por linha: `((coluna, colspan, rowspan, tokens), …)` só das âncoras — **não serve para serializar**, é comparação), `_linhas_com_conteudo` (linha coberta por célula com token, ancorada ou por rowspan), `_linhas_de_cabecalho_repetidas`, `_mesma_estrutura`, `_bloqueia`, `_ha_bloqueio_*`, `_centro_vertical`, `_ocorrencias_por_pagina`. Agrupar células por `celula.linha` para a serialização é trivial e não existe pronto.
- **`fase3/cabecalho_rodape.py::tokens_sem_tags`** (público): tags→espaço, `split()` — teste de "célula tem texto".
- **`fase3/modelos.py::ContinuidadeTabela`** (público, `eq=False`). **`fase3/geometria.py`**: `PISO_RUIDO_EXTRACAO`, `mesma_coordenada`, `sobrepoe_na_horizontal` (públicos; não necessários para serializar).
- **`fase2/reconciliacao.py::_normalizar_para_html`** e `COBERTURA_MINIMA_CELULA` privados/da Fase 2 — não reusar.

#### 4. Surpresas

1. **`reconstruir_tabela → None` não gera `FalhaRegistrada` em lugar nenhum.** `fase2/orquestrador.py:64-77` só atribui o resultado; a única falha que o orquestrador constrói é `_falha_servidor_indisponivel` (grep). As docstrings dizem o contrário (`tabela.py:250-252` "o orquestrador registra isso como FalhaRegistrada"; `reconciliacao.py:425-426`; `tests/fase2/test_reconciliacao.py:320-321`). Efeito: objeto com `proveniencia=PARSER_TABELA`, sem estrutura, sem conteúdo, sem falha → **não é nó de leitura** (`e_no_de_leitura`) → sumiria em silêncio, e o marcador previsto pelo Ramo 7 ("`estrutura_tabela=None` por falha de reconstrução recebe o mesmo marcador") não tem como disparar. Hoje inalcançável a partir da Fase 1 (ver acima), mas é lacuna latente a decidir antes do item 10/11.
2. **Linhas da grade sem âncora são reais** (3 tabelas do manual) — a forma HTML precisa emitir `<tr></tr>` vazio; `_linhas` devolve `()` para elas.
3. **Toda tabela do manual sai incompleta hoje**: rótulos fundidos numa célula e texto solto emitido depois da tabela (DAN-0006; reabertura do item 5 da Fase 2 já decidida). O serializador não deve compensar.
4. `_normalizar_para_html` não embrulha texto que **começa** por `<` (`reconciliacao.py:160`), além de não escapar `<`/`>`/`&`: perda de texto nas duas formas de tabela. 0 casos no corpus (medido).
5. No pipeline sem modelo as imagens ficam `proveniencia=None` (VLM não roda) — não é contrato, não ler como tal.
6. [suposição] A reabertura do item 5 da Fase 2 vai mudar **o que vem nas células** (rótulos repartidos; eventualmente HTML do OCR) mas não **a forma** do contrato (`EstruturaTabela`/`CelulaTabela`); o bloco `Table` do OCR sem grade nossa virará `TEXTO_CORRIDO` com `<table>` em `conteudo`, que o item 7 já converte — fora do item 8, e fora da continuidade (`continuidade_tabela.py:178-180`).

## Relatório 2 — prática dos conversores existentes

### Pesquisa de prática — serialização de tabela em Markdown (célula mesclada e tabela entre páginas)

Data de consulta de todas as URLs: **2026-10-30**. Fontes baixadas e scripts de teste ficaram em `C:\Users\sjacu\AppData\Local\Temp\claude\c--Users-sjacu-GitHub-PDF-Extractor\e9fec9c9-b815-4192-819f-47c2e1e92e3b\scratchpad\prior_art\` (`dl\` = código-fonte baixado, `scripts\` = testes e saídas). Nenhum arquivo do repositório foi modificado. Tudo marcado **[V]** foi verificado em código-fonte, execução ou texto da fonte; **[S]** é suposição ou resumo de busca não confirmado na fonte primária.

#### 1. Tabela comparativa — célula mesclada

| Ferramenta | Formato padrão da tabela no Markdown | Célula mesclada (`rowspan`/`colspan`) | Opção para HTML | Fonte |
|---|---|---|---|---|
| **Docling / docling-core 2.105.0** (2026-10-27) | Sempre pipe-table GFM via `tabulate(tablefmt="github")` | **Duplica o texto** em toda posição coberta: `grid` repete o mesmo objeto (`table_data[i][j] = cell` para todo i,j do span) e o serializador emite `col.text` por posição. **Execução real**: cabeçalho `TITULO MESCLADO - Item \| TITULO MESCLADO - Procedimento \| TITULO MESCLADO - Sim/Nao`, célula `1` com rowspan repetida nas duas linhas. Deliberado: CHANGELOG v2.102.0 (2026-10-18) "serializer: Repeat the text of a column-spanning RichTableCell in every column (#857)". Cabeçalhos empilhados são fundidos por coluna com `" - "`; docstring chama isso de "unavoidable lossy flattening". **A página de docs diz o contrário** ("writes cell text at the origin position only… all other grid positions covered by the span are rendered as empty cells") — contradiz código e execução. `export_to_html` emite só na origem, com `rowspan="N"`/`colspan="N"` e `<th>` para `column_header`/`row_header`/`row_section` | Não há parâmetro em `export_to_markdown` (assinatura L4000–4030); docs: trocar o `BaseTableSerializer` | [V] `docling_core/types/doc/items/table/table_data.py` L129–160; `docling_core/transforms/serializer/markdown.py` L710–720 (docstring "exactly one header row and no spans"), L835–853, L664, L668–707; `docling_core/transforms/serializer/html.py` L416–485 (L450–453 origem; L468–471 atributos); CHANGELOG.md L49, L63; execução `scripts\test_docling_merged.py`; docs https://docling-project.github.io/docling/concepts/serialization/ |
| **Marker** (datalab-to/marker, master) | Pipe-table (`html_tables_in_markdown=False` por padrão) | **Não duplica**: origem recebe o texto, posições cobertas recebem `""` ("Empty cell due to rowspan/colspan"). O `\|` no texto da célula vira **espaço** (não `\|`); `<br>` fica literal; `<math>` vira `$…$`. Célula `<td rowspan=N colspan=M>` só existe no HTML interno | `html_tables_in_markdown=True` → `str(el)` cru, entre linhas em branco | [V] `marker/renderers/markdown.py` L128–226 (L129–130 flag; L160 pipe→espaço; L170–178 `""`), L284–286, L299–300 (`sub_symbol="<sub>"`, `sup_symbol="<sup>"`); `marker/schema/blocks/tablecell.py` L26–37 |
| **pymupdf4llm 2.0** (pymupdf/pymupdf4llm, main) + **PyMuPDF** | Pipe-table | Dois caminhos. (a) Legado (`pymupdf_rag.py`): `tabs[i].to_markdown(clean=False)` → `Table.to_markdown(fill_empty=True)` do PyMuPDF, cuja docstring diz: "cell content None is replaced by the values above (columns) or left (rows) in an effort to approximate row and columns spans" → **duplica**. **Execução real (PyMuPDF 1.28.0)**: `\|SECAO A (mesclada em 3 colunas)\|SECAO A (…)\|SECAO A (…)\|` e `1` repetido na linha seguinte; com `fill_empty=False` saem células vazias. (b) Caminho `pymupdf_layout`: matriz completa h_lines×v_lines sem conceito de span; `None` → `""` | `table_output="html"` (novo): reconstrói `<table>` a partir de `Table.placements` (SpanCell com colspan/rowspan) — exige PyMuPDF com `find_tables(refine=True)`/`Table.to_html` (só em main; na 1.28.0 instalada: `TypeError`/`AttributeError`) | [V] `src/helpers/pymupdf_rag.py` L348–356, L381, L409, L436–437; PyMuPDF `src/table.py` L1788–1856 (L1792–1794 docstring; L1813–1825 cópia), L1858–1877 `to_html`; `src/helpers/document_layout.py` L61–99; `src/helpers/utils.py` L1003–1025; `src/helpers/table_html/reconstruct.py` L13–54; execução `scripts\test_pymupdf_merged2.py` |
| **MinerU 2.6.8** (tag `mineru-2.6.8-released`) | **Sempre HTML** `<table>` embutido no Markdown (`para_text += f"\n{span['html']}\n"`) | Preservada (HTML do modelo de tabela, com spans) | — | [V] `mineru/backend/pipeline/pipeline_middle_json_mkcontent.py` L82–89 |
| **MinerU 4.x** (master; renderização delegada ao pacote **docvortex 0.6.8**, PyPI 2026-10-29) | **Pipe-table se simples; HTML se complexa** — `_is_complex_table`: tabela aninhada, `<thead>` com >1 `<tr>`, **qualquer célula com atributo `rowspan` ou `colspan`**, >1 `<p>` numa célula, tag de bloco/complexa | Preservada em HTML (gatilho idêntico ao nosso Ramo 5). Na pipe-table: `<br>` preservado, `\|` → `\|`, `<` → `&lt;`, `&` → `&amp;`, `\` → `\\`; linha de cabeçalho escolhida pela presença de `<th>` | Automático | [V] wheel `docvortex/render/_internal/markdown/table.py` L79–97, L116–137, L140–166, L262–273 |
| **Unstructured** | Não emite Markdown; `Table.text` é texto plano e `metadata.text_as_html` guarda `<table>` | Preservada: `cells_to_html` emite `<thead>`/`<tbody>`, `th`/`td`, `colspan`/`rowspan` quando >1 | n/a | [V] `unstructured_inference/models/tables.py` L746–794 (L777–782); `unstructured/documents/elements.py` L224 |
| **Azure Document Intelligence** (Layout, `outputContentFormat=markdown`) | **Sempre HTML**: "Implements full HTML table markup (`<table>`, `<tr>`, `<th>`, `<td>`) rather than standard Markdown tables" | "Preserves merged cell with HTML rowspan and colspan attributes"; `<caption>`; "two blank lines before each table"; nota de rodapé da tabela como parágrafo depois | n/a | [V] https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/concept/markdown-elements?view=doc-intel-4.0.0 (ms.date 2026-04-16; updated 2026-10-19) |
| **LlamaParse** | v2: `output_tables_as_markdown` ("unset"): `true` → pipe, `false` → HTML. v1 (deprecated): `output_tables_as_HTML` | Docs v2: "Pipe tables are simpler but cannot represent merged cells; HTML can, with `colspan`" (ex.: `<th colspan="3">Financial Measures…`). Docs v1: "A common issue with markdown table is that they do not handle merged cells well… return table as html with `colspan` and `rowspan`". Blog (2026-10-08): na conversão para pipe "the format no longer explicitly says that FY2026 covers both Revenue and Margin" | Sim (acima) | [V] https://developers.llamaindex.ai/llamaparse/parse/features/tables/ ; https://developers.llamaindex.ai/python/cloud/llamaparse/features/parsing_options ; https://www.llamaindex.ai/blog/markdown-is-all-you-need |
| **Mistral OCR** | `table_format` ∈ {`null`, `markdown`, `html`} (OCR 2512+): `null` "Returns tables inline as Markdown within the extracted page"; `markdown`/`html` devolvem tabelas à parte, com placeholder `[tbl-3.html](tbl-3.html)` e campo `tables` | Anúncio do OCR 3 (2025-12-17): "markdown output enriched with HTML-based table reconstruction"; "Outputs HTML table tags with colspan/rowspan to fully preserve layout". [S] Não verificado se o modo inline (`null`) usa HTML ou pipe quando há mescla — os docs não trazem exemplo | `html` | [V] https://docs.mistral.ai/capabilities/document_ai/basic_ocr ; https://mistral.ai/news/mistral-ocr-3 |
| **Reducto** (extra, apareceu na busca) | `table_output_format` padrão `dynamic`: markdown se ≤30 células **e ≤4 células mescladas**, HTML acima disso | "Markdown cannot represent merged cells… will be flattened"; JSON idem | `html` | [V] https://docs.reducto.ai/configs/parse/table-output-formats.md |

#### 2. Tabela comparativa — tabela que atravessa páginas

| Ferramenta | Faz fusão? | Como decide | Cabeçalho repetido | Fonte |
|---|---|---|---|---|
| **Docling** | **Não** (por página) | Issue #2060 (2025-08-07, aberta): "Docling currently processes each table independently, even if a table continues on the next page"; autor relata de @dolfim-ibm "it would be nice to have it, but it's not straightforward to develop". Issue #2976 (2026-02-11, aberta, rotulada enhancement); comentário relata que a primeira linha de cada continuação é marcada erradamente como `column_header` | — | [V] https://github.com/docling-project/docling/issues/2060 ; /issues/2976 |
| **Marker** | Sim, só com `--use_llm` (`LLMTableMergeProcessor`) | Pré-filtro geométrico: páginas consecutivas, tabela ocupa >60% da altura da página, única tabela da página, `abs(Δlinhas) < 5` **ou** `abs(Δcolunas) < 2`; depois um VLM recebe as duas imagens + HTML e devolve `merge`/`direction` (`bottom`/`right`). Seis limiares configuráveis (0.6, 0.25, 20, 0.25, 10, 50) + dois fixos | **Não remove**: `join_cells` só desloca `row_id` e concatena; `join_html_tables` anexa todos os `<tr>` da tabela 2. O prompt pede fusão "if Table 2 has no headers" — a decisão fica com o modelo | [V] `marker/processors/llm/llm_table_merge.py` L24–50, L55–117, L184–200, L373–389, L408–426 |
| **pymupdf4llm** | Não encontrado | grep por `cross-page`/`across pages`/`merge` sem resultado | — | [V] (ausência) |
| **MinerU 2.6.8** | Sim, determinístico, padrão ligado (`MINERU_TABLE_MERGE_ENABLE`, 2.6.2) | Par = **primeiro bloco da página N+1 é tabela e último bloco da página N é tabela** (L396–405); legenda da continuação, se existir, tem de terminar com marcador `["(续)", "(续表)", "(continued)", "(cont.)"]`; tabela anterior sem footnote; diferença de **largura da bbox < 10%**; **mesmo total de colunas** (contagem ciente de colspan/rowspan) **ou** linhas de fronteira com mesmo nº de colunas | **Detecta e remove**: `detect_table_headers` compara até **5 linhas** (`max_header_rows=5`), célula a célula, por **igualdade exata de texto, colspan e rowspan**; `perform_table_merge` anexa `rows2[header_count:]` ao `tbody` da tabela 1 | [V] `mineru/utils/table_merge.py` L10, L112–171, L174–229, L323–373, L384–434; changelog 2.2.0 (2025-09-05), 2.6.2 (2025-10-24), 2.7.2 (2026-01-23) https://opendatalab.github.io/MinerU/reference/changelog |
| **MinerU 4.x / docvortex 0.6.8** | Sim (regras + etapa LLM opcional `llm_cell_merge.py` para célula cortada na fronteira) | `can_merge_tables`: legenda da continuação precisa de marcador (lista ampliada: "(cont'd)", "(…continued)", "续表"…), footnotes bloqueiam, largura <10%, depois `can_merge_by_structure`: mesmo `total_cols` ou fronteiras compatíveis. A fusão opera no **HTML** (`content/table/content.py`) e só depois o renderizador decide pipe/HTML | `MAX_HEADER_ROWS = 5`; `rows2[header_count:]` anexadas; conta expandida por rowspan | [V] `docvortex/content/table/structure.py` L109–140, L143–153, L156–185; `content/table/rules.py` L5–19; `content/table/models.py` L8; `content/table/content.py` L213–241; `mineru/backend/postprocess/table_merge/llm_cell_merge.py` |
| **Unstructured** | Só na plataforma, via chunker "Chunk by Table Merging" (LLM) | Age só em `Table` com `metadata.text_as_html` em páginas adjacentes; `table_merging_provider` obrigatório; `confidence_threshold` padrão `medium` | Não documentado | [V] https://docs.unstructured.io/api-reference/workflow/nodes/enhancement/chunker-chunk-by-table-merging.md |
| **Azure DI** | **Não no serviço**; amostra oficial de pós-processamento (último commit 2024-05-08) | Vertical: páginas consecutivas; **"only page header, page footer or page number between them"** (`paragraph.role not in ["pageHeader","pageFooter","pageNumber"]` → bloqueia); **mesmo `column_count`**; distância de offset ≤ 2. Horizontal: mesmo `row_count`, borda direita ≥ 99% e esquerda ≤ 1% da largura | **Só remove a linha delimitadora** (`\| - \| - \|`) da segunda pipe-table; o texto do cabeçalho repetido fica como linha de dados. A amostra pressupõe pipe-table (`BORDER_SYMBOL = "\|"`), formato de 2024; a página atual documenta HTML — [S] indício de que o formato mudou depois | [V] `sample_identify_and_merge_cross_page_tables.py` L18–30, L61, L163–183, L203–204, L238–260, L290–315, L349–364 (Azure-Samples/document-intelligence-code-samples) |
| **LlamaParse** | Sim, opt-in | v2 `merge_continued_tables` ("unset"): "Merge a table that spans several pages into one", resultado "appears on the first page with `merged_from_pages` metadata"; v1 `merge_tables_across_pages_in_markdown`: "when it make sense… the markdown will not be paginated, and all footer and headers will be removed". Lógica de decisão **não documentada** | Não documentado | [V] mesmas URLs do item anterior |
| **Mistral OCR** | Nada encontrado | — | — | [S] busca sem resultado |

#### 3. Fatos de especificação

**GFM 0.29-gfm (2019-04-06), §4.10 Tables (extension)** — https://github.github.com/gfm/ [V]:
- Tabela = "a single header row, a delimiter row separating the header from the data, and zero or more data rows". Não existe tabela sem cabeçalho.
- "Each row consists of cells containing arbitrary text, in which inlines are parsed" (HTML cru inline, como `<br>`, é inline e passa); "Block-level elements cannot be inserted in a table."
- `\|`: "Include a pipe in a cell's content by escaping it, including inside other inline spans" (Ex. 200).
- "The header row must match the delimiter row in the number of cells. If not, a table will not be recognized" (Ex. 203).
- "The remainder of the table's rows may vary in the number of cells. If there are a number of cells fewer than the number of cells in the header row, empty cells are inserted. If there are greater, the excess is ignored" (Ex. 204).
- "The table is broken at the first empty line, or beginning of another block-level structure" (Ex. 201–202).

**CommonMark 0.31.2, §4.6 HTML blocks** — https://spec.commonmark.org/0.31.2/#html-blocks [V]: condição de início 6 = linha começa com `<` ou `</` seguido de um dos nomes (…, `table`, `tbody`, `td`, `tfoot`, `th`, `thead`, `tr`, …) e depois espaço, tab, fim de linha, `>` ou `/>`; condição de fim: "line is followed by a blank line". Ex. 148 avisa que isso "can be surprising".

**Execução real (markdown-it-py 4.2.0, preset commonmark + regra table; `scripts\test_markdown_it*.py`)** [V]:
- Linha em branco entre dois `<tr>`: cada metade vira um bloco HTML tipo 6 novo (a linha seguinte começa com `<tr`) — a tabela sobrevive por acidente.
- Linha em branco em volta do texto de uma célula (`<td>\n\ntexto\n\n</td>`): sai `<td rowspan="2">\n<p>texto da celula</p>\n</td>` — um `<p>` injetado dentro da célula.
- Linha em branco seguida de linha que começa por texto: `<p>linha solta <td>c</td></tr></p>` — estrutura quebrada.
- Tabela HTML numa linha seguida de parágrafo **sem** linha em branco: o parágrafo é engolido pelo bloco HTML (sai cru, sem `<p>`). Consequência: linha em branco **antes e depois** do `<table>` e **nenhuma** dentro — o item 7 já faz isso (`" ".join(str(tabela).split())`, `\n\n` em volta), e a Azure documenta "two blank lines before each table".
- Pipe-table: `a<br>b` passa cru; `x \| y` → `x | y`; linha com célula a menos → `<td></td>`; célula a mais descartada em silêncio; cabeçalho 2 × delimitador 1 → vira parágrafo; linha em branco encerra a tabela e a linha seguinte vira parágrafo.

#### 4. Evidência sobre compreensão de tabela por LLM × formato (2024–2026, mais uma de 2023)

| Estudo | Modelos / dados | Resultado por formato | Observação |
|---|---|---|---|
| **Sui et al., "Table Meets LLM"** (WSDM 2024; arXiv 2305.13062v4, 2024-02-17) | GPT-3.5 (text-davinci-003); GPT-4 em subconjunto; benchmark SUC, 7 tarefas | Tabela 2 (acc): **Merged Cell Detection**: Markdown 78.00 > HTML 76.67 > XML 75.00 > JSON 73.33 > NL+Sep 71.33. HTML ganha em Table Partition (96.67), Column Retrieval (63.33 vs Markdown 35.33) e Size Detection (67.00 vs 40.67). Texto: HTML "outperforms NL+Sep with a 6.76% improvement"; melhor configuração "HTML with format explanations and role prompts… 65.43% overall accuracy" (a média aritmética da linha HTML da Tabela 3 dá 62.43 — discrepância não explicada no texto) | Única fonte com tarefa explícita de célula mesclada; modelos antigos |
| **LongTableBench** (Findings of EMNLP 2025, nov/2025; PDF extraído com PyMuPDF) | 52 LLMs; 5.950 QA; 7 formatos (MD, HTML, JSON, LaTeX, SQL, XML, CSV); até 128K tokens | "most models consistently achieve optimal results with Markdown and HTML formats (GPT-4o: 67.36% with Markdown vs. 58.67% with JSON), likely reflecting these formats' prevalence in pretraining corpora and their inherent structural clarity"; variância entre formatos cai com o tamanho do modelo (DeepSeek-V3 14.57% vs Phi-4-mini 36.35%) | Tabelas vêm de `pandas.DataFrame` (`to_markdown`/`to_html`): **planas, sem mescla** |
| **LTEM** (arXiv 2610.29188, 2026-10-21/24, preprint; autores propõem o formato) | GPT-5, Gemini 2.5 Pro, Llama-4-Maverick, Qwen3-235B, DeepSeek-R1; STB = 1.089 tabelas sintéticas **com spans e cabeçalhos hierárquicos** | Compreensão (nEM / tokens): LTEM 0.813/449, **HTML 0.812/612**, MultiMarkdown 0.810/436, **Markdown 0.810/437**, CSV 0.808/370, LaTeX 0.777/447. Geração (ANLS, HiTab): **HTML 0.913**, LaTeX 0.749, MultiMarkdown 0.734, LTEM 0.720, CSV 0.618, **Markdown 0.549**. "Markdown does not support F3 [spans] at all"; GFM "does not support colspan/rowspan"; desempenho cai de L2 para L3 e L4 (mais mescla/níveis). Spans em HTML "encode cell merging information, but LLMs must undergo additional steps to interpret this syntax" | Mais próxima do nosso caso; o Markdown avaliado é o **achatado** (sem duplicação explícita medida à parte) |
| **improvingagents.com, "Which table format do LLMs understand best?"** (2025-09-30) | GPT-4.1-nano só; 1.000 registros planos, 1.000 perguntas | Markdown-KV 60.7%, XML 56.0, INI 55.7, YAML 54.7, **HTML 53.6**, JSON 52.3, **Markdown-Table 51.9** (25.140 tokens, o 2º mais barato), NL 49.6, JSONL 45.0, CSV 44.3 | Dado plano, um modelo pequeno; replicações no HN (GPT-5 100%) são anedóticas |
| **Singha et al.** (arXiv 2310.10358, 2023-10-16; fora da janela, mas é o estudo canônico de "estrutura × formato") | GPT-3; 8 formatos | "HTML does not seem to provide the best performance"; DFLoader melhor (pass@1 79.79%); HTML melhor só em ColumnLookupTest (+6.38%), Markdown pior nessa tarefa (−18.4 pts vs HTML); "A substantial downside of HTML… is its verbosity: … up to half as many rows being included" | Tabelas planas |
| **"Not as Sweet by Another Name"** (ASE 2026; arXiv 2607.27648) | GPT-4o, Claude Haiku 4.5, Gemini 2.0 Flash, Qwen-Long; formatos TXT/MD/JSON/CSV | MD e TXT mais robustos; CSV pior (estabilidade 14%) | Não testa HTML nem mescla; tangencial |

**Lacuna [V, por ausência]**: não encontrei estudo revisado por pares (2024–2026) que compare, em tabelas com mescla, as três saídas em disputa — duplicar o conteúdo, deixar vazio, ou HTML com spans. O argumento do Ramo 5 contra duplicar ("o LLM entenderia como mais células distintas") segue sem medição direta; o apoio indireto é (a) os docs do Docling recomendarem `export_to_html()`/`export_to_dict()` "if your downstream workflow depends on accurate table structure (e.g. merged header cells)", (b) o PyMuPDF chamar a cópia de "effort to approximate", (c) o LTEM mostrar HTML ≈ Markdown em compreensão e muito superior em geração.

#### 5. Conclusões para a regra do Ramo 5 (pipe sem mescla, HTML com mescla, nunca duplicar)

1. **"Pipe sem mescla, HTML com mescla" é exatamente a regra do MinerU 4.x/docvortex** (`_is_complex_table` dispara em qualquer `rowspan`/`colspan`) e é o que LlamaParse, Mistral OCR 3 e Azure fazem no lado HTML (Azure e MinerU 2.x nem oferecem pipe). Divergência relevante: **Reducto** usa limiar (≤4 células mescladas ainda vira markdown achatado) e **Docling/Marker/PyMuPDF** nunca caem para HTML por padrão. Nossa regra binária fica no campo majoritário entre os extratores comerciais recentes; os extratores de código aberto mais antigos achatam.

2. **"Nunca duplicar": a prática está dividida em três, e a duplicação existe em duas ferramentas grandes** — Docling (`export_to_markdown`, deliberada, #857) e PyMuPDF `Table.to_markdown(fill_empty=True)` (padrão, herdado pelo caminho legado do pymupdf4llm). Nos dois casos a própria documentação qualifica a escolha como aproximação/perda ("effort to approximate", "unavoidable lossy flattening") e o Docling tem seus docs em contradição com o código. Quem **não** duplica deixa vazio (Marker, Reducto, LlamaParse "flatten", docvortex no caminho simples — que nunca chega a ter mescla) ou preserva em HTML. Nenhuma fonte defende a duplicação como representação fiel; ela aparece como compromisso para manter a pipe-table. Nossa escolha (HTML com os spans reais) é a única das três que não perde nem inventa estrutura; o custo medido pelo LTEM é tokens (612 vs 437 por tabela), não acurácia.

3. **Pipe-table exige uma linha de cabeçalho, e todo mundo elege a primeira linha quando não há sinal** — Docling (`_count_header_rows` devolve 1 sem flags), Marker (primeira linha não vazia), PyMuPDF (`TableHeader`), docvortex (linha com `<th>`, senão a primeira). Convergente com o Ramo 5, ponto 4. **Lacuna que a pesquisa expõe para o item 8**: quando a tabela tem *k* > 1 linhas de cabeçalho (o checklist G1 do manual tem **cinco**, e o item 6 as reconhece e descarta na continuação), a pipe-table só comporta uma; o Docling funde as *k* linhas por coluna com `" - "` (perda declarada); as outras ferramentas não tratam. O Ramo 5 não prevê o caso: ou as linhas 2..*k* viram linhas de corpo (texto intacto, estrutura de cabeçalho perdida de forma visível), ou a tabela cai para HTML por ter cabeçalho de várias linhas — decisão de desenho a tomar, e o `MAX_HEADER_ROWS = 5` do MinerU é coincidência curiosa com o caso real.

4. **Escapes e quebras dentro de célula**: `\|` (GFM Ex. 200, docvortex, nosso item 7) é o padrão; Docling usa `&#124;` (entidade, legível por renderizador, opaca para LLM) e Marker troca por espaço (perda). `<br>` literal na célula é unânime (Marker, PyMuPDF, docvortex, Azure via HTML, item 7). Célula vazia → string vazia em todas (Docling `col.text or ""`, Marker `""`, PyMuPDF `""`, docvortex `""`). docvortex escapa `<` → `&lt;` e `&` → `&amp;` na célula — reforça o achado do DAN-0006 sobre o `<` não escapado do texto nativo.

5. **Multipágina — convergências com o item 6 da Fase 3**: (a) par "última tabela de N × primeira de N+1" é literal no MinerU 2.x (L396–405) e implícito na Azure (páginas consecutivas) e no Marker; (b) **mesmo número de colunas** em todos (Azure `column_count`, MinerU total ciente de spans, Marker `|Δ|<2`); (c) "só cabeçalho/rodapé/número de página entre as tabelas" é a regra da Azure (a mesma família da nossa verificação 1); (d) **cabeçalho repetido por comparação exata, célula a célula incluindo colspan/rowspan, e descarte na fusão** é exatamente o que o MinerU faz — a única outra ferramenta que o faz; Marker não remove, Azure remove só a linha delimitadora (o texto repetido do cabeçalho vira linha de dados), Docling não funde. **Divergências**: MinerU compara **largura da bbox da tabela** (tolerância relativa 10%) onde nós comparamos larguras de coluna no piso de ruído — a nossa é mais estrita e dispensa constante; MinerU trata legenda terminada em "(continued)"/"(cont.)"/"续表" como **sinal positivo** e legenda sem marcador como bloqueio, enquanto para nós qualquer texto de corpo entre os trechos bloqueia (limitação já declarada no item 6: "legenda ou 'continua' sob o primeiro trecho impede a ligação") — candidato a refinamento futuro em pt-BR ("(continuação)", "(cont.)", "continua"), não para agora; MinerU exige que a tabela anterior não tenha footnote.

6. **Ordem "fundir, depois decidir pipe/HTML"**: no docvortex a fusão acontece no HTML (`content/table/content.py`) e a renderização decide a complexidade depois (`render/_internal/markdown/table.py`) — mesma ordem do Ramo 5, ponto 5 ("a escolha pipe-vs-HTML se aplica à tabela já combinada"). Marker e MinerU anexam os `<tr>` da continuação ao `<tbody>` da primeira; a Azure concatena linhas de pipe-table.

7. **Uma linha, sem linha em branco dentro do `<table>`**: a condição de fim do bloco HTML tipo 6 é a linha em branco; o teste mostrou `<p>` injetado dentro de `<td>` e estrutura quebrada quando o texto da célula fica solto após linha em branco. O item 7 já colapsa o espaço em branco da tabela preservada e a cerca com linhas em branco; o item 8 deve seguir a mesma forma ao gerar `<table>` a partir de `EstruturaTabela` (célula com `\n\n` de parágrafos do OCR colapsada ou com `<br>`), e precisa de linha em branco também **depois** da tabela, senão o parágrafo seguinte é engolido pelo bloco HTML.

8. **`<th>` vs `<td>`**: Azure, Docling (`column_header`/`row_header`/`row_section`), Marker (`is_header`) e Unstructured emitem `<th>`; nós não temos o sinal (Ramo 5, ponto 4) — divergência consciente, sem evidência de custo medido em LLM. Vale registrar que o Docling, ao fundir, repete o problema do #2976 (primeira linha da continuação marcada como cabeçalho) — mais um motivo para o nosso descarte exato do item 6.

## Relatório 3 — medição do corpus e protótipo

### Item 8 da Fase 3 (serialização de tabela) — medição do corpus e protótipo

**Como foi rodado (verificado):** `uv run python …/scratchpad/prototipo_item8_tabela.py` a partir de `C:\Users\sjacu\GitHub\PDF_Extractor`, pipeline sem modelo (`scripts/validar_continuidade_tabela.py::fase2_sem_ocr`: introspecção nativa → `fundir_nativo_e_visual(…, [])` → classificação + `reconstruir_tabela` → `reconciliar_pagina` com OCR vazio), depois `detectar_cabecalhos_rodapes` → `ordenar_pagina` por página → `detectar_continuidade_tabelas`. Versões: pymupdf 1.28.0, markdownify 1.2.3, beautifulsoup4 4.15.0. Nenhum arquivo do repositório foi alterado. O sintético já existia (`docs/Testes_PDF/sintetico_tabela_continuada.pdf`, 23 páginas).

**Arquivos no scratchpad** (`C:\Users\sjacu\AppData\Local\Temp\claude\c--Users-sjacu-GitHub-PDF-Extractor\e9fec9c9-b815-4192-819f-47c2e1e92e3b\scratchpad\`):
- `prototipo_item8_tabela.py` — medição + serializador protótipo + impressão dos casos; saída completa em `saida_item8.txt` (532 linhas)
- `inspecionar_item8.py` → `saida_inspecao_item8.txt` (geometria das tabelas, texto × célula, imagens)
- `inspecionar_item8_b.py` → `saida_inspecao_item8_b.txt` (fronteiras-fatia, blocos × `lines`, simulação por `line`)
- `inspecionar_item8_c.py` → `saida_inspecao_item8_c.txt` (origem de cada fronteira horizontal, escape nas células)

---

#### 1. Medições — manual (48 páginas; 0 blocos repetidos do item 3; 10 tabelas em 10 páginas)

`nó/nós` = posição da tabela na ordem de leitura do corpo / total de nós na página. Cobertura: toda posição da grade coberta por exatamente uma célula contando spans — **0 buracos e 0 sobreposições em todas as 33 tabelas do corpus**.

| pág (idx) | nó/nós | dim | posições | âncoras | mescladas | rowspan>1 | colspan>1 | ambos>1 | vazias | com conteúdo | >1 `<p>` | `\|` | `<br` | `<h` | `<b>` | órfãos |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 37 (36) | 18/24 | 5x3 | 15 | 15 | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 38 (37) | 8/16 | 40x3 | 120 | 41 | 38 | 1 | 38 | 1 | 20 | 21 | 0 | 0 | 0 | 0 | 0 | 0 |
| 40 (39) | 8/16 | 21x7 | 147 | 81 | 11 | 0 | 11 | 0 | 73 | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| 41 (40) | 16/19 | 10x2 | 20 | 18 | 2 | 0 | 2 | 0 | 14 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| 42 (41) | 8/15 | 14x5 | 70 | 42 | 9 | 0 | 9 | 0 | 32 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| 43 (42) | 11/18 | 31x4 | 124 | 105 | 10 | 6 | 4 | 0 | 84 | 21 | 0 | 0 | 0 | 0 | 0 | 0 |
| 44 (43) | 5/20 | 32x4 | 128 | 103 | 15 | 11 | 4 | 0 | 88 | 15 | 0 | 0 | 0 | 0 | 0 | 0 |
| 45 (44) | 8/15 | 15x7 | 105 | 53 | 16 | 0 | 16 | 0 | 38 | 15 | 0 | 0 | 0 | 0 | 0 | 0 |
| 46 (45) | 10/21 | 20x4 | 80 | 55 | 9 | 1 | 8 | 0 | 50 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |
| 47 (46) | 14/40 | 14x13 | 182 | 147 | 13 | 11 | 2 | 0 | 145 | 2 | 0 | 0 | 0 | 0 | 0 | 1 |

Totais: 991 posições, 660 âncoras, 123 mescladas, 559 vazias, **101 com conteúdo**, 0 com string vazia, 0 com mais de um `<p>`, 0 com `|`/`<br`/`<h`/`<b>`. Único órfão: p.47, `(728.5, 195.8, 744.7, 427.7)` (bbox Fase 1 `(9.6,195.6,744.7,427.9)` vs envoltória `(9.8,195.8,728.5,427.7)` — o `'D'` de "Dezembro", caso já conhecido). Linhas sem célula-âncora (só cobertas por `rowspan` vindo de cima): p.38 linha 18, p.43 linha 7, p.44 linha 21.

Os zeros em `<h`/`<b>` são estruturais, não só do pipeline sem modelo: célula só recebe texto nativo (DAN-0006), a introspecção ignora fonte, e "nativo consumido por célula não é rotulado" (CLAUDE.md, item 5 da Fase 2). `>1 <p>` é possível pelo código (`reconciliacao.py:360` concatena um `<p>` por texto nativo da célula) mas não ocorre no corpus.

#### 2. Medições — sintético (23 páginas; 1 bloco repetido do item 3: "Página 18"/"Página 19"; 23 tabelas)

| pág (idx) | nó/nós | dim | âncoras | mescladas (todas colspan) | vazias | com conteúdo |
|---|---|---|---|---|---|---|
| 1 (0) | 1/2 | 36x3 | 106 | 1 | 70 | 36 |
| 2 (1) | 0/2 | 10x3 | 28 | 1 | 18 | 10 |
| 3 (2) | 1/2 | 36x3 | 108 | 0 | 72 | 36 |
| 4 (3) | 0/1 | 5x3 | 15 | 0 | 10 | 5 |
| 5 (4) | 1/2 | 36x3 | 108 | 0 | 72 | 36 |
| 6 (5) | 0/1 | 39x3 | 117 | 0 | 78 | 39 |
| 7 (6) | 0/1 | 8x3 | 24 | 0 | 16 | 8 |
| 8 (7) | 1/2 | 36x3 | 108 | 0 | 72 | 36 |
| 9 (8) | 1/2 | 9x3 | 27 | 0 | 18 | 9 |
| 10–13 (9–12) | — | 8x3 ×4 | 22 cada | 1 cada | 14 cada | 8 cada |
| 14 (13) | 1/2 | 36x3 | 106 | 1 | 70 | 36 |
| 15 (14) | 0/1 | 8x3 | 22 | 1 | 14 | 8 |
| 16 (15) | 1/2 | 36x3 | 108 | 0 | 72 | 36 |
| 17 (16) | 0/1 | 6x3 | 18 | 0 | 12 | 6 |
| 18 (17) | 1/2 | 36x3 | 108 | 0 | 72 | 36 |
| 19 (18) | 1/2 | 6x3 | 18 | 0 | 12 | 6 |
| 20 (19) | 2/5 | 15x3 | 45 | 0 | 30 | 15 |
| 21 (20) | 0/3 | 7x3 | 21 | 0 | 14 | 7 |
| 22 (21) | 1/2 | 36x3 | 106 | 1 | 104 | 2 |
| 23 (22) | 0/1 | 6x3 | 16 | 1 | 14 | 2 |

Totais: 1317 posições, 1297 âncoras, 10 mescladas (todas `colspan=3`, o título), 896 vazias, 401 com conteúdo; 0 em todas as colunas de `<p>`/`|`/`<br`/`<h`/`<b>`/órfãos/buracos/sobreposições. Repare em "vazias = 2× com conteúdo" em toda tabela de dados: cada linha de 3 células tem **uma** célula com conteúdo (ver surpresa 1).

#### 3. Ligações do item 6 (sem blocos repetidos devolvidos)

- **Manual:** `p.43→p.44 (índices 42,43): 31x4 + 32x4, linhas_cabecalho_repetidas=5`. Com os blocos do item 3 devolvidos: mesmo resultado (não há bloco).
- **Sintético:** (0,1)=2; (2,3)=0; (4,5)=1; (5,6)=1; (11,12)=2 [limitação conhecida, caso 6]; (13,14)=2; (17,18)=1; (19,20)=1; (21,22)=2. Com os blocos devolvidos, (17,18) deixa de ligar (rodapé "Página 18" sem rótulo `PageFooter`) — já documentado no item 6.

#### 4. Pipe × HTML

| | tabelas isoladas | tabelas finais (cadeias combinadas) |
|---|---|---|
| manual | 1 pipe / 9 HTML | 1 pipe / 8 HTML (9 finais) |
| sintético | 13 pipe / 10 HTML | 8 pipe / 6 HTML (14 finais) |

Em todas as 10 cadeias do corpus os trechos concordam na mescla (ambos com título mesclado ou ambos sem), então a regra "pipe/HTML decidida pela tabela combinada" não é exercitada pelo corpus — o caso em que importaria (anterior com título mesclado, continuação sem cabeçalho repetido) não existe aqui (suposição sobre a regra, não medida).

#### 5. Larguras (caracteres por linha)

- Pipe: manual p.37 — 6 linhas, 10–19 chars (tabela vazia); sintético — 19–40 chars por linha, média 37–39 (ex.: p.5→6→7: 82 linhas, total 3222 chars).
- HTML: manual p.40 — 23 linhas, 7–259 chars (média 59); p.43→44 — 60 linhas, 7–269 (média 94, total 5626); p.47 — 16 linhas, 7–258 (a linha de cabeçalho com 11 `<td rowspan="2">`); p.45 — 17 linhas, média 113. Sintético HTML — 7–73 chars.

#### 6. Markdown real impresso (linhas > 200 chars truncadas, indicado)

**Manual p.40 (Anexo D, 21x7 → HTML; 1 linha truncada)**
```
<table>
<tr><td colspan="7"><p>Mapa consolidado de ocorrências da execução do contrato</p></td></tr>
<tr><td colspan="7"><p>Contrato n°:</p></td></tr>
<tr><td colspan="7"><p>Processo de contratação:</p></td></tr>
<tr><td><p>Data da ocorrência</p></td><td><p>Natureza (Técnica ou Administrativa)</p></td><td><p>Descrição da ocorrência</p></td><td><p>Providências adotadas pelo órgão/entidade</p></td><td><p>Providê …[TRUNCADO: 259 caracteres — segue "…pela empresa</p></td><td></td><td></td></tr>"]
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>   ← ×9 (linhas 4–12)
<tr><td colspan="7"></td></tr>                                              ← ×9 (linhas 12–20, instruções de preenchimento: todas vazias)
</table>
```
Depois da tabela, na ordem de leitura, saem soltos: "Ocorrência saneada? (S/N) Observação" (os dois últimos rótulos do cabeçalho, colunas 5–6) e os dois blocos "Instruções de preenchimento: 1. … 4." e "5. … 7." — ver surpresa 1.

**Manual p.47 (calendário paisagem, 14x13 → HTML; 1 linha truncada)**
```
<table>
<tr><td colspan="13"><p>CRONOGRAMA DE FISCALIZAÇÃO CONTRATO XXXX/20XXX</p></td></tr>
<tr><td colspan="13"><p>Processo:</p></td></tr>
<tr><td></td><td></td><td rowspan="2"></td><td rowspan="2"></td>… ×11 …</tr>   ← 258 chars, truncada
<tr><td></td><td></td></tr>
<tr><td></td>×13</tr>   ← ×10 (linhas 4–13)
</table>
```
Só 2 das 147 células têm conteúdo. O cabeçalho "Responsável Tarefas Janeiro … Novembro D" e as 10 linhas "(Nome do responsável) N.(descrever tarefas)" saem soltos depois da tabela (surpresa 1), intercalados com 5 nós de imagem (surpresa 4).

**Manual p.43→44 combinada (31x4 + 32x4 → 58 linhas, HTML; 5 linhas truncadas)** — começo e trecho da junção:
```
<table>
<tr><td colspan="4"><p>CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL</p></td></tr>
<tr><td colspan="4"><p>Processo de contratação:</p></td></tr>
<tr><td colspan="4"><p>Favorecido:</p></td></tr>
<tr><td colspan="4"><p>Mês de competência:</p></td></tr>
<tr><td></td><td><p>Item Procedimento de verificação Sim/Não/NA Observação</p></td><td></td><td></td></tr>
<tr><td rowspan="3"></td><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td></tr>
<tr></tr>
<tr><td></td><td><p>1.1 A contratada iniciou os serviços em até 15 dias da assinatura do contrato, conforme item 6.1 do TR?</p></td><td></td><td></td></tr>
<tr><td><p>1.2</p></td><td><p>A contratada apresentou à fiscalização do contrato, em até 15 dias do início do contrato, todos os documentos e comprovantes descritos no item 1 do Anexo V do TR? (quadro …[TRUNCADO: 245]
…
<tr><td></td><td><p>3.3 Os uniformes estão no padrão definido para o posto, conforme definições do TR? (Recepção - item 8.6 do TR)</p></td><td></td><td></td></tr>   ← última linha da p.43
<tr><td rowspan="3"></td><td></td><td></td><td></td></tr>                 ← primeira linha mantida da p.44 (linha 5 dela)
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td><p>3.4 Os uniformes estão limpos e em bom estado, conforme item 10.1.1.4 do TR?</p></td><td></td><td></td></tr>
…
<tr><td rowspan="2"></td><td></td><td rowspan="2"></td><td rowspan="2"></td></tr>
<tr><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
</table>
```
As 5 linhas descartadas do começo da p.44, serializadas à parte (HTML, pelo título mesclado): exatamente título `colspan=4`, "Processo de contratação:", "Favorecido:", "Mês de competência:" e a linha fundida "Item Procedimento de verificação Sim/Não/NA Observação" na célula (4,1) — iguais às 5 primeiras da p.43. O `assert` do protótipo confirmou que nenhuma célula mesclada atravessa o corte.

**Sintético caso 1 (p.1→2, 36x3 + 10x3 → 44 linhas, HTML)**
```
<table>
<tr><td colspan="3"><p>Tabela 1 - Ocorrências do contrato</p></td></tr>
<tr><td></td><td><p>Item Descrição Valor</p></td><td></td></tr>
<tr><td></td><td><p>1 Descrição do item 1 10,00</p></td><td></td></tr>
… (até o item 42, uma linha por item, sempre na célula do meio)
</table>
```
Descartadas da p.2: as 2 linhas (título + "Item Descrição Valor").

**Sintético caso 3 (p.5→6→7, 36x3 + 39x3 + 8x3 → 81 linhas, pipe, 82 linhas de 19–40 chars)**
```
|  | Item Descrição Valor |  |
| --- | --- | --- |
|  | 1 Descrição do item 1 10,00 |  |
|  | 2 Descrição do item 2 20,00 |  |
…
|  | 80 Descrição do item 80 800,00 |  |
```
Descartada 1 linha em cada continuação (`|  | Item Descrição Valor |  |`). A cadeia de três páginas concatena sem emenda visível.

**Sintético caso 11 (p.22→23, formulário em branco, 36x3 + 6x3 → 40 linhas, HTML)**
```
<table>
<tr><td colspan="3"><p>Tabela 1 - Ocorrências do contrato</p></td></tr>
<tr><td></td><td><p>Item Descrição Valor</p></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>   ← ×38
</table>
```

#### 7. Surpresas (todas medidas)

**1. A fusão de linha pelo PyMuPDF atinge quase toda linha de dados, não só a linha de rótulos — e a divisão por célula já está disponível no próprio bloco, sem heurística nova.**
- Manual: das 101 células com conteúdo, **44 receberam texto nativo cuja bbox extrapola a célula horizontalmente** (atravessa 2–7 colunas; ex.: p.43 célula (8,1) x=128.4–401.3 recebeu bloco x=109.0–470.6 "1.1 A contratada iniciou…", que atravessa 4 colunas — o "1.1" devia estar na coluna 0); **44 textos nativos ficaram soltos dentro da envoltória** de uma tabela (p.47: cabeçalho e as 10 linhas, atravessando as 13 colunas; p.46: título, 3 rótulos e a linha de rótulos; p.40: 2 últimos rótulos do cabeçalho e as instruções). Sintético: **391 das 401** células com conteúdo receberam a linha inteira (3 colunas); 0 soltos.
- Mecanismo: `get_text("dict")` devolve a linha como **um bloco com uma `line` por célula**, cada uma com a própria bbox — p.5 do sintético: bloco (43.0–414.0) com lines "Item" (43.0–60.5), "Descrição" (93.0–133.0), "Valor" (393.0–414.0); p.47: bloco de 14 lines, 2 com texto e **12 só de espaço** (uma por célula vazia dos meses), que inflam a bbox até x=740.6 — por isso a linha não atinge 60% em célula alguma (`reconciliacao.py:107`, `COBERTURA_MINIMA_CELULA`) e fica solta. `introspeccao_nativa.py:47` junta as lines com espaço e perde a geometria de cada uma.
- Simulação por `line` (centro da line dentro da célula): manual 318 de 320 lines com texto caem em exatamente uma célula (327 lines só de espaço descartáveis); sintético 1183 de 1183. Isso é insumo direto para a reabertura do item 5 da Fase 2 já decidida (DAN-0006, "repartir pelas células"), não para o item 8 — mas determina como qualquer saída do item 8 vai parecer até lá: a pipe-table do caso 3 sai `|  | Item Descrição Valor |  |` em vez de `| Item | Descrição | Valor |`.

**2. Fronteiras horizontais fantasmas vindas do centro de retângulos de sombreado — 30 das 212 fronteiras horizontais das tabelas do manual; 0 no sintético.** `_orientacao` (`tabela.py:60`, `RAZAO_MINIMA_RETA=4.0`) classifica como traço 'h' qualquer retângulo com largura ≥ 4× altura, e `_calcular_grade` (`tabela.py:120`) toma o centro y de cada 'h' como fronteira. Os retângulos preenchidos (`type='f'`, cinza 0.847 ou branco 1.0) de fundo de célula, 8,4–16,8 pt de altura, viram fronteiras: p.43 fronteira 179.64 = centro de `(131.76,174.24,398.16,185.04)` (h=10.8); p.46 fronteira 105.48 = centro de `(83.28,100.08,541.68,110.88)`; p.38 80.28 e 94.68 idem. Por tabela: p.38 12/41, p.43 4/32, p.44 8/33, p.46 5/21, **p.47 1/15 — a fronteira y=239.04 que o item 3 da Fase 2 atribuiu a "provável caixa/moldura decorativa" é o centro de retângulos preenchidos de 16,8 e 8,4 pt sob os cabeçalhos** (`[16.8, 8.4, 16.8, 8.4, 8.4, …]`). Consequências visíveis no Markdown: linhas-fatia de 2–9 pt (p.46: 10 de 20 linhas têm < 10 pt; p.38: 22 de 39; p.44: 13 de 31), `<tr></tr>` vazios (3 no manual), `rowspan=2/3` espúrios na coluna onde o sombreado é estreito demais para ser 'h' (p.43 linha 5: `<td rowspan="3">` na coluna 0 e `rowspan="2"` nas outras), e **títulos que não atingem 60% em nenhuma das metades e saem soltos** — p.46 tem as 8 primeiras linhas (`colspan=4`) vazias com o título e os 3 rótulos soltos; p.38 idem para "LEVANTAMENTO E CONSOLIDAÇÃO DAS INFORMAÇÕES" e "Informações do Contrato"; p.43/44 "1 Início dos serviços" e as linhas de seção. É problema do parser (item 3 da Fase 2), não do item 8, mas 9 das 10 tabelas do manual saem em HTML em parte por essas mesclas.

**3. A única pipe-table do manual (p.37, 5x3) é inteiramente vazia**: `|  |  |  |` ×5 com `| --- | --- | --- |`, seguida de 5 parágrafos soltos ("Função Nome Matrícula", "Gestor do Contrato", "Fiscal Técnico", "Fiscal Administrativo", "Fiscal Setorial") — cada um é um bloco com 3 lines (uma com texto, duas só de espaço) cuja bbox atravessa as 3 colunas. Não verifiquei por renderização se GFM aceita linha de cabeçalho toda vazia; pela especificação, célula vazia é permitida e só a contagem de células da linha delimitadora importa (suposição).

**4. Nós de imagem dentro da envoltória das tabelas.** Em p.38/40/42/43/44/45/46, faixas de imagem de página inteira `(25.9, y, 591.4, y+13)` — `get_image_info()` mostra o banner de topo fatiado em 10 imagens de 2356×54 px, de y=1.2 a 141.8, com lacuna 104.9–117.8 — sobrepõem as 4 primeiras linhas das tabelas (que começam em y≈74–98) e saem como nós separados depois da tabela na ordem de leitura. Em p.47, 5 faixas `(120.0, 290–415, 685.4)` no meio da tabela. No pipeline sem modelo elas não são consolidadas (a consolidação vive em `descrever_pagina`, item 6 da Fase 2, `TOLERANCIA_CONSOLIDACAO_IMAGENS=2.0`, não executada aqui); em produção, pela leitura do código, as faixas que se tocam virariam um objeto só (1.2–104.9 e 117.8–141.8, pela lacuna) descrito pelo VLM e ordenado antes da tabela — **suposição**, não medida. Relevante para o item 9, não para o 8.

**5. Nada do caminho de escape disparou no corpus:** 0 de 101 (manual) e 0 de 401 (sintético) células mudam ao passar por `html_para_markdown` + `|`→`\|` + `\n`→`<br>`; nenhuma célula tem `|`, `$`, `<`, `*`, `_`, `<br`, mais de um `<p>`, heading ou negrito. Todo conteúdo de célula no corpus é exatamente `<p>texto</p>` uma vez. As regras do Ramo 5 para `<br>` e `\|` ficam sem evidência real — só sintética.

**6. Decisões do protótipo que viram perguntas de desenho:** (a) `<td><p>…</p></td>` — mantive o `<p>` "como veio" (o item 7 preserva o `<table>` do OCR também como veio, `serializacao.py:346`), mas o `<p>` dentro de `<td>` é ruído para o LLM e não existe no HTML do Surya; (b) linha sem âncora sai como `<tr></tr>` (necessário para a aritmética de `rowspan` fechar; HTML aceita); (c) `\n+` → um só `<br>` (dois `<p>` numa célula virariam `a<br>b`, não `a<br><br>b`) — sem caso real para decidir; (d) as linhas descartadas da continuação, se serializadas à parte para auditoria, saem no formato da própria sub-tabela (HTML se o título mesclado está entre elas).

**7. A ligação p.43→44 depende de a fusão da linha de rótulos ser idêntica nas duas páginas** — "Item Procedimento de verificação Sim/Não/NA Observação" cai na célula (4,1) em ambas e a comparação exata (`continuidade_tabela.py:381`) casa; depois da repartição por célula na Fase 2, as duas páginas repartem igual e a comparação célula a célula continua casando (suposição coerente com o desenho do item 6, não medida).

#### 8. O que não foi verificado
- Renderização GFM/GitHub de qualquer saída (sem navegador); validade só por especificação.
- Comportamento em produção (OCR/VLM reais): rótulos, consolidação de imagens e `<hN>` fora de célula — a máquina canônica segue fora de alcance; tudo aqui é pipeline sem modelo.
- Tempo: não cronometrado neste protótipo (o item 6 mediu 6,6 s para o manual inteiro no mesmo pipeline).

## Relatório 4 — crítica adversarial do desenho

#### Crítica adversarial do desenho do item 8 da Fase 3 (serialização de tabela) — antes de escrever código

**Fontes lidas (verificado):** CLAUDE.md (Ramo 5; Ramo 3 + "Revisto no item 6"; Anatomia > "Detalhe da etapa 6"; itens 6/7); `src/pdf_extractor/fase3/serializacao.py` (item 7), `fase3/continuidade_tabela.py`, `fase3/modelos.py`, `pdf_extractor/modelos.py`, `fase2/tabela.py`, `fase2/reconciliacao.py`, `fase2/orquestrador.py`, `fase3/ordem_leitura.py`, `fase3/cabecalho_rodape.py`; `markdownify` 1.2.3 (`.venv/Lib/site-packages/markdownify/__init__.py`); `docs/validacao/fase3-item6-*.md` e `fase3-item7-*.md`; DAN-0006.
**Execuções reais (2026-10-30):** (1) sondas de `html_para_markdown` com HTML de célula/tabela (`scratchpad/sondas_item8.py`); (2) dump das tabelas reais do manual (p.40, 43, 44, 47) pelo pipeline sem modelo de `scripts/validar_continuidade_tabela.py` (`scratchpad/dump_tabelas_manual.py`, `dump_linhas_43_44_47.py`); (3) renderização GFM real com `cmarkgfm` em ambiente efêmero (`uv run --no-project --with cmarkgfm`, versão do pacote não anotada; `scratchpad/render_gfm.py`). **Spec consultada em 2026-10-30:** GFM https://github.github.com/gfm/ §4.10 (Exemplos 198–205) e CommonMark 0.31.2 https://spec.commonmark.org/0.31.2/ §4.6 e §5.2.

Fato que enquadra tudo (verificado no dump): **as três tabelas reais do manual caem em modo HTML** — p.40 21×7 com 11 mescladas, p.43/44 31×4/32×4 com 10/15 mescladas, p.47 14×13 com `rowspan=2` no cabeçalho. O modo pipe-table só é exercitado pelos sintéticos sem título mesclado (casos 2, 3, 4, 8, 9, 10). O caminho HTML é o principal, não o secundário.

---

##### Lista ordenada por gravidade

**1. `html_para_markdown()` aplicado ao `conteudo` de uma célula isolada quebra a pipe-table — `|`, `<br>` e dois `<p>` saem como estrutura de bloco.** (b) default: a célula nunca passa pela função "solta"; passa dentro de contexto `td`.
- Entrada: célula `(0,1)` com `<p>a | b</p>`; célula `(1,0)` com `<p>a<br/>b</p>`; célula `(1,1)` com `<p>a</p><p>b</p>` (duas caixas nativas na mesma célula — `reconciliacao.py:360` concatena com `"".join`).
- Medido: `html_para_markdown("<p>a | b</p>")` → `'a | b'`; `"<p>a<br/>b</p>"` → `'a\\\nb'`; `"<p>a</p><p>b</p>"` → `'a\n\nb'`. Dentro de `<td>` (via `<table>` completa) sai `'| a \\| b |'`, `'| a<br>b |'` e `'| a  b |'`. Causa: `_Conversor.escape` só escapa `|` quando `"td" in parent_tags` (`serializacao.py:301-302`) e `convert_br` só emite `<br>` literal nesse caso (`:278-279`); `_inline` só é adicionado por `process_tag` para `td/th/hN` (`markdownify/__init__.py:275-280`).
- Saída desejada: `| a \| b |`, `| a<br>b |`, `| a<br>b |` (ver item 7 desta lista para os dois `<p>`).
- Consequência da falha: `\n` dentro da linha parte a tabela; linha em branco encerra a tabela (GFM §4.10, "The table is broken at the first empty line, or beginning of another block-level structure", Exemplo 201); `|` solto abre coluna. Recomendação de desenho (reversível): o item 8 **constrói o HTML `<table>` a partir de `EstruturaTabela`** (uma `<tr>` por linha, `<td rowspan="N" colspan="M">` só quando >1, conteúdo da célula dentro) e chama `html_para_markdown(html)`. Isso reaproveita de graça a decisão pipe/HTML (`_tem_celula_mesclada`, `:324-336`), os escapes de célula, `<br>` literal, colapso de espaço (`:364`) e põe os dois caminhos de tabela (HTML do OCR, reabertura do DAN-0006, e grade nossa) sob **uma única** regra do Ramo 5. Verificado que esse caminho já trata: `<p>` simples dentro de `td` (sai só o texto), `\n` do texto nativo → espaço, `R$ 1*2_3` → `R\$ 1\*2\_3`, célula vazia → `|  |`, tabela de 1 linha, tabela de 1 coluna com pipes.

**2. Linha em branco obrigatória DEPOIS da tabela, nos dois modos — senão o parágrafo seguinte vira linha da tabela ou texto cru.** (b) default: o bloco da tabela é devolvido sem `\n` nas pontas e o montador do documento (item 11) junta blocos com `\n\n`, como `html_para_markdown` já faz (`convert_table` em `markdownify:726-727` devolve `\n\n…\n\n`, depois `.strip()` em `serializacao.py:387`).
- Medido com cmarkgfm: `'| a | b |\n| --- | --- |\n| 1 | 2 |\ntexto depois'` → `"texto depois"` renderizado como **linha da tabela** (`<td>texto depois</td><td></td>`). `'<table>…</table>\n*depois* em markdown'` → o `*depois*` fica dentro do bloco HTML, sem ênfase (CommonMark §4.6, condição 6 termina só em linha em branco). Tabela indentada com 4 espaços → `<pre><code>` (pipe e HTML); início de bloco HTML aceita até 3 espaços (§4.6). Antes da tabela: cmarkgfm reconhece a tabela logo após uma linha de parágrafo (`'texto antes\n| a | b |…'` → `<p>` + `<table>`), mas **isso não está no texto da spec** (verificado: §4.10 não trata o caso) — suposição de implementação; linha em branco antes também, por segurança.
- Saída desejada: `…\n\n<tabela>\n\n…`, sempre na coluna 0.

**3. Modo HTML: linha da grade sem nenhuma célula ancorada precisa de `<tr></tr>` vazio — caso real do manual.** (b) default: emitir `<tr></tr>`.
- Entrada real (dump p.43): linha 5 `c0 rowspan=3` + `c1..c3`; linha 6 `c1,c2,c3 rowspan=2`; **linha 7 sem célula ancorada** (`_linhas(e)[7] == ()`). Mesmo na p.44, linha 21 (e, na tabela combinada, linha 31+21−5 = 47).
- Saída desejada: `<tr><td rowspan="3"></td><td></td><td></td><td></td></tr><tr><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td></tr><tr></tr><tr>…`. Se a linha for pulada, todos os `rowspan` seguintes deslocam uma linha para cima — corrupção silenciosa da estrutura (a tabela continua parecendo válida). Em pipe-table isso não ocorre (sem rowspan não há linha sem célula; cobertura total garantida pelo parser, `tabela.py:280-319`, matriz `ocupado`).

**4. `<` não escapado no texto nativo (DAN-0006) perde texto dentro da tabela nos dois modos — e no modo HTML corrompe atributos.** (c) já decidido: conserto na reabertura do item 5 da Fase 2, antes do item 11. Evidência nova para o DAN-0006:
- Entrada: célula `<p>Se a<b então c</p>` (como `_normalizar_para_html` produz hoje, `reconciliacao.py:150-160`).
- Medido: pipe → `| Se a | x |` (texto após `<b` sumiu); HTML (tabela com `colspan`) → `<td colspan="2"><p>Se a<b c<="" então="" p=""></b></p></td>` — "então c" vira **nome de atributo**. `a & b > c` e `Valor <5` sobrevivem (`\<5`). Saída desejada: `Se a\<b então c`. Até o conserto, qualquer célula com `<letra` é perda silenciosa; o item 8 não deve tentar escapar nada (não sabe qual `<` é tag).

**5. Nota de página 100% OCR em página cujo texto é só uma tabela com células nativas afirma proveniência errada.** (a) exige decisão.
- Entrada: página com um objeto de tabela (células nativas: "Item", "Descrição", …) e um único texto de OCR (cabeçalho-imagem transcrito, como na p.4–5 do manual). `contexto_da_pagina` (`serializacao.py:432-445`) exclui tabela da conta por decisão explícita da docstring → `toda_ocr=True` → `*(Página N: todo o texto desta página foi extraído via OCR)*` (`:452`).
- Saída desejada (recomendo): tabela com ao menos uma célula com texto conta como texto **nativo** no teste binário (as células só podem ser nativas — item 14 abaixo), logo a página é mista e o cabeçalho de OCR leva marca por bloco. Alternativa menor: reescrever a nota ("todo o texto corrido…"). No corpus medido não dispara (p.40, 43, 44 têm texto nativo solto fora da tabela), mas o padrão "página só com tabela + logotipo com texto" é comum. Não contradiz o Ramo 8 ("tabela não leva marca"): marca é uma coisa, contar para o teste da página é outra.

**6. Onde emitir a tabela combinada e o que fazer com os objetos entre os trechos.** (a) exige decisão, com default proposto: emitir no lugar do `anterior` (cabeça da cadeia); `continuacao` não emite nada; o que a verificação 1 deixou entre os trechos (imagem/VLM, `PageHeader`/`PageFooter` não agrupados, texto solto dentro da bbox, nota de página de N+1) sai na própria posição, isto é, **depois** da tabela combinada.
- Entrada real (dump p.43/44, ordem de leitura): p.43 `[11] TABELA`, `[14] "1 Início dos serviços"`, `[15] "1.7 …"`, `[16] "2.1 …"`, `[17] "2.9 …"` (textos que atravessam c0–c3, soltos, após a tabela — `continuidade_tabela.py:65-67` explica por quê); p.44 `[5] TABELA (continuação)`, `[12] "1 Início…"`, `[13] "3.5…"`, `[14] "4.7…"`, …
- Saída com o default: tabela combinada (1.1–1.6, 3.4, 4.1–4.6, 5.1 nas células) → `1 Início dos serviços`, `1.7…`, `2.1…`, `2.9…` → `1 Início dos serviços`, `3.5…`, `4.7…`… Visível e embaralhado, sem perda. Emitir no lugar da continuação não melhora (os soltos de N+1 continuam depois). A raiz é a reabertura do DAN-0006 (repartir blocos pelas células); item 8 não deve tentar reposicionar texto.

**7. Célula com mais de um `<p>`: a biblioteca achata em `a  b` (dois espaços), perdendo a fronteira de parágrafo.** (b) default: no modo pipe, juntar parágrafos com `<br>` (Ramo 5: "quebra de linha dentro de célula vira `<br>` literal"); no modo HTML, manter os `<p>` como a Fase 2 gravou.
- Entrada: célula `<p>Processo de</p><p>contratação:</p>`. Medido: pipe via biblioteca → `| Processo de  contratação: |`; HTML → `<td><p>a</p><p>b</p></td>` preservado. Saída desejada pipe: `| Processo de<br>contratação: |`. No manual medido nenhuma célula tem >1 `<p>` (dump: `células com >1 <p>: []` nas p.40/43/44), então é caso possível (`reconciliacao.py:360`) sem ocorrência no corpus. Questão lateral (b): no modo HTML, desembrulhar o `<p>` único (`<td>Item</td>` em vez de `<td><p>Item</p></td>`) — ruído para o LLM, zero risco; recomendo desembrulhar só quando a célula tem exatamente um `<p>`.

**8. Cabeçalho repetido reconhecido só em parte: a combinada carrega linhas de cabeçalho vazias e o título de grupo solto sai duas vezes.** (c) comportamento do item 6, a registrar como limitação; item 8 não corrige.
- Entrada real: p.43→44 liga com 5 linhas, mas a faixa "1 Início dos serviços" (linhas 5–7 nas duas páginas) é parte do cabeçalho que o Word repete — a p.44 tem uma linha horizontal a mais em y=141.8 (linhas 6 e 7 separadas) onde a p.43 tem `rowspan=2` (y 179.6–187.7), então `_linhas` difere na linha 6 e a corrida para em 5 (`continuidade_tabela.py:387-396`). O texto "1 Início dos serviços" é solto nas duas páginas (x 112.8–470.6 atravessa c0–c3; nenhuma célula contém 60%).
- Saída com o desenho: 3 linhas vazias a mais na combinada (linhas 31–33) e "1 Início dos serviços" duas vezes como parágrafo. Visível, sem perda; evidência de que a grade reconstruída não é idêntica entre páginas visualmente iguais (segmento vetorial a mais).

**9. Invariantes que o detector garante mas o modelo não — comportamento para `ContinuidadeTabela` construída à mão.** (b) default por caso:
- *Corte dentro de célula mesclada:* o detector recua até a âncora (`continuidade_tabela.py:398-407`), mas `ContinuidadeTabela.__post_init__` só checa `0 <= n <= n_linhas` (`fase3/modelos.py:127-132`). Entrada: continuação com `c0 linha=1 rowspan=3`, `linhas_cabecalho_repetidas=2`. Default: **recusar com `ValueError`** (mesmo padrão de `serializar_texto`, `serializacao.py:465-472`) — ou, melhor, levar a checagem para `__post_init__` do item 1 (uma linha; é o lugar natural dos invariantes da ligação).
- *`linhas_cabecalho_repetidas == n_linhas`:* confirmado **impossível pelo detector**: se `corrida == n_linhas` e a última linha tem conteúdo → `None` (cópia, `:395-396`); senão `repetidas = ultima_com_conteudo + 1 ≤ n_linhas − 1`; se `corrida < n_linhas`, `repetidas ≤ corrida`. Permitido pelo modelo (`:127`). Default: anexar zero linhas, sem erro (nada se perde — todas as linhas eram cabeçalho).
- *Posições da grade sem célula (buraco) ou sobrepostas:* `EstruturaTabela.__post_init__` não checa cobertura nem sobreposição (`modelos.py:268-284`); o parser garante ambas (`tabela.py:280-319`). Default: buraco → célula vazia (pipe) / `<td></td>` (HTML); sobreposição → `ValueError`.
- *`n_colunas == 0` ou `n_linhas == 0`:* `reconstruir_tabela` devolve `None` em vez disso (`tabela.py:275-278`), mas o modelo aceita (`:269`). Pipe-table com zero colunas não existe. Default: `ValueError` (estado que nenhum produtor emite), alternativa "não emite nada" — a decidir.
- *Objeto com `estrutura_tabela` e `conteudo`:* estrutura vence, `conteudo` ignorado (Anatomia: "VETOR_GRAFICO com estrutura_tabela → tabela").
- *Objeto com `estrutura_tabela` e `falhas` dentro de uma ligação:* Anatomia diz "falhas não vazio → Ramo 7, encerra"; `_tabelas` do item 6 não filtra falhas (`continuidade_tabela.py:270-271`). Não produzível pelo pipeline (orquestrador só marca OCR/VLM, `orquestrador.py:48-56`). Default: marcador de falha no lugar; a ligação é ignorada e a continuação sai como tabela própria **sem** descartar o cabeçalho.

**10. Achado de Fase 2: `estrutura_tabela=None` sem falha registrada — comentário da reconciliação não corresponde ao orquestrador.** (b) nota para a Fase 2, não bloqueia o item 8.
- `reconciliacao.py:451-458` diz "falha já registrada pelo orquestrador"; `orquestrador.py:64-79` só atribui `reconstruir_tabela(...)` (possivelmente `None`) e a única `FalhaRegistrada` do módulo é `SERVIDOR_INDISPONIVEL` (grep). Alcançabilidade: **não** — `forma_grade` (`tabela.py:125-139`) exige ≥3 fronteiras por direção com o mesmo `_calcular_grade`, logo `reconstruir_tabela` dá `n_linhas ≥ 2, n_colunas ≥ 2`. Se algum dia alcançado, o objeto fica com `proveniencia=PARSER_TABELA`, sem estrutura, sem conteúdo, sem falha → `e_no_de_leitura` falso (`ordem_leitura.py:124-135`) → **sumiria em silêncio**. Corrigir o comentário ou registrar `ERRO_FERRAMENTA` ali.

**11. Pipe-table: primeira linha é sempre o cabeçalho, mesmo vazia ou de dados; tabela de 1 linha vira cabeçalho só; 1 coluna exige pipes.** (c) decidido (Ramo 5 item 4; convenção do item 7 `table_infer_header=True`).
- Entrada: caso 2 do sintético — continuação sem cabeçalho repetido (`ROTULOS + dados`), ou linha 0 toda vazia (formulário). Saída: `| Item | Descrição | Valor |\n| --- | --- | --- |` …; tabela só com a linha 0: `| a | b |\n| --- | --- |` — válido (GFM Exemplo 205, "no `<tbody>` is generated"; cmarkgfm confirma `<thead>` só). 1 coluna: `| a |\n| --- |\n| b |` (sem os pipes, `a\n---` vira título setext — cmarkgfm confirma `<h2>a</h2>`). Header com células vazias renderiza (cmarkgfm: `<th></th>…`). Hoje a linha de rótulos do manual (p.43) está numa célula só ("Item Procedimento de verificação Sim/Não/NA Observação" em c1) — o "cabeçalho" sai `|  | Item Procedimento … |  |  |` até a reabertura do DAN-0006.

**12. Pipe-table: exatamente `n_colunas` células por linha e delimitador com o mesmo número.** (b) default: preencher posições não cobertas com célula vazia; nunca emitir a mais.
- Spec: "The header row must match the delimiter row in the number of cells. If not, a table will not be recognized" (Exemplo 203 — cmarkgfm confirma: vira `<p>` com os pipes crus, perda de estrutura silenciosa); "fewer … empty cells are inserted … greater, the excess is ignored" (Exemplo 204 — cmarkgfm confirma: `w` descartado). A biblioteca emite a linha curta como está (`| 1 | 2 |` sob 3 colunas), confiando no padding do GFM — aceitável, mas preencher é determinístico.

**13. Alinhamento de coluna.** (b) default: sem dois-pontos (`CelulaTabela` não tem alinhamento, `modelos.py:204-231`; a spec permite `:---` opcional, §4.10 antes do Exemplo 198).

**14. Proveniência: células são sempre nativas; tabela sem marca; não existe campo para proveniência por célula.** (c) decidido.
- Verificado: `_preencher_tabela_com_texto_nativo` recebe só `_textos_nativos(roteados)` — `Roteamento.NENHUMA`, `TEXTO_CORRIDO`, com conteúdo (`reconciliacao.py:315-326`, `:329-368`); OCR nunca entra em célula (DAN-0006). `CelulaTabela` não tem `proveniencia` (`modelos.py:219-224`): se a reabertura futura do DAN-0006 (alinhamento OCR↔grade) preencher células por OCR, não há onde marcar — gatilho a anotar no DAN, não no item 8.

**15. `orfaos`: nada a emitir.** (c) decidido — só geometria (`modelos.py:248-260`); conteúdo em região órfã já virou objeto independente (`reconciliacao.py:371-391`) ou continua texto nativo solto (p.47: o `'D'` de "Dezembro" em x 740–745 sai como parágrafo "D" depois da tabela — ruído visível, não perda). Caso real: p.47 `orfaos=[(728.5, 195.8, 744.7, 427.7)]`.

**16. Interação com o item 3.** (b) sem ação no item 8.
- Tabela nunca é candidata a bloco repetido: `_e_candidato` exige `conteudo` (`cabecalho_rodape.py:77-81`). Texto **solto dentro da bbox da tabela** é candidato: formulário idêntico em páginas consecutivas cujo rótulo atravessa células, na mesma posição → agrupado, retirado do corpo, mostrado no topo com `*(repetido nas páginas …)*` — a tabela perde o rótulo em todas as páginas (visível). Hipotético: no manual 0 blocos ("1 Início dos serviços" está em y 175.3 na p.43 e 135.5 na p.44 — faixas diferentes); no sintético o rótulo fundido cabe na célula larga. A reabertura do DAN-0006 reduz o caso.

**17. Modo HTML: nada de escape Markdown dentro; espaço em branco colapsado; `<br>` normalizado.** (b) default: exatamente o que `_proteger_tabelas_em_html` já faz (`serializacao.py:346-368`).
- cmarkgfm confirma que Markdown dentro de bloco HTML não é processado (`**negrito**`, `\|`, `R\$` saem literais); linha em branco dentro do `<table>` encerra o bloco (CommonMark §4.6, condição 6) — o colapso `" ".join(str(tabela).split())` (`:364`) é o que impede; um `<p>a</p>\n\n<p>b</p>` dentro de célula virou `<p>a</p> <p>b</p>` na sonda. "Tabela em HTML dentro de item de lista": não acontece no item 8 (tabela é objeto de topo). Para o caminho do item 7 (OCR `<table>` dentro de `<li>`), a sonda mostra `'- x\n\n<table>…</table>\n\n- y'` e o cmarkgfm **parte a lista em duas** (sem indentação de 2 espaços, CommonMark §5.2) — limitação do item 7, hipotética, a anotar lá.

**18. Tabela toda vazia (formulário em branco), com e sem mescla.** (b) default: emitir a grade com células vazias (pipe `|  |  |  |` ou HTML `<td></td>`); nenhum marcador.
- Entrada: caso 11 do sintético (TITULO mesclado + ROTULOS + 34 vazias → HTML) e p.40 do manual (linhas 4–12 vazias de 7 colunas, 13–20 `colspan=7` vazias). A contagem de linhas é informação (o formulário tem N linhas); inventar texto ou omitir seria infidelidade. Caso 11 ligado ao trecho seguinte: 34 + 4 linhas vazias após 2 de cabeçalho descartadas.

**19. Cadeia de 3+ páginas e decisão pipe/HTML pela tabela combinada.** (c) decidido (Ramo 5 item 5) — detalhe de implementação a fixar: mapear por `id()` (`detectar_continuidade_tabelas` docstring, `continuidade_tabela.py:232-236`; `ContinuidadeTabela` tem `eq=False`), seguir a cadeia a partir do único trecho que é `anterior` sem ser `continuacao`; deslocamento de linha acumulado = linhas já emitidas; `linha` de cada célula da continuação → `offset + linha − repetidas`; colunas inalteradas (verificação 2 garante mesmo `n_colunas` e larguras, margens espelhadas inclusive).
- Entrada: caso 3 do sintético (5→6→7, 1 linha repetida em cada ligação) com uma célula `colspan=3` só no trecho do meio. Saída: uma única `<table>` em HTML com 36 + 38 + 7 − 2 = 79 linhas. Mescla "que fica dentro do trecho" nunca atravessa a fronteira: `linha + rowspan <= n_linhas` (`modelos.py:275`) e o corte recua até a âncora.

**20. Célula com lista, heading, checkbox ou fórmula.** (c) decidido pelo item 7 e inalcançável hoje: célula só recebe `<p>` nativo (item 14). Se um dia receber HTML do OCR: a biblioteca achata lista em `- x - y`, heading em texto, checkbox em `[x]`, e fórmula com `|` força HTML (`_tem_barra_protegida`, `serializacao.py:339-343`) — limitações já na docstring do item 7 (`:154-159`).

**21. Linha de dados idêntica logo após o cabeçalho descartada.** (c) limitação declarada do item 6 (`continuidade_tabela.py:158-160`); única perda de linha real na cadeia — item 8 não tem como distinguir.

---

##### Lista de testes proposta para o item 8 (`tests/fase3/test_serializacao.py`, reutilizando `tabela()`/`tabela_de_celulas()` de `test_continuidade_tabela.py`)

Construção do HTML a partir da grade
1. Grade 2×2 sem mescla → pipe-table com primeira linha como cabeçalho, pipes nas duas pontas, `---` por coluna.
2. Linha com célula não coberta (grade à mão) → célula vazia preenchida; número de células igual ao do cabeçalho em todas as linhas.
3. Célula `colspan=2` → saída em HTML com `colspan="2"`; nenhum atributo escrito quando span = 1.
4. Linha sem célula ancorada (c0 rowspan 3 + c1..c3 rowspan 2, replicando p.43 linhas 5–7) → `<tr></tr>` emitido na linha 7; contagem de `<tr>` igual a `n_linhas`.
5. Célula `conteudo=None` → `|  |` em pipe e `<td></td>` em HTML (sem texto inventado).
6. Tabela toda vazia 3×3 → três linhas de células vazias, válida.
7. Tabela de 1 linha → `| a | b |\n| --- | --- |` (cabeçalho só).
8. Tabela de 1 coluna → `| a |\n| --- |\n| b |`.
9. Grade `n_colunas=0` → `ValueError` (ou o default que o usuário escolher no item 9 desta lista).
10. Célula sobreposta a outra (grade à mão) → `ValueError`.

Conteúdo de célula
11. `|` em célula → `\|` (pipe); inalterado em HTML.
12. `<br/>` em célula → `<br>` literal (pipe) e `<br>` (HTML); nunca `\` + quebra de linha.
13. Dois `<p>` na célula → `a<br>b` (pipe); `<p>a</p><p>b</p>` mantidos (HTML).
14. `\n` no texto nativo (`Processo de\ncontratação:`) → espaço, nos dois modos.
15. `R$`, `*`, `_`, `<5` → `R\$`, `\*`, `\_`, `\<5` em pipe; sem barra invertida em HTML.
16. `<p>` único desembrulhado em HTML (`<td>Item</td>`), se adotado o default do item 7 desta lista.
17. Saída não começa com espaço/indentação e não contém linha em branco interna (`"\n\n" not in bloco`) nos dois modos.

Continuidade e cadeia
18. Ligação com 2 linhas repetidas (caso 1): combinada tem `31+8−2` linhas (números do fixture), cabeçalho uma vez, linhas da continuação renumeradas.
19. Ligação com 0 linhas repetidas (caso 2): concatenação pura.
20. Cadeia de três (caso 3) com mescla só no trecho do meio → uma única tabela em HTML.
21. Continuação com `rowspan` logo após o corte (corte na âncora) → `rowspan` preservado com a linha deslocada.
22. `linhas_cabecalho_repetidas == n_linhas` (ligação à mão) → zero linhas anexadas, sem erro.
23. Corte dentro de célula mesclada (ligação à mão) → `ValueError` (ou no `__post_init__` do item 1, se movido).
24. Objeto que é `continuacao` não emite nada na própria posição; a combinada sai na posição do `anterior`.
25. Formulário em branco cortado (caso 11) → 2 linhas descartadas, 34 + 4 linhas vazias anexadas.
26. Regressão com a estrutura real p.43→44 do manual (gerada pelo pipeline sem modelo ou gravada como fixture): combinada 58×4 em HTML, `<tr></tr>` nas linhas 7 e 47, texto "1.1 A contratada…" uma vez.

Interação com o resto da fase
27. `contexto_da_pagina` com tabela de células nativas + um texto de OCR → `toda_ocr` conforme a decisão do item 5 desta lista (teste nomeia a decisão).
28. Tabela nunca recebe `MARCA_OCR` nem nota, qualquer que seja a página.
29. Despacho: `serializar_texto` continua recusando objeto com `estrutura_tabela` (já existe, `test_serializar_texto_recusa_o_que_e_de_outro_item`); o novo serializador recusa objeto sem estrutura.
30. Objeto com `estrutura_tabela` e `falhas` → precedência do marcador de falha (ou o que for decidido), e ligação ignorada sem descartar cabeçalho.
31. Entrada intacta: `EstruturaTabela`/`ObjetoGeometrico` não mutados após serializar (dataclasses congeladas ajudam; checar o objeto).
32. Saída do `scripts/validar_serializacao.py` estendida com as tabelas (artefato de inspeção, não golden): sintético (modos pipe e HTML) e manual p.40, 43–44 (combinada), 47 (HTML, `rowspan=2`, sem o `'D'`).

---

##### O que é verificado e o que é suposição

Verificado por execução/leitura: todas as saídas de `html_para_markdown` e `cmarkgfm` citadas; estruturas das tabelas reais (dumps); linhas de código referenciadas; impossibilidade de `repetidas == n_linhas` e de `estrutura_tabela=None` após `forma_grade` (por leitura do código); ausência de registro de falha no orquestrador (grep).
Suposições: que o GitHub renderiza como o `cmarkgfm` usado (mesma biblioteca-base, versão não anotada); que uma tabela pode interromper parágrafo em todo renderizador (a spec não diz — por isso linha em branco antes e depois); que páginas "só tabela + logotipo com texto" ocorrem no uso real (não há exemplo no corpus atual); que a reabertura do DAN-0006 vai repartir os blocos de rótulo pelas células (decisão registrada, código inexistente).

Arquivos de apoio desta rodada (temporários): `C:\Users\sjacu\AppData\Local\Temp\claude\c--Users-sjacu-GitHub-PDF-Extractor\e9fec9c9-b815-4192-819f-47c2e1e92e3b\scratchpad\{sondas_item8.py, dump_tabelas_manual.py, dump_linhas_43_44_47.py, render_gfm.py}`. Nenhum arquivo do repositório foi modificado.
