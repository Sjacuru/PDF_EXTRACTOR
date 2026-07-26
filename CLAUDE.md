
Este arquivo fornece contexto persistente para sessões do Claude Code.
Atualize-o sempre que decisões significativas forem tomadas ou o status for alterado.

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

## Estrutura do Projeto

PDF_Extractor/
├── CLAUDE.md                    ← este arquivo
├── CONTEXT.md                   ← glossário de domínio
├── docs/
│   ├── adr/                     ← Registros de Decisão de Arquitetura
│   │   ├── 0001-execucao-local-first.md
│   │   └── 0002-perfil-gpu-canonico.md
│   ├── dan/                     ← Notas de Arquitetura Adiadas
│   │   └── 0001-exposicao-como-servico.md
│   ├── prompts/
│   │   ├── 01_grill-me.md
│   │   ├── 02_To-PRD.md
│   │   └── 03_To_issues.md
│   └── Testes_PDF/              ← PDFs de teste (não golden-files ainda — sem gabarito aprovado)
│       ├── sintetico_fase1.pdf  ← gerado por tests/fixtures/gerar_pdf_sintetico.py
│       ├── Cinco_Pag_teste_inicial..pdf
│       └── Manual CGM - Gestão e Fisc de Contratos 2023.pdf
├── tests/
│   ├── fixtures/                ← geradores de PDFs sintéticos com geometria conhecida
│   └── fase1/                   ← testes da Fase 1 (por enquanto: só o modelo de dados)
├── src/pdf_extractor/
│   └── fase1/                   ← modelos.py (ObjetoGeometrico, ConflitoRegistrado, enums)
└── pyproject.toml                ← uv; deps: pymupdf, shapely (dev: pytest, pillow)

---

## ⏭️ Onde Retomar

**Status:** arquitetura geral fechada. Decomposição do Módulo Piloto confirmada. Grill-me da Fase 1 completo; Anatomia aprovada. Implementação em andamento (Passo 4 do processo de micro-passos) — código real sendo escrito item por item, com aprovação explícita entre cada um. PRD ainda não iniciado (vem depois de todas as fases do Módulo Piloto).

**Decisões fechadas (arquitetura geral):** linguagem (Python), interface (biblioteca), local-first (ADR-0001), perfil GPU canônico (ADR-0002), topologia monolítica (DAN-0001), perfil de carga e tolerância, idioma (pt-BR), gerenciamento de ambiente (uv), validação de fidelidade (golden-files + checks estruturais).

**Próximo passo:** implementar introspecção nativa real via PyMuPDF (item 3 da lista de implementação da Fase 1 — ver seção "Implementação da Fase 1" abaixo).

**Decisões fechadas (Fase 1 — Mapeamento Geométrico e Layout):**
- Motor: híbrido orientado à cobertura — introspecção nativa sempre (bboxes exatas) + Surya rodando na página inteira sempre (não recortado) → fusão espacial reconcilia os dois.
- Definição de cobertura: geometria exata via Shapely (união de bboxes nativas; caminhos vetoriais agrupados por conectividade antes de entrar na união); rejeitada a rota de máscara em grade (introduziria erro de quantização que se propagaria à Fase 3).
- Definição de ambiguidade: toda imagem nativa passa por um detector de presença de texto leve (não OCR completo, ex. DBNet/CRAFT) — não por heurística de tamanho, que arriscaria omitir conteúdo pequeno porém relevante.
- Retenção de dados: Fase 1 **nunca descarta** um objeto nativo detectado — toda imagem entra no mapa fundido com bbox + flag de presença de texto, tenha ou não texto. "O que fazer no output final" é decisão da Fase 3, não da Fase 1.
- Requisito capturado para a Fase 3: imagem com texto → OCR + marcação de proveniência (indica que o trecho veio de imagem, não de texto nativo); imagem sem texto → **descrição contextual breve via VLM** (não elisão pura — perder a informação viola o princípio de fidelidade).
- Reconciliação de coordenadas: espaço PDF nativo (pontos, referencial PyMuPDF) é o único referencial do mapa geométrico. Saída do Surya (pixels) é convertida para pontos via transformação afim (`fator = 72/DPI`) logo na saída do motor, antes de qualquer fusão — Fases 2 e 3 nunca lidam com pixels.
- Resolução de sobreposição: **nativo sempre vence como leitura primária** onde há sobreposição. A porção da detecção Surya que se sobrepõe à cobertura nativa **não é descartada** — fica anexada ao objeto nativo correspondente como um "conflito registrado" (leitura alternativa preservada). Detecções do Surya sem sobreposição (área genuinamente não-coberta) entram no mapa como objetos primários próprios, origem=visual. Conflitos ficam visíveis só em log/relatório interno de auditoria por documento — não poluem o `.md` final.
- Sobreposição de blocos de texto nativo (dois textos nativos que se sobrepõem entre si, fundidos indevidamente pela própria introspecção nativa) é limitação conhecida e deliberadamente não corrigida nesta fase — ver **DAN-0002** para gatilhos de reabertura.

