"""Utilitários compartilhados entre os testes da Fase 2 — não é um módulo
de teste em si (sem prefixo `test_`, o pytest não tenta coletar daqui).
Espelha `tests/fase1/apoio.py`, mas mostra os campos que a Fase 2 preenche.
"""

from pdf_extractor.fase1.modelos import ObjetoGeometrico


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
