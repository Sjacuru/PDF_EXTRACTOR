"""Pacote pdf_extractor.

Interface pública do sistema (biblioteca importável, conforme decisão de
arquitetura registrada em CLAUDE.md > Decisões Estratégicas). Cada fase do
Módulo Piloto vive em seu próprio subpacote; a função pública
`extrair_para_markdown` será exposta aqui somente quando as três fases
(Mapeamento, Classificação/Roteamento, Reconstrução) estiverem implementadas
e aprovadas — antes disso, expor essa função criaria uma promessa de
interface que o pacote ainda não cumpre.
"""
