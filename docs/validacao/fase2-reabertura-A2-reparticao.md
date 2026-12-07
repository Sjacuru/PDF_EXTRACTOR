# Validação da frente A2 da reabertura da Fase 2 — repartição do texto nativo por célula

- **Data:** 2026-11-30
- **Módulos:** `src/pdf_extractor/modelos.py` (`PalavraNativa`, `LinhaNativa`, `ObjetoGeometrico.linhas`), `fase1/introspeccao_nativa.py` (texto pelo `rawdict`, com linhas e palavras; item 3 da Fase 1), `fase1/geometria.py` (`PISO_RUIDO_EXTRACAO` e `sobrepoe_na_horizontal` promovidos da Fase 3), `fase2/reconciliacao.py` (repartição no lugar de `COBERTURA_MINIMA_CELULA`; item 5 da Fase 2); docstrings de `fase3/continuidade_tabela.py` e `fase3/serializacao.py`
- **Script:** `scripts/validar_reabertura_fase2.py A2` — sem modelo
- **Origem:** frente 7 das oito da reabertura da Fase 2 que precede o item 11 da Fase 3 (anatomia aprovada em 2026-11-05); achado da validação do item 6 da Fase 3 (DAN-0006): o PyMuPDF funde num bloco só o texto da mesma linha de base, e a linha de rótulos do checklist G1 caía inteira numa célula, enquanto "1.1 A contratada…", número e descrição, ficava solta dentro da tabela. Pesquisa no relatório 3 de `docs/validacao/fase2-reabertura-pesquisa.md`, anterior à frente B (que mudou a grade) — medida de novo antes do desenho.

> Artefato de inspeção humana. NÃO é golden-file.

## Medições antes do desenho (2026-11-30, grade depois da frente B)

**Captura das palavras.** As duas formas — `get_text("words")` casado às linhas por geometria (o que a anatomia previa) e as palavras tiradas dos caracteres da própria linha do `rawdict` — dão o mesmo resultado em todo o corpus: 3.027 linhas e 14.924 palavras (manual 1.597/10.872; sintético de tabela continuada 1.245/2.883; sintético da Fase 1 36/91; duas colunas 149/1.078), o mesmo texto de linha que o `dict` dá, todas as linhas reconstituídas pelas palavras, nenhuma palavra sem linha ou em duas. A chamada `rawdict` sai em 0,9 s no manual contra 1,1 s de `dict` + `words`.

**Repartição** (protótipo: linha como unidade, palavras quando ela atravessa uma divisória, célula do centro), antes × depois:

| Página | Células com conteúdo | Textos soltos sobre a grade |
|---|---|---|
| manual p.37 | 0 → 7 | 5 → 0 |
| manual p.38 | 23 → 26 | 1 → 0 |
| manual p.40 | 8 → 18 | 3 → 0 |
| manual p.41 | 4 → 10 | 2 → 0 |
| manual p.42 | 10 → 16 | 2 → 0 |
| manual p.43 | 22 → 52 | 3 → 0 |
| manual p.44 | 17 → 46 | 5 → 0 |
| manual p.45 | 15 → 29 | 1 → 0 |
| manual p.46 | 10 → 28 | 2 → 0 |
| manual p.47 | 2 → 35 | 11 → 0 |
| sintético da Fase 1 p.1 | 0 → 9 | 3 → 0 |
| sintético da Fase 1 p.2 | 0 → 12 | 6 → 2 |

No manual, 144 dos 146 blocos que tocam uma grade ficam inteiros nas células; os outros dois ficam com parte fora, com razão ("Preenchido por:" abaixo da tabela da p.44; o "D" de "Dezembro" na região órfã da p.47). Os textos soltos sobre as grades do manual somam 35. No sintético de tabela continuada, os 401 blocos ficam inteiros nas células. Na p.2 do sintético da Fase 1 (duas tabelas sobrepostas fundidas numa grade, DAN-0003), duas linhas ficam soltas: a divisória cai dentro de uma palavra.

