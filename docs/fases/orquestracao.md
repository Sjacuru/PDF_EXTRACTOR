# Camada transversal de orquestração

Histórico de desenho e implementação da camada transversal de orquestração (lote de 1–10 PDFs, um documento por processo, checkpoint incremental, progresso): levantamento, grill-me, anatomia e implementação item a item. O estado atual fica no `CLAUDE.md`; o plano de execução, em `docs/plano-de-execucao.md`.

## Levantamento antes do grill-me (2026-12-11)

Só fatos, com a fonte. Nenhuma recomendação. O que não pôde ser verificado está marcado "não verificado". Lido: `CLAUDE.md`, `docs/pendencias.md`, o código das três fases, `docs/dan/0001`, as validações em `docs/validacao/` e os trechos de `fase2.md` e `fase3.md` achados por grep.

### 1. Decidido, com fonte

| Tema | O que está decidido | Fonte |
|---|---|---|
| Perfil de carga | Lotes de 1–10 PDFs, 1000–2000 páginas somadas por lote, 30 min a 3 h por lote (~1,8–5,4 s/página em média) | `CLAUDE.md` > "Decisões Estratégicas"; texto idêntico desde o commit inicial `ba76074` |
| Falha de um documento | "Falha em um documento não derruba o lote" | mesma linha do `CLAUDE.md`; `fase3.md` > Ramo 9 ("resiliência a falha de um documento") |
| Paralelismo | "Fora de escopo" | mesma linha do `CLAUDE.md`, sem outro registro |
| Checkpoint | "Incremental por página/estágio será avaliado na anatomia do módulo" | mesma linha do `CLAUDE.md`. Nada decidido além de que é avaliado |
| Topologia | Monolítica: o pipeline roda inteiro numa só máquina; as máquinas nunca se comunicam dentro do pipeline | DAN-0001 > "Diretrizes Estáveis" |
| Interface | Biblioteca importável; serviço, fila e API são adiados | DAN-0001 > "Áreas de Complexidade Adiadas" e "Não-Objetivos" (inclui "orquestração multi-máquina") |
| Lote fora da Fase 3 | `extrair_para_markdown` processa um arquivo por chamada; coordenar vários é da camada de orquestração | `fase3.md` > Ramo 9 ("Lote… confirmado fora de escopo"); docstring de `fase3/orquestrador.py` |
| GPU | Uma ferramenta por vez na canônica (OCR 8082, VLM 8081) | `CLAUDE.md` > "Ambiente"; seção 3 |

**"Um documento por processo": o que achei.**
- É decisão do usuário de 2026-12-08, registrada em `fase3.md` > item 11 da implementação, "Primeira revisão adversarial e decisões do usuário (2026-12-08)", decisão (1); em `fase2.md` > item 4, "Reaberto em 2026-12-08 e 2026-12-10"; em `docs/validacao/fase3-item11-orquestrador.md` > "Primeira revisão adversarial", achado 1; e nas docstrings de `fase2/ocr.py::configurar_ambiente_ocr`, `fase2/orquestrador.py` e `fase3/orquestrador.py`.
- Mas é a **opção (a) "falha alta"**, não um desenho de lote. O achado: depois da passada de descrição, o `settings` do Surya aponta para o VLM e o OCR do documento seguinte sairia errado em silêncio. A decisão foi levantar `RuntimeError` (`verificar_ambiente_do_ocr`). O texto diz, nos três lugares, que **voltar ao OCR no mesmo processo é pendência da camada de lote** (`pendencias.md`, linha "Voltar ao OCR no mesmo processo…").
- A recusa é condicional ao estado, não à contagem: um primeiro documento sem imagem a descrever não troca nada, e o segundo roda no mesmo processo (`ocr.py:119-168`).
- Fora desses registros, "um documento por processo" aparece só como parte do nome do próximo módulo em `CLAUDE.md` (linha "Próximo") e no cabeçalho de `docs/fases/orquestracao.md`. Não achei decisão de que o lote **será** feito com um processo por documento. O que está decidido é que um segundo documento no mesmo processo, depois do VLM, é recusado hoje.

### 2. A interface atual

