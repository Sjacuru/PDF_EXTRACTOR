# DAN-0002 — Fase 1: Sobreposição de Blocos de Texto Nativo

**Status:** Active
**ADR Relacionado:** nenhum (decisão reversível por construção — não se qualifica para ADR)
**Última atualização:** 2026-07-26

## Contexto

O esqueleto provisório de avaliação (scripts/esqueleto_md_provisorio.py) revelou que a própria introspecção nativa do PyMuPDF (`get_text("dict")`) já funde em um único bloco dois textos que se sobrepõem espacialmente na página — antes de qualquer lógica de fusão nativo↔visual da Anatomia da Fase 1 entrar em cena. A Anatomia aprovada não cobre esse caso: assumiu implicitamente que a introspecção nativa produz objetos limpos e distintos, com toda ambiguidade vindo de fora (Surya).

## Diretrizes Estáveis

- Introspecção nativa é considerada **autoritativa**: seus blocos de texto são aceitos como estão, sem heurística de detecção de fusão indevida.
- Nenhuma defesa contra esse caso é implementada na primeira versão da introspecção nativa da Fase 1.

## Restrições Conhecidas

- A limitação deve permanecer **documentada explicitamente**, não invisível: *"fusão indevida entre blocos de texto nativo sobrepostos é uma limitação conhecida, não corrigida nesta fase."* Este texto deve acompanhar a implementação (docstring do módulo de introspecção nativa).
- Exemplos reais de fusão indevida devem ser incorporados ao corpus de golden-files assim que surgirem — não é preciso procurá-los ativamente, mas capturá-los quando aparecerem.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Heurística de detecção de bloco nativo suspeito (candidato à opção "telemetria/auditoria") — ex. bbox com altura muito maior que a fonte típica do conteúdo | Sem evidência de que ocorre em documentos reais (só observado no PDF sintético, construído deliberadamente para estressar o limite) |
| Roteamento de blocos suspeitos ao Surya como se fossem região não-coberta (opção "correção ativa") | Depende de a telemetria demonstrar, com exemplos reais, que o Surya efetivamente melhora o resultado — não adotar por especulação |

## Não-Objetivos da Fase Atual

- Qualquer heurística de detecção de bloco nativo potencialmente fundido, nesta primeira implementação da introspecção nativa.
- Qualquer roteamento automático desses blocos para o Surya nesta fase.

## Gatilhos Futuros

- **Primeiro caso confirmado** de fusão indevida em um documento-alvo real (não sintético).
- **Golden-files revelando o erro** — uma divergência de fidelidade rastreada até sobreposição de texto nativo.
- **Ao reabrir:** começar pela telemetria/auditoria (sinalizar blocos suspeitos, sem alterar comportamento de extração) — só promover para roteamento ativo ao Surya se um conjunto de exemplos reais demonstrar melhora efetiva de resultado.
