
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
│   │   ├── 0001-exposicao-como-servico.md
│   │   ├── 0002-sobreposicao-texto-nativo.md
│   │   ├── 0003-sobreposicao-vetores-nativos.md
│   │   ├── 0004-tabela-sem-bordas.md
│   │   ├── 0005-texto-rotacionado.md
│   │   ├── 0006-tabela-conteudo-so-nativo.md
│   │   └── 0007-continuidade-paragrafo-entre-paginas.md
│   ├── prompts/
│   │   ├── 01_grill-me.md
│   │   ├── 02_To-PRD.md
│   │   └── 03_To_issues.md
│   └── Testes_PDF/              ← PDFs de teste (não golden-files ainda — sem gabarito aprovado)
│       ├── sintetico_fase1.pdf  ← gerado por tests/fixtures/gerar_pdf_sintetico.py
│       ├── Cinco_Pag_teste_inicial..pdf
│       └── Manual CGM - Gestão e Fisc de Contratos 2023.pdf
│   ├── validacao/
│   │   ├── fase2-ocr-pagina-inteira.md  ← saída bruta do OCR (evidência do gate do Ramo 3; artefato de inspeção, não golden-file)
│   │   ├── fase2-item4-ocr-pagina-real.md  ← saída de ocr_pagina() (item 4, bbox em pontos, não pixels); artefato de inspeção
│   │   ├── fase2-item5-reconciliacao-pagina-real.md  ← validação real do item 5 (páginas 40/47 do manual): timing por sub-etapa + bug do bloco Table encontrado e corrigido; artefato de inspeção
│   │   └── fase2-item5-reabertura-manual-real.md  ← validação real da reabertura do item 5 (páginas 4/5 do manual, OCR na máquina canônica): rótulo/heading no texto nativo, sobra, refinamento por texto; artefato de inspeção
├── scripts/
│   ├── esqueleto_md_provisorio.py  ← fora de src/, não é código de produção (ver "Implementação da Fase 1")
│   └── validar_ocr_local.py        ← spike de medição do OCR; rodar na máquina canônica para fechar o gate do Ramo 3
├── tests/
│   ├── fixtures/                ← geradores de PDFs sintéticos com geometria conhecida
│   ├── fase1/
│   │   ├── conftest.py           ← fixture de sessão `det_predictor` (Surya, carregado uma vez)
│   │   ├── apoio.py               ← renderizar_resumo_md, compartilhado entre testes
│   │   ├── golden/sintetico_fase1.md  ← 1º golden-file real do projeto (item 8)
│   │   └── saida_exemplo_*.md    ← artefatos de inspeção humana (não golden-files)
│   ├── fase2/                    ← testes dos itens 1-7 (modelos, classificação, tabela, ocr, reconciliação, alinhamento de texto, descrição, orquestrador)
│   └── fase3/                    ← testes dos itens 1-3 (modelos, geometria, cabeçalho/rodapé)
├── src/pdf_extractor/
│   ├── modelos.py                ← modelo compartilhado entre as 3 fases (promovido no item 0 da Fase 3): ObjetoGeometrico, ConflitoRegistrado, Proveniencia, TipoFalha, FalhaRegistrada, CelulaTabela/EstruturaTabela, enums
│   ├── fase1/                   ← FASE 1 COMPLETA (8/8 itens)
│   │   ├── geometria.py          ← agrupamento por conectividade, união de bbox, cobertura nativa
│   │   ├── introspeccao_nativa.py ← extração via PyMuPDF (texto, imagens, vetores)
│   │   ├── deteccao_visual.py    ← detector de texto do Surya (sem servidor)
│   │   ├── fusao.py               ← reconciliação nativo × visual
│   │   └── orquestrador.py       ← mapear_geometria() — interface pública da fase
│   ├── fase2/                   ← FASE 2 COMPLETA (7/7 itens)
│   │   ├── classificacao.py      ← cascata de roteamento (grade → conflito → decorativo)
│   │   ├── tabela.py             ← reconstrução de grade por geometria vetorial nativa
│   │   ├── ocr.py                ← adaptador do OCR de página inteira (Surya + llamacpp local)
│   │   ├── reconciliacao.py      ← funde OCR + tabela + nativo de volta no mapa da Fase 1; transfere rótulo/heading do OCR ao texto nativo e só emite a sobra do bloco (reaberto 2026-10-08)
│   │   ├── alinhamento_texto.py  ← sobra_do_ocr(): o que o bloco do OCR diz além do texto nativo por baixo (Levenshtein em duas granularidades, rapidfuzz)
│   │   ├── descricao.py          ← VLM de descrição de imagem, com consolidação de fragmentos adjacentes
│   │   └── orquestrador.py       ← classificar_e_extrair() — interface pública da fase
│   └── fase3/                   ← FASE 3 em implementação (itens 0, 1 e 3 feitos; 2 revertido; 4 absorvido pela Fase 2)
│       ├── modelos.py            ← ResultadoExtracao (retorno público), BlocoRepetido (Ramo 2), ContinuidadeTabela (Ramo 3)
│       ├── geometria.py          ← piso de ruído de coordenada e predicados de posição compartilhados pela fase
│       └── cabecalho_rodape.py   ← detectar_cabecalhos_rodapes() — Ramo 2, passada em nível de documento
└── pyproject.toml                ← uv; deps: pymupdf, shapely, surya-ocr, rapidfuzz (dev: pytest, pillow<11, paramiko)

---

## ⏭️ Onde Retomar

**Status:** arquitetura geral fechada. **Fase 1 (Mapeamento Geométrico e Layout) COMPLETA** — 8/8 itens, 50/50 testes, golden-file aprovado. **Fase 2 (Classificação e Seleção Dinâmica de Ferramentas) COMPLETA** — 7/7 itens, 188/188 testes, primeiro golden-file da Fase 2 aprovado. **Fase 3 (Reconstrução Espacial e Serialização Semântica): grill-me (9/9 ramos) e Anatomia CONCLUÍDOS; implementação em andamento — itens 0, 1 e 3 feitos; item 2 revertido e item 4 absorvido pela reabertura do item 5 da Fase 2 (2026-10-08); 285/285 testes na suíte completa.** PRD ainda não iniciado (vem depois de todas as fases do Módulo Piloto).

**Decisões fechadas (arquitetura geral):** linguagem (Python), interface (biblioteca), local-first (ADR-0001), perfil GPU canônico (ADR-0002), topologia monolítica (DAN-0001), perfil de carga e tolerância, idioma (pt-BR), gerenciamento de ambiente (uv), validação de fidelidade (golden-files + checks estruturais).

**Próximo passo:** Fase 3 (Reconstrução Espacial e Serialização Semântica) — grill-me (9/9 ramos: ordem de leitura, cabeçalho/rodapé, continuidade entre páginas, heading nativo, tabela, imagem, falha, proveniência, interface pública) e Anatomia aprovados; implementação item a item em andamento (ver "Anatomia e Fluxo da Fase 3" > "Implementação"). Feitos: item 0 (promoção do modelo para `src/pdf_extractor/modelos.py`), item 1 (modelo de dados da fase) e item 3 (detecção de cabeçalho/rodapé repetido, com as duas etapas do Ramo 2 revistas: âncora de alinhamento e regra do contador no lugar de `difflib`). Item 2 (campo `tamanho_fonte` na Fase 1) **revertido** e item 4 (hierarquia de heading nativo) **absorvido pela reabertura do item 5 da Fase 2** em 2026-10-08 — a medição no manual mostrou títulos no tamanho do corpo, só em negrito; o nível passou a vir do rótulo do OCR transferido ao texto nativo na reconciliação, que de quebra corrigiu um bug de duplicação (ver item 5 da Fase 2, "Reaberto"). A reabertura foi validada com OCR real na máquina canônica contra as páginas 4–5 do manual (`docs/validacao/fase2-item5-reabertura-manual-real.md`): zero duplicatas, os três títulos reais viraram `<h2>`/`<h3>` — depois de um refinamento que a validação impôs (rótulo decidido por texto, não por fração de área; ver item 5 da Fase 2, "Reaberto"). **Próximo: item 5** — ordem de leitura por página (Ramo 1). Decisão consciente registrada (2026-09-12): desenvolvimento continua assumindo execução local (spawn) — onde o código roda em produção (notebook vs. máquina canônica) fica para decidir depois de todas as fases do Módulo Piloto estarem prontas, não antes (ver "Diagnóstico de flipagem/rede" abaixo, que levantou tensão real com o DAN-0001). Ver "Grill-me da Fase 2"/"Grill-me da Fase 3" abaixo para as decisões já fechadas.

**Contexto levantado para o grill-me da Fase 2** (rodada da Fase 1 completa contra o PDF real de 5 páginas, `docs/Testes_PDF/Cinco_Pag_teste_inicial..pdf` — resultado em `tests/fase1/saida_exemplo_cinco_paginas_fase1_completa.md`): esse documento tem **zero objetos `TEXTO_CORRIDO`** (nem nativo, já sabido; nem visual — toda detecção do Surya caiu sobre algo que a introspecção nativa já mapeou). Motivo: o texto do documento não é nativo nem é imagem escaneada — é desenhado como **contornos vetoriais de cada letra**, um estilo de renderização não antecipado no design da Fase 1. Resultado: 841 objetos `VETOR_GRAFICO` (5 páginas), a maioria minúsculos (75–85% do tamanho de um caractere isolado), cada um com `conteudo=None` — nenhum texto sai da Fase 1 para este documento; **100% do conteúdo depende da Fase 2 (OCR)** para virar texto de verdade. Decisão: não abrir DAN novo agora — vira insumo direto para as decisões de roteamento da Fase 2 (essa classe de documento provavelmente precisa que todo `VETOR_GRAFICO` pequeno seja roteado para OCR, não para um parser de tabela).

**Decisões fechadas (Fase 1 — Mapeamento Geométrico e Layout):**
- Motor: híbrido orientado à cobertura — introspecção nativa sempre (bboxes exatas) + Surya rodando na página inteira sempre (não recortado) → fusão espacial reconcilia os dois.
- Definição de cobertura: geometria exata via Shapely (união de bboxes nativas; caminhos vetoriais agrupados por conectividade antes de entrar na união); rejeitada a rota de máscara em grade (introduziria erro de quantização que se propagaria à Fase 3).
- Definição de ambiguidade: toda imagem nativa passa por um detector de presença de texto leve (não OCR completo, ex. DBNet/CRAFT) — não por heurística de tamanho, que arriscaria omitir conteúdo pequeno porém relevante.
- Retenção de dados: Fase 1 **nunca descarta** um objeto nativo detectado — toda imagem entra no mapa fundido com bbox + flag de presença de texto, tenha ou não texto. "O que fazer no output final" é decisão da Fase 3, não da Fase 1.
- Requisito capturado para a Fase 3: imagem com texto → OCR + marcação de proveniência (indica que o trecho veio de imagem, não de texto nativo); imagem sem texto → **descrição contextual breve via VLM** (não elisão pura — perder a informação viola o princípio de fidelidade).
- Reconciliação de coordenadas: espaço PDF nativo (pontos, referencial PyMuPDF) é o único referencial do mapa geométrico. Saída do Surya (pixels) é convertida para pontos via transformação afim (`fator = 72/DPI`) logo na saída do motor, antes de qualquer fusão — Fases 2 e 3 nunca lidam com pixels.
- Resolução de sobreposição: **nativo sempre vence como leitura primária** onde há sobreposição. A porção da detecção Surya que se sobrepõe à cobertura nativa **não é descartada** — fica anexada ao objeto nativo correspondente como um "conflito registrado" (leitura alternativa preservada). Detecções do Surya sem sobreposição (área genuinamente não-coberta) entram no mapa como objetos primários próprios, origem=visual. Conflitos ficam visíveis só em log/relatório interno de auditoria por documento — não poluem o `.md` final.
- Sobreposição de blocos de texto nativo (dois textos nativos que se sobrepõem entre si, fundidos indevidamente pela própria introspecção nativa) é limitação conhecida e deliberadamente não corrigida nesta fase — ver **DAN-0002** para gatilhos de reabertura.
- Sobreposição de vetores nativos (duas tabelas nativas sobrepostas cujas linhas se cruzam são fundidas em um único `VETOR_GRAFICO` pelo agrupamento por conectividade) é limitação conhecida da mesma família, deliberadamente não corrigida — ver **DAN-0003**.

**Implementação da Fase 1 (Passo 4 — código real, um item por vez com aprovação):**
1. ✅ Estrutura do projeto (uv, git, layout src/)
2. ✅ Modelo de dados (`src/pdf_extractor/fase1/modelos.py`) — inclui `conteudo: str | None`, adicionado durante a implementação (não estava na Anatomia original; populado na própria Fase 1 só para TEXTO_CORRIDO); `BoundingBox` também emendado para aceitar caixas degeneradas (largura/altura zero — linhas vetoriais puras)
3. ✅ Introspecção nativa real (PyMuPDF): `geometria.py` (agrupamento por conectividade, união de bbox — geometria pura, testável sem PDF) + `introspeccao_nativa.py` (texto, imagens, vetores agrupados). Achado: sobreposição de vetores nativos funde tabelas — ver DAN-0003.
4. ⤵ **Absorvido pelo item 7** — verificação de presença de texto em imagens nativas deixou de ser etapa própria. Motivo: item 6 já roda o Surya na página inteira incondicionalmente, e o item 7 já compara cada objeto nativo contra as detecções do Surya — logo, "esta imagem tem texto?" sai como subproduto dessa comparação, sem precisar de uma segunda chamada de IA por imagem. Duas exigências da decisão original preservadas dentro do item 7 (ver abaixo): (a) toda imagem termina com `contem_texto` = True/False, nunca em branco; (b) a comparação usa só detecções do Surya classificadas como texto, não qualquer detecção.
5. ✅ Cálculo de cobertura nativa via Shapely (`geometria.py::calcular_cobertura_nativa`) — união geométrica das bboxes nativas (item 3), consumida pelo item 7 para saber se uma detecção do Surya cai em área já mapeada. Achado: `shapely.unary_union` descarta silenciosamente uma caixa degenerada isolada (largura/altura zero, sem nada agrupado) — corrigido com um buffer pequeno (0.1pt) em cada caixa antes da união; sem isso, uma linha vetorial isolada "sumiria" da cobertura e uma detecção do Surya sobre ela seria tratada como área nova por engano.
6. ✅ Detecção visual (`deteccao_visual.py::detectar_texto_visual`) — **mudança de escopo relevante, ver abaixo**. Só o detector de linha de texto do Surya (`surya.detection.DetectionPredictor`) é usado, não o Surya completo (layout/OCR/tabela) — essa parte completa passou a exigir um servidor de inferência local (vllm ou llama.cpp) numa versão mais recente do pacote, fora do escopo atual. Rasteriza a página (DPI configurável, padrão 150), roda o detector, descarta abaixo de `limiar_confianca`, converte pixel→ponto. Testado de ponta a ponta em CPU (máquina de desenvolvimento, sem GPU) — funciona, mais lento que em GPU, conforme previsto no ADR-0002.
7. ✅ Fusão espacial (`fusao.py::fundir_nativo_e_visual`) — nativo vence; detecção do Surya sobreposta vira `ConflitoRegistrado` no objeto nativo; sem sobreposição vira objeto primário `origem=VISUAL`. Também decide `contem_texto` de toda imagem nativa (papel do item 4, absorvido aqui): imagem com detecção de texto sobreposta → `True`; sem nenhuma → `False`, nunca fica em branco. Simplificação sobre a Anatomia original: compara detecção contra cada objeto nativo diretamente (não só contra a cobertura geral primeiro) — na nossa escala (dezenas de objetos por página) não há ganho de performance em separar em duas etapas, e evita inconsistência entre a checagem geral e a checagem por objeto.
8. ✅ Orquestrador da Fase 1 (`orquestrador.py::mapear_geometria`) — liga itens 3+6+7 por página, PDF inteiro. Primeiro golden-file real do projeto criado e aprovado (`tests/fase1/golden/sintetico_fase1.md`) — validou de ponta a ponta a decisão central da fase: imagem decorativa → `contem_texto=False`; imagem com texto embutido → `contem_texto=True` (o Surya achou o texto desenhado nos pixels). Nota operacional: o golden-file precisou ser regenerado uma vez por corrupção externa do arquivo (uma quebra de linha sumiu) — reexecução confirmou que o pipeline em si é estável/determinístico, não era o Surya oscilando.

**FASE 1 CONCLUÍDA — 8/8 itens, 50/50 testes passando.**

**Emenda (2026-09, Ramo 4 da Fase 3) — ✅ executada no item 2 da Fase 3 (2026-10) e ⤴ REVERTIDA no item 4 (2026-10-08):** item 3 reaberto para acrescentar `tamanho_fonte: float | None` a `ObjetoGeometrico`, capturado em `introspeccao_nativa.py::_extrair_blocos_de_texto` a partir de `span["size"]` (já lido ali mesmo, sem nova chamada ao PyMuPDF) — dado nativo que faltava capturar, mesmo precedente do próprio `conteudo`, não um campo novo da Fase 3. Num bloco com tamanhos mistos valia o **tamanho predominante por caracteres** (regra trocada no item 2, ver lá — o Ramo 4 dizia "primeiro span"). Suíte completa reexecutada depois da mudança: 211/211, golden-files das Fases 1 e 2 intactos. **Revertida** porque a medição no manual mostrou títulos no tamanho do corpo, só em negrito — o tamanho não encontra o título; a hierarquia passou a vir do rótulo do OCR transferido ao texto nativo na reconciliação da Fase 2. Campo, captura e 11 testes removidos; a introspecção nativa voltou a ignorar `size` (e diz por quê na docstring).