`extrair_para_markdown(caminho_arquivo, det_predictor=None, recognition_predictor=None, backend=None) -> ResultadoExtracao(markdown: str, falhas: tuple[FalhaRegistrada, ...])`. Fonte: `fase3/orquestrador.py:153-177`; exportada por `pdf_extractor/__init__.py` (PEP 562).

Sequência: `verificar_ambiente_do_ocr()` → `mapear_geometria` (Fase 1) → `classificar_e_extrair` (Fase 2) → `montar_markdown` (Fase 3).

**Efeitos colaterais.**
- Não escreve arquivo (docstring do módulo, Ramo 9).
- Liga e para servidores llama.cpp pelo Surya, sem controle do chamador: o Surya sobe o servidor de OCR se não houver um de pé (`SURYA_INFERENCE_KEEP_ALIVE = True`, `ocr.py:205`). A passada de descrição derruba o servidor de OCR (`_parar_servidor_llamacpp_existente`, `descricao.py:94-133`) e sobe o do VLM. `KEEP_ALIVE` deixa o servidor vivo depois do processo (`descricao.py:140-152`).
- A primeira configuração do OCR num processo derruba o servidor cuja sentinela (`~/.cache/datalab/surya/llamacpp_server.json`, `descricao.py:83`) registra outro modelo (`parar_servidor_llamacpp_de_outro_modelo`, `descricao.py:136-174`). Só mata o PID se a porta da sentinela responde. Com `SURYA_INFERENCE_URL` (servidor externo), não toca em nada (`descricao.py:165`).
- Muta o singleton `surya.settings.settings` (`LLAMA_CPP_NGL`, `NO_MMPROJ_OFFLOAD`, `EXTRA_ARGS`, `INFERENCE_PARALLEL=1`, `BACKEND`, `KEEP_ALIVE`, `FULLPAGE_REGEN`, `_REGEN_ROUNDS` via monkeypatch; `ocr.py:169-210`) e, na descrição, `SURYA_MODEL_CHECKPOINT` e os campos GGUF (`descricao.py:220-223`). Dois booleanos de módulo (`_ambiente_configurado`, em `ocr.py:52` e `descricao.py:85`) tornam as duas configurações idempotentes.
- Variável de ambiente lida: `PDF_EXTRACTOR_LLAMA_NGL` (padrão "0"; `ocr.py:183`). Credenciais da máquina canônica (`MAQUINA_CANONICA_*`) só nos scripts, não no pacote (DAN-0001 > Histórico).

**Modelos no processo.** `DetectionPredictor` (Fase 1) e `RecognitionPredictor` (OCR) são criados a cada chamada se omitidos; `LlamaCppBackend` (VLM) idem. O detector não tem servidor e não entra no problema do ambiente (docstring de `fase3/orquestrador.py`). `mapear_geometria` diz que reaproveitar o `det_predictor` entre documentos de um lote é o ponto de passá-lo, "já que carregar o modelo é a parte mais lenta" (`fase1/orquestrador.py:32-34`). Não achei medição do tempo de carga do detector (não verificado).

**O que escapa e o que vira falha.**
- Vira `FalhaRegistrada` (volta em `falhas` e, se anexada a nó, em marcador no Markdown): bloco do OCR com `error`, loop de repetição, página sem bloco que não está em branco (`ocr.py:410-465`); `SpawnError` na passada de OCR ou de descrição, que marca a passada inteira como `SERVIDOR_INDISPONIVEL` e não repete por página (`fase2/orquestrador.py:196-262`); grade de tabela não reconstruível (`ERRO_FERRAMENTA`).
- Escapa como exceção: `RuntimeError` da guarda "um documento por processo"; `RuntimeError` de `verificar_cliente_surya` e do patch de `_REGEN_ROUNDS` se a versão do Surya mudou; `ValueError` de nó que nenhum serializador aceita, "estado que a Fase 2 não produz" (`fase3/orquestrador.py:246`). `fitz.open` num PDF ilegível: não verificado se é tratado; não há `try` em volta no código lido.
- A falha que não chegou a objeto algum existe só em `falhas`, não no texto (docstring de `fase3/modelos.py::ResultadoExtracao`).