**Implementação da Fase 1 (Passo 4 — código real, um item por vez com aprovação):**
1. ✅ Estrutura do projeto (uv, git, layout src/)
2. ✅ Modelo de dados (`src/pdf_extractor/fase1/modelos.py`) — inclui `conteudo: str | None`, adicionado durante a implementação (não estava na Anatomia original; populado na própria Fase 1 só para TEXTO_CORRIDO)
3. ⏭ Introspecção nativa real (PyMuPDF): texto, imagens, vetores agrupados por conectividade — **próximo item**
4. Verificação de presença de texto em imagens nativas
5. Cálculo de cobertura nativa via Shapely
6. Detecção visual (Surya) + conversão de coordenadas
7. Fusão espacial (nativo vence, conflitos registrados)
8. Orquestrador da Fase 1 (interface pública da fase) + testes golden-file iniciais

Um esqueleto provisório (`scripts/esqueleto_md_provisorio.py` — fora de `src/`, não é código de produção) foi construído para avaliação antecipada de risco de linearização, usando `PyMuPDF.find_tables()` (heurística embutida do PyMuPDF, não a abordagem real da Fase 1) e ordenação naive por posição. Resultados: linearização básica funciona bem para conteúdo não sobreposto; tabelas sobrepostas confundem `find_tables()`; PDF real de 5 páginas não tem nenhum texto nativo (só imagens fatiadas), confirmando que a abordagem híbrida é indispensável, não teórica.

**Sequência de módulos (módulos profundos — um concluído antes do próximo):**
1. Módulo Piloto: Extrator e Reconstrutor de PDF Estruturado
   - Fase 1: Mapeamento Geométrico e Layout — grill-me completo, **implementação em andamento** (ver acima)
   - Fase 2: Classificação e Seleção Dinâmica de Ferramentas — pendente
   - Fase 3: Reconstrução Espacial e Serialização Semântica — pendente
   - Camada transversal: Orquestração (checkpoint incremental, progresso de lote) — pendente

**Arquivos de referência principais:** docs/adr/, docs/dan/ (0001, 0002), docs/prompts/01_grill-me.md

---

## Ambiente

- **Máquina de desenvolvimento (trabalho):** notebook Windows 11, Intel Core Ultra 5 125H (14C/18T), 15,4 GB RAM, GPU integrada Intel Arc (sem CUDA). Os PDFs nascem aqui.
- **Máquina canônica de execução (casa):** NVIDIA RTX 5070 Ti (16 GB GDDR7), Intel Core Ultra 9, 2×64 GB DDR5, SSD NVMe 2 TB. A aplicação roda integralmente nela.
- Acesso remoto entre as máquinas ainda não configurado (ver DAN-0001).

---

## Ferramentas em Uso



Camada de Ferramenta


---

## Metodologia

### ADR (`docs/adr/`)

Numeração sequencial: `0001-slug.md`. Crie o diretório sob demanda — apenas quando o primeiro ADR for necessário.

**Modelo:**
# {Título curto}
{1-3 frases: contexto, decisão, motivo.}


**Seções opcionais** (apenas quando agregarem valor real):
- Frontmatter `Status`: `proposed | accepted | deprecated | superseded by ADR-NNNN`
- `Considered Options` — quando alternativas rejeitadas valerem a pena ser lembradas
- `Consequences` — quando efeitos posteriores não óbvios precisarem ser destacados

**Numeração:** examine `docs/adr/` em busca do maior número e incremente em um.

**Quando criar — as três condições devem ser verdadeiras:**
1. Difícil de reverter
2. Surpreendente sem contexto — um leitor futuro se perguntaria "por que fizeram isso dessa forma?"
3. Resultado de um trade-off real — existiam alternativas legítimas

**O que se qualifica:** formato arquitetural, escolhas de tecnologia com lock-in, decisões de limite/escopo (incluindo exclusões explícitas), desvios deliberados do caminho mais óbvio, restrições não visíveis no código, alternativas rejeitadas cuja rejeição não é óbvia.

---

### DAN (`docs/dan/`)

As Notas de Arquitetura Adiadas (Deferred Architecture Notes) capturam espaços estratégicos importantes demais para serem perdidos, mas intencionalmente não resolvidos. Diferentemente dos ADRs (decisões consolidadas), os DANs são documentos vivos que evoluem ao longo das fases.