Um esqueleto provisório (`scripts/esqueleto_md_provisorio.py` — fora de `src/`, não é código de produção) foi construído para avaliação antecipada de risco de linearização, usando `PyMuPDF.find_tables()` (heurística embutida do PyMuPDF, não a abordagem real da Fase 1) e ordenação naive por posição. Resultados: linearização básica funciona bem para conteúdo não sobreposto; tabelas sobrepostas confundem `find_tables()`; PDF real de 5 páginas não tem nenhum texto nativo (só imagens fatiadas), confirmando que a abordagem híbrida é indispensável, não teórica.

A introspecção nativa real (item 3) foi validada com um resumo `.md` de inspeção humana, gerado por teste automatizado e salvo ao lado do teste que o produz (`tests/fase1/saida_exemplo_sintetico.md`, `tests/fase1/saida_exemplo_cinco_paginas.md`) — não um golden-file (sem gabarito aprovado ainda), só um artefato de revisão.

---

## Grill-me da Fase 2 (Classificação e Seleção Dinâmica de Ferramentas)

**Herdado, não é objeto desta rodada:** imagem com texto → OCR + marcação de proveniência, imagem sem texto → descrição contextual breve via VLM (ambas fechadas no grill-me da Fase 1); distinguir tabela de outros vetores é trabalho da Fase 2, não da Fase 1 (`introspeccao_nativa.py` só emite `VETOR_GRAFICO`, nunca `TABELA_NATIVA`); **ADR-0001 restringe a seleção de ferramentas a candidatos executáveis offline** — a API Groq no `.env` fica fora do pipeline real, é só para experimentação avulsa.

**Mapa de ramos (aprovado):**
1. Sinais de roteamento do `VETOR_GRAFICO` (tabela vs. glifo de texto vs. decorativo) — ✅ decidido
2. Agrupamento de glifos vetoriais antes do OCR — ✅ decidido, **depois revisto pela validação** (ver "Decisão pós-validação: modo HÍBRIDO")
3. Motor de OCR local — ✅ decidido e **VALIDADO EMPIRICAMENTE** (ver "Validação do gate" abaixo)
4. Motor de parser de tabela — ✅ decidido
5. Motor de VLM local para descrição de imagem — ✅ decidido
6. `TEXTO_ORIENTACAO_ATIPICA` órfão — ✅ decidido (valor removido do enum)
7. Contrato de saída por tipo (campo `conteudo` serve para tabela?) — ✅ decidido
8. Falha de ferramenta em um objeto individual — ✅ decidido

**Decisões fechadas (Fase 2):**
- **Roteamento do `VETOR_GRAFICO` — cascata de dois sinais.** ⚠️ **A ordem foi CORRIGIDA no item 2 da implementação** — ver "Correção da ordem da cascata" logo abaixo. Ordem vigente: (1) o grupo forma grade ortogonal regular → **tabela**, segue para o parser (ramo 4); (2) sem grade, mas tem `ConflitoRegistrado` com `origem_alternativa=VISUAL` e `tipo_alternativo=TEXTO_CORRIDO` → **glifo de texto**, absorvido pelo OCR de página inteira; (3) sem grade e sem conflito → **decorativo**.
  - **Correção da ordem da cascata (descoberta ao desenhar o item 2):** a ordem originalmente aprovada checava conflito **antes** de grade, e estava errada — *uma tabela nativa tem texto dentro dela*, o Surya detecta esse texto e gera conflito sobre o objeto da tabela; com a ordem antiga o passo 1 disparava e **toda tabela seria classificada como glifo**, tornando o passo de grade inalcançável e o parser de tabela código morto. O erro passou despercebido porque a regra foi validada contra o PDF de 5 páginas (838/841 objetos com conflito, nenhuma tabela); quem a quebra é o PDF sintético, que tem tabelas de verdade. A ordem corrigida também é mais coerente com o princípio já usado nos ramos 1 e 4: **o sinal exato decide antes do sinal estimado** — grade vem de coordenadas nativas, conflito vem de um modelo. E o modo híbrido tornou a inversão barata: como o OCR de página inteira roda de qualquer forma, classificar algo como glifo só significa "será absorvido", então errar para o lado do glifo não perde texto — errar para o lado da tabela perderia a estrutura. Motivo de não usar limiar de tamanho de bbox como sinal primário: o projeto já rejeitou heurística de tamanho puro na Fase 1 ("arriscaria omitir conteúdo pequeno porém relevante") — manter o precedente. Evidência de apoio: no PDF real de 5 páginas, **838 dos 841** `VETOR_GRAFICO` têm ao menos um conflito registrado — o sinal (1) cobre 99,6% dos casos desse documento sozinho.
- **Unidade de OCR — nenhum agrupador novo é escrito.** Objeto vetorial não pode ser OCR-ado como vetor: todo motor de OCR local recebe imagem, então o que vai para o OCR é sempre um recorte da página rasterizada. A caixa que define esse recorte é a **detecção do Surya já registrada como `ConflitoRegistrado`** — as detecções do `DetectionPredictor` já são caixas de *linha de texto*, não de caractere, então o agrupamento glifo→linha já veio pronto de graça da Fase 1. Os glifos vetoriais viram apenas evidência de roteamento (cascata acima) e permanecem como geometria. Rejeitado reusar `agrupar_por_conectividade` com tolerância inflada: glifos de uma mesma palavra não se tocam (a tolerância teria de ser chutada) e é exatamente a função que já funde demais (DAN-0003). Ressalva obrigatória, pelo precedente "a Fase 1 nunca descarta" + fidelidade: glifo **sem** conflito não tem caixa do Surya para herdar — precisa de fallback por proximidade entre os órfãos, recortando a envolvente, para não sumir silenciosamente (3 casos no PDF de 5 páginas).
- **Motor de OCR: reconhecimento do Surya (`surya.recognition.RecognitionPredictor`) com backend `llamacpp` local — decisão CONDICIONAL, só fecha após validação empírica de tempo.** Motivos: fidelidade acima de velocidade (parâmetro permanente); mesma família do detector já em uso (coordenadas e interfaces alinhadas); e reabrir o Surya completo é legítimo agora porque na Fase 1 ele foi adiado como "fora do escopo atual" quando OCR ainda era opcional — virou obrigatório para uma classe inteira de documento. Rejeitados: **Tesseract/pytesseract** (verificado: não instalado, exige instalador Windows separado + `por.traineddata`; é o mais fraco justo onde este projeto dói, renderização atípica) e **PaddleOCR** (arrastaria o framework `paddlepaddle` inteiro ao lado do torch já instalado, e sua etapa de detecção duplicaria o Surya). O backend `openai_client` (que serviria à chave Groq do `.env`) fica descartado pelo **ADR-0001**.
  - **Risco a validar:** o modo bloco chama o VLM uma vez por bloco; com ~40 linhas/página são ~40 chamadas/página, o que pode estourar a tolerância de 1,8–5,4 s/página em CPU (existe modo de página inteira, uma chamada só, que muda essa conta). Se inviável até na máquina canônica, cair para Tesseract ou PaddleOCR com esta decisão já documentada. Mesmo padrão do item 6 da Fase 1, aceito só após rodar de ponta a ponta em CPU.
  - **Achado ao desenhar o item 4: o pacote já tem retry+detecção de loop embutidos para o modo página inteira, desligados por padrão.** `RecognitionPredictor._full_page_ocr` já distingue página vazia (`is_blank_region`) de loop de repetição (`_detect_repeat_loop`, mesma família do `detect_repeat_token` citado acima), já reexecuta em temperatura escalonada quando `settings.SURYA_FULLPAGE_REGEN=True` (padrão `False`, "opt-in for benchmarking"), e já cai para modo bloco automaticamente só nas páginas que ainda falharem — sem derrubar o lote. **Decisão: ligar `SURYA_FULLPAGE_REGEN=True` e reaproveitar esse mecanismo para loop/vazio, em vez de reimplementar** (evita duplicar lógica já testada, e ganha de graça o fallback a modo bloco que o Ramo 8 não previa). Timeout de transporte continua sendo camada nossa — o pacote não cobre isso. `_REGEN_ROUNDS` (padrão 7 rodadas: 1 gulosa + 6 de regeneração) é constante privada do módulo, sem config pública; **capada para 2 rodadas via monkey-patch de `surya.recognition._REGEN_ROUNDS`** — verificado empiricamente que funciona: o método lê a constante via `LOAD_GLOBAL` em tempo de chamada (não captura por valor no bind), então o patch aplicado antes da chamada é visto normalmente. Risco documentado: é atributo privado (`_`), sem garantia de compatibilidade entre versões do pacote — se a atualização do surya-ocr renomear ou remover `_REGEN_ROUNDS`, o patch falha silenciosamente e a lista original (7 rodadas) volta a valer; item 4 deve validar o patch na inicialização, não assumir.
  - **O que a validação exige concretamente** (levantado do pacote instalado): binário `llama-server` do llama.cpp no PATH (`settings.LLAMA_CPP_BINARY`) + download automático via `huggingface_hub` de dois arquivos do repo `datalab-to/surya-ocr-2-gguf` — `surya-2.gguf` (modelo) e `surya-2-mmproj.gguf` (projetor multimodal, necessário para entrada de imagem). `settings.LLAMA_CPP_NGL=99` joga todas as camadas na GPU quando existe e é no-op inofensivo em build de CPU puro.
- **Parser de tabela: reconstrução determinística da grade a partir da geometria vetorial nativa** — as linhas horizontais/verticais já vêm exatas do `get_drawings()` (Fase 1) e as células são os retângulos entre cruzamentos; reusa `geometria.py`, sem IA. Aplicável por construção: pela cascata do ramo 1, só chega aqui `VETOR_GRAFICO` que já formou grade ortogonal regular. Mesmo fundamento que rejeitou a máscara em grade na Fase 1 — **não introduzir erro de aproximação onde existe informação exata**. Rejeitados: `find_tables()` do PyMuPDF (heurística que ignora tudo que a Fase 1 mapeou e já se confundiu com tabelas sobrepostas no esqueleto provisório), `TableRecPredictor` do Surya (deixaria um VLM adivinhar por pixel coordenadas que já conhecemos com precisão de ponto — embora venha de graça no mesmo backend do ramo 3) e Camelot (exigiria Ghostscript instalado à parte). Resolve **estrutura**, não conteúdo: preencher célula continua sendo texto nativo (já disponível) ou OCR do recorte da célula (ramo 3).
  - **Lacuna registrada em DAN-0004 — tabela sem bordas desenhadas.** Sem vetor, nunca chega a este ramo: sai como parágrafos e a estrutura tabular se perde. **Mais grave que DAN-0002/0003**, e por natureza diferente: aqueles fundem objetos de forma ruidosa e auditável (nada some), este apaga estrutura de forma **silenciosa** (a saída parece texto legítimo). Por isso o DAN-0004 adia a *correção* mas **não adia a detecção** — exige sinal de auditoria desde a implementação, senão o gatilho de reabertura nunca dispararia.
  - **Detecção resolvida sem dependência nova:** `find_tables(strategy="text")` do PyMuPDF, **só como bandeira de auditoria, nunca como parser**. Não contradiz a rejeição do `find_tables()` acima, que era da estratégia padrão `"lines"` competindo com geometria exata — aqui não há vetor algum a preservar, e um resultado que só levanta suspeita tolera falso positivo que um parser não toleraria. Ponto cego assumido: `"text"` exige texto nativo, então nasce cega em documento de glifo vetorial.
- **VLM de descrição de imagem: segundo modelo GGUF de uso geral no mesmo runtime llama.cpp** (alvo: `IMAGEM` com `contem_texto=False`, cumprindo a decisão já fechada na Fase 1 de descrição contextual breve em vez de elisão). O runtime já é dependência decidida no ramo 3, então o custo marginal é um arquivo de modelo, não uma pilha nova; candidatos com bom português: Qwen2.5-VL, Gemma 3 (escolha exata a validar junto com o ramo 3). Rejeitado reaproveitar o próprio `surya-2.gguf`: é VLM especializado em **transcrição** (prompts `BLOCK_PROMPT`/`TABLE_REC_PROMPT`, mais um `is_blank_region` para descartar região vazia) — pedir descrição a ele é usá-lo fora do treino, com risco alto de vir vazio ou de tentar transcrever texto inexistente.
- **`TEXTO_ORIENTACAO_ATIPICA` removido do enum `TipoObjeto`** (única ocorrência no projeto; nenhum teste referenciava). Não era decisão de Fase 2: o valor estava órfão porque o sinal que o alimentaria é descartado na **Fase 1** — `deteccao_visual.py` lê `PolygonBox.bbox` (envolvente alinhada aos eixos) e joga fora o polígono de 4 cantos do Surya, que é o que representaria rotação. Valor de enum que nenhum código pode emitir é placeholder, proibido pelo CLAUDE.md. Achado preservado em **DAN-0005**, junto com o efeito colateral (texto rotacionado não fica só sem rótulo: vira caixa alinhada muito maior que o texto real, inflando cobertura e gerando conflitos espúrios) e com a evidência que dispensou tratamento agora — verificação via campo `dir` de `get_text("dict")` em todo o corpus: **2242 linhas no manual de 48 páginas + 36 no sintético, todas horizontais, zero rotacionadas**.
- **Contrato de saída de conteúdo — três decisões acopladas:** (1) `conteudo: str | None` **continua e é compartilhado** por texto nativo, texto de OCR e descrição de VLM — são todos texto corrido, e separá-los só forçaria a Fase 3 a testar três campos para achar a mesma coisa. (2) **Tabela ganha campo estruturado próprio, nunca string serializada** — o parser do ramo 4 entrega células com coordenadas, e elas chegam à Fase 3 como estrutura. Motivo: **serializar é trabalho da Fase 3** ("Reconstrução Espacial e Serialização **Semântica**"); gravar Markdown já formatado na Fase 2 invade a fase seguinte e destrói as opções dela (não daria mais para decidir alinhamento nem lidar com tabela dentro de fluxo de duas colunas, porque receberia texto cristalizado). (3) **Novo campo de proveniência de conteúdo, separado de `origem`.**
  - **Ambiguidade de terminologia resolvida (agora em CONTEXT.md):** `origem` (`NATIVO`/`VISUAL`) diz **quem achou a geometria**, não de onde veio o texto. São eixos independentes — uma `IMAGEM` tem `origem=NATIVO` (o PyMuPDF a encontrou) e conteúdo vindo de OCR. Reaproveitar `origem` para os dois criaria uma mentira sutil no modelo, ainda mais porque a Fase 1 já fechou que texto vindo de imagem exige marcação de proveniência. **Origem** = geometria; **Proveniência** = conteúdo.
- **Falha de ferramenta em um objeto individual: retry seletivo + preservação com registro.** Tenta o recorte; se falhar, **repete até 5 vezes, com limite rígido por tentativa**; esgotadas as tentativas, o objeto é **preservado com `conteudo=None`** e a falha é registrada com: tipo de falha, número de tentativas, página e posição do recorte, e mensagem/log da ferramenta. Evita descartar conteúdo por falha transitória sem deixar um único recorte travar o documento para sempre.
  - **Retry só para timeout e loop — vazio não repete.** Vazio não é falha transitória, é resposta determinada: repetir cinco vezes devolve o mesmo vazio e só queima tempo (o risco em aberto do ramo 3). Reforço no próprio pacote: o Surya tem `is_blank_region` e `_drop_blank_text_blocks`, ou seja, região vazia é resultado previsto, não anomalia. Continua **registrado como falha** — o detector havia afirmado que existia texto ali, então a discordância entre as duas etapas do Surya importa — mas sem nova tentativa.
  - **Falha é visível no `.md` final; conflito não.** Divergência deliberada do precedente da Fase 1: conflito fica só no log de auditoria porque significa que há **duas** leituras e uma foi escolhida; falha significa **zero** leituras, e omitir em silêncio um trecho que falhou é a mesma perda silenciosa que tornou o DAN-0004 grave. Requisito capturado para a Fase 3: o objeto chega marcado de forma que ela **possa** emitir um marcador naquela posição — a decisão de como renderizar continua sendo dela.
  - Nenhuma camada de retry adicional sobre a do motor: o Surya já traz retry interno com temperatura escalonada (`_REGEN_ROUNDS`, sete rodadas antes de desistir). As 5 tentativas acima são do nosso nível, contra timeout/loop; empilhar uma terceira camada multiplicaria o custo de tempo.
- **Forma de execução da Fase 2: agrupada por ferramenta, não objeto a objeto.** O `llama-server` serve um modelo por processo, e manter dois VLMs simultâneos é inviável na máquina de desenvolvimento (15,4 GB RAM, sem CUDA). Então a Fase 2 **classifica** objeto a objeto, mas **executa** em passadas: carrega o modelo de OCR e resolve todos os objetos que precisam de OCR no documento, depois carrega o VLM de descrição e resolve todas as imagens. Só um modelo na memória por vez. Consequência de design: o laço da Fase 2 não é "para cada objeto, escolha a ferramenta e execute" — é "classifique tudo, agrupe por ferramenta, execute ferramenta a ferramenta".

---

### Validação do gate do Ramo 3 (executada — OCR funciona)

