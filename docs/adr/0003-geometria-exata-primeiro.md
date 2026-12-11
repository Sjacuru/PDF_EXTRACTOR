Status: accepted

# Geometria exata primeiro: o modelo lê, a geometria nativa posiciona

A posição de todo objeto vem da introspecção nativa do PDF (PyMuPDF, em pontos) e nunca é reestimada por modelo onde o dado exato existe. Nesse sentido, quatro escolhas. O texto nativo vence a detecção visual, que fica registrada como conflito. O OCR de página inteira fornece texto e rótulos semânticos, enquanto o mapa da Fase 1 continua a verdade espacial (modo híbrido: a caixa estimada do OCR é trocada pela união exata dos objetos que ele lê). A tabela é reconstruída a partir dos traços vetoriais. A ordem de leitura é uma ordenação topológica sobre a geometria. Motivo: fidelidade acima de velocidade, e uma aproximação introduzida numa fase se propaga a todas as seguintes.

## Considered Options

- **OCR de página inteira puro**, aceitando a geometria estimada pelo VLM: jogaria fora a precisão de ponto que a Fase 1 produz.
- **OCR em modo bloco puro**: 4× mais lento na medição do gate do Ramo 3 da Fase 2, e sem rótulos semânticos, ordem de leitura nem headings.
- **Máscara em grade para a cobertura nativa**: erro de quantização que se propagaria à Fase 3.
- **Modelo ou heurística para tabela** (`TableRecPredictor` do Surya, `find_tables()` do PyMuPDF, Camelot): estimam por pixel ou por heurística coordenadas que já existem exatas.
- **Modelo ou constante de leiaute para a ordem de leitura** (LayoutReader; corte recursivo XY, que exige um limiar de vão escolhido à mão).

## Consequences

- A reconciliação da Fase 2 casa a caixa estimada do OCR com objetos exatos, e o viés sistemático dessa caixa pesa nas regras de casamento (DAN-0011).
- Tabela sem bordas desenhadas não é reconhecida como tabela (DAN-0004), e grupos vetoriais fundidos pela conectividade continuam um objeto só (DAN-0002, DAN-0003).
- Em documento cujo texto é glifo vetorial, todo o texto depende do OCR, mas a posição continua exata.
- Histórico e números: `docs/fases/fase1.md` > "Decisões fechadas (Fase 1 — Mapeamento Geométrico e Layout)"; `docs/fases/fase2.md` > "Decisão pós-validação: modo HÍBRIDO" e grill-me (ramos 1 e 4); `docs/fases/fase3.md` > "Grill-me da Fase 3" (Ramo 1).