**Por que o processo não volta ao OCR depois do VLM.** `configurar_ambiente_descricao` aponta `settings.SURYA_MODEL_CHECKPOINT` para `qwen2.5-vl-3b-instruct` (e os GGUF), depois de parar o servidor de OCR. `configurar_ambiente_ocr` é idempotente e não desfaz isso. Com `RecognitionPredictor` novo, o OCR iria ao modelo do VLM, sem falha; com o antigo, ao servidor parado, e tudo viraria marcador. Por isso `verificar_ambiente_do_ocr` levanta `RuntimeError` quando `settings.SURYA_MODEL_CHECKPOINT == MODEL_CHECKPOINT_DESCRICAO` (`ocr.py:97-116`). A pendência diz que voltar exige três coisas: refazer o ambiente do OCR, parar o servidor do VLM e "largar a conexão guardada". Não achei no código nem nos documentos o que é essa "conexão guardada" (só a menção em `ocr.py:157` e `fase3-item11-orquestrador.md` > "Limites e pendências"). Não verificado. Os candidatos estão no cliente do Surya (`LlamaCppBackend`, `RecognitionPredictor`), que não li por dentro.

### 3. A GPU comporta uma ferramenta por vez

- **Na Fase 2, dentro de um documento.** Execução agrupada por ferramenta, "um modelo na memória por vez" (`fase2.md` > "Forma de execução da Fase 2", linha 53; `fase2/orquestrador.py:8-13`). Ordem: classificação e tabela (sem modelo) → uma passada de OCR de página inteira em todas as páginas → reconciliação → uma passada de descrição por VLM em todas as páginas. No mesmo documento, o OCR vem **antes** do VLM, nunca intercalado por página.
- **Na máquina canônica.** RTX 5070 Ti de 16 GB não comporta duas ferramentas (`gpt-oss-20b` sozinho usa ~13,8 GB). Três alvos em portas fixas: padrão 8083, OCR 8082 (`surya-2.gguf`), VLM 8081 (`Qwen3.5-9B-Q6_K.gguf`). Troca por `uv run scripts/maquina_canonica/alternar.py ocr|vlm|padrao`: para o processo e sobe o outro, esperando o `/health` (`scripts/maquina_canonica/README.md` > "Alternância de modelo"; `comum.ps1`, prazo de 120 s por padrão). A troca é por SSH (`conexao.py`), operação **administrativa**, fora do pipeline (DAN-0001 > "Restrições Conhecidas").
- **Custo da troca.** Não achei medição do tempo de troca OCR↔VLM (não verificado: grep em `docs/validacao/`, `fase2.md` e nos `.ps1`; só o prazo máximo de 120 s do health check).
- **Como o pipeline completo rodou na canônica até hoje.** Em duas passadas por script: OCR real com VLM propositalmente indisponível, depois VLM real com OCR indisponível, e os resultados mesclados (`fase2.md` > "Validação do item 7 (orquestrador) contra o PDF real de 5 páginas", linha 217). `extrair_para_markdown` **nunca rodou numa chamada só com OCR e VLM reais** (`fase3-item11-orquestrador.md` > "Limites e pendências").
- **Servidor externo.** Com `SURYA_INFERENCE_URL`, o Surya só confere `/health` e o nome do modelo (`/v1/models`). O alias do VLM na canônica é `Qwen3.5-9B`, e `MODEL_CHECKPOINT_DESCRICAO` é `qwen2.5-vl-3b-instruct` (`descricao.py:78`). `fase2.md` linha 207 registra o contorno usado nas validações (ligar `_ambiente_configurado=True` por fora). Não achei como o código de produção resolve isso na canônica (não verificado; é o ponto de `pendencias.md`, "Onde o pipeline roda em produção").

### 4. Tempos medidos

