# DAN-0003 — Fase 1: Sobreposição de Vetores Nativos (Fusão de Tabelas Sobrepostas)

**Status:** Active
**ADR Relacionado:** nenhum (decisão reversível por construção — não se qualifica para ADR)
**Última atualização:** 2026-07-30

## Contexto

Ao implementar a introspecção nativa real (`introspeccao_nativa.py`), o agrupamento por conectividade de vetores (`geometria.py` + `_extrair_vetores_agrupados`) revelou que duas tabelas nativas sobrepostas no PDF sintético se fundem em um único objeto `VETOR_GRAFICO` — porque algumas linhas de uma tabela cruzam geometricamente linhas da outra, e o agrupamento por conectividade, corretamente por definição, trata pontos de cruzamento como conexão. Confirmado por teste automatizado (`test_pagina2_tabelas_sobrepostas_fundem_em_um_unico_vetor_grafico`).

Mesma causa raiz conceitual do **DAN-0002** (introspecção nativa fundindo objetos que deveriam permanecer distintos quando se sobrepõem espacialmente), mas mecanismo diferente: lá é o agrupamento de blocos de texto do próprio PyMuPDF; aqui é o agrupamento por conectividade que nós mesmos escrevemos (`geometria.py`). Tratado como DAN separado porque o gatilho de reabertura e a ferramenta afetada são distintos.

## Diretrizes Estáveis

- Agrupamento por conectividade (`geometria.py`) é considerado correto como está — nenhuma defesa especial contra fusão de vetores logicamente distintos que se cruzam espacialmente.
- Nenhuma heurística de "isto são duas tabelas, não uma" é implementada nesta primeira versão.

## Restrições Conhecidas

- Limitação documentada explicitamente: *"vetores nativos que se cruzam geometricamente (ex. duas tabelas sobrepostas) são fundidos em um único VETOR_GRAFICO pelo agrupamento por conectividade — limitação conhecida, não corrigida nesta fase."*
- Exemplos reais devem ser incorporados ao corpus de golden-files assim que surgirem.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Heurística para detectar "múltiplos componentes lógicos dentro de um grupo conectado" (ex. por padrão de grade regular vs. irregular, ou densidade de cruzamento) | Sem evidência de que ocorre em documentos reais (só observado no PDF sintético, construído deliberadamente para estressar o limite) |
| Separação ativa de vetores fundidos antes da Fase 2 | Depende de evidência real demonstrando que a fusão causa problema de fidelidade perceptível |

## Não-Objetivos da Fase Atual

- Qualquer heurística de separação de componentes vetoriais fundidos nesta implementação.
- Qualquer tentativa de já classificar um `VETOR_GRAFICO` como "tabela" (mantido como decisão de Fase 2, já confirmada anteriormente).

## Gatilhos Futuros

- **Primeiro caso confirmado** de fusão indevida de vetores em um documento-alvo real (não sintético).
- **Golden-files revelando o erro.**
- **Ao reabrir:** mesma abordagem gradual do DAN-0002 — começar por telemetria/detecção (sinalizar grupos suspeitos, sem alterar o agrupamento), só promover para separação ativa se exemplos reais demonstrarem necessidade.