Rodada em CPU pura na máquina de desenvolvimento (sem CUDA), página 1 do `Cinco_Pag_teste_inicial..pdf`. Ambiente montado: `llama.cpp` via `winget install ggml.llamacpp` (build b10326, Vulkan) + GGUF baixado do HF (`surya-2.gguf` 1266 MB + `surya-2-mmproj.gguf` 205 MB).

**Resultado: o OCR funciona e lê português corretamente.** Foram necessários quatro ajustes, três deles não óbvios:

| Ajuste | Por quê | Se ignorado |
|---|---|---|
| `LLAMA_CPP_NGL=0` + `NO_MMPROJ_OFFLOAD=true` | O padrão do Surya é `NGL=99` ("tudo na GPU"), que assume CUDA/Metal. Na Intel Arc integrada via Vulkan ele **não** cai para CPU | `ggml_vulkan: device lost` no encode multimodal — falha total |
| `--image-min-tokens 1024` via `LLAMA_CPP_EXTRA_ARGS` | O llama.cpp avisa no load: modelos Qwen-VL exigem ≥1024 tokens de imagem | Modelo não enxerga o recorte e degenera em loop |
| **`SURYA_INFERENCE_PARALLEL=1`** | Com `parallel>1` o KV-cache de slot é reusado sujo entre requisições | **Saída vira lixo (`171717...`) a partir da 2ª requisição.** Causa raiz de todas as falhas anteriores |
| DPI de OCR ≠ DPI de detecção | 150 DPI (Fase 1) serve para achar texto; ler é outro requisito | *Hipótese testada e REFUTADA* — 300 DPI não melhorou; o problema era o slot. Fica como parâmetro próprio da Fase 2 mesmo assim |

**Medições (1 página, CPU, ~9,5 tokens/s de geração):**

| Modo | Tempo | Saída |
|---|---|---|
| Modo bloco (42 requisições) | 17,3 s/bloco → **~12 min/página** | texto por linha, sem rótulo semântico |
| **Modo página inteira (1 requisição)** | **179,7 s/página** | 12 blocos, 2128 chars, **com rótulo semântico** (`PageHeader`, `SectionHeader`, `Text`, `Picture`, `ListGroup`), heading, lista formatada e ordem de leitura |
| Tolerância do perfil de carga | 1,8 a 5,4 s/página | — |

Modo página inteira é **4× mais rápido e semanticamente mais rico**. Extrapolação para a máquina canônica (RTX 5070 Ti, 10–30× sobre CPU): ~6–18 s/página — ainda acima da tolerância por página, mas 1000 páginas a ~10 s/página ≈ 2,8 h, dentro do teto de 3 h por lote. **O gate não é decidível nesta máquina** (sem acesso remoto à canônica, DAN-0001); o número definitivo só sai lá.

**Achado que altera o Ramo 8:** o Surya devolveu 2009 caracteres de lixo com `erros: 0, vazios: 0`. O contrato de erro do motor **não é confiável** — loop de repetição chega marcado como sucesso. A detecção de repetição terá que ser nossa; o próprio pacote tem `detect_repeat_token` em `surya/inference/util.py`, apenas não a aplica nesse caminho.

**Achado que altera o Ramo 5:** o modo página inteira já classifica imagem como `Picture` e devolve conteúdo vazio para ela — casando exatamente com o ponto onde o VLM de descrição entra.

### Decisão pós-validação: modo HÍBRIDO

**O OCR de página inteira fornece o TEXTO e os RÓTULOS SEMÂNTICOS; o mapa da Fase 1 continua sendo a verdade ESPACIAL.** A reconciliação entre os dois é a mesma fusão espacial já implementada e testada na Fase 1 (`fusao.py`).

Isso preserva o princípio que fundamentou os ramos 1 e 4 — não reestimar por aproximação o que já se tem exato — sem abrir mão da estrutura semântica que o modo página entrega de graça. Rejeitados: **página inteira pura** (aceitar a geometria estimada pelo VLM descartaria a precisão de ponto que a Fase 1 inteira foi construída para produzir) e **modo bloco puro** (4× mais lento e sem rótulo semântico, perdendo headings, listas e ordem de leitura que viriam prontos).

Consequência para o ramo 2: a caixa do Surya deixa de ser a unidade de OCR (não há mais recorte por bloco). Ela continua valendo como evidência de roteamento na cascata do ramo 1 e como âncora espacial na fusão.

### Anatomia da Fase 2 (aprovada)

**Interface pública:** `classificar_e_extrair(paginas: list[list[ObjetoGeometrico]], caminho_pdf: Path) -> list[list[ObjetoGeometrico]]` — uma função; cascata de roteamento, servidor de inferência, duas passadas de modelo, reconciliação e retry ficam todos encapsulados.

**Fluxo em quatro etapas:** (1) **Classificação** — cascata do ramo 1 por objeto, sem modelo, sem I/O; (2) **Execução agrupada por ferramenta** (ramo 5, um modelo na memória por vez) — passada A: OCR de página inteira, 1 requisição/página; passada B: parser de tabela, geometria pura; passada C: VLM de descrição só para `IMAGEM` com `contem_texto=False`; (3) **Reconciliação híbrida** — converte px→pt (`72/DPI_OCR`), acha os objetos da Fase 1 contidos em cada bloco do OCR e **snapa a bbox estimada do VLM para a união exata dos glifos contidos** (texto e rótulo do OCR, geometria da Fase 1); (4) **Registro de falhas** conforme ramo 8.

**Três decisões de contrato fechadas junto com a anatomia:**
- **`conteudo` guarda HTML, normalizado.** O OCR devolve `<h2>`, `<ul>`, `<b>` — e o negrito é fidelidade real (verificado visualmente contra o original: 3 trechos destacados, 3 acertos nas fronteiras exatas). Texto nativo da Fase 1 passa a ser embrulhado em `<p>...</p>`, para a Fase 3 ter **um único formato** a serializar em vez de dois convivendo.
- **Glifos absorvidos não são propagados.** A regra "nunca descarta" era da Fase 1; consolidar 841 fragmentos em ~12 blocos é precisamente o trabalho da Fase 2. O objeto resultante registra quantos absorveu; os glifos individuais não seguem para a Fase 3, que não teria uso para eles.
- **Rótulo semântico é campo novo, não sobrescreve `tipo_preliminar`.** O OCR entrega `PageHeader`/`SectionHeader`/`Text`/`ListGroup`/`Picture`. Sobrescrever apagaria a leitura da Fase 1 e impediria auditar divergência entre as duas.

**Onde vivem os tipos novos (decidido):** os campos novos entram em `ObjetoGeometrico` (que segue em `fase1/modelos.py`) **com valor default**, e os tipos novos ficam em `fase2/modelos.py`, importados apenas sob `TYPE_CHECKING`. Não há import circular em runtime: `fase1/modelos.py` já tem `from __future__ import annotations`, então as anotações permanecem strings e o módulo anotado nunca é importado — verificado empiricamente, e confirmado que nada em `src/` chama `get_type_hints()`, única coisa que forçaria a resolução. Precedente no próprio código: `conteudo: str | None` foi acrescentado a `ObjetoGeometrico` no meio da Fase 1 pelo mesmo raciocínio, e a docstring da classe já a declara "contrato de interface para a Fase 2". Rejeitado promover o modelo para `src/pdf_extractor/modelos.py` **agora**: custo certo (mover arquivo + 12 imports numa fase concluída) para benefício ainda hipotético.
- **Gatilho de reabertura:** quando a **Fase 3** precisar acrescentar seus próprios campos, promover o modelo para `src/pdf_extractor/modelos.py` **antes** de escrevê-los. Sem isso, `fase1/modelos.py` deixa de descrever a Fase 1. Dívida datada e com dono, não surpresa.
  - **Gatilho acionado (2026-10, item 0 da Fase 3):** `ObjetoGeometrico`, `EstruturaTabela`, `CelulaTabela` e os demais tipos de `fase1/modelos.py`/`fase2/modelos.py` foram promovidos para `src/pdf_extractor/modelos.py`; os dois arquivos antigos foram deletados (30 imports em ~26 arquivos atualizados), o truque de `TYPE_CHECKING` não é mais necessário. Suíte completa (188/188) reexecutada depois do refactor, sem regressão. `test_importar_fase1_nao_carrega_fase2_em_runtime` (Fase 2, item 1) reescrito como `test_importar_fase1_nao_carrega_logica_da_fase2_em_runtime` — a garantia que fazia sentido auditar mudou (não é mais "a Fase 1 não carrega o módulo de tipos da Fase 2", que deixou de existir como coisa separada; é "a Fase 1 não carrega os módulos de lógica da Fase 2" — `classificacao.py`, `tabela.py`, `ocr.py`, `reconciliacao.py`, `descricao.py`, `orquestrador.py`).
  - **Correção da justificativa (2026-10, item 1 da Fase 3):** a condição literal do gatilho **não se confirmou**. A promoção foi feita com base na expectativa de que o Ramo 3 (continuidade de tabela) acrescentaria um campo a `ObjetoGeometrico`; o desenho final do item 1 resolveu a ligação como registro separado (`ContinuidadeTabela`, em `fase3/modelos.py`), sem campo novo no modelo compartilhado. Nenhum ramo da Fase 3 acrescenta campo próprio a `ObjetoGeometrico` (`tamanho_fonte`, item 2, era dado nativo da Fase 1 e foi revertido no item 4; heading nativo reescreve `conteudo` na reconciliação da Fase 2, não cria campo). A promoção fica mantida — está testada, e desfazê-la custaria outro refactor de 30 imports sem ganho —, mas o motivo registrado acima estava errado e não deve ser lido como precedente de "gatilho acionado corretamente". O que ela de fato entrega: um módulo só para o contrato que as três fases leem, sem o import sob `TYPE_CHECKING`.

**Regra dos defaults (invariante da Fase 2):** todo campo que a Fase 2 popula deve **terminar a fase com valor decidido, nunca no default** — verificado por teste no item 7. Motivo: o default é um marcador de pendência ("se continua com o que foi hardcoded, há ação a tomar"), e ele só funciona se não competir com valores legitimamente iguais ao default. Cuidado explícito com a distinção: `proveniencia=None`/`rotulo_semantico=None` significam *"ainda não decidido"*, enquanto `glifos_absorvidos=0` é *valor final correto* para um objeto que absorveu zero glifos — os dois não podem ocupar o mesmo espaço semântico. Mesmo padrão já adotado na Fase 1 com `contem_texto: bool | None`, onde a fusão garante que nenhuma imagem termine em `None`.

**Implementação da Fase 2 (numeração canônica — um item por vez, com aprovação):**
1. ✅ Modelo de dados (`fase2/modelos.py`) — `Proveniencia` (com `NENHUMA`, para que `None` ao fim da fase seja sempre bug), `TipoFalha` (com propriedade `merece_retry`: só `TIMEOUT` e `LOOP`), `FalhaRegistrada`, `CelulaTabela`/`EstruturaTabela` (valida célula fora da grade), e os 5 campos novos em `ObjetoGeometrico`. Teste-chave: `test_importar_fase1_nao_carrega_fase2_em_runtime` roda em **subprocesso limpo** — no processo de teste os imports do topo já teriam carregado a Fase 2 e a regressão passaria despercebida. 22 testes novos, 72/72 na suíte completa; golden-file da Fase 1 intacto.
2. ✅ Classificação (`fase2/classificacao.py`) — cascata do ramo 1 na **ordem corrigida** (grade → conflito → decorativo), `Roteamento`/`ObjetoRoteado`, `agrupar_por_ferramenta`. Sem dependência de `fitz`: os traços chegam como lista de `BoundingBox` extraída pelo chamador, então a suíte roda em 0,26s sem abrir PDF. Guard: `IMAGEM` com `contem_texto=None` levanta erro em vez de assumir default — mapa que pulou a fusão da Fase 1 não é entrada válida. 22 testes novos; 94/94 na suíte completa.
   - **Falso positivo real encontrado e corrigido durante a validação de ponta a ponta.** A primeira heurística de grade contava qualquer traço com orientação dominante. Num documento cujo texto é contorno vetorial, a haste de um "l"/"d" conta como vertical e um hífen como horizontal — resultado: **2 falsos positivos em 2 tentativas** no PDF real (uma caixa de citação com borda, detectada como "tabela com 152 retas", e um título de seção sobre barra colorida, como "tabela com 81 retas"), ambos confirmados por inspeção visual do recorte. Correção: `FRACAO_MINIMA_EXTENSAO = 0.5` — um traço só conta como linha de grade se **atravessar** o objeto, cobrindo metade da dimensão correspondente da bbox. Critério puramente geométrico, independente de conteúdo: linha de grade vai de ponta a ponta, haste de letra cobre fração desprezível. Resultado após a correção: 2/2 tabelas reais do sintético preservadas, 0 falsos positivos no PDF real. Os dois casos viraram teste de regressão com os números medidos.