| Etapa | Número | Máquina | Fonte |
|---|---|---|---|
| Fase 1 (detector do Surya em CPU) | 23,1 s em 5 págs (cinco); 53 s em 5 págs (DO); ~12 s e ~3 s nas págs. 40 e 47 do manual; "uns 10 min" para as 48 págs. do manual | notebook, CPU | `fase2-pipeline-completo-5paginas.md`; `fase3-item5-ordem-leitura-real.md`; `fase2-item5-reconciliacao-pagina-real.md`; docstring de `montar_markdown` ("uns 10"; sem artefato que o meça, não verificado) |
| Classificação e tabela (Fase 2, sem modelo) | ~0,9 s em 5 págs; 2,6 s no manual; 20 s no DO | notebook | `fase2-pipeline-completo-5paginas.md`; `fase2-reabertura-B-sombreado.md` |
| OCR de página inteira, CPU | 165–170 s/pág (5 págs, 822,6 s); pág. 40: 213 s; pág. 47: 809 s (outra rodada: 2705 s) | notebook, CPU | `fase2-pipeline-completo-5paginas.md`; `fase2-item5-reconciliacao-pagina-real.md` |
| OCR de página inteira, GPU | ~24 s numa página (manual); DO por pág.: 25,9 / 86,6 / 318,1 / 102,8 / 334,2 s (2026-11-16, rota pública); coleta antiga: 26 / 77 / 394 / 95 / 296 s | canônica | `scripts/maquina_canonica/README.md`; `fase3-item5-ordem-leitura-real.md` (tabela de revalidação e "Achados da Fase 2 no Diário Oficial") |
| VLM de descrição | 25,9 s para 5 págs; 10,6 s na pág. 1 do manual (45 fragmentos → 4 chamadas); sem a consolidação, 69 min em CPU | canônica (GPU) e notebook (o de 69 min) | `fase2-pipeline-completo-5paginas.md`; `fase2-item6-consolidacao-maquina-canonica.md` |
| Fase 2 inteira com OCR gravado e VLM simulado | 2,7 s (5 págs), 9,9 s (DO), 7,4 s (manual, 48 págs) | notebook | `fase3-item11-orquestrador.md` > "Validação nos três documentos reais" |
| Fase 3 (`montar_markdown`) | 0,03 s (5 págs), 0,33 s (DO), 0,31 s (48 págs) | notebook | mesma seção |
| Golden-files da Fase 3 (Fase 1 real, backends falsos) | 153 s os dois juntos | notebook | `fase3-item11-orquestrador.md` > "Golden-files" |

- O OCR domina: ">94% do tempo", o resto do pipeline "menos de 12 s por página" (`fase2-item5-reconciliacao-pagina-real.md`).
- A extrapolação do perfil de carga: "1000 páginas a ~10 s/página ≈ 2,8 h" (`fase2.md` linha 77), com "o gate não é decidível nesta máquina". Contas com os números medidos (minhas, de aritmética simples): o OCR do DO na canônica soma 867,6 s em 5 págs (média 173,5 s/pág), e 24 s/pág × 1000 págs = 6,7 h. Os dois números ficam acima do teto de 3 h; a variância por página é de ~13× (25,9 s a 334,2 s).
- Sem medição: tempo de carga do `DetectionPredictor`; tempo de troca de servidor; tempo de uma extração de ponta a ponta na canônica; consumo de memória.

### 5. Fronteiras entre estágios

| Fronteira | Tipo que atravessa | Serializável |
|---|---|---|
| Entrada | caminho do PDF (`str` ou `Path`) | trivial |
| Fase 1 → Fase 2 | `list[list[ObjetoGeometrico]]` | `ObjetoGeometrico` é `@dataclass` mutável; `BoundingBox`, `FalhaRegistrada`, `EstruturaTabela`, `CelulaTabela`, `LinhaNativa`, `PalavraNativa`, `ConflitoRegistrado` são `@dataclass(frozen=True)`; enums `StrEnum` (`modelos.py`) |
| Fase 2 → Fase 3 | `tuple[list[list[ObjetoGeometrico]], list[FalhaRegistrada]]` | mesmos tipos |
| Saída | `ResultadoExtracao(markdown, falhas: tuple)` | `@dataclass(frozen=True)` (`fase3/modelos.py:16`) |

