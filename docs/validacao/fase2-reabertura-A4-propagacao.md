# Validação da frente A4 da reabertura da Fase 2 — falha do bloco do OCR propagada, detector de loop sobre o texto sem tags

- **Data:** 2026-11-16 (OCR real e medições) a 2026-11-24 (decisões da revisão)
- **Módulos:** `src/pdf_extractor/fase2/ocr.py` (item 4: `BlocoOCR.falha`, `ResultadoOCRPagina.falha_da_pagina`, detector sobre o texto sem tags) e `src/pdf_extractor/fase2/reconciliacao.py` (item 5: `_consolidar_absorvidos`, `_mensagem_de_vazio`, `reconciliar_pagina`); o orquestrador (item 7) só muda o construtor
- **Script:** `scripts/validar_reabertura_fase2.py A4` — lê o OCR real gravado por `scripts/coletar_ocr_real.py` (`docs/validacao/ocr_real/`), sem servidor; a Parte E mostra os mesmos casos pelo `RecognitionPredictor` real
- **Origem:** frente 5 das oito da reabertura da Fase 2 que precede o item 11 da Fase 3 (anatomia aprovada em 2026-11-05); achados da revisão do item 10 da Fase 3 (objeto sob bloco com erro ou loop recebe `VAZIO` com a mensagem falsa "nenhum bloco cobriu"), da frente D (servidor em erro persistente: página sem bloco e sem falha) e da frente E (`VAZIO` com `tentativas=None` sob bloco com erro, pulado ou `Table`); detector de loop sobre o texto sem tags por decisão do usuário (2026-11-16), a partir do limite que a revisão da frente E achou (loop fechado por tag passa pelos dois detectores).

> Artefato de inspeção humana. NÃO é golden-file.

## OCR real do corpus, gravado uma vez (2026-11-16)

A máquina canônica ficou alcançável; o OCR de página inteira rodou com a configuração de produção (`configurar_ambiente_ocr`: regeneração ligada, duas rodadas) no DO (5 páginas), no manual (48) e no PDF de 5 páginas, e a saída crua do Surya foi gravada em `docs/validacao/ocr_real/` (580 KB) para esta e as próximas frentes (a A1 precisa do `<table>` real da p.2 do DO). 58 páginas, 754 blocos, de 1,7 s a 334 s por página; **nenhum bloco com `error=True`, nenhuma página sem bloco, nenhuma regeneração nem queda ao modo bloco**; duas respostas `500 failed to process image` do `llama-server` (DO p.4 e p.5), repetidas pelo cliente do Surya com sucesso. A propagação da falha de um bloco não tem caso real — só montado e pelo `RecognitionPredictor` real com um cliente roteirizado.

## Medições antes do desenho (2026-11-16)

**Detector de loop.** Variantes do texto a que `detect_repeat_token` (Surya) é aplicado, além do HTML: sem tags; tags trocadas por espaço; sem tags nem espaço; as duas com uma guarda que tira do fim o que não é letra nem dígito. No corpus real, zero positivos em todas, 715 blocos com HTML — nenhum bloco real termina com uma unidade repetida duas vezes. Nos casos montados, todas as variantes sem tags pegam os três loops fechados por tag que o detector sobre o HTML não vê; só o detector sobre o HTML pega tags vazias repetidas num HTML truncado. Falsos positivos da variante literal (sem tags): linha de assinatura com 17+ sublinhados, pontilhado no fim do bloco, o cronograma real da p.47 do manual preenchido com "X" (o HTML real tem quebra de linha entre as tags, e "\nX" doze vezes passa do limite de dez para uma unidade de dois caracteres).

**Censo das falhas.** Todas as 66 falhas do corpus com o OCR real eram `VAZIO`, todas com "roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região". Pela geometria (o predicado de sobreposição da reconciliação, área maior que zero): 30 sob bloco pulado pelo OCR (`Picture`, `Diagram`; 5 no PDF de 5 páginas, 25 no manual), 21 sob `Table` (manual), 15 sob nenhum bloco (10 no DO, 5 no manual) — a mensagem era falsa em 51. As cinco falhas da p.2 do PDF de 5 páginas, descritas nos artefatos do item 7 da Fase 2 e do item 10 da Fase 3 como fora de qualquer bloco (mesmas bboxes), caem hoje sob blocos `Diagram` e `Picture` pulados; os blocos da rodada de setembro não foram gravados. Um dos 10 do DO é uma régua de altura zero roteada ao OCR (capa, 178–574 × 136), que nenhum bloco cobre por área.

