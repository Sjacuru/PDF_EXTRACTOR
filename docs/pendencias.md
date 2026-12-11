# Pendências abertas

Índice único das pendências do projeto: uma linha por pendência, com a origem, o que a destrava e onde está o detalhe. O texto completo fica junto do bloco de origem; este arquivo não o copia. Ao abrir uma pendência, acrescente a linha aqui; ao fechá-la, tire a linha e registre o fechamento no documento de fase. Criado em 2026-12-11, na reorganização do `CLAUDE.md`.

## Próximo módulo

| Pendência | Origem | Destrava | Detalhe |
|---|---|---|---|
| Camada transversal de orquestração: lote de 1–10 PDFs, checkpoint incremental, progresso, falha de um documento sem derrubar o lote | Sequência de módulos | Próximo passo: grill-me (`docs/prompts/01_grill-me.md`) | `CLAUDE.md` > "Estado atual e próximo passo" |
| PRD | Sequência de módulos | Depois de todas as fases do Módulo Piloto | `docs/prompts/02_To-PRD.md` |

## Código

| Pendência | Origem | Destrava | Detalhe |
|---|---|---|---|
| Voltar ao OCR no mesmo processo depois da descrição de imagem (refazer o ambiente do OCR, parar o servidor do VLM, largar a conexão guardada) | Item 11 da Fase 3, decisão de 2026-12-08 | Camada de lote; validação com o servidor real | `docs/fases/fase3.md` > item 11 da implementação; `src/pdf_extractor/fase2/ocr.py::configurar_ambiente_ocr` |
| Mandar ao VLM as imagens sob bloco do OCR sem palavra ou pulado (`Picture`, `Diagram`) | Item 11 da Fase 3, opção (c) da decisão 3 | Decisão de reabrir a Fase 2 | `docs/fases/fase3.md` > item 11; os 30 `VAZIO` da frente A4 em `docs/fases/fase2.md` > "Reabertura antes do item 11 da Fase 3" |
| `TipoObjeto.TABELA_NATIVA` sem produtor: remover o valor (e a rota da classificação) ou dar a ele um produtor | Frente C da reabertura da Fase 2 (2026-11-30) | Decisão do usuário | `docs/fases/fase2.md` > "Reabertura antes do item 11 da Fase 3" (pendência anotada em 2026-11-30) |
| `EstruturaTabela.orfaos` sem leitor em produção: remover o campo ou dar a ele um leitor | Frente A1 da reabertura da Fase 2 (2026-12-01) | Decisão do usuário | Mesma seção (pendência anotada em 2026-12-01); DAN-0006 |
| Absorver os tocos `VAZIO` de 1–2 glifos dentro da bbox-união de um bloco do OCR | Validação do item 5 da Fase 3 no Diário Oficial | DAN-0003 ou nova regra de reivindicação medida no DO real | `docs/fases/fase3.md` > "Validação do item 5 da Fase 3…" (achado 4); `docs/fases/fase2.md` > "Reabertura…" ("Fora da reabertura") |
| Legenda "(continuação)"/"(cont.)" como sinal positivo de continuidade de tabela | Pesquisa do item 8 da Fase 3 (prática do MinerU) | Caso real no corpus | `docs/fases/fase3.md` > "Grill-me da Fase 3", Ramo 3, "Revisto no item 6" |
| Correção por modelo local dos casos ambíguos de ordem de leitura (candidato a DAN) | Grill-me da Fase 3, Ramo 1 | Validação mostrar que a geometria pura não basta | `docs/fases/fase3.md` > "Grill-me da Fase 3", Ramo 1 |
| Ajustar `SURYA_INFERENCE_TIMEOUT_SECONDS` em `fase2/ocr.py` (hoje só elevado nos scripts de validação) | Validação do item 5 da Fase 2 | Evidência de que a máquina canônica precisa | `docs/fases/fase2.md` > "Validação do item 5 (reconciliação híbrida) contra o manual real" ("Achado de timeout") |
| Tag de raciocínio na resposta do VLM perderia a tag e manteria o texto | Revisão do item 9 da Fase 3 | Observar com o modelo real | `docs/fases/fase3.md` > item 9 da implementação |

## Validação e operação

| Pendência | Origem | Destrava | Detalhe |
|---|---|---|---|
| `extrair_para_markdown` nunca rodou numa chamada só com o OCR e o VLM reais | Item 11 da Fase 3 | Pipeline rodando na máquina canônica (DAN-0001) | `docs/validacao/fase3-item11-orquestrador.md` > "Limites e pendências" |
| Validar com o servidor real a parada do servidor llama.cpp de outro modelo no processo novo | Item 11 da Fase 3, decisão de 2026-12-10 | Máquina canônica alcançável | Mesmo artefato; `src/pdf_extractor/fase2/descricao.py::parar_servidor_llamacpp_de_outro_modelo` |
| Timing do modo bloco do OCR numa página densa | Validação do item 5 da Fase 2 | Precisar comparar modo bloco e página inteira | `docs/fases/fase2.md` > "Validação do item 5 (reconciliação híbrida)…" ("Lacuna em aberto") |
| Onde o pipeline roda em produção (notebook ou máquina canônica) | Decisão adiada de 2026-09-12 | As fases do Módulo Piloto prontas: as três estão; cabe no grill-me da camada de orquestração | `docs/dan/0001-exposicao-como-servico.md` > "Histórico"; `docs/fases/fase2.md` > item 7 da implementação |
| Causa raiz da instabilidade da rota pública da máquina canônica (hipótese: firewall do Norton) | Operação, 2026-09-11 | Teste controlado | `scripts/maquina_canonica/README.md` |

## Limitações adiadas (DANs)

Cada DAN tem os próprios gatilhos de reabertura; aqui só o ponteiro.

| DAN | Assunto |
|---|---|
| [0001](dan/0001-exposicao-como-servico.md) | Exposição do pipeline como serviço |
| [0002](dan/0002-sobreposicao-texto-nativo.md) | Sobreposição de texto nativo |
| [0003](dan/0003-sobreposicao-vetores-nativos.md) | Sobreposição de vetores nativos |
| [0004](dan/0004-tabela-sem-bordas.md) | Tabela sem bordas |
| [0005](dan/0005-texto-rotacionado.md) | Texto rotacionado |
| [0006](dan/0006-tabela-conteudo-so-nativo.md) | Conteúdo de tabela só nativo |
| [0007](dan/0007-continuidade-paragrafo-entre-paginas.md) | Continuidade de parágrafo entre páginas |
| [0008](dan/0008-zonas-de-colunas-sem-separador.md) | Zonas de colunas sem separador |
| [0009](dan/0009-ocr-pagina-inteira-omite-regiao.md) | OCR de página inteira omite região |
| [0010](dan/0010-texto-em-imagem-nao-detectado.md) | Texto em imagem não detectado |
| [0011](dan/0011-vies-da-caixa-do-ocr.md) | Viés da caixa do OCR |
