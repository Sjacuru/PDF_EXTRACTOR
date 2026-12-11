# Funcoes compartilhadas pelos scripts de alternancia de modelo da maquina
# canonica (RTX 5070 Ti, 16GB VRAM). Principio: um modelo de inferencia por
# vez na GPU -- gpt-oss-20b (~13,8GB) e o VLM de descricao nao cabem juntos,
# entao ativar um sempre para o outro primeiro. Ver docs/fases/fase2.md,
# "Forma de execucao da Fase 2".

function Parar-LlamaServerExistente {
    $processos = Get-Process -Name llama-server -ErrorAction SilentlyContinue
    if (-not $processos) {
        Write-Output "Nenhum llama-server rodando."
        return
    }
    foreach ($p in $processos) {
        Write-Output "Parando llama-server PID $($p.Id)..."
        Stop-Process -Id $p.Id -Force
    }
    Start-Sleep -Seconds 3
}

function Registrar-E-Iniciar-Tarefa {
    param(
        [string]$NomeTarefa,
        [string]$Binario,
        [string]$Argumentos
    )
    # Tarefa Agendada, nao Start-Process: um processo iniciado via
    # Start-Process dentro de um comando SSH fica preso ao job object da
    # sessao e e encerrado assim que a conexao fecha (achado real, validado
    # empiricamente -- o health check passava enquanto a sessao seguia
    # aberta e o processo sumia segundos depois de ela encerrar). Tarefa
    # Agendada roda fora desse job object e sobrevive a desconexao.
    Unregister-ScheduledTask -TaskName $NomeTarefa -Confirm:$false -ErrorAction SilentlyContinue
    $acao = New-ScheduledTaskAction -Execute $Binario -Argument $Argumentos -WorkingDirectory (Split-Path $Binario)
    $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
    Register-ScheduledTask -TaskName $NomeTarefa -Action $acao -Principal $principal -Settings $settings -Force | Out-Null
    Start-ScheduledTask -TaskName $NomeTarefa
}

function Obter-IPLocal {
    Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -like "192.168.*" -or $_.IPAddress -like "10.*" } |
        Select-Object -First 1 -ExpandProperty IPAddress
}

function Aguardar-Saude {
    param(
        [int]$Porta,
        [int]$TimeoutSegundos = 120
    )
    # Usa o IP da interface local, nunca 127.0.0.1: nesta maquina o
    # steamwebhelper.exe do Steam ja escuta em 127.0.0.1:8080 por conta
    # propria (coincidencia de porta, nada a ver com o nosso trabalho) e
    # rouba a requisicao de loopback, dando falso-negativo mesmo com o
    # llama-server correto no ar.
    $ip = Obter-IPLocal
    if (-not $ip) { $ip = "127.0.0.1" }
    $prazo = (Get-Date).AddSeconds($TimeoutSegundos)
    while ((Get-Date) -lt $prazo) {
        try {
            $r = Invoke-WebRequest -Uri "http://${ip}:$Porta/health" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
            if ($r.StatusCode -eq 200) { return $true }
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    return $false
}
