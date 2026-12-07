# DAN-0003 — Fase 1: Sobreposição de Vetores Nativos (Fusão de Tabelas Sobrepostas)

**Status:** Active
**ADR Relacionado:** nenhum (decisão reversível por construção — não se qualifica para ADR)
**Última atualização:** 2026-12-01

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
  - **Disparado em 2026-10-10, pelo Diário Oficial de teste** (`docs/Testes_PDF/DO_paginas_teste.pdf`, texto todo em glifo vetorial, 6.700–7.500 desenhos por página): a página 2 inteira virou 36 objetos vetoriais (os quadros do organograma e do sumário, cada um com centenas de palavras, são um componente conectado cada — a moldura e as linhas-guia encostam em tudo), e na capa a foto e as três colunas de texto saíram num único grupo. Consequência na reconciliação (item 5 da Fase 2): o primeiro bloco do OCR que encosta no grupo absorve-o inteiro (`glifos_absorvidos=1` para centenas de glifos), o objeto final fica com bbox quase do tamanho da página ("Foto: Marcos de Paula" com 22–575 × 163–742 pt) e, combinado com o descarte de bloco `Table` (DAN-0006), o texto dos quadros se perde. A ordem de leitura (item 5 da Fase 3) tolera os objetos gigantes (regra vertical pela borda superior; moldura que contém o par não separa), mas eles escondem o problema. **Decisão do usuário (2026-10-21):** registrado agora; a separação ativa fica para depois da Fase 3, salvo se a correção agendada do DAN-0006 precisar dela. **A correção do DAN-0006 (frente A1 da reabertura, 2026-12-01) não precisou dela:** o bloco `Table` de cada quadro vira conteúdo e o texto chega ao Markdown. A geometria continua errada pelo mesmo motivo: o grupo gigante de cada quadro é reivindicado pelo `SectionHeader` acima dele, que o toca em 0,3% (organograma) e 0,4% (sumário) (a regra de reivindicação é o primeiro bloco na ordem do OCR que toca — a da maior fração contida daria o grupo ao `Table`, mas piora a ordem de leitura no resto do documento; DAN-0011), e o objeto "PREFEITURA DA CIDADE DO RIO DE JANEIRO" sai com a caixa do quadro inteiro (22–564 × 141–535 pt), enquanto o `<table>` do quadro fica com a caixa estimada pelo VLM. A ordem de leitura da p.2 não se altera (0 de 21 pares fora da ordem do OCR).
- **Golden-files revelando o erro.**
- **Ao reabrir:** mesma abordagem gradual do DAN-0002 — começar por telemetria/detecção (sinalizar grupos suspeitos, sem alterar o agrupamento), só promover para separação ativa se exemplos reais demonstrarem necessidade.