3. ✅ Parser de tabela (`fase2/tabela.py`) — reconstrução de grade com detecção de mescla via `colspan`/`rowspan` e regiões órfãs via `orfaos`; **validado empiricamente contra tabelas reais do manual de 48 páginas (páginas 40 e 47), não só contra teste sintético — dois bugs reais encontrados e corrigidos**. Ver "Validação do item 3" abaixo.
4. ✅ Adaptador de OCR (`fase2/ocr.py`) — configura ambiente (4 ajustes + `SURYA_FULLPAGE_REGEN` capado em 2 rodadas via monkey-patch verificado de `_REGEN_ROUNDS`) e traduz `PageOCRResult` para `BlocoOCR`/`FalhaRegistrada`, sem retry próprio (ver "Achado ao desenhar o item 4" — timeout e loop já são reexecutados em duas camadas dentro do próprio Surya). `LLAMA_CPP_NGL` configurável via variável própria do projeto (`PDF_EXTRACTOR_LLAMA_NGL`, default "0"), não pela leitura nativa do Surya — o default do pacote (99) coincide com o que a máquina canônica quer, então não dava para usar "ainda no default" como sinal de "não configurado". 23 testes com predictor falso (sem servidor real) + **validação end-to-end real, fora de mocks**: `ocr_pagina()` chamado contra o `llama-server` de verdade — 12 blocos, 0 falhas, 238,7s (reproduzido numa segunda rodada: 189,5s, mesmos 12 blocos, 0 falhas), mesmo conteúdo e estrutura já confirmados visualmente na validação do gate do Ramo 3. Acentuação conferida byte a byte (não só visualmente) — os `�` que aparecem ao imprimir no console são exibição de terminal, não corrupção de dado; confirmado gravando em UTF-8 e checando `"Gestão" in texto` programaticamente. Achado operacional (não bug): `winget install ggml.llamacpp` não deixa o binário em PATH persistente entre sessões de shell novas nesta máquina — precisa de `LLAMA_CPP_BINARY` explícito por sessão; documentado em `scripts/validar_ocr_local.py`, não hardcoded no adaptador (caminho de instalação é por máquina). 133/133 testes na suíte completa.
5. ✅ Reconciliação híbrida (`fase2/reconciliacao.py`) — princípio único ("preferir texto nativo já existente; usar bloco do OCR só quando não houver nativo por baixo") aplicado a três tipos de vaga — objeto `ABSORVIDO_OCR` (casa contra blocos do OCR, snapa bbox para a união dos absorvidos), célula de tabela (**só texto nativo**, nunca o bloco `Table` do OCR — ver DAN-0006), região órfã de tabela (casa contra blocos do OCR; se achar, vira objeto independente, não célula). Achado ao desenhar: `SKIP_OCR_LABELS = {"Figure", "Image", "Diagram", "Blank-Page"}` no Surya — `"Table"` não está na lista, o OCR de página inteira não pula tabela, devolve HTML `<table>` próprio via segmentação do VLM.
   - **Validado empiricamente contra o manual real (páginas 40 e 47), não só contra teste sintético — um bug real encontrado e corrigido.** Ver "Validação do item 5" abaixo e `docs/validacao/fase2-item5-reconciliacao-pagina-real.md` para o artefato completo (timing por sub-etapa, conteúdo das duas tabelas, imagem comparando as duas bboxes do bug).
   - **Bug: bloco `Table` do OCR vazava para fora da estrutura da tabela.** A intenção de descartar o bloco `Table` (DAN-0006) só estava implementada para preenchimento de célula — `_consolidar_absorvidos` e `_orfaos_para_objetos` não filtravam por rótulo, só por `skipped`/conteúdo vazio, e `"Table"` não é `skipped` pelo Surya. Como a bbox do bloco `Table` cobre a tabela inteira, qualquer objeto `ABSORVIDO_OCR` ou região órfã que caísse dentro dela "casava" por sobreposição trivial e herdava o HTML da tabela inteira como conteúdo — encontrado ao investigar o que tinha acontecido com a região órfã do `'D'` truncado de "Dezembro" (página 47): dois objetos finais com 2361 caracteres idênticos (o HTML inteiro da tabela), nenhum deles sendo a estrutura de tabela de verdade. **Corrigido com `ROTULOS_IGNORADOS_NA_RECONCILIACAO = {"Table"}`**, aplicado nas duas funções — extensão direta do que o DAN-0006 já tinha decidido, só fechando a lacuna de onde o descarte não estava implementado. 2 testes de regressão novos. Revalidado contra a mesma página real: o objeto duplicado sumiu, a região órfã fica genuinamente sem conteúdo (perda já aceita pelo DAN-0006), e objetos que antes eram "absorvidos" pelo bloco `Table` por acidente agora corretamente viram falha `VAZIO`.
   - 24 testes originais + 2 de regressão do bug = 26 testes; 159/159 na suíte completa.
   - **Reaberto em 2026-10-08 (ao desenhar o item 4 da Fase 3) — segundo bug real encontrado, e o princípio do módulo estendido ao texto nativo.** `_consolidar_absorvidos` só considerava "nativo por baixo" os objetos roteados a `ABSORVIDO_OCR`; um bloco do OCR sobre um parágrafo nativo (sem absorvido) caía no fallback "OCR achou texto que ninguém mapeou" e virava um **segundo objeto com o mesmo texto**, marcado como OCR. Como o OCR roda em toda página (modo híbrido), num documento de texto nativo cada parágrafo coberto por um bloco saía duplicado. Nenhuma validação pegou: o sintético usa um bloco falso cobrindo a página inteira (o sintoma era o objeto "fantasma" `(0, 0, 720, 816)` da página 2 do golden-file, lido na revisão do item 7 como fallback legítimo — leitura errada), o PDF de 5 páginas não tem texto nativo, e as páginas 40/47 do manual são quase só tabela. Reproduzido com `reconciliar_pagina` antes de corrigir.
     - **Correção em três regras, aprovadas pelo usuário.** (1) *Rótulo e nível de heading transferidos ao texto nativo:* texto nativo que toca o bloco **e cujas palavras o bloco explica todas** (`alinhamento_texto.bloco_le_o_texto`) recebe `rotulo_semantico` do bloco e, se o HTML do bloco é `<hN>`, o conteúdo nativo vira `<hN>…</hN>` em vez de `<p>`; primeiro bloco na ordem do OCR vence. (O desenho aprovado usava fração de área ≥ 60%, a mesma das células; a validação real derrubou isso — ver "Refinamento imposto pela validação" abaixo. `COBERTURA_MINIMA_CELULA` segue só para célula.) lista e negrito não são transferidos (repartir o HTML do bloco entre objetos é o alinhamento que o DAN-0006 recusou para tabela); nativo consumido por célula não é rotulado. Isso **absorve o item 4 da Fase 3** — ver lá. (2) *Bloco com nativo por baixo nunca vira objeto inteiro:* só a **sobra** — o que o OCR leu e o nativo não explica (`alinhamento_texto.sobra_do_ocr`) — vira conteúdo de OCR (`<p>sobra</p>`; bbox = união dos absorvidos sob o bloco, ou a do bloco se não há absorvido); sem sobra, absorvidos são contados em `glifos_absorvidos` do nativo que representa o bloco e nenhum objeto é criado (marcador de lista desenhado como vetor dentro de um parágrafo nativo). (3) Bloco sem nativo por baixo: inalterado. Tabelas passaram a ser resolvidas antes dos blocos (para saber quem virou célula).
     - **`fase2/alinhamento_texto.py::sobra_do_ocr` — Levenshtein em duas granularidades.** O usuário recusou as duas saídas simples para o bloco misto (descartar o objeto de OCR, ou mantê-lo duplicando) e pediu Levenshtein, com pesquisa de prática se não desse. Pesquisa: `rapidfuzz` é a implementação padrão hoje (`python-Levenshtein` virou alias; `difflib` é Ratcliff/Obershelp, não Levenshtein), e `dinglehopper` (avaliação de OCR, Staatsbibliothek zu Berlin) alinha OCR com referência pelo mesmo `rapidfuzz.distance.Levenshtein.editops`. **Duas formulações prototipadas e descartadas por erro silencioso:** Levenshtein por caractere no bloco inteiro gasta caracteres nativos não lidos como substituições em cima de texto novo (a legenda de uma figura some atrás de um parágrafo coberto só em parte); por palavra com substituição livre pareia "segunda" (nativa, não lida) com "Legenda" (nova). Regra final: palavras alinhadas com Levenshtein só de inserção/exclusão (Indel — ancora só em igualdade exata); dentro de cada lacuna, pareamento por caractere se a maioria dos caracteres coincide (similaridade normalizada > 0,5 — maioria, não limiar calibrado); fallback por multiconjunto para nativos lidos em outra ordem. Normalização igual nos dois lados (tags/entidades, hifenização de fim de linha juntada, chave `casefold` sem pontuação nas pontas, token só de pontuação descartado). 23/23 casos do protótipo; 0,9 ms por bloco de ~1900 caracteres. Limitações visíveis (sobra marcada como OCR, nunca perda muda): palavra partida pelo OCR vira fragmento; palavra errada em mais da metade vira sobra. Dependência nova: `rapidfuzz` (MIT), aprovada.
     - **Golden-file da Fase 2 regenerado e revisado:** o fantasma da página 2 sumiu (11 → 10 objetos); todo texto nativo mostra `Text` na coluna Rótulo; o objeto de OCR da imagem com texto da página 1 traz só a transcrição da imagem (`TEXTO DENTRO DA IMAGEM`). O preditor falso passou a devolver o que um OCR perfeito leria (texto nativo da página + a transcrição da imagem, `ocr_perfeito_por_pagina`) — com o texto falso anterior, sem relação com a página, tudo seria sobra e o golden não exercitaria a subtração.
     - **Validado com OCR real na máquina canônica contra as páginas 4–5 do manual** (as primeiras com título de seção nativo; artefato completo em `docs/validacao/fase2-item5-reabertura-manual-real.md`). Primeira rodada, com o critério geométrico aprovado: a duplicação sumiu (a versão anterior teria criado 4 + 3 objetos repetindo parágrafos nativos), mas **"1. APRESENTAÇÃO" e "2. CONCEITOS..." não viraram heading** — a bbox do bloco do OCR é estimativa do VLM, deslocada 6–12 pt na vertical, e numa linha de título de 12 pt isso derruba a fração de área para 0,54/0,49 (nota de rodapé: 0,42); nos parágrafos de 60–100 pt a mesma imprecisão custa 10%. A fração recusava justamente os títulos. Duas sobras espúrias, de normalização: `<p>1</p>` (o OCR marca o sobrescrito, `51.629/2022<sup>1</sup>,`, e o PyMuPDF o cola à palavra, `51.629/20221,` — a tag virava espaço) e `<p>Nº</p>` (documento com sinal de grau `N°`, OCR com indicador ordinal `Nº`).
     - **Refinamento imposto pela validação (reversível, reportado ao usuário):** rótulo decidido por **texto** — o bloco explica todas as palavras do nativo, mesmo alinhamento da sobra com os papéis invertidos —, geometria só como pré-filtro (toca o bloco); tag inline (`<sup>`, `<sub>`, `<b>`, `<i>`) removida sem inserir espaço; grau igualado a ordinal na chave (antes da limpeza de pontuação — "°" é símbolo, "º" é letra). Segunda rodada: p.4 6/6 textos nativos rotulados, `<h2>1. APRESENTAÇÃO</h2>`, nota de rodapé `Footnote`, 0 falhas; p.5 12/12 rotulados, `<h2>2. CONCEITOS...</h2>`, `<h3>Instrução Normativa 05/2017</h3>`, quatro itens `ListGroup` com os seis checkboxes vetoriais contados no primeiro (`abs=6`), nenhum marcador na sobra; único objeto de OCR em cada página é o cabeçalho (imagem com texto, caminho antigo). 4 falhas `VAZIO` na p.5 são pré-existentes (detecções visuais dentro de um bloco `Picture`, mesma classe do item 7). Risco residual registrado na docstring: bloco cuja bbox nem toca o nativo que lê (deslocamento maior que a altura da linha) voltaria a duplicar o parágrafo — visível, marcado como OCR.
     - 43 testes em `test_alinhamento_texto.py` + 11 novos em `test_reconciliacao.py` (inclusive a regressão com as coordenadas reais da p.4); **285/285 na suíte completa**, golden-files das Fases 1 e 2 estáveis.
6. ✅ VLM de descrição (`fase2/descricao.py`) — segundo modelo GGUF no mesmo runtime llamacpp (Qwen2.5-VL-3B-Instruct localmente), cumprindo a decisão da Fase 1 de descrição contextual breve para `IMAGEM` com `contem_texto=False`. **Validado end-to-end duas vezes**: primeiro em CPU local contra a página 1 do manual (45/45 imagens descritas, 0 falhas, ~69min) — essa rodada revelou um achado arquitetural, não um bug: a introspecção nativa extrai uma única imagem visual como múltiplos objetos `IMAGEM` fragmentados (45 fragmentos na mesma página), gerando chamadas de VLM redundantes. Usuário escolheu consolidar fragmentos adjacentes antes de descrever, em vez de aceitar o desperdício ou usar heurística de tamanho.
   - **`_consolidar_imagens_adjacentes`** reaproveita `agrupar_por_conectividade`/`uniao_bbox` da Fase 1 (mesmo algoritmo usado para vetores, aplicado a fragmentos de imagem) — fragmentos de uma mesma imagem fatiada se tocam/sobrepõem diretamente, ao contrário de glifos de texto (que têm espaçamento natural e por isso rejeitaram essa reutilização no item 2). Mesmo padrão de `_consolidar_absorvidos` (item 5): grupo de 1 passa intacto (mesma identidade do objeto), grupo de N>1 vira um `ObjetoGeometrico` **novo** (bbox = união exata, fragmentos originais não seguem adiante). Campo novo `imagens_absorvidas: int` em `ObjetoGeometrico` (`fase1/modelos.py`), espelhando `glifos_absorvidos` mas contando uma consolidação de natureza diferente — campos separados para não misturar as duas origens de consolidação no mesmo contador.
   - **Mudança de contrato necessária:** `descrever_pagina` não muta mais os objetos de entrada só em vista — um grupo fundido produz um objeto que não existe na lista recebida. Assinatura passou de `-> list[FalhaRegistrada]` para `-> tuple[list[ObjetoGeometrico], list[FalhaRegistrada]]`, mesmo formato que `reconciliar_pagina` já usa. Sem efeito colateral: nenhum código de produção chamava `descrever_pagina` ainda (item 7 não existe).
   - **Segunda validação end-to-end, contra a máquina canônica (GPU, Qwen3.5-9B já baixado lá) — ver "Validação do item 6" abaixo.** Mesma página do manual: **45 fragmentos → 4 chamadas de VLM reais** (12+2+13+18, soma exata), 0 falhas, 10,6s (vs. ~69min antes da consolidação). Conteúdo coerente e diferenciado por grupo, sem alucinação.
   - 18 testes originais + 8 novos de consolidação = 26 testes; suíte completa em dia.
7. ✅ Orquestrador (`fase2/orquestrador.py`) + primeiro golden-file da Fase 2 — `classificar_e_extrair(paginas, caminho_pdf, recognition_predictor=None, backend=None) -> tuple[list[list[ObjetoGeometrico]], list[FalhaRegistrada]]`, mesmo padrão de `det_predictor` opcional já usado em `mapear_geometria` (reaproveitar entre documentos de um lote; injetar falso em teste). Liga classificação+tabela (geometria pura) → passada de OCR (todas as páginas, um `RecognitionPredictor` só) → reconciliação por página → passada de descrição (todas as páginas, um `LlamaCppBackend` só, com a emenda de fragmentos consolidados de volta na lista final — mudança de contrato do item 6).
   - **Decisão consciente, não implementada de propósito:** checagem de rede interna/externa e "flipagem" de modelo remoto **não vivem no código de produção** — usuário decidiu explicitamente adiar essa escolha para depois que todas as fases do Módulo Piloto estiverem prontas, não misturar com o desenvolvimento em andamento (ver "Diagnóstico de flipagem/rede" abaixo, que achou tensão real com o DAN-0001: código de pipeline fazendo chamada de rede para outra máquina contradiz "topologia monolítica" enquanto o pipeline não rodar de fato na máquina canônica).
   - **Degradação graciosa implementada:** `TipoFalha.SERVIDOR_INDISPONIVEL` novo (`merece_retry=False`) — `SpawnError` do Surya (binário ausente, GGUF incompleto, processo que não sobe) é capturado por passada inteira, não por página: um spawn que falha na primeira chamada não se recupera sozinho nas seguintes. Páginas restantes não tentam de novo; objetos afetados são marcados diretamente (proveniência decidida + falha registrada), sem passar pela reconciliação normal — que não distinguiria isso de "ferramenta rodou e não achou nada" (`VAZIO`).
   - **Bug real encontrado nos próprios testes do item 7, não em produção:** a primeira versão do tratamento de indisponibilidade de OCR removia os objetos afetados de `roteados` (para não passarem pela reconciliação) mas nunca os adicionava de volta à lista final — objetos simplesmente desapareciam do documento em vez de aparecer marcados como falha. Corrigido devolvendo os objetos marcados como valor separado de `_executar_ocr`, emendados na lista final depois da reconciliação.
   - **Golden-file usa backends de OCR/VLM falsos e determinísticos** (mesma filosofia de `test_ocr.py`/`test_descricao.py`) — um modelo de IA de verdade introduziria variação incompatível com golden-file; qualidade de conteúdo de modelo real já é validada separadamente em `docs/validacao/*.md`. O que o golden-file prova é a fiação do orquestrador, não qualidade de IA. Achado ao revisar o conteúdo gerado: um preditor de OCR falso que devolve "um bloco cobrindo a página inteira" (truque para consolidar qualquer `ABSORVIDO_OCR` real sem precisar prever bbox de segmentação) aciona o fallback de fidelidade do item 5 ("OCR achou texto que ninguém mapeou") em páginas sem nenhum candidato real — comportamento correto sendo exercitado, não bug, mas motivou usar um preditor que devolve zero blocos nos testes que isolam especificamente a indisponibilidade de servidor.
   - **Confirmação end-to-end da consolidação de imagens dentro do orquestrador:** o golden-file mostra as duas imagens decorativas sobrepostas da página 2 do sintético consolidadas num único objeto (`imagens_absorvidas=2`) — prova que a emenda pós-consolidação (mudança de contrato do item 6) funciona integrada ao fluxo completo, não só isoladamente.
   - 4 testes novos (golden-file, regra dos defaults, indisponibilidade de OCR, indisponibilidade de VLM); 188/188 na suíte completa.
   - **Validado também contra o PDF real de 5 páginas, com OCR e VLM reais na máquina canônica (2026-09-16)** — ver "Validação do item 7 contra o PDF real de 5 páginas" abaixo e `docs/validacao/fase2-item7-orquestrador-cinco-paginas-real.md`. Como a GPU só comporta uma ferramenta por vez, rodado em duas passadas (OCR real+VLM indisponível de propósito; depois OCR indisponível+VLM real) e mesclado por script — não é o mesmo que uma única chamada de `classificar_e_extrair` com as duas ferramentas simultâneas, que a topologia atual não permite. Resultado: página 1 cai de 213 objetos brutos da Fase 1 para 14 objetos finais da Fase 2; conteúdo de OCR e descrições de VLM corretos e coerentes; 5 falhas reais (`VAZIO`), todas em fragmentos pequenos de uma mesma região da página 2 sem bloco de OCR correspondente.

**FASE 2 CONCLUÍDA — 7/7 itens, 188/188 testes passando.**

Cinco dos sete arquivos são testáveis sem carregar modelo algum — relevante, porque cada rodada com servidor custa minutos.

### Diagnóstico de flipagem/rede na máquina canônica (2026-09-12) — decisão de adiar

Investigação levantada a pedido do usuário sobre se checagem de rede interna/externa e troca automática de modelo remoto ("flipagem") já estavam implementadas no pipeline. Confirmado por leitura direta do código (`grep` em `src/`, não por memória): **nenhuma das duas existe em `src/pdf_extractor/`** — tudo que existe é tooling operacional em `scripts/maquina_canonica/`, acionado manualmente via SSH, nunca importado pelo pacote.

**Achado que resolve a tensão, caso o assunto seja reaberto no futuro:** um daemon/wrapper na máquina canônica não contorna o DAN-0001 — só troca o protocolo (HTTP em vez de SSH), continua sendo comunicação entre máquinas como parte da execução normal se quem chama estiver em máquina diferente da canônica. **O caminho que dissolve a tensão de verdade é o pipeline rodar inteiro na própria máquina canônica** (exatamente o que o DAN-0001 já especifica) — nesse caso, "trocar qual ferramenta está ativa" vira gerência de processo local, mesma categoria do que `descricao.py`/`ocr.py` já fazem para o caminho CPU local, sem precisar de rede, SSH ou `paramiko` como dependência de runtime.

**Decisão do usuário (2026-09-12):** não implementar nenhuma automação de flipagem/rede agora — terminar todas as fases de desenvolvimento primeiro, decidir onde o código roda em produção depois. `scripts/maquina_canonica/` continua existindo só como tooling de administração da máquina, não como parte do pipeline.

### Validação do item 3 (parser de tabela) contra o manual real

Por indicação do usuário, rodada a Fase 1 + classificação + `reconstruir_tabela` nas páginas 40 e 47 de `docs/Testes_PDF/Manual CGM - Gestão e Fisc de Contratos 2023.pdf` — a primeira vez que este documento passou pelo pipeline. Página 40 (retrato) tem uma tabela majoritariamente mesclada (Anexo D); página 47 (paisagem) tem uma tabela cortada na borda direita, com a última coluna ("Dezembro") truncada em `'D'` no próprio arquivo original.

**Dois bugs reais encontrados e corrigidos, nenhum via teste sintético — só apareceram contra o documento real:**

