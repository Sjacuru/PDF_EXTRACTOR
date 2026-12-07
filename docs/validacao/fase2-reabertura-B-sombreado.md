# Validação da frente B da reabertura da Fase 2 — sombreado não é fronteira (parser de tabela)

- **Data:** 2026-11-05
- **Módulo:** `src/pdf_extractor/fase2/tabela.py` (item 3 da Fase 2, parser de tabela), `_orientacao`: retângulo orientado mais espesso que `TOLERANCIA_COLAPSO` (2,0 pt) passa a ser área, não traço — "um traço é linha quando suas duas arestas cairiam na mesma fronteira". Primeira frente da reabertura da Fase 2 que precede o item 11 da Fase 3; regra aprovada pelo usuário em 2026-11-05 sobre a medição de `fase2-reabertura-pesquisa.md`, relatório 4.
- **Script:** `scripts/validar_reabertura_fase2.py B`, rodado com o parser antigo (mudança guardada com `git stash`) e com o novo, sem modelo algum (introspecção nativa, classificação, reconstrução de tabela, reconciliação com OCR vazio; itens 3, 5, 6 e 8 da Fase 3 para as ligações e o Markdown).
- **Corpus:** os seis PDFs de `docs/Testes_PDF/` (sintético da Fase 1, sintético de tabela continuada, sintético de duas colunas, manual de 48 páginas, PDF de 5 páginas, Diário Oficial de 5 páginas).

> Artefato de inspeção humana. NÃO é golden-file.

## Resultado

| Tabela do manual | Grade antes | Grade depois | Fronteiras fantasmas | Linhas-fatia (< 10 pt) | `<tr>` sem célula | Mescladas | Células com conteúdo |
|---|---|---|---|---|---|---|---|
| p.38, Anexo B | 40x3 | 28x3 | 12 → 0 | 23 → 0 | 1 → 0 | 38 → 27 | 21 → 23 |
| p.43, checklist G1 | 31x4 | 27x4 | 4 → 0 | 7 → 0 | 1 → 0 | 10 → 4 | 21 → 22 |
| p.44, continuação | 32x4 | 24x4 | 8 → 0 | 14 → 0 | 1 → 0 | 15 → 4 | 15 → 17 |
| p.46, controles da fiscalização | 20x4 | 15x4 | 5 → 0 | 10 → 0 | 0 | 9 → 4 | 5 → 10 |
| p.47, cronograma | 14x13 | 13x13 | 1 → 0 | 2 → 0 | 0 | 13 → 2 | 2 → 2 |

- As outras cinco tabelas do manual (p.37, 40, 41, 42, 45, sem sombreado) não mudaram em nenhuma medida.
- Sintéticos: assinatura das estruturas (grade, spans, bboxes e conteúdo de todas as células) idêntica antes e depois — 2 tabelas e 36 células no da Fase 1, 23 tabelas e 1.297 células no de tabela continuada, nenhuma no de duas colunas.
- Ligações do item 6 da Fase 3: o manual segue com uma só, p.43→44, agora com **6** linhas de cabeçalho repetidas (eram 5). Conferido no PDF: a p.44 repete as seis primeiras linhas da tabela, inclusive a linha de seção "1 Início dos serviços", que antes vinha partida por duas fronteiras fantasmas e não casava. O sintético segue com as mesmas 9 ligações e as mesmas contagens.
- Decisões de `forma_grade` (o que a classificação manda ao parser): iguais nos três sintéticos, no manual e no PDF de 5 páginas; os dois falsos positivos reais do PDF de 5 páginas seguem fora (a caixa de citação da p.2 passa de 1 a 0 fronteiras horizontais, o título sobre barra da p.3 de 2 a 0). **No Diário Oficial, 7 → 3** — ver abaixo.

## Achado: o Diário Oficial

O Diário Oficial não tinha sido medido pela pesquisa. A classificação mandava ao parser sete regiões; o recorte renderizado de cada uma mostrou duas classes.

