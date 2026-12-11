Status: accepted

# `conteudo` em HTML normalizado como contrato entre a Fase 2 e a Fase 3

O campo `ObjetoGeometrico.conteudo` guarda HTML normalizado. Do OCR de página inteira vem o HTML dele (`<h2>`, `<ul>`, `<b>`, `<table>`, `<math>`…). O texto nativo vem embrulhado em `<p>` ou `<hN>`, com `<`, `>` e `&` escapados. A descrição do VLM vem como texto escapado dentro de `<p>`. Só a Fase 3 converte para Markdown. A tabela reconstruída pela grade chega estruturada (`EstruturaTabela`), nunca serializada. Motivo: um formato único para a Fase 3, que preserva negrito, títulos, listas e mescla de célula, e deixa a serialização (alinhamento, tabela continuada entre páginas, pipe-table ou HTML) para quem tem o contexto do documento inteiro.

## Considered Options

- **Markdown já na Fase 2**: cristalizaria o texto antes da ordem de leitura, da deduplicação de cabeçalho e da continuidade de tabela, e invadiria a fase de serialização.
- **Texto puro**: perderia a estrutura que o OCR devolve, como títulos, listas, negrito e a tabela que só ele leu.
- **Dois formatos convivendo** (texto puro do nativo, HTML do OCR): obrigaria a Fase 3 a tratar os dois em todo ponto.

## Consequences

- O texto nativo é escapado na entrada da reconciliação, uma vez, antes de qualquer tag (frente A3 da reabertura da Fase 2); conteúdo de outros produtores é escapado como texto.
- A Fase 3 tem um conversor próprio (`html_para_markdown`, `markdownify` com opções fixas), com escape e proteções medidos contra o HTML real.
- Comparar o texto do OCR com o texto nativo exige tirar tags e resolver entidades (`alinhamento_texto`).
- Histórico: `docs/fases/fase2.md` > "Anatomia da Fase 2 (aprovada)" e o ramo 7 do grill-me da Fase 2 (contrato de saída); `docs/fases/fase3.md` > "Grill-me da Fase 3" (Ramos 4 e 5) e item 7 da implementação.
