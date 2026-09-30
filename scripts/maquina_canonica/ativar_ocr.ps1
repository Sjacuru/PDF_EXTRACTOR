# Ativa o OCR de pagina inteira (item 4, Surya via `surya-2.gguf`) na porta
# 8082 na maquina canonica, parando qualquer outro llama-server em execucao
# antes (ver comum.ps1).
#
# Alias "datalab-to/surya-ocr-2" tem que bater com o valor default de
# settings.SURYA_MODEL_CHECKPOINT que RecognitionPredictor usa quando
# ninguem sobrescreve (diferente da descricao/VLM, que precisa de override
# explicito no lado do chamador -- aqui o default local ja e este).
. "$PSScriptRoot\comum.ps1"

$Binario = "C:\Users\Laptop_5_0\Documents\llama-b8198-bin-win-cuda-13.1-x64\llama-server.exe"
$Modelo = "C:\Users\Laptop_5_0\Documents\models\surya-ocr-2\surya-2.gguf"
$Mmproj = "C:\Users\Laptop_5_0\Documents\models\surya-ocr-2\surya-2-mmproj.gguf"
$Argumentos = "-m `"$Modelo`" --mmproj `"$Mmproj`" -c 16384 --image-min-tokens 1024 --flash-attn on --n-gpu-layers 99 --host 0.0.0.0 --port 8082 --alias datalab-to/surya-ocr-2"
$NomeTarefa = "PDFExtractor_OCR_8082"
$Porta = 8082

Parar-LlamaServerExistente
Registrar-E-Iniciar-Tarefa -NomeTarefa $NomeTarefa -Binario $Binario -Argumentos $Argumentos

Write-Output "Aguardando OCR ficar saudavel na porta $Porta..."
if (Aguardar-Saude -Porta $Porta -TimeoutSegundos 150) {
    Write-Output "OCR_ATIVO"
} else {
    Write-Output "ERRO: OCR nao respondeu dentro do prazo"
    exit 1
}