- **Quatro títulos de seção sobre barra cinza** ("ATOS DO PREFEITO" e "SECRETARIA DA CASA CIVIL" na p.3; "IPLANRIO" e "SECRETARIA DE FAZENDA" na p.5): caixa de contorno degenerado, fundo cinza de 24–38 pt e sublinhado preto de 2,4 pt. Pelo centro, o fundo dava a terceira fronteira horizontal e a grade se fechava com 6–12 cruzamentos. Com a regra nova os quatro saem do parser; o primeiro virou teste (`test_titulo_sobre_barra_do_diario_oficial_nao_e_tabela`). Mesma classe do falso positivo da p.3 do PDF de 5 páginas.
- **Três tabelas de verdade** na p.3 (Anexo I de orçamento, Anexo II, Relação dos Produtos), iguais antes e depois. Dois problemas, anteriores a esta frente e fora da regra:
  - **Colunas multiplicadas por pedaços de letra.** O Anexo I tem 9 colunas e o parser reconstrói 37: das 38 fronteiras verticais, 10 vêm das linhas da tabela (degeneradas) e 28 de pedaços de glifo com 0,48–0,72 pt de largura e 2,6–3,4 pt de altura, que contam como traço vertical. Anexo II: 12 colunas reconstruídas, 4 reais. O texto do Diário Oficial é contorno vetorial; a regra de cruzamentos protege a *detecção* de grade contra hastes de letra, mas a *reconstrução* toma toda reta orientada como fronteira.
  - **Conteúdo perdido em silêncio.** A p.3 não tem texto nativo, então as células ficam vazias. A Fase 1 funde todas as letras de cada tabela no mesmo grupo vetorial da grade (zero objetos de glifo separados dentro das três tabelas), logo nenhum objeto fica sob o bloco `Table` do OCR para registrar falha; e o bloco `Table` — a única leitura do conteúdo — é descartado por cair sobre uma grade nossa (DAN-0006). Resultado em produção: três grades vazias, nenhuma falha. É exatamente o gatilho original do DAN-0006 ("tabela real com conteúdo de célula só em glifo vetorial: todas as células vazias, indistinguível de célula em branco"), agora com grade nossa por baixo — o caso que a regra da frente A1, como aprovada, mantém.

## Revisão adversarial (mesmo dia)

Um agente independente: conformidade da regra, contraexemplos rodados (sombreado fino, sombreado de coluna, borda em 2,0 pt e com ruído de ponto flutuante, bordas de 2,25/3/4,5 pt por célula e por linha, moldura e separador grossos sobre bordas finas, sublinhado, uma coluna), docstrings contra o código e contra os PDFs, impacto pelo script, testes contra mutantes. Confirmou: a regra está num ponto só, nada da classificação olha traço sem passar por ela; todos os números das docstrings (212 → 182 fronteiras, as posições das fantasmas, a fronteira y=239,04 da p.47 como centro dos sombreados de 16,8 e 8,4 pt); as coordenadas das fixtures contra o PDF; as 66 células sombreadas do manual com exatamente dois retângulos cada; 426 testes das Fases 2 e 3. Achados, todos aplicados:

