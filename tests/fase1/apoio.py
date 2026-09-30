"""Utilitários compartilhados entre os testes da Fase 1 — não é um módulo
de teste em si (sem prefixo `test_`, o pytest não tenta coletar daqui).
"""

from pdf_extractor.fase1.modelos import ObjetoGeometrico


def renderizar_resumo_md(nome_documento: str, paginas: list[list[ObjetoGeometrico]]) -> str:
    """Lista os objetos de cada página, ordenados por posição só para
    facilitar a leitura humana — NÃO é a linearização real (isso é Fase 3,
    ainda não implementada). Mostra origem (nativo/visual) e quantidade de
    conflitos registrados, além do que já existia (tipo, bbox,
    contém_texto, conteúdo) — relevante a partir do item 7 (fusão), quando
    a lista de objetos deixa de ser só nativa.
    """
    partes = [
        f"# {nome_documento}\n",
        "\nGerado por teste automatizado — listagem crua dos objetos, só "
        "ordenada por posição para leitura. Não é a linearização real "
        "(Fase 3, ainda não implementada).\n",
    ]
    for indice, objetos in enumerate(paginas):
        partes.append(f"\n## Página {indice + 1} ({len(objetos)} objetos)\n")
        partes.append("\n| Tipo | Origem | BBox (pt) | contém_texto | conflitos | conteúdo |")
        partes.append("|---|---|---|---|---|---|")
        for objeto in sorted(objetos, key=lambda o: (o.bbox.y0, o.bbox.x0)):
            bbox = objeto.bbox
            bbox_fmt = f"({bbox.x0:.0f}, {bbox.y0:.0f}, {bbox.x1:.0f}, {bbox.y1:.0f})"
            conteudo = (objeto.conteudo or "").replace("\n", " ")[:60]
            partes.append(
                f"| {objeto.tipo_preliminar.value} | {objeto.origem.value} | {bbox_fmt} | "
                f"{objeto.contem_texto} | {len(objeto.conflitos)} | {conteudo} |"
            )
    return "\n".join(partes)