## Decisões do usuário

**2026-11-16 (desenho):** (1) detector sobre o texto sem tags **e sem espaço**, com a guarda do fim, em OU com o detector sobre o HTML; (2) **um objeto de falha por bloco** com falha, como os glifos de um bloco bom viram um objeto só; (3) bloco com falha só sobre texto nativo, e página sem bloco sem nada roteado ao OCR: **só a lista do documento**, sem objeto (um marcador ao lado de um parágrafo intacto seria alarme falso); (4) mensagem do `VAZIO` sob `Table`: "coberto só por bloco 'Table' do OCR, descartado na reconciliação (DAN-0006)".

**2026-11-24 (achados da revisão):** (M-1) página sem bloco com objetos roteados ao OCR tem falha de página mesmo que o critério do Surya a dê como em branco — a Fase 1 ter mandado objetos dela ao OCR prova que não está; (M-3) a falha de página também vira **um objeto só**, com a união dos objetos que dependiam do OCR; (M-4) bloco com falha sobre texto nativo **e** glifos: **mantém o marcador** (opção a) — a regra não distingue marcador de lista desenhado como vetor de carimbo ou legenda, e perda visível é melhor que silenciosa.

## Como ficou

- **`ocr.py`:**
  - `BlocoOCR.falha` é a falha que o bloco gerou (erro ou loop), a mesma instância da lista da página; bloco com falha não tem conteúdo nem é pulado (verificado na construção).
  - `ResultadoOCRPagina(blocos, falha_da_pagina=None)`, com `falhas` derivada; a falha de página (`ERRO_FERRAMENTA`, `tentativas=None`, bbox da página, "o OCR devolveu a página sem nenhum bloco, e ela não está em branco") nasce quando o Surya devolve zero blocos e a imagem não está em branco pelo critério do próprio pacote (`is_blank_region`).
  - Loop: o HTML, como antes, ou `_texto_para_o_detector_de_loop` (sem tags, entidades resolvidas, sem espaço em branco nenhum, sem o que não é letra nem dígito no fim), com mensagem própria ("texto do bloco '…', sem as tags, em loop de repetição").
- **`reconciliacao.py`, depois da passada dos blocos utilizáveis:**
  1. cada bloco com falha reivindica os absorvidos restantes que toca e vira um objeto de falha (bbox da união, `glifos_absorvidos`, rótulo do bloco, falha nova com tipo, tentativas e mensagem do bloco); sem absorvido nem texto nativo por baixo, o objeto tem a bbox do bloco e a própria falha dele; só com texto nativo, ou com todos os absorvidos já reivindicados, a falha vai só para a lista;
  2. página sem bloco nenhum com absorvidos: um objeto de falha com a falha da página, ou, sem ela, uma `ERRO_FERRAMENTA` nova ("o OCR devolveu a página sem nenhum bloco, e ela tem objetos roteados ao OCR");
  3. o resto é `VAZIO`, com a mensagem pelo que cobre o objeto: nenhum bloco; "coberto só por bloco pulado pelo OCR ('Picture')"; "coberto só por bloco 'Table' do OCR, descartado na reconciliação (DAN-0006)"; "coberto só por bloco do OCR que voltou vazio ('Text')"; combinações juntadas por "e por".
  - A lista do documento: as falhas anexadas a objetos mais as do OCR que não chegaram a objeto nenhum, cada uma uma vez — a reconciliação deixou de copiar a lista do OCR, que punha um bloco com erro duas vezes (`ERRO_FERRAMENTA` com a bbox do bloco e `VAZIO` em cada objeto sob ele).
- A frase do marcador no Markdown não muda para `VAZIO` (fixa por tipo, Ramo 7 da Fase 3); muda a mensagem, que é a da auditoria. O marcador de `ERRO_FERRAMENTA` mostra a mensagem.

