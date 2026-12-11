"""Pacote pdf_extractor.

Interface pública do sistema (biblioteca importável, conforme decisão de
arquitetura registrada em CLAUDE.md > Decisões Estratégicas):

    from pdf_extractor import extrair_para_markdown

    resultado = extrair_para_markdown("documento.pdf")
    resultado.markdown   # o texto
    resultado.falhas     # tupla de FalhaRegistrada

Cada fase do Módulo Piloto vive em seu próprio subpacote. A função pública
foi exposta aqui com o item 11 da Fase 3 (orquestrador), quando as três
fases ficaram implementadas — como este pacote prometia.

A exportação é tardia (`__getattr__` no nível do módulo, PEP 562): o
orquestrador da Fase 3 só é importado quando o nome é pedido. Importá-lo
aqui de imediato faria todo `import pdf_extractor.fase1...` carregar a
Fase 3 — a fase anterior dependeria da seguinte, o que os testes de
direção de dependência proíbem (`tests/fase3/test_modelos.py`) —, e
qualquer uso do modelo de dados pagaria a importação do Surya.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

__all__ = ["ResultadoExtracao", "extrair_para_markdown"]

if TYPE_CHECKING:
    from pdf_extractor.fase3.modelos import ResultadoExtracao
    from pdf_extractor.fase3.orquestrador import extrair_para_markdown


def __getattr__(nome: str) -> Any:
    if nome == "extrair_para_markdown":
        from pdf_extractor.fase3.orquestrador import extrair_para_markdown

        return extrair_para_markdown
    if nome == "ResultadoExtracao":
        from pdf_extractor.fase3.modelos import ResultadoExtracao

        return ResultadoExtracao
    raise AttributeError(f"module 'pdf_extractor' has no attribute {nome!r}")
