# Validação do item 7 da Fase 3 — serialização de texto/heading e marca de proveniência (sem modelo)

- **Data:** 2026-10-28
- **Módulo:** `src/pdf_extractor/fase3/serializacao.py` (Ramo 4 do grill-me da Fase 3 — conversão HTML→Markdown com `markdownify`; Ramo 8 — marca de proveniência: nativo sem marca, OCR marcado, nota única em página 100% OCR; marca de páginas do bloco repetido do Ramo 2)
- **Script:** `scripts/validar_serializacao.py` (reusa o pipeline sem modelo de `scripts/validar_continuidade_tabela.py`)
- **Biblioteca:** `markdownify` 1.2.3 (MIT; depende de `beautifulsoup4` e `six`), dependência nova aprovada pelo usuário em 2026-10-28
- **Máquina canônica:** fora de alcance (mesmo estado de 2026-10-21 e 2026-10-27) — nenhum OCR rodou nesta validação; todo HTML de OCR abaixo é o **real**, registrado nos artefatos de validações anteriores

> Artefato de inspeção humana. NÃO é golden-file — não há gabarito aprovado.

## O que foi medido antes de desenhar

Inventário de tags em todo conteúdo real registrado nos artefatos e golden-files: `<p>`, `<b>`, `<i>`, `<br/>`, `<h2>`–`<h4>`, `<ul>`/`<li>`, `<input type="checkbox">` (checklists do manual), `<sup>`/`<sub>`, um `<table>` do OCR; mais `<math>` (com `display="block"`) do vocabulário do Surya. Nenhuma entidade HTML.

`markdownify` 1.2.3 medido em 78 trechos reais: com `escape_misc` ligado, 7 saídas mudam, todas para pior (`## 1\. APRESENTAÇÃO`, `Acórdão 2204/2010 \- Plenário`); desligado, nenhum trecho real começa por marcador de estrutura (o risco aceito: parágrafo iniciado por "1. " ou "- " renderiza como lista, com o texto certo). Decisões por conversão e motivos: ver a docstring do módulo e CLAUDE.md > Ramo 4 > "Revisto no item 7".

## As três partes da saída

1. **Página 100% OCR** — página 1 do `Cinco_Pag_teste_inicial..pdf` (texto todo em glifo vetorial), os 10 blocos de texto que o OCR de página inteira devolveu (`fase2-ocr-pagina-inteira.md`, 2026-09; os 2 blocos `Picture` ficam para o item 9). O cabeçalho `PageHeader`, idêntico nas 5 páginas (`fase2-item7-orquestrador-cinco-paginas-real.md`), entra como bloco repetido do item 3.
2. **Páginas mistas** — páginas 4 e 5 do manual: texto nativo lido agora do PDF pelo pipeline sem modelo; rótulo semântico, nível de heading e o objeto de OCR do cabeçalho reaplicados por bbox a partir da validação real da reabertura do item 5 da Fase 2 (`fase2-item5-reabertura-manual-real.md`, 2026-10-08) — 18/18 registros casaram, nenhum aviso. Itens 3 e 5 da Fase 3 rodam de verdade.
3. **Sintético de tabela continuada** — pipeline sem modelo; o item 3 encontra o rodapé "Página 18"/"Página 19" do caso 9 (contador de página).

## Leitura

