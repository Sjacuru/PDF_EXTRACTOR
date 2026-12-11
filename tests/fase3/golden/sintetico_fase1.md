*(Página 1)*

Página 1: Elementos Básicos

Este é um parágrafo de texto corrido nativo, usado para validar a extração de spans de texto selecionável diretamente do conteúdo do PDF, sem qualquer necessidade de OCR.

| L1C1 | L1C2 | L1C3 |
| --- | --- | --- |
| L2C1 | L2C2 | L2C3 |
| L3C1 | L3C2 | L3C3 |

*(texto extraído via OCR)*

TEXTO DENTRO DA IMAGEM

*(descrição de imagem gerada por VLM)*

uma imagem qualquer, sem texto legível

*(Página 2)*

Página 2: Sobreposições

<table>
<tr><td>L1C1</td><td colspan="2">L1C2</td><td colspan="2">L1C3</td><td colspan="2" rowspan="2"></td></tr>
<tr><td rowspan="2">L2C1</td><td colspan="2" rowspan="2">L2C2</td><td colspan="2"></td></tr>
<tr><td>L2C3</td><td></td><td rowspan="2"></td><td rowspan="2"></td></tr>
<tr><td rowspan="2">L3C1</td><td rowspan="2">L3C2</td><td></td><td></td><td></td></tr>
<tr><td></td><td>L3C3</td><td></td><td rowspan="2"></td><td rowspan="2"></td></tr>
<tr><td colspan="2" rowspan="2"></td><td colspan="2"></td><td></td></tr>
<tr><td colspan="2">L3C1</td><td colspan="2">L3C2</td><td>L3C3</td></tr>
</table>

L1C1 L1C2 L1C3

L2C1 L2C2 L2C3

*(descrição de imagem gerada por VLM)*

uma imagem qualquer, sem texto legível

Bloco de texto A, posicionado para que sua área se sobreponha parcialmente ao bloco de texto B abaixo. Bloco de texto B, sobrepondo parcialmente o bloco de texto A.
