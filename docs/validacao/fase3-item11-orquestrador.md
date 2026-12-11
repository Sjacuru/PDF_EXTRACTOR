# Validação do item 11 da Fase 3 — orquestrador `extrair_para_markdown` e os primeiros golden-files da Fase 3

- **Data:** 2026-12-07 a 2026-12-10
- **Módulos:** `src/pdf_extractor/fase3/orquestrador.py` (novo: `extrair_para_markdown`, `montar_markdown`), `src/pdf_extractor/__init__.py` (exportação tardia, PEP 562), `fase3/modelos.py` (docstring de `ResultadoExtracao`), `fase3/serializacao.py` (`cabeca_da_cadeia`, `marca_de_continuacao`); na Fase 2, por decisões tomadas na revisão: `fase2/ocr.py` (`verificar_ambiente_do_ocr`; a configuração do OCR derruba o servidor llama.cpp de outro modelo), `fase2/descricao.py` (`parar_servidor_llamacpp_de_outro_modelo`), `fase2/orquestrador.py` (recusa no começo), `fase2/reconciliacao.py` (bloco sem palavra não é utilizável)
- **Testes:** `tests/fase3/test_orquestrador.py` (novo, com os dois golden-files em `tests/fase3/golden/`), `tests/fase3/conftest.py` (novo); os backends falsos e o isolamento de ambiente da Fase 2 passaram de `tests/fase2/test_orquestrador.py` a `tests/fase2/apoio.py`, para a Fase 3 os reusar
- **Scripts:** `scripts/validar_orquestrador_fase3.py` (novo); saídas em `docs/validacao/fase3-item11-saidas/` (`cinco.md`, `do.md`, `manual.md`); `scripts/validar_ordem_leitura.py` com o cache do DO renomeado
- **Origem:** item 11 da Anatomia da Fase 3, o último (Ramo 9, interface pública), depois da reabertura da Fase 2 (frentes B, A3, D, E, A4, C, A2 e A1)

> Artefato de inspeção humana. Os golden-files estão em `tests/fase3/golden/`; as saídas dos documentos reais aqui citadas NÃO são golden-files (o VLM é simulado, e o OCR é o real gravado).

## Desenho aprovado (usuário, 2026-12-07)

`extrair_para_markdown(caminho_arquivo, det_predictor=None, recognition_predictor=None, backend=None) -> ResultadoExtracao(markdown, falhas)`: Fase 1 (`mapear_geometria`), Fase 2 (`classificar_e_extrair`) e Fase 3 (`montar_markdown`), sem escrever arquivo e sem lote. `montar_markdown` é a Fase 3 inteira sobre a saída da Fase 2, sem modelo, na ordem da Anatomia: blocos repetidos (item 3), ordem de leitura por página (item 5), continuidade de tabela (item 6) com os blocos repetidos devolvidos à verificação de texto entre os trechos, e a serialização nó a nó.

- **Abertura de página** (opção b): toda página começa por `*(Página N)*`, no estilo das outras marcas, ou pela nota de página 100% OCR, que também diz o número. Sem ela, a marca de um bloco repetido citaria páginas que o leitor não localiza, e quem lê não teria como citar a página.
- **Despacho**, nesta ordem: falha (um marcador por falha) → texto → tabela → imagem → `ValueError` para o nó que nenhum serializador aceita (estados que a Fase 2 não produz; falhar alto, como os serializadores dos itens 9 e 10).
- **Colapso de marcadores**: marcadores iguais (mesmo texto na variante singular) e consecutivos viram a variante com contagem do item 10; o que não emite nada (texto de OCR vazio) não interrompe a sequência; a sequência não atravessa a fronteira de página.
- **Blocos unidos por uma linha em branco** (um parágrafo colado ao `</table>` seria engolido pelo bloco HTML do CommonMark); o Markdown termina com uma quebra de linha; documento sem página devolve string vazia.
- **Dois golden-files**: o sintético da Fase 1 e o sintético de tabela continuada (23 páginas), com a Fase 1 de verdade e os backends falsos e determinísticos do golden-file da Fase 2.

## Primeira revisão adversarial (2026-12-07/08)

