"""Fixtures compartilhadas entre os testes da Fase 3.

`det_predictor` espelha `tests/fase1/conftest.py` e `tests/fase2/conftest.py`
— conftest é resolvido por diretório — e serve aos golden-files do
orquestrador (item 11), que rodam a Fase 1 de verdade. Escopo de sessão
pelo mesmo motivo de lá: carregar o modelo do Surya é lento.
"""

import pytest
from surya.detection import DetectionPredictor

# Ativa, para todo teste da Fase 3, o isolamento de ambiente da Fase 2
# (fixture `autouse`): o orquestrador chama `classificar_e_extrair`, que
# altera a configuração global do Surya e, pela sentinela do llama.cpp, pode
# parar um servidor de pé (`fase2.descricao.configurar_ambiente_descricao`).
# Aqui, e não por import no módulo de teste, para um import removido não
# desligá-la em silêncio (achado da revisão do item 11).
from tests.fase2.apoio import isolar_ambiente_fase2  # noqa: E402, F401


@pytest.fixture(scope="session")
def det_predictor() -> DetectionPredictor:
    return DetectionPredictor()
