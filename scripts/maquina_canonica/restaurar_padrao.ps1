# Restaura o estado padrao da maquina canonica: gpt-oss-20b (Meme-GPT), o
# modelo de uso geral que ja rodava la antes deste projeto -- NAO faz parte
# da Fase 2 do PDF_Extractor. Existe so para devolver a maquina como estava
# depois de usar OCR ou VLM de descricao.
#
# Porta 8083 (nao 8080): a 8080 foi liberada de proposito para nao ficar
# atrelada a este servico auxiliar -- NAT do roteador atualizado para
# 8080->8080, 8081->8081, 8082->8082, 8083->8083, tudo 1:1, em 2026-09-11.
#
# Historico: este arquivo se chamava `ativar_ocr.ps1`, um nome errado -- o
# gpt-oss-20b nunca foi a ferramenta de OCR do projeto (essa e o Surya via
# `ativar_ocr.ps1` de verdade, ver esse arquivo). Renomeado ao perceber a
# confusao, antes que o nome errado se espalhasse para mais lugares.
. "$PSScriptRoot\comum.ps1"

$Binario = "C:\Users\Laptop_5_0\Documents\llama-b8198-bin-win-cuda-13.1-x64\llama-server.exe"
$Argumentos = "-m gpt-oss-20b-F16.gguf -c 32000 --flash-attn on --n-gpu-layers all --host 0.0.0.0 --port 8083 --no-mmap --main-gpu 0 --alias Meme-GPT"
$NomeTarefa = "PDFExtractor_GPTOSS_8083"
$Porta = 8083

Parar-LlamaServerExistente
Unregister-ScheduledTask -TaskName "PDFExtractor_GPTOSS_8080" -Confirm:$false -ErrorAction SilentlyContinue
Registrar-E-Iniciar-Tarefa -NomeTarefa $NomeTarefa -Binario $Binario -Argumentos $Argumentos

Write-Output "Aguardando gpt-oss-20b ficar saudavel na porta $Porta..."
if (Aguardar-Saude -Porta $Porta -TimeoutSegundos 150) {
    Write-Output "PADRAO_ATIVO"
} else {
    Write-Output "ERRO: gpt-oss-20b nao respondeu dentro do prazo"
    exit 1
}
