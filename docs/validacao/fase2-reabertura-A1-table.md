# Validação da frente A1 da reabertura da Fase 2 — bloco `Table` do OCR sem grade nossa vira conteúdo

- **Data:** 2026-11-30 (medições antes do desenho), 2026-12-01 (desenho e implementação), 2026-12-07 (revisões e decisões)
- **Origem:** frente 8, a última, da reabertura da Fase 2 que precede o item 11 da Fase 3 (anatomia aprovada em 2026-11-05); DAN-0006. Ampliada pelo usuário em 2026-11-07 (validação da frente B): quando nenhuma célula de uma grade recebeu texto nativo, o `<table>` do OCR vira o conteúdo da região, no lugar da grade vazia. Da revisão da frente A2: duplicação de "CRONOGRAMA DE FISCALIZAÇÃO…" e "Processo:" pela região órfã da p.47 do manual.
- **Módulos:** `src/pdf_extractor/fase2/reconciliacao.py` (`_e_bloco_de_tabela`, `_destino_dos_blocos_table`, `_consolidar_absorvidos`; `_orfaos_para_objetos` removida; item 5 da Fase 2), `fase2/alinhamento_texto.py` (`tem_palavra`, `explica_alguma_palavra`), `fase3/serializacao.py` (`_exige_html`; itens 7 e 8 da Fase 3)
- **Validação:** `scripts/validar_reabertura_fase2.py A1`
- **Scripts de medição:** `scripts/prototipo_frente_a1.py` (protótipo de medição, variantes da reconciliação) e `scripts/medir_vies_caixa_ocr.py` (viés da caixa do OCR) — sem servidor, com o OCR real gravado em `docs/validacao/ocr_real/` e a Fase 1 de produção em cache.

> Artefato de inspeção humana. NÃO é golden-file.

## Medições antes do desenho

### Os blocos `Table` do OCR real

| Página | Bloco `Table` | Grade nossa | Texto nativo sob ele | Glifos sob ele | Hoje |
|---|---|---|---|---|---|
| DO p.2 | organograma, 792 palavras | nenhuma | nenhum | 1 grupo vetorial gigante (DAN-0003) | descartado; o grupo vai ao `SectionHeader` vizinho, que o toca em 0,3%; **o organograma some sem falha** |
| DO p.2 | sumário, 235 palavras | nenhuma | nenhum | 1 grupo gigante | idem, **some sem falha** |
| DO p.3 | Anexo I, 92 palavras | 23×37, nenhuma célula com texto | nenhum | 2 | descartado; grade vazia |
| DO p.3 | Anexo II, 33 palavras | 8×12, nenhuma célula com texto | nenhum | 0 | descartado; grade vazia |
| DO p.3 | Relação dos Produtos, 7 palavras | 2×3, nenhuma célula com texto | nenhum | 0 | descartado; grade vazia |
| manual p.37, 41, 43, 44, 46, 47 | as tabelas dos anexos | sim, com 7 a 52 células com texto nativo | 5 a 26, quase todos lidos pelo bloco (25 de 26 na p.43, 21 de 22 na p.44, 11 de 12 na p.47) | 0 a 7 | descartado (DAN-0006) — continua |
| manual p.41 | quadro "SOLICITAÇÃO DE ESCLARECIMENTOS E PROVIDÊNCIAS / Contrato nº: / Processo de contratação:" (1 coluna, 3 linhas) | nenhuma (moldura de 2 verticais não é grade) | 3, todos lidos pelo bloco | 4 (3 faixas de fundo e a moldura) | descartado; os 4 viram `VAZIO` "coberto só por bloco 'Table'" |

O PDF de 5 páginas não tem bloco `Table`.

### Variantes da reconciliação (`scripts/prototipo_frente_a1.py`)

- **P** — produção.
- **R** — P com reivindicação pela maior fração contida (regra da anatomia).
- **A1** — R com as regras do `Table`, o bloco que não explica palavra nenhuma do nativo saindo inteiro, e sem `_orfaos_para_objetos`.
- **T** — as regras de A1 com a reivindicação de produção (o primeiro bloco na ordem do OCR que toca o objeto).

| | P | R | A1 | T |
|---|---|---|---|---|
| DO: objetos / `VAZIO` / tabelas do OCR / palavras de OCR | 241 / 10 / 0 / 3.737 | 241 / 10 / 0 / 3.737 | 243 / 10 / 5 / 4.896 | 243 / 10 / 5 / 4.896 |
| DO: objetos de OCR com a caixa estimada pelo VLM (sem objeto da Fase 1 por baixo) | 26 | 48 | 50 | 28 |
| DO: pares fora da ordem do OCR, p.1 a p.5 | 0/55, 0/10, 252/1953, 1/4005, 0/153 | 0/55, 0/10, 271/1953, 8/4005, 0/153 | 0/55, 1/21, 280/2145, 8/4005, 0/153 | 0/55, 0/21, 261/2145, 1/4005, 0/153 |
| manual: objetos / `VAZIO` (sob `Table`) / palavras de OCR | 820 / 51 (21) / 333 | 820 / 51 (21) / 333, 2 duplicatas pela região órfã | 814 / 47 (17) / 327 | 814 / 47 (17) / 327 |
| PDF de 5 páginas: objetos / `VAZIO` | 91 / 5 | 91 / 5 | 91 / 5 | 91 / 5 |

