# Plano de execução

Documento vivo. Antes de cada micro-passo, consultar este plano e usar o modelo que ele indica; ao fechar o micro-passo, atualizar o estado aqui, no mesmo dia. Criado em 2026-12-11, a pedido do usuário: cada micro-execução com o modelo mais adequado e a janela de contexto controlada.

---

## Quem escolhe o modelo

- **Sessão principal** (a conversa com o usuário): o modelo é escolhido pelo usuário, com `/model`. O assistente não troca o próprio modelo; quando o próximo passo pede outro modelo, ele avisa antes e para.
- **Subagente** (ferramenta Agent): o assistente escolhe o modelo pelo parâmetro `model`. Um *fork* herda o modelo da sessão e ignora o parâmetro: não serve quando o passo pede outro modelo.
- Passo interativo (grill-me, aprovação de desenho, golden-file) só roda na sessão principal: subagente não entrevista o usuário.
- Sem Workflow (orquestração multiagente) e sem ajuste de `effort`, salvo pedido explícito do usuário.

## Níveis dos modelos

Os quatro têm janela de 1M tokens e saída de até 128K. Por isso a janela quase nunca estoura; o que se controla é o ruído e o custo (seção seguinte). Custo relativo por token, aproximado: Haiku ≪ Sonnet < Opus < Fable. O Haiku custa duas ordens de grandeza menos que o Opus; o Fable custa cerca de o dobro do Opus. Estes níveis bastam para planejar: não recarregar a skill `claude-api` só para consultá-los (custa ~20K tokens de contexto).

| Modelo | Papel neste projeto |
|---|---|
| **Fable** | Decisão estratégica: grill-me, anatomia de módulo, revisão adversarial de desenho, PRD. Turnos mais longos; vale quando errar a decisão custa caro de reverter. |
| **Opus** | Execução longa: escrever código e testes de um item, depurar, revisão adversarial de código, pesquisa que decide um ramo. |
| **Sonnet** | Leitura extensa com juízo de relevância (levantamento de fatos, mapa de código), pesquisa de prática que não decide sozinha, rodar validação e redigir o artefato, mover histórico para `docs/fases/`. |
| **Haiku** | Mecânico, com a conclusão curta: varredura de muitos arquivos para localizar símbolos, conferir índices (pendências ↔ documentos, links, a contagem de linhas do `CLAUDE.md`), resumir uma saída de teste longa. |
| **Nenhum** | Git, um ou dois greps, rodar a suíte (`uv run pytest` em segundo plano no Bash): inline. Disparar um subagente para isso custa mais do que economiza. |

## Controle de contexto

- A sessão principal guarda as **decisões**, não o conteúdo dos arquivos. Ler mais de ~300 linhas ou vários arquivos só para tirar uma conclusão é trabalho de subagente, que grava o detalhe em arquivo e devolve um resumo curto com o caminho.
- `docs/fases/fase2.md` e `fase3.md` (mais de 100 KB cada) nunca são lidos inteiros: grep pelo título e leitura só do trecho.
- Saída de comando sempre limitada (`tail`, `head`, `-q`); a suíte completa roda em segundo plano.
- Decisão gravada no documento no momento em que é tomada (`docs/fases/orquestracao.md`, `CONTEXT.md`, DAN, ADR). Assim o `/clear` é sempre seguro.
- `/clear` nos limites naturais: ao fim do grill-me, da anatomia e de cada item; e antes de trocar o modelo da sessão principal. O cache de prompt é por modelo: trocar no meio de uma sessão longa paga o contexto inteiro de novo, enquanto trocar depois do `/clear` não paga nada.
- O revisor independente recebe o código ou o documento, nunca a conclusão de quem o escreveu.

## Retomada depois de `/clear`

1. O `CLAUDE.md` carrega sozinho.
2. Ler este plano e achar a linha "em andamento" da tabela do módulo atual.
3. Ler `docs/fases/orquestracao.md`: o levantamento e as decisões tomadas até aqui.
4. O resto, só o que o passo pedir, por grep.

---

## Módulo atual: camada transversal de orquestração

| # | Micro-passo | Onde roda | Modelo | Por quê | Estado |
|---|---|---|---|---|---|
| 0 | Push de `reorganiza-claude-md`; fast-forward de `fase3-e-reabertura-fase2` até ela | sessão principal | — | git, inline | feito 2026-12-11 |
| 1 | Levantamento antes do grill-me (decidido × em aberto, cada fato com a fonte) em `docs/fases/orquestracao.md` | subagente | Sonnet | leitura extensa com juízo de relevância, sem decisão | feito 2026-12-11 (conferido por amostragem na sessão principal) |
| 2 | Grill-me, uma pergunta por vez, cada uma com a resposta recomendada; termos no `CONTEXT.md` e DAN/ADR gravados em linha | sessão principal | Fable | decisões estratégicas do módulo | próximo |
| 2a | Verificação de fato no meio do grill-me ("o código faz X?") | inline ou subagente | inline até ~3 greps; Haiku para localizar; Sonnet para ler e explicar | a decisão é do usuário, o fato não | sob demanda |
| 2b | Pesquisa de prática (checkpoint, isolamento por processo, progresso em pipelines de documento) | subagente | Sonnet; Opus quando a pesquisa decide um ramo | medir em vez de escolher perda | sob demanda |
| 3 | Revisão adversarial das decisões do grill-me | subagente independente | Fable | revisão de desenho estratégico | pendente |
| 4 | Anatomia e fluxo: decomposição em itens, pseudo-algoritmo, estruturas de dados | sessão principal | Fable | desenho do módulo | pendente |
| 5 | Revisão adversarial da anatomia | subagente independente | Fable | idem | pendente |
| 6 | Por item da anatomia, em sequência: | | | | pendente |
| 6a | Desenho do arquivo, aprovado antes do código | sessão principal | Opus | execução, com aprovação | |
| 6b | Código e testes | sessão principal | Opus | execução longa | |
| 6c | Suíte completa | Bash em segundo plano | — | sem modelo | |
| 6d | Revisão adversarial do item | subagente independente | Opus; Fable se o achado muda o desenho | revisão de código | |
| 6e | Validação de ponta a ponta, com o script em `scripts/` e o artefato em `docs/validacao/` | subagente | Sonnet roda e redige; a sessão principal confere | leitura de saída e redação | |
| 6f | Registro: `docs/fases/orquestracao.md`, `docs/pendencias.md`, estado no `CLAUDE.md` | sessão principal ou subagente | Sonnet quando é movimentação longa; inline quando é uma linha | mecânico com juízo | |
| 6g | Commit (e push, quando pedido) | sessão principal | — | git, inline | |
| 7 | PRD, depois do módulo (`docs/prompts/02_To-PRD.md`) | sessão principal | Fable | síntese estratégica | depois do módulo |
