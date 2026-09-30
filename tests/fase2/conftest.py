"""Fixtures compartilhadas entre os testes da Fase 2.

`det_predictor` espelha `tests/fase1/conftest.py` — precisa da própria
cópia porque conftest é resolvido por diretório, não compartilhado entre
`tests/fase1/` e `tests/fase2/` automaticamente. Escopo de sessão pelo
mesmo motivo de lá: carregar o modelo do Surya é lento.
"""

import pytest
from surya.detection import DetectionPredictor


@pytest.fixture(scope="session")
def det_predictor() -> DetectionPredictor:
    return DetectionPredictor()