Um agente independente. Confirmou, por execução:
- a suíte passava (756);
- as três saídas reais e os golden-files renderizam no cmark-gfm e no markdown-it sem parágrafo engolido nem tabela quebrada;
- toda falha anexada a um nó vira marcador nos dados reais (5 = 5, 10 = 10, 30 = 30);
- o isolamento de ambiente nos testes funciona: nenhum servidor tocado, configuração restaurada.

Aplicados sem mudar o desenho:
- a fixture de isolamento da Fase 2 passou a ser ativada pelo `conftest` da Fase 3 (um import removido a desligaria em silêncio), e o golden 1 confere que a sentinela do llama.cpp é a do diretório temporário;
- testes para os mutantes que sobreviviam (marcador e continuação, rompimento da sequência por texto emitido, servidor indisponível de OCR × de VLM, mutação da entrada por campos) e para a fiação da função pública (as falhas da Fase 2 chegam ao resultado, numa tupla);
- a docstring sobre a ordem do despacho, que exagerava (texto e imagem já excluem o objeto com falha; a ordem só importa entre falha e tabela);
- declarado que um objeto com duas falhas iguais daria "em 2 regiões" para uma região só (nenhum produtor emite).

Quatro achados viraram decisões do usuário em 2026-12-08:

1. **Segunda chamada no mesmo processo (grave, anterior a este item).** A passada de descrição da Fase 2 para o servidor de OCR e aponta o `settings` do Surya para o modelo do VLM, e a configuração do OCR, idempotente, não a desfazia. Um segundo documento mandava o OCR ao servidor parado (tudo marcador) ou, com um `RecognitionPredictor` novo, ao VLM, sem falha nenhuma. **Decisão (a):** falha alta. `fase2.ocr.verificar_ambiente_do_ocr` levanta `RuntimeError` ("um documento por processo") quando o `settings` aponta para o modelo de descrição. Ela roda em toda configuração do OCR (inclusive a por página de `ocr_pagina`), no começo de `classificar_e_extrair` e no começo de `extrair_para_markdown`. O teste é sobre o estado que estraga o OCR: um primeiro documento sem imagem a descrever não troca nada, e o segundo roda certo. Voltar ao OCR no mesmo processo fica pendência da camada de lote.
2. **Página só com trecho de continuação de tabela parecia vazia.** As linhas dela saem sob a página da cabeça da cadeia; no manual, a p.44 trazia só "Preenchido por:", e as 18 linhas dela apareciam sob a p.43. **Decisão:** a continuação emite, no lugar dela, `*(continuação da tabela da página N: as linhas desta página saem lá)*`, com a página da cabeça (`cabeca_da_cadeia` segue as ligações para trás; numa cadeia de três, a terceira página cita a primeira). A marca interrompe uma sequência de marcadores de falha.
3. **Bloco do OCR só `<img/>`.** É o caso do cabeçalho do Diário Oficial nas 5 páginas e de uma faixa da capa do manual: os 6 únicos sem palavra entre os 715 blocos com conteúdo do OCR gravado. O bloco reivindicava as imagens e os vetores sob ele e virava um objeto que a Fase 3 escrevia `![]()`: a imagem sumia sem marca. **Decisão (a):** bloco sem palavra (`tem_palavra`) é tratado como o que voltou vazio. Ele não reivindica nada, os objetos sob ele ficam com outro bloco ou viram `VAZIO` ("bloco do OCR que voltou sem texto"). A opção (c), mandar essas imagens ao VLM, ficou registrada como pendência.
4. **Parágrafos numerados em objetos vizinhos** formam uma lista só ao renderizar, e o renderizador pode renumerá-la. **Decisão:** declarar na docstring; o texto cru continua certo.

## Segunda revisão adversarial (2026-12-08/10), das quatro decisões

Um agente independente: duas tentativas caíram (travamento e erro de rede) sem tocar no código; a terceira, retomada, terminou. Ela rodou sondas, uma busca aleatória em 20.000 páginas para a decisão 3 (nenhuma mensagem sem motivo, nenhum motivo repetido, nenhum objeto de OCR sem palavra, absorvidos conservados) e 20 mutantes: 18 morrem, 1 equivalente e 1 sobrevivia (corrigido abaixo).

