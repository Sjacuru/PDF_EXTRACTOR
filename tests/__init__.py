"""Pacote de testes do pdf-extractor.

Um __init__.py em cada diretório de teste (aqui, tests/fixtures,
tests/fase1) transforma cada um em um pacote Python regular, para que
módulos de teste possam se importar entre si via `from tests.fixtures...
import ...` de forma estável, independente de como o pytest é invocado.
"""
