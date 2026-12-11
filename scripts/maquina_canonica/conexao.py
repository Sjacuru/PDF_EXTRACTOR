"""Unica forma correta de conectar via SSH na maquina canonica -- ponto
central para nao repetir (ou "esquecer") a logica de preferencia de rede em
cada script novo. Qualquer coisa que precise SSH/SFTP na maquina canonica
deve importar daqui, nunca reescrever `paramiko.SSHClient()` com IP fixo.

Sempre prefere a rede local (mais estavel; a rota publica teve quedas
consistentes em 2026-09-11, ver scripts/maquina_canonica/README.md) e autentica por chave, nunca por
senha (a senha em .env e so backup historico).

A porta SSH pode diferir entre as duas rotas: desde 2026-10-08 o roteador
expoe o SSH publico na 443 (a 22 deixou de responder de fora), enquanto na
rede local continua na 22. Cada rota le a sua em .env
(`MAQUINA_CANONICA_SSH_PORTA_LOCAL` / `MAQUINA_CANONICA_SSH_PORTA_PUBLICA`,
padrao 22) -- quem conecta nunca precisa saber qual rota foi escolhida.
"""

from __future__ import annotations

import socket
from pathlib import Path

import paramiko

RAIZ_PROJETO = Path(__file__).resolve().parents[2]
PORTA_SSH_PADRAO = 22


def carregar_env(caminho: Path = RAIZ_PROJETO / ".env") -> dict[str, str]:
    valores = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, _, valor = linha.partition("=")
        valores[chave.strip()] = valor.strip().strip('"')
    return valores


def host_alcancavel(ip: str, porta: int = PORTA_SSH_PADRAO, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((ip, porta), timeout=timeout):
            return True
    except OSError:
        return False


def _porta_ssh(env: dict[str, str], chave: str) -> int:
    return int(env.get(chave, PORTA_SSH_PADRAO))


def escolher_destino(env: dict[str, str] | None = None) -> tuple[str, int]:
    """(ip, porta SSH) da maquina canonica: rede local se alcancavel na
    porta local, senao rota publica na porta publica."""
    env = env or carregar_env()
    ip_local = env.get("MAQUINA_CANONICA_IP_LOCAL")
    porta_local = _porta_ssh(env, "MAQUINA_CANONICA_SSH_PORTA_LOCAL")
    if ip_local and host_alcancavel(ip_local, porta_local):
        return ip_local, porta_local
    return env["MAQUINA_CANONICA_IP_PUBLICO"], _porta_ssh(env, "MAQUINA_CANONICA_SSH_PORTA_PUBLICA")


def escolher_ip(env: dict[str, str] | None = None) -> str:
    """So o IP da rota escolhida -- para as URLs HTTP dos servidores de
    inferencia, cujas portas (8081/8082/8083) sao fixas e iguais nas duas
    rotas. Para SSH, usar `escolher_destino` ou `conectar`."""
    return escolher_destino(env)[0]


def conectar(env: dict[str, str] | None = None, timeout: float = 15.0) -> paramiko.SSHClient:
    """Conecta na maquina canonica: rede local se alcancavel, senao IP
    publico, cada rota na sua porta; sempre por chave. Devolve o cliente ja
    conectado -- quem chama e responsavel por fechar (`cliente.close()`)."""
    env = env or carregar_env()
    ip, porta = escolher_destino(env)
    usuario = env["MAQUINA_CANONICA_SSH_USER"]
    caminho_chave = Path(
        env.get("MAQUINA_CANONICA_SSH_KEY_PATH", "~/.ssh/pdf_extractor_maquina_canonica")
    ).expanduser()

    cliente = paramiko.SSHClient()
    cliente.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cliente.connect(ip, port=porta, username=usuario, key_filename=str(caminho_chave), timeout=timeout)
    return cliente


def rodar_comando(cliente: paramiko.SSHClient, comando: str) -> tuple[str, str, int]:
    """Roda um comando ja aberto na conexao e devolve (stdout, stderr, codigo)."""
    _, stdout, stderr = cliente.exec_command(comando)
    saida = stdout.read().decode("utf-8", errors="replace")
    codigo = stdout.channel.recv_exit_status()
    erro = stderr.read().decode("utf-8", errors="replace")
    return saida, erro, codigo


def enviar_e_rodar_script(
    cliente: paramiko.SSHClient, *scripts_locais: Path
) -> tuple[str, str, int]:
    """Sobe um ou mais .ps1 via SFTP para a pasta de scripts do projeto na
    maquina remota e roda o ULTIMO deles com `-File` (os anteriores, se
    houver, sao so dependencias como `comum.ps1`). Devolve (stdout, stderr,
    codigo) do script principal."""
    sftp = cliente.open_sftp()
    saida, _, _ = rodar_comando(cliente, 'powershell -NoProfile -Command "Write-Output $env:USERPROFILE"')
    userprofile = saida.strip()
    pasta_remota = f"{userprofile}\\pdf_extractor_scripts".replace("\\", "/")
    rodar_comando(cliente, f'powershell -NoProfile -Command "New-Item -ItemType Directory -Force -Path \'{pasta_remota}\' | Out-Null"')

    for script_local in scripts_locais:
        sftp.put(str(script_local), f"{pasta_remota}/{script_local.name}")
    sftp.close()

    caminho_remoto = f"{pasta_remota}/{scripts_locais[-1].name}".replace("/", "\\")
    comando = f'powershell -NoProfile -ExecutionPolicy Bypass -File "{caminho_remoto}"'
    return rodar_comando(cliente, comando)
