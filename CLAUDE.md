# PDF_Extractor — instruções para o Claude Code

O que vale para toda sessão: visão, decisões estratégicas, estado e próximo passo, como rodar, onde registrar cada coisa, regras de trabalho e metodologia. O histórico de desenho e implementação está em `docs/fases/`. Este arquivo não passa de 200 linhas: o que é histórico vai para o lugar indicado em "Onde registrar o quê".

---

## Visão Geral do Projeto

**Nome:** PDF_Extractor
**Desenvolvedor:** sjacuru
**Diretório de trabalho:** c:\Users\sjacu\GitHub\PDF_Extractor
**GitHub:** https://github.com/Sjacuru/PDF_EXTRACTOR
**Linguagem:** Python 3.11+

Um sistema modular de preparação de dados para IA: converte documentos visuais complexos (PDFs com textos, tabelas, imagens com texto, gráficos e layouts mistos) em Markdown limpo que espelha o fluxo, o alinhamento e a estrutura visual do original, para consumo por LLMs com máxima precisão.

---

## Decisões Estratégicas

- **Fidelidade sempre acima de velocidade** — parâmetro permanente do projeto, aplicável a toda decisão de trade-off.
- **Interface principal:** biblioteca Python importável (`extrair_para_markdown(caminho_arquivo)`); CLI fina opcional como wrapper futuro. Serviço/API fora de escopo (ver DAN-0001).
- **Execução 100% local/offline** (ADR-0001) — nenhum documento sai para serviços de terceiros; motores como adaptadores plugáveis.
- **Perfil GPU como ambiente canônico de qualidade** (ADR-0002) — perfil CPU é fallback documentado, não o teto.
- **Topologia monolítica** — o pipeline roda inteiro em uma única máquina; exposição futura como serviço adiada (DAN-0001).
- **Perfil de carga:** lotes de 1–10 PDFs, 1000–2000 páginas somadas por lote, tolerância de 30 min a 3 h por lote (~1,8–5,4 s/página em média). Falha em um documento não derruba o lote. Paralelismo fora de escopo; checkpoint incremental por página/estágio será avaliado na anatomia do módulo.
- **Idioma dos documentos:** português brasileiro (pt-BR) apenas — fora de escopo suporte a outros idiomas.
- **Gerenciamento de ambiente/dependências:** uv (`pyproject.toml` + lockfile), com grupos de dependências opcionais para expressar os dois perfis de hardware (ex.: extra `[gpu]` para PyTorch+CUDA).
- **Validação de fidelidade:** golden-files (editáveis manualmente, versionados) como espinha dorsal + checks estruturais automatizados (contagem de páginas/tabelas/headings) como complemento; revisão humana concentrada no momento de criar/atualizar um golden-file, não em toda execução.
- **Geometria exata primeiro** (ADR-0003): a posição vem da introspecção nativa e nunca é reestimada por modelo onde o dado exato existe; o OCR lê, a Fase 1 posiciona. **`conteudo` em HTML normalizado** é o contrato entre a Fase 2 e a Fase 3 (ADR-0004); só a Fase 3 escreve Markdown.

## Estado atual e próximo passo

- **Fases 1, 2 e 3 do Módulo Piloto concluídas.** A Fase 3 fechou em 2026-12-10 com o item 11 (`extrair_para_markdown` e os dois primeiros golden-files da Fase 3), depois da reabertura da Fase 2 (frentes B, A3, D, E, A4, C, A2 e A1). Suíte completa: 785 testes.
- **Próximo:** a camada transversal de orquestração — lote de 1–10 PDFs, um documento por processo, checkpoint incremental, progresso —, a começar pelo grill-me (`docs/prompts/01_grill-me.md`). O PRD vem depois de todas as fases do Módulo Piloto.
- **Sequência de módulos** (módulos profundos, um concluído antes do próximo): Módulo Piloto — Extrator e Reconstrutor de PDF Estruturado: Fase 1, Mapeamento Geométrico e Layout ✅; Fase 2, Classificação e Seleção Dinâmica de Ferramentas ✅; Fase 3, Reconstrução Espacial e Serialização Semântica ✅; camada transversal de orquestração (pendente).
- **Onde está o resto:** histórico por fase em `docs/fases/README.md`; pendências abertas em `docs/pendencias.md`; limitações adiadas nos DANs (`docs/dan/`); artefatos de validação em `docs/validacao/README.md`.

