# Validação do item 6 da Fase 3 (continuidade de tabela entre páginas) contra o manual real e o sintético

**Datas:** prática levantada, protótipo e medições em 2026-10-26; módulo de produção, revisão por dois agentes independentes e revalidação em 2026-10-27. **Artefato de inspeção, não golden-file.** Páginas contadas de 1; o script imprime também os índices a partir de 0. Medição com o pipeline sem modelo (abaixo); a exclusão por `PageHeader` e por descrição de VLM vem das validações da Fase 2 e dos testes unitários, não desta medição.

## O que foi validado

`fase3/continuidade_tabela.py::detectar_continuidade_tabelas(paginas_ordenadas, blocos_repetidos=())` — o Ramo 3 do grill-me da Fase 3 (continuidade de conteúdo entre páginas: parágrafo adiado no DAN-0007, tabela tratada aqui), implementado no item 6. Recebe as páginas do corpo já sem cabeçalho/rodapé repetido (item 3 da Fase 3) e em ordem de leitura (item 5 da Fase 3), e liga a última tabela de uma página à primeira da seguinte quando as duas são trechos de uma mesma tabela cortada pela quebra de página. Quatro verificações, nesta ordem, sem constante nova:

1. **nada que a serialização emita como texto entre os trechos** — texto nativo ou de OCR fora dos rótulos `PageHeader`/`PageFooter`, ou objeto com falha registrada, cujo centro vertical fique abaixo da envoltória exata da tabela anterior ou acima da envoltória da continuação, na mesma faixa horizontal;
2. **mesma estrutura** — mesmo número de colunas e mesmas larguras de coluna, dentro do piso de ruído de 0,1 pt;
3. **cabeçalho repetido** — linhas iniciais da continuação idênticas às da anterior, célula a célula; linha vazia no fim da corrida não é reivindicada; o corte nunca cai dentro de célula mesclada;
4. **regra da cópia** — continuação inteira repetindo a anterior, com conteúdo até a última linha, é cópia, não continuação: sem ligação.

As três revisões ao texto do Ramo 3 (verificação 1 nova; larguras em vez de "fronteiras alinhadas"; comparação exata em vez de `difflib`) foram aprovadas pelo usuário em 2026-10-27, com a regra da cópia nas palavras dele: "Se todas as linhas da tabela da página seguinte forem reconhecidas como repetição do cabeçalho anterior e a última linha contiver dados, trate a tabela como uma cópia, não como continuação." Os refinamentos da revisão adversarial (última seção) vieram depois da aprovação e estão marcados como tal.

## Como

`uv run scripts/validar_continuidade_tabela.py` — pipeline sem modelo algum: Fase 1 só com a introspecção nativa (sem o detector do Surya: tabela e texto nativo não dependem dele; as imagens ficam `contem_texto=False`), classificação e reconstrução de tabela da Fase 2, reconciliação com um resultado de OCR vazio (as células recebem o texto nativo, exatamente como em produção — DAN-0006), item 3 e item 5 da Fase 3, e então o item 6, duas vezes: sem e com os blocos repetidos do item 3 devolvidos à verificação 1. O script repete as verificações do módulo par a par para imprimir o motivo de cada decisão, e confere que a explicação e o módulo concordam.

## Prática consultada antes de desenhar

| Quem | Como decide a continuação | Observação |
|---|---|---|
| Microsoft, heurística para o Azure Document Intelligence (blog da comunidade, abril de 2024; código em microsoft/Form-Recognizer-Toolkit) | páginas adjacentes; só cabeçalho, rodapé ou número de página entre as duas tabelas; mesmo número de colunas; cabeçalho repetido removido antes de concatenar | sem limiar numérico; a mais próxima do Ramo 3 |
| Marker, `marker/processors/llm/llm_table_merge.py` | páginas consecutivas, a maior das duas tabelas com mais de 60% da altura da página, uma só tabela numa das páginas, diferença de colunas menor que 2 ou de linhas menor que 5; depois um LLM decide | seis constantes numéricas |
| PubTables-v2, arXiv 2512.10888 (dezembro de 2025) | classificador treinado para "a última tabela da página continua na seguinte?"; funde quando o número de colunas coincide | F1 0,99 no próprio dataset |
| super.AI, LlamaParse (`merge_continued_tables`), Tensorlake, Unstructured | número de colunas igual; os três últimos entregam a decisão a um modelo | proprietários |
| Docling | não funde; issues 2976 e 2060 abertas em outubro de 2026 | |

Nenhum compara largura de coluna nem o cabeçalho de forma exata, porque todos trabalham com bbox estimada por modelo. Aqui as fronteiras vêm do parser da Fase 2, exatas até o piso de ruído.