- **Grave — ponto cego maior que o declarado:** moldura externa mais grossa que 2 pt sobre bordas internas finas encolhe a grade para o miolo (4x4 → 2x2; o texto das linhas e colunas externas sai como parágrafo fora da tabela), e separador grosso entre bordas finas funde as duas linhas que separa (4x3 → 3x3, cabeçalho e primeira linha nas mesmas células). Antes da regra os dois saíam certos. Nenhum texto se perde, mas a estrutura se perde sem falha registrada. Zero casos no corpus. Declarado na docstring de `_orientacao`, com a troca explicitada (o sombreado quebrava cinco das dez tabelas reais; a borda grossa não aparece em nenhuma), e fixado em dois testes de limitação; decisão de refinar ou não levada ao usuário.
- A frase "sai como texto, que o OCR cobre (perda visível)" era falsa: em documento de texto nativo o texto sai como parágrafo nativo, e em documento de glifo o bloco `Table` do OCR ainda é descartado. Reescrita: a estrutura se perde sem aviso, o texto não.
- "Traço com `width` chega degenerado" só vale para linha de um segmento: um retângulo traçado ou um caminho com vários segmentos chega pela caixa do caminho inteiro (verificado: grade de 7 segmentos num caminho só → uma caixa de 240x40 pt). Nunca foi reconhecido como borda; limitação do contrato entre orquestrador e parser, anterior à regra, registrada no DAN-0004.
- Texto: linhas-fatia de 2 a 9 pt (não 1–5); o produtor do manual é o doPDF, não o Word; "só a cor os distingue" vale entre os atributos do desenho; a base da caixa da linha nem sempre fica acima da borda; os intervalos de espessura valem para as 10 tabelas, não para o manual inteiro; contagens da docstring do teste do Diário Oficial (dez segmentos de contorno, quatro marcas; o fundo dá a terceira fronteira, o sublinhado colapsa na base).
- Testes: dois mutantes passavam em todos os testes — regra aplicada só a retângulos horizontais, e regra só no cálculo das fronteiras com a detecção de mescla na antiga. Dois testes novos os pegam (sombreado de coluna; célula mesclada sombreada com o centro do interior sobre a fronteira interna). Checagem refeita: regra antiga, limiares de 1,0 e 3,0 pt e `>=` no lugar de `>` falham ao menos um teste cada.
- O relatório 4 da pesquisa (`fase2-reabertura-pesquisa.md`, §3.3) descreve o objeto real da p.3 do PDF de 5 páginas como "barra de 32 pt com um fragmento horizontal fino"; o `get_drawings()` mostra duas barras empilhadas de 16,44 e 16,32 pt e nenhum fragmento. O teste usa as coordenadas reais.

## Medidas antes da mudança (parser antigo)

