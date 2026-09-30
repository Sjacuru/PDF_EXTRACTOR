# DAN-0004 — Fase 2: Tabela sem Bordas Desenhadas (perda silenciosa de estrutura tabular)

**Status:** Active
**ADR Relacionado:** nenhum ainda
**Última atualização:** 2026-08-06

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
- Limitação documentada explicitamente na docstring do módulo de tabela: *"tabela sem bordas desenhadas não é reconhecida como tabela — limitação conhecida, ver DAN-0004."*
- Exemplos reais devem entrar no corpus de golden-files assim que surgirem.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Inferência de estrutura tabular por alinhamento de texto **como correção** — isto é, aceitar a saída de `find_tables(strategy="text")` e emitir tabela de verdade a partir dela | Alto risco de falso positivo: texto em duas colunas de layout viraria tabela indevidamente. Sem evidência do volume real, ajustar esse limiar seria chute. **Nota:** o mesmo algoritmo já é adotado como *detecção* (ver Restrições Conhecidas) — o que fica adiado é confiar nele para produzir conteúdo, não para levantar suspeita. |
| Acionar `TableRecPredictor` do Surya como segunda opinião em regiões suspeitas | Depende do backend VLM local (Ramo 3) estar validado e do custo de tempo medido. Só faz sentido se a telemetria mostrar que o caso ocorre com frequência relevante. |
| Distinguir tabela sem bordas de tabela com bordas parciais (só linha sob o cabeçalho) | Caso intermediário, ainda não observado no corpus. |

## Não-Objetivos da Fase Atual

- Qualquer inferência de tabela a partir de alinhamento de texto.
- Qualquer fallback automático para motor de tabela baseado em pixel.
- Correção do caso de bordas parciais.

## Gatilhos Futuros

- **Primeiro caso confirmado** de tabela sem bordas em um documento-alvo real — no corpus atual (`docs/Testes_PDF/`) o caso ainda não foi verificado, principalmente no manual de 48 páginas, que nunca passou pelo pipeline.
- **Sinal de auditoria acumulando ocorrências** — se a marcação exigida em "Restrições Conhecidas" começar a apontar volume relevante, reabrir mesmo sem reclamação de fidelidade.
- **Golden-file revelando o erro** — um trecho que deveria ser tabela e saiu como parágrafo.
- **Ao reabrir:** ao contrário do DAN-0002/0003, não começar por telemetria (ela já é requisito desde o início aqui, via `find_tables(strategy="text")`) — começar direto pela avaliação das duas rotas de correção adiadas acima, escolhendo pela taxa de falso positivo medida no corpus real, que a própria telemetria já terá acumulado.