## Manual real (48 páginas): 8 pares com tabela nas duas páginas, 1 ligação

Pipeline inteiro em 6,5 s. Nenhum bloco repetido (o manual não tem cabeçalho/rodapé em texto nativo; o logotipo é imagem e, sem OCR, fica sem conteúdo), então devolver os blocos do item 3 à verificação não muda nada aqui.

| Par | Tabelas | Decisão | Motivo |
|---|---|---|---|
| p.37→38 | 5×3 → 40×3 | não liga | "Fiscal Setorial" abaixo da primeira (e "ANEXO B" acima da segunda; as larguras também diferem: 97,7/131,5/71,5 pt contra 100,6/196,3/209,8) |
| p.40→41 | 21×7 → 10×2 | não liga | "ANEXO E", "SOLICITAÇÃO DE ESCLARECIMENTOS…" e mais três textos acima da segunda |
| p.41→42 | 10×2 → 14×5 | não liga | "ANEXO F" acima da segunda |
| p.42→43 | 14×5 → 31×4 | não liga | "ANEXO G – CHECKLISTS" e "G1 – CONTRATO APOIO OPERACIONAL (EXEMPLO)" acima da segunda |
| **p.43→44** | **31×4 → 32×4** | **liga, 5 linhas de cabeçalho repetidas** | larguras idênticas (desvio 0,0 pt); nada abaixo da primeira nem acima da segunda |
| p.44→45 | 32×4 → 15×7 | não liga | "Data: Revisado por:" abaixo da primeira |
| p.45→46 | 15×7 → 20×4 | não liga | "Preenchido por: Data: Revisado por:" abaixo da primeira |
| p.46→47 | 20×4 → 14×13 | não liga | "Preenchido por: Data: Revisado…" abaixo da primeira |

No manual, a verificação de estrutura sozinha já rejeitaria os sete pares (número de colunas ou larguras diferentes); a verificação 1 decide antes, pelo mesmo resultado. Ela só é necessária entre tabelas de mesmo modelo com legenda entre elas — caso 4 do sintético. A inflação da bbox da Fase 1 sobre a envoltória da grade (DAN-0003) é de até 0,5 pt nas tabelas do manual, menos na p.47 (16 pt à direita, a região órfã do "D" de "Dezembro"); a verificação usa a envoltória exata das células.

A ligação encontrada é o checklist G1 do Anexo G, cortado pelo Word entre as páginas 43 e 44, com as cinco linhas de cabeçalho repetidas no topo da página 44:

| Linha | Conteúdo na página 44 (idêntico ao da 43) |
|---|---|
| 0 | CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL (célula mesclada) |
| 1 | Processo de contratação: |
| 2 | Favorecido: |
| 3 | Mês de competência: |
| 4 | "Item Procedimento de verificação Sim/Não/NA Observação", num bloco só, caído na segunda célula (ver "Achados para a Fase 2") |

A linha 5 da página 44 ("3.4 Os uniformes estão limpos…") é a primeira que difere da linha 5 da página 43 ("1 Início dos serviços"), e a corrida para ali. Na serialização (item 8 da Fase 3), as linhas 0–4 da página 44 serão descartadas e as demais anexadas à tabela da página 43.

Textos que atravessam duas células ("2.9 Os pedidos de substituição…", "1 Início dos serviços") ficam soltos dentro da bbox da tabela e vêm depois dela na ordem de leitura — foi o que decidiu a verificação 1 ser geométrica (centro vertical fora da grade), e não "nada depois da tabela na ordem": com a leitura por ordem, o par p.43→44 não ligaria. O título "G1 – CONTRATO APOIO OPERACIONAL (EXEMPLO)" fica a 1,8 pt da tabela da p.43: a caixa de texto do PyMuPDF chega perto da borda, e por isso a regra olha o centro do objeto, não a caixa inteira.

## Sintético de tabela continuada (`tests/fixtures/gerar_pdf_tabela_continuada.py`, 23 páginas, 11 casos)

Todas as páginas têm tabela, então os 22 pares consecutivos são candidatos; os pares entre casos não ligam porque o título "Caso N" fica acima da tabela seguinte (ou um parágrafo abaixo da anterior). O rodapé "Página 18"/"Página 19" do caso 9 virou bloco repetido no item 3 (contador que avança com a página) e saiu do corpo antes da verificação 1. 0,7 s para o PDF inteiro.

