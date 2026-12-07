# DAN-0004 — Fase 2: Tabela sem Bordas Desenhadas (perda silenciosa de estrutura tabular)

**Status:** Active
**ADR Relacionado:** nenhum ainda
**Última atualização:** 2026-12-07

## Contexto

O grill-me da Fase 2 fechou o parser de tabela na opção "reconstruir a grade a partir da própria geometria vetorial nativa" (linhas de `get_drawings()` já mapeadas na Fase 1; células = retângulos entre cruzamentos). A escolha é exata por construção — não reestima por pixel nem por heurística o que já se conhece com precisão de ponto.

A consequência direta: **uma tabela alinhada apenas por espaçamento, sem linhas desenhadas, não produz vetor nenhum.** Ela nunca chega ao branch "tabela" da cascata de roteamento (que exige grade ortogonal regular), é roteada como texto/glifos e sai do pipeline como parágrafos soltos. A estrutura de linhas e colunas se perde.

## Por que este DAN é mais grave que o DAN-0002 e o DAN-0003

Diferença de natureza, não de grau:

| | DAN-0002 / DAN-0003 | DAN-0004 (este) |
|---|---|---|
| Efeito | Objetos distintos são **fundidos** — nada desaparece, a geometria continua no mapa | Estrutura tabular **desaparece** — vira parágrafo, sem vestígio de que era tabela |
| Visibilidade | Detectável na inspeção (um objeto grande demais salta aos olhos) | **Silenciosa** — a saída parece texto legítimo e bem-formado |
| Evidência atual | Só em PDF sintético, construído para estressar o limite | Padrão comum em documentos institucionais reais |
| Impacto no consumidor | Baixo — a Fase 3 ainda tem os dados | Alto — o LLM que consome o `.md` não tem como saber que havia uma tabela |

O ponto crítico é a **silenciosidade**: os outros dois falham de forma ruidosa e auditável; este falha produzindo saída plausível. Isso viola o princípio de fidelidade sem disparar nenhum alarme.

## Diretrizes Estáveis

- O parser de tabela da Fase 2 opera **apenas** sobre grade vetorial explícita. Nenhuma inferência de tabela a partir de alinhamento de texto nesta versão.
- Nenhum motor de tabela baseado em pixel/heurística (`find_tables()`, Camelot, `TableRecPredictor`) é acionado como fallback nesta versão — reestimar por aproximação o que temos exato é justamente o que a decisão rejeitou.

## Restrições Conhecidas

- **Diferente do DAN-0002 e do DAN-0003, a detecção NÃO é adiada junto com a correção.** Por ser falha silenciosa, o adiamento aceitável é o da *correção*, não o da *visibilidade*. Sem sinal de auditoria, o gatilho de reabertura abaixo nunca dispararia — ninguém teria como perceber o problema.
- **Mecanismo de detecção definido, sem dependência nova:** `pagina.find_tables(strategy="text")` do PyMuPDF (`TABLE_STRATEGIES = ["lines", "lines_strict", "text", "explicit"]`, `pymupdf/table.py:352`), usado **apenas como bandeira de auditoria, nunca como parser**. A estratégia `"text"` infere colunas do alinhamento das palavras, em região onde não existe vetor algum — logo o argumento que rejeitou o `find_tables()` como parser no ramo 4 (não reestimar por heurística o que já temos exato) não se aplica: aqui não há nada exato a preservar. E como o resultado só levanta suspeita, não produz conteúdo, a taxa de falso positivo que inviabilizaria seu uso como parser é tolerável.
  - **Ponto cego conhecido:** `strategy="text"` depende de texto nativo para alinhar. Em documento cujo texto é glifo vetorial (caso do `Cinco_Pag_teste_inicial..pdf`) ela não acusa nada. A detecção nasce cega exatamente na classe de documento que já sabemos ter no corpus. Mitigação aceita: é também a classe em que todo o conteúdo já é degradado e depende de OCR; o risco de tabela sem bordas é estruturalmente maior em PDF exportado de editor, que tem texto nativo.