Na T, as 1.159 palavras a mais do DO são as dos cinco blocos `Table` (792 + 235 + 92 + 33 + 7). No manual saem as duas duplicatas da p.47 (6 palavras) e os 4 `VAZIO` do quadro da p.41. Os 9 pares a mais fora da ordem na p.3 do DO são todos a "Relação dos Produtos" (coluna direita, no alto) antes do expediente (embaixo, à esquerda), que o OCR lê antes da coluna direita — o gabarito da p.3, já registrado na validação do item 5 da Fase 3, não a tabela nova fora do lugar.

### A regra de reivindicação: a da anatomia perde

A anatomia aprovou, para os absorvidos que tocam mais de um bloco, o bloco com a maior fração contida no lugar do primeiro na ordem do OCR. No corpus, as duas regras discordam em 236 objetos (DO 138, dos quais 107 na p.4; manual 82; PDF de 5 páginas 16), e a da anatomia piora a ordem de leitura do DO (p.3 de 252 para 271 pares fora da ordem; p.4 de 1 para 8). O caso típico, na p.4 do DO (`fase2-reabertura-A1-caixa-do-ocr-do-p4.png`): a caixa do `SectionHeader` "PORTARIA "P" Nº 2971…" (vermelho) está uma linha acima do título, e a do `Text` seguinte (azul) cobre o título e a primeira linha do corpo e deixa a terceira de fora. Os glifos do título (verde) tocam o `SectionHeader` em 4 a 13% e estão inteiros no `Text`: a maior fração os dá ao parágrafo, a ordem do OCR ao título — esta acerta.

![DO p.4: caixas do OCR deslocadas uma linha para cima](fase2-reabertura-A1-caixa-do-ocr-do-p4.png)

### O viés da caixa do OCR (`scripts/medir_vies_caixa_ocr.py`)

A caixa que o OCR de página inteira devolve para um bloco tem um desvio vertical sistemático, que depende da altura na página. Contra o texto nativo que o próprio bloco lê, em 368 blocos do manual:

| Altura do texto | Borda de cima do bloco − do texto | Borda de baixo |
|---|---|---|
| y < 200 pt | −7,4 pt | −4,4 pt |
| 200–400 pt | −5,3 pt | −2,2 pt |
| 400–600 pt | −2,7 pt | +0,5 pt |
| ≥ 600 pt | −0,4 pt | +2,9 pt |

Reta de mínimos quadrados: borda de cima = 0,0132·y − 8,86 pt, de baixo = 0,0132·y − 6,00 pt, resíduo mediano absoluto 0,39 e 0,38 pt — não é ruído do modelo. Na horizontal a medida é fraca (quase todo texto começa na mesma margem; reta da borda esquerda −0,0181·x − 3,20 pt sobre poucos pontos): mediana −5,5 pt à esquerda e +2,0 pt à direita. Nos documentos de glifo vetorial, contra os glifos reivindicados pela regra de produção (referência mais ruidosa), as medianas por faixa da borda de cima repetem o padrão (as retas por mínimos quadrados, não: no PDF de 5 páginas, resíduo de 2,3 pt na borda de cima e 10,1 pt na de baixo): DO (A4) −7,1 / −5,4 / −2,9 / −0,4 pt, reta da borda de cima 0,0118·y − 8,85 pt, resíduo 0,58 pt; PDF de 5 páginas (Carta) −7,0 / −5,2 / −2,6 / −0,8 pt. A imagem que o OCR recebe tem o tamanho certo (2550×3300 e 2481×3508 px a 300 dpi), e o Surya só multiplica a coordenada normalizada (0–1000) pelo tamanho da imagem; o `scale_to_fit` do cliente estica a página para múltiplos de 28 px, sem margem, o que não desloca coordenada normalizada. A causa fica entre o pré-processamento do llama.cpp e o próprio modelo — não determinada.

É o que a validação da reabertura do item 5 da Fase 2 (2026-10-08) chamou de "bbox do bloco deslocada 6–12 pt" e tratou como imprecisão do VLM; é sistemático.

**Diagnóstico com as caixas corrigidas pela reta** (só medida, não proposta): as discordâncias entre as duas regras de reivindicação caem de 236 para 79 (DO 32, manual 32, PDF de 5 páginas 15); a ordem do OCR continua melhor que a maior fração (DO p.4: 0 contra 17 pares fora da ordem; p.3: 252 contra 273). E a correção por reta cria 42 `VAZIO` a mais no manual (51 → 93) — uma reta ajustada aos dados não serve como correção; seria preciso a causa.

### O critério de correspondência `Table` × grade

O centro do bloco cai na envoltória exata das células, ou o centro da envoltória cai no bloco (anatomia). Folga das duas condições nos nove blocos sobre grade (a menor das quatro distâncias até a borda; negativa = fora):

| Bloco | Centro do bloco na envoltória | Centro da envoltória no bloco |
|---|---|---|
| DO p.3 Anexo I | +70,7 pt | +72,9 pt |
| DO p.3 Anexo II | +24,9 pt | +26,0 pt |
| DO p.3 Relação dos Produtos (2×3, 13 pt de altura) | −1,8 pt | **+0,7 pt** |
| manual p.37, 41, 43, 44, 46, 47 | +34,6 a +207,8 pt | +35,5 a +209,7 pt |

A "Relação dos Produtos" casa por 0,7 pt: a caixa do bloco está deslocada para cima pelo viés (com a caixa corrigida, +3,6 e +4,7 pt). Se não casasse, a grade vazia ficaria e o `<table>` do OCR sairia ao lado dela, como bloco sem grade — visível, nada perdido.