1. **Grade não detectada (falso negativo).** A heurística de grade do item 2 (`FRACAO_MINIMA_EXTENSAO`, traço precisa atravessar 50% da bbox do objeto) zerava as verticais nas duas tabelas: numa tabela com células mescladas, as divisórias internas só existem na faixa de dados, nunca atravessando a bbox inteira — e a bbox do grupo, inflada por desenhos decorativos (527 setinhas na página 47) fundidos ao mesmo componente conectado pela Fase 1, piorava a conta. **Corrigido substituindo a extensão relativa por contagem de cruzamentos reais** entre traço horizontal e vertical (`CRUZAMENTOS_MINIMOS=6`, `FRONTEIRAS_MINIMAS=3` simétrico nas duas direções — o valor simétrico, não `>=3 em alguma direção`, foi decidido depois de um caso espelhado construído a pedido do usuário: uma lista com bordas, 1 coluna, várias linhas, passava na versão assimétrica). Medido contra os 6 casos reais conhecidos (2 tabelas sintéticas, 2 falsos positivos do PDF de glifo vetorial, 2 tabelas do manual) — a única das três versões tentadas que acerta as 6.
2. **Divisória fatiada por coluna confundida com mescla (falso positivo de mescla).** A detecção de `colspan`/`rowspan` exigia um traço único cobrindo o intervalo inteiro da célula vizinha. Medido na página 40: a divisória sob o cabeçalho da tabela é **7 segmentos separados, um por coluna**, com ~0,5pt de lacuna entre eles — não uma linha contínua. PyMuPDF devolve a borda de cada célula como primitiva própria; isso não é peculiaridade deste documento, é como `get_drawings()` normalmente representa uma grade desenhada célula a célula. Sem a correção, o cabeçalho se fundia com a primeira linha de dados. **Corrigido com `_cobre_intervalo`**: verifica se o conjunto de segmentos, somados, cobre o intervalo sem lacuna maior que `TOLERANCIA_COLAPSO`, em vez de exigir um segmento único.

**Resultado após as duas correções:** página 40 reconstrói **21 linhas × 7 colunas, 81 células, 11 mescladas** — casando exatamente com o documento: título + "Contrato n°:" + "Processo de contratação:" mesclados (3 linhas), cabeçalho e ~9 linhas de dados com grade real, "Instruções de preenchimento:" + 7 itens numerados mesclados (8 linhas). Página 47 reconstrói **14 linhas × 13 colunas**: título + "Processo:" mesclados corretamente; **a última coluna reconstruída termina em x=728,5pt, e o texto `'D'` de "Dezembro" fica em x=740–745 — fora de qualquer célula**, confirmando empiricamente (não mais por inspeção visual) que a truncagem é do arquivo original e que existe conteúdo dentro da região da tabela sem célula que o receba.

**Achado secundário, sem correção proposta:** na página 47, as colunas 2–12 (meses) saem com `rowspan=2` na linha de cabeçalho, enquanto as colunas 0–1 (Responsável, Tarefas) saem como duas células empilhadas na mesma altura. Investigado: existe um traço horizontal real em `y=239.0` cobrindo só as colunas 0–1 (provável caixa/moldura decorativa independente da grade da tabela, coincidindo com aquela altura), que não existe sob as colunas de mês. O algoritmo está reportando corretamente a geometria que existe — é a geometria em si que tem uma inconsistência decorativa local. Impacto limitado a uma linha de cabeçalho em uma tabela; não bloqueia o item.

**`orfaos` resolvido — opção (a), aprovada pelo usuário.** `EstruturaTabela.orfaos: tuple[BoundingBox, ...]` fica só geométrico (faixas retangulares entre a bbox original do objeto e a grade reconstruída, um por lado que extrapola); nenhum tipo novo carrega conteúdo. O item 5 (reconciliação), ao casar texto do OCR com a página, se encontrar um bloco caindo numa região órfã, **não** o força para dentro da estrutura da tabela — emite como `ObjetoGeometrico` independente, mesmo padrão que a Fase 1 já usa para detecção visual sem sobreposição. Verificado com o bbox real da página 47: `orfaos = [(728.5, 195.8, 744.7, 427.7)]` — exatamente a faixa onde está o `'D'` de "Dezembro".

### Validação do item 5 (reconciliação híbrida) contra o manual real

Mesmo par de páginas do item 3 (40 e 47), agora com o pipeline completo: Fase 1 → classificação → `reconstruir_tabela` → `ocr_pagina` real (servidor `llama-server` de verdade) → `reconciliar_pagina`. Artefato completo em `docs/validacao/fase2-item5-reconciliacao-pagina-real.md`.

**Timing por sub-etapa (pedido do usuário, para decisão de arquitetura):**

| Página | Fase 1 completa | Classificação+tabela | **OCR página inteira** | Reconciliação | **Total** |
|---|---|---|---|---|---|
| 40 | ~11,9s | ~0,0s | **213,4s** | ~0,0s | **225,4s** |
| 47 | ~3,0s | ~0,1s | **808,9s** | ~0,0s | **812,2s** |

O OCR domina >94% do tempo em ambas — o resto do pipeline (Fase 1 + classificação + tabela + reconciliação) soma menos de 12s por página. Extrapolando pela faixa já registrada para a máquina canônica (RTX 5070 Ti, 10–30× sobre CPU): p.40 cairia a ~7–21s, p.47 a ~27–81s — ainda acima do teto de 1,8–5,4s/página *nesta página densa isolada*, mas quem decide o gate real é a máquina canônica (DAN-0001). Uma reexecução da p.47 (depois da correção do bug abaixo) levou 2705s — a rodada gulosa não convergiu de primeira; variância normal de amostragem em CPU, não regressão.

**Achado de timeout, só corrigido na validação, não em produção:** `SURYA_INFERENCE_TIMEOUT_SECONDS` (padrão do Surya: 600s) é curto demais para página densa em CPU — decodificar até `max_tokens=12288` a ~9,5 tok/s passa de 1300s. Composto com o `max_retries=3` interno (não configurável) de `chat_completions_batch`, em cima das rodadas de regeneração já capadas em 2: pior caso, 2×4×600s ≈ 80 min só de timeout antes do fallback a modo bloco — não era trava, era timeout curto demais pro hardware. Elevado a 3600s só no script de validação; **`fase2/ocr.py` não foi alterado** — sem evidência ainda de que a máquina canônica precise do mesmo ajuste.

**Conteúdo confere:** página 40 reconstrói 8 células com conteúdo (título + labels + 5 cabeçalhos de coluna, cada um isolado na própria célula — sem vazamento do `COBERTURA_MINIMA_CELULA`), 73 vazias (formulário, preenchimento manual) + 1 falha `VAZIO` real (objeto pequeno no topo sem bloco de OCR correspondente). Página 47 reconstrói 2 células com conteúdo (título + "Processo:"), 145 vazias, 1 região órfã.

**Bug real encontrado e corrigido: bloco `Table` do OCR vazando para fora da estrutura.** Ao investigar o que tinha acontecido com a região órfã do `'D'` truncado de "Dezembro" na página 47, o dump completo dos objetos finais mostrou dois objetos com 2361 caracteres idênticos — o HTML inteiro da tabela (bloco `Table` do OCR), nenhum deles sendo a estrutura de tabela de verdade (essa tem `conteudo=None`, usa `estrutura_tabela`). Causa: o DAN-0006 já tinha decidido que o bloco `Table` nunca deveria virar conteúdo, mas isso só estava implementado para preenchimento de célula — `_consolidar_absorvidos` e `_orfaos_para_objetos` só filtravam bloco `skipped` (Picture/Figure/etc.), e `"Table"` não é `skipped` pelo Surya. Como a bbox do bloco `Table` cobre a tabela inteira, qualquer objeto `ABSORVIDO_OCR` ou região órfã dentro dela "casava" por sobreposição trivial e herdava o HTML inteiro — visualmente confirmado com uma imagem anotada (bbox do bloco `Table` vs. bbox real da região órfã, a segunda inteiramente contida na primeira; ver artefato). **Corrigido com `ROTULOS_IGNORADOS_NA_RECONCILIACAO = {"Table"}`** nas duas funções — aplicação direta do que o DAN-0006 já tinha decidido, só fechando a lacuna de implementação. Revalidado contra a mesma página real: objeto duplicado sumiu; região órfã fica genuinamente sem conteúdo (perda já aceita pelo DAN-0006, preferível a conteúdo errado); objetos antes "absorvidos" pelo bloco `Table` por acidente agora corretamente viram falha `VAZIO`.

**Lacuna em aberto:** esta validação não exercitou o modo bloco (full-page teve sucesso em toda tentativa computada até o fim) — o único dado de modo bloco vem do item 4 (página simples, ~17,3s/bloco); real timing de modo bloco numa página densa fica pendente se for preciso comparar diretamente.

### Validação do item 6 (VLM de descrição, com consolidação) contra a máquina canônica

Mesma página 1 do manual da primeira validação do item 6 (CPU, Qwen2.5-VL-3B — 45/45 imagens, 0 falhas, ~69min), reexecutada após implementar `_consolidar_imagens_adjacentes`, desta vez apontando para o servidor real da máquina canônica (Qwen3.5-9B, GPU) em vez de spawnar localmente. Artefato completo em `docs/validacao/fase2-item6-consolidacao-maquina-canonica.md`.

**`LlamaCppBackend` já tem escape-hatch para servidor externo** (`settings.SURYA_INFERENCE_URL` — sem isso, não spawna nada, só verifica `/health` e confere o nome do modelo via `/v1/models` contra `SURYA_MODEL_CHECKPOINT`). Duas ressalvas para usar isso numa validação: (1) `descrever_pagina` chama `configurar_ambiente_descricao()` internamente, que sobrescreveria o checkpoint com o valor do modelo local — contornado setando `_ambiente_configurado=True` manualmente antes da chamada (mesma flag que a suíte de testes já usa para isolar ambiente; nenhuma mudança em `descricao.py`); (2) `SURYA_INFERENCE_PARALLEL=1` explícito — o gate do Ramo 3 já tinha documentado que `parallel>1` corrompe saída por reuso de slot de KV-cache sujo no llama.cpp, risco genérico do runtime, não específico de modelo.

**Resultado:** 45 fragmentos → **4 chamadas de VLM** (12+2+13+18 fragmentos absorvidos, soma exata), 0 falhas, **10,6s** (vs. ~69min/4140s antes da consolidação). Conteúdo coerente e diferenciado por grupo, sem repetição genérica nem alucinação.

**Achado esperado, não bug:** 2 dos 4 objetos finais descrevem texto legível (um logotipo institucional, o título do documento) — esperado porque esta validação usa o mesmo atalho da primeira (`fundir_nativo_e_visual(nativos, [])`, sem detector visual real — bloqueio de EDR nesta máquina para servidores Python), então todo fragmento termina `contem_texto=False` por construção, mesmo os que genuinamente têm texto. Num pipeline real esses objetos seriam roteados a OCR, não a VLM. Ponto notável: o VLM não alucinou nem tentou transcrever o texto que viu — resumiu-o, cumprindo a instrução do prompt.

### Validação do item 7 (orquestrador) contra o PDF real de 5 páginas

Primeira execução do orquestrador completo (`classificar_e_extrair`) contra um documento real, não sintético — `docs/Testes_PDF/Cinco_Pag_teste_inicial..pdf`, o mesmo já caracterizado no grill-me da Fase 2 ("Contexto levantado..."). Diferente das validações anteriores (itens 3/5/6, que chamavam funções isoladas), esta exercita a interface pública de produção inteira. Artefato completo em `docs/validacao/fase2-item7-orquestrador-cinco-paginas-real.md`.

**Restrição de VRAM exigiu duas passadas, mescladas por script, não uma chamada só.** A GPU da máquina canônica só comporta uma ferramenta por vez (mesmo motivo por trás de "Alternância de modelo" acima); rodar `classificar_e_extrair` uma única vez com OCR e VLM reais simultâneos é impossível na topologia atual. Solução: rodar o orquestrador duas vezes completas — (1) OCR real (porta 8082) + backend de VLM propositalmente quebrado (`SpawnError` imediato), capturando todo conteúdo de OCR e deixando os objetos de imagem marcados `SERVIDOR_INDISPONIVEL`; (2) `RecognitionPredictor` propositalmente quebrado + VLM real (porta 8081), capturando as descrições reais. Um script separado mescla as duas saídas por página: de (1) descarta só os objetos `proveniencia=VLM` (todos placeholders); de (2) usa só os objetos `proveniencia=VLM` (as descrições reais, já consolidadas por `descrever_pagina`). Resultado equivalente ao que uma execução real na máquina canônica produziria se ela já hospedasse o pipeline inteiro (cenário que o "Diagnóstico de flipagem/rede" acima descreve, ainda não implementado).

**Achado de rede, não do pipeline: a instabilidade da rota pública (2026-09-11) também afeta chamadas HTTP de inferência, não só SSH.** A primeira tentativa da passada de VLM, pela rota pública, falhou repetidamente ("Connection error", nenhuma tentativa completou); a mesma chamada, refeita pela rede local assim que ficou alcançável, funcionou de primeira em 25,7s. A passada de OCR, minutos antes, tinha funcionado normalmente pela rota pública — sugere que payload maior (imagem) é mais exposto que o payload pequeno do OCR, mas sem teste controlado isso fica como reforço da hipótese já registrada acima, não confirmação nova.

**Resultado:** página 1 cai de 213 objetos brutos da Fase 1 (a maioria fragmentos de glifo vetorial e fatias de imagem) para **14 objetos finais** da Fase 2 — reconciliação e consolidação funcionando na escala de um documento real, não só no sintético de 2 páginas. Conteúdo de OCR correto e com rótulo semântico (`PageHeader`, `SectionHeader`, `Text`, `ListGroup`), incluindo formatação preservada (`<b>`, `<h2>`, `<ul>`). Descrições de VLM coerentes e diferenciadas por imagem (ex.: "duas mãos segurando peças de um quebra-cabeça", "um logotipo estilizado com aspas grandes"), nenhuma alucinada. **5 falhas reais `VAZIO`**, todas pequenos fragmentos numa mesma região da página 2 (perto de uma sequência de imagens) sem bloco de OCR correspondente — registradas, não escondidas, conforme o contrato do Ramo 8.

### Validação da reabertura do item 5 (rótulo/heading no texto nativo + sobra) contra o manual real

Páginas 4 e 5 do manual (as primeiras com título de seção em texto nativo), Fase 1 local + OCR real na máquina canônica pela rota pública (SSH agora na 443) → `reconciliar_pagina`. Artefato completo em `docs/validacao/fase2-item5-reabertura-manual-real.md`; narrativa e números em "Implementação da Fase 2" > item 5 > "Reaberto". O que ela decidiu: o critério geométrico de rótulo (fração de área) foi **reprovado** pelos dados (bbox do OCR deslocada 6–12 pt; títulos de 12 pt ficavam com 0,54/0,49 de cobertura) e substituído pelo critério de texto; duas normalizações faltantes (`<sup>` colado, grau ≡ ordinal) foram descobertas em sobras espúrias reais. Resultado final: zero duplicatas (a versão anterior teria criado 7), 18/18 textos nativos rotulados, três títulos com `<hN>`, nenhum marcador vetorial vazando para a sobra. Timing: OCR ~22 s/página pela rota pública; reconciliação 0,01 s.

---

## Grill-me da Fase 3 (Reconstrução Espacial e Serialização Semântica)

**Ponto de partida:** a interface pública alvo é `extrair_para_markdown(caminho_arquivo)`. A entrada que a Fase 3 recebe é exatamente a saída de `classificar_e_extrair()` (Fase 2) — `list[list[ObjetoGeometrico]]`, um objeto por objeto final da página, com `proveniencia` sempre decidida, `conteudo` em HTML quando existe, `estrutura_tabela` para tabelas, `falhas` registradas quando algo não pôde ser extraído (`src/pdf_extractor/modelos.py`).

**Mapa de ramos (aprovado):**
1. Ordem de leitura (linearização espacial) — ✅ decidido
2. Cabeçalho/rodapé repetido entre páginas — ✅ decidido
3. Continuidade de conteúdo entre páginas — ✅ decidido
4. Serialização de texto e hierarquia de headings — ✅ decidido
5. Serialização de tabela — ✅ decidido
6. Serialização de imagem — ✅ decidido
7. Marcador de falha registrada — ✅ decidido
8. Marcação de proveniência no output — ✅ decidido
9. Interface pública e formato de saída — ✅ decidido

**Fora de escopo, confirmado:** processamento em lote e checkpoint incremental — isso é a "Camada transversal de Orquestração" separada na "Sequência de módulos" (ver abaixo), não parte da Fase 3. Fase 3 trata de um documento por vez.

**Decisões fechadas (Fase 3):**