- **Segundo sinal, do OCR, desde a frente A1 da reabertura da Fase 2 (2026-12-01):** um bloco `Table` do OCR de página inteira que não corresponde a nenhuma grade nossa e lê o texto nativo por baixo transfere a ele o rótulo `Table` (`reconciliacao._destino_dos_blocos_table`, `bloco_le_o_texto`). Texto nativo com o rótulo de um bloco de tabela fora de qualquer grade é, portanto, tabela que o VLM viu e a geometria não — `Table`, ou outro rótulo com HTML de tabela (`Form`, `TableOfContents`: desde a revisão da frente A1, 2026-12-07, o bloco de tabela é decidido também pelo HTML). O bloco que lê uma grade nossa não rotula nada: o descartado não fornece rótulo, e o que substitui a grade, ou sai inteiro ao lado de grades mistas, não subtrai nem rotula o nativo por baixo. Primeiro caso real: o quadro "SOLICITAÇÃO DE ESCLARECIMENTOS E PROVIDÊNCIAS / Contrato nº: / Processo de contratação:" da p.41 do manual — uma tabela de uma coluna com moldura de duas verticais, que não forma grade (a classificação exige três fronteiras em cada direção); os três textos nativos saem como parágrafos, rotulados `Table`. Ao contrário do `find_tables(strategy="text")`, este sinal não fica cego em documento de glifo vetorial: lá o bloco `Table` sem grade vira conteúdo, o `<table>` do OCR, e a estrutura chega ao Markdown. Nada lê o rótulo hoje; é auditoria.
- Limitação documentada explicitamente na docstring do módulo de tabela: *"tabela sem bordas desenhadas não é reconhecida como tabela — limitação conhecida, ver DAN-0004."*
- Exemplos reais devem entrar no corpus de golden-files assim que surgirem.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Inferência de estrutura tabular por alinhamento de texto **como correção** — isto é, aceitar a saída de `find_tables(strategy="text")` e emitir tabela de verdade a partir dela | Alto risco de falso positivo: texto em duas colunas de layout viraria tabela indevidamente. Sem evidência do volume real, ajustar esse limiar seria chute. **Nota:** o mesmo algoritmo já é adotado como *detecção* (ver Restrições Conhecidas) — o que fica adiado é confiar nele para produzir conteúdo, não para levantar suspeita. |
| Acionar `TableRecPredictor` do Surya como segunda opinião em regiões suspeitas | Depende do backend VLM local (Ramo 3) estar validado e do custo de tempo medido. Só faz sentido se a telemetria mostrar que o caso ocorre com frequência relevante. |
| Distinguir tabela sem bordas de tabela com bordas parciais (só linha sob o cabeçalho) | Caso intermediário, ainda não observado no corpus. |

## Mesma família: tabela com bordas que o parser não lê como bordas (2026-11-05)

Registrado na reabertura da Fase 2 (frente B, sombreado não é fronteira; `docs/validacao/fase2-reabertura-B-sombreado.md`). Nos três casos a tabela tem bordas desenhadas, mas o parser não as reconhece como traços, e o efeito é o deste DAN — a estrutura se perde sem aviso, o texto não. Nenhum caso no corpus (manual: bordas de 0,24 a 0,96 pt, um desenho por segmento; Diário Oficial: traços degenerados).

| Caso | Efeito | Origem |
|---|---|---|
| Borda preenchida mais grossa que 2 pt (`TOLERANCIA_COLAPSO`) em todas as linhas da tabela | não é grade; texto sai como parágrafo | regra da reabertura: retângulo mais espesso que a tolerância é área (sombreado), não linha |
| Moldura externa ou separador mais grossos que 2 pt sobre bordas internas finas | grade encolhe para o miolo de bordas finas (texto das linhas e colunas externas sai fora da tabela) ou duas linhas saem fundidas | mesma regra; antes dela estes casos saíam certos |
| Célula desenhada como retângulo traçado, ou grade inteira desenhada num caminho só | não é grade | contrato entre orquestrador e parser, anterior à reabertura: só a caixa de cada caminho de `get_drawings()` chega ao parser (`rect`), não os segmentos dentro dele (`items`); um caminho com 7 segmentos chega como uma caixa de 240x40 pt |

A troca do primeiro e do segundo caso foi aceita pelo usuário em 2026-11-07, com a medição na mão: o sombreado contado como borda quebrava cinco das dez tabelas reais do corpus. Os três estão fixados ou descritos em `fase2/tabela.py` (`_orientacao`) e em `tests/fase2/test_tabela.py`.

**Gatilho:** o primeiro documento real com qualquer um dos três. Para o terceiro, a correção é ler os segmentos (`items`) de cada caminho no orquestrador da Fase 2; para os dois primeiros, duas regras estruturais foram esboçadas ao fechar a frente B (contar retângulo grosso fora do miolo de bordas finas; contar retângulo grosso que um traço fino perpendicular atravessa ou no qual termina), nenhuma medida — por raciocínio sobre os casos já medidos, a primeira não resolve o separador e a segunda reabre o falso positivo do título sobre barra do Diário Oficial, onde uma marca de letra de 0,6 pt encosta na borda do fundo cinza.

## Não-Objetivos da Fase Atual

- Qualquer inferência de tabela a partir de alinhamento de texto.
- Qualquer fallback automático para motor de tabela baseado em pixel.
- Correção do caso de bordas parciais.

## Gatilhos Futuros

- **Primeiro caso confirmado** de tabela sem bordas em um documento-alvo real — no corpus atual (`docs/Testes_PDF/`) o caso ainda não foi verificado, principalmente no manual de 48 páginas, que nunca passou pelo pipeline.
- **Sinal de auditoria acumulando ocorrências** — se a marcação exigida em "Restrições Conhecidas" começar a apontar volume relevante, reabrir mesmo sem reclamação de fidelidade.
- **Golden-file revelando o erro** — um trecho que deveria ser tabela e saiu como parágrafo.
- **Ao reabrir:** ao contrário do DAN-0002/0003, não começar por telemetria (ela já é requisito desde o início aqui, via `find_tables(strategy="text")`) — começar direto pela avaliação das duas rotas de correção adiadas acima, escolhendo pela taxa de falso positivo medida no corpus real, que a própria telemetria já terá acumulado.
