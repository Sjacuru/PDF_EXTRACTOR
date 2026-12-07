# Validação do item 10 da Fase 3 — marcador de falha registrada (sem modelo nesta máquina)

- **Data:** 2026-11-04
- **Módulo:** `src/pdf_extractor/fase3/serializacao.py`, quarta e última parte (`serializar_falha`, `marcador_de_falha`; Ramo 7 do grill-me da Fase 3 — frase específica por `TipoFalha`, itálico entre colchetes, na posição do objeto)
- **Script:** `scripts/validar_serializacao.py`, Parte 6 (as Partes 1 a 5 passaram a serializar falhas quando existem, em vez de anunciá-las como pendentes)
- **Dados:** as cinco falhas `VAZIO` reais da página 2 do `Cinco_Pag_teste_inicial..pdf`, registradas com bbox e mensagem em `docs/validacao/fase2-item7-orquestrador-cinco-paginas-real.md` (OCR real na máquina canônica, 2026-09-16), e a imagem marcada por servidor indisponível na validação em duas passadas do mesmo item (mensagem real de `_falha_servidor_indisponivel`). Nenhum modelo rodou nesta máquina.

> Artefato de inspeção humana. NÃO é golden-file — não há gabarito aprovado.

> Nota (2026-11-11): `TIMEOUT` saiu de `TipoFalha` na frente D da reabertura da Fase 2, junto com `merece_retry` e com a frase "tempo esgotado após N tentativa(s)"; o que este artefato diz sobre ele é o registro de 2026-11-04.

## O que a leitura da Fase 2 mostrou antes de desenhar

- Toda falha anexada a um objeto é única (`objeto.falhas = [falha]` em todos os produtores). `VAZIO` vem da reconciliação (glifo ou imagem com texto sem bloco do OCR por cima) e do VLM (resposta vazia); `ERRO_FERRAMENTA` e `LOOP`, do VLM; `SERVIDOR_INDISPONIVEL`, do orquestrador, para OCR e para VLM. Erro e loop do OCR de página inteira são falhas do bloco, não do objeto — os objetos sob o bloco viram `VAZIO`. **Revisto na frente A4 da reabertura da Fase 2 (2026-11-17):** os objetos sob um bloco com erro ou loop viram um objeto de falha com o tipo, as tentativas e a mensagem do bloco; o `VAZIO` ficou para o que nenhum bloco leu, com a mensagem pelo que cobre o objeto. As cinco falhas da p.2 usadas aqui, com o OCR real gravado em 2026-11-16 (mesmas bboxes), caem sob blocos `Diagram` e `Picture` que o OCR pula, não fora de qualquer bloco; continuam `VAZIO`, e o marcador não muda.
- **`TIMEOUT` não tem produtor.** Entrou no tipo no item 1 da Fase 2 (contrato "retry só para timeout e loop", `merece_retry`), quando uma camada nossa de timeout de transporte estava prevista. O item 4 da Fase 2 decidiu não ter retry próprio porque o cliente do Surya (`chat_completions_batch`) já repete três vezes — e esse cliente devolve o timeout esgotado como `error=True` genérico, que `fase2/ocr.py` e `fase2/descricao.py` registram como `ERRO_FERRAMENTA`. A causa "timeout" nunca chega a nós. O mapeamento do item 10 cobre o tipo inteiro; a decisão de remover o valor (mesma situação do DAN-0005, `TEXTO_ORIENTACAO_ATIPICA`) fica para a reabertura da Fase 2.
- Todas as mensagens são nossas, texto fixo; nenhuma vem de modelo. Mesmo assim a mensagem de `ERRO_FERRAMENTA` sai escapada (`*`, `_`, `[`, `]`, barra invertida) e numa linha só, para não romper o itálico nem o colchete.

## Leitura da saída

- As cinco falhas reais saem como `*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*`, cada uma na posição que a ordem de leitura (item 5) lhe dá; a imagem sem VLM sai como `*[Conteúdo não extraído — servidor de VLM indisponível]*`, com a ferramenta nomeada pela proveniência do objeto.
- Falha não conta para a nota de página 100% OCR (`toda_ocr=False` numa página só de falhas) nem leva marca de OCR: o marcador já diz tudo.
- A variante com contagem, `*[Conteúdo não extraído em 250 regiões consecutivas — ferramenta não encontrou nada nestas regiões]*`, é o que o item 11 vai usar para colapsar a coluna omitida do Diário Oficial (DAN-0009), por decisão do usuário em 2026-11-04.

## Revisão adversarial (mesmo dia)

Um agente independente, conformidade com a tabela do Ramo 7 e sondas adversas, 24 mensagens renderizadas com o cmarkgfm do GitHub; saída do script reexecutada, idêntica. Nenhuma discrepância com o desenho. Aplicado: `<` entrou no escape da mensagem livre (um `</em>` ou um comentário HTML na mensagem fechava o itálico ou escondia texto onde o renderizador aceita HTML); proveniência fora de OCR/VLM sai como "servidor de inferência indisponível"; teste parametrizado sobre todo `TipoFalha`; o script passou a despachar falha antes de texto. Confirmado por execução que o cliente do Surya engole o timeout em `error=True` — `TIMEOUT` é inalcançável. Dois achados de contrato da Fase 2 ficaram para decisão na reabertura: objeto sob bloco do OCR que errou recebe `VAZIO` com mensagem falsa ("nenhum bloco cobriu"), e o `N` de tentativas das falhas do VLM é 1 quando o cliente fez até quatro gerações.

## Saída do script — Parte 6

```text
==============================================================================
PARTE 6 — item 10: as cinco falhas reais da p.2 do PDF de 5 páginas, mais servidor indisponível e a variante com contagem
==============================================================================

----- página 2 (índice 1): 6 nó(s), toda_ocr=False

*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

*[Conteúdo não extraído — servidor de VLM indisponível]*

*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

*[Conteúdo não extraído — ferramenta não encontrou nada nesta região]*

----- variante com contagem, para o item 11 colapsar (a coluna omitida do DO, DAN-0009: 250 falhas VAZIO consecutivas)

*[Conteúdo não extraído em 250 regiões consecutivas — ferramenta não encontrou nada nestas regiões]*
```