---

## Como rodar

- Ambiente: `uv sync` (dependências e lockfile em `pyproject.toml`/`uv.lock`).
- Suíte completa: `uv run pytest` — alguns minutos nesta máquina: os golden-files das três fases rodam a Fase 1 com o detector do Surya em CPU.
- Sem os testes que carregam modelo: `uv run pytest -k "not golden and not nenhum_objeto_termina"` (segundos).
- Scripts de validação e de medição: `scripts/README.md`. Os que medem o Markdown renderizado rodam com `uv run --with cmarkgfm --with "markdown-it-py[linkify]" python -X utf8 <script>`.

---

## Estrutura

- `src/pdf_extractor/modelos.py` — modelo compartilhado pelas três fases (`ObjetoGeometrico`, `Proveniencia`, `TipoFalha`, `FalhaRegistrada`, `EstruturaTabela`…).
- `src/pdf_extractor/fase1/` — `mapear_geometria()`: introspecção nativa, detector de texto do Surya, fusão.
- `src/pdf_extractor/fase2/` — `classificar_e_extrair()`: classificação, parser de tabela, OCR de página inteira, reconciliação, descrição via VLM.
- `src/pdf_extractor/fase3/` — `extrair_para_markdown()`, a interface pública do pacote, e `montar_markdown()`: blocos repetidos, ordem de leitura, continuidade de tabela, serialização.
- `tests/fase1/`, `fase2/`, `fase3/` (golden-files em `tests/*/golden/`); `tests/fixtures/`, geradores de PDFs sintéticos.
- `scripts/` — validação e medição, não é código de produção; `scripts/maquina_canonica/`, operação da máquina canônica.
- `docs/` — `adr/`, `dan/`, `fases/`, `validacao/` (artefatos e `ocr_real/`, o OCR real gravado), `prompts/`, `Testes_PDF/` (PDFs de teste).
- `CONTEXT.md` — glossário de domínio.

Mapa detalhado: `docs/mapa-do-repositorio.md`. A descrição de cada módulo tem a fonte de verdade na docstring dele.

---

## Onde registrar o quê

| O quê | Onde |
|---|---|
| Decisão de desenho, histórico de item, reabertura | `docs/fases/faseN.md` |
| Resultado de validação | `docs/validacao/`, com uma linha no `README.md` de lá |
| Pendência | `docs/pendencias.md` |
| Limitação adiada de propósito | DAN (`docs/dan/`) |
| Decisão que passa nas três condições de ADR | ADR (`docs/adr/`) |
| Termo de domínio | `CONTEXT.md` |
| O que cada script mede | `scripts/README.md` |
| Plano de execução e modelo de cada micro-passo | `docs/plano-de-execucao.md` |
| Operação da máquina canônica | `scripts/maquina_canonica/README.md` |
| Estado e próximo passo | este arquivo, sem narrativa |

Este arquivo não passa de 200 linhas. Ao fechar um item ou uma frente: o histórico vai para `docs/fases/`, e aqui só muda o estado.

---

## Regras de trabalho

- Cada micro-passo começa pelo `docs/plano-de-execucao.md`: usar o modelo indicado ali (Fable para decisão estratégica, Opus para execução longa, Sonnet e Haiku conforme a tarefa) e seguir o controle de contexto; ao fechar o micro-passo, atualizar o estado ali.
- Um item por vez, com aprovação: o desenho de cada arquivo é aprovado antes do código, e cada mudança termina com uma saída visível de ponta a ponta (Diretrizes, abaixo).
- Placeholder, `TODO` e código incompleto são proibidos; também valor de enum que nenhum código emite (precedente: DAN-0005).
- Revisão adversarial por um agente independente antes de fechar cada item ou frente; o que muda o desenho vai à decisão do usuário.
- Golden-file é aprovado por humano: gerar, mostrar, parar.
- Não escopar pelo corpus: o algoritmo é agnóstico a tipo de documento, sem constante de leiaute chutada; norma (ABNT) é referência mera.
- Medir em vez de escolher perda: diante de "perder ou duplicar?", procurar o sinal que mede, pesquisar a prática e prototipar.
- Mudança no Markdown de saída se valida renderizada (cmark-gfm e markdown-it), não só como string.
- Conexão com a máquina canônica sempre por `scripts/maquina_canonica/conexao.py`, nunca reimplementada.
- Script de validação vai para `scripts/` e o resultado para `docs/validacao/` no mesmo dia: o diretório temporário da sessão evapora.
- Docstrings longas, no estilo dos módulos existentes: o porquê fica no código.
- Ao citar um item, ramo ou decisão, dizer a fase e resumi-lo em uma linha — a Fase 2 e a Fase 3 têm cada uma o seu "item 5".

