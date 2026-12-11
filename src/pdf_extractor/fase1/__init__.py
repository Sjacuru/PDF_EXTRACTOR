"""Fase 1 do Módulo Piloto: Mapeamento Geométrico e Layout.

Responsável por converter um PDF em um mapa geométrico por página: uma
lista de objetos detectados (texto, imagem, tabela nativa, vetor/gráfico),
cada um com sua posição exata e uma classificação preliminar. Combina
introspecção nativa do PDF (rápida, exata, sempre executada) com detecção
visual por modelo de layout (para preencher lacunas e resolver
ambiguidades).

Ver `docs/fases/fase1.md` > "Decisões fechadas (Fase 1 — Mapeamento
Geométrico e Layout)" para o histórico completo das decisões que fundamentam este
desenho.
"""