## Desenho aprovado (usuário, 2026-11-30)

O da anatomia, com a troca de `get_text("words")` casado por geometria pelo `rawdict`. `PalavraNativa(bbox, texto)` e `LinhaNativa(bbox, texto, palavras)`, congeladas, com a invariante "as palavras reconstituem o texto"; `ObjetoGeometrico.linhas`, só em texto corrido, com as linhas reconstituindo `conteudo` enquanto a proveniência não está decidida. Na reconciliação: a linha é a unidade; a que toca, além do piso de 0,1 pt, mais de uma célula de uma tabela na altura do seu centro desce às palavras; cada unidade vai para a célula que contém o seu centro (intervalos semiabertos; com tabela dentro de tabela, a menor); palavra que atravessa uma divisória deixa o bloco inteiro de fora; bloco com tudo em células é consumido; com parte fora, o mesmo objeto continua só com o que ficou de fora, aplicado depois da passada do OCR e rotulado pelo texto de fora, no `<hN>` se o OCR o rotulou como título; na célula, um `<p>` por bloco, em ordem de topo das suas unidades, escapado; bloco sem linhas é uma unidade só. `COBERTURA_MINIMA_CELULA` saiu.

## Resultado

- **Parte A2** (abaixo): os números do protótipo confirmados em produção; o checklist G1 da p.43 com a linha de rótulos em quatro células e o número de cada item separado da descrição; as ligações do item 6 da Fase 3 iguais (manual p.43→44 com 6 linhas repetidas; 9 no sintético de tabela continuada).
- **`validar_serializacao.py`:** as tabelas mudam para melhor — a pipe-table do sintético passa de `|  | Item Descrição Valor |  |` a `| Item | Descrição | Valor |`, com cada valor na sua coluna; o checklist G1 em HTML passa de `<tr><td></td><td>Item Procedimento de verificação Sim/Não/NA Observação</td><td></td><td></td></tr>` a `<tr><td>Item</td><td>Procedimento de verificação</td><td>Sim/Não/NA</td><td>Observação</td></tr>`, e `<tr><td>1.1</td><td>A contratada iniciou…</td>…`.
- **`validar_continuidade_tabela.py`:** igual (sintético 21/22, manual 1 ligação). **`validar_ordem_leitura.py`**, modos `local` e `do`: os mesmos números registrados. **Partes C e A4** de `validar_reabertura_fase2.py`, com a Fase 1 refeita (caches `_linhas`): iguais.
- **Assinaturas das frentes anteriores mudam, por causa desta frente, não por regressão:** a assinatura das estruturas de tabela da Parte B (3) e a do conteúdo da Fase 2 da Parte A3 (1), registradas como "idênticas antes e depois" nos artefatos das frentes B e A3, eram de antes da A2 — agora as células têm texto e 12 textos do manual mudaram (linha só de espaço). Novas, em 2026-11-30: Parte B (3) sintético da Fase 1 `2b9df19bfea0`, tabela continuada `ca393510a691`; Parte A3 (1) sintético da Fase 1 `ec6dd3100792`, tabela continuada `50c890efd14a`, duas colunas `adf963659d19`, manual `fc54fd33b202`, PDF de 5 páginas `45396e11e5ce`, DO `fed511a837a9`.
- **Golden-file da Fase 2 regenerado e aprovado pelo usuário em 2026-11-30** (diferença abaixo): as tabelas não são impressas, mas os textos soltos que entraram nas células somem — a p.1 vai de 8 a 5 objetos (a 3×3 deixa de sair vazia: `L1C1 | L1C2 | L1C3` …), a p.2 de 10 a 6; ficam as duas linhas da tabela sobreposta (DAN-0003). Golden-file da Fase 1 intacto.
- **Suíte:** 688/688.