| Caso | Páginas | O que exercita | Esperado | Obtido |
|---|---|---|---|---|
| 1 | 1→2 | cabeçalho repetido: título mesclado + rótulos | liga, 2 | liga, 2 |
| 2 | 3→4 | continuação sem cabeçalho repetido | liga, 0 | liga, 0 |
| 3 | 5→6→7 | cadeia de três páginas | liga, 1 e liga, 1 | liga, 1 e liga, 1 |
| 4 | 8→9 | legenda "Tabela 2 -…" entre duas tabelas de mesma estrutura | não liga | não liga (texto acima) |
| 5 | 10→11 | o mesmo formulário, mesmo conteúdo, duas vezes | não liga | não liga (cópia) |
| 6 | 12→13 | mesmo modelo, conteúdo diferente, nada entre as tabelas | não liga seria o certo | **liga, 2 — limitação declarada** |
| 7 | 14→15 | margens espelhadas: continuação 1 cm à esquerda | liga, 2 | liga, 2 |
| 8 | 16→17 | mesmas colunas, larguras diferentes | não liga | não liga (estrutura) |
| 9 | 18→19 | banner (imagem) no topo da seguinte; rodapé numerado nas duas | liga, 1 | liga, 1 |
| 10 | 20→21 | tabela na coluna esquerda; texto na coluna direita nas duas páginas, com um parágrafo da direita inteiramente abaixo da tabela | liga, 1 | liga, 1 (com o filtro de faixa horizontal desligado, não liga — confirmado) |
| 11 | 22→23 | formulário em branco cortado: cabeçalho repetido, linhas vazias | liga, 2 | liga, 2 |

21 dos 22 pares como esperado; o 22º é o caso 6, a limitação registrada na docstring do módulo (só o conteúdo — numeração que recomeça — distingue, e decidir por conteúdo é a categoria que o DAN-0007 adia). Com os blocos repetidos do item 3 devolvidos à verificação 1, o caso 9 deixa de ligar: sem OCR o rodapé "Página 18" não tem o rótulo `PageFooter` que o excluiria. É a troca que o parâmetro `blocos_repetidos` oferece ao orquestrador (item 11 da Fase 3): em produção, com OCR, cabeçalho e rodapé chegam rotulados e seguem não bloqueando, e um título numerado na mesma posição ("Quadro 1", "Quadro 2"), que o item 3 agrupa como contador, passa a separar duas tabelas de mesmo modelo.

## Revisão adversarial (2026-10-27)

Dois agentes independentes antes de fechar o item — um de conformidade com o desenho e contraexemplos geométricos (todos rodados), outro de documentação, sintético e script. 28 achados, nenhum grave.

Aplicados no código (cada um reversível ao desenho aprovado): cabeçalho com `rowspan` atravessando a fronteira do cabeçalho era cortado ao meio — uma linha passa a ter conteúdo quando alguma célula com texto a cobre, e o corte recua até a âncora de uma célula mesclada; a verificação 1 usava a bbox do objeto da Fase 1, inflável por decoração fundida (DAN-0003) — passou à envoltória exata das células; "abaixo"/"acima" pela caixa inteira deixava passar uma legenda que invade a borda por fração de ponto — passou ao centro vertical; objeto com falha registrada não bloqueava — passa a bloquear (a serialização emite um marcador no lugar dele, e o detector viu texto ali; inversão de um ponto do desenho aprovado); título numerado na mesma posição removido pelo item 3 ligava duas tabelas distintas — `blocos_repetidos` opcional devolve as ocorrências à verificação; arestas de célula a menos que o piso uma da outra são colapsadas; `ContinuidadeTabela` com igualdade por identidade (`eq=False`), hasheável; guarda para estrutura sem linhas; caso 10 do sintético redesenhado para depender do filtro de faixa horizontal; `falhas` checado explicitamente em `e_texto_de_corpo`.

Declarados como limitação, sem correção (não há regra sem constante): tabelas lado a lado na mesma página (a última na ordem de leitura é a da direita); continuação só com as linhas do cabeçalho é cópia; "entre os trechos" é geométrico, não por ordem de leitura; linha de dados idêntica logo após o cabeçalho é descartada.

Documentação: Marker tem seis constantes numéricas, não sete, e aceita diferença de linhas menor que 5; as condições de medição (pipeline sem modelo) passaram à docstring; frases de lembrete em toda citação de item ou ramo; meia-risca trocada por hífen no sintético (a fonte `helv` do PyMuPDF não a codifica, saía "?" no PDF); redação.

Registrado para a Fase 2: `fase2/reconciliacao.py::_normalizar_para_html` não escapa `<`, `>` e `&` do texto nativo ao embrulhá-lo em `<p>` (um "Valor < 5" vira tag para quem tira as tags, no item 3 e aqui). Entra na reabertura do item 5 da Fase 2.