---

## Ambiente

- Desenvolvimento: notebook Windows 11, Intel Core Ultra 5 125H, 15,4 GB, GPU integrada sem CUDA (perfil CPU, fallback). Execução canônica: máquina com RTX 5070 Ti de 16 GB (ADR-0002), acessada por SSH.
- A GPU da máquina canônica comporta uma ferramenta por vez: OCR na porta 8082, VLM na 8081, o modelo padrão da máquina na 8083. Troca: `uv run scripts/maquina_canonica/alternar.py ocr|vlm|padrao`.
- Credenciais e IPs no `.env` (`MAQUINA_CANONICA_*`), nunca no código.
- Operação completa (rotas, portas, achados): `scripts/maquina_canonica/README.md`.

---

## Metodologia

- **ADR** (`docs/adr/`): só quando as três condições valem — difícil de reverter, surpreendente sem contexto, resultado de um trade-off real. Formato curto: contexto, decisão e motivo em 1–3 frases.
- **DAN** (`docs/dan/`): área com diretrizes estáveis e trade-offs em aberto, ou complexidade conhecida adiada de propósito; documento vivo, com gatilhos de reabertura. Nasce onde a limitação aparece, no grill-me ou numa frente de implementação.
- **CONTEXT.md**: só glossário — um nome canônico por conceito, sinônimos rejeitados em _Avoid_, uma frase por definição, atualizado em linha quando o termo se firma.
- **grill-me** antes de projetar cada módulo novo: `docs/prompts/01_grill-me.md`; PRD: `docs/prompts/02_To-PRD.md`.
- Modelos, numeração e o exemplo de rigor: `docs/metodologia.md`.

---

### DIRETRIZES DE DESENVOLVIMENTO E ARQUITETURA

Este documento estabelece os princípios de engenharia, arquitetura e o protocolo de interação com o usuário que devem governar todo o ciclo de vida deste projeto. Qualquer agente de IA ou assistente de desenvolvimento trabalhando neste repositório deve aderir estritamente a estas regras.

## 1. Filosofia de Design: Módulos Profundos (Deep Modules)
Adotamos a filosofia de "Módulos Profundos". Cada módulo do sistema deve ser projetado sob os seguintes critérios:
* **Interface Simples, Implementação Complexa:** A API pública ou interface exposta pelo módulo deve ser o mais simples, limpa e abstrata possível para quem a consome.
* **Encapsulamento de Complexidade:** Toda a lógica pesada, ramificações de decisão, tratamento de dados complexos e exceções devem ficar ocultos e contidos dentro do módulo.
* **Coesão e Baixo Acoplamento:** Módulos devem fazer uma única coisa profunda de forma excelente, sem criar dependências desnecessárias com outros componentes.


## 2. Processo de Execução por "Micro-Passos" (Micro-Step Engineering)
Antes de escrever ou alterar qualquer linha de código de um módulo ou submódulo, o processo deve ser fatiado e monitorado passo a passo pelo usuário:

1. **Decomposição Lógica (Mapeamento):** Quebrar o módulo em seus menores componentes de execução (submódulos ou funções discretas).
2. **Sessão "Grill Me" Localizada:** Entrevistar o usuário exaustivamente sobre as regras de negócio, limites de hardware/tempo, segurança e tratamento de erros de cada componente isolado.
3. **Anatomia e Fluxo (Pseudo-algoritmo):** Desenhar a estrutura de dados interna e o fluxo lógico detalhado em formato conceitual.
4. **Execução de Bloco Único:** Escrever o código real apenas após a aprovação explícita do passo anterior. Código incompleto, placeholders (ex: `// TODO`) ou "fantasias" de implementação são estritamente proibidos. Cada trecho de código gerado deve ser completo, testável e revisado.