- **Ordem de leitura (Ramo 1): ordenação topológica por par, não corte recursivo XY.** Decisão orientada por pesquisa de literatura, a pedido explícito do usuário — a solução tem que ser agnóstica a formato/tipo de documento (incluindo casos como Diário Oficial: múltiplas colunas, cabeçalhos, blocos, elementos gráficos na mesma página), não ajustada ao corpus de teste atual.

  Fonte principal: ordenação topológica por par (Breuel, "High Performance Document Layout Analysis", usado no OCRopus) — convergência independente com o `ReadingOrderPredictor` do Docling (IBM, ativo, feito para documento real complexo), que chega à mesma família de algoritmo (grafo/ordem topológica) e à mesma separação cabeçalho/corpo/rodapé como etapa própria (ver Ramo 2).

  Rejeitado **corte recursivo XY** (a proposta original deste ramo): a literatura confirma que sua fraqueza estrutural é exigir um "whitespace gutter" limpo e um limiar de tamanho de vão escolhido à mão para decidir o que conta como separador de coluna — exatamente o tipo de constante de leiaute que foi rejeitada. Falha documentada em layouts complexos ("overlapping block problem", "L-shaped block problem").

  Rejeitada também predição de ordem de leitura por modelo treinado ponta a ponta (ex. LayoutReader, Microsoft/EMNLP 2021): mesmo motivo que já rejeitou o `TableRecPredictor` do Surya na Fase 2 (ramo 4) — deixaria um modelo estimar por aproximação algo que já temos exato pela geometria da Fase 1/2, trazendo dependência de modelo nova para um problema puramente geométrico neste ponto do pipeline.

  **Algoritmo (por página, sobre os objetos de corpo — cabeçalho/rodapé tratados antes, ver Ramo 2):** para cada par de objetos (A, B), define-se uma relação de precedência a partir só da geometria dos dois:
  - **Regra vertical:** A precede B se as faixas horizontais de A e B se sobrepõem e A está acima de B.
  - **Regra horizontal:** A precede B se A está inteiramente à esquerda de B **e não existe nenhum outro objeto C entre os dois, na vertical, cuja faixa horizontal também se sobreponha às de A e B** (checagem de "obstrução" que impede uma coluna vizinha de furar através de um separador de largura total — mesma proteção que o Docling implementa explicitamente).

  O grafo de precedência resultante é ordenado topologicamente. Quando a ordem topológica não é única (ambiguidade genuína — falha conhecida do método, documentada junto com o caso de duas zonas de coluna independentes empilhadas na mesma página), o desempate já fechado antes decide: ler da esquerda para a direita antes de descer.

  **Sem constante numérica de leiaute.** As duas regras acima são testes puros de sobreposição/precedência sobre a geometria que os próprios objetos já têm (bbox em pontos, exata, vinda da Fase 1) — nenhum "vão mínimo" ou fração de leiaute a calibrar. O único resíduo de tolerância que sobra é ruído de ponto flutuante na própria checagem de sobreposição (dois objetos "encostam" com 0,05pt de diferença?) — mesma categoria e mesma ordem de grandeza do buffer de 0,1pt que já corrigiu o bug do `shapely.unary_union` na Fase 1 (`geometria.py::calcular_cobertura_nativa`); não é julgamento de leiaute, é piso de ruído de extração.

  **Dependência criada para o Ramo 2:** o algoritmo pressupõe que os objetos de cabeçalho/rodapé já foram identificados e removidos do conjunto de "corpo" antes de rodar — mas não decide como identificá-los. Fica em aberto para o Ramo 2.

  **Achado registrado, não incorporado agora — candidato a DAN futuro:** um projeto real de extração do Diário Oficial da União (parceria IComp/UFAM + JusBrasil) usa geometria/layout local primeiro e uma passada de LLM para corrigir especificamente os casos "multi-column, dense tables" onde a geometria pura ainda erra. O ADR-0001 (execução 100% local) descarta o uso de LLM de terceiros como o deles, mas o padrão (geometria primeiro, correção por modelo só nos casos ambíguos) é compatível com o OCR/VLM locais que o projeto já tem. Não incorporado ao Ramo 1 agora; revisitar se a validação empírica da Fase 3 contra documento real mostrar que a geometria pura não basta nos casos mais confusos.

- **Cabeçalho/rodapé repetido entre páginas (Ramo 2): detecção em duas etapas + dedupe visível, não silencioso.** Resolve a dependência que o Ramo 1 deixou em aberto. Evidência de partida: o bloco `PageHeader` do OCR aparece idêntico nas 5 páginas do PDF real validado no item 7 (`docs/validacao/fase2-item7-orquestrador-cinco-paginas-real.md`) — mas a detecção não pode presumir posição de margem nem formato de documento específico (mesmo cuidado do Ramo 1).

  **Detecção, duas etapas:**
  1. **Candidatos por posição:** objetos cujo bbox é (quase) idêntico entre páginas diferentes — mesmo piso de ruído de extração já usado no Ramo 1, não uma constante de leiaute nova.
  2. **Confirmação por conteúdo, tolerante a token que varia:** dentro de cada grupo posicional, compara o texto (HTML despojado de tags) contra a primeira ocorrência via `difflib.SequenceMatcher.ratio()` (biblioteca padrão do Python — mede similaridade por blocos-em-comum mais longos, algoritmo Ratcliff/Obershelp). É a técnica documentada na prática para exatamente este problema (repositórios e artigos que resolvem detecção de cabeçalho/rodapé real usam `difflib` do mesmo jeito, precisamente para tolerar um número de página ou data que muda entre páginas sem quebrar o casamento). Limiar de referência da prática: ~90% — ao contrário do Ramo 1, aqui não existe formulação livre de constante numérica (todo mundo que resolve esse problema de verdade usa algum limiar de similaridade); o valor exato passa pela mesma validação empírica de todo outro limiar do projeto quando a Fase 3 for implementada, não fica fixado agora.
  2 ocorrências já bastam para contar como grupo repetido (decisão do usuário).

  **Revisto no item 3 da implementação, com aprovação do usuário, depois de prototipar contra o manual real — as duas etapas mudaram:** (1) posição por **âncora de alinhamento** (mesma faixa vertical + mesmo `x0`, ou mesmo `x1`, ou mesmo centro), porque "bbox quase idêntico" quebra justamente no token que varia ("Página 9"/"Página 12" à esquerda mantém `x0` mas `x1` cresce um dígito); (2) conteúdo **idêntico, ou só tokens numéricos variando e todos avançando o mesmo que a página** — sem `difflib`, sem porcentagem. Ver item 3 para a evidência (a razão de ~90% deixa "Página 9"/"Página 12" de fora, 0,82, e qualquer valor que os incluísse aceitaria "ANEXO B"/"ANEXO C", 0,86, caso real do manual).

  **Tratamento — mostrado uma vez, no topo do documento, não onde apareceu originalmente.** Cada grupo detectado vira um bloco próprio, exibido uma única vez antes do corpo da página 1, na ordem em que foi visto pela primeira vez; as ocorrências originais somem do corpo de cada página (não fica placeholder no lugar de origem).

  **Dedupe é visível, não silencioso — mesmo princípio do DAN-0004 ("perda silenciosa é pior que perda visível").** O bloco deduplicado carrega uma marca com a **lista real de páginas onde apareceu**, não só uma contagem — mesmo padrão de `FalhaRegistrada` (que registra a página exata da falha, nunca só "quantas falhas houve"). Faixa contígua ("páginas 1–5") e ocorrência não-contígua ("páginas 1, 3, 5" — sinal de que pode não ser um cabeçalho de verdade, ou de mudança de seção no documento) são representadas de formas diferentes, nunca mascaradas como a mesma coisa. A sintaxe exata de Markdown para essa marca fica para o Ramo 4 (serialização de texto)/Ramo 9 (formato de saída) — o que este ramo fecha é o conteúdo que a marca precisa carregar, não a formatação.

- **Continuidade de conteúdo entre páginas (Ramo 3): tratamento diferente para parágrafo e para tabela, por causa da natureza do sinal disponível.**

  Parágrafo de texto corrido cortado entre páginas: sinal disponível na prática é de **conteúdo** (pontuação terminal ausente, capitalização da primeira palavra seguinte), categoria diferente de tudo que o projeto usou até aqui — Fase 1 e Fase 2 preferem consistentemente geometria exata a heurística de conteúdo. Risco real de falso positivo em português (título sem pontuação, item de lista, abreviação, célula cortada); fundir errado corrompe texto, não fundir só deixa uma quebra visível. **Não implementado — ver DAN-0007** (`docs/dan/0007-continuidade-paragrafo-entre-paginas.md`).

  Tabela cortada entre páginas: sinal disponível é **estrutural/geométrico** — mesma categoria que o projeto já usa em todo lugar. **Candidato real deste ramo, desenho aprovado:**
  1. **Pré-filtro por posição, reaproveitando a ordem de leitura do Ramo 1:** só considera candidato a continuação o par (último objeto de tabela na ordem de leitura da página N, primeiro objeto de tabela na ordem de leitura da página N+1) — não qualquer par de tabelas do documento. Elimina a maioria dos falsos positivos sem heurística nova, só reaproveitando o Ramo 1.
  2. **Confirmação estrutural, os dois testes obrigatórios:** mesmo número de colunas (`n_colunas` igual) **e** fronteiras de coluna alinhadas entre as duas tabelas, dentro do mesmo piso de ruído de extração já usado no Ramo 1 (não uma tolerância nova).
  3. **Cabeçalho repetido (afeta a fusão na serialização, não a detecção):** compara o conteúdo da(s) primeira(s) linha(s) da tabela em N+1 contra o cabeçalho da tabela em N, via `difflib.SequenceMatcher` (mesma técnica já adotada no Ramo 2 — eco direto do mesmo problema, "isso se repete?", aplicado a uma linha de tabela em vez de a página inteira). Se bater, essa linha é descartada na serialização final, não vira linha de dado duplicada.
  4. **Não funde os objetos geométricos agora — só marca a ligação.** As duas tabelas continuam sendo dois `EstruturaTabela` distintos, cada um preso à página onde foi encontrado (mudar isso quebraria a suposição, presente desde a Fase 1, de que um objeto vive numa página só). O que este ramo decide é que existe uma **ligação de continuidade** entre os dois, para os Ramos 5/9 concatenarem na serialização sem marcador de tabela nova e sem repetir cabeçalho. A representação exata da ligação (campo novo, lista de continuidades em nível de documento, etc.) fica para a Anatomia — mas já aciona o gatilho já registrado na Fase 2 ("Onde vivem os tipos novos"): promover o modelo para `src/pdf_extractor/modelos.py` antes de a Fase 3 escrever campos próprios. **Fechado no item 1 da implementação:** registro separado `ContinuidadeTabela`, sem campo novo em `ObjetoGeometrico` — logo a afirmação de que este ramo acionava o gatilho de promoção não se confirmou (ver "Correção da justificativa" em "Onde vivem os tipos novos").

- **Serialização de texto e hierarquia de headings (Ramo 4): `markdownify` para conversão HTML→Markdown + ranking relativo de tamanho de fonte para heading de texto nativo.**

  **Conversão HTML→Markdown:** adotado `markdownify` (biblioteca Python padrão pra esse problema, construída sobre BeautifulSoup) em vez de conversor próprio — o conjunto de tags que a Fase 2 emite é pequeno e conhecido (`<p>`, `<h2>`–`<h4>`, `<ul>`/`<li>`, `<b>`, `<br/>`, nunca `<table>`, já descartado pelo DAN-0006), inteiramente coberto pela biblioteca. Dependência nova, mas pequena e padrão — categoria diferente do PaddleOCR, rejeitado na Fase 2 por arrastar um framework inteiro.

  **Heading de texto nativo — reabre a Fase 1, com impacto medido antes de decidir, não estimado.** Hoje `ObjetoGeometrico` não guarda tamanho de fonte; texto nativo sai da Fase 2 sempre como `<p>` plano, nunca heading, mesmo quando o documento original tem títulos visuais claros. Levantamento do impacto feito lendo o código, não supondo:
  - `introspeccao_nativa.py::_extrair_blocos_de_texto` já itera `span["size"]` de `page.get_text("dict")` na mesma linha que já lê `span["text"]` — captura é leitura de um campo a mais, não uma chamada nova ao PyMuPDF.
  - `fusao.py::fundir_nativo_e_visual` nunca recria objetos nativos (`resultado = list(objetos_nativos)`), só muta `conflitos`/`contem_texto` nos mesmos — um campo setado na extração sobrevive à fusão sem nenhuma mudança ali.
  - Fase 2 não precisa de nenhuma mudança: os dois lugares que criam objetos novos por consolidação (`_consolidar_absorvidos`, `_consolidar_imagens_adjacentes`) lidam com conteúdo de OCR/imagem, nunca com texto nativo diretamente.
  - Golden-file da Fase 1 intocado — `renderizar_resumo_md` lista um conjunto fixo de colunas, não despeja todos os campos.
  - Fixture sintético (`tests/fixtures/gerar_pdf_sintetico.py`) já tem hierarquia de tamanho pronta pra testar (títulos 16pt, parágrafos 11pt, células de tabela 9pt).
  - **Não é um "campo novo da Fase 3"** no sentido que aciona o gatilho de promoção de modelo já documentado — é dado **nativo da Fase 1** que só não estava sendo capturado, mesmo precedente do próprio `conteudo` (adicionado no meio da Fase 1 pelo mesmo motivo). Campo: `tamanho_fonte: float | None = None` em `ObjetoGeometrico`, tamanho do **primeiro span** do bloco representa o objeto quando há tamanhos mistos. **Revisto no item 2 da implementação:** vale o tamanho **predominante por caracteres**, não o primeiro span — ver item 2 para a evidência e o argumento.

  **Algoritmo de heading, ranking relativo — mesmo espírito do Ramo 1/2, sem constante de leiaute chutada:**
  1. **Tamanho de corpo:** o tamanho de fonte mais frequente (moda, não média) entre todos os `TEXTO_CORRIDO` nativos do **documento inteiro**, não por página — mesmo motivo do Ramo 2: um heading na página 3 continua sendo heading mesmo que a página 3 sozinha não tenha corpo de texto suficiente pra estabelecer a moda. Nunca vira heading.
  2. **Candidatos a heading:** tamanho estritamente maior que o de corpo. Tamanho menor (legenda, rodapé) fica como parágrafo comum, mesmo tratamento do corpo — não é "heading negativo".
  3. **Níveis:** tamanhos candidatos, ordenados do maior pro menor, viram `h1`, `h2`, `h3`...; capado em `h6` (teto do próprio Markdown/HTML, não escolha nossa).
  4. Fase 3 reescreve `<p>...</p>` para `<hN>...</hN>` nesses objetos **antes** do `markdownify` — mesmo caminho de conversão do resto do texto, sem serializador separado para heading nativo.

  **Achado arquitetural confirmado pela segunda vez:** a Fase 3 precisa de passada em nível de **documento** (Ramo 2 — cabeçalho/rodapé — e agora Ramo 4 — tamanho de corpo) além da passada em nível de **página** (Ramo 1) — relevante para o desenho do Ramo 9 (interface pública).

  **Limitação aceita, não resolvida agora:** heading de OCR já chega com nível próprio, decidido pelo Surya dentro do HTML — mecanismo independente do ranking por tamanho aplicado a texto nativo. Num documento que mistura as duas fontes, os níveis não têm garantia de representar a mesma importância visual entre si (não é perda de conteúdo, só possível inconsistência de nível).

  **Revisto no item 4 da implementação (2026-10-08): o ranking por tamanho não foi implementado, e `tamanho_fonte` (item 2) foi revertido.** Medido no manual antes de desenhar: todos os títulos de seção ("1. APRESENTAÇÃO", "4.1 Representantes...", "ANEXO C") a 11,27 pt — o tamanho do corpo —, só em negrito (`SegoeUI-Bold`); o ranking daria zero títulos reais e quatro níveis espúrios (h1 "4E", um objeto de 2 caracteres; h2 "IMPORTANTE", 15 rótulos de destaque; h3 "Sumário"; h4 um subtítulo de anexo). A ABNT NBR 14724 prescreve títulos no tamanho do texto, diferenciados por negrito/caixa alta — citada só como ilustração de que o caso é comum, não como regra: o usuário foi explícito em que a documentação é miscelânea, com trechos dentro e fora de qualquer norma, e que norma vale como referência "bem mera". Decisão: rótulo semântico e `<hN>` do OCR de página inteira (que já olha negrito, caixa alta, tamanho e posição ao mesmo tempo) são **transferidos ao texto nativo na reconciliação da Fase 2** (item 5 reaberto) — um mecanismo de nível só para nativo e OCR, o que dissolve a limitação acima. A que permanece: o nível é julgamento do modelo página a página (na validação do PDF de 5 páginas, "2. CONCEITOS" saiu `<h2>` e "3. O DEVER" `<h3>`). `markdownify` segue como decisão deste ramo, para o item 7.

- **Serialização de tabela (Ramo 5): pipe-table GFM quando não há mescla; HTML com `rowspan`/`colspan` reais quando há.**

  **Achado que inverteu a recomendação padrão da maioria dos guias:** GFM não suporta célula mesclada; a prática mais citada pra contornar isso é HTML embutido — mas a maioria dos renderizadores (incluindo GitHub) **esconde visualmente** `rowspan`/`colspan` mesmo dentro de HTML embutido, o que normalmente pesaria contra essa escolha. Não pesa aqui: o consumidor final deste projeto é um **LLM lendo Markdown bruto** ("para consumo por LLMs com máxima precisão", Visão Geral), não um navegador renderizando a página — o LLM lê `rowspan="2"` como texto e entende a mesclagem, sem depender de renderização visual nenhuma.

  1. **Sem nenhuma célula mesclada:** pipe-table GFM padrão. Conteúdo de célula (HTML vindo da Fase 2) convertido pra Markdown inline via `markdownify` (mesma biblioteca do Ramo 4); quebra de linha dentro de célula vira `<br>` literal (GFM tolera isso em pipe-table).
  2. **Com ao menos uma célula mesclada:** a tabela inteira vira HTML (`<table>`/`<tr>`/`<td rowspan="N" colspan="M">`), preservando os atributos reais — rejeitado duplicar conteúdo nas posições mescladas (alternativa mais comum): arriscaria o LLM entender como mais células distintas do que realmente existem, mesclagem fica implícita em vez de explícita no texto.
  3. **Célula vazia** (`conteudo=None`): vazia na saída, nos dois formatos — sem inventar texto.
  4. **Sem distinção `<th>`/`<td>`:** `EstruturaTabela` não marca qual linha é cabeçalho — julgamento de conteúdo que não temos geometricamente, mesmo cuidado do Ramo 4 com heading nativo.
  5. **Tabela que continua entre páginas (Ramo 3):** a escolha pipe-vs-HTML se aplica à tabela já combinada (cabeçalho repetido já descartado), não por fragmento de página.