```text

==============================================================================
PARTE B — sombreado não é fronteira (parser de tabela, item 3 da Fase 2)
==============================================================================

----- (1) decisões de forma_grade: objetos vetoriais que a classificação manda ao parser

sintético da Fase 1: 2 página(s), 2 objeto(s) vetorial(is) final(is), 2 tabela(s) (0.0 s)
    p.1: 3x3  bbox (50.0, 190.0, 300.0, 290.0)
    p.2: 7x7  bbox (50.0, 100.0, 450.0, 270.0)
sintético de tabela continuada: 23 página(s), 23 objeto(s) vetorial(is) final(is), 23 tabela(s) (0.4 s)
sintético de duas colunas: 7 página(s), 2 objeto(s) vetorial(is) final(is), 0 tabela(s) (0.0 s)
manual (48 p.): 48 página(s), 52 objeto(s) vetorial(is) final(is), 10 tabela(s) (2.6 s)
    p.37: 5x3  bbox (161.8, 409.4, 463.0, 482.6)
    p.38: 40x3  bbox (58.8, 74.4, 565.9, 484.1)
    p.40: 21x7  bbox (42.5, 74.4, 569.0, 475.4)
    p.41: 10x2  bbox (48.7, 169.0, 569.0, 361.0)
    p.42: 14x5  bbox (49.0, 74.4, 569.3, 297.1)
    p.43: 31x4  bbox (102.0, 92.6, 522.7, 709.4)
    p.44: 32x4  bbox (102.0, 52.8, 522.7, 576.5)
    p.45: 15x7  bbox (102.5, 76.3, 522.2, 366.5)
    p.46: 20x4  bbox (80.6, 97.7, 543.8, 360.5)
    p.47: 14x13  bbox (9.6, 195.6, 744.7, 427.9)
PDF de 5 páginas: 5 página(s), 841 objeto(s) vetorial(is) final(is), 0 tabela(s) (2.6 s)
Diário Oficial (5 p.): 5 página(s), 1848 objeto(s) vetorial(is) final(is), 7 tabela(s) (20.0 s)
    p.3: 2x3  bbox (32.6, 145.5, 298.9, 171.8)
    p.3: 23x37  bbox (32.6, 360.4, 298.1, 504.2)
    p.3: 8x12  bbox (32.6, 519.7, 298.1, 569.7)
    p.3: 2x3  bbox (309.0, 145.4, 574.5, 157.9)
    p.3: 2x5  bbox (309.0, 175.2, 575.2, 215.9)
    p.5: 3x6  bbox (32.6, 264.3, 298.9, 302.2)
    p.5: 2x5  bbox (32.6, 531.6, 298.9, 572.0)

falsos positivos reais da primeira heurística (PDF de 5 páginas) — devem seguir fora do parser:
    p.2 bbox (110.8, 344.2, 524.5, 432.7): 152 traços, 0 cruzamentos, 1 fronteiras h, 16 v → forma_grade = False
    p.3 bbox (104.5, 347.5, 521.2, 380.3): 81 traços, 7 cruzamentos, 2 fronteiras h, 7 v → forma_grade = False

----- (2) as 10 tabelas do manual

p.37:  5x3  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  0  com conteúdo  0  soltos 5
p.38: 40x3  fantasmas 12  fatias<10pt 23  <tr> sem âncora 1  mescladas 38  com conteúdo 21  soltos 3  fantasmas em y=[80.28, 94.68, 299.4, 301.44, 330.96, 374.64, 403.68, 418.2, 432.84, 447.6, 462.12, 476.64]
p.40: 21x7  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas 11  com conteúdo  8  soltos 3
p.41: 10x2  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  2  com conteúdo  4  soltos 2
p.42: 14x5  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  9  com conteúdo 10  soltos 2
p.43: 31x4  fantasmas  4  fatias<10pt  7  <tr> sem âncora 1  mescladas 10  com conteúdo 21  soltos 4  fantasmas em y=[179.64, 181.8, 387.0, 632.52]
p.44: 32x4  fantasmas  8  fatias<10pt 14  <tr> sem âncora 1  mescladas 15  com conteúdo 15  soltos 7  fantasmas em y=[139.8, 141.84, 201.12, 429.72, 431.76, 491.04, 529.56, 545.4]
p.45: 15x7  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas 16  com conteúdo 15  soltos 1
p.46: 20x4  fantasmas  5  fatias<10pt 10  <tr> sem âncora 0  mescladas  9  com conteúdo  5  soltos 7  fantasmas em y=[105.48, 120.6, 135.48, 150.6, 165.72]
p.47: 14x13 fantasmas  1  fatias<10pt  2  <tr> sem âncora 0  mescladas 13  com conteúdo  2  soltos 11  fantasmas em y=[239.04]

----- (3) assinatura das estruturas de tabela (n.º de tabelas, n.º de células, sha1 de grade + conteúdo)

sintético da Fase 1: 2 tabela(s), 36 célula(s), sha1 a1406cf790d4
sintético de tabela continuada: 23 tabela(s), 1297 célula(s), sha1 11b572b5263b
sintético de duas colunas: 0 tabela(s), 0 célula(s), sha1 da39a3ee5e6b

----- (4) ligações do item 6 da Fase 3

manual (48 p.): 1 ligação(ões): p.43→p.44 (5 repetida(s))
sintético de tabela continuada: 9 ligação(ões): p.1→p.2 (2 repetida(s)), p.3→p.4 (0 repetida(s)), p.5→p.6 (1 repetida(s)), p.6→p.7 (1 repetida(s)), p.12→p.13 (2 repetida(s)), p.14→p.15 (2 repetida(s)), p.18→p.19 (1 repetida(s)), p.20→p.21 (1 repetida(s)), p.22→p.23 (2 repetida(s))
```

## Saída completa depois da mudança