### Região órfã

Só a p.47 do manual tem bloco do OCR sobre região órfã: o título "CRONOGRAMA DE FISCALIZAÇÃO CONTRATO XXXX/20XXX" e "Processo:", blocos de largura total que cruzam a faixa do "D" de "Dezembro". `_orfaos_para_objetos` emite os dois inteiros; o caminho geral não emite nada (o texto deles está nas células, a sobra é vazia). Por construção, todo bloco que ela emite o caminho geral também trata — inteiro, se não há nada por baixo, ou pela sobra.

### Bloco que não explica palavra nenhuma do texto nativo por baixo

Zero no corpus, de qualquer rótulo (a sobra é sempre menor que o bloco quando há nativo por baixo).

### As cinco tabelas do OCR do DO no Markdown

Pela serialização da Fase 3 (`html_para_markdown`, item 7), renderizadas com cmark-gfm e markdown-it: cada uma vira uma tabela, com as mesmas linhas e as mesmas palavras do HTML do OCR, e o parágrafo seguinte fica intacto. O organograma da p.2 sai como pipe-table de uma linha e três colunas, os nomes de cada coluna separados por `<br>` (5.550 caracteres); o sumário, como pipe-table de 21 linhas (a primeira vira cabeçalho, limitação da pipe-table); os dois anexos da p.3, em HTML (têm `colspan`); a "Relação dos Produtos", pipe-table de duas linhas.

A leitura do OCR não é a do documento. No Anexo I, contra a página renderizada: a linha "Em R$" repetida três vezes (é uma), "Fonte" lida "Lei", "10.1401…" lido "10.2401…", "39" lido "99", "339039" lido "339093", e faltam as duas linhas "Lei nº 9.276…" e a "Relação das Ações" com os seus dois itens. No Anexo II, "Em R$" duas vezes. É o que substitui uma grade 23×37 vazia, marcado como OCR.

### Regras sem caso no corpus

Precisam de caso montado na validação: `Table` sobre texto nativo que ele não lê (sai inteiro); `Table` sem grade que lê parte do nativo (sobra achatada); `Table` sobre grade falhada (conteúdo ao lado do marcador); `Table` sobre grade vazia sem palavra (grade fica); dois `Table` sobre a mesma grade vazia; `Table` sobre duas grades, uma com texto. O único `Table` sem grade real com texto nativo é o quadro da p.41, que lê todo o nativo.

## Desenho aprovado (usuário, 2026-12-01)

O da anatomia, com as revisões que a medição impôs, em cinco decisões: (1) a regra de reivindicação dos absorvidos continua o primeiro bloco na ordem do OCR que toca — a maior fração contida, prevista na anatomia, recusada; (2) o bloco que não explica palavra nenhuma do texto nativo por baixo sai com o HTML inteiro, para qualquer rótulo, não só `Table`; (3) `_orfaos_para_objetos` sai, e `EstruturaTabela.orfaos` fica sem leitor, anotado como pendência (como o `TABELA_NATIVA` da frente C); (4) o viés da caixa do OCR vai a um DAN (DAN-0011), com a investigação da causa depois da frente A1, sem bloquear o item 11 da Fase 3; (5) a "Relação dos Produtos", que casa com a grade por 0,7 pt, fica como está — se deixar de casar, a tabela do OCR sai ao lado da grade vazia, sem perda.

## Primeira revisão adversarial (2026-12-01) e decisões do usuário (2026-12-07)

Um agente independente, com sondas executadas: a Parte A1 e o protótipo, a medição do viés, a Fase 3 nas 58 páginas do corpus, fuzz de 20.000 páginas aleatórias (nenhuma exceção, nenhuma falha perdida ou repetida, nenhuma grade sumindo sem objeto que a cubra), 20 mutantes. Nada grave; todos os números do artefato e dos DANs conferidos. Aplicados direto: testes para os três mutantes sobreviventes (o texto que decide o descarte vinha de todas as grades da página; centro exatamente na borda; código defensivo) e correções de documentação (duas tabelas em HTML no DO, não uma; a medida horizontal do viés é fraca, e as retas só se repetem fora do manual nas medianas por faixa; 0,4% no sumário; "quase todos lidos"; a docstring do teste da p.2, onde o grupo vetorial vai ao `SectionHeader`). Levados ao usuário e decididos em 2026-12-07:

