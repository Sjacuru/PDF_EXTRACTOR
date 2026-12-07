# DAN-0009 — Fase 2: OCR de Página Inteira que Omite uma Região da Página

**Status:** Active
**ADR Relacionado:** (nenhum)
**Última atualização:** 2026-11-16

## Contexto

Na validação do item 5 da Fase 3 (ordem de leitura, 2026-10-10) o pipeline rodou pela primeira vez sobre o Diário Oficial de teste (`docs/Testes_PDF/DO_paginas_teste.pdf`: 5 páginas, texto todo em glifo vetorial, duas colunas densas). Na página 3, o OCR de página inteira (Surya, `surya-2.gguf` na máquina canônica, GPU) devolveu 30 blocos cobrindo só a coluna esquerda e a faixa inferior; **a coluna direita inteira** — uma seção com dezenas de portarias, x 309–575 pt, y 145–571 pt — não recebeu bloco nenhum. Repetido na mesma página: 31 blocos, de novo sem a coluna. É determinístico, não variância de amostragem. As rodadas de regeneração do pacote (`SURYA_FULLPAGE_REGEN`, capadas em 2) rodaram — 394 s e 285 s de OCR, contra 25–95 s nas outras páginas — e não trouxeram a coluna: para o pacote, a página "teve sucesso". Na página 4, de leiaute igual, o mesmo OCR devolveu 90 blocos cobrindo as duas colunas.

**Não reproduzido em 2026-11-16.** O OCR da mesma página, rodado na máquina canônica com a configuração de produção (`scripts/coletar_ocr_real.py`, saída em `docs/validacao/ocr_real/do.json`), voltou com 67 blocos cobrindo as duas colunas, 0 falhas, numa passada só (318 s, nenhuma mensagem de regeneração do Surya). O "determinístico" acima vinha de duas rodadas iguais no mesmo dia; a causa da diferença — variância do modelo ou do servidor, ou a configuração daquela rodada, que se perdeu com o protótipo — não está determinada. A omissão continua possível: o contrato do pacote não a distingue de sucesso.

## O que acontece hoje

A reconciliação (item 5 da Fase 2) marca cada grupo de glifos roteado ao OCR e sem bloco por cima como falha `VAZIO`: **250 falhas numa página**, uma por palavra. É visível, não silencioso — o Ramo 7 da Fase 3 emite um marcador por falha —, mas uma coluna inteira de marcadores é saída inútil para quem lê. Efeito colateral medido: a ordenação da página sobe de dezenas para 282 nós (3 s, 103 ciclos rompidos entre os tocos), sem prejuízo para a ordem dos 26 blocos que existem.

## Diretrizes Estáveis

- Falha de cobertura do OCR continua registrada por objeto (`TipoFalha.VAZIO`), nunca escondida.
- A correção, quando vier, é camada nossa sobre o pacote: o Surya já cai para modo bloco quando a página inteira falha (loop ou vazio), mas não quando ela "tem sucesso" faltando uma região — o contrato de erro do motor já tinha se mostrado pouco confiável no gate do Ramo 3 (loop de repetição entregue como sucesso).

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Fallback em modo bloco para aglomerados de objetos `ABSORVIDO_OCR` sem bloco cobrindo — o Surya reconhece por `bboxes`, e o item 4 da Fase 2 mediu ~17 s por bloco em CPU (bem menos na GPU da máquina canônica) | Exige rodadas na máquina canônica para medir custo e qualidade; "aglomerado" precisa de definição sem constante de leiaute (candidato: as detecções do Surya da Fase 1, que já são caixas de linha, agrupadas por conectividade). **Decisão do usuário (2026-10-21): depois da Fase 3** |
| Detectar a omissão antes da reconciliação — comparar a área das detecções de texto da Fase 1 com a área coberta pelos blocos do OCR | Mesma medição; útil como sinal de auditoria mesmo sem o fallback |

## Não-Objetivos da Fase 3

- Compensar a omissão na ordem de leitura ou na serialização: a Fase 3 recebe os tocos de falha e os emite onde estão.

## Gatilhos Futuros

- **Fim da Fase 3** (primeiro golden-file aprovado): reabrir o item 4/5 da Fase 2 com o fallback em modo bloco.
- **Qualquer outra página real** com dezenas de falhas `VAZIO` contíguas.
- **Ao reabrir:** medir primeiro na máquina canônica quanto custa o modo bloco só sobre a região omitida, e só então decidir entre fallback automático e sinal de auditoria.
