# Validação do item 8 da Fase 3 — serialização de tabela (sem modelo)

- **Data:** 2026-10-30
- **Módulo:** `src/pdf_extractor/fase3/serializacao.py`, segunda parte (`serializar_tabela`, `e_continuacao`; Ramo 5 do grill-me da Fase 3 — pipe-table GFM sem célula mesclada, HTML com `rowspan`/`colspan` quando há; tabela cortada entre páginas, ligada pelo item 6, emitida uma vez)
- **Script:** `scripts/validar_serializacao.py` (Parte 4; as Partes 2 e 3 também passaram a serializar as tabelas das páginas mostradas)
- **Pipeline:** sem modelo (introspecção nativa, classificação e reconstrução de grade da Fase 2, reconciliação com OCR vazio, itens 3, 5 e 6 da Fase 3) — a máquina canônica segue fora de alcance; como célula só recebe texto nativo (DAN-0006), o OCR não mudaria o conteúdo das células
- **Pesquisa que precedeu o desenho:** `docs/validacao/fase3-item8-tabela-pesquisa.md`

> Artefato de inspeção humana. NÃO é golden-file — não há gabarito aprovado.

## Contagem

| Documento | Trechos de tabela | Ligações do item 6 | Tabelas finais | Pipe | HTML |
|---|---|---|---|---|---|
| Manual (48 p.) | 10 | 1 (p.43→44, 5 linhas de cabeçalho descartadas) | 9 | 1 (p.37, toda vazia) | 8 |
| Sintético (23 p.) | 23 | 9 | 14 | 8 | 6 |

Os números batem com a medição da pesquisa (feita com um protótipo descartável): toda tabela com título mesclado vai para HTML; as cadeias concordam no modo nos dois trechos.

## Leitura

- **Anexo D (p.40), HTML 21×7:** título, "Contrato n°:" e "Processo de contratação:" como `colspan="7"`; os cinco rótulos de coluna que caíram em célula saem na linha 4; nove linhas de dados vazias (formulário) e oito linhas `colspan="7"` vazias no fim. Os dois rótulos restantes ("Ocorrência saneada? (S/N) Observação") e as instruções de preenchimento não estão na tabela: saem como parágrafos depois dela, porque o PyMuPDF os entregou num bloco que atravessa colunas (DAN-0006, reabertura decidida).
- **Checklist G1 (p.43→44), HTML 58×4, uma tabela só:** as cinco linhas descartadas da continuação são exatamente as cinco primeiras da p.43 (título mesclado, "Processo de contratação:", "Favorecido:", "Mês de competência:", rótulos fundidos); `<tr></tr>` na linha 7 e na linha 47 (linhas cobertas só por `rowspan` vindo de cima — sem elas, todo `rowspan` seguinte deslocaria uma linha); "3.3" é a última linha da p.43 e "3.4" a primeira mantida da p.44, sem emenda visível. O "1.1" na célula da coluna 1 junto com a descrição, e as linhas de seção ("1 Início dos serviços") fora da tabela, são o achado do DAN-0006, não deste item.
- **Cronograma (p.47), HTML 14×13:** `rowspan="2"` nas colunas de meses do cabeçalho (geometria real: uma divisória decorativa só sob as duas primeiras colunas — achado do item 3 da Fase 2 — e, pela pesquisa, fronteira fantasma do sombreado); só duas células com texto, o cabeçalho e as dez linhas saíram soltos. O `'D'` truncado de "Dezembro" fica fora da grade (região órfã) e não entra na tabela.
- **Sintético:** caso 1 (título mesclado) em HTML com as 2 linhas repetidas descartadas; caso 3 (cadeia de três páginas, 36+39+8 linhas, 1 repetida em cada ligação) em uma pipe-table de 81 linhas sem emenda; caso 11 (formulário em branco cortado) em HTML com as linhas vazias preservadas — a contagem de linhas do formulário é informação. A linha de rótulos sai `|  | Item Descrição Valor |  |` em todas as tabelas do sintético: é a linha fundida numa célula pelo PyMuPDF, o mesmo achado do DAN-0006.
- **Partes 2 e 3:** as páginas 4 e 5 do manual não têm tabela; a página do caso 9 do sintético mostra o rodapé "Página 18" no topo como bloco repetido e a tabela como pipe-table no corpo.

## Revisão adversarial (mesmo dia, depois desta saída)

