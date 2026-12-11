"""Utilitários compartilhados entre os testes da Fase 2 — não é um módulo
de teste em si (sem prefixo `test_`, o pytest não tenta coletar daqui).
Espelha `tests/fase1/apoio.py`, mas mostra os campos que a Fase 2 preenche.

Também guarda os backends falsos de OCR e de VLM e o isolamento de ambiente
que o golden-file da Fase 2 usa, para os testes do orquestrador da Fase 3
(item 11) reutilizarem: `classificar_e_extrair` configura o ambiente do
Surya e do llama.cpp mesmo com os modelos passados — e
`configurar_ambiente_descricao` para um servidor llama.cpp que encontre de
pé —, então todo teste que chama a Fase 2 precisa de `isolar_ambiente_fase2`.
O módulo de teste que importa a fixture a ativa (é `autouse`); quem importa
só `renderizar_resumo_fase2_md` não.
"""

from __future__ import annotations

import os

import pytest
import surya.recognition as _surya_recognition_module
from surya.inference.schema import BatchOutputItem
from surya.recognition.schema import BlockOCRResult, PageOCRResult
from surya.settings import settings

import pdf_extractor.fase2.descricao as descricao_module
import pdf_extractor.fase2.ocr as ocr_module
from pdf_extractor.modelos import ObjetoGeometrico, TipoObjeto


def renderizar_resumo_fase2_md(nome_documento: str, paginas: list[list[ObjetoGeometrico]]) -> str:
    """Lista os objetos finais de cada página, ordenados por posição só
    para leitura humana — NÃO é a linearização real (Fase 3, ainda não
    implementada). Mostra proveniência, rótulo semântico, contadores de
    absorção, estrutura de tabela (resumida) e falhas — os campos que a
    Fase 2 é responsável por decidir.
    """
    partes = [
        f"# {nome_documento}\n",
        "\nGerado por teste automatizado — listagem crua dos objetos finais "
        "da Fase 2, só ordenada por posição para leitura. Não é a "
        "linearização real (Fase 3, ainda não implementada).\n",
    ]
    for indice, objetos in enumerate(paginas):
        partes.append(f"\n## Página {indice + 1} ({len(objetos)} objetos)\n")
        partes.append(
            "\n| Tipo | BBox (pt) | Proveniência | Rótulo | Absorvidos | Tabela | Conteúdo | Falhas |"
        )
        partes.append("|---|---|---|---|---|---|---|---|")
        for objeto in sorted(objetos, key=lambda o: (round(o.bbox.y0), round(o.bbox.x0))):
            bbox = objeto.bbox
            bbox_fmt = f"({bbox.x0:.0f}, {bbox.y0:.0f}, {bbox.x1:.0f}, {bbox.y1:.0f})"
            proveniencia = objeto.proveniencia.value if objeto.proveniencia else "None"
            absorvidos = objeto.glifos_absorvidos + objeto.imagens_absorvidas
            tabela = (
                f"{objeto.estrutura_tabela.n_linhas}x{objeto.estrutura_tabela.n_colunas}"
                if objeto.estrutura_tabela
                else ""
            )
            conteudo = (objeto.conteudo or "").replace("\n", " ")[:60]
            falhas = ",".join(f.tipo.value for f in objeto.falhas)
            partes.append(
                f"| {objeto.tipo_preliminar.value} | {bbox_fmt} | {proveniencia} | "
                f"{objeto.rotulo_semantico or ''} | {absorvidos} | {tabela} | {conteudo} | {falhas} |"
            )
    return "\n".join(partes)


# --- isolamento de ambiente (combina test_ocr.py + test_descricao.py) -------


