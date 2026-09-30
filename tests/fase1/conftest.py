"""Fixtures compartilhadas entre os testes da Fase 1.

`det_predictor` tem escopo de sessão (carregado uma única vez, reusado por
todos os testes) porque carregar o modelo do Surya é lento — recarregar a
cada teste tornaria a suíte impraticável.
"""

import pytest
from surya.detection import DetectionPredictor


@pytest.fixture(scope="session")
def det_predictor() -> DetectionPredictor:
    return DetectionPredictor()
