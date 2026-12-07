# Validação da frente C da reabertura da Fase 2 — grade não reconstruível registra `ERRO_FERRAMENTA`

- **Data:** 2026-11-30
- **Módulos:** `src/pdf_extractor/fase2/orquestrador.py` (item 7: `reconstruir_ou_registrar_falha`, pública, e `MENSAGEM_GRADE_NAO_RECONSTRUIVEL`), `fase2/reconciliacao.py` (item 5: recusa tabela sem estrutura e sem falha, lista a falha que o objeto traz), `fase2/tabela.py` (item 3: docstring); docstrings de `modelos.py` (`TipoFalha`, `FalhaRegistrada.tentativas`) e de `fase3/continuidade_tabela.py`
- **Scripts:** `scripts/validar_reabertura_fase2.py C`; os 7 pontos de `validar_continuidade_tabela.py`, `validar_ordem_leitura.py` e `validar_reabertura_fase2.py` que chamavam `reconstruir_tabela` direto passaram à função nova
- **Origem:** frente 6 das oito da reabertura da Fase 2 que precede o item 11 da Fase 3 (anatomia aprovada em 2026-11-05); achado vizinho 2 do DAN-0006, da pesquisa do item 8 da Fase 3 (decisão do usuário em 2026-10-30): quando `reconstruir_tabela` devolve `None`, o orquestrador só atribuía o resultado — o objeto chegava à Fase 3 sem estrutura, sem conteúdo e sem falha, não era nó de leitura e sumia do Markdown sem aviso, ao contrário do que as docstrings de `tabela.py` e `reconciliacao.py` diziam.

> Artefato de inspeção humana. NÃO é golden-file.

## O que foi lido antes de desenhar

- **Pela rota normal o caso não acontece.** `_rotear_vetor` passa a mesma tupla de traços a `forma_grade` e a `reconstruir_tabela`, que usam o mesmo `_calcular_grade`; grade aceita tem ao menos três fronteiras em cada direção, isto é, ao menos 2×2. Medido no corpus (Parte C, abaixo): nenhuma das 38 tabelas sai sem estrutura, com a Fase 1 sem modelo e com a de produção. A revisão adversarial confirmou por fuzz: 150 mil conjuntos de traços aleatórios e 60 mil grades perturbadas (traços faltando, segmentados, sombreado, espessuras na fronteira da tolerância, lixo fora da bbox), 10.367 com `forma_grade` verdadeiro, nenhum `None`, nenhuma estrutura sem célula.
- **Por onde é alcançável:** a rota `TipoObjeto.TABELA_NATIVA`, que a classificação manda ao parser sem checar grade. A Fase 1 nunca emite esse tipo, mas `classificar_e_extrair` aceita um mapa montado à mão. E qualquer mudança futura que separe as duas contas (DAN-0004, tabela sem bordas).

## Desenho aprovado (usuário, 2026-11-30)

`reconstruir_ou_registrar_falha(roteado, numero_pagina)`, pública, no orquestrador (ao lado de `_falha_servidor_indisponivel`; em `tabela.py` daria import circular com a classificação): com grade, grava a estrutura e devolve `None`; sem grade, grava no objeto a proveniência `PARSER_TABELA` e `FalhaRegistrada(ERRO_FERRAMENTA, tentativas=1, bbox do objeto, "grade de tabela não reconstruível a partir dos traços vetoriais")` e a devolve; recusa objeto não roteado a tabela. `tentativas=1` porque o parser é geometria determinística e roda uma vez (anatomia da frente E). A reconciliação recusa tabela sem estrutura e sem falha com `ValueError`. Os scripts que montam a Fase 2 sem o orquestrador usam a função. Anotada no CLAUDE.md, a pedido do usuário, a pendência de `TABELA_NATIVA` sem produtor.

**Refinamento da revisão, aplicado:** a falha da grade entra na lista do documento **pela reconciliação**, que lista toda falha anexada aos objetos que devolve — o mesmo contrato da frente A4. O desenho dizia que o orquestrador a somaria à parte e a reconciliação não a contaria de novo; continua contada uma vez, mas assim quem usa só a reconciliação (os scripts) também a vê.

## Resultado

- **Parte C** (abaixo): (1) nenhuma tabela do corpus sem estrutura; (2) a `TABELA_NATIVA` numa página sem traço, por `classificar_e_extrair`, chega com a falha no objeto e uma vez na lista do documento, é nó de leitura e sai como `*[Conteúdo não extraído — erro da ferramenta: grade de tabela não reconstruível a partir dos traços vetoriais]*`; o mesmo objeto sem a falha, como saía antes, não é nó de leitura — sumia; (3) a reconciliação recusa a tabela sem estrutura e sem falha.
- **Ponta a ponta até a Fase 3** (sonda da revisão): nenhum objeto some, nenhuma falha duplicada; a tabela com falha impede a ligação de continuidade (item 6 da Fase 3); não é agrupada como bloco repetido (item 3); o texto nativo da região sai como parágrafo depois do marcador; com o OCR indisponível, as falhas `ERRO_FERRAMENTA` e `SERVIDOR_INDISPONIVEL` saem distintas.
- **Saídas inalteradas:** `validar_serializacao.py`, `validar_continuidade_tabela.py` e as Partes B, A3 e A4 (nenhuma tabela do corpus sem estrutura); regra dos defaults e golden-file da Fase 2 intactos.
- **Suíte:** 662/662.

