# Validação do item 9 da Fase 3 — serialização de imagem (sem modelo nesta máquina)

- **Data:** 2026-10-30
- **Módulo:** `src/pdf_extractor/fase3/serializacao.py`, terceira parte (`serializar_imagem`, `e_imagem_serializavel`; Ramo 6 do grill-me da Fase 3 — toda imagem leva marca; descrição do VLM marcada como descrição)
- **Script:** `scripts/validar_serializacao.py`, Parte 5
- **Dados:** os blocos de OCR reais da página 1 do `Cinco_Pag_teste_inicial..pdf` (`docs/validacao/fase2-ocr-pagina-inteira.md`) e as duas imagens dessa página com a descrição real do VLM (`docs/validacao/fase2-pipeline-completo-5paginas.md`, Qwen na máquina canônica; bboxes e fragmentos consolidados de `docs/validacao/fase2-item7-orquestrador-cinco-paginas-real.md`). Nenhum modelo rodou nesta máquina; o HTML e as descrições são os registrados.

> Artefato de inspeção humana. NÃO é golden-file — não há gabarito aprovado.

## O que o levantamento mudou no desenho

- **Imagem com texto não chega à Fase 3 como imagem.** A classificação a roteia ao OCR de página inteira junto com os glifos e a reconciliação cria um objeto novo de texto corrido com proveniência OCR (`fase2/reconciliacao.py`, `_consolidar_absorvidos`); sem bloco por cima, o objeto novo também é texto corrido, com a falha. O ramo "transcrição de imagem" do Ramo 6 ficou **sem código**, por decisão do usuário (2026-10-30): nenhum produtor emite imagem com conteúdo de OCR, e o item 7 já marca esse texto com a marca genérica de OCR.
- **Bug da Fase 2 corrigido junto:** `descrever_pagina` registrava erro, loop e resposta vazia do VLM só na lista de falhas do documento, sem anexar ao objeto — a imagem chegaria à Fase 3 sem conteúdo e sem falha, e o marcador do item 10 não teria o que disparar. Passou a anexar (`objeto.falhas = [falha]`), como a reconciliação e o orquestrador já faziam; três testes de `tests/fase2/test_descricao.py` verificam.
- **DAN-0010 aberto:** em cinco das nove descrições reais do PDF de 5 páginas o VLM relata texto visível ("O que diz a... Legislação", diagonal, em laranja) que o detector da Fase 1 não viu. O texto sobrevive só parafraseado na descrição. A serialização emite o que recebeu, marcado como descrição.

## Leitura da saída

- A página é 100% OCR (todo texto veio do OCR), então a nota de página sai no topo e nenhum bloco de texto leva marca — mas as duas imagens levam `*(descrição de imagem gerada por VLM)*` mesmo assim: a nota fala do texto do documento, a descrição é a nossa fala sobre a figura.
- A ordem de leitura (item 5) põe a foto do quebra-cabeça depois do primeiro parágrafo, à direita do qual ela está, e o logotipo das aspas antes do título "Instrução Normativa 05/2017" e da citação, à esquerda dos quais ele está — a leitura visual da página.
- A segunda descrição é o caso do DAN-0010: o modelo diz que há texto e o reproduz entre aspas; sai como descrição, não como transcrição.

## Revisão adversarial (mesmo dia)

Um agente independente, conformidade com o desenho e sondas adversas (suíte e script reexecutados, saída idêntica). Confirmado por execução que a reconciliação nunca devolve imagem com conteúdo de OCR; a única imagem com proveniência OCR que chega à Fase 3 é a que ficou sem OCR por servidor indisponível, sem conteúdo e com falha — caso do item 10, recusada pelos dois serializadores (teste novo). Aplicado: `e_imagem_serializavel` exige `contem_texto=False`; `tokens_sem_tags` resolve entidades (uma descrição `&nbsp;` em duas páginas era agrupada pelo item 3 e derrubava o bloco); docstrings corrigidas (contador do item 3 também agrupa imagem; "transcrição" fora da lista de marcas; exemplo de eixos independentes). Levados ao usuário e decididos em 2026-11-04, aplicados na Fase 2: `descrever_pagina` passou a escapar `<`, `>` e `&` da resposta do VLM (a resposta é texto, não HTML) e a tratar resposta só de tag ou entidade (`<br>`, `&nbsp;`) como falha `VAZIO`, com testes em `tests/fase2/test_descricao.py`.

## Pendente

- Rodar com VLM e OCR reais quando a máquina canônica voltar; a descrição pode variar entre rodadas (o VLM não é determinístico), e por isso o golden-file do item 11 usará backends falsos, como o da Fase 2.

## Saída do script — Parte 5

```text
==============================================================================
PARTE 5 — item 9: corpo da p.1 do PDF de 5 páginas (sem o cabeçalho repetido) — blocos de OCR reais + as duas imagens descritas pelo VLM
==============================================================================

----- página 1 (índice 0): 11 nó(s), toda_ocr=True

*(Página 1: todo o texto desta página foi extraído via OCR)*

## 2. CONCEITOS E OBJETIVOS DA GESTÃO E FISCALIZAÇÃO DE CONTRATOS

A Gestão e a Fiscalização de contratos são atividades complementares e têm como objetivo zelar pelo emprego adequado dos recursos públicos e têm definições e atribuições distintas, não sendo adequada a acumulação dessas atividades por um único responsável.

*(descrição de imagem gerada por VLM)*

A imagem mostra duas mãos segurando peças de um quebra-cabeça, simbolizando conexão ou integração, sem texto ou elementos gráficos adicionais.

Os principais objetivos do acompanhamento e da fiscalização de contratos são:

- [x] Assegurar que os recursos públicos serão aplicados em conformidade com o interesse público;
- [x] Assegurar que o objeto contratado será entregue na quantidade, qualidade, na forma e tempo devidos;
- [x] Assegurar que os contratos administrativos sejam fielmente executados pelas partes, buscando a finalidade pública; e
- [x] Aferir o cumprimento das obrigações acessórias pelo contratado em conformidade com a legislação vigente.

A INSTRUÇÃO NORMATIVA Nº 05/2017 editada pelo Governo Federal traz a seguinte definição:

*(descrição de imagem gerada por VLM)*

A imagem mostra um logotipo estilizado com aspas grandes em azul escuro e o texto “O que diz a... Legislação” em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há texto legível, na verdade o texto está presente e claramente visível.

### Instrução Normativa 05/2017

art. 39. As atividades de gestão e fiscalização da execução contratual são o conjunto de ações que tem por objetivo **aferir o cumprimento dos resultados previstos pela Administração** para os serviços contratados, **verificar a regularidade** das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a **assegurar o cumprimento das cláusulas** avençadas e a solução de problemas relativos ao objeto.

Verifica-se, portanto, que a Administração Pública tem o papel de exercer a fiscalização de seus contratos como atividade de controle, buscando acompanhar o cumprimento das cláusulas acordadas e também verificando os resultados alcançados face ao que era esperado.

O desempenho das atividades de Gestão e Fiscalização, além dos aspectos legais, deve levar em consideração as dimensões de economicidade, eficiência, eficácia e efetividade.
```