1. **O bloco de tabela que substitui uma grade a trata como dele:** sai sempre inteiro, sem subtrair nem rotular o texto nativo de fora da grade, e reivindica, antes da passada geral, os absorvidos com centro dentro dela. Montado pela revisão com as medidas do Anexo I: a caixa do bloco, enviesada para cima (DAN-0011), encostava numa legenda nativa, e "Crédito suplementar por Programa de Trabalho" levava da tabela o cabeçalho "Programa de Trabalho", que saía achatada num `<p>` no lugar da grade, sem falha; e o glifo da última linha, abaixo da caixa enviesada, ficava `VAZIO`. No pior caso agora, uma legenda que o OCR pôs dentro da tabela sai duas vezes.
2. **A perda por palavra repetida da subtração fica declarada** (`alinhamento_texto.py`): o alinhamento não sabe qual ocorrência de uma palavra o nativo explica — uma palavra igual, ou parecida na maioria dos caracteres, sai da sobra mesmo sendo outra ocorrência. A primeira docstring de `explica_alguma_palavra` dizia "visível, não perda"; estava errada. A alternativa sugerida pela revisão, subtrair só o nativo de que o bloco explica a maioria das palavras, foi medida no corpus: 31 blocos do manual sairiam inteiros, duplicando texto (um parágrafo nativo que cobre vários blocos do OCR é lido em minoria por cada um). Recusada.
3. **Bloco de tabela é também o de HTML que começa por `<table>`** (`_e_bloco_de_tabela`): o Surya devolve tabela como `Form` (4 no manual, p.38, 40, 42, 45, todos sobre grade com texto nativo), `TableOfContents` (2, o sumário) e um `SectionHeader` (p.31). Só os `Form` mudam de destino (descartados). O usuário aprovou registrando que perder informação é sempre um risco a mitigar. Eu disse que se perdia o rótulo `Form` transferido ao texto nativo; a segunda revisão mediu que os quatro `Form` não transferiam rótulo nenhum nem deixavam sobra — no corpus nada muda — e que o risco real é o da sobra: o texto que só um `Form` leu numa grade com texto nativo deixa de sair, a perda que o DAN-0006 aceita para `Table`, estendida. Anotado no DAN-0006.
4. **Sobre uma grade com texto e outra sem, o bloco sai inteiro ao lado das duas**, com o texto da grade preenchida duas vezes, em vez de perder em silêncio o que só ele leu da vazia (a opção sem perder texto).
5. **Na Fase 3, tabela com linhas de números diferentes de células ou com `<caption>` fica em HTML** (`_exige_html`): em pipe, o cmark-gfm e o markdown-it descartavam as células a mais da linha longa, e o `<caption>` deixava a pipe-table sem a linha delimitadora. Conferido nos dois renderizadores: todas as células e a legenda aparecem. A grade do parser nunca cai aqui; `validar_serializacao.py` sai idêntico.
6. **O bloco de tabela descartado verifica pela leitura os absorvidos sob ele** (decidido depois que a implementação da decisão 3 mostrou o efeito: eu tinha dito que o Markdown do manual não mudaria, e mudava — 17 marcadores `VAZIO` novos sob os `Form`). Com alguma palavra e com a leitura toda explicada pelo texto nativo sob ele, conta no nativo os absorvidos sob ele — desde a segunda revisão, só os que têm toda detecção de texto sobre esse nativo, e depois da passada dos blocos com falha. Medido: os 34 `VAZIO` sob bloco de tabela descartado no manual (17 sob `Table`, da frente A4, e os 17 dos `Form`) eram todos faixas de imagem nativa de fundo, 565×13 pt, com o texto nativo impresso por cima; ficam 3, os da p.43, onde a leitura do OCR tem "CHECKLIST", que o nativo sob o bloco não tem. Bloco sem palavra não verifica nada (a sobra dele é vazia por definição).

Declarados, sem mudança de código: dois blocos de tabela sobre a mesma grade vazia (o segundo sai inteiro ao lado); moldura grande substituída por um bloco pequeno (o objeto herda a caixa da moldura — a primeira condição de `_corresponde` é permissiva); bloco de tabela cujo HTML começa por `<h2>` transferiria o nível ao nativo que lê (só o bloco sem grade rotula); a grade substituída não deixa rastro de auditoria no objeto; uma tabela do OCR idêntica em duas páginas vira bloco repetido (item 3 da Fase 3), e com um número que acompanha a página sai como contador; a sobra duplicada do sumário da p.2 do manual (`CONTRATOS..... 5`), anterior à frente, porque o pontilhado colado ao número vira um token só.

## Segunda revisão adversarial (2026-12-07), focada nas seis mudanças

Um agente independente, com sondas executadas sobre as 58 páginas reais e páginas montadas, fuzz de 20.000 páginas (nenhuma exceção, nenhuma grade que some, nenhuma grade achatada em `<p>` — eram 626 antes da decisão 1 —, cada falha de bloco uma vez), os casos de `_exige_html` renderizados no cmark-gfm e no markdown-it (thead, tbody, tfoot, `<th>` misturado: pipe completo) e 18 mutantes. Confirmou os números da Parte A1 e a serialização idêntica (manual 1 pipe / 8 HTML, sintético 8 pipe / 6 HTML). Achados, todos aplicados — o corpus sai idêntico com cada um:

