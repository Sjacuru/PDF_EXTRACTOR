# DAN-0001 — Exposição do pipeline como serviço externo: Arquitetura Adiada

**Status:** Active
**ADR Relacionado:** ADR-0001 (local-first), ADR-0002 (perfil GPU canônico)
**Última atualização:** 2026-09-09

## Diretrizes Estáveis

- O pipeline é monolítico: roda integralmente em uma única máquina (a máquina GPU canônica). As máquinas nunca se comunicam *dentro* do pipeline.
- A interface pública permanece uma biblioteca Python importável (`extrair_para_markdown(caminho_arquivo)`); qualquer serviço futuro será uma casca fina sobre essa biblioteca, nunca uma reescrita.
- Motores de processamento são adaptadores plugáveis — um eventual adaptador de inferência remota entra por essa via, sem retrabalho estrutural.

## Restrições Conhecidas

- ADR-0001: nenhum documento sai para serviços de terceiros. A exposição futura é entre máquinas do próprio usuário.
- Os PDFs nascem na máquina do trabalho; a sensibilidade institucional dos documentos deve ser reavaliada antes de qualquer trânsito contínuo trabalho→casa.
- Acesso remoto **administrativo** (SSH) está configurado desde 2026-09 (ver `scripts/maquina_canonica/README.md`, "Alternância de modelo na máquina canônica") — mas é só para operar a máquina de fora (trocar qual servidor de inferência está ativo), não é comunicação *dentro* do pipeline. Não resolve nada das áreas adiadas abaixo (protocolo de exposição, autenticação para trânsito de documentos): continuam em aberto.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Protocolo de exposição (API HTTP, fila, sync de arquivos) | Prematuro antes do pipeline funcionar; contaminaria o módulo com modos de falha distribuídos |
| Autenticação e túnel/VPN entre trabalho e casa | Depende de decisão institucional sobre trânsito de documentos |
| Disponibilidade/agendamento da máquina de casa | Irrelevante enquanto a operação for manual e local |

## Não-Objetivos da Fase Atual

- Qualquer código de rede, serviço HTTP, fila ou orquestração multi-máquina.
- Configuração de acesso remoto entre as máquinas.

## Gatilhos Futuros

- Módulo piloto de PDF funcionando adequadamente na máquina GPU (validado no perfil canônico) → abrir nova sessão grill-me dedicada à exposição como serviço.
- Mudança na disponibilidade das máquinas (ex: máquina GPU passar a ficar ligada/acessível continuamente).

## Histórico

> Movido do `CLAUDE.md` em 2026-12-11, texto literal.

### Diagnóstico de flipagem/rede na máquina canônica (2026-09-12) — decisão de adiar

Investigação levantada a pedido do usuário sobre se checagem de rede interna/externa e troca automática de modelo remoto ("flipagem") já estavam implementadas no pipeline. Confirmado por leitura direta do código (`grep` em `src/`, não por memória): **nenhuma das duas existe em `src/pdf_extractor/`** — tudo que existe é tooling operacional em `scripts/maquina_canonica/`, acionado manualmente via SSH, nunca importado pelo pacote.

**Achado que resolve a tensão, caso o assunto seja reaberto no futuro:** um daemon/wrapper na máquina canônica não contorna o DAN-0001 — só troca o protocolo (HTTP em vez de SSH), continua sendo comunicação entre máquinas como parte da execução normal se quem chama estiver em máquina diferente da canônica. **O caminho que dissolve a tensão de verdade é o pipeline rodar inteiro na própria máquina canônica** (exatamente o que o DAN-0001 já especifica) — nesse caso, "trocar qual ferramenta está ativa" vira gerência de processo local, mesma categoria do que `descricao.py`/`ocr.py` já fazem para o caminho CPU local, sem precisar de rede, SSH ou `paramiko` como dependência de runtime.

**Decisão do usuário (2026-09-12):** não implementar nenhuma automação de flipagem/rede agora — terminar todas as fases de desenvolvimento primeiro, decidir onde o código roda em produção depois. `scripts/maquina_canonica/` continua existindo só como tooling de administração da máquina, não como parte do pipeline.