**Use um DAN quando:**
- Uma área de design possui diretrizes estáveis, mas trade-offs em aberto que ainda não estão prontos para se tornarem ADRs
- Uma complexidade conhecida é intencionalmente adiada (com motivos documentados)
- Múltiplos gatilhos futuros podem alterar a abordagem de forma independente

**Numeração:** sequencial `0001-slug.md` em `docs/dan/`.

**Modelo:**
# DAN-{NNNN} — {Subsistema}: Arquitetura Adiada
<br>
**Status:** Active | Closed (decisões movidas para ADR-XXXX)
**ADR Relacionado:** (se houver)
**Última atualização:** {data}
<br>
## Diretrizes Estáveis       ← não revisitar a menos que um gatilho ocorra
## Restrições Conhecidas     ← requisitos obrigatórios que o módulo deve atender
## Áreas de Complexidade Adiadas  ← tabela com problemas adiados + motivo
## Ecossistema de Ferramentas Candidatas  ← direções de pesquisa, não compromissos (opcional)
## Não-Objetivos da Fase N   ← exclusões explícitas
## Gatilhos Futuros          ← eventos que exigem revisão deste DAN


**Quando encerrar um DAN:** marque `Status: Closed` e vincule os ADRs que resolveram as áreas adiadas. Não exclua o documento — DANs encerrados explicam por que determinados ADRs existem.

---

### CONTEXT.md (raiz)

Repositório de contexto único — um único `CONTEXT.md` na raiz.

**Modelo:**
# {Nome do Contexto}
{Uma ou duas frases de descrição.}
<br>
## Linguagem
**Termo**: Definição em uma frase do que É.
_Avoid_: sinônimos rejeitados
<br>
## Relacionamentos
- **Termo A** produz um ou mais **Termo B**
<br>
## Exemplo de diálogo
> Conversa entre desenvolvedor/especialista de domínio mostrando os termos interagindo naturalmente.
<br>
## Ambiguidades sinalizadas
- Termo usado de forma ambígua — resolvido: resolução clara.


**Regras:**
- Seja opinativo: escolha um único nome canônico, liste sinônimos rejeitados em _Avoid_.
- Uma frase por definição. Defina o que É, não o que faz.
- Apenas conceitos específicos do projeto — não termos gerais de programação.
- Mostre relacionamentos com cardinalidade quando for evidente.
- Sempre escreva um exemplo de diálogo.
- Sinalize e resolva qualquer termo usado de forma ambígua.
- **CONTEXT.md é apenas um glossário.** Sem detalhes de implementação, especificações ou anotações temporárias.

---

### grill-me

Arquivo de prompt: `docs/prompts/grill-me.md`.
Skill to-PRD: `docs/prompts/To-PRD.md`.
PDF de referência do IPMP: `docs/IPMP TCU2026 - Indicador_percepcao_maturidade.pdf`.

Use antes de projetar cada novo módulo para submeter o plano a um teste de estresse em relação ao modelo de domínio e às decisões documentadas. Atualize o CONTEXT.md e os ADRs em linha à medida que as decisões se consolidam — não acumule alterações para depois.

Durante uma sessão grill-me: desafie a terminologia com base no CONTEXT.md, refine linguagem imprecisa, faça testes de estresse com cenários concretos e faça referência cruzada com o código quando relevante.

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

## 3. Exemplo de Rigor Esperado: Processamento de PDF Complexo
*Para ilustrar o nível de granularidade e rigor exigido neste projeto, considere o seguinte cenário de exemplo para um módulo de extração de PDF:*

Se fôssemos construir um módulo cuja interface pública fosse apenas `extrair_para_markdown(caminho_arquivo)`, a sua implementação interna profunda exigiria a decomposição e validação individual de cada um dos seguintes micro-passos antes de qualquer codificação:
* **Fase 1: Mapeamento Geométrico e Layout:** Como mapear as coordenadas espaciais ($X, Y$) de cada elemento da página para identificar a hierarquia visual (o que é título, o que é tabela, o que é imagem).
* **Fase 2: Classificação e Seleção Dinâmica:** Como o sistema decide, para cada elemento detectado, qual ferramenta de baixo nível aplicar (ex: usar um motor OCR para uma imagem que contém texto, ou um parser estruturado para tabelas nativas).
* **Fase 3: Reconstrução Espacial:** Como ler os resultados individuais de cada ferramenta e remontá-los em uma estrutura linear (`.md` ou `.txt`) mantendo exatamente o fluxo de leitura e o alinhamento original do documento.

*Cada uma dessas fases de exemplo exigiria uma rodada própria de entrevista ("grill me"), revisão de arquitetura e aprovação do código correspondente pelo usuário antes de avançar para a próxima.*