- **Médio — "processo novo" não funcionava.** As duas configurações ligam `SURYA_INFERENCE_KEEP_ALIVE`, e o Surya então não registra a parada do servidor na saída do processo (`attach_or_spawn`). O servidor do VLM continuava de pé, e no processo seguinte o OCR o achava pela sentinela e recusava anexar (`SpawnError`: "serves 'qwen2.5-vl-3b-instruct', expected 'datalab-to/surya-ocr-2'"). Todo objeto do OCR saía `SERVIDOR_INDISPONIVEL`. Anterior à decisão 1, mas a mensagem dela receitava esse caminho. **Decisão do usuário (2026-12-10), opção (a):** a primeira configuração do OCR num processo derruba o servidor `llamacpp` cuja sentinela registra outro modelo (`descricao.parar_servidor_llamacpp_de_outro_modelo`). É o lado do OCR do que a configuração da descrição já fazia do lado dela. O servidor de OCR de pé de um processo anterior (sem imagem a descrever) fica, e é reaproveitado. Sentinela ausente, malformada ou sem modelo registrado: nada a fazer. Com o `settings` ainda no modelo de descrição, a recusa vem antes e nada é parado. Sonda com o código do Surya e um servidor HTTP falso fazendo o papel do VLM de pé: antes, `SpawnError`; depois, a sentinela some e o Surya sobe o servidor de OCR. A mesma sonda conferiu que a sentinela da Fase 2 e a do Surya são o mesmo arquivo. A validação com o servidor real fica pendente. Duas guardas da revisão final (2026-12-10): o processo da sentinela só é morto se a porta registrada responde — a sentinela sobrevive até a um reinício, e o PID dela pode ser de outro processo hoje (o Windows recicla PIDs); vale também para o lado da descrição —, e com servidor externo (`SURYA_INFERENCE_URL`) nada é tocado. Os scripts de validação sem servidor apontam a sentinela para um arquivo que não existe (`coletar_ocr_real.sem_servidor_local`). As opções recusadas: desligar o `KEEP_ALIVE` na descrição (não cobre processo derrubado) e só documentar.
- **Menor — a recusa chegava tarde.** Vinha só na passada de OCR, depois da Fase 1 inteira (minutos por documento) e depois de a classificação gravar a estrutura das tabelas nos objetos de entrada. Agora vem no começo das duas funções públicas; testado, com a Fase 1 trocada por uma que falha se rodar, e com uma tabela de entrada que continua intacta.
- **Menor — teste da guarda.** Ele olhava dois campos, e o mutante "guarda depois dos efeitos, só no caminho ainda não configurado" sobrevivia. Agora compara todos os campos que a configuração toca e `_REGEN_ROUNDS`; o mutante morre (conferido).
- **Menor — `cabeca_da_cadeia`** com um gerador devolvia a cabeça errada em silêncio, e com uma ligação repetida levantava erro. Agora materializa e deduplica a entrada, como `serializar_tabela`.
- **Menor — docstring de `_bloco_utilizavel`.** Dizia que o critério era o da resposta vazia do VLM (`_tem_texto_util`), que é mais frouxo (aceita "—", "§", "✓"). Corrigida: é o critério do bloco de tabela que substitui uma grade.
- **Menor — consequências da decisão 3, declaradas, sem caso no corpus.** Também deixa de ser conteúdo o bloco só de pontuação, só de caixa de seleção, só de régua (`<hr/>`), só de fórmula sem letra nem dígito, e a imagem com texto alternativo (o alt se perde).

A revisão respondeu também: todo uso de `_bloco_utilizavel` e de `bloco.conteudo` na reconciliação é coerente, e nenhum bloco conta em dois motivos da mensagem de `VAZIO`. A guarda cobre os dois caminhos de OCR da Fase 2 e não dispara nos scripts de validação (eles ligam `_ambiente_configurado` da descrição por fora, e o modelo não muda). O import novo de `descricao.py` em `ocr.py` não cria ciclo. A marca de continuação, com a saída real do detector, cita a página da cabeça nas 8 ligações do sintético e na do manual.

## Golden-files (aprovados pelo usuário em 2026-12-10)

