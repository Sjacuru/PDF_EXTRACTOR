Status: accepted

# Execução 100% local/offline (local-first)

Todo o pipeline de extração roda offline, com motores de processamento locais; nenhum documento (nem fragmento dele) é enviado a serviços externos. Os motores (OCR, parsers, rasterização) são tratados como adaptadores plugáveis pelo roteador, de modo que um adaptador de nuvem possa ser adicionado no futuro sem retrabalho estrutural. Motivo: os documentos processados podem ser institucionais/sensíveis, e local-first garante privacidade, custo zero por página e independência de rede.

## Consequences

- Aceita-se o teto de qualidade dos motores de OCR locais (Tesseract, PaddleOCR etc.) em vez da precisão superior de APIs de nuvem.
- A seleção dinâmica de ferramentas (Fase 2 do módulo de PDF) só considera candidatos executáveis offline.
