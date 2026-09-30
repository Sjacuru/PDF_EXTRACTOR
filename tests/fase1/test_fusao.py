"""Testes de pdf_extractor.fase1.fusao.

Só objetos sintéticos (ObjetoGeometrico construídos à mão) — não precisa
de PDF nem do Surya de verdade, já que fusão só opera sobre listas de
objetos já extraídos por outras etapas.
"""

from pdf_extractor.fase1.fusao import fundir_nativo_e_visual
from pdf_extractor.fase1.modelos import BoundingBox, ObjetoGeometrico, Origem, TipoObjeto


def _nativo(tipo: TipoObjeto, bbox: BoundingBox, **kwargs) -> ObjetoGeometrico:
    return ObjetoGeometrico(bbox=bbox, tipo_preliminar=tipo, origem=Origem.NATIVO, **kwargs)


def _visual(bbox: BoundingBox) -> ObjetoGeometrico:
    return ObjetoGeometrico(bbox=bbox, tipo_preliminar=TipoObjeto.TEXTO_CORRIDO, origem=Origem.VISUAL)


def test_deteccao_sem_sobreposicao_vira_objeto_primario_novo() -> None:
    nativo = _nativo(TipoObjeto.TEXTO_CORRIDO, BoundingBox(0, 0, 100, 20))
    deteccao = _visual(BoundingBox(500, 500, 600, 520))  # longe de tudo

    resultado = fundir_nativo_e_visual([nativo], [deteccao])

    assert len(resultado) == 2
    assert deteccao in resultado
    assert nativo.conflitos == []


def test_deteccao_sobre_texto_nativo_vira_conflito_nao_duplica() -> None:
    nativo = _nativo(TipoObjeto.TEXTO_CORRIDO, BoundingBox(0, 0, 100, 20))
    deteccao = _visual(BoundingBox(10, 5, 90, 15))  # dentro do nativo

    resultado = fundir_nativo_e_visual([nativo], [deteccao])

    assert resultado == [nativo]  # nenhum objeto novo criado
    assert len(nativo.conflitos) == 1
    assert nativo.conflitos[0].bbox_alternativo == deteccao.bbox
    assert nativo.conflitos[0].origem_alternativa is Origem.VISUAL


def test_deteccao_sobre_imagem_nativa_marca_contem_texto_true() -> None:
    imagem = _nativo(TipoObjeto.IMAGEM, BoundingBox(0, 0, 200, 200), contem_texto=None)
    deteccao = _visual(BoundingBox(50, 50, 150, 70))  # dentro da imagem

    fundir_nativo_e_visual([imagem], [deteccao])

    assert imagem.contem_texto is True
    assert len(imagem.conflitos) == 1


def test_imagem_sem_nenhuma_sobreposicao_vira_contem_texto_false() -> None:
    imagem = _nativo(TipoObjeto.IMAGEM, BoundingBox(0, 0, 200, 200), contem_texto=None)

    fundir_nativo_e_visual([imagem], [])  # nenhuma detecção visual

    assert imagem.contem_texto is False


def test_deteccao_que_atravessa_dois_objetos_nativos_gera_conflito_nos_dois() -> None:
    nativo_a = _nativo(TipoObjeto.TEXTO_CORRIDO, BoundingBox(0, 0, 60, 20))
    nativo_b = _nativo(TipoObjeto.TEXTO_CORRIDO, BoundingBox(55, 0, 120, 20))  # vizinho, quase colado
    deteccao = _visual(BoundingBox(30, 5, 90, 15))  # cruza os dois

    fundir_nativo_e_visual([nativo_a, nativo_b], [deteccao])

    assert len(nativo_a.conflitos) == 1
    assert len(nativo_b.conflitos) == 1


def test_lista_de_nativos_vazia_todas_deteccoes_viram_primarias() -> None:
    deteccao_1 = _visual(BoundingBox(0, 0, 50, 20))
    deteccao_2 = _visual(BoundingBox(100, 100, 150, 120))

    resultado = fundir_nativo_e_visual([], [deteccao_1, deteccao_2])

    assert resultado == [deteccao_1, deteccao_2]


def test_lista_de_deteccoes_vazia_nativos_voltam_inalterados() -> None:
    nativo = _nativo(TipoObjeto.TEXTO_CORRIDO, BoundingBox(0, 0, 100, 20))

    resultado = fundir_nativo_e_visual([nativo], [])

    assert resultado == [nativo]
    assert nativo.conflitos == []


def test_texto_corrido_nao_ganha_contem_texto_mesmo_com_conflito() -> None:
    """Reforça a invariante do próprio modelo: contem_texto só existe em
    objetos IMAGEM — a fusão não deve tentar setá-lo em outros tipos."""
    nativo = _nativo(TipoObjeto.TEXTO_CORRIDO, BoundingBox(0, 0, 100, 20))
    deteccao = _visual(BoundingBox(10, 5, 90, 15))

    fundir_nativo_e_visual([nativo], [deteccao])

    assert nativo.contem_texto is None