- A Fase 2 não consome só o mapa da Fase 1: reabre o PDF (`caminho_pdf`) para os traços vetoriais e a rasterização, "informação que não sobrevive no mapa da Fase 1" (`fase2/orquestrador.py:281-286`). Um checkpoint depois da Fase 1 precisa do PDF original junto.
- **Dentro da Fase 2** há fronteiras entre passadas: `ObjetoRoteado` por página (classificação), `ResultadoOCRPagina`/`BlocoOCR` (OCR; `@dataclass(frozen=True)`, `ocr.py:213`), e os objetos finais. A passada de descrição muta `objetos_finais_por_pagina` em vista (`fase2/orquestrador.py:221-270`). `ObjetoRoteado` e `ResultadoOCRPagina`: serializabilidade não verificada por teste (só vi as definições por cima).
- A Fase 3 identifica objetos por `id()` (`pagina_do_objeto`, `fase3/orquestrador.py:190`), não por chave: depois de desserializar, a identidade se refaz, mas igualdade por valor entre tabelas iguais em páginas diferentes não substitui a identidade (comentário no código, linha 188). Quem desserializar preserva objetos distintos, o que `pickle` e uma reconstrução campo a campo fazem.
- **Precedentes de gravação intermediária**, todos em `scripts/`, nenhum em produção:
  - `pickle` da saída da Fase 1 e da Fase 2 em `<tempdir>/pdf_extractor_validacao/` (`validar_ordem_leitura.py:67-237`, `medir_vies_caixa_ocr.py:45-55`, `prototipo_frente_a1.py:57-304`). Os pickles têm versão implícita: o próprio script avisa que "pickles anteriores não têm `linhas`" (`validar_ordem_leitura.py:176`).
  - JSON da saída crua do Surya por página, incremental ("página já gravada não roda de novo"), em `docs/validacao/ocr_real/{cinco,do,manual}.json` (`scripts/coletar_ocr_real.py`; campos: polígono, rótulo, HTML, `skipped`, `error`, tempo, mensagens do logger). É o único checkpoint por página que existe, e é do estágio OCR, antes da tradução de `ocr_pagina`.
- Não há serialização de `ObjetoGeometrico` em JSON no código lido (não verificado por busca exaustiva em `tests/`).

### 6. Pendências e DANs que dependem desta camada

Linhas de `docs/pendencias.md` (todas as que citam lote, orquestração ou o grill-me):

| Pendência | O que pede | Destrava |
|---|---|---|
| Camada de orquestração (lote 1–10, checkpoint, progresso, falha de um documento) | o próprio módulo | grill-me (`docs/prompts/01_grill-me.md`) |
| PRD | síntese depois de todas as fases | depois das fases do Módulo Piloto |
| Voltar ao OCR no mesmo processo depois da descrição (refazer ambiente, parar o servidor do VLM, largar a conexão guardada) | decidir entre voltar no processo ou processo novo por documento; precisa de servidor real | "Camada de lote; validação com o servidor real" |
| Validar com o servidor real a parada do servidor llama.cpp de outro modelo no processo novo | rodar `parar_servidor_llamacpp_de_outro_modelo` com servidor real (hoje só com sentinela, processo e servidor falsos) | "Máquina canônica alcançável" |
| `extrair_para_markdown` nunca rodou numa chamada só com OCR e VLM reais | execução real ponta a ponta | "Pipeline rodando na máquina canônica (DAN-0001)" |
| Onde o pipeline roda em produção (notebook ou máquina canônica) | decisão adiada em 2026-09-12 | "As fases prontas: as três estão; cabe no grill-me da camada de orquestração" |
| Ajustar `SURYA_INFERENCE_TIMEOUT_SECONDS` em `fase2/ocr.py` | decidir se a canônica precisa; hoje elevado só nos scripts de validação (nenhuma ocorrência em `ocr.py`) | "Evidência de que a canônica precisa" |
| Causa raiz da instabilidade da rota pública da canônica (hipótese: Norton) | teste controlado | operação |

- **DAN-0001 e "onde roda".** O DAN fixa o pipeline como monolítico, numa só máquina, "a máquina GPU canônica". Diz que o caminho que dissolve a tensão com a troca de ferramenta é "o pipeline rodar inteiro na própria máquina canônica": a troca vira "gerência de processo local, mesma categoria do que `descricao.py`/`ocr.py` já fazem", sem rede nem SSH em runtime. A decisão de 2026-09-12 foi: não implementar flipagem/rede agora, "terminar todas as fases primeiro, decidir onde o código roda em produção depois". Gatilho do DAN: módulo piloto "validado no perfil canônico" abre grill-me de exposição como serviço (DAN-0001 > "Gatilhos Futuros"). O DAN não diz onde roda hoje: diz onde **deve** rodar (canônica), enquanto a pendência trata como aberta.
- **Efeito da pendência "Onde roda" nesta camada:** se o pipeline roda no notebook, o OCR na CPU custa 165–809 s/pág, contra o teto de 1,8–5,4 s do perfil de carga (seção 4); se na canônica, a troca de ferramenta é local e a "alternância" por SSH sai do caminho. É dedução minha dos números; o DAN não a escreve.
- DAN-0009 (OCR de página inteira omite região) e DAN-0011 (viés da caixa do OCR) tratam de qualidade, não de lote. Nenhum outro DAN cita a camada.

