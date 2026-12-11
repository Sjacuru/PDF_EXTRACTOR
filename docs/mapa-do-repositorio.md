# Mapa do repositório

> Árvore detalhada movida do `CLAUDE.md` em 2026-12-11, texto literal. As descrições dos artefatos de validação estão em `docs/validacao/README.md`, e as dos scripts em `scripts/README.md`. A descrição de cada módulo tem a fonte de verdade na docstring dele.

PDF_Extractor/
├── CLAUDE.md                    ← instruções para o Claude Code: regras, estado, onde registrar cada coisa
├── README.md                    ← ponteiros para o resto da documentação
├── CONTEXT.md                   ← glossário de domínio
├── docs/
│   ├── adr/                     ← Registros de Decisão de Arquitetura
│   │   ├── 0001-execucao-local-first.md
│   │   ├── 0002-perfil-gpu-canonico.md
│   │   ├── 0003-geometria-exata-primeiro.md
│   │   └── 0004-conteudo-em-html-normalizado.md
│   ├── fases/                   ← histórico de desenho e implementação por fase (README.md, fase1.md, fase2.md, fase3.md)
│   ├── metodologia.md           ← modelos e regras de ADR, DAN, CONTEXT.md e grill-me
│   ├── pendencias.md            ← índice das pendências abertas
│   ├── mapa-do-repositorio.md   ← este arquivo
│   ├── dan/                     ← Notas de Arquitetura Adiadas
│   │   ├── 0001-exposicao-como-servico.md
│   │   ├── 0002-sobreposicao-texto-nativo.md
│   │   ├── 0003-sobreposicao-vetores-nativos.md
│   │   ├── 0004-tabela-sem-bordas.md
│   │   ├── 0005-texto-rotacionado.md
│   │   ├── 0006-tabela-conteudo-so-nativo.md
│   │   ├── 0007-continuidade-paragrafo-entre-paginas.md
│   │   ├── 0008-zonas-de-colunas-sem-separador.md
│   │   ├── 0009-ocr-pagina-inteira-omite-regiao.md
│   │   ├── 0010-texto-em-imagem-nao-detectado.md
│   │   └── 0011-vies-da-caixa-do-ocr.md
│   ├── prompts/
│   │   ├── 01_grill-me.md
│   │   ├── 02_To-PRD.md
│   │   └── 03_To_issues.md
│   └── Testes_PDF/              ← PDFs de teste (não golden-files ainda — sem gabarito aprovado)
│       ├── sintetico_fase1.pdf  ← gerado por tests/fixtures/gerar_pdf_sintetico.py
│       ├── Cinco_Pag_teste_inicial..pdf
│       ├── Manual CGM - Gestão e Fisc de Contratos 2023.pdf
│       ├── DO_paginas_teste.pdf  ← Diário Oficial do Município do Rio, 5 páginas (inserido pelo usuário em 2026-10-10 para a ordem de leitura): texto todo em glifo vetorial, 6.700–7.500 desenhos/página, duas e três colunas
│       ├── sintetico_duas_colunas.pdf  ← gerado por tests/fixtures/gerar_pdf_duas_colunas.py: 7 casos de leiaute, cada bloco rotulado Bnn na ordem humana
│       └── sintetico_tabela_continuada.pdf  ← gerado por tests/fixtures/gerar_pdf_tabela_continuada.py: 11 casos de tabela cortada entre páginas em 23 páginas, ligações esperadas no módulo
│   ├── validacao/               ← ver docs/validacao/README.md
├── scripts/                     ← ver scripts/README.md
├── tests/
│   ├── fixtures/                ← geradores de PDFs sintéticos com geometria conhecida
│   ├── fase1/
│   │   ├── conftest.py           ← fixture de sessão `det_predictor` (Surya, carregado uma vez)
│   │   ├── apoio.py               ← renderizar_resumo_md, compartilhado entre testes
│   │   ├── golden/sintetico_fase1.md  ← 1º golden-file real do projeto (item 8)
│   │   └── saida_exemplo_*.md    ← artefatos de inspeção humana (não golden-files)
│   ├── fase2/                    ← testes dos itens 1-7 (modelos, classificação, tabela, ocr, reconciliação, alinhamento de texto, descrição, orquestrador)
│   └── fase3/                    ← testes dos itens 1-3 e 5-11 (modelos, geometria, cabeçalho/rodapé, ordem de leitura, continuidade de tabela, serialização de texto, de tabela, de imagem e de falha, orquestrador); `conftest.py` (detector de sessão; ativa o isolamento de ambiente da Fase 2 de `tests/fase2/apoio.py`, que guarda também os backends falsos); `golden/sintetico_fase1.md` e `golden/sintetico_tabela_continuada.md`, os dois primeiros golden-files da Fase 3 (aprovados em 2026-12-10)
├── src/pdf_extractor/
│   ├── modelos.py                ← modelo compartilhado entre as 3 fases (promovido no item 0 da Fase 3): ObjetoGeometrico, ConflitoRegistrado, Proveniencia, TipoFalha, FalhaRegistrada, CelulaTabela/EstruturaTabela, PalavraNativa/LinhaNativa (linhas e palavras do texto nativo, frente A2 da reabertura da Fase 2), enums
│   ├── fase1/                   ← FASE 1 COMPLETA (8/8 itens)
│   │   ├── geometria.py          ← agrupamento por conectividade, união de bbox, cobertura nativa; piso de ruído e sobreposição horizontal (promovidos da Fase 3 na frente A2, 2026-11-30)
│   │   ├── introspeccao_nativa.py ← extração via PyMuPDF (texto, imagens, vetores); texto pelo `rawdict`, com as linhas e as palavras de cada bloco (frente A2 da reabertura da Fase 2, 2026-11-30)
│   │   ├── deteccao_visual.py    ← detector de texto do Surya (sem servidor)
│   │   ├── fusao.py               ← reconciliação nativo × visual
│   │   └── orquestrador.py       ← mapear_geometria() — interface pública da fase
│   ├── fase2/                   ← FASE 2 COMPLETA (7/7 itens); reabertura antes do item 11 da Fase 3 concluída (as oito frentes: B, A3, D, E, A4, C, A2 e A1)
│   │   ├── classificacao.py      ← cascata de roteamento (grade → conflito → decorativo)
│   │   ├── tabela.py             ← reconstrução de grade por geometria vetorial nativa; retângulo mais espesso que a tolerância é área, não traço (reabertura, 2026-11-05: sombreado não é fronteira)
│   │   ├── ocr.py                ← adaptador do OCR de página inteira (Surya + llamacpp local); falha no bloco, falha da página sem bloco e detector de loop também sobre o texto sem tags (reabertura, frente A4, 2026-11-24); `verificar_ambiente_do_ocr()` recusa o OCR depois da descrição de imagem no mesmo processo (um documento por processo), e a primeira configuração do processo derruba o servidor llama.cpp de outro modelo deixado de pé (só se a porta dele responde) (item 11 da Fase 3, 2026-12-08 e 2026-12-10)
│   │   ├── reconciliacao.py      ← funde OCR + tabela + nativo de volta no mapa da Fase 1; transfere rótulo/heading do OCR ao texto nativo e só emite a sobra do bloco (reaberto 2026-10-08); escapa <, > e & do texto nativo na entrada, antes de qualquer tag (reabertura, frente A3, 2026-11-07); objeto sob bloco do OCR com falha, ou em página sem bloco, vira um objeto de falha com a causa, e o `VAZIO` diz o que cobre o objeto (reabertura, frente A4, 2026-11-24); reparte o texto nativo entre as células por linha ou palavra, no lugar da regra de 60% de área (reabertura, frente A2, 2026-11-30); o bloco de tabela do OCR (rótulo `Table` ou HTML que começa por `<table>`) só é descartado sobre grades nossas com texto nativo — sem grade é bloco como os outros, sobre grade sem texto a substitui pelo `<table>` inteiro, sobre grades mistas sai inteiro ao lado —, o descartado cuja leitura o nativo explica verifica os absorvidos sob ele, bloco que não explica palavra nenhuma do nativo por baixo sai com o HTML inteiro, e a passada própria das regiões órfãs saiu (reabertura, frente A1, 2026-12-01 e 2026-12-07); bloco do OCR sem palavra (só `<img/>`) tratado como vazio, os objetos sob ele viram `VAZIO` "voltou sem texto" (item 11 da Fase 3, 2026-12-08)
│   │   ├── alinhamento_texto.py  ← sobra_do_ocr(): o que o bloco do OCR diz além do texto nativo por baixo (Levenshtein em duas granularidades, rapidfuzz); símbolo isolado entra entre duas palavras novas ou pelo lado a que o sinal se prende (2026-11-10); `tem_palavra` e `explica_alguma_palavra`; perda por palavra repetida declarada (frente A1, 2026-12-01 e 2026-12-07)
│   │   ├── cliente_surya.py      ← o que a fase sabe do cliente de inferência do Surya para contar tentativas: verificação do pacote, gerações por pedido, número de uma saída pelo critério do próprio cliente (frente E da reabertura, 2026-11-13)
│   │   ├── descricao.py          ← VLM de descrição de imagem, com consolidação de fragmentos adjacentes; `parar_servidor_llamacpp_de_outro_modelo()`, que a configuração do OCR usa no processo novo (2026-12-10)
│   │   └── orquestrador.py       ← classificar_e_extrair() — interface pública da fase; reconstruir_ou_registrar_falha(): grade de tabela não reconstruível vira `ERRO_FERRAMENTA` no objeto (reabertura, frente C, 2026-11-30); recusa no começo depois da descrição de imagem no mesmo processo (item 11 da Fase 3, 2026-12-08)
│   └── fase3/                   ← FASE 3 COMPLETA (itens 0, 1, 3 e 5–11 feitos; 2 revertido; 4 absorvido pela Fase 2)
│       ├── modelos.py            ← ResultadoExtracao (retorno público), BlocoRepetido (Ramo 2), ContinuidadeTabela (Ramo 3)
│       ├── geometria.py          ← piso de ruído de coordenada e predicados de posição compartilhados pela fase (mesma posição entre páginas, sobreposição horizontal)
│       ├── cabecalho_rodape.py   ← detectar_cabecalhos_rodapes() — Ramo 2, passada em nível de documento
│       ├── ordem_leitura.py      ← ordenar_pagina() — Ramo 1, ordenação topológica por par (Breuel), sem constante de leiaute; e_no_de_leitura() diz o que a serialização emite
│       ├── continuidade_tabela.py  ← detectar_continuidade_tabelas() — Ramo 3, passada em nível de documento: liga a última tabela de uma página à primeira da seguinte (nenhum texto de corpo entre elas, mesmas larguras de coluna, cabeçalho repetido por comparação exata, regra da cópia)
│       ├── serializacao.py       ← html_para_markdown(), contexto_da_pagina(), serializar_texto(), nota_de_pagina_ocr(), serializar_bloco_repetido() — Ramos 4 e 8 (markdownify com opções fixas; marca de OCR por bloco em página mista, nota única em página 100% OCR; marca de páginas do bloco repetido do Ramo 2); serializar_tabela(), e_continuacao() — Ramo 5 (grade → <table> → html_para_markdown: pipe sem mescla, HTML com mescla; cadeia do item 6 emitida uma vez pela cabeça); serializar_imagem(), e_imagem_serializavel() — Ramo 6 (descrição do VLM sempre com marca; imagem com texto chega como texto de OCR); serializar_falha(), marcador_de_falha() — Ramo 7 (uma frase por TipoFalha, na posição do objeto; variante com contagem para o item 11 colapsar); `&` de referência de entidade escapado, construções que escondem texto no início da linha escapadas numa passada sobre as linhas, URL solta crua (2026-11-09/10); módulo completo, o despacho por tipo é do item 11; `cabeca_da_cadeia()`, `marca_de_continuacao()` — a marca que a página de um trecho de continuação de tabela emite no lugar dele (item 11, 2026-12-08)
│       └── orquestrador.py       ← extrair_para_markdown() — interface pública do Módulo Piloto (Ramo 9, item 11): Fase 1 → Fase 2 → montar_markdown() (itens 3, 5 e 6 e a serialização, sem modelo); abertura `*(Página N)*`, despacho por nó, colapso de marcadores de falha iguais consecutivos, marca de continuação de tabela; um documento por processo (recusa antes da Fase 1 depois da descrição de imagem)
└── pyproject.toml                ← uv; deps: pymupdf, shapely, surya-ocr, rapidfuzz, markdownify (dev: pytest, pillow<11, paramiko)
