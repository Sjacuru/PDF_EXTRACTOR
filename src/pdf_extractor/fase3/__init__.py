"""Fase 3 do Módulo Piloto: Reconstrução Espacial e Serialização Semântica.

Recebe o mapa da Fase 2 — uma lista de `ObjetoGeometrico` por página, já
com proveniência decidida, conteúdo em HTML, estrutura de tabela e falhas
registradas — e o transforma no Markdown final: decide a ordem de leitura,
trata o que se repete entre páginas e serializa cada objeto conforme o seu
tipo.

Três características do desenho, todas resultado do grill-me:

- **Duas escalas de passada.** Parte das decisões só existe olhando o
  documento inteiro (cabeçalho/rodapé repetido, tamanho de fonte do corpo,
  tabela que continua na página seguinte); a ordem de leitura é decidida
  página a página.

- **Ordem de leitura por relação entre pares, sem constante de leiaute.**
  A precedência entre dois objetos sai só da geometria exata que a Fase 1
  já produziu; nenhum "vão mínimo" entre colunas é calibrado.

- **Nada some em silêncio.** Falha de extração, conteúdo vindo de OCR,
  descrição de imagem e bloco deduplicado aparecem marcados no Markdown.

Ver `docs/fases/fase3.md` > "Grill-me da Fase 3" e "Anatomia e Fluxo da Fase 3" para as
decisões e a pesquisa que as fundamentou.
"""