```text

==============================================================================
PARTE B — sombreado não é fronteira (parser de tabela, item 3 da Fase 2)
==============================================================================

----- (1) decisões de forma_grade: objetos vetoriais que a classificação manda ao parser

sintético da Fase 1: 2 página(s), 2 objeto(s) vetorial(is) final(is), 2 tabela(s) (0.0 s)
    p.1: 3x3  bbox (50.0, 190.0, 300.0, 290.0)
    p.2: 7x7  bbox (50.0, 100.0, 450.0, 270.0)
sintético de tabela continuada: 23 página(s), 23 objeto(s) vetorial(is) final(is), 23 tabela(s) (0.4 s)
sintético de duas colunas: 7 página(s), 2 objeto(s) vetorial(is) final(is), 0 tabela(s) (0.0 s)
manual (48 p.): 48 página(s), 52 objeto(s) vetorial(is) final(is), 10 tabela(s) (2.7 s)
    p.37: 5x3  bbox (161.8, 409.4, 463.0, 482.6)
    p.38: 28x3  bbox (58.8, 74.4, 565.9, 484.1)
    p.40: 21x7  bbox (42.5, 74.4, 569.0, 475.4)
    p.41: 10x2  bbox (48.7, 169.0, 569.0, 361.0)
    p.42: 14x5  bbox (49.0, 74.4, 569.3, 297.1)
    p.43: 27x4  bbox (102.0, 92.6, 522.7, 709.4)
    p.44: 24x4  bbox (102.0, 52.8, 522.7, 576.5)
    p.45: 15x7  bbox (102.5, 76.3, 522.2, 366.5)
    p.46: 15x4  bbox (80.6, 97.7, 543.8, 360.5)
    p.47: 13x13  bbox (9.6, 195.6, 744.7, 427.9)
PDF de 5 páginas: 5 página(s), 841 objeto(s) vetorial(is) final(is), 0 tabela(s) (2.6 s)
Diário Oficial (5 p.): 5 página(s), 1848 objeto(s) vetorial(is) final(is), 3 tabela(s) (19.9 s)
    p.3: 23x37  bbox (32.6, 360.4, 298.1, 504.2)
    p.3: 8x12  bbox (32.6, 519.7, 298.1, 569.7)
    p.3: 2x3  bbox (309.0, 145.4, 574.5, 157.9)

falsos positivos reais da primeira heurística (PDF de 5 páginas) — devem seguir fora do parser:
    p.2 bbox (110.8, 344.2, 524.5, 432.7): 152 traços, 0 cruzamentos, 0 fronteiras h, 15 v → forma_grade = False
    p.3 bbox (104.5, 347.5, 521.2, 380.3): 81 traços, 0 cruzamentos, 0 fronteiras h, 7 v → forma_grade = False

----- (2) as 10 tabelas do manual

p.37:  5x3  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  0  com conteúdo  0  soltos 5
p.38: 28x3  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas 27  com conteúdo 23  soltos 1
p.40: 21x7  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas 11  com conteúdo  8  soltos 3
p.41: 10x2  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  2  com conteúdo  4  soltos 2
p.42: 14x5  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  9  com conteúdo 10  soltos 2
p.43: 27x4  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  4  com conteúdo 22  soltos 3
p.44: 24x4  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  4  com conteúdo 17  soltos 5
p.45: 15x7  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas 16  com conteúdo 15  soltos 1
p.46: 15x4  fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  4  com conteúdo 10  soltos 2
p.47: 13x13 fantasmas  0  fatias<10pt  0  <tr> sem âncora 0  mescladas  2  com conteúdo  2  soltos 11

----- (3) assinatura das estruturas de tabela (n.º de tabelas, n.º de células, sha1 de grade + conteúdo)

sintético da Fase 1: 2 tabela(s), 36 célula(s), sha1 a1406cf790d4
sintético de tabela continuada: 23 tabela(s), 1297 célula(s), sha1 11b572b5263b
sintético de duas colunas: 0 tabela(s), 0 célula(s), sha1 da39a3ee5e6b

----- (4) ligações do item 6 da Fase 3

manual (48 p.): 1 ligação(ões): p.43→p.44 (6 repetida(s))
sintético de tabela continuada: 9 ligação(ões): p.1→p.2 (2 repetida(s)), p.3→p.4 (0 repetida(s)), p.5→p.6 (1 repetida(s)), p.6→p.7 (1 repetida(s)), p.12→p.13 (2 repetida(s)), p.14→p.15 (2 repetida(s)), p.18→p.19 (1 repetida(s)), p.20→p.21 (1 repetida(s)), p.22→p.23 (2 repetida(s))

----- (5) Markdown das tabelas do manual com sombreado (item 8 da Fase 3)

----- manual, Anexo B (levantamento e consolidação) (página 38, índice 37): 1 tabela(s) cabeça

<table>
<tr><td colspan="3">LEVANTAMENTO E CONSOLIDAÇÃO DAS INFORMAÇÕES</td></tr>
<tr><td colspan="3">Informações do Contrato</td></tr>
<tr><td colspan="3">Número do contrato:</td></tr>
<tr><td colspan="3">Data de assinatura:</td></tr>
<tr><td colspan="3">Órgão/Entidade:</td></tr>
<tr><td colspan="3">Tipo de contratação: (serviço, obras ou aquisições)</td></tr>
<tr><td colspan="3">Objeto:</td></tr>
<tr><td colspan="3">Favorecido:</td></tr>
<tr><td colspan="3">Período de vigência:</td></tr>
<tr><td colspan="3">Data de publicação do extrato do contrato:</td></tr>
<tr><td colspan="3">N° Processo de contratação:</td></tr>
<tr><td colspan="3">Ato designação da fiscalização:</td></tr>
<tr><td colspan="3">Data da publicação do ato de designação da fiscalização:</td></tr>
<tr><td colspan="3">Valor total do contrato:</td></tr>
<tr><td colspan="3">Valor mensal do contrato:</td></tr>
<tr><td colspan="3">Termos de Aditamento (TA)</td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td colspan="3">Representante da empresa/preposto</td></tr>
<tr><td colspan="3">Nome:</td></tr>
<tr><td colspan="3">Contatos:</td></tr>
<tr><td colspan="3">Legislação Aplicável</td></tr>
<tr><td colspan="3"></td></tr>
<tr><td colspan="3">Modelo de Gestão</td></tr>
<tr><td colspan="3"></td></tr>
<tr><td colspan="3">Matriz de Risco do Contrato</td></tr>
<tr><td colspan="3"></td></tr>
<tr><td colspan="3">Instrumentos de controle que serão utilizados</td></tr>
<tr><td colspan="3"></td></tr>
</table>


----- manual, checklist G1 cortado entre as páginas 43 e 44 (página 43, índice 42): 1 tabela(s) cabeça

ligação com a página seguinte: 6 linha(s) de cabeçalho descartada(s) da continuação 24x4:
    <tr><td colspan="4">CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL</td></tr>
    <tr><td colspan="4">Processo de contratação:</td></tr>
    <tr><td colspan="4">Favorecido:</td></tr>
    <tr><td colspan="4">Mês de competência:</td></tr>
    <tr><td></td><td>Item Procedimento de verificação  Sim/Não/NA Observação</td><td></td><td></td></tr>
    <tr><td></td><td>1  Início dos serviços</td><td></td><td></td></tr>

<table>
<tr><td colspan="4">CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL</td></tr>
<tr><td colspan="4">Processo de contratação:</td></tr>
<tr><td colspan="4">Favorecido:</td></tr>
<tr><td colspan="4">Mês de competência:</td></tr>
<tr><td></td><td>Item Procedimento de verificação Sim/Não/NA Observação</td><td></td><td></td></tr>
<tr><td></td><td>1 Início dos serviços</td><td></td><td></td></tr>
<tr><td></td><td>1.1 A contratada iniciou os serviços em até 15 dias da assinatura do contrato, conforme item 6.1 do TR?</td><td></td><td></td></tr>
<tr><td>1.2</td><td>A contratada apresentou à fiscalização do contrato, em até 15 dias do início do contrato, todos os documentos e comprovantes descritos no item 1 do Anexo V do TR? (quadro 3 - a e 3-b)</td><td></td><td></td></tr>
<tr><td></td><td>1.3 Houve definição pela CGM das distribuição dos postos ou da rotina de execução dos serviços?</td><td></td><td></td></tr>
<tr><td></td><td>1.4 Houve definição pela CGM do horário a ser cumprido, obedecendo a carga horária máxima contratada?</td><td></td><td></td></tr>
<tr><td></td><td>1.5 Foi apresentada a lista de funcionários alocados para a execução dos serviços na forma prevista no item 10.1.2.1 do TR?</td><td></td><td></td></tr>
<tr><td></td><td>1.6 A contratada implementou o PPRA, conforme item 10.1.3.10 do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td>2.3 O controle diário de frequência está sendo preenchido e monitorado diariamente?</td><td></td><td></td></tr>
<tr><td></td><td>2.4 O controle mensal de frequência está sendo preenchido e representa a consolidação do controle mensal?</td><td></td><td></td></tr>
<tr><td></td><td>2.5 Em caso de substituição, foi apresentada a documentação descrita no item 2 do Anexo V (quadro 3-b) do TR e foi atualizada a lista da equipe, conforme item 7.5 do TR.</td><td></td><td></td></tr>
<tr><td></td><td>2.6 Em caso de horas trabalhadas a menos, foi realizado o registro do total de horas não cumpridas?</td><td></td><td></td></tr>
<tr><td></td><td>2.7 Em caso de horas trabalhadas além do total contratado, foi realizado o registro total de horas excedentes? (Obs. O TR veda horas excedentes)</td><td></td><td></td></tr>
<tr><td></td><td>2.8 As ausências em decorrências de férias, afastamento médicos e faltas injustificadas estão sendo cobertas no mesmo dia, conforme item 10.1.2.2 e 10.1.2.3 do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td>3.1 Os funcionários estão uniformizados desde o primeiro dia conforme item 8.1 do TR?</td><td></td><td></td></tr>
<tr><td></td><td>3.2 Os uniformes não apresentam símbolo ou logo da contratada conforme 8.4 do TR?</td><td></td><td></td></tr>
<tr><td></td><td>3.3 Os uniformes estão no padrão definido para o posto, conforme definições do TR? (Recepção - item 8.6 do TR)</td><td></td><td></td></tr>
<tr><td></td><td>3.4 Os uniformes estão limpos e em bom estado, conforme item 10.1.1.4 do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td>4.1 A fórmula de faturamento do serviço está de acordo com o item 4 do termo de referência, inclusive quanto a eventuais descontos?</td><td></td><td></td></tr>
<tr><td></td><td>4.2 O cálculo de para desconto de faltas obedece a fórmula prevista no TR?</td><td></td><td></td></tr>
<tr><td></td><td>4.3 Os salários, encargos e benefícios estão sendo pagos conforme valores definidos na planilha de custos?</td><td></td><td></td></tr>
<tr><td>4.4</td><td>Em caso de convenção ou acordo coletivo da categoria após a assinatura do contrato, os salários, encargos e benefícios estão sendo pagos conforme valores definidos? (verificar o ajuste na planilha de custos)</td><td></td><td></td></tr>
<tr><td></td><td>4.5 Foram apresentadas as documentações obrigatórias para fins de liquidação?</td><td></td><td></td></tr>
<tr><td>4.6</td><td>A documentação exigida por amostragem (FOPGAG e Contracheques) representam os valores contratados e foram entregues no prazo de no máximo 15 dias, conforme quadro 3- d do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td>5.1 A contratada apresentou e identificou os bens de sua propriedade, conforme item 10.1.3.14 do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td>7.1 O serviço está sendo bem avaliado pelo público usuário?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
</table>


----- manual, checklist de controles da fiscalização (página 46, índice 45): 1 tabela(s) cabeça

<table>
<tr><td colspan="4">CHEKCLIST CONTROLES DA FISCALIZAÇÃO</td></tr>
<tr><td colspan="4">Processo de contratação:</td></tr>
<tr><td colspan="4">Favorecido:</td></tr>
<tr><td colspan="4">Mês de competência:</td></tr>
<tr><td></td><td>Item Procedimento de verificação Sim/Não/NA Observação</td><td></td><td></td></tr>
<tr><td></td><td>1 Todas as ocorrências foram registradas no mapa de ocorrências?</td><td></td><td></td></tr>
<tr><td></td><td>2 Foram formalizadas solicitações de esclarecimentos ao preposto ou solicitações de correção?</td><td></td><td></td></tr>
<tr><td></td><td>3 No caso de aplicação da glosa, foram registradas as informações no controle de glosas?</td><td></td><td></td></tr>
<tr><td></td><td>4 O parecer mensal da fiscalização contém as informações necessárias para conclusão da adequação ou não do serviço e que suportam a atestação?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td>9 A contratada teve oportunidade de se manifestar em relação aos fatos apontados pela fiscalização como ensejadores de sanção?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
</table>


----- manual, cronograma em paisagem (página 47, índice 46): 1 tabela(s) cabeça

<table>
<tr><td colspan="13">CRONOGRAMA DE FISCALIZAÇÃO CONTRATO XXXX/20XXX</td></tr>
<tr><td colspan="13">Processo:</td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
</table>
```