Dois agentes independentes — conformidade com o desenho aprovado e docstrings; ~140 entradas adversas contra `serializar_tabela`, renderizadas com o cmarkgfm do GitHub — não acharam discrepância grave com o desenho. Corrigido no módulo, sem mudar nada do que esta saída mostra (o script foi reexecutado: Markdown idêntico, só o tempo do pipeline variou):

- tabela com falha registrada deixou de ser candidata a ligação no item 6 (o detector ligava, o item 8 recusava a cabeça e as linhas da continuação não sairiam em lugar nenhum; inalcançável hoje, lacuna de contrato fechada);
- `|` escapado também dentro de `<code>`/`<kbd>`/`<samp>` em célula (o GFM exige `\|` em code span; sem isso a tabela inteira deixava de ser reconhecida);
- tabela aninhada sem mescla e `<tr>` sem célula levam o `<table>` do OCR a HTML;
- `_cadeia` só verifica a cadeia percorrida e recusa também duas ligações chegando ao mesmo trecho; verificação de ciclo removida por inalcançável; `continuidades` materializada e sem repetição; `ContinuidadeTabela` recusa trecho que continua a si mesmo;
- `<p></p>` antes do primeiro parágrafo não gera `<br>`; texto solto antes ou depois de um `<p>` em célula ganha `<br>`;
- docstrings: "mescla em qualquer linha mantida"; HTML preservado reescrito pelo BeautifulSoup (entidades, atributos em ordem alfabética); `<` seguido de letra em célula é limitação com perda até a reabertura da Fase 2; barra invertida do texto não é escapada.

Para o item 11: juntar blocos com linha em branco (um parágrafo colado ao `</table>` é engolido pelo bloco HTML) e verificar que toda continuação tem uma cabeça que não é continuação. Medido de passagem: tabela 500×5 em 0,36 s (pipe) e 0,15 s (HTML); cadeia de 50 trechos em 46 ms.

## Pendente

- Rodar com OCR real quando a máquina canônica voltar (muda rótulos e imagens, não as células).
- Depois da reabertura do item 5 da Fase 2 (repartir pelas células; sombreado como fronteira, decisão de 2026-10-30), reexecutar: a linha de rótulos deve virar `| Item | Descrição | Valor |` e as linhas-fatia espúrias do manual devem sumir.

## Saída do script — Parte 3 (página do caso 9, agora com a tabela)

```text
==============================================================================
PARTE 3 — sintético de tabela continuada: blocos repetidos do item 3 serializados
==============================================================================

23 páginas, 1 bloco(s) repetido(s)

----- bloco nas páginas (índices) (17, 18)

Página 18

*(repetido nas páginas 18–19; contador de 18 a 19)*


----- página 18 (índice 17): 2 nó(s), toda_ocr=False

Caso 9: banner e rodapé numerado

|  | Item Descrição Valor |  |
| --- | --- | --- |
|  | 1 Descrição do item 1 10,00 |  |
|  | 2 Descrição do item 2 20,00 |  |
|  | 3 Descrição do item 3 30,00 |  |
|  | 4 Descrição do item 4 40,00 |  |
|  | 5 Descrição do item 5 50,00 |  |
|  | 6 Descrição do item 6 60,00 |  |
|  | 7 Descrição do item 7 70,00 |  |
|  | 8 Descrição do item 8 80,00 |  |
|  | 9 Descrição do item 9 90,00 |  |
|  | 10 Descrição do item 10 100,00 |  |
|  | 11 Descrição do item 11 110,00 |  |
|  | 12 Descrição do item 12 120,00 |  |
|  | 13 Descrição do item 13 130,00 |  |
|  | 14 Descrição do item 14 140,00 |  |
|  | 15 Descrição do item 15 150,00 |  |
|  | 16 Descrição do item 16 160,00 |  |
|  | 17 Descrição do item 17 170,00 |  |
|  | 18 Descrição do item 18 180,00 |  |
|  | 19 Descrição do item 19 190,00 |  |
|  | 20 Descrição do item 20 200,00 |  |
|  | 21 Descrição do item 21 210,00 |  |
|  | 22 Descrição do item 22 220,00 |  |
|  | 23 Descrição do item 23 230,00 |  |
|  | 24 Descrição do item 24 240,00 |  |
|  | 25 Descrição do item 25 250,00 |  |
|  | 26 Descrição do item 26 260,00 |  |
|  | 27 Descrição do item 27 270,00 |  |
|  | 28 Descrição do item 28 280,00 |  |
|  | 29 Descrição do item 29 290,00 |  |
|  | 30 Descrição do item 30 300,00 |  |
|  | 31 Descrição do item 31 310,00 |  |
|  | 32 Descrição do item 32 320,00 |  |
|  | 33 Descrição do item 33 330,00 |  |
|  | 34 Descrição do item 34 340,00 |  |
|  | 35 Descrição do item 35 350,00 |  |
|  | 36 Descrição do item 36 360,00 |  |
|  | 37 Descrição do item 37 370,00 |  |
|  | 38 Descrição do item 38 380,00 |  |
|  | 39 Descrição do item 39 390,00 |  |
|  | 40 Descrição do item 40 400,00 |  |
```

