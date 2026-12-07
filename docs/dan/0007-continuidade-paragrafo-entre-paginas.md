# DAN-0007 — Fase 3: Continuidade de Parágrafo entre Páginas

**Status:** Active
**ADR Relacionado:** (nenhum)
**Última atualização:** 2026-10-27

## Diretrizes Estáveis

Fase 3 não tenta fundir um parágrafo de texto corrido cortado entre o fim de uma página e o início da seguinte. Cada objeto de texto permanece associado à página onde a Fase 1/2 o encontrou; não existe heurística de conteúdo tentando adivinhar se dois blocos adjacentes, em páginas diferentes, são a mesma frase continuada.

## Restrições Conhecidas

A saída final pode apresentar um parágrafo dividido em dois blocos adjacentes (fim de uma página, início da seguinte), sem nenhuma marca indicando que são a mesma frase continuada. O conteúdo integral permanece presente nos dois blocos — nada é perdido, só a apresentação fica em duas partes em vez de uma.

## Áreas de Complexidade Adiadas

| Problema | Motivo do adiamento |
|---|---|
| Detectar se o último parágrafo de uma página continua no início da página seguinte | O sinal documentado na prática (pontuação terminal ausente na última linha, letra minúscula iniciando a primeira linha seguinte, aspas/parênteses "pendurados") é de **conteúdo**, não de geometria — categoria diferente de todo sinal que o projeto usou até aqui (Fase 1 e Fase 2 preferem consistentemente geometria exata sobre heurística de conteúdo: rejeitado `find_tables()` por competir com geometria exata, rejeitado limiar de tamanho puro na classificação, o Ramo 1 da Fase 3 evitou até um "vão mínimo" geométrico). Risco de falso positivo real em português: título sem pontuação terminal, item de lista, abreviação ("art.", "Sr.", número de lei), célula de tabela cortada por acidente — todos terminam sem pontuação "completa" sem serem continuação de parágrafo. Fundir dois blocos que na verdade eram distintos corrompe o texto; não fundir só deixa uma quebra visível — perda de fidelidade menor, e reversível por quem lê a saída, ao contrário de uma fusão errada.
| Distinguir, por conteúdo, a continuação de uma tabela de uma segunda tabela de mesmo modelo sem nada entre elas (registrado em 2026-10-27, item 6 da Fase 3 — continuidade de tabela entre páginas) | Mesmo motivo: o único sinal que separa os dois casos é de conteúdo (numeração dos itens que recomeça, data que muda). A geometria liga as duas — erro visível, sem perda, registrado como limitação em `fase3/continuidade_tabela.py` e no caso 6 do sintético de tabela continuada. Reabrir junto com este DAN, com a mesma exigência de taxa de falso positivo medida |

## Ecossistema de Ferramentas Candidatas

Heurística de pontuação terminal (ausência de `.`/`;`/`:` no fim da última linha da página N) combinada com capitalização da primeira palavra da página N+1 (minúscula sugere continuação) — abordagem mais citada na prática para este problema. Não avaliada a fundo; adiada junto com a decisão de não implementar agora.

## Não-Objetivos da Fase 3

- Fundir parágrafo de texto corrido cortado entre páginas.

## Gatilhos Futuros

- Se a validação empírica da Fase 3 contra documento real (mesmo padrão já usado nos itens 3/5/6/7 da Fase 2) mostrar que parágrafo cortado entre páginas é frequente o bastante para prejudicar legibilidade da saída, reabrir e avaliar a heurística de pontuação/capitalização acima — com taxa de falso positivo medida contra corpus real antes de aceitar, não só contra o caso feliz.
