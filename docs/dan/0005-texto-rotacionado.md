# DAN-0005 — Fase 1/2: Texto Rotacionado (polígono do Surya descartado)

**Status:** Active
**ADR Relacionado:** nenhum
**Última atualização:** 2026-09-10

## Contexto

O enum `TipoObjeto` nasceu com um valor `TEXTO_ORIENTACAO_ATIPICA` que nenhum código jamais produziu. Ao investigar por quê, durante o grill-me da Fase 2, a causa apareceu uma camada acima do rótulo faltante:

O detector do Surya devolve `PolygonBox`, que carrega um **polígono de 4 cantos livres** — capaz, portanto, de representar texto rotacionado. `PolygonBox.bbox` é uma envolvente alinhada aos eixos *derivada* desse polígono. Em `deteccao_visual.py` lemos `deteccao.bbox` e **descartamos o polígono**. A informação de rotação é perdida na Fase 1; a Fase 2 não teria de onde tirá-la nem que quisesse.

O valor órfão foi removido do enum (proibição explícita de placeholders no CLAUDE.md — valor que nenhum código pode emitir é fantasia de implementação). Este DAN existe para preservar o achado: sem ele, quem for adicionar suporte a rotação procuraria no lugar errado, porque a causa está na Fase 1, não onde o rótulo faltava.

## Efeito colateral (pior que rótulo faltante)

Texto rotacionado não fica apenas sem tipo — sua geometria fica **errada**. Um carimbo diagonal de 45° vira uma caixa alinhada aos eixos muito maior que o texto real, inflando a cobertura nativa e gerando conflitos espúrios com tudo em volta.

## Diretrizes Estáveis

- `deteccao_visual.py` continua consumindo `PolygonBox.bbox`; nenhum campo de polígono é adicionado ao modelo de dados nesta versão.
- Nenhuma detecção ou tratamento de orientação atípica em Fase 1 ou Fase 2.

## Restrições Conhecidas

- Limitação documentada na docstring de `TipoObjeto` (`modelos.py`).
- Diferente do DAN-0004, aqui a detecção **pode** ser adiada junto com a correção: a falha é ruidosa, não silenciosa — um objeto desproporcionalmente grande com dezenas de conflitos salta aos olhos no relatório de auditoria por documento que a Fase 1 já produz.

## Áreas de Complexidade Adiadas

| Problema adiado | Motivo do adiamento |
|---|---|
| Preservar o polígono de 4 cantos no modelo de dados (novo campo em `ObjetoGeometrico`, ou `BoundingBox` virando polígono) | Zero evidência no corpus. Custo real: mexer em fase concluída e regerar golden-file. |
| Roteamento de texto rotacionado para OCR com correção de ângulo | Depende do anterior. |

## Não-Objetivos da Fase Atual

- Reabrir a Fase 1 para preservar geometria de polígono.
- Qualquer heurística de detecção de rotação.

## Gatilhos Futuros

- **Primeiro documento-alvo com texto rotacionado.** Verificação feita em 2026-08-08 sobre todo o corpus atual (`docs/Testes_PDF/`) via campo `dir` de `get_text("dict")`: **2242 linhas de texto nativo no manual de 48 páginas, 36 no sintético, todas em `dir=(1.0, 0.0)` — nenhuma rotacionada.** (O PDF de 5 páginas não tem texto nativo, então não entra nessa contagem; sua rotação só apareceria via polígono do Surya, hoje descartado.)
- **Objeto anomalamente grande com excesso de conflitos** no relatório de auditoria — sintoma provável de polígono rotacionado achatado em caixa alinhada.
- **Ao reabrir:** começar preservando o polígono na saída de `deteccao_visual.py`, antes de qualquer lógica de classificação — sem esse dado, nada mais é possível.

**Evidência real, 2026-09-10 (gatilho aparenta ter disparado, ainda não diagnosticado).** Validação de ponta a ponta do pipeline completo (itens 1–6 da Fase 2) contra as 5 páginas de `Cinco_Pag_teste_inicial..pdf` — com **detecção visual real** rodando, não o atalho `visuais=[]` de validações anteriores — encontrou um elemento gráfico recorrente ("O que diz a... Legislação/Jurisprudência", texto laranja **disposto diagonalmente** sobre aspas decorativas, repetido 5× no documento) classificado como `contem_texto=False` em todas as ocorrências, apesar de ter texto genuinamente legível — o VLM de descrição, ao receber o recorte, relatou a contradição explicitamente em vez de simplesmente descrever a imagem como pedido. Consistente com a hipótese central deste DAN (texto rotacionado perde geometria ao virar bbox alinhada, podendo não registrar conflito com a imagem). **Não confirma causa raiz**: não foi investigado se o detector (a) nunca encontrou o texto diagonal, ou (b) encontrou e a conversão para bbox descartou a sobreposição — as duas produzem o mesmo sintoma. Ver `docs/validacao/fase2-pipeline-completo-5paginas.md` para o artefato completo. Reabertura formal (preservar polígono) ainda não decidida — este achado é insumo para quando ela for avaliada, não gatilho automático de execução.