| Caso | Antes | Depois |
|---|---|---|
| Glifos sob bloco com erro (modo bloco) | um `VAZIO` "nenhum bloco cobriu" por glifo, mais `ERRO_FERRAMENTA` solto na lista | um objeto de falha `ERRO_FERRAMENTA`, 4 tentativas, mensagem do bloco |
| Glifos sob bloco em loop | idem, com `LOOP` solto | um objeto de falha `LOOP` |
| Bloco em loop fechado por tag (`<p>1717…</p>`) | aceito como texto de OCR válido | `LOOP` pelo texto sem tags |
| Página sem bloco, servidor em erro persistente | um `VAZIO` por glifo, nenhuma falha da página | um objeto de falha com a falha da página |
| Página rala sem bloco (em branco para o Surya) | um `VAZIO` por glifo | um objeto de falha "…tem objetos roteados ao OCR" |
| Glifo sob `Picture`/`Diagram` pulado (30 reais) | `VAZIO` "nenhum bloco cobriu" | `VAZIO` "coberto só por bloco pulado pelo OCR ('Picture')" |
| Glifo sob `Table` (21 reais) | `VAZIO` "nenhum bloco cobriu" | `VAZIO` "coberto só por bloco 'Table' do OCR, descartado…" |
| Bloco com falha só sobre texto nativo | falha solta na lista | idem (decisão 3) |

## Resultado

- **Parte A4** (abaixo): (1) a coluna de produção pega os três loops fechados por tag e o HTML truncado, não dispara na assinatura, no pontilhado nem no cronograma com "X", e dá 0 de 715 no corpus real; (2) as 66 falhas reais com a mensagem certa — 30 sob bloco pulado, 21 sob `Table`, 15 sob nenhum bloco; (3) pelo `RecognitionPredictor` real, o glifo sob o bloco com erro recebe `ERRO_FERRAMENTA` com 4 tentativas, o loop fechado por tag vira `LOOP`, e a página do servidor mudo vira um objeto com a falha da página; na página montada, o glifo lido pelo bloco bom não vira marcador, o título nativo sob o bloco em loop fica intacto e a falha vai só para a lista, e cada falha aparece uma vez.
- **Parte E:** o roteiro do loop fechado por tag (antes aceito como texto válido) e o do servidor mudo (antes zero falhas) agora registram `LOOP` e a falha da página.
- **Objeto de falha da página na ordem de leitura (decisão M-3, medido depois dela):** com a Fase 1 de produção e a página reconciliada sem bloco nenhum, em sete páginas (manual p.5, 6, 41, 44 e 48, PDF de 5 páginas p.2, DO p.4), `ordenar_pagina` (item 5 da Fase 3) não inverte nenhum par de nós com o objeto único — nem entre os nativos, nem entre todos os nós —, e o marcador sai entre as três primeiras posições, salvo no manual p.48, onde os objetos roteados ao OCR começam no meio da página (y 265) e o marcador fica nessa altura. Com uma cópia por objeto (o comportamento antes da decisão), a ordem dos nativos se invertia em 12 de 105 pares no manual p.6 e em 4 de 21 no p.41. Tempo de ordenação no DO p.4: menos de 1 ms com o objeto único, 136 s com as 886 cópias.
- **Ordem de leitura do DO** (`validar_ordem_leitura.py do`, cache refeito): idêntica antes e depois da frente. **`validar_serializacao.py`**, **`validar_continuidade_tabela.py`** e as Partes B, A3 e A3S: idênticos (nenhum objeto com falha nos pipelines sem OCR do corpus; o marcador de `VAZIO` não mostra a mensagem).
- **Suíte:** 657/657, golden-files das Fases 1 e 2 intactos.

## Revisão adversarial (2026-11-17 a 2026-11-24)

Um agente independente (travou uma vez por inatividade, no runner de mutantes, e foi retomado), com sondas contra o pacote instalado e o OCR real gravado: 13 casos montados na reconciliação, o manual p.5 real com os blocos de lista trocados por erro, `is_blank_region` nas 90 páginas do corpus a 300 DPI (nenhuma em branco), 30 mutantes (27 morrem). Nada grave; as decisões 1–4 estão no código, nenhum objeto some, toda falha chega à lista uma vez. Aplicados:

- **Médio, decidido pelo usuário (M-1, M-3, M-4):** ver "Decisões". Medido: a página com um título só (0,13% de tinta) ou um parágrafo de três linhas (0,50%) é em branco para o Surya, e voltava com um `VAZIO` "nenhum bloco cobriu" por glifo; com uma cópia por glifo, a falha de página daria 886 objetos e 232 s de ordenação na p.4 do DO; na p.5 do manual, sai um marcador ao lado dos quatro itens nativos intactos (as seis caixas de seleção vetoriais).
- **Médio, declarado (M-2):** a classe inteira de falsos positivos do texto sem tags — o mesmo valor repetido no fim do bloco, com o limiar do pacote por tamanho da unidade ("Total" e oito "0,00", nove "Sim", sete "R$ 0,00", seis itens "( ) Sim ( ) Não", cinco linhas "Assinatura do fiscal"), custo de olhar o texto sem tags em qualquer variante, nenhum caso no corpus; e os falsos negativos (loop fechado por tag cuja unidade só tem pontuação, `&nbsp;`, `<br/>` ou células vazias). "Total" e oito "0,00" virou teste de limitação declarada. Custo do detector: 0,53 ms no maior bloco real.
- **Menores:** docstring de "nada por baixo" (só olha absorvidos e texto nativo; grade vazia, imagem ou régua sob o bloco não contam, e o `Table` com falha sobre grade vazia deixa marcador, assimétrico com o `Table` lido, até a frente A1); absorvidos já reivindicados por um bloco com falha anterior também vão só para a lista; régua de área zero sob bloco com falha gera um segundo marcador; o rótulo no objeto de falha não tem leitor na Fase 3, e o objeto de bloco sem nada por baixo passa a impedir a ligação de tabela; invariante "bloco com falha não tem conteúdo nem é pulado"; dois testes para mutantes que sobreviviam (`&nbsp;` repetido no fim; `Table` que voltou vazio); cache da ordem de leitura do DO apagado e refeito.

## Saída do script — Parte A4, estado anterior à frente (2026-11-16)

```text
==============================================================================
PARTE A4 — falha do bloco do OCR propagada; detector de loop sobre o texto sem tags
==============================================================================
OCR real gravado: 58 páginas, 754 blocos; com erro: 0; páginas sem bloco: 0; páginas com regeneração ou modo bloco: 0

(1) Detector de loop (`detect_repeat_token` do Surya) por variante do texto testado:
  HTML (hoje)                    0 de 715 blocos reais 
  sem tags                       0 de 715 blocos reais 
  tags→espaço                    0 de 715 blocos reais 
  sem tags nem espaço            0 de 715 blocos reais 
  sem tags + guarda              0 de 715 blocos reais 
  sem tags nem espaço + guarda   0 de 715 blocos reais 

  casos montados (True = vira LOOP e o bloco inteiro é descartado):
                                    HTML (hoje)       sem tags    tags→espaço sem tags nem e sem tags + gua sem tags nem e
  loop fechado por tag                    False           True           True           True           True           True
  item de lista repetido                  False           True           True           True           True           True
  linha de tabela repetida                False           True           True           True           True           True
  HTML truncado em loop                    True           True           True           True           True           True
  células vazias truncadas                 True          False          False          False          False          False
  p.47 real, modelo vazio                 False          False          False          False          False          False
  p.47 real, X na última linha            False           True           True          False           True          False
  p.47 real, X em todas                   False           True           True          False           True          False
  p.47 real, linhas iguais                False           True           True           True           True           True
  assinatura, 20 sublinhados              False           True           True           True          False          False
  pontilhado no fim                       False           True           True           True          False          False
  pontilhado e número                     False          False          False          False          False          False
  12 X numa linha                         False           True           True          False           True          False
  24 X numa linha                         False           True           True           True           True           True

(2) Falhas dos objetos da Fase 2 com o OCR real (Fase 1 de produção, OCR gravado traduzido por
    `ocr_pagina`, reconciliação): tipo, mensagem e o que cobre o objeto.

  Cinco_Pag_teste_inicial..pdf:
      4 × VAZIO sob pulado (Diagram) — p. [2]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
      1 × VAZIO sob pulado (Picture) — p. [2]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região

  DO_paginas_teste.pdf:
     10 × VAZIO sob nenhum bloco — p. [1, 4, 5]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região

  Manual CGM - Gestão e Fisc de Contratos 2023.pdf:
     22 × VAZIO sob pulado (Picture) — p. [5, 6, 10, 18, 24, 48]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
     21 × VAZIO sob Table — p. [41, 43, 44, 46, 47]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
      5 × VAZIO sob nenhum bloco — p. [1, 2, 27, 42, 46]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
      3 × VAZIO sob pulado (Diagram) — p. [6]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
```