## Saída do script — Parte 4 (tabelas reais)

```text
==============================================================================
PARTE 4 — item 8: tabelas reais do manual e do sintético, com a ligação do item 6
==============================================================================

manual: 10 trecho(s) de tabela, 1 ligação(ões), 9 tabela(s) final(is): 1 pipe, 8 HTML; linhas de Markdown por tabela: mín 6, máx 60
sintético: 23 trecho(s) de tabela, 9 ligação(ões), 14 tabela(s) final(is): 8 pipe, 6 HTML; linhas de Markdown por tabela: mín 7, máx 82

----- manual, Anexo D (mapa de ocorrências) (página 40, índice 39): 1 tabela(s) cabeça

<table>
<tr><td colspan="7">Mapa consolidado de ocorrências da execução do contrato</td></tr>
<tr><td colspan="7">Contrato n°:</td></tr>
<tr><td colspan="7">Processo de contratação:</td></tr>
<tr><td>Data da ocorrência</td><td>Natureza (Técnica ou Administrativa)</td><td>Descrição da ocorrência</td><td>Providências adotadas pelo órgão/entidade</td><td>Providências adotadas pela empresa</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td colspan="7"></td></tr>
<tr><td colspan="7"></td></tr>
<tr><td colspan="7"></td></tr>
<tr><td colspan="7"></td></tr>
<tr><td colspan="7"></td></tr>
<tr><td colspan="7"></td></tr>
<tr><td colspan="7"></td></tr>
<tr><td colspan="7"></td></tr>
</table>


----- manual, checklist G1 cortado entre as páginas 43 e 44 (página 43, índice 42): 1 tabela(s) cabeça

ligação com a página seguinte: 5 linha(s) de cabeçalho descartada(s) da continuação 32x4:
    <tr><td colspan="4">CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL</td></tr>
    <tr><td colspan="4">Processo de contratação:</td></tr>
    <tr><td colspan="4">Favorecido:</td></tr>
    <tr><td colspan="4">Mês de competência:</td></tr>
    <tr><td></td><td>Item Procedimento de verificação  Sim/Não/NA Observação</td><td></td><td></td></tr>

<table>
<tr><td colspan="4">CHEKCLIST CONTRATO XXX/202X - APOIO OPERACIONAL</td></tr>
<tr><td colspan="4">Processo de contratação:</td></tr>
<tr><td colspan="4">Favorecido:</td></tr>
<tr><td colspan="4">Mês de competência:</td></tr>
<tr><td></td><td>Item Procedimento de verificação Sim/Não/NA Observação</td><td></td><td></td></tr>
<tr><td rowspan="3"></td><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td></tr>
<tr></tr>
<tr><td></td><td>1.1 A contratada iniciou os serviços em até 15 dias da assinatura do contrato, conforme item 6.1 do TR?</td><td></td><td></td></tr>
<tr><td>1.2</td><td>A contratada apresentou à fiscalização do contrato, em até 15 dias do início do contrato, todos os documentos e comprovantes descritos no item 1 do Anexo V do TR? (quadro 3 - a e 3-b)</td><td></td><td></td></tr>
<tr><td></td><td>1.3 Houve definição pela CGM das distribuição dos postos ou da rotina de execução dos serviços?</td><td></td><td></td></tr>
<tr><td></td><td>1.4 Houve definição pela CGM do horário a ser cumprido, obedecendo a carga horária máxima contratada?</td><td></td><td></td></tr>
<tr><td></td><td>1.5 Foi apresentada a lista de funcionários alocados para a execução dos serviços na forma prevista no item 10.1.2.1 do TR?</td><td></td><td></td></tr>
<tr><td></td><td>1.6 A contratada implementou o PPRA, conforme item 10.1.3.10 do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td></td><td>2.3 O controle diário de frequência está sendo preenchido e monitorado diariamente?</td><td></td><td></td></tr>
<tr><td></td><td>2.4 O controle mensal de frequência está sendo preenchido e representa a consolidação do controle mensal?</td><td></td><td></td></tr>
<tr><td></td><td>2.5 Em caso de substituição, foi apresentada a documentação descrita no item 2 do Anexo V (quadro 3-b) do TR e foi atualizada a lista da equipe, conforme item 7.5 do TR.</td><td></td><td></td></tr>
<tr><td></td><td>2.6 Em caso de horas trabalhadas a menos, foi realizado o registro do total de horas não cumpridas?</td><td></td><td></td></tr>
<tr><td></td><td>2.7 Em caso de horas trabalhadas além do total contratado, foi realizado o registro total de horas excedentes? (Obs. O TR veda horas excedentes)</td><td></td><td></td></tr>
<tr><td></td><td>2.8 As ausências em decorrências de férias, afastamento médicos e faltas injustificadas estão sendo cobertas no mesmo dia, conforme item 10.1.2.2 e 10.1.2.3 do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td>3.1 Os funcionários estão uniformizados desde o primeiro dia conforme item 8.1 do TR?</td><td></td><td></td></tr>
<tr><td></td><td>3.2 Os uniformes não apresentam símbolo ou logo da contratada conforme 8.4 do TR?</td><td></td><td></td></tr>
<tr><td></td><td>3.3 Os uniformes estão no padrão definido para o posto, conforme definições do TR? (Recepção - item 8.6 do TR)</td><td></td><td></td></tr>
<tr><td rowspan="3"></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td>3.4 Os uniformes estão limpos e em bom estado, conforme item 10.1.1.4 do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td>4.1 A fórmula de faturamento do serviço está de acordo com o item 4 do termo de referência, inclusive quanto a eventuais descontos?</td><td></td><td></td></tr>
<tr><td></td><td>4.2 O cálculo de para desconto de faltas obedece a fórmula prevista no TR?</td><td></td><td></td></tr>
<tr><td></td><td>4.3 Os salários, encargos e benefícios estão sendo pagos conforme valores definidos na planilha de custos?</td><td></td><td></td></tr>
<tr><td>4.4</td><td>Em caso de convenção ou acordo coletivo da categoria após a assinatura do contrato, os salários, encargos e benefícios estão sendo pagos conforme valores definidos? (verificar o ajuste na planilha de custos)</td><td></td><td></td></tr>
<tr><td></td><td>4.5 Foram apresentadas as documentações obrigatórias para fins de liquidação?</td><td></td><td></td></tr>
<tr><td>4.6</td><td>A documentação exigida por amostragem (FOPGAG e Contracheques) representam os valores contratados e foram entregues no prazo de no máximo 15 dias, conforme quadro 3- d do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td rowspan="3"></td><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td></tr>
<tr></tr>
<tr><td></td><td>5.1 A contratada apresentou e identificou os bens de sua propriedade, conforme item 10.1.3.14 do TR?</td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td rowspan="2"></td><td></td><td rowspan="2"></td><td rowspan="2"></td></tr>
<tr><td></td></tr>
<tr><td></td><td></td><td></td><td></td></tr>
</table>


----- manual, cronograma em paisagem (página 47, índice 46): 1 tabela(s) cabeça

<table>
<tr><td colspan="13">CRONOGRAMA DE FISCALIZAÇÃO CONTRATO XXXX/20XXX</td></tr>
<tr><td colspan="13">Processo:</td></tr>
<tr><td></td><td></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td><td rowspan="2"></td></tr>
<tr><td></td><td></td></tr>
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


----- sintético, caso 1 (título mesclado, cabeçalho repetido) (página 1, índice 0): 1 tabela(s) cabeça

ligação com a página seguinte: 2 linha(s) de cabeçalho descartada(s) da continuação 10x3:
    <tr><td colspan="3">Tabela 1 - Ocorrências do contrato</td></tr>
    <tr><td></td><td>Item Descrição Valor</td><td></td></tr>

<table>
<tr><td colspan="3">Tabela 1 - Ocorrências do contrato</td></tr>
<tr><td></td><td>Item Descrição Valor</td><td></td></tr>
<tr><td></td><td>1 Descrição do item 1 10,00</td><td></td></tr>
<tr><td></td><td>2 Descrição do item 2 20,00</td><td></td></tr>
<tr><td></td><td>3 Descrição do item 3 30,00</td><td></td></tr>
<tr><td></td><td>4 Descrição do item 4 40,00</td><td></td></tr>
<tr><td></td><td>5 Descrição do item 5 50,00</td><td></td></tr>
<tr><td></td><td>6 Descrição do item 6 60,00</td><td></td></tr>
<tr><td></td><td>7 Descrição do item 7 70,00</td><td></td></tr>
<tr><td></td><td>8 Descrição do item 8 80,00</td><td></td></tr>
<tr><td></td><td>9 Descrição do item 9 90,00</td><td></td></tr>
<tr><td></td><td>10 Descrição do item 10 100,00</td><td></td></tr>
<tr><td></td><td>11 Descrição do item 11 110,00</td><td></td></tr>
<tr><td></td><td>12 Descrição do item 12 120,00</td><td></td></tr>
<tr><td></td><td>13 Descrição do item 13 130,00</td><td></td></tr>
<tr><td></td><td>14 Descrição do item 14 140,00</td><td></td></tr>
<tr><td></td><td>15 Descrição do item 15 150,00</td><td></td></tr>
<tr><td></td><td>16 Descrição do item 16 160,00</td><td></td></tr>
<tr><td></td><td>17 Descrição do item 17 170,00</td><td></td></tr>
<tr><td></td><td>18 Descrição do item 18 180,00</td><td></td></tr>
<tr><td></td><td>19 Descrição do item 19 190,00</td><td></td></tr>
<tr><td></td><td>20 Descrição do item 20 200,00</td><td></td></tr>
<tr><td></td><td>21 Descrição do item 21 210,00</td><td></td></tr>
<tr><td></td><td>22 Descrição do item 22 220,00</td><td></td></tr>
<tr><td></td><td>23 Descrição do item 23 230,00</td><td></td></tr>
<tr><td></td><td>24 Descrição do item 24 240,00</td><td></td></tr>
<tr><td></td><td>25 Descrição do item 25 250,00</td><td></td></tr>
<tr><td></td><td>26 Descrição do item 26 260,00</td><td></td></tr>
<tr><td></td><td>27 Descrição do item 27 270,00</td><td></td></tr>
<tr><td></td><td>28 Descrição do item 28 280,00</td><td></td></tr>
<tr><td></td><td>29 Descrição do item 29 290,00</td><td></td></tr>
<tr><td></td><td>30 Descrição do item 30 300,00</td><td></td></tr>
<tr><td></td><td>31 Descrição do item 31 310,00</td><td></td></tr>
<tr><td></td><td>32 Descrição do item 32 320,00</td><td></td></tr>
<tr><td></td><td>33 Descrição do item 33 330,00</td><td></td></tr>
<tr><td></td><td>34 Descrição do item 34 340,00</td><td></td></tr>
<tr><td></td><td>35 Descrição do item 35 350,00</td><td></td></tr>
<tr><td></td><td>36 Descrição do item 36 360,00</td><td></td></tr>
<tr><td></td><td>37 Descrição do item 37 370,00</td><td></td></tr>
<tr><td></td><td>38 Descrição do item 38 380,00</td><td></td></tr>
<tr><td></td><td>39 Descrição do item 39 390,00</td><td></td></tr>
<tr><td></td><td>40 Descrição do item 40 400,00</td><td></td></tr>
<tr><td></td><td>41 Descrição do item 41 410,00</td><td></td></tr>
<tr><td></td><td>42 Descrição do item 42 420,00</td><td></td></tr>
</table>


----- sintético, caso 3 (cadeia de três páginas, sem mescla) (página 5, índice 4): 1 tabela(s) cabeça

ligação com a página seguinte: 1 linha(s) de cabeçalho descartada(s) da continuação 39x3:
    <tr><td></td><td>Item Descrição Valor</td><td></td></tr>

|  | Item Descrição Valor |  |
| --- | --- | --- |
|  | 1 Descrição do item 1 10,00 |  |
|  | 2 Descrição do item 2 20,00 |  |
|  | 3 Descrição do item 3 30,00 |  |
|  | 4 Descrição do item 4 40,00 |  |
|  | 5 Descrição do item 5 50,00 |  |
|  | 6 Descrição do item 6 60,00 |  |
|  | 7 Descrição do item 7 70,00 |  |
|  | 8 Descrição do item 8 80,00 |  |
|  | 9 Descrição do item 9 90,00 |  |
|  | 10 Descrição do item 10 100,00 |  |
|  | 11 Descrição do item 11 110,00 |  |
|  | 12 Descrição do item 12 120,00 |  |
|  | 13 Descrição do item 13 130,00 |  |
|  | 14 Descrição do item 14 140,00 |  |
|  | 15 Descrição do item 15 150,00 |  |
|  | 16 Descrição do item 16 160,00 |  |
|  | 17 Descrição do item 17 170,00 |  |
|  | 18 Descrição do item 18 180,00 |  |
|  | 19 Descrição do item 19 190,00 |  |
|  | 20 Descrição do item 20 200,00 |  |
|  | 21 Descrição do item 21 210,00 |  |
|  | 22 Descrição do item 22 220,00 |  |
|  | 23 Descrição do item 23 230,00 |  |
|  | 24 Descrição do item 24 240,00 |  |
|  | 25 Descrição do item 25 250,00 |  |
|  | 26 Descrição do item 26 260,00 |  |
|  | 27 Descrição do item 27 270,00 |  |
|  | 28 Descrição do item 28 280,00 |  |
|  | 29 Descrição do item 29 290,00 |  |
|  | 30 Descrição do item 30 300,00 |  |
|  | 31 Descrição do item 31 310,00 |  |
|  | 32 Descrição do item 32 320,00 |  |
|  | 33 Descrição do item 33 330,00 |  |
|  | 34 Descrição do item 34 340,00 |  |
|  | 35 Descrição do item 35 350,00 |  |
|  | 36 Descrição do item 36 360,00 |  |
|  | 37 Descrição do item 37 370,00 |  |
|  | 38 Descrição do item 38 380,00 |  |
|  | 39 Descrição do item 39 390,00 |  |
|  | 40 Descrição do item 40 400,00 |  |
|  | 41 Descrição do item 41 410,00 |  |
|  | 42 Descrição do item 42 420,00 |  |
|  | 43 Descrição do item 43 430,00 |  |
|  | 44 Descrição do item 44 440,00 |  |
|  | 45 Descrição do item 45 450,00 |  |
|  | 46 Descrição do item 46 460,00 |  |
|  | 47 Descrição do item 47 470,00 |  |
|  | 48 Descrição do item 48 480,00 |  |
|  | 49 Descrição do item 49 490,00 |  |
|  | 50 Descrição do item 50 500,00 |  |
|  | 51 Descrição do item 51 510,00 |  |
|  | 52 Descrição do item 52 520,00 |  |
|  | 53 Descrição do item 53 530,00 |  |
|  | 54 Descrição do item 54 540,00 |  |
|  | 55 Descrição do item 55 550,00 |  |
|  | 56 Descrição do item 56 560,00 |  |
|  | 57 Descrição do item 57 570,00 |  |
|  | 58 Descrição do item 58 580,00 |  |
|  | 59 Descrição do item 59 590,00 |  |
|  | 60 Descrição do item 60 600,00 |  |
|  | 61 Descrição do item 61 610,00 |  |
|  | 62 Descrição do item 62 620,00 |  |
|  | 63 Descrição do item 63 630,00 |  |
|  | 64 Descrição do item 64 640,00 |  |
|  | 65 Descrição do item 65 650,00 |  |
|  | 66 Descrição do item 66 660,00 |  |
|  | 67 Descrição do item 67 670,00 |  |
|  | 68 Descrição do item 68 680,00 |  |
|  | 69 Descrição do item 69 690,00 |  |
|  | 70 Descrição do item 70 700,00 |  |
|  | 71 Descrição do item 71 710,00 |  |
|  | 72 Descrição do item 72 720,00 |  |
|  | 73 Descrição do item 73 730,00 |  |
|  | 74 Descrição do item 74 740,00 |  |
|  | 75 Descrição do item 75 750,00 |  |
|  | 76 Descrição do item 76 760,00 |  |
|  | 77 Descrição do item 77 770,00 |  |
|  | 78 Descrição do item 78 780,00 |  |
|  | 79 Descrição do item 79 790,00 |  |
|  | 80 Descrição do item 80 800,00 |  |


----- sintético, caso 11 (formulário em branco cortado) (página 22, índice 21): 1 tabela(s) cabeça

ligação com a página seguinte: 2 linha(s) de cabeçalho descartada(s) da continuação 6x3:
    <tr><td colspan="3">Tabela 1 - Ocorrências do contrato</td></tr>
    <tr><td></td><td>Item Descrição Valor</td><td></td></tr>

<table>
<tr><td colspan="3">Tabela 1 - Ocorrências do contrato</td></tr>
<tr><td></td><td>Item Descrição Valor</td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
<tr><td></td><td></td><td></td></tr>
</table>
```