- **Serialização de imagem (Ramo 6): toda `IMAGEM` leva marca textual, diferente por proveniência — não adiável pro Ramo 8.**

  Diferente de texto nativo/OCR/tabela (onde proveniência é metadado ausente, o texto em si continua verdadeiro), o `conteudo` de uma `IMAGEM` sem marca é **enganoso**: um parágrafo descrevendo o que uma figura mostra, sem indicação nenhuma de que é descrição, se lê como afirmação literal do documento original — perda de fidelidade, não só de formatação.

  Dois casos, marcados de formas diferentes:
  - **`contem_texto=True` → proveniência OCR:** conteúdo é **transcrição** (o que está escrito na imagem) — marca tipo `*(Texto extraído de imagem via OCR):*`.
  - **`contem_texto=False` → proveniência VLM:** conteúdo é **descrição** (resumo interpretado, nunca texto literal — confirmado na validação do item 6 da Fase 2: "o VLM não alucinou nem tentou transcrever... resumiu") — marca tipo `*(Descrição de imagem gerada por VLM):*`.

  Tratar os dois casos com a mesma marca seria também perda de fidelidade — "isto é o texto da imagem" e "isto é uma descrição da imagem" são afirmações diferentes.

  Sintaxe exata da marca é provisória (mesmo espírito do Ramo 2) — a convenção final fecha no Ramo 8, que decide a marcação de proveniência de forma geral pro documento inteiro. O que o Ramo 6 fecha agora, sem esperar o Ramo 8: imagem **sempre** leva marca, e a marca distingue transcrição de descrição.

- **Marcador de falha registrada (Ramo 7): frase específica por `TipoFalha`, não uma marca genérica.** Cumpre o requisito que a própria Fase 2 já tinha deixado escrito (Ramo 8 da Fase 2): "o objeto chega marcado de forma que ela possa emitir um marcador naquela posição."

  Página/bbox de `FalhaRegistrada` não entram na marca visível — o objeto já ocupa a posição correta na ordem de leitura (Ramo 1), então o marcador aparece exatamente onde o conteúdo faltante estaria; a marca só precisa explicar o quê e por quê.

  | `TipoFalha` | Marca |
  |---|---|
  | `TIMEOUT` | `*[Conteúdo não extraído — tempo esgotado após N tentativa(s)]*` |
  | `LOOP` | `*[Conteúdo não extraído — ferramenta entrou em loop de repetição após N tentativa(s)]*` |
  | `VAZIO` | `*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*` |
  | `ERRO_FERRAMENTA` | `*[Conteúdo não extraído — erro da ferramenta: {mensagem}]*` (único caso que expõe `mensagem` livre — é o catch-all, menos previsível que os outros) |
  | `SERVIDOR_INDISPONIVEL` | `*[Conteúdo não extraído — servidor de {proveniência} indisponível]*` |

  `N` = `tentativas`, só relevante para `TIMEOUT`/`LOOP` (os únicos tipos que de fato repetem, ver `TipoFalha.merece_retry`).

  **Itálico entre colchetes, não HTML comment (invisível quando renderizado):** rejeitado porque o processo de aprovação de golden-file é um humano lendo o `.md` ("revisão humana concentrada no momento de criar/atualizar um golden-file") — um marcador invisível na renderização falharia esse uso. Formato escolhido fica visível tanto no texto bruto (o que o LLM lê) quanto renderizado (o que o humano revisor vê).

  Aplica-se uniformemente a qualquer tipo de objeto — texto, imagem, tabela (`estrutura_tabela=None` por falha de reconstrução recebe o mesmo marcador, em vez de tentar serializar uma tabela vazia).

- **Marcação de proveniência no output (Ramo 8): nativo é padrão implícito sem marca; OCR é marcado; tabela não precisa de marca adicional.** Cumpre o que o `CONTEXT.md` já antecipava no próprio exemplo de diálogo: "a marcação precisa deixar isso explícito no Markdown final."

  1. **Nativo = padrão implícito, sem marca.** Caso mais comum e mais confiável; marcar toda vez seria ruído sem ganho de fidelidade.
  2. **OCR (texto corrido) = marcado:** `*(texto extraído via OCR)*` prefixando o bloco — mais genérico que a marca de imagem do Ramo 6 ("de imagem"), porque a fonte pode ser glifo vetorial absorvido pelo OCR, não necessariamente uma imagem rasterizada.
  3. **VLM/imagem:** já decidido no Ramo 6, sem mudança.
  4. **Tabela (`parser_tabela`):** sem marca adicional — a própria apresentação como tabela (Ramo 5) já é sinal estrutural inequívoco.

  **Caso página mista (nativo + OCR na mesma página) resolvido com critério binário, não fração escolhida a dedo:**
  - **Página 100% OCR** (nenhum objeto de texto nativo nela): uma nota única no topo da página, sem marca por parágrafo — não há exceção a esconder, a nota geral é sempre verdadeira (mesmo espírito de "mostrar uma vez" do Ramo 2, aplicado a proveniência em vez de conteúdo repetido).
  - **Página mista** (qualquer nativo presente, mesmo pequeno): cai para marca por bloco, individual — o trecho nativo não leva marca (padrão implícito), o trecho OCR leva a marca normal. Teste é exato ("todo objeto de texto desta página tem `proveniencia=OCR`?"), nunca uma porcentagem/limiar — evita reabrir a discussão de "quanto basta" resolvida de outra forma nos ramos anteriores.

- **Interface pública e formato de saída (Ramo 9): retorno em dataclass, não string pura nem tuple solto; sem escrita de arquivo automática; lote fora de escopo.**

  **Retorno:** `ResultadoExtracao(markdown: str, falhas: list[FalhaRegistrada])` — tipo nomeado, não um tuple solto como `classificar_e_extrair` usa internamente na Fase 2, porque esta é a porta de saída pública de todo o Módulo Piloto. `falhas` continua valendo mesmo com o Ramo 7 garantindo falha visível inline no `.md` — a "Camada transversal de Orquestração" (módulo separado, ainda pendente, ver "Sequência de módulos") vai precisar de dado estruturado por documento pra montar relatório de lote, não só texto pra reler.

  **Sem escrita de arquivo automática** — `extrair_para_markdown` devolve `ResultadoExtracao`; quem chama decide se grava, imprime, ou passa direto pra um LLM. Mantém "interface simples por fora" (Módulos Profundos) sem I/O escondido, mesmo padrão que `mapear_geometria`/`classificar_e_extrair` já seguem (nenhum dos dois grava arquivo sozinho).

  **Encoding UTF-8** — sem decisão nova, é o que o projeto já usa em todo lugar (validado byte a byte no item 4 da Fase 2).

  **Assinatura, reaproveitando modelos pré-carregados** — mesmo padrão de `det_predictor`/`recognition_predictor`/`backend` opcionais já usado em `mapear_geometria`/`classificar_e_extrair`:
  ```
  extrair_para_markdown(
      caminho_arquivo: str | Path,
      det_predictor: DetectionPredictor | None = None,
      recognition_predictor: RecognitionPredictor | None = None,
      backend: LlamaCppBackend | None = None,
  ) -> ResultadoExtracao
  ```

  **Lote (processar vários PDFs numa execução só, com resiliência a falha de um documento e checkpoint de progresso) confirmado fora de escopo** — decisão herdada de "Decisões Estratégicas" (perfil de carga, lotes de 1-10 PDFs) e de "Sequência de módulos" ("Camada transversal: Orquestração", módulo separado, ainda pendente), anterior a esta fase. `extrair_para_markdown` processa um arquivo por chamada; coordenar múltiplos arquivos é responsabilidade de quem chama, não desta função — mesmo raciocínio de Módulos Profundos que já separa as outras fases.

**GRILL-ME DA FASE 3 CONCLUÍDO — 9/9 ramos decididos.**

### Anatomia e Fluxo da Fase 3 (aprovada)

**Interface pública:**
```
extrair_para_markdown(
    caminho_arquivo: str | Path,
    det_predictor: DetectionPredictor | None = None,
    recognition_predictor: RecognitionPredictor | None = None,
    backend: LlamaCppBackend | None = None,
) -> ResultadoExtracao
```
`ResultadoExtracao(markdown: str, falhas: list[FalhaRegistrada])` (Ramo 9). `falhas` é a mesma lista que `classificar_e_extrair` já devolve, só repassada — a Fase 3 não gera `TipoFalha` novo.

**Pré-requisito de infraestrutura, antes de qualquer ramo — ✅ feito (item 0):** `ObjetoGeometrico`, `EstruturaTabela`, `CelulaTabela` e os demais tipos promovidos de `fase1/modelos.py`/`fase2/modelos.py` para `src/pdf_extractor/modelos.py` — gatilho já registrado desde a Fase 2 ("Onde vivem os tipos novos"), acionado pelo Ramo 3 (ligação de continuidade de tabela é campo que nem Fase 1 nem Fase 2 possuem). Detalhe da execução registrado lá. **Justificativa corrigida no item 1:** a ligação acabou não sendo campo do modelo compartilhado; a promoção fica mantida, mas não por esse motivo (ver "Correção da justificativa" em "Onde vivem os tipos novos").

**Fluxo em seis etapas:**
```
1. paginas, falhas = classificar_e_extrair(mapear_geometria(pdf), pdf, ...)   [Fases 1+2, já existe]

2. PASSADA DE DOCUMENTO — cabeçalho/rodapé (Ramo 2)
   blocos_repetidos, paginas_corpo = detectar_cabecalhos_rodapes(paginas)
   # blocos_repetidos: cada um com conteúdo + lista real de páginas onde apareceu
   # paginas_corpo: mesmas páginas, sem os objetos promovidos a cabeçalho/rodapé

3. (REMOVIDA em 2026-10-08 — heading nativo já chega resolvido da Fase 2: a reconciliação
   transfere o <hN> do bloco do OCR ao texto nativo; ver item 4 da implementação)

4. PASSADA POR PÁGINA — ordem de leitura (Ramo 1)
   paginas_ordenadas = [ordenar_pagina(objetos) for objetos in paginas_corpo]

5. PASSADA DE DOCUMENTO — continuidade de tabela (Ramo 3)
   continuidades = detectar_continuidade_tabelas(paginas_ordenadas)
   # percorre pares de página (N, N+1) usando a ordem já calculada no passo 4;
   # cada continuidade encontrada registra: qual tabela é "cauda" de qual, e se a
   # primeira linha da tabela em N+1 deve ser descartada (cabeçalho repetido)

6. SERIALIZAÇÃO — objeto a objeto, na ordem final (Ramos 5, 6, 7, 8)
   markdown = serializar_documento(blocos_repetidos, paginas_ordenadas, continuidades)
```

**Detalhe da etapa 6, por tipo de objeto** (função central tipo `serializar_objeto(objeto, contexto_pagina) -> str`, `contexto_pagina` carrega só se a página é 100% OCR e o mapa de continuidades):
- **`falhas` não vazio** (qualquer tipo) → Ramo 7, tabela `TipoFalha`→frase; encerra o tratamento desse objeto.
- **`TEXTO_CORRIDO`** → se `proveniencia=OCR` e a página não é 100% OCR, prefixa `*(texto extraído via OCR)*` (Ramo 8); heading já vem no HTML da Fase 2 (`<hN>`, nativo e OCR pelo mesmo mecanismo); depois `markdownify` (Ramo 4).
- **`IMAGEM`** → prefixa conforme `proveniencia` (OCR=transcrição / VLM=descrição, Ramo 6); depois `markdownify`.
- **`VETOR_GRAFICO` com `estrutura_tabela`** → se é "cauda" de uma tabela anterior (`continuidades`), suas linhas (menos a repetida, se marcada) são anexadas à tabela anterior em vez de abrir tabela nova; senão, serializa normalmente (Ramo 5: pipe ou HTML conforme tem mescla).
- **`VETOR_GRAFICO` sem tabela, `proveniencia=NENHUMA`** (decorativo) → nada é emitido. Não é falha, não é conteúdo — geometria pura que nunca teve texto; marcar geraria ruído sem fidelidade a preservar.
- **Página 100% OCR** (checagem do Ramo 8, uma vez por página, antes de iterar objetos): emite nota única no topo da página; nenhum objeto individual leva marca de OCR depois disso.
- **`blocos_repetidos`** (cabeçalho/rodapé): mesmo caminho de serialização de `TEXTO_CORRIDO`, emitidos primeiro, antes da página 1, cada um seguido da marca de páginas (Ramo 2).

**Organização de arquivo (provisória — nomes exatos fecham item a item):**
```
fase3/
  modelos.py              ResultadoExtracao; BlocoRepetido (Ramo 2); ContinuidadeTabela (Ramo 3)
  geometria.py             piso de ruído e predicados de posição (acrescentado no item 3; itens 5 e 6 reusam)
  cabecalho_rodape.py      Ramo 2
  ordem_leitura.py         Ramo 1
  continuidade_tabela.py   Ramo 3
  serializacao.py          Ramos 5, 6, 7, 8 (markdownify entra aqui)
  orquestrador.py          extrair_para_markdown() — Ramo 9
```

**Implementação (numeração canônica — um item por vez, com aprovação):**
0. ✅ Infra: promoção de `ObjetoGeometrico`/`EstruturaTabela`/`CelulaTabela` para `src/pdf_extractor/modelos.py`.
1. ✅ Modelo de dados da Fase 3 (`fase3/modelos.py`) — dois tipos congelados.
   - **`ResultadoExtracao(markdown, falhas)`:** os dois campos obrigatórios (sem default em `falhas`, para nenhuma chamada descartá-las por omissão). `falhas` é **tupla**, não `list` como o Ramo 9 escrevia — convenção do código para resultado congelado (`ResultadoOCRPagina`, `fase2/ocr.py`); desvio aprovado pelo usuário.
   - **`ContinuidadeTabela(anterior, continuacao, linhas_cabecalho_repetidas)`:** registro separado com referência direta aos dois objetos (mesmo padrão de `ObjetoRoteado`, `fase2/classificacao.py`). Invariantes verificados na construção: os dois objetos têm `estrutura_tabela`; mesmo `n_colunas` (condição obrigatória do Ramo 3); `0 <= linhas_cabecalho_repetidas <= n_linhas` da continuação. Tabela que atravessa 3+ páginas vira cadeia de ligações par a par. Nomes "anterior/continuação" em vez de "cabeça/cauda", para não confundir com "cabeçalho".
   - Rejeitados para a ligação: **campo em `ObjetoGeometrico`** (a ligação é relação entre dois objetos, não propriedade de um, e a Anatomia já passava `continuidades` à serialização como valor à parte) e **posições página+índice** (o significado do índice dependeria de qual lista da página se está olhando, e não daria para validar na construção que os dois lados são tabelas).
   - Consequência registrada: o Ramo 3 não acrescenta campo ao modelo compartilhado — a justificativa do item 0 foi corrigida (ver "Onde vivem os tipos novos").
   - Fora deste item, de propósito: a estrutura do cabeçalho/rodapé repetido (Ramo 2) entra no item 3 — o formato depende de qual conteúdo representa o grupo quando um trecho varia entre páginas (ex. número da página), pergunta que só o desenho daquele item responde.
   - 12 testes novos, incluindo guarda de direção de dependência (importar as Fases 1 e 2 não carrega a Fase 3, em subprocesso — verificado que a checagem detecta a Fase 3 quando ela é carregada); 200/200 na suíte completa.