- **Grave — a passada da decisão 6 apagava marcadores que não eram dela.** Ela contava qualquer absorvido pendente sob o bloco descartado: um carimbo que ninguém leu, sob uma tabela cuja leitura o nativo explica, sumia sem `VAZIO`; um glifo também sob um bloco em `LOOP` perdia o marcador da falha, contra a decisão da frente A4 ("com texto nativo e absorvidos por baixo, o objeto de falha sai"); e, com a caixa do bloco enviesada para cima (DAN-0011) tocando uma legenda, o "Sim" de uma resposta desenhada era "explicado" pela legenda. A leitura do bloco explicada pelo nativo não prova que o que está por baixo foi lido. Corrigido com duas guardas medidas pela revisão: a passada vem depois da dos blocos com falha, e só conta o absorvido cuja detecção de texto registrada (o `ConflitoRegistrado` visual de texto da fusão da Fase 1) cai toda sobre o texto nativo sob o bloco — o texto que o detector viu nele é o nativo (`_texto_visto_e_o_nativo`). As 31 faixas do manual satisfazem a guarda. Limite declarado: uma detecção de linha que cubra o nativo e o carimbo na mesma linha passa.
- **Médio — a reivindicação prévia da decisão 1 levava, pelo centro, um grupo vetorial que cobre a página** (a tabela herdava a caixa dele). Agora só o que está contido na grade, com o piso de ruído. Continua o caso de uma grade grande substituída por um bloco pequeno que lê só parte dela (a primeira condição de `_corresponde` é permissiva) — declarado.
- **Médio — a decisão 3 registrava a perda errada** (o rótulo `Form`; ver a decisão 3 acima). Corrigido no DAN-0006 e no teste; a perda possível da sobra de um bloco de tabela descartado vai à decisão do usuário.
- **Menor — sobre grades mistas, um formulário em branco duplicava a tabela inteira.** Agora o bloco misto é descartado quando o texto das células explica a leitura inteira (não há o que perder).
- **Menor — texto nativo dentro da grade substituída, mas fora de célula** (o que atravessa uma divisória dentro de uma palavra), sai também como parágrafo: declarado (subtraí-lo devolveria a perda que a decisão 1 removeu).
- **Menor — a verificação conta a maioria dos absorvidos em texto nativo consumido por célula**, que não sai (20 dos 31 no manual); é o mesmo representante da sobra vazia de qualquer bloco (o primeiro nativo fora de célula, senão o primeiro). Teste novo fixa a escolha.
- **Anterior às mudanças — célula só de pontuação contava como texto:** uma grade cujo único texto nativo é "–" descartava o bloco, e a tabela inteira sumia. Agora "com texto" é ter palavra (`tem_palavra`); nenhuma grade do corpus muda.
- **Documentação:** números corrigidos (31 dos 34, não 25; sob `Table`, 14 verificados e 3 na p.43, não 8 e 9; os 17 dos `Form` só existiram por causa da decisão 3, e contra o estado de 2026-12-01 a queda é de 17 para 3); o contador da Parte A1 passou a contar todo bloco de tabela descartado, não só `Table`; a ressalva de `_exige_html` (a grade do parser sem mescla nunca cai ali). Declarados: HTML malformado (`<tr>`/`<td>` sem fechar, `<colgroup>`) e falsos negativos de `_e_bloco_de_tabela` (comentário, `<p>` ou BOM antes do `<table>`), com consequência visível.
- **Mutantes:** dos 18, sobreviviam quatro lacunas de teste (pré-passada por sobreposição, passada sem a guarda `tem_palavra`, passada depois das falhas, representante) e dois equivalentes (`inteiro` pela invariante, `recursive=False`). Testes novos para as lacunas e para as correções; conferidos mortos, com um canário: pré-passada pelo centro, sem `tem_palavra`, sem a guarda da detecção, detecção por "alguma" em vez de "toda", representante = primeiro, misto sem checar a sobra, célula com texto por qualquer caractere.

## Decisão 7 (usuário, 2026-12-07): a sobra do bloco de tabela descartado sai como texto de OCR

Da segunda revisão: o texto que só um bloco de tabela descartado leu numa grade com texto nativo — a sobra dele contra o nativo — sumia sem falha. Era a perda que o DAN-0006 aceitava para `Table`, e a decisão 3 a estendia a `Form` e `TableOfContents`. O usuário escolheu ruído visível no lugar da perda silenciosa: a sobra sai como texto de OCR, num `<p>`, com o rótulo do bloco, como a de qualquer bloco, e reivindica os absorvidos sob ele (bbox da união deles, ou a do bloco sem nenhum); nunca o `<table>` inteiro, que repetiria as células, e nunca rótulo transferido. Sem sobra, a verificação da decisão 6 segue igual. No corpus, um caso: o `Table` da p.43 do manual, cuja sobra é "CHECKLIST", do título da tabela — sai um `<p>CHECKLIST</p>` de OCR, e os 3 `VAZIO` sob o bloco passam a ser dele. A ligação p.43→44 do item 6 da Fase 3 continua (6 linhas repetidas): o objeto fica dentro da faixa da tabela, não entre os trechos. Montado: o `Form` que lê a linha "Assinatura | Maria Souza", que só o OCR viu, sai com `<p>Assinatura Maria Souza</p>`. O que fica: a sobra sai achatada, uma grafia diferente entre o OCR e o nativo pode virar parágrafo espúrio, e a perda por palavra repetida da subtração vale também aqui. Testes novos (a sobra sai com o absorvido; o caso do `Form`; o escape), conferidos com mutantes: sobra que não sai, que sai como o HTML inteiro, que não reivindica os absorvidos, sem escape — todos mortos.

## Resultado

- **Parte A1** (abaixo), com o OCR real gravado: DO 241 → 243 objetos, 3.737 → 4.896 palavras de OCR (os cinco blocos de tabela: 792 + 235 + 92 + 33 + 7), as três grades da p.3 substituídas; manual 820 → 798 objetos, 51 → 30 `VAZIO` (os 21 sob `Table` a zero: os 4 do quadro da p.41 lidos por ele, 14 verificados pela leitura dos blocos descartados, os 3 da p.43 reivindicados pela sobra "CHECKLIST"), 333 → 328 palavras de OCR (as duas duplicatas da p.47 saem, "CHECKLIST" entra), nenhum objeto de OCR na p.47; PDF de 5 páginas igual.
- **Ordem de leitura do DO** (`validar_ordem_leitura.py do`, cache versionado `do_fase2_ocr_gravado_a1.pkl`): 0/55, 0/21, 261/2145, 1/4005, 0/153 pares fora da ordem do OCR — antes 0/55, 0/10, 252/1953, 1/4005, 0/153; os 9 pares a mais da p.3 são a "Relação dos Produtos" antes do expediente que o OCR lê antes da coluna direita.
- **`validar_continuidade_tabela.py --ocr-real`:** a ligação p.43→44 do manual igual, com 6 linhas de cabeçalho repetidas.
- **`validar_serializacao.py`:** idêntico (nenhuma tabela muda de pipe para HTML).
- **Parte A4:** na página montada, o bloco `Table` sem grade passa a ser conteúdo e o glifo sob ele deixa de ser `VAZIO`; no corpus real, os `VAZIO` sob `Table` do manual caem de 17 para 0.
- **Suíte:** 736/736; golden-files das Fases 1 e 2 intactos.