## Saída do script — Parte A4, depois da frente (2026-11-24)

```text
==============================================================================
PARTE A4 — falha do bloco do OCR propagada; detector de loop sobre o texto sem tags
==============================================================================
OCR real gravado: 58 páginas, 754 blocos; com erro: 0; páginas sem bloco: 0; páginas com regeneração ou modo bloco: 0

(1) Detector de loop (`detect_repeat_token` do Surya) por variante do texto testado:
  HTML (hoje)                    0 de 715 blocos reais 
  sem tags                       0 de 715 blocos reais 
  tags→espaço                    0 de 715 blocos reais 
  sem tags nem espaço            0 de 715 blocos reais 
  sem tags + guarda              0 de 715 blocos reais 
  sem tags nem espaço + guarda   0 de 715 blocos reais 

  casos montados (True = vira LOOP e o bloco inteiro é descartado):
  (colunas: as variantes acima, e `ocr_pagina` como ficou — HTML ou texto sem tags nem espaço, com a guarda)
                                    HTML (hoje)       sem tags    tags→espaço sem tags nem e sem tags + gua sem tags nem e    PRODUÇÃO
  loop fechado por tag                    False           True           True           True           True           True        True
  item de lista repetido                  False           True           True           True           True           True        True
  linha de tabela repetida                False           True           True           True           True           True        True
  HTML truncado em loop                    True           True           True           True           True           True        True
  células vazias truncadas                 True          False          False          False          False          False        True
  p.47 real, modelo vazio                 False          False          False          False          False          False       False
  p.47 real, X na última linha            False           True           True          False           True          False       False
  p.47 real, X em todas                   False           True           True          False           True          False       False
  p.47 real, linhas iguais                False           True           True           True           True           True        True
  assinatura, 20 sublinhados              False           True           True           True          False          False       False
  pontilhado no fim                       False           True           True           True          False          False       False
  pontilhado e número                     False          False          False          False          False          False       False
  12 X numa linha                         False           True           True          False           True          False       False
  24 X numa linha                         False           True           True           True           True           True        True
  produção sobre os 715 blocos reais: 0 em loop 

(2) Falhas dos objetos da Fase 2 com o OCR real (Fase 1 de produção, OCR gravado traduzido por
    `ocr_pagina`, reconciliação): tipo, mensagem e o que cobre o objeto.

  Cinco_Pag_teste_inicial..pdf:
      4 × VAZIO sob pulado (Diagram) — p. [2]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('Diagram')
      1 × VAZIO sob pulado (Picture) — p. [2]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('Picture')

  DO_paginas_teste.pdf:
     10 × VAZIO sob nenhum bloco — p. [1, 4, 5]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região

  Manual CGM - Gestão e Fisc de Contratos 2023.pdf:
     22 × VAZIO sob pulado (Picture) — p. [5, 6, 10, 18, 24, 48]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('Picture')
     21 × VAZIO sob Table — p. [41, 43, 44, 46, 47]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco 'Table' do OCR, descartado na reconciliação (DAN-0006)
      5 × VAZIO sob nenhum bloco — p. [1, 2, 27, 42, 46]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
      3 × VAZIO sob pulado (Diagram) — p. [6]
          mensagem: roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('Diagram')

(3) Propagação da falha do OCR, pela reconciliação até o marcador do item 10 da Fase 3 (nenhum caso real:
    nenhum bloco do corpus voltou com erro).

  (a) Com o RecognitionPredictor real e o cliente roteirizado da Parte E; um glifo sob o bloco do
      layout (20–380 pt) e um fora dele:

    página com erro sempre; layout respondendo; bloco com erro sempre
      blocos: 1, com falha: 1; falha da página: não
      objeto (100, 100, 110, 110), 1 glifo(s), rótulo Text: *[Conteúdo não extraído — erro da ferramenta: bloco 'Text' retornou com error=True]*
        ERRO_FERRAMENTA, tentativas 4; mensagem: bloco 'Text' retornou com error=True
      objeto (385, 385, 395, 395), 0 glifo(s), rótulo None: *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*
        VAZIO, tentativas None; mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
      lista do documento: 2 falha(s), 2 distinta(s); 0 sem objeto: []

    página com erro sempre; layout respondendo; bloco em loop sempre
      blocos: 1, com falha: 1; falha da página: não
      objeto (100, 100, 110, 110), 1 glifo(s), rótulo Text: *[Conteúdo não extraído — ferramenta entrou em loop de repetição]*
        LOOP, tentativas None; mensagem: HTML do bloco 'Text' em loop de repetição
      objeto (385, 385, 395, 395), 0 glifo(s), rótulo None: *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*
        VAZIO, tentativas None; mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
      lista do documento: 2 falha(s), 2 distinta(s); 0 sem objeto: []

    página aceita com um bloco em loop fechado por tag (passava antes da frente A4)
      blocos: 1, com falha: 1; falha da página: não
      objeto (100, 100, 110, 110), 1 glifo(s), rótulo Text: *[Conteúdo não extraído — ferramenta entrou em loop de repetição]*
        LOOP, tentativas None; mensagem: texto do bloco 'Text', sem as tags, em loop de repetição
      objeto (385, 385, 395, 395), 0 glifo(s), rótulo None: *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*
        VAZIO, tentativas None; mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
      lista do documento: 2 falha(s), 2 distinta(s); 0 sem objeto: []

    página e layout com erro sempre (servidor mudo: falha da página desde a frente A4)
      blocos: 0, com falha: 0; falha da página: sim
      objeto (100, 100, 395, 395), 2 glifo(s), rótulo None: *[Conteúdo não extraído — erro da ferramenta: o OCR devolveu a página sem nenhum bloco, e ela não está em branco]*
        ERRO_FERRAMENTA, tentativas None; mensagem: o OCR devolveu a página sem nenhum bloco, e ela não está em branco
      lista do documento: 1 falha(s), 1 distinta(s); 0 sem objeto: []

  (b) Página montada, sem servidor:
      blocos: 'Text' com erro (40–300 × 40–80) sobre dois glifos e sobre um terceiro (250) que o bloco
      bom (200–400) também cobre; 'SectionHeader' em loop sobre um título nativo; 'Text' com erro sem nada
      por baixo; 'Picture' pulado, 'Table' e nenhum bloco, cada um sobre um glifo.
      objeto (250, 50, 260, 60), ocr, rótulo Text: <p>lido pelo bloco bom</p>
      objeto (50, 50, 80, 60), 2 glifo(s), rótulo Text: *[Conteúdo não extraído — erro da ferramenta: bloco 'Text' retornou com error=True]*
        ERRO_FERRAMENTA, tentativas 4; mensagem: bloco 'Text' retornou com error=True
      objeto (40, 200, 300, 220), 0 glifo(s), rótulo Text: *[Conteúdo não extraído — erro da ferramenta: bloco 'Text' retornou com error=True]*
        ERRO_FERRAMENTA, tentativas 4; mensagem: bloco 'Text' retornou com error=True
      objeto (100, 350, 110, 360), 0 glifo(s), rótulo None: *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*
        VAZIO, tentativas None; mensagem: roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco pulado pelo OCR ('Picture')
      objeto (400, 400, 410, 410), 0 glifo(s), rótulo None: *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*
        VAZIO, tentativas None; mensagem: roteado para OCR (ABSORVIDO_OCR), mas coberto só por bloco 'Table' do OCR, descartado na reconciliação (DAN-0006)
      objeto (580, 700, 590, 710), 0 glifo(s), rótulo None: *[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*
        VAZIO, tentativas None; mensagem: roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
      objeto (40, 120, 500, 150), nativa, rótulo None: <p>1. TÍTULO NATIVO</p>
      lista do documento: 6 falha(s), 6 distinta(s); 1 sem objeto: [('LOOP', "texto do bloco 'SectionHeader', sem as tags, em loop de repetição")]
```
