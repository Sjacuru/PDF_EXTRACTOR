"""Detecção de cabeçalho/rodapé repetido entre páginas (Ramo 2 da Fase 3).

Primeira passada em nível de documento da fase: olha todas as páginas de
uma vez, acha o que se repete na mesma posição e tira isso do corpo de cada
página — para a ordem de leitura (Ramo 1) só ver conteúdo de corpo, e para
o Markdown mostrar o bloco uma vez, com a lista de páginas em que aparece.

Duas etapas, as duas sem constante de leiaute:

1. **Posição.** Dois objetos de páginas diferentes estão "no mesmo lugar"
   se ocupam a mesma faixa vertical e compartilham a âncora de alinhamento
   (`geometria.mesma_posicao_entre_paginas`). Nenhuma suposição de margem:
   um bloco repetido no meio da página conta tanto quanto um no topo.

2. **Conteúdo.** Idêntico, ou igual exceto por tokens numéricos cujo valor
   avança o mesmo que o número da página. É o que separa um contador de
   página ("Página 9" na página 9, "Página 12" na página 12) de um
   identificador de seção na mesma posição ("ANEXO B", "ANEXO F", "ANEXO C"
   nas páginas 38, 39 e 42 do manual real — mesmo bbox; agrupá-los
   removeria dois títulos do documento). O grill-me tinha previsto
   `difflib.SequenceMatcher` com razão de ~90%; medido antes de
   implementar, esse limiar deixa "Página 9"/"Página 12" de fora (razão
   0,82), e qualquer valor que os incluísse passaria a aceitar
   "ANEXO B"/"ANEXO C" (0,86) — a janela entre o que deve e o que não deve
   agrupar tem três centésimos, e um número escolhido ali seria ajuste ao
   corpus. A regra do contador é exata.

   Mais de um token pode variar, desde que todos sejam contadores: o
   PyMuPDF funde texto na mesma linha de base num bloco só, então um
   rodapé "Página 1 de 4" à esquerda e o número "1" à direita chegam como
   "Página 1 de 4 1" — dois tokens que avançam juntos (caso visto no PDF de
   demonstração do item 3). Exigir um token único deixaria esse rodapé no
   corpo em todas as páginas.

Comparação sempre contra a primeira ocorrência do grupo, uma ocorrência por
página por grupo. Grupo com uma ocorrência só não é repetição.

Limitações conhecidas — em todas, a ocorrência fica no corpo da página;
nada se perde, só não é agrupado:

- documento escaneado: o deslocamento do scanner entre páginas passa do
  piso de ruído;
- erro de OCR numa única palavra de uma ocorrência;
- contador em romanos ("iv") ou composto ("9/48"), que não é token
  numérico puro.

E uma ambiguidade que a regra não resolve: seções de uma página cada,
numeradas em sequência e com título na mesma posição ("ANEXO 1" na página
10, "ANEXO 2" na 11) têm a mesma assinatura de um contador de página e
são agrupadas. O registro guarda todas as ocorrências, então a serialização
pode expor o intervalo do contador junto da marca de páginas, e o
mapeamento valor↔página continua recuperável.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import unescape

from pdf_extractor.fase3.geometria import mesma_posicao_entre_paginas
from pdf_extractor.fase3.modelos import BlocoRepetido
from pdf_extractor.modelos import ObjetoGeometrico

_TAG_HTML = re.compile(r"<[^>]+>")


def tokens_sem_tags(conteudo: str) -> list[str]:
    """Texto sem as tags HTML da Fase 2, com as entidades resolvidas, dividido
    por espaço em branco.

    Público porque a continuidade de tabela (item 6) e a serialização (itens
    7 e 9) usam a mesma normalização: o que vale para "este rodapé se
    repete?" vale para "esta linha de cabeçalho se repete?" e para "este
    conteúdo tem texto?". Entidade resolvida antes de dividir, para
    `&nbsp;` (espaço) não contar como palavra e `&amp;` comparar como `&`.
    """
    return unescape(_TAG_HTML.sub(" ", conteudo)).split()


def _e_candidato(objeto: ObjetoGeometrico) -> bool:
    """Só objeto com texto e sem falha: tabela e vetor decorativo não têm
    `conteudo`; objeto com falha fica no corpo, onde a serialização emite
    o marcador de falha na posição certa."""
    return bool(objeto.conteudo) and not objeto.falhas and bool(tokens_sem_tags(objeto.conteudo))


def _mesmo_conteudo(
    representante: ObjetoGeometrico,
    pagina_representante: int,
    candidato: ObjetoGeometrico,
    pagina_candidato: int,
) -> bool:
    """Idêntico, ou só tokens numéricos variando, todos avançando junto com a página.

    `str.isdecimal`, não `str.isdigit`: sobrescrito ("²") passa em
    `isdigit` e quebra `int()`; `isdecimal` aceita só o que `int` lê.
    """
    tokens_a = tokens_sem_tags(representante.conteudo)
    tokens_b = tokens_sem_tags(candidato.conteudo)
    if len(tokens_a) != len(tokens_b):
        return False
    avanco_de_paginas = pagina_candidato - pagina_representante
    for a, b in zip(tokens_a, tokens_b):
        if a == b:
            continue
        if not (a.isdecimal() and b.isdecimal()):
            return False
        if int(b) - int(a) != avanco_de_paginas:
            return False
    return True


@dataclass
class _Grupo:
    ocorrencias: list[ObjetoGeometrico] = field(default_factory=list)
    paginas: list[int] = field(default_factory=list)

    @property
    def representante(self) -> ObjetoGeometrico:
        return self.ocorrencias[0]


def detectar_cabecalhos_rodapes(
    paginas: list[list[ObjetoGeometrico]],
) -> tuple[list[BlocoRepetido], list[list[ObjetoGeometrico]]]:
    """Separa o que se repete entre páginas do corpo de cada página.

    Devolve `(blocos_repetidos, paginas_corpo)`: os blocos na ordem da
    primeira página em que aparecem (e, dentro dela, de cima para baixo), e
    as páginas com os mesmos objetos menos os promovidos. As listas de
    entrada não são alteradas; os objetos são os mesmos, não cópias.

    Candidato é todo objeto com conteúdo textual e sem falha registrada.
    Imagem descrita por VLM entra, e agrupa pela mesma regra do texto —
    descrição idêntica, ou variando só por contador (duas descrições
    "Logotipo com o número N" que avançam com a página agrupam, com o
    intervalo exposto na serialização); a descrição não é determinística,
    então um logotipo repetido tende a ficar no corpo; limitação aceita,
    sem perda.
    """
    grupos: list[_Grupo] = []
    for numero_pagina, objetos in enumerate(paginas):
        for objeto in objetos:
            if not _e_candidato(objeto):
                continue
            for grupo in grupos:
                if grupo.paginas[-1] == numero_pagina:
                    continue
                if mesma_posicao_entre_paginas(grupo.representante.bbox, objeto.bbox) and _mesmo_conteudo(
                    grupo.representante, grupo.paginas[0], objeto, numero_pagina
                ):
                    grupo.ocorrencias.append(objeto)
                    grupo.paginas.append(numero_pagina)
                    break
            else:
                grupos.append(_Grupo([objeto], [numero_pagina]))

    repetidos = [grupo for grupo in grupos if len(grupo.ocorrencias) >= 2]
    repetidos.sort(
        key=lambda grupo: (grupo.paginas[0], grupo.representante.bbox.y0, grupo.representante.bbox.x0)
    )
    promovidos = {id(objeto) for grupo in repetidos for objeto in grupo.ocorrencias}

    blocos = [BlocoRepetido(tuple(grupo.ocorrencias), tuple(grupo.paginas)) for grupo in repetidos]
    paginas_corpo = [[objeto for objeto in objetos if id(objeto) not in promovidos] for objetos in paginas]
    return blocos, paginas_corpo
