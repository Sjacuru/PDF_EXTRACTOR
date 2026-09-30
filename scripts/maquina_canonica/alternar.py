"""Alterna qual modelo esta ativo na maquina canonica (RTX 5070 Ti): so um
cabe na VRAM por vez, entao "ativar" um sempre para o outro primeiro (ver
comum.ps1). Uso:

    uv run scripts/maquina_canonica/alternar.py ocr
    uv run scripts/maquina_canonica/alternar.py vlm
    uv run scripts/maquina_canonica/alternar.py padrao

Credenciais e IPs vem do .env na raiz do projeto (nunca hardcoded aqui).
Conexao SSH sempre via `conexao.py` -- nao reescrever essa logica aqui.
"""

import argparse
import sys
from pathlib import Path

from conexao import conectar, enviar_e_rodar_script

PASTA_SCRIPT = Path(__file__).resolve().parent

SCRIPTS_POR_ALVO = {
    "ocr": "ativar_ocr.ps1",
    "vlm": "ativar_vlm.ps1",
    "padrao": "restaurar_padrao.ps1",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("alvo", choices=sorted(SCRIPTS_POR_ALVO))
    args = parser.parse_args()

    cliente = conectar()
    try:
        saida, erro, codigo = enviar_e_rodar_script(
            cliente,
            PASTA_SCRIPT / "comum.ps1",
            PASTA_SCRIPT / SCRIPTS_POR_ALVO[args.alvo],
        )
    finally:
        cliente.close()

    print(saida)
    if erro.strip():
        print(erro, file=sys.stderr)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
