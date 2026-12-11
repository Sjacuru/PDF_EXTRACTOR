"""Fase 2 do Módulo Piloto: Classificação e Seleção Dinâmica de Ferramentas.

Recebe o mapa geométrico da Fase 1 e decide, para cada objeto, qual
ferramenta de baixo nível extrai seu conteúdo: OCR para o que é texto
desenhado, parser de tabela para grade vetorial, VLM para imagem sem
texto. Depois executa essas ferramentas e devolve o mesmo mapa, agora
com conteúdo preenchido.

Duas características do desenho, ambas resultado do grill-me:

- **Execução agrupada por ferramenta, não objeto a objeto.** O
  `llama-server` serve um modelo por processo e dois VLMs simultâneos não
  cabem na máquina de desenvolvimento; então a fase classifica tudo,
  agrupa por ferramenta e executa em passadas — um modelo na memória por
  vez.

- **Modo híbrido.** O OCR de página inteira fornece o texto e os rótulos
  semânticos; o mapa da Fase 1 continua sendo a verdade espacial. A
  reconciliação entre os dois usa a mesma fusão espacial já testada na
  Fase 1, e a bbox estimada pelo modelo é ajustada para a união exata dos
  objetos nativos que ela contém.

Ver `docs/fases/fase2.md` > "Grill-me da Fase 2" para as decisões e a validação
empírica que as fundamentou.
"""