2. ⤴ **Revertido no item 4 (2026-10-08)** — campo `tamanho_fonte` na Fase 1 (reabertura, Ramo 4), feito e depois desfeito: campo, captura e 11 testes removidos, a introspecção nativa voltou a ignorar `size`. Motivo: ranking por tamanho não encontra título no tamanho do corpo (ver item 4). O registro abaixo fica como histórico do que foi medido e decidido:
   - **Modelo:** `tamanho_fonte: float | None = None` em `ObjetoGeometrico`, logo depois de `conteudo`. Valor exato que o PyMuPDF informa (pontos), sem arredondar — agrupar tamanhos quase iguais é decisão de quem consome (item 4). Só aceito em `TEXTO_CORRIDO` (mesma regra que restringe `contem_texto` a `IMAGEM`) e nunca negativo. Todo texto nativo sai preenchido; `None` significa "não é texto nativo" (detecção visual, texto de OCR).
   - **Regra do bloco misto trocada, com aprovação do usuário: tamanho predominante por caracteres, não primeiro span** (como o Ramo 4 registrava). Medido antes de decidir: no manual de 48 páginas, 623 blocos de texto nativo, 5 com tamanhos mistos, 2 em que o primeiro span discorda do predominante — os dois são notas de rodapé que começam pelo número sobrescrito (7,44pt, 1 caractere) e seguem em 10,37/11,27pt; pela regra antiga o bloco inteiro seria registrado como 7,44pt. O argumento não depende do corpus: o primeiro span é frágil a qualquer marcador inicial (nota, capitular, numeração grande, marcador de lista em outra fonte), e um marcador maior que o corpo viraria um parágrafo inteiro em heading. Quando o PyMuPDF funde título e parágrafo num bloco só, as duas regras erram de formas diferentes — predominante perde a marca de heading e preserva o texto; primeiro span transforma o parágrafo em heading — e o segundo erro é pior para quem lê o Markdown. Referência externa: `pymupdf4llm` (conversor de Markdown do próprio PyMuPDF, **não é dependência do projeto**, só comparação) decide o corpo pela "popularidade" dos tamanhos no documento e classifica heading span a span; o predominante é o equivalente na granularidade de bloco. Contagem via `collections.Counter`, sem o espaço em branco das pontas de cada span (o PyMuPDF emite spans só de espaço entre trechos de tamanhos diferentes — verificado ao prototipar o teste); empate fica com o tamanho visto primeiro.
   - **Sem dependência nova.** Nenhuma mudança em `fusao.py` nem na Fase 2 — as duas afirmações do levantamento de impacto ("sobrevive à fusão", "reconciliação não recria o objeto") viraram teste em vez de leitura de código.
   - **Anotado para o item 4, sem decidir agora:** (a) o mesmo tamanho visual aparece com valores brutos ligeiramente diferentes no manual (11,268 e 11,290; 9,465 e 9,483; 7,451 e 7,437) — a moda do corpo precisa agrupar tamanhos quase iguais, o `pymupdf4llm` arredonda para inteiro; (b) com mais de seis tamanhos acima do corpo, o `pymupdf4llm` devolve os menores ao corpo, enquanto o Ramo 4 dizia limitar em `h6`; (c) o maior tamanho do manual (18,71pt) é um único objeto, "4E" — um ranking ingênuo o faria `h1` e empurraria os títulos reais um nível para baixo.
   - Saída visível ao final (introspecção pura, sem modelo): sintético 13 textos nativos → 16,0 (2), 11,0 (2), 9,0 (9); manual 623 textos → 11,27pt em 402 objetos (corpo), 9,47 (142), 10,37 (44), 16,90 (15, "IMPORTANTE"), 15,10 (3, "Sumário") e cinco tamanhos raros; 0 textos sem tamanho, 0 objetos de outro tipo com tamanho, nos dois documentos.
   - 11 testes novos (modelo: default, aceito em texto, rejeitado fora de texto, rejeitado negativo; introspecção: 16/11/9 do sintético, `None` em imagem/vetor, bloco misto com marcador pequeno e grande; fusão preserva; reconciliação preserva); 211/211 na suíte completa, golden-files intactos.
3. ✅ Detecção de cabeçalho/rodapé (Ramo 2) — `fase3/cabecalho_rodape.py` + `fase3/geometria.py` (novo) + `BlocoRepetido` em `fase3/modelos.py`.
   - **`detectar_cabecalhos_rodapes(paginas) -> (blocos_repetidos, paginas_corpo)`.** Candidato: objeto com `conteudo` e sem `falhas` (tabela e vetor decorativo ficam de fora por não terem conteúdo; objeto com falha fica no corpo para o marcador de falha sair na posição certa). Varre as páginas em ordem; cada objeto entra no primeiro grupo cuja representante está na mesma posição e passa na regra de conteúdo, uma ocorrência por página por grupo; comparação sempre contra a representante. Grupos com uma ocorrência são descartados. Blocos saem na ordem da primeira página e, nela, de cima para baixo; `paginas_corpo` são listas novas com os mesmos objetos menos os promovidos — entrada intacta.
   - **`BlocoRepetido(ocorrencias, paginas)`** guarda **todas** as ocorrências (não só a primeira), com `representante` = primeira: o que varia entre elas (número de página) só é recuperável se as ocorrências existirem, e a decisão de mostrar a primeira tal qual ou expor o intervalo do que varia é da serialização (item 7), não do registro. Isso responde à pergunta que o item 1 deixou. Invariantes: ≥2 ocorrências, uma página por ocorrência, páginas crescentes.
   - **Duas trocas em relação ao Ramo 2, prototipadas contra o manual antes de propor e aprovadas pelo usuário.** (a) **Posição por âncora de alinhamento** (`geometria.mesma_posicao_entre_paginas`): mesma faixa vertical e mesmo `x0`, ou mesmo `x1`, ou mesmo centro — "bbox quase idêntico" dentro do piso de ruído quebraria no caso que o ramo queria tolerar (o token que varia muda a largura). (b) **Conteúdo sem `difflib` nem porcentagem:** idêntico, ou só tokens numéricos variando e todos avançando o mesmo que o número da página. Medido: razão `difflib` de "Página 9"×"Página 12" = 0,824, "Página 9 de 48"×"Página 12 de 48" = 0,897, "9"×"12" = 0,000, "ANEXO B"×"ANEXO C" = 0,857 — o limiar de referência (~0,9) deixa o rodapé mais comum de fora, e baixá-lo o bastante para pegá-lo aceitaria "ANEXO B"/"ANEXO C", a única repetição de posição do manual inteiro (páginas 38, 39, 42, mesmo bbox); agrupá-los removeria dois títulos. A janela tem três centésimos — número escolhido ali seria ajuste ao corpus. O que separa os dois casos é estrutural: número de página cresce junto com a página, identificador de seção não.
   - **Refinamento feito durante a implementação, reportado ao usuário:** a regra começou como "um único token numérico"; o PDF de demonstração mostrou que o PyMuPDF funde texto na mesma linha de base num bloco só, então "Página 1 de 4" à esquerda + "1" à direita chegam como "Página 1 de 4 1" — dois contadores. Generalizado para "todos os tokens que variam são contadores", sem classe nova de falso positivo.
   - **Ambiguidade registrada (não resolvível por conteúdo nem posição):** seções de uma página cada, numeradas em sequência e com título na mesma posição ("ANEXO 1" na p.10, "ANEXO 2" na p.11) têm a mesma assinatura de um contador e são agrupadas. Mitigação anotada para o item 7: expor o intervalo do contador junto da marca de páginas, para o mapeamento valor↔página ficar recuperável. Caso "ANEXO 1" em duas páginas e depois "ANEXO 2" é separado corretamente (o número avança 1 enquanto a página avança 2).
   - **Limitações conhecidas, todas sem perda (a ocorrência fica no corpo):** documento escaneado (deslocamento do scanner passa do piso de ruído); erro de OCR numa palavra de uma ocorrência; contador em romanos ou composto ("9/48"); descrição de VLM não determinística de um logotipo repetido. Consequência das decisões do Ramo 2 (2 ocorrências; topo do documento): título de seção repetido idêntico em duas páginas consecutivas vai para o topo com a marca de páginas — no manual isso não ocorre.
   - **`fase3/geometria.py`** (novo): `PISO_RUIDO_EXTRACAO = 0.1` (mesmo valor de `margem_degenerado` em `fase1/geometria.py`), `mesma_coordenada`, `mesma_posicao_entre_paginas` — os itens 5 e 6 reusam.
   - **Saída visível:** PDF de 4 páginas gerado no script (cabeçalho centralizado fixo, "Página N de 4" + número à direita, "ANEXO A/B" na mesma posição nas p.3–4) → 3 blocos: cabeçalho (idêntico, p.1–4), rodapé fundido "Página 1 de 4 1" (p.1–4, 3 variantes preservadas), "Conteúdo do anexo." (idêntico, p.3–4); "ANEXO A"/"ANEXO B" ficam no corpo. Manual real (48 páginas, 623 textos nativos): 0 blocos, 67 ms — "ANEXO B/F/C" corretamente não agrupados.
   - 31 testes novos (8 geometria, 5 `BlocoRepetido`, 18 detecção: idêntico; contador nas três âncoras; número puro; página sem ocorrência; "ANEXO B/F/C"; número que não acompanha a página; token não numérico; dois contadores; dois números que não avançam juntos; dígito sobrescrito não quebra; mesma posição vs. posição diferente; ocorrência única; falha fica no corpo; sem conteúdo não é candidato; ordem dos blocos; corpo intacto); 242/242 na suíte completa, golden-files intactos.
4. ⤵ **Absorvido pela reabertura do item 5 da Fase 2 (2026-10-08)** — hierarquia de heading nativo (Ramo 4, resto). Antes de desenhar, medido no manual: todos os títulos reais a 11,27 pt (corpo), só em negrito; ranking por tamanho daria zero títulos e quatro níveis espúrios. Ao procurar um sinal melhor, encontrado o bug de duplicação da reconciliação (bloco do OCR sobre texto nativo virava segundo objeto). A correção aprovada — transferir rótulo semântico e `<hN>` do bloco ao texto nativo, e emitir só a sobra do bloco — resolve as duas coisas de uma vez: a Fase 3 não precisa de passada de heading nem de `headings.py`, e o `tamanho_fonte` do item 2 ficou sem leitor e foi revertido. Mesmo padrão do item 4 da Fase 1, absorvido pelo item 7. Detalhe completo em "Implementação da Fase 2" > item 5 > "Reaberto"; decisão de desenho em "Grill-me da Fase 3" > Ramo 4 > "Revisto no item 4".
5. Ordem de leitura por página (Ramo 1).
6. Continuidade de tabela entre páginas (Ramo 3) — usa o item 5.
7. Serialização de texto/heading + marca de proveniência nativo/OCR (Ramo 4 conversão + Ramo 8).
8. Serialização de tabela (Ramo 5) — usa o item 6.
9. Serialização de imagem (Ramo 6).
10. Marcador de falha registrada (Ramo 7).
11. Orquestrador (`extrair_para_markdown`, Ramo 9) — liga tudo; primeiro golden-file da Fase 3.

Ordem respeita as dependências reais entre ramos (2 antes de 1; 1 antes de 3; 3 antes de 5 na serialização). Itens 0, 1 e 3 feitos, 2 revertido, 4 absorvido — próximo passo é o item 5 (ordem de leitura por página, Ramo 1).

---

**Sequência de módulos (módulos profundos — um concluído antes do próximo):**
1. Módulo Piloto: Extrator e Reconstrutor de PDF Estruturado
   - Fase 1: Mapeamento Geométrico e Layout — **✅ CONCLUÍDA** (ver acima)
   - Fase 2: Classificação e Seleção Dinâmica de Ferramentas — **✅ CONCLUÍDA** (ver acima)
   - Fase 3: Reconstrução Espacial e Serialização Semântica — pendente
   - Camada transversal: Orquestração (checkpoint incremental, progresso de lote) — pendente

**Arquivos de referência principais:** docs/adr/, docs/dan/ (0001–0007), docs/prompts/01_grill-me.md

---

## Ambiente

- **Máquina de desenvolvimento (trabalho):** notebook Windows 11, Intel Core Ultra 5 125H (14C/18T), 15,4 GB RAM, GPU integrada Intel Arc (sem CUDA). Os PDFs nascem aqui.
- **Máquina canônica de execução (casa):** NVIDIA RTX 5070 Ti (16 GB GDDR7), Intel Core Ultra 9, 2×64 GB DDR5, SSD NVMe 2 TB, Windows. A aplicação roda integralmente nela.
- **Acesso remoto administrativo configurado (2026-09):** SSH (chave `~/.ssh/pdf_extractor_maquina_canonica`, sem senha; usuário `sshadmin`, administrador) — ver "Alternância de modelo na máquina canônica" abaixo. Isso é acesso operacional para preparar a máquina (subir/trocar servidor de inferência), não comunicação *dentro* do pipeline — a topologia continua monolítica (DAN-0001 não muda de status; só a premissa "acesso remoto ainda não configurado" ficou desatualizada e foi corrigida lá).
- IP público da máquina canônica não é fixo — pode exigir reconfiguração de vez em quando. Preferir a rede local (192.168.0.132) quando alcançável; `scripts/maquina_canonica/alternar.py` já faz essa escolha sozinho.
- **Porta SSH por rota (2026-10-08):** pela rota pública o SSH passou a responder na **443** (a 22 deixou de responder de fora); na rede local segue na 22. `conexao.py` lê `MAQUINA_CANONICA_SSH_PORTA_LOCAL`/`MAQUINA_CANONICA_SSH_PORTA_PUBLICA` do `.env` (padrão 22) via `escolher_destino()`; `escolher_ip()` continua devolvendo só o IP, para as URLs HTTP de inferência (portas 8081/8082/8083 inalteradas).

### Alternância de modelo na máquina canônica

A RTX 5070 Ti (16GB VRAM) não comporta duas ferramentas ao mesmo tempo (`gpt-oss-20b` sozinho já usa ~13,8GB) — só uma fica ativa por vez, mesmo princípio já adotado para a execução local da Fase 2 (ver "Forma de execução da Fase 2"). Alternância por ativação (para um processo, sobe o outro), nunca por porta compartilhada — cada ferramenta tem endereço fixo e exclusivo, para quem chama nunca precisar saber qual modelo está ativo no momento. Três alvos, três portas fixas, NAT do roteador 1:1 para as três (`porta→porta`, configurado em 2026-09-11):

- **Padrão (porta 8083):** `gpt-oss-20b-F16.gguf`, alias `Meme-GPT` — modelo de uso geral que já rodava nessa máquina antes deste projeto, **não faz parte da Fase 2**. `alternar.py padrao` só existe para devolver a máquina ao estado em que a encontramos depois de usar OCR/VLM. Originalmente na porta 8080; movido para 8083 em 2026-09-11 para liberar a 8080 (sem uso definido ainda).
- **OCR de página inteira, item 4 (porta 8082):** `surya-2.gguf` + `surya-2-mmproj.gguf` (baixados via `curl` direto do HF Hub, ~1,4GB — mesmos arquivos que o spawn local baixaria sozinho, só que colocados à mão para reaproveitar o binário `llama-server.exe` já presente). Alias `datalab-to/surya-ocr-2`, que já é o valor default de `SURYA_MODEL_CHECKPOINT` que `RecognitionPredictor` usa sem precisar de override — diferente do VLM. **Validado com página real (mesma do item 6): 24s vs. ~150–170s/página na CPU do notebook — 6–7× mais rápido, mesmos 12 blocos, mesmo conteúdo, 0 falhas.**
- **VLM de descrição, item 6 (porta 8081):** `Qwen3.5-9B-Q6_K.gguf` + `mmproj-F16.gguf` — já estava baixado na máquina, não precisou instalar nada. Validado com requisição de visão real: descrição correta.
- **Troca:** `uv run scripts/maquina_canonica/alternar.py ocr|vlm|padrao` — para o processo em execução e sobe o outro, aguardando health check antes de retornar. Scripts PowerShell reais ficam em `scripts/maquina_canonica/` (`comum.ps1`, `ativar_ocr.ps1`, `ativar_vlm.ps1`, `restaurar_padrao.ps1`); conexão SSH/SFTP centralizada em `conexao.py` (único lugar que implementa a lógica de conexão — nenhum script novo deve reimplementá-la, ver achado abaixo).
- **Correção de nome, registrada para não confundir depois:** `ativar_ocr.ps1` originalmente subia o `gpt-oss-20b` (copiado do que já rodava lá antes de decidirmos migrar o OCR de verdade) — nome enganoso, corrigido renomeando esse arquivo para `restaurar_padrao.ps1` e criando um `ativar_ocr.ps1` novo, que sobe o Surya de verdade.
- **Achado não óbvio (Windows):** processo iniciado via `Start-Process` dentro de um comando SSH fica preso ao job object da sessão e morre assim que ela desconecta (mesmo já saudável) — corrigido lançando via Tarefa Agendada (`Registrar-E-Iniciar-Tarefa` em `comum.ps1`), que sobrevive à desconexão.
- **Achado local, sem relação com o projeto:** `steamwebhelper.exe` (Steam) escuta em `127.0.0.1:8080` por conta própria nessa máquina — motivo pelo qual `Aguardar-Saude` usa o IP da interface local para checar saúde, nunca loopback (checar por loopback em qualquer porta que colida com um app local dá falso-negativo). Deixou de afetar diretamente o padrão desde que ele saiu da 8080, mas o hábito de nunca usar loopback se mantém.
- **Instabilidade na rota pública (2026-09-11), parcialmente entendida:** conexões SSH pela rota pública vinham caindo de forma consistente logo após autenticar — confirmado que **não é** volume de comandos por sessão (5 comandos seguidos funcionaram sem problema pela rede local) nem bug no script de produção (`alternar.py` já preferia a rede local corretamente; o bug era só num helper de scratchpad usado para diagnóstico, que ficou preso no IP público sem querer — ver `feedback_reusar_conexao_ssh` na memória do projeto). Coincidiu com a máquina reiniciar (`LastBootUpTime` 2026-09-10 16:30) e com **Norton 360** estar instalado nela — candidato mais provável é o Smart Firewall/IPS do Norton. A rota pública voltou a funcionar normalmente depois (porta 8083 testada e respondendo externamente); causa raiz não confirmada, só a hipótese. `alternar.py` prefere a rede local automaticamente, então não bloqueia o uso mesmo se a rota pública cair de novo.
  - **Evidência nova (2026-09-16): a instabilidade não é exclusiva de SSH.** Na validação do item 7 contra o PDF real de 5 páginas (ver abaixo), a chamada de inferência HTTP do VLM pela rota pública falhou repetidamente com "Connection error" (várias tentativas, nenhuma completou); a mesma chamada, refeita pela rede local assim que ficou alcançável, funcionou de primeira (25,7s). Reforça a hipótese do Norton/firewall como algo que afeta a rota pública de forma geral, não só SSH — payload maior (imagem) parece mais exposto que o payload pequeno do OCR (que tinha funcionado pela rota pública minutos antes, na mesma sessão). Sem novo teste controlado, fica só como reforço da hipótese existente, não confirmação.
- Credenciais/IPs em `.env` (`MAQUINA_CANONICA_*`), nunca hardcoded nos scripts.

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
