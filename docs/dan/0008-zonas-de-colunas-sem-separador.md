# DAN-0008 — Fase 3: Zonas de Colunas Empilhadas sem Separador

**Status:** Active
**ADR Relacionado:** (nenhum)
**Última atualização:** 2026-10-21

## Contexto

A ordem de leitura por página (item 5 da Fase 3, `fase3/ordem_leitura.py`) é decidida só por geometria: ordenação topológica por par (Breuel, 2003), sem constante de leiaute. A regra horizontal diz que um objeto inteiramente à esquerda de outro o precede quando nenhum **separador** — outro objeto que cruza a faixa vertical conjunta dos dois e atravessa a calha entre eles — fica entre eles. É o que faz a coluna da esquerda de uma zona ser lida inteira antes da coluna da direita.

Duas zonas de colunas empilhadas na mesma página (dois artigos de duas colunas, um sobre o outro) têm exatamente a geometria de duas colunas longas. Com um separador entre as zonas — título, régua, figura ou tabela de largura total — a regra funciona: o separador bloqueia "a coluna esquerda de baixo precede a coluna direita de cima". **Sem** separador, nada bloqueia, e a coluna esquerda da zona de baixo é lida antes da coluna direita da zona de cima. Medido no sintético de duas colunas (página 3): 4 dos 36 pares invertidos. Breuel (ocropy) e o `ReadingOrderPredictor` do Docling erram da mesma forma nesse caso.

## Diretrizes Estáveis

- A ordem de leitura não usa limiar de vão vertical nem fração de página para "cortar" zonas (decisão do Ramo 1 do grill-me da Fase 3): um corte por vão é a fraqueza documentada do corte XY recursivo, e qualquer valor seria ajuste ao corpus.
- A ordem de leitura não chama modelo algum: é geometria pura sobre o mapa exato da Fase 1/2.
- O erro, quando ocorre, é visível (ordem trocada); nenhum conteúdo se perde.

## Restrições Conhecidas

Mesma família, mesma causa (a regra horizontal dispara entre objetos verticalmente disjuntos quando nada os separa), todas documentadas na docstring do módulo:

- rodapé ou legenda curto, alinhado à esquerda, abaixo de uma zona de colunas e sem cruzar a coluna da direita: lido antes dela (sintético, página 1: 3 de 36 pares). Rodapé repetido entre páginas já saiu do corpo no Ramo 2;
- linha curta centralizada sobre linha curta alinhada à esquerda, como objetos separados (manual real, página 11: "Lei 14.133/2021" sobre "Art. 7º [...]:"). Na granularidade de bloco do OCR de página inteira não ocorreu.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Decidir por conteúdo se a coluna esquerda de baixo continua a de cima (mesmo artigo) ou abre outra zona | O sinal é de **conteúdo** — continuidade de frase, numeração dos atos, assinatura que encerra um ato —, categoria que o projeto evita de propósito (DAN-0007). O padrão da literatura para o Diário Oficial (extração do DOU, IComp/UFAM + JusBrasil, anotado no Ramo 1) é geometria primeiro e modelo de linguagem só nos casos ambíguos; aqui o modelo teria de ser local (ADR-0001), e o OCR/VLM já em uso é o candidato natural |
| Detectar a ambiguidade (duas zonas candidatas sem separador) só para marcar a saída, sem decidir | Exige uma noção de "zona" que o módulo não tem: hoje ele nem sabe que está em dúvida. Um sinal possível, sem constante: pares relacionados só pela regra horizontal cujas faixas verticais não se cruzam em nada |

## Não-Objetivos da Fase 3

- Qualquer limiar de vão vertical para separar zonas.
- Qualquer chamada de modelo dentro da ordem de leitura.

## Gatilhos Futuros

- **Primeiro documento real do corpus** com duas zonas de colunas sem separador em que a ordem saia trocada. O Diário Oficial de teste (5 páginas) não tem o caso: toda troca de zona ali tem régua, título ou figura entre as zonas, e a ordem saiu igual à do OCR em todas as páginas íntegras.
- **Golden-file da Fase 3 revelando a troca.**
- **Ao reabrir:** primeiro a detecção da ambiguidade (marcar), depois a decisão por conteúdo — com taxa de falso positivo medida contra corpus real antes de aceitar, como o DAN-0007 exige para o seu caso.
