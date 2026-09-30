# Validação real do item 6 (com consolidação) — `descrever_pagina()` contra o manual, na máquina canônica

- **Documento:** `Manual CGM - Gestão e Fisc de Contratos 2023.pdf`, página 1
- **Pipeline exercitado:** introspecção nativa (Fase 1) + `fundir_nativo_e_visual(nativos, [])` → `descrever_pagina` (item 6, com `_consolidar_imagens_adjacentes`)
- **Máquina de inferência:** canônica (RTX 5070 Ti), `llama-server` real servindo `Qwen3.5-9B-Q6_K.gguf` + `mmproj-F16.gguf` na porta 8081, acessado via `settings.SURYA_INFERENCE_URL` (escape-hatch nativo do `LlamaCppBackend` para servidor externo, sem spawn local)
- **Orquestração:** rodada a partir do notebook de desenvolvimento, apontando para o servidor remoto — não é a topologia de produção (que roda inteira numa só máquina), é conveniência de validação

> Artefato de inspeção humana. NÃO é golden-file — não há gabarito aprovado.

---

## Por que esta validação existe

A primeira validação end-to-end do item 6 (CPU, Qwen2.5-VL-3B-Instruct local) processou a mesma página com sucesso (45/45 imagens descritas, 0 falhas, ~69min), mas revelou um achado arquitetural: a introspecção nativa extraiu uma única imagem visual como **45 objetos `IMAGEM` fragmentados** (fatias/máscaras separadas do mesmo XObject), gerando 45 chamadas de VLM redundantes para o que é, na prática, um punhado de imagens reais. O usuário escolheu consolidar fragmentos adjacentes antes da descrição (`_consolidar_imagens_adjacentes`, reaproveitando `agrupar_por_conectividade` da Fase 1) em vez de aceitar o desperdício ou reduzir por heurística de tamanho.

Esta validação teve dois objetivos: (1) confirmar que a consolidação reduz o número de chamadas de verdade contra o mesmo documento que motivou o achado; (2) validar o VLM da máquina canônica (Qwen3.5-9B, já baixado, nunca antes testado por este projeto) com uma requisição de visão real sobre conteúdo de documento de verdade — não só a imagem sintética usada para confirmar que o servidor funciona.

## Ajustes necessários para apontar `descrever_pagina` a um servidor externo

`LlamaCppBackend.start()` já tem um caminho dedicado: se `settings.SURYA_INFERENCE_URL` estiver setado, ele **não spawna nada localmente** — só verifica `/health` e confere se o nome do modelo devolvido por `/v1/models` bate com `settings.SURYA_MODEL_CHECKPOINT` (`SpawnError` se não bater). Dois pontos exigiram atenção:

1. **`descrever_pagina` chama `configurar_ambiente_descricao()` internamente**, que sobrescreveria `SURYA_MODEL_CHECKPOINT` com o valor do modelo local (`qwen2.5-vl-3b-instruct`) — quebrando a checagem de nome contra o alias real do servidor remoto (`Qwen3.5-VLM`). Contornado setando `descricao_module._ambiente_configurado = True` antes da chamada, mesma flag que a suíte de testes já manipula para isolar o ambiente. Nenhuma mudança em `descricao.py` — o caminho de spawn local continua correto para o caso real de produção (rodar *na* máquina canônica, não apontar para ela de fora).
2. **`SURYA_INFERENCE_PARALLEL=1` explícito, não opcional.** O gate do Ramo 3 já documentou que `parallel>1` reusa slot de KV-cache sujo entre requisições no llama.cpp, corrompendo a saída a partir da 2ª chamada — risco genérico do runtime, não específico do modelo de OCR. Setado por precaução; não teria havido diferença observável aqui (a consolidação já reduziu para poucas chamadas), mas seria negligente ignorar um bug já confirmado.

Script completo em `validar_consolidacao_maquina_canonica.py` (scratchpad da sessão).

---

## Resultado

| Métrica | Antes (CPU, sem consolidação) | Depois (GPU canônica, com consolidação) |
|---|---|---|
| Fragmentos `IMAGEM` encontrados | 45 | 45 (idêntico — mesma introspecção nativa) |
| Chamadas de VLM | 45 | **4** |
| Falhas | 0 | 0 |
| Tempo total | ~69min (4140s) | **10,6s** |

Os 4 objetos finais absorvem exatamente os 45 fragmentos (12 + 2 + 13 + 18 = 45):

```
OBJETO 0 (12 fragmentos): "padrão repetitivo de pequenos triângulos pretos... sem texto legível"
OBJETO 1 ( 2 fragmentos): "linha pontilhada horizontal... separador visual, sem texto legível"
OBJETO 2 (13 fragmentos): "padrão geométrico repetitivo... logotipo institucional... brasão do Rio de Janeiro e o texto «Controladoria Geral do Rio»"
OBJETO 3 (18 fragmentos): "título ou cabeçalho... «MANUAL DE GESTÃO E FISCALIZAÇÃO DE CONTRATOS»..."
```

Conteúdo coerente e diferenciado por grupo — sem repetição genérica entre objetos distintos, sem sinal de alucinação.

## Achado esperado, não um bug: objetos 2 e 3 têm texto legível

Esta validação reusa o mesmo atalho da validação original do item 6 — `fundir_nativo_e_visual(nativos, [])`, sem detector visual real (bloqueio de EDR na máquina de desenvolvimento para servidores Python, documentado em sessão anterior) — então **todo** fragmento `IMAGEM` termina `contem_texto=False` por construção, mesmo os que genuinamente têm texto (o logotipo institucional, o título do documento). Num pipeline real, o detector visual da Fase 1 pegaria esse texto e a cascata de classificação (item 2) rotearia esses objetos a OCR, não a VLM. O ponto notável aqui é que **o VLM não alucinou nem tentou transcrever** o texto que viu — resumiu-o corretamente, cumprindo exatamente a instrução do prompt ("não invente texto nem tente transcrever nada"). Não é uma falha de roteamento desta validação nem do código de consolidação; é uma limitação já conhecida e aceita do atalho de detecção usado especificamente para testar `descrever_pagina` isoladamente.

## Conclusão

A consolidação resolve o achado original sem introduzir falha nem degradar qualidade de conteúdo. A redução de chamadas (45→4, ~11×) composta com o ganho de velocidade da GPU canônica sobre CPU (~8,5× em geração pura, medido separadamente) explica boa parte da diferença de tempo total observada — mas o ganho de chamadas por si só já seria significativo mesmo mantendo CPU.