## Revisão adversarial (2026-11-30)

Um agente independente, com sondas executadas e 19 mutantes (14 morrem; 2 equivalentes): nada grave. Aplicados:

- **Médio — contrato de `reconciliar_pagina`:** devolvia um objeto com falha anexada que não estava na lista dela, quebrando o contrato da frente A4; resolvido pelo refinamento acima.
- **Médios — dois mutantes sobreviventes:** gravar a página 0 em vez do índice (o teste ponta a ponta só tinha a página 0 — passou a usar a segunda de duas) e não passar a bbox ao parser (as regiões órfãs ficavam sempre vazias sem nenhum teste perceber, lacuna anterior — o teste da grade passou a conferir a região órfã).
- **Menores, de texto:** as "51 tabelas" contavam o DO e o manual pelas duas Fases 1 (são 38 distintas); `tentativas=1` documentado como exceção na definição do campo (não há modelo), e a frase "a frente A4 vai propagar", já velha, corrigida; a grade não reconstruível acrescentada aos produtores de `ERRO_FERRAMENTA` na docstring de `TipoFalha` e no teste-fotografia dos valores; "a Fase 2 não produz tabela com falha" (item 6 da Fase 3) passa a dizer "com estrutura e falha juntas"; a causa do `None` descrita como "menos de duas fronteiras numa direção — nenhum traço, ou fronteiras colapsadas".
- **Declarados:** num documento com texto nativo, o texto da região sai como parágrafo depois do marcador — só a estrutura se perdeu, e o marcador fica ao lado de texto que está lá (o caso só ocorre com mapa montado à mão); chamar a função duas vezes no mesmo objeto troca a falha (nenhum chamador o faz); dois mutantes equivalentes (a proveniência regravada na reconciliação; `append` no lugar de `[falha]` num objeto sem falha).

## Saída do script — Parte C

```text
==============================================================================
PARTE C — grade não reconstruível registra ERRO_FERRAMENTA (orquestrador, item 7 da Fase 2)
==============================================================================
(1) Tabelas do corpus: quantas a classificação manda ao parser e quantas saem sem estrutura.
    Sem modelo (introspecção nativa, sem o detector do Surya):
      sintético da Fase 1                2 tabela(s), 0 sem estrutura
      sintético de tabela continuada    23 tabela(s), 0 sem estrutura
      sintético de duas colunas          0 tabela(s), 0 sem estrutura
      manual (48 p.)                    10 tabela(s), 0 sem estrutura
      PDF de 5 páginas                   0 tabela(s), 0 sem estrutura
      Diário Oficial (5 p.)              3 tabela(s), 0 sem estrutura
    Com a Fase 1 de produção (detector do Surya, em cache):
      Cinco_Pag_teste_inicial..pdf       0 tabela(s), 0 sem estrutura
      DO_paginas_teste.pdf               3 tabela(s), 0 sem estrutura
      Manual CGM - Gestão e Fisc de Contratos 2023.pdf  10 tabela(s), 0 sem estrutura
    51 reconstruções (o DO e o manual contados pelas duas Fases 1; 38 tabelas distintas), 0 sem estrutura — pela rota normal, `forma_grade` aceita a grade pelo mesmo `_calcular_grade` da reconstrução, com ao menos três fronteiras em cada direção.

(2) A rota pela qual o caso é alcançável: uma `TABELA_NATIVA` (tipo que a Fase 1 nunca emite) numa
    página sem traço nenhum, por `classificar_e_extrair` com OCR e VLM falsos, até o Markdown da Fase 3.
    objeto final: estrutura None, proveniência parser_tabela, falhas [('ERRO_FERRAMENTA', 1, 'grade de tabela não reconstruível a partir dos traços vetoriais')]
    lista do documento: [('ERRO_FERRAMENTA', 'grade de tabela não reconstruível a partir dos traços vetoriais')]
    nó de leitura na Fase 3: True; Markdown: *[Conteúdo não extraído — erro da ferramenta: grade de tabela não reconstruível a partir dos traços vetoriais]*
    o mesmo objeto sem a falha (como saía antes da frente C): nó de leitura False — a ordem de leitura o descartava e o Markdown não tinha nada no lugar dele.

(3) A reconciliação recusa tabela sem estrutura e sem falha (quem monta a página chamou
    `reconstruir_tabela` direto, em vez de `reconstruir_ou_registrar_falha`):
    ValueError: objeto roteado a tabela sem estrutura e sem falha registrada: use orquestrador.reconstruir_ou_registrar_falha, não reconstruir_tabela (bbox BoundingBox(x0=10, y0=10, x1=150, y1=150))
```
