# DAN-0010 — Fases 1 e 2: Texto em Imagem que o Detector Não Vê

**Status:** Active
**ADR Relacionado:** (nenhum)
**Última atualização:** 2026-10-30

## Contexto

A Fase 1 decide se uma imagem tem texto pela sobreposição com as detecções de linha de texto do Surya sobre a página rasterizada (`fusao.py`, decisão "toda imagem termina com `contem_texto` = True/False"). A Fase 2 roteia a imagem com texto ao OCR de página inteira e a imagem sem texto ao VLM de descrição, cujo prompt afirma ao modelo que a imagem "sabidamente não contém texto legível" e proíbe transcrever.

Ao desenhar o item 9 da Fase 3 (serialização de imagem, 2026-10-30), a releitura das nove descrições reais do PDF de 5 páginas (`docs/validacao/fase2-pipeline-completo-5paginas.md`, VLM Qwen na máquina canônica) mostrou que em **cinco** delas o modelo contradiz o prompt: "um logotipo com aspas grandes em azul escuro e o texto 'O que diz a... Legislação' em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há texto legível, na verdade o texto está presente e claramente visível" (idem para "Jurisprudência", em quatro páginas). São os logotipos das caixas de citação do documento: texto estilizado, diagonal, em laranja sobre fundo claro, que o detector de linha de texto da Fase 1 não marcou. A fusão deu `contem_texto=False` e a imagem foi ao VLM.

## O que acontece hoje

O texto desses logotipos sobrevive só **parafraseado dentro da descrição**, marcado como descrição de VLM (`*(descrição de imagem gerada por VLM)*`, item 9). É visível, não silencioso — o leitor vê que o modelo relata texto —, mas o texto literal não foi transcrito pela ferramenta certa (OCR) e a descrição pode omitir ou alterar palavras. Nos cinco casos reais o texto é curto e repetitivo ("O que diz a... Legislação/Jurisprudência") e o VLM o reproduziu; não há garantia disso para um gráfico com rótulos ou uma figura com legenda embutida.

## Diretrizes Estáveis

- A serialização (Fase 3) emite a descrição que recebeu, com a marca de descrição; não tenta reclassificar a imagem pelo texto da descrição.
- `contem_texto` continua decidido na Fase 1 por detecção, nunca em branco (decisão do item 7 da Fase 1).
- Qualquer correção roteia a imagem a OCR **além** da descrição, ou no lugar dela, mas nunca descarta o que o VLM disse sem substituir por transcrição.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Detector da Fase 1 não vê texto estilizado (diagonal, colorido, sobre fundo texturizado) dentro de imagem | Só um documento mostra o padrão; não há medida de quantas imagens do corpus têm texto não detectado. Candidatos: rodar o detector no recorte da imagem em DPI maior; usar a descrição do VLM que afirma texto como sinal de auditoria |
| Devolver ao OCR a imagem cuja descrição afirma texto ("o texto está presente", "o texto diz") | É heurística sobre a saída de um modelo; precisa de medição antes de virar regra. Alternativa: segundo prompt ao VLM pedindo transcrição quando a primeira resposta relata texto |
| Marcar na serialização a descrição que relata texto (ex.: nota "a descrição menciona texto não transcrito") | Depende de reconhecer a afirmação no texto do modelo — mesma heurística acima |

## Não-Objetivos da Fase 3

- Transcrever imagem na serialização: a Fase 3 não roda ferramenta.
- Distinguir, no Markdown, descrição que relata texto de descrição que não relata.

## Gatilhos Futuros

- Outro documento real com texto em imagem não detectado (gráfico com rótulos, figura com legenda, carimbo com texto).
- Golden-file da Fase 3 em que o revisor humano encontre texto do documento presente só dentro de uma descrição de VLM.
- Medição da taxa de `contem_texto=False` com descrição que relata texto sobre um corpus maior.
- Mudança de detector ou de DPI de detecção na Fase 1 (reabre a medição).