Testes do módulo: 29 → 46 (rowspan e colspan isolados, cabeçalho com rowspan, corte que nunca cai em célula mesclada, envoltória exata nas duas direções, blocos do item 3 com e sem rótulo de margem, transcrição de imagem conta como texto, falha com e sem conteúdo, fronteira do piso no centro e na faixa horizontal, arestas colapsadas, estrutura sem células, cópia do começo, continuação só com cabeçalho, lado a lado, identidade da ligação).

## Achados para a Fase 2 (reconciliação, item 5 da Fase 2)

- **Linha de rótulos fundida numa célula só.** O PyMuPDF devolve os rótulos de coluna de uma mesma linha de base como um bloco único ("Item Procedimento de verificação Sim/Não/NA Observação" no manual; "Item Descrição Valor" no sintético). A reconciliação põe o bloco inteiro na célula que contém 60% dele (a mais larga) e deixa as outras vazias; quando nenhuma célula contém 60%, o bloco fica solto dentro da tabela. Não afeta o item 6 (a comparação é linha a linha, igual nos dois trechos), mas afeta a serialização da célula. **Decisão do usuário (2026-10-27): entra no escopo da reabertura do item 5 da Fase 2, agendada antes do item 11 da Fase 3** (DAN-0006).
- Mesma família: itens cujo número e descrição formam um bloco só ("2.9 Os pedidos de substituição…") atravessam a coluna "Item" e a coluna "Procedimento" e ficam soltos, emitidos depois da tabela na ordem de leitura.
- `<`, `>` e `&` não escapados em `_normalizar_para_html` (achado da revisão, acima).

## Limitações do item 6 (erro visível, nunca perda)

- Tabelas de mesmo modelo, conteúdo diferente, nada entre elas: ligadas (caso 6).
- Duas cópias em branco de um formulário em páginas consecutivas: ligadas (linha vazia não é evidência de cópia).
- Linha de dados idêntica, célula a célula, à linha de mesma posição da anterior, logo depois do cabeçalho: descartada como cabeçalho.
- Legenda, nota, "continua na próxima página" ou toco de falha sob o primeiro trecho: não liga.
- Linha cortada ao meio pela página: duas linhas. Gerador que reajusta largura por página: não liga.
- Tabelas lado a lado: a última na ordem de leitura é a da direita. Continuação só com cabeçalho: cópia.
- Sem `blocos_repetidos`, título numerado na mesma posição removido pelo item 3 não é visto.
- Só tabela com `EstruturaTabela` (grade vetorial) é candidata; tabela que a reabertura do DAN-0006 emitir como HTML do OCR fica fora. O Diário Oficial de teste, por isso, não tem candidato.

## Com OCR real (2026-11-16)

`uv run scripts/validar_continuidade_tabela.py --ocr-real`: o manual inteiro com a Fase 1 de produção (`mapear_geometria`, detector do Surya em CPU) e o OCR real de cada página, rodado na máquina canônica com a configuração de produção e gravado por `scripts/coletar_ocr_real.py` (`docs/validacao/ocr_real/manual.json`), traduzido por `ocr_pagina` e reconciliado como em produção; 650 s, quase todo da Fase 1.

- **A ligação p.43→44 se mantém**, a única do manual, com **6** linhas de cabeçalho repetidas — as cinco originais mais "1 Início dos serviços", a mesma contagem da frente B da reabertura da Fase 2 (sombreado não é fronteira, 2026-11-05).
- **O cabeçalho de página não bloqueia:** o OCR rotula o cabeçalho "MANUAL DE GESTÃO E FISCALIZAÇÃO DE CONTRATOS" e o item 3 o agrupa como bloco repetido (1 bloco no documento), tirando-o do corpo; devolver os blocos repetidos à verificação 1 dá o mesmo resultado.
- Os outros 7 pares continuam rejeitados pelo mesmo motivo de antes, agora com os rótulos do OCR visíveis: título acima da continuação (`SectionHeader: ANEXO E/F/G…`) ou campos abaixo da anterior ("Fiscal Setorial", "Preenchido por: Data: Revisado por:"). No par p.40→41 aparecem também objetos com falha `VAZIO` acima da continuação — glifos sob o bloco `Table` do OCR, descartado na reconciliação (DAN-0006; censo na frente A4 da reabertura).

## Pendente operacional

- ~~Repetir as páginas 43–44 do manual com a Fase 2 completa (OCR real na máquina canônica)~~ — feito em 2026-11-16, seção acima.
- Decidir no item 11 da Fase 3 (orquestrador) se os blocos repetidos do item 3 são passados ao item 6 — recomendação: sim, porque em produção o OCR rotula cabeçalho e rodapé.