### 7. Em aberto: o que os documentos dizem que fica para esta camada

1. **Checkpoint incremental "por página/estágio"**: granularidade, formato, onde grava, se vale a pena. "Será avaliado na anatomia do módulo" (`CLAUDE.md`). Depende das fronteiras da seção 5.
2. **Progresso**: o que se reporta e a quem. Citado como parte do módulo (`fases/README.md` linha 31; `pendencias.md`); nenhum documento o define.
3. **Falha de um documento sem derrubar o lote**: o que conta como falha de documento (exceção, `RuntimeError` da guarda, PDF ilegível) e o que se registra. A Fase 3 devolve `falhas` por documento "para o relatório de lote" (`fase3/modelos.py`, docstring; `modelos.py::FalhaRegistrada`, "o relatório de lote precisa apontar a falha"). O formato do relatório de lote não existe.
4. **Voltar ao OCR no mesmo processo** versus processo novo por documento (`ocr.py:154-158`; `fase2/orquestrador.py:19-20`; `pendencias.md`).
5. **Onde o pipeline roda em produção** (`pendencias.md`; DAN-0001 > Histórico; `fase2.md` item 7, linha 151).
6. **Ordem entre documentos e ferramentas**: lote de N documentos na GPU que comporta uma ferramenta por vez. Hoje a Fase 2 agrupa por ferramenta dentro de um documento; nenhum documento diz se o lote agrupa por ferramenta **entre** documentos. Não há texto que decida nem proíba. Registrado só como a pergunta que os fatos da seção 3 deixam sem resposta.
7. **Reuso de modelos entre documentos** (`det_predictor`, `recognition_predictor`, `backend`): a assinatura aceita; "reaproveitar entre documentos de um lote" é o propósito declarado (`fase1/orquestrador.py:32-34`; `fase2.md` item 7). Quem os cria e segura é da camada.
8. **Validação do servidor real** da parada de servidor de outro modelo (`pendencias.md`).
9. **Timeout do Surya** (`SURYA_INFERENCE_TIMEOUT_SECONDS`): 600 s por padrão; pior caso ≈ 4 h por página de OCR antes do modo bloco (`fase2-reabertura-E-tentativas.md`, linha 47). Num lote de 3 h de teto, uma página travada estoura o prazo. Decisão pendente em `pendencias.md`.
10. **Paralelismo** está fora de escopo (`CLAUDE.md`), e `SURYA_INFERENCE_PARALLEL=1` é forçado por bug de contaminação de KV-cache (`ocr.py:195-199`). Os dois são fatos, não perguntas abertas, e ficam aqui porque limitam o desenho do lote.

### Contradições e lacunas entre documentos e código

- `CLAUDE.md` ("Próximo") lista "um documento por processo" como parte do escopo da camada, como se fosse requisito. Os registros de 2026-12-08 só o tratam como a guarda de falha alta, com a alternativa (voltar ao OCR no mesmo processo) deixada à camada.
- `fase3.md` > Ramo 9 diz que coordenar vários arquivos é "responsabilidade de quem chama, não desta função". `pendencias.md` e `CLAUDE.md` põem isso numa camada própria. Não é conflito (a camada é quem chama), mas o documento da Fase 3 não nomeia o módulo como biblioteca ou CLI.
- O VLM da canônica (`Qwen3.5-9B`) não é o do código local (`qwen2.5-vl-3b-instruct`). Todas as validações com VLM real na canônica contornaram a configuração de produção (`fase2.md` linha 207). Nenhum documento diz qual VLM é o de produção.
- A "conexão guardada" da pendência não tem definição achada (seção 2).
