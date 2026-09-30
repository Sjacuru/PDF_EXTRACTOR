# Ativa o VLM de descricao de imagem (Qwen3.5-9B + mmproj) na porta 8081 na
# maquina canonica, parando qualquer outro llama-server em execucao antes
# (ver comum.ps1).
. "$PSScriptRoot\comum.ps1"

$Binario = "C:\Users\Laptop_5_0\Documents\llama-b8198-bin-win-cuda-13.1-x64\llama-server.exe"
$Modelo = "C:\Users\Laptop_5_0\Documents\models\Qwen3.5-9B\Qwen3.5-9B-Q6_K.gguf"
$Mmproj = "C:\Users\Laptop_5_0\Documents\models\Qwen3.5-9B\mmproj-F16.gguf"
# --image-min-tokens 1024: aviso do proprio llama-server para modelos
# Qwen-VL -- sem isso a acuracia em tarefas de grounding (localizar/contar
# elementos na imagem) degrada.
$Argumentos = "-m `"$Modelo`" --mmproj `"$Mmproj`" -c 8192 --image-min-tokens 1024 --flash-attn on --n-gpu-layers 99 --host 0.0.0.0 --port 8081 --alias Qwen3.5-VLM"
$NomeTarefa = "PDFExtractor_VLM_8081"
$Porta = 8081

Parar-LlamaServerExistente
Registrar-E-Iniciar-Tarefa -NomeTarefa $NomeTarefa -Binario $Binario -Argumentos $Argumentos

Write-Output "Aguardando VLM ficar saudavel na porta $Porta..."
if (Aguardar-Saude -Porta $Porta -TimeoutSegundos 90) {
    Write-Output "VLM_ATIVO"
} else {
    Write-Output "ERRO: VLM nao respondeu dentro do prazo"
    exit 1
}