```diff
--- golden antes
+++ golden depois
@@ -7 +7 @@
-## Página 1 (8 objetos)
+## Página 1 (5 objetos)
@@ -16,3 +15,0 @@
-| texto_corrido | (55, 197, 243, 209) | nativa | Text | 0 |  | <p>L1C1 L1C2 L1C3</p> |  |
-| texto_corrido | (55, 230, 243, 243) | nativa | Text | 0 |  | <p>L2C1 L2C2 L2C3</p> |  |
-| texto_corrido | (55, 264, 243, 276) | nativa | Text | 0 |  | <p>L3C1 L3C2 L3C3</p> |  |
@@ -21 +18 @@
-## Página 2 (10 objetos)
+## Página 2 (6 objetos)
@@ -28,2 +24,0 @@
-| texto_corrido | (55, 110, 243, 123) | nativa | Text | 0 |  | <p>L1C1 L1C2 L1C3</p> |  |
-| texto_corrido | (55, 150, 243, 163) | nativa | Text | 0 |  | <p>L2C1 L2C2 L2C3</p> |  |
@@ -31 +25,0 @@
-| texto_corrido | (55, 190, 243, 203) | nativa | Text | 0 |  | <p>L3C1 L3C2 L3C3</p> |  |
@@ -33 +26,0 @@
-| texto_corrido | (205, 240, 393, 253) | nativa | Text | 0 |  | <p>L3C1 L3C2 L3C3</p> |  |
```

## Revisão adversarial (2026-11-30)

Um agente independente, com sondas executadas: `rawdict` × `dict` em todo o corpus (0 diferenças de texto e de caixa de bloco e de linha), caracteres especiais na Fase 1 (NBSP, tabulação, hífen suave, ligaduras, espaços Unicode, BOM, uso privado, rotações, página girada — nenhuma exceção), contraexemplos geométricos, o OCR real gravado das p.37–47 (nenhum texto de célula volta como sobra), 30 mutantes. Nada grave; num passe de produção nenhum texto se perde. Aplicados:

- **Médio — tabela dentro de tabela:** a verificação de divisória somava as células de todas as tabelas da página, e a palavra da tabela de dentro, tocando uma célula de cada, "atravessava" — as duas tabelas saíam vazias e o texto, solto. Agora por tabela, e o destino é a menor célula que contém o centro.
- **Médio — reconciliação repetida:** reconciliar de novo uma página com bloco parcial perdia o texto que tinha ido para a célula. O orquestrador reconcilia cada página uma vez; declarado como não suportado.
- **Médio — testes:** 8 de 30 mutantes sobreviviam (centro × primeira célula tocada, intervalo fechado, sem piso, qualquer direção, remanescente sem escape, remanescente por palavra, caixa da linha em toda palavra na Fase 1, separação só em espaço ASCII). Testes novos para todos; conferidos mortos, junto com os das correções abaixo (12).
- **Menores:** o rótulo do bloco parcial passa a ser decidido pelo texto que ficou de fora (com o OCR real da p.44, o bloco do OCR que lê só "Preenchido por:" não rotulava o bloco nativo fundido); a ordem dos `<p>` numa célula pelas unidades que estão nela; a invariante das linhas só enquanto a proveniência não está decidida (`dataclasses.replace` quebrava em texto já reconciliado); `sobrepoe_na_horizontal` promovida para a Fase 1 com o piso; caches da Fase 1 dos scripts com sufixo `_linhas` (um pickle anterior seria lido sem `linhas`); números corrigidos — textos soltos 35, não 33; a linha só de espaço (645 no manual) muda 12 textos, e o espaço duplo de 354 vem do espaço no fim de linha; "43 blocos atravessando em qualquer direção" era da grade anterior à frente B (hoje 32 nas duas formulações); o tempo "0,9 s contra 1,1 s" é da chamada, não da extração inteira; docstring da serialização da Fase 3.
- **Declarados:** a linha que toca uma célula só e sai da tabela vai inteira para dentro ou para fora, pelo centro; centro exatamente na borda direita ou de baixo da última célula fica fora; texto girado (DAN-0005) vai inteiro para a célula do centro; `glifos_absorvidos` pode ir para um nativo consumido (anterior); custo quadrático em unidades × células (0,4 s com 2.000 células).
- **Fora da frente, para a A1:** na p.47, com o OCR real, `_orfaos_para_objetos` duplica "CRONOGRAMA DE FISCALIZAÇÃO…" e "Processo:" — blocos do OCR de largura total cruzam a faixa órfã da tabela.

