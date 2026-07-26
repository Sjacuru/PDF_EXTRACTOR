"""Teste de fumaça do gerador de PDF sintético.

Verifica que o gerador produz um arquivo PDF válido com a estrutura básica
esperada (contagem de páginas, imagens, presença de texto e desenhos
vetoriais). Não valida bbox exata de cada elemento — isso é feito pelos
testes de introspecção nativa da Fase 1, que ainda não existem; este teste
só garante que a fixture em si está íntegra e consistente com as
constantes `ELEMENTOS_PAGINA_1`/`ELEMENTOS_PAGINA_2` que ela expõe.
"""

from pathlib import Path

import fitz

from tests.fixtures.gerar_pdf_sintetico import (
    ELEMENTOS_PAGINA_1,
    ELEMENTOS_PAGINA_2,
    TAMANHO_PAGINA,
    gerar_pdf_sintetico,
)


def test_pdf_gerado_tem_duas_paginas_no_tamanho_esperado(tmp_path: Path) -> None:
    caminho = gerar_pdf_sintetico(tmp_path / "sintetico.pdf")

    documento = fitz.open(caminho)
    try:
        assert documento.page_count == 2
        for pagina in documento:
            assert (pagina.rect.width, pagina.rect.height) == TAMANHO_PAGINA
    finally:
        documento.close()


def test_pagina_1_tem_duas_imagens_e_uma_grade_de_tabela(tmp_path: Path) -> None:
    caminho = gerar_pdf_sintetico(tmp_path / "sintetico.pdf")

    documento = fitz.open(caminho)
    try:
        pagina1 = documento[0]
        assert len(pagina1.get_images()) == 2  # decorativa + com texto
        assert len(pagina1.get_drawings()) == 8  # grade 3x3 = 4 linhas + 4 colunas
        assert len(pagina1.get_text().strip()) > 0
    finally:
        documento.close()


def test_pagina_2_tem_duas_tabelas_e_duas_imagens_sobrepostas(tmp_path: Path) -> None:
    caminho = gerar_pdf_sintetico(tmp_path / "sintetico.pdf")

    documento = fitz.open(caminho)
    try:
        pagina2 = documento[1]
        assert len(pagina2.get_images()) == 2  # imagem A + imagem B
        assert len(pagina2.get_drawings()) == 16  # duas grades 3x3 = 8 + 8
    finally:
        documento.close()


def test_elementos_esperados_tem_bbox_dentro_dos_limites_da_pagina() -> None:
    largura, altura = TAMANHO_PAGINA
    for elemento in (*ELEMENTOS_PAGINA_1, *ELEMENTOS_PAGINA_2):
        x0, y0, x1, y1 = elemento.bbox
        assert 0.0 <= x0 < x1 <= largura, elemento
        assert 0.0 <= y0 < y1 <= altura, elemento


def test_pares_sobrepostos_da_pagina_2_realmente_se_sobrepoem() -> None:
    tabela_a, tabela_b, imagem_a, imagem_b, texto_a, texto_b = ELEMENTOS_PAGINA_2

    for primeiro, segundo in ((tabela_a, tabela_b), (imagem_a, imagem_b), (texto_a, texto_b)):
        retangulo_primeiro = fitz.Rect(*primeiro.bbox)
        retangulo_segundo = fitz.Rect(*segundo.bbox)
        intersecao = retangulo_primeiro & retangulo_segundo
        assert not intersecao.is_empty, (primeiro, segundo)