**`tests/fase3/golden/sintetico_fase1.md`** (2 páginas):
- *Página 1:* título e parágrafo nativos; a tabela 3×3 em pipe-table; a transcrição da imagem com texto, com a marca de OCR; a imagem decorativa, com a marca de descrição.
- *Página 2:* as duas tabelas sobrepostas fundidas numa grade só, em HTML com mescla, e as linhas soltas que a grade não reparte (DAN-0003); a imagem decorativa consolidada; os dois blocos de texto sobrepostos fundidos num parágrafo (DAN-0002).

Limitações registradas, não defeitos deste item.

**`tests/fase3/golden/sintetico_tabela_continuada.md`** (23 páginas, 25 KB):
- o rodapé "Página 18" sai no topo, como bloco repetido;
- cada cadeia de tabela sai uma vez, na página da cabeça;
- 8 marcas de continuação, nas páginas 2, 4, 6, 7, 13, 15, 21 e 23, cada uma com a página da cabeça (a da p.7 cita a p.5: cadeia 5→6→7).
- O caso 9 não liga as duas tabelas: o OCR falso rotula o rodapé `Text`, não `PageFooter`, e o rodapé volta à verificação de texto entre os trechos. Com o OCR real ele seria `PageFooter` (validação do item 6). É do backend falso, não do orquestrador.

Os dois rodam a função pública de ponta a ponta com a Fase 1 de verdade (o detector do Surya em CPU): 153 s os dois juntos nesta máquina. O texto que o OCR falso devolve vem da introspecção nativa (sem o detector), para a Fase 1 rodar uma vez por teste.

## Validação nos três documentos reais

`scripts/validar_orquestrador_fase3.py`: a Fase 1 de produção (em cache), a Fase 2 inteira com o OCR real gravado (`docs/validacao/ocr_real/`) e um VLM simulado, cuja descrição se declara simulada e traz um identificador tirado dos pixels do recorte, e `montar_markdown`. Saída da execução final (2026-12-10):

```
===== Cinco_Pag_teste_inicial..pdf: 5 páginas → docs\validacao\fase3-item11-saidas\cinco.md
  Fase 2 com o OCR gravado: 2.7 s; Fase 3: 0.03 s; 9504 caracteres, 83 blocos; 5 falha(s) na lista ({'VAZIO': 5})
  aberturas de página: 0 | notas de página 100% OCR: 5 | marcas de OCR por bloco: 1 | descrições de VLM: 9
  marcadores de falha: 2 | marcadores com contagem: 1 | marcas de continuação de tabela: 0
  tabelas em pipe: 0 | tabelas em HTML: 0 | blocos repetidos: 1
  cmark-gfm  : 0 tabela(s) de 0; 5 abertura(s) de 5; 3 marcador(es) de 3; 0 continuação(ões) de 0
  markdown-it: 0 tabela(s) de 0; 5 abertura(s) de 5; 3 marcador(es) de 3; 0 continuação(ões) de 0

===== DO_paginas_teste.pdf: 5 páginas → docs\validacao\fase3-item11-saidas\do.md
  Fase 2 com o OCR gravado: 9.9 s; Fase 3: 0.33 s; 37498 caracteres, 216 blocos; 47 falha(s) na lista ({'VAZIO': 47})
  aberturas de página: 0 | notas de página 100% OCR: 5 | marcas de OCR por bloco: 1 | descrições de VLM: 5
  marcadores de falha: 3 | marcadores com contagem: 10 | marcas de continuação de tabela: 0
  tabelas em pipe: 3 | tabelas em HTML: 2 | blocos repetidos: 1
  cmark-gfm  : 5 tabela(s) de 5; 5 abertura(s) de 5; 13 marcador(es) de 13; 0 continuação(ões) de 0
  markdown-it: 5 tabela(s) de 5; 5 abertura(s) de 5; 13 marcador(es) de 13; 0 continuação(ões) de 0

===== Manual CGM - Gestão e Fisc de Contratos 2023.pdf: 48 páginas → docs\validacao\fase3-item11-saidas\manual.md
  Fase 2 com o OCR gravado: 7.4 s; Fase 3: 0.31 s; 93179 caracteres, 710 blocos; 48 falha(s) na lista ({'VAZIO': 48})
  aberturas de página: 47 | notas de página 100% OCR: 1 | marcas de OCR por bloco: 7 | descrições de VLM: 61
  marcadores de falha: 16 | marcadores com contagem: 4 | marcas de continuação de tabela: 1
  tabelas em pipe: 1 | tabelas em HTML: 8 | blocos repetidos: 15
  cmark-gfm  : 9 tabela(s) de 9; 48 abertura(s) de 48; 20 marcador(es) de 20; 1 continuação(ões) de 1
  markdown-it: 9 tabela(s) de 9; 48 abertura(s) de 48; 20 marcador(es) de 20; 1 continuação(ões) de 1
```