## Saída do script — Parte A2

```text
==============================================================================
PARTE A2 — repartição do texto nativo por célula (reconciliação, item 5 da Fase 2)
==============================================================================

----- (1) por página com tabela: células com conteúdo, blocos repartidos e textos soltos sobre a grade

manual (48 p.) p.37: 7 célula(s) com conteúdo; 5 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.38: 26 célula(s) com conteúdo; 24 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.40: 18 célula(s) com conteúdo; 11 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.41: 10 célula(s) com conteúdo; 6 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.42: 16 célula(s) com conteúdo; 12 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.43: 52 célula(s) com conteúdo; 25 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.44: 46 célula(s) com conteúdo; 21 bloco(s) inteiro(s) nas células, 1 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.45: 29 célula(s) com conteúdo; 16 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.46: 28 célula(s) com conteúdo; 12 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
manual (48 p.) p.47: 35 célula(s) com conteúdo; 12 bloco(s) inteiro(s) nas células, 1 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
  manual (48 p.), total: 144 bloco(s) inteiro(s) nas células, 2 com parte fora, 0 atravessado(s); unidades nas células: 286 linha(s), 310 palavra(s)

  sintético de tabela continuada, total: 401 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s); unidades nas células: 1183 linha(s), 0 palavra(s)

sintético da Fase 1 p.1: 9 célula(s) com conteúdo; 3 bloco(s) inteiro(s) nas células, 0 com parte fora, 0 atravessado(s) por divisória; 0 texto(s) solto(s) sobre a grade
sintético da Fase 1 p.2: 12 célula(s) com conteúdo; 4 bloco(s) inteiro(s) nas células, 0 com parte fora, 2 atravessado(s) por divisória; 2 texto(s) solto(s) sobre a grade
      solto: 'L1C1 L1C2 L1C3'
      solto: 'L2C1 L2C2 L2C3'
  sintético da Fase 1, total: 7 bloco(s) inteiro(s) nas células, 0 com parte fora, 2 atravessado(s); unidades nas células: 21 linha(s), 0 palavra(s)

----- (2) checklist G1, p.43: as primeiras linhas da grade, já repartidas ([coluna+colspan^rowspan] texto)

  L00: [0+4] CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL
  L01: [0+4] Processo de contratação:
  L02: [0+4] Favorecido:
  L03: [0+4] Mês de competência:
  L04: [0] Item | [1] Procedimento de verificação | [2] Sim/Não/NA | [3] Observação
  L05: [0] 1 | [1] Início dos serviços | [2] | [3]
  L06: [0] 1.1 | [1] A contratada iniciou os serviços em até 15 dias da assinatura do contrato, conforme item 6.1 do TR? | [2] | [3]
  L07: [0] 1.2 | [1] A contratada apresentou à fiscalização do contrato, em até 15 dias do início do contrato, todos os documentos e comprovantes descri
  L08: [0] 1.3 | [1] Houve definição pela CGM das distribuição dos postos ou da rotina de execução dos serviços? | [2] | [3]
  L09: [0] 1.4 | [1] Houve definição pela CGM do horário a ser cumprido, obedecendo a carga horária máxima contratada? | [2] | [3]
  L10: [0] 1.5 | [1] Foi apresentada a lista de funcionários alocados para a execução dos serviços na forma prevista no item 10.1.2.1 do TR? | [2] | [3]
  L11: [0] 1.6 | [1] A contratada implementou o PPRA, conforme item 10.1.3.10 do TR? | [2] | [3]

----- (3) ligações do item 6 da Fase 3

manual (48 p.): 1 ligação(ões): p.43→p.44 (6 repetida(s))
sintético de tabela continuada: 9 ligação(ões): p.1→p.2 (2 repetida(s)), p.3→p.4 (0 repetida(s)), p.5→p.6 (1 repetida(s)), p.6→p.7 (1 repetida(s)), p.12→p.13 (2 repetida(s)), p.14→p.15 (2 repetida(s)), p.18→p.19 (1 repetida(s)), p.20→p.21 (1 repetida(s)), p.22→p.23 (2 repetida(s))

----- (4) Markdown de tabelas do manual (item 8 da Fase 3)

----- manual, Anexo D (p.40) (página 40, índice 39): 1 tabela(s) cabeça

<table>
<tr><td colspan="7">Mapa consolidado de ocorrências da execução do contrato</td></tr>
<tr><td colspan="7">Contrato n°:</td></tr>
<tr><td colspan="7">Processo de contratação:</td></tr>
<tr><td>Data da ocorrência</td><td>Natureza (Técnica ou Administrativa)</td><td>Descrição da ocorrência</td><td>Providências adotadas pelo órgão/entidade</td><td>Providências adotadas pela empresa</td><td>Ocorrência saneada? (S/N)</td><td>Observação</td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td colspan="7">Instruções de preenchimento:</td></tr>
<tr><td colspan="7">1. Todas as não conformidades ou situações que impliquem em descumprimento do contrato ou impactem negativamente a execução do contrato devem ser reportadas neste anexo durante toda a vigência do contrato.</td></tr>
<tr><td colspan="7">2. O gestor do contrato e fiscais devem atuar de forma que as ocorrências sejam saneadas. A não Resolução das ocorrências pela contratada pode ensejar aplicação de sanções e não renovação do contrato que devem ser sinalizados pelos fiscais e gestores de acordo com suas competências.</td></tr>
<tr><td colspan="7">3. A data da ocorrência refere-se à data da materialização da não conformidade ou a data de sua detecção conforme o caso. No caso de ocorrências de natureza administrativa (prestação de contas/ análise documental) sugere-se a data da análise pelo órgão/entidade.</td></tr>
<tr><td colspan="7">4. Ocorrências de natureza técnica são aquelas referentes à execução técnica do serviço ou fornecimento. Ocorrências de natureza administrativas são aquelas referentes à análise de prestação de contas ou análise documental</td></tr>
<tr><td colspan="7">5. As descrições da ocorrência, providências adotadas pelo órgão e pela empresa devem ser as mais analíticas possíveis.</td></tr>
<tr><td colspan="7">6. O saneamento da ocorrência só deve ocorrer quando a fiscalização do contrato e o gestor considerarem que as não conformidades foram solucionadas.</td></tr>
<tr><td colspan="7">7. O campo observação destina-se a registros complementares que a fiscalização/gestão do contrato considerarem pertinentes.</td></tr>
</table>


----- manual, checklist G1 cortado entre as páginas 43 e 44 (página 43, índice 42): 1 tabela(s) cabeça

ligação com a página seguinte: 6 linha(s) de cabeçalho descartada(s) da continuação 24x4:
    <tr><td colspan="4">CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL</td></tr>
    <tr><td colspan="4">Processo de contratação:</td></tr>
    <tr><td colspan="4">Favorecido:</td></tr>
    <tr><td colspan="4">Mês de competência:</td></tr>
    <tr><td>Item</td><td>Procedimento de verificação</td><td>Sim/Não/NA</td><td>Observação</td></tr>
    <tr><td>1</td><td>Início dos serviços</td><td></td><td></td></tr>

<table>
<tr><td colspan="4">CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL</td></tr>
<tr><td colspan="4">Processo de contratação:</td></tr>
<tr><td colspan="4">Favorecido:</td></tr>
<tr><td colspan="4">Mês de competência:</td></tr>
<tr><td>Item</td><td>Procedimento de verificação</td><td>Sim/Não/NA</td><td>Observação</td></tr>
<tr><td>1</td><td>Início dos serviços</td><td></td><td></td></tr>
<tr><td>1.1</td><td>A contratada iniciou os serviços em até 15 dias da assinatura do contrato, conforme item 6.1 do TR?</td><td></td><td></td></tr>
<tr><td>1.2</td><td>A contratada apresentou à fiscalização do contrato, em até 15 dias do início do contrato, todos os documentos e comprovantes descritos no item 1 do Anexo V do TR? (quadro 3 - a e 3-b)</td><td></td><td></td></tr>
<tr><td>1.3</td><td>Houve definição pela CGM das distribuição dos postos ou da rotina de execução dos serviços?</td><td></td><td></td></tr>
<tr><td>1.4</td><td>Houve definição pela CGM do horário a ser cumprido, obedecendo a carga horária máxima contratada?</td><td></td><td></td></tr>
<tr><td>1.5</td><td>Foi apresentada a lista de funcionários alocados para a execução dos serviços na forma prevista no item 10.1.2.1 do TR?</td><td></td><td></td></tr>
<tr><td>1.6</td><td>A contratada implementou o PPRA, conforme item 10.1.3.10 do TR?</td><td></td><td></td></tr>
<tr><td>1.7</td><td>A contratada implementou o PCMSO, conforme item 10.1.3.11 do TR?</td><td></td><td></td></tr>
<tr><td>2</td><td>Execução</td><td></td><td></td></tr>
<tr><td>2.1</td><td>A distribuição dos postos de trabalho e a rotina estabelecida estão sendo obedecidas?</td><td></td><td></td></tr>
<tr><td>2.2</td><td>A escala de horário está sendo obedecida?</td><td></td><td></td></tr>
<tr><td>2.3</td><td>O controle diário de frequência está sendo preenchido e monitorado diariamente?</td><td></td><td></td></tr>
<tr><td>2.4</td><td>O controle mensal de frequência está sendo preenchido e representa a consolidação do controle mensal?</td><td></td><td></td></tr>
<tr><td>2.5</td><td>Em caso de substituição, foi apresentada a documentação descrita no item 2 do Anexo V (quadro 3-b) do TR e foi atualizada a lista da equipe, conforme item 7.5 do TR.</td><td></td><td></td></tr>
<tr><td>2.6</td><td>Em caso de horas trabalhadas a menos, foi realizado o registro do total de horas não cumpridas?</td><td></td><td></td></tr>
<tr><td>2.7</td><td>Em caso de horas trabalhadas além do total contratado, foi realizado o registro total de horas excedentes? (Obs. O TR veda horas excedentes)</td><td></td><td></td></tr>
<tr><td>2.8</td><td>As ausências em decorrências de férias, afastamento médicos e faltas injustificadas estão sendo cobertas no mesmo dia, conforme item 10.1.2.2 e 10.1.2.3 do TR?</td><td></td><td></td></tr>
<tr><td>2.9</td><td>Os pedidos de substituição estão sendo atendidos em até 48 horas, conforme 10.1.2.5 do TR?</td><td></td><td></td></tr>
<tr><td>3</td><td>Uniforme</td><td></td><td></td></tr>
<tr><td>3.1</td><td>Os funcionários estão uniformizados desde o primeiro dia conforme item 8.1 do TR?</td><td></td><td></td></tr>
<tr><td>3.2</td><td>Os uniformes não apresentam símbolo ou logo da contratada conforme 8.4 do TR?</td><td></td><td></td></tr>
<tr><td>3.3</td><td>Os uniformes estão no padrão definido para o posto, conforme definições do TR? (Recepção - item 8.6 do TR)</td><td></td><td></td></tr>
<tr><td>3.4</td><td>Os uniformes estão limpos e em bom estado, conforme item 10.1.1.4 do TR?</td><td></td><td></td></tr>
<tr><td>3.5</td><td>Os funcionários estão devidamente identificados com crachás, conforme item 8.2 do TR?</td><td></td><td></td></tr>
<tr><td>4</td><td>Pagamento do serviço</td><td></td><td></td></tr>
<tr><td>4.1</td><td>A fórmula de faturamento do serviço está de acordo com o item 4 do termo de referência, inclusive quanto a eventuais descontos?</td><td></td><td></td></tr>
<tr><td>4.2</td><td>O cálculo de para desconto de faltas obedece a fórmula prevista no TR?</td><td></td><td></td></tr>
<tr><td>4.3</td><td>Os salários, encargos e benefícios estão sendo pagos conforme valores definidos na planilha de custos?</td><td></td><td></td></tr>
<tr><td>4.4</td><td>Em caso de convenção ou acordo coletivo da categoria após a assinatura do contrato, os salários, encargos e benefícios estão sendo pagos conforme valores definidos? (verificar o ajuste na planilha de custos)</td><td></td><td></td></tr>
<tr><td>4.5</td><td>Foram apresentadas as documentações obrigatórias para fins de liquidação?</td><td></td><td></td></tr>
<tr><td>4.6</td><td>A documentação exigida por amostragem (FOPGAG e Contracheques) representam os valores contratados e foram entregues no prazo de no máximo 15 dias, conforme quadro 3- d do TR?</td><td></td><td></td></tr>
<tr><td>4.7</td><td>A nota fiscal possui os requisitos de conformidade previstos no checklist do manual da CGM?</td><td></td><td></td></tr>
<tr><td>5</td><td>Outras obrigações</td><td></td><td></td></tr>
<tr><td>5.1</td><td>A contratada apresentou e identificou os bens de sua propriedade, conforme item 10.1.3.14 do TR?</td><td></td><td></td></tr>
<tr><td>5.2</td><td>A contratada mantém preposto conforme item 10.1.3.15 do TR?</td><td></td><td></td></tr>
<tr><td>6</td><td>Encerramento do contrato</td><td></td><td></td></tr>
<tr><td>6.1</td><td>Foi apresentada a documentação prevista no quadro 3 -c do TR?</td><td></td><td></td></tr>
<tr><td>7</td><td>Pontos de atenção</td><td></td><td></td></tr>
<tr><td>7.1</td><td>O serviço está sendo bem avaliado pelo público usuário?</td><td></td><td></td></tr>
<tr><td>7.2</td><td>O preposto está atuando de forma a resolver os problemas e responder aos questionamentos pertinentes?</td><td></td><td></td></tr>
</table>


----- manual, cronograma em paisagem (p.47) (página 47, índice 46): 1 tabela(s) cabeça

<table>
<tr><td colspan="13">CRONOGRAMA DE FISCALIZAÇÃO CONTRATO XXXX/20XXX</td></tr>
<tr><td colspan="13">Processo:</td></tr>
<tr><td>Responsável</td><td>Tarefas</td><td>Janeiro</td><td>Fevereiro</td><td>Março</td><td>Abril</td><td>Maio</td><td>Junho</td><td>Julho</td><td>Agosto</td><td>Setembro</td><td>Outubro</td><td>Novembro</td></tr>
<tr><td>(Nome do responsável)</td><td>1.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>2.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>3.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>4.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>5.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>6.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>7.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>8.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>9.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>(Nome do responsável)</td><td>10.(descrever tarefas)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
</table>
```