@pytest.fixture(autouse=True)
def isolar_ambiente_fase2(tmp_path, monkeypatch):
    monkeypatch.setattr(descricao_module, "_SENTINELA_LLAMACPP", tmp_path / "llamacpp_server.json")

    campos = [
        "LLAMA_CPP_NGL",
        "LLAMA_CPP_NO_MMPROJ_OFFLOAD",
        "LLAMA_CPP_EXTRA_ARGS",
        "SURYA_INFERENCE_PARALLEL",
        "SURYA_INFERENCE_BACKEND",
        "SURYA_INFERENCE_KEEP_ALIVE",
        "SURYA_FULLPAGE_REGEN",
        "SURYA_MODEL_CHECKPOINT",
        "SURYA_GGUF_REPO",
        "SURYA_GGUF_MODEL_FILE",
        "SURYA_GGUF_MMPROJ_FILE",
    ]
    valores_originais = {campo: getattr(settings, campo) for campo in campos}
    rodadas_originais = _surya_recognition_module._REGEN_ROUNDS
    ocr_configurado_original = ocr_module._ambiente_configurado
    descricao_configurado_original = descricao_module._ambiente_configurado
    ngl_env_original = os.environ.get("PDF_EXTRACTOR_LLAMA_NGL")

    ocr_module._ambiente_configurado = False
    descricao_module._ambiente_configurado = False
    os.environ.pop("PDF_EXTRACTOR_LLAMA_NGL", None)

    yield

    for campo, valor in valores_originais.items():
        setattr(settings, campo, valor)
    _surya_recognition_module._REGEN_ROUNDS = rodadas_originais
    ocr_module._ambiente_configurado = ocr_configurado_original
    descricao_module._ambiente_configurado = descricao_configurado_original
    if ngl_env_original is None:
        os.environ.pop("PDF_EXTRACTOR_LLAMA_NGL", None)
    else:
        os.environ["PDF_EXTRACTOR_LLAMA_NGL"] = ngl_env_original


# --- backends falsos -----------------------------------------------------------


def ocr_perfeito_por_pagina(
    paginas: list[list[ObjetoGeometrico]], texto_desenhado: dict[int, str] | None = None
) -> dict[int, str]:
    """HTML que um OCR perfeito devolveria para cada página: o texto nativo
    da página, num bloco só, mais o texto desenhado em pixels que só o OCR
    consegue ler (`texto_desenhado`, por índice de página — no sintético da
    Fase 1, o que `gerar_pdf_sintetico` desenha na imagem com texto da
    página 1)."""
    html_por_pagina = {}
    for numero, objetos in enumerate(paginas):
        textos = [o.conteudo for o in objetos if o.tipo_preliminar is TipoObjeto.TEXTO_CORRIDO and o.conteudo]
        if texto_desenhado and numero in texto_desenhado:
            textos.append(texto_desenhado[numero])
        html_por_pagina[numero] = "<p>" + " ".join(textos) + "</p>"
    return html_por_pagina


class FalsoRecognitionPredictor:
    """Devolve um único bloco "Text" cobrindo a página inteira (bbox grande
    o bastante para qualquer tamanho de página do corpus de teste) — assim
    qualquer objeto `ABSORVIDO_OCR` real da página é coberto, sem precisar
    prever bboxes de segmentação que só um modelo real produziria. O texto
    do bloco vem de `html_por_pagina`; sem ele, um texto fixo por página."""

    def __init__(self, html_por_pagina: dict[int, str] | None = None) -> None:
        self._html_por_pagina = html_por_pagina or {}
        self.chamadas = 0

    def __call__(self, images, full_page=None):
        pagina_atual = self.chamadas
        self.chamadas += 1
        html = self._html_por_pagina.get(pagina_atual, f"<p>OCR simulado da pagina {pagina_atual}</p>")
        bloco = BlockOCRResult(
            polygon=[0, 0, 3000, 3400], label="Text", reading_order=0, html=html, skipped=False, error=False
        )
        return [PageOCRResult(blocks=[bloco], image_bbox=[0, 0, 3000, 3400])]


class FalsoBackendDescricao:
    def __init__(self, texto: str = "uma descrição qualquer") -> None:
        self._texto = texto
        self.batches_recebidos: list[list] = []

    def generate(self, batch):
        self.batches_recebidos.append(batch)
        return [BatchOutputItem(raw=self._texto, token_count=5, error=False) for _ in batch]