## Saída do script — Parte A1

```text
==============================================================================
PARTE A1 — bloco Table do OCR sem grade nossa vira conteúdo (reconciliação, item 5 da Fase 2)
==============================================================================
(1) Os blocos de tabela do OCR real (rótulo `Table` ou HTML que começa por `<table>`) e a decisão de cada
    um (grade que ele lê, com a folga das duas
    condições do critério — centro do bloco na envoltória / centro da envoltória no bloco):
  do p.2 Table (20, 148, 569, 535), 792 palavras: grade nenhuma; 0 texto(s) nativo(s) sob ele (0 lido(s)), 1 absorvido(s) → BLOCO COMO OS OUTROS
  do p.2 Table (21, 555, 563, 728), 235 palavras: grade nenhuma; 0 texto(s) nativo(s) sob ele (0 lido(s)), 1 absorvido(s) → BLOCO COMO OS OUTROS
  do p.3 Table (29, 357, 298, 505), 92 palavras: grade 23×37 com 0 célula(s) com texto (folga +70.7 / +72.9 pt); 0 texto(s) nativo(s) sob ele (0 lido(s)), 2 absorvido(s) → SUBSTITUI 1 GRADE(S), INTEIRO
  do p.3 Table (29, 519, 298, 571), 33 palavras: grade 8×12 com 0 célula(s) com texto (folga +24.9 / +26.0 pt); 0 texto(s) nativo(s) sob ele (0 lido(s)), 0 absorvido(s) → SUBSTITUI 1 GRADE(S), INTEIRO
  do p.3 Table (341, 135, 573, 152), 7 palavras: grade 2×3 com 0 célula(s) com texto (folga -1.8 / +0.7 pt); 0 texto(s) nativo(s) sob ele (0 lido(s)), 0 absorvido(s) → SUBSTITUI 1 GRADE(S), INTEIRO
  manual p.2 TableOfContents (100, 89, 524, 728), 239 palavras: grade nenhuma; 31 texto(s) nativo(s) sob ele (28 lido(s)), 4 absorvido(s) → BLOCO COMO OS OUTROS
  manual p.3 TableOfContents (99, 47, 526, 124), 27 palavras: grade nenhuma; 4 texto(s) nativo(s) sob ele (4 lido(s)), 6 absorvido(s) → BLOCO COMO OS OUTROS
  manual p.31 SectionHeader (231, 368, 394, 382), 4 palavras: grade nenhuma; 1 texto(s) nativo(s) sob ele (1 lido(s)), 1 absorvido(s) → BLOCO COMO OS OUTROS
  manual p.37 Table (157, 407, 461, 482), 12 palavras: grade 5×3 com 7 célula(s) com texto (folga +34.6 / +35.5 pt); 5 texto(s) nativo(s) sob ele (5 lido(s)), 0 absorvido(s) → DESCARTADO
  manual p.38 Form (54, 68, 570, 484), 87 palavras: grade 28×3 com 26 célula(s) com texto (folga +201.4 / +204.7 pt); 24 texto(s) nativo(s) sob ele (24 lido(s)), 5 absorvido(s) → DESCARTADO
  manual p.40 Form (37, 67, 573, 475), 243 palavras: grade 21×7 com 18 célula(s) com texto (folga +196.6 / +200.3 pt); 11 texto(s) nativo(s) sob ele (11 lido(s)), 5 absorvido(s) → DESCARTADO
  manual p.41 Table (44, 67, 571, 113), 10 palavras: grade nenhuma; 3 texto(s) nativo(s) sob ele (3 lido(s)), 4 absorvido(s) → BLOCO COMO OS OUTROS
  manual p.41 Table (44, 164, 571, 359), 14 palavras: grade 10×2 com 10 célula(s) com texto (folga +92.2 / +93.8 pt); 6 texto(s) nativo(s) sob ele (6 lido(s)), 0 absorvido(s) → DESCARTADO
  manual p.42 Form (46, 82, 574, 295), 32 palavras: grade 14×5 com 16 célula(s) com texto (folga +108.4 / +104.2 pt); 12 texto(s) nativo(s) sob ele (11 lido(s)), 4 absorvido(s) → DESCARTADO
  manual p.43 Table (97, 86, 522, 711), 370 palavras: grade 27×4 com 52 célula(s) com texto (folga +207.2 / +209.7 pt); 26 texto(s) nativo(s) sob ele (25 lido(s)), 4 absorvido(s) → DESCARTADO
  manual p.44 Table (99, 46, 522, 577), 269 palavras: grade 24×4 com 46 célula(s) com texto (folga +207.8 / +209.7 pt); 22 texto(s) nativo(s) sob ele (21 lido(s)), 7 absorvido(s) → DESCARTADO
  manual p.45 Form (99, 70, 522, 364), 172 palavras: grade 15×7 com 29 célula(s) com texto (folga +140.4 / +142.9 pt); 16 texto(s) nativo(s) sob ele (16 lido(s)), 4 absorvido(s) → DESCARTADO
  manual p.46 Table (76, 91, 545, 359), 150 palavras: grade 15×4 com 28 célula(s) com texto (folga +126.9 / +129.7 pt); 12 texto(s) nativo(s) sob ele (12 lido(s)), 3 absorvido(s) → DESCARTADO
  manual p.47 Table (8, 230, 748, 428), 64 palavras: grade 13×13 com 35 célula(s) com texto (folga +98.7 / +82.3 pt); 12 texto(s) nativo(s) sob ele (11 lido(s)), 6 absorvido(s) → DESCARTADO

(2) Totais por documento, com o OCR real e a Fase 1 de produção:
    DO_paginas_teste.pdf: 243 objetos; 10 VAZIO (0 sob bloco de tabela descartado); 0 grade(s); 5 tabela(s) do OCR; 4896 palavras de OCR
    Manual CGM - Gestão e Fisc de Contratos 2023.pdf: 798 objetos; 30 VAZIO (0 sob bloco de tabela descartado); 10 grade(s); 0 tabela(s) do OCR; 328 palavras de OCR
    Cinco_Pag_teste_inicial..pdf: 91 objetos; 5 VAZIO (0 sob bloco de tabela descartado); 0 grade(s); 0 tabela(s) do OCR; 1184 palavras de OCR

(3) Diário Oficial: as tabelas do OCR no Markdown (item 7 da Fase 3, primeiras linhas) e a ordem de leitura
    (item 5 da Fase 3) contra a ordem dos blocos do OCR, por página:

  p.1: 18 nós, 0/55 pares fora da ordem do OCR

  p.2: 7 nós, 0/21 pares fora da ordem do OCR
    tabela do OCR (20, 148, 569, 535), origem visual, 0 glifo(s); Markdown com 2 linha(s):
      | Prefeito Eduardo Cavaliere<br>Gabinete do Prefeito Fernando dos Santos Dionisio<br>Coordenador Especial do Gabinete do Prefeito Fernando de Menezes  …
      | --- | --- | --- |
    tabela do OCR (21, 555, 563, 728), origem visual, 0 glifo(s); Markdown com 22 linha(s):
      | Leis Promulgadas..... | Secretaria Municipal da Pessoa com Deficiência..... | 53 |
      | --- | --- | --- |
      | Leis Sancionadas e Vetos..... | Secretaria Municipal de Meio Ambiente e Clima..... | 53 |
      | Atos do Poder Executivo..... | Secretaria Municipal de Esportes..... | 53 |
      | Atos do Prefeito..... | Secretaria Municipal de Habitação..... | 53 |
      | Despachos do Prefeito..... | Secretaria Municipal de Ciência, Tecnologia e Inovação..... | 53 |

  p.3: 67 nós, 261/2145 pares fora da ordem do OCR
    tabela do OCR (33, 360, 298, 504), origem nativo, 0 glifo(s); Markdown com 19 linha(s):
      <table border="1"> <thead>
      <tr> <th colspan="7"></th> <th colspan="2">Em R$</th> </tr>
      <tr> <th colspan="7"></th> <th colspan="2">Em R$</th> </tr>
      <tr> <th colspan="7"></th> <th colspan="2">Em R$</th> </tr>
      <tr> <th>Programa de Trabalho</th> <th>Esfera</th> <th>Lei</th> <th>Categoria</th> <th>Grupo</th> <th>Modalidade</th> <th>Elemento</th> <th>Acréscimo< …
      </thead> <tbody>
    tabela do OCR (33, 520, 298, 570), origem nativo, 0 glifo(s); Markdown com 10 linha(s):
      <table border="1"> <thead>
      <tr> <th colspan="4"></th> <th colspan="2">Em R$</th> </tr>
      <tr> <th colspan="4"></th> <th colspan="2">Em R$</th> </tr>
      <tr> <th>Programa de Trabalho</th> <th>Produto</th> <th>Acréscimo</th> <th>Cancelamento</th> </tr>
      </thead> <tbody>
      <tr> <td>10.3001.30001.13.392.0631.2961</td> <td>5229</td> <td>666.132,25</td> <td>-</td> </tr>
    tabela do OCR (309, 145, 575, 158), origem nativo, 0 glifo(s); Markdown com 3 linha(s):
      | Relação dos Produtos |
      | --- |
      | 5229 - EVENTO APOIADO |

  p.4: 92 nós, 1/4005 pares fora da ordem do OCR

  p.5: 23 nós, 0/153 pares fora da ordem do OCR

(4) Manual: o quadro de uma coluna da p.41 e a região órfã da p.47 (objetos no alto da p.41; de OCR na p.47):
    p.41 (26, 1): -, rótulo None, 0 glifo(s), 0 palavras ''
    p.41 (26, 14): ocr, rótulo PageHeader, 4 glifo(s), 7 palavras 'MANUAL DE  GESTÃO E FISCALIZAÇÃO DE CONTRATOS'
    p.41 (287, 54): nativa, rótulo SectionHeader, 1 glifo(s), 2 palavras 'ANEXO E'
    p.41 (179, 76): nativa, rótulo Table, 4 glifo(s), 5 palavras 'SOLICITAÇÃO DE ESCLARECIMENTOS E PROVIDÊNCIAS'
    p.41 (52, 90): nativa, rótulo Table, 0 glifo(s), 2 palavras 'Contrato nº:'
    p.41 (52, 105): nativa, rótulo Table, 0 glifo(s), 3 palavras 'Processo de contratação:'
    p.47: 0 objeto(s) de OCR []

(5) Regra de reivindicação: absorvidos em que o primeiro bloco na ordem do OCR (mantida) e o de maior
    fração contida (da anatomia, recusada) divergem: {'do': 138, 'manual': 82, 'cinco': 16}

(6) Página montada com as regras sem caso no corpus, até o Markdown (itens 5, 7, 8 e 10 da Fase 3):
    no alto, três grades com um `Table` cada: vazia com tabela lida (substitui; a caixa do bloco encosta numa
    legenda nativa com palavras em comum, que não é subtraída), vazia com tabela sem palavra
    (fica), com texto nativo (descartado; o que só ele leu sai como sobra, com o glifo sob ele); no meio, um `Table` e um título do OCR
    sobre texto nativo que eles não leem (saem inteiros), um `Table` que lê parte do nativo (sobra achatada) e
    um sobre a grade não reconstruível (conteúdo ao lado do marcador); embaixo, dois `Table` sobre a mesma
    grade vazia (a grade vai ao primeiro); à direita, um `Table` sobre uma grade com texto e outra sem (sai
    inteiro, ao lado das duas); e um `Form` com HTML de tabela sobre uma grade vazia (substitui).
      objeto (320, 140, 580, 200), 0 glifo(s), rótulo None: *[Conteúdo não extraído — erro da ferramenta: grade de tabela não reconstruível a partir dos traços vetoriais]*
        ERRO_FERRAMENTA, tentativas 1; mensagem: grade de tabela não reconstruível a partir dos traços vetoriais
      objeto (20, 20, 180, 60), ocr, rótulo Table: <table><tr><td>Programa</td><td>Valor</td></tr><tr><td>10.3001</td><td>666.132,25</td></tr></table>
      objeto (20, 70, 280, 105), ocr, rótulo Table: <table><tr><td>Anexo</td><td>Quantidade</td></tr><tr><td>II</td><td>12</td></tr></table>
      objeto (320, 70, 580, 103), ocr, rótulo SectionHeader: <h2>2. ENCERRAMENTO</h2>
      objeto (20, 140, 280, 180), ocr, rótulo Table: <p>10.3001 666.132,25</p>
      objeto (320, 140, 580, 200), ocr, rótulo Table: <table><tr><td>Total</td><td>12</td></tr></table>
      objeto (20, 220, 280, 280), ocr, rótulo Table: <table><tr><td>Primeira metade</td></tr></table>
      objeto (20, 245, 280, 285), ocr, rótulo Table: <table><tr><td>Segunda metade</td></tr></table>
      objeto (318, 215, 582, 287), ocr, rótulo Table: <table><tr><td>Programa</td><td>Valor</td></tr><tr><td>10.3001</td><td>666.132,25</td></tr></table>
      objeto (20, 300, 280, 340), ocr, rótulo Form: <table><tr><td>Nome:</td><td>Fulano</td></tr></table>
      objeto (520, 45, 540, 55), ocr, rótulo Table: <p>Programa Valor 10.3001 666.132,25</p>
      objeto (20, 8, 180, 16), nativa, rótulo None: <p>Quadro de Programa e Valor</p>
      objeto (20, 100, 280, 115), nativa, rótulo None: <p>Texto nativo vizinho</p>
      objeto (320, 100, 580, 115), nativa, rótulo None: <p>Texto nativo à direita</p>
      objeto (20, 140, 280, 152), nativa, rótulo Table: <p>Programa Valor</p>
      lista do documento: 1 falha(s), 1 distinta(s); 0 sem objeto: []
      grade (220, 20, 380, 60): ['L00: [0] | [1]', 'L01: [0] | [1]']
      grade (420, 20, 580, 60): ['L00: [0] Item | [1]', 'L01: [0] | [1]']
      grade (320, 220, 580, 260): ['L00: [0] Programa | [1]', 'L01: [0] | [1]']
      grade (320, 265, 580, 285): ['L00: [0] | [1]', 'L01: [0] | [1]']

----- página 1 (índice 0): 19 nó(s), toda_ocr=False

Quadro de Programa e Valor

*(texto extraído via OCR)*

| Programa | Valor |
| --- | --- |
| 10.3001 | 666.132,25 |

|  |  |
| --- | --- |
|  |  |

*(texto extraído via OCR)*

| Anexo | Quantidade |
| --- | --- |
| II | 12 |

Texto nativo vizinho

Programa Valor

*(texto extraído via OCR)*

10.3001 666.132,25

*(texto extraído via OCR)*

| Primeira metade |
| --- |

*(texto extraído via OCR)*

| Segunda metade |
| --- |

*(texto extraído via OCR)*

| Nome: | Fulano |
| --- | --- |

| Item |  |
| --- | --- |
|  |  |

*(texto extraído via OCR)*

Programa Valor 10.3001 666.132,25

*(texto extraído via OCR)*

## 2. ENCERRAMENTO

Texto nativo à direita

*[Conteúdo não extraído — erro da ferramenta: grade de tabela não reconstruível a partir dos traços vetoriais]*

*(texto extraído via OCR)*

| Total | 12 |
| --- | --- |

*(texto extraído via OCR)*

| Programa | Valor |
| --- | --- |
| 10.3001 | 666.132,25 |

| Programa |  |
| --- | --- |
|  |  |

|  |  |
| --- | --- |
|  |  |
```