- **Parte 1:** a nota única sai no topo da página e nenhum bloco leva marca; `<h2>`/`<h3>` em ATX; a checklist vira lista de tarefas GFM (`- [x]`, 4 itens); os três `<b>` do art. 39 viram `**…**`; `[...]` fica sem barra. O cabeçalho repetido sai no topo do documento com a quebra de linha visível (`MANUAL DE\`), a marca de OCR antes (está fora de qualquer página, a nota nunca o cobre) e `*(repetido nas páginas 1–5)*` depois.
- **Parte 2:** `## 1. APRESENTAÇÃO`, `## 2. CONCEITOS…`, `### Instrução Normativa 05/2017`; parágrafos nativos sem marca; o cabeçalho de OCR com a marca por bloco. O item 3 **não** agrupa os dois cabeçalhos — bboxes (26,14,591,53) e (26,14,591,44), fora da mesma faixa vertical — como a docstring do item 6 já antecipava; por isso eles ficam no corpo das páginas e exercitam a marca por bloco. Visível e **não deste item**: `51.629/20221` (o PyMuPDF cola o sobrescrito e o texto nativo não tem `<sup>`; só o OCR o marca), os quatro itens da checklist como parágrafos soltos (a estrutura `<ul><li>` não é transferida ao nativo — decisão da reabertura do item 5 da Fase 2), os negritos do art. 39 ausentes no nativo, `N°` (grau) onde o OCR lê `Nº`. Os 33–38 fragmentos de imagem por página são o que o pipeline sem modelo deixa sem VLM (proveniência `None`, consolidação do item 6 da Fase 2 não roda sem o modelo); o script os resume numa linha.
- **Parte 3:** `Página 18` + `*(repetido nas páginas 18–19; contador de 18 a 19)*` — o intervalo do contador exposto é a mitigação prometida no item 3 para "ANEXO 1"/"ANEXO 2" agrupados como contador.

## Pendente

- Rodar o mesmo script sobre uma página com OCR real da máquina canônica quando ela voltar (nada muda no módulo: a entrada é o mesmo HTML).
- Os itens 8, 9 e 10 substituem as linhas `[N nó(s) pendente(s) de outros itens…]` pela serialização real de tabela, imagem e falha.

## Revisão adversarial (mesmo dia, depois desta saída)

Dois agentes independentes — conformidade com o desenho aprovado e docstrings; ~230 entradas de HTML adversas contra `html_para_markdown` — não encontraram perda de texto no inventário real. Corrigido no módulo, sem mudar nada do que esta saída mostra (o script foi reexecutado: Markdown idêntico):

- marcador temporário com número de série escolhido para não ocorrer no texto de entrada — o manual tem 36 caracteres de uso privado (U+F0B7 e U+F0FC, Wingdings), e um marcador pré-existente derrubava a função (`IndexError`) ou duplicava a fórmula;
- `|` em célula de pipe-table escapado como `\|`; tabela com fórmula contendo `|` mantida em HTML;
- espaço em branco do LaTeX colapsado (quebra de linha dentro de `<math>` partia heading e item de lista);
- `<br/>` sem texto de um dos lados não emite quebra (barra solta no fim do parágrafo; ênfase quebrada em `<b>Título:<br/></b>`);
- mescla lida do atributo da célula via BeautifulSoup (`rowspan="0"` conta; texto "colspan=2" não);
- heading vazio não emitido; `#` final de heading escapado; `checked` só como atributo próprio; `$` nas pontas do LaTeX removido; `<p>&nbsp;</p>` não conta como texto; espaço no fim de linha e linhas em branco seguidas removidos.

Levado ao usuário e decidido em 2026-10-30: `^…^`/`~…~` mantidos (o GitHub renderiza um til simples como tachado; convenção do pandoc); **`$` e `<` do texto passam a ser escapados** como `\$` e `\<` (zero ocorrências de `$`, `<`, `>`, `|`, `&`, `~`, `^` no texto nativo do manual e dos dois sintéticos, então sem ruído medido; aplicado no módulo, com teste); confirmados o bloco repetido de OCR com marca por bloco mesmo em documento 100% OCR e o teste de página 100% OCR sobre o corpo depois do item 3. A saída deste artefato não muda: nenhum trecho tem `$` ou `<` no texto. Para o item 9: a transcrição de imagem com texto chega como texto corrido de OCR (re-tipada na reconciliação da Fase 2), então a marca própria do Ramo 6 não tem objeto que a dispare. Medido para o DAN-0006: `<p>Se a<b então c</p>` sai "Se a" — o `<` não escapado perde texto na conversão.

## Saída completa do script

```text
==============================================================================
PARTE 1 — página 100% OCR: PDF de 5 páginas, p.1, HTML real do OCR de página inteira
==============================================================================

----- topo do documento (bloco repetido do item 3)

*(texto extraído via OCR)*

MANUAL DE\
GESTÃO E FISCALIZAÇÃO\
DE CONTRATOS

*(repetido nas páginas 1–5)*


----- página 1 (índice 0): 9 nó(s), toda_ocr=True

*(Página 1: todo o texto desta página foi extraído via OCR)*

## 2. CONCEITOS E OBJETIVOS DA GESTÃO E FISCALIZAÇÃO DE CONTRATOS

A Gestão e a Fiscalização de contratos são atividades complementares e têm como objetivo zelar pelo emprego adequado dos recursos públicos e têm definições e atribuições distintas, não sendo adequada a acumulação dessas atividades por um único responsável.

Os principais objetivos do acompanhamento e da fiscalização de contratos são:

- [x] Assegurar que os recursos públicos serão aplicados em conformidade com o interesse público;
- [x] Assegurar que o objeto contratado será entregue na quantidade, qualidade, na forma e tempo devidos;
- [x] Assegurar que os contratos administrativos sejam fielmente executados pelas partes, buscando a finalidade pública; e
- [x] Aferir o cumprimento das obrigações acessórias pelo contratado em conformidade com a legislação vigente.

A INSTRUÇÃO NORMATIVA Nº 05/2017 editada pelo Governo Federal traz a seguinte definição:

### Instrução Normativa 05/2017

art. 39. As atividades de gestão e fiscalização da execução contratual são o conjunto de ações que tem por objetivo **aferir o cumprimento dos resultados previstos pela Administração** para os serviços contratados, **verificar a regularidade** das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a **assegurar o cumprimento das cláusulas** avençadas e a solução de problemas relativos ao objeto.

Verifica-se, portanto, que a Administração Pública tem o papel de exercer a fiscalização de seus contratos como atividade de controle, buscando acompanhar o cumprimento das cláusulas acordadas e também verificando os resultados alcançados face ao que era esperado.

O desempenho das atividades de Gestão e Fiscalização, além dos aspectos legais, deve levar em consideração as dimensões de economicidade, eficiência, eficácia e efetividade.


==============================================================================
PARTE 2 — páginas mistas: manual p.4–5, texto nativo do PDF + rótulos/heading/cabeçalho do OCR real
==============================================================================

pipeline sem modelo no manual inteiro: 2.5 s; item 3 nas duas páginas: 0 bloco(s) repetido(s)

----- página 4 (índice 3): 51 nó(s), toda_ocr=False

[1 nó(s) pendente(s) de outros itens: 1× imagem, proveniência None (item 9)]

*(texto extraído via OCR)*

MANUAL DE\
GESTÃO E FISCALIZAÇÃO\
DE CONTRATOS

[5 nó(s) pendente(s) de outros itens: 5× imagem, proveniência None (item 9)]

## 1. APRESENTAÇÃO

[2 nó(s) pendente(s) de outros itens: 2× imagem, proveniência None (item 9)]

Este Manual tem o objetivo de servir como instrumento de aperfeiçoamento e uniformização do trabalho daqueles que participam dos procedimentos de gestão e fiscalização dos contratos firmados pelo Município do Rio de Janeiro, orientando-os em relação aos procedimentos que devem ser adotados no processo de fiscalização, visando o aprimoramento dos controles efetuados para garantir que sua execução atenda as condições contratadas.

[3 nó(s) pendente(s) de outros itens: 3× imagem, proveniência None (item 9)]

De uma forma simples são apresentados os conceitos e procedimentos para a atuação de gestores e fiscais sem a pretensão de esgotar os inúmeros aspectos técnicos, administrativos e jurídicos que envolvem as contratações públicas.

O Manual representa um documento dinâmico, com previsão de atualização periódica de acordo com os avanços da legislação e dos procedimentos gerenciais aplicados à gestão pública, podendo a sua revisão também ocorrer por proposta dos gestores, fiscais e demais interessados.

Por fim, ressalta-se que embora o presente Manual esteja voltado para as contratações realizadas pela legislação licitatória comum (Lei 14.133/2021), bem como o Decreto Rio nº 51.629/20221, as premissas e rotinas operacionais sugeridas podem ser aplicadas ou adaptadas aos Contratos de Gestão com Organizações Sociais e aos Termos de Colaboração/Fomento celebrados com Organizações da Sociedade Civil.

[33 nó(s) pendente(s) de outros itens: 33× imagem, proveniência None (item 9)]

1 Publicado no Diário oficial do Município em 10/09/2022.


----- página 5 (índice 4): 51 nó(s), toda_ocr=False

[1 nó(s) pendente(s) de outros itens: 1× imagem, proveniência None (item 9)]

*(texto extraído via OCR)*

MANUAL DE\
GESTÃO E FISCALIZAÇÃO\
DE CONTRATOS

[5 nó(s) pendente(s) de outros itens: 5× imagem, proveniência None (item 9)]

## 2. CONCEITOS E OBJETIVOS DA GESTÃO E FISCALIZAÇÃO DE CONTRATOS

[2 nó(s) pendente(s) de outros itens: 2× imagem, proveniência None (item 9)]

A Gestão e a Fiscalização de contratos são atividades complementares e têm como objetivo zelar pelo emprego adequado dos recursos públicos e têm definições e atribuições distintas, não sendo adequada a acumulação dessas atividades por um único responsável.

[17 nó(s) pendente(s) de outros itens: 17× imagem, proveniência None (item 9)]

Os principais objetivos do acompanhamento e da fiscalização de contratos são:

[5 nó(s) pendente(s) de outros itens: 5× imagem, proveniência None (item 9)]

Assegurar que os recursos públicos serão aplicados em conformidade com o interesse público;

Assegurar que o objeto contratado será entregue na quantidade, qualidade, na forma e tempo devidos;

Assegurar que os contratos administrativos sejam fielmente executados pelas partes, buscando a finalidade pública; e

Aferir o cumprimento das obrigações acessórias pelo contratado em conformidade com a legislação vigente.

A INSTRUÇÃO NORMATIVA N° 05/2017 editada pelo Governo Federal traz a seguinte definição:

[8 nó(s) pendente(s) de outros itens: 8× imagem, proveniência None (item 9)]

### Instrução Normativa 05/2017

art. 39. As atividades de gestão e fiscalização da execução contratual são o conjunto de ações que tem por objetivo aferir o cumprimento dos resultados previstos pela Administração para os serviços contratados, verificar a regularidade das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a assegurar o cumprimento das cláusulas avençadas e a solução de problemas relativos ao objeto.

Verifica-se, portanto, que a Administração Pública tem o papel de exercer a fiscalização de seus contratos como atividade de controle, buscando acompanhar o cumprimento das cláusulas acordadas e também verificando os resultados alcançados face ao que era esperado.

O desempenho das atividades de Gestão e Fiscalização, além dos aspectos legais, deve levar em consideração as dimensões de economicidade, eficiência, eficácia e efetividade.


==============================================================================
PARTE 3 — sintético de tabela continuada: blocos repetidos do item 3 serializados
==============================================================================

23 páginas, 1 bloco(s) repetido(s)

----- bloco nas páginas (índices) (17, 18)

Página 18

*(repetido nas páginas 18–19; contador de 18 a 19)*


----- página 18 (índice 17): 2 nó(s), toda_ocr=False

Caso 9: banner e rodapé numerado

[1 nó(s) pendente(s) de outros itens: 1× tabela 36x3 em vetor_grafico (40,90,490,810) (item 8)]
```