(As contagens por marca estão em linhas juntadas por "|" aqui; o script imprime uma por linha.) Nos dois renderizadores, toda tabela, abertura, marcador e marca de continuação sai no lugar certo. A Fase 3 custa menos de meio segundo por documento. O texto dos 15 blocos repetidos do manual são descrições simuladas de imagens decorativas idênticas em várias páginas, agrupadas pelo item 3. Com o VLM real, o agrupamento depende de ele descrever a mesma imagem com as mesmas palavras.

**Efeito das decisões de 2026-12-08, antes × depois:**
- **Decisão 2:** a p.44 do manual agora abre com a marca de continuação. Depois dela vêm "Preenchido por:" e "Data: Revisado por:", o texto nativo abaixo da tabela.
- **Decisão 3, manual:** o `![]()` da capa vira um marcador de 18 regiões, e os `VAZIO` sobem de 30 para 48.
- **Decisão 3, Diário Oficial:** os `VAZIO` sobem de 10 para 47 (37 "voltou sem texto ('PageHeader')"). Nas páginas 2 a 5, o `![]()` do cabeçalho vira um marcador por página.
- **Decisão 3, p.1 do Diário Oficial (eu previa "um marcador por página", e não foi o que saiu):** 33 regiões saem em cinco grupos de marcadores. Trinta estão sob o `<img/>` e são o logotipo da Prefeitura, à esquerda do título: nove glifos vetoriais de uma palavra, três formas vetoriais grandes e dezoito fragmentos de imagem com texto detectado. O OCR os viu como figura e não leu nada. As outras três já eram `VAZIO` antes, fora de qualquer bloco: uma régua e duas lascas de imagem. Os grupos saem intercalados com as descrições das partes do logotipo que vão ao VLM. A perda é real; antes ficava atrás de um `![]()`. A pendência (c) da decisão 3 é o que reduziria esse ruído.
- **Ordem de leitura do Diário Oficial** (`validar_ordem_leitura.py do`, item 5 da Fase 3): os mesmos pares discordantes de antes, 0/45, 0/15, 261/2080, 1/3916 e 0/136. O total de pares caiu porque cada página perdeu o nó do `<img/>`.
- **PDF de 5 páginas:** igual.

## Limites e pendências

- **`extrair_para_markdown` nunca rodou numa chamada só com o OCR e o VLM reais.** A GPU da máquina canônica comporta uma ferramenta por vez, e o pipeline ainda não roda lá (DAN-0001; decisão de 2026-09-12). Os golden-files provam a fiação com backends falsos; a validação usa o OCR real gravado e um VLM simulado. Nenhuma descrição real do VLM está gravada.
- **Voltar ao OCR no mesmo processo depois da descrição**: pendência da camada de lote (refazer o ambiente do OCR, parar o servidor do VLM, largar a conexão guardada), com validação no servidor real.
- **Parada do servidor de outro modelo no processo novo**: validada com sentinela, processo e servidor falsos (o `os.kill` trocado por um registro; a porta, por um socket local); falta validar com o servidor real.
- **Pendência (c) da decisão 3**: mandar ao VLM as imagens sob bloco do OCR sem palavra ou pulado (`Picture`, `Diagram`). Resolveria também os 30 casos da frente A4 sob bloco pulado.
- **Limite declarado (decisão 4):** parágrafos numerados vizinhos viram uma lista só ao renderizar.

## Suíte

`uv run pytest`: 785/785 (2026-12-10), com os golden-files das três fases.
