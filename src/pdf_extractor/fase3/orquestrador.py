"""Orquestrador da Fase 3 (item 11): `extrair_para_markdown`, a interface
pública do Módulo Piloto.

Liga as três fases para um documento: a Fase 1 mapeia a geometria
(`mapear_geometria`), a Fase 2 classifica e extrai o conteúdo
(`classificar_e_extrair`), e a Fase 3 reconstrói a ordem e serializa
(`montar_markdown`). Devolve `ResultadoExtracao(markdown, falhas)` (Ramo 9):
sem escrever arquivo nenhum — quem chama decide se grava, imprime ou passa
o texto a um LLM —, e sem processar lote: um documento por chamada; lote,
checkpoint e progresso são da camada transversal de orquestração, módulo
separado. Os modelos podem ser passados já carregados (`det_predictor`,
`recognition_predictor`, `backend`), como em `mapear_geometria` e
`classificar_e_extrair`, para testes com objetos falsos. As falhas são as
da Fase 2, numa tupla; a Fase 3 não cria falha nova.

**Um documento por processo** (decisão do usuário, 2026-12-08, achado da
revisão deste item). A passada de descrição da Fase 2 para o servidor de
OCR e troca o ambiente do Surya para o modelo do VLM, e nada o devolve: uma
segunda chamada no mesmo processo mandaria o OCR ao servidor parado ou ao
VLM. Ela levanta `RuntimeError` logo no começo, antes da Fase 1
(`fase2.ocr.verificar_ambiente_do_ocr`) — exatamente quando sairia errada: se o primeiro
documento não tinha imagem a descrever, nada foi trocado e a segunda roda
certa. Voltar ao OCR no mesmo processo é pendência da camada de lote, e
precisa de validação com o servidor real. O detector da Fase 1
(`det_predictor`) não tem servidor e não entra nisso.

`montar_markdown` é a Fase 3 inteira sobre a saída da Fase 2, sem modelo
nenhum — o que os testes e a validação exercitam, porque a Fase 1 de um
documento real em CPU custa minutos (o manual, uns 10). Etapas, na ordem
da Anatomia da Fase 3:

1. cabeçalho e rodapé repetidos (item 3, `detectar_cabecalhos_rodapes`),
   tirados do corpo das páginas e emitidos uma vez, no topo do documento,
   cada um com a marca das páginas em que aparece;
2. ordem de leitura por página (item 5, `ordenar_pagina`): só os nós de
   leitura — vetor decorativo não é emitido;
3. continuidade de tabela entre páginas (item 6,
   `detectar_continuidade_tabelas`), com os blocos repetidos devolvidos à
   verificação de texto entre os trechos (decisão do usuário, 2026-12-07,
   como o item 6 recomendava): sem isso, um título numerado que o item 3
   agrupou como contador ("Quadro 1", "Quadro 2") deixaria de separar duas
   tabelas distintas de mesmo modelo;
4. serialização, página a página, nó a nó (itens 7 a 10).

**Abertura de página** (decisão do usuário, 2026-12-07). Toda página começa
por uma linha que diz o número dela — `*(Página N)*`, no estilo das outras
marcas —, ou, na página 100% OCR, pela nota que já existe
(`*(Página N: todo o texto desta página foi extraído via OCR)*`, item 7),
que também diz o número. Sem ela, a marca de um bloco repetido citaria
páginas que o leitor não tem como localizar, um parágrafo cortado entre
páginas sairia partido sem explicação (DAN-0007) e quem lê não teria como
citar a página. Página sem nada a emitir sai só com a abertura: não tem nó
de leitura, ou o que tinha foi para o topo do documento como bloco
repetido, cuja marca cita a página. A página que só tinha o trecho de
continuação de uma tabela traz a marca de continuação (abaixo).

**Despacho por nó**, nesta ordem. Os testes de texto e de imagem já
excluem o objeto com falha; a ordem importa entre a falha e a tabela — uma
tabela com estrutura e falha registrada sai como marcador, não como
tabela (estado que a Fase 2 não produz hoje):

1. com falha registrada (de qualquer tipo, inclusive tabela e imagem): um
   marcador por falha (item 10); objeto com conteúdo e falha é recusado por
   `serializar_falha`;
2. texto serializável (`e_texto_serializavel`, item 7), com a marca de OCR
   por bloco na página mista; texto que não produz Markdown não emite nada;
3. tabela (item 8): a cabeça da cadeia emite a tabela inteira, na posição
   dela; o trecho que continua outro (`e_continuacao`) emite a marca de
   continuação, `*(continuação da tabela da página N: as linhas desta
   página saem lá)*`, com a página da cabeça (`marca_de_continuacao`;
   decisão do usuário, 2026-12-08, achado da revisão deste item) — sem ela,
   a página só de continuação parecia vazia, com as linhas dela sob a
   página anterior (no manual, as 18 linhas da p.44 sob a p.43);
4. imagem descrita pelo VLM (item 9);
5. qualquer outro nó de leitura levanta `ValueError`, com o objeto descrito.
   São estados que a Fase 2 não produz — imagem sem conteúdo e sem falha,
   proveniência `NENHUMA` ou `None` num nó, texto com proveniência de VLM;
   a mesma convenção dos serializadores dos itens 9 e 10: falhar alto é
   melhor que emitir uma marca sem conteúdo, ou nada, em silêncio.

**Marcadores de falha iguais e consecutivos** colapsam na variante com
contagem, `*[Conteúdo não extraído em N regiões consecutivas — motivo]*`
(item 10; dois marcadores são iguais quando o texto da variante singular
coincide). A coluna direita que o OCR omitiu na p.3 do Diário Oficial
(DAN-0009) deu 250 `VAZIO` seguidos numa validação; 250 linhas iguais não
dizem nada a quem lê. O colapso é decidido sobre o que foi emitido: um nó
que não emite nada entre dois marcadores — texto de OCR vazio — não
interrompe a sequência; qualquer coisa emitida interrompe, inclusive a
marca de continuação de tabela. A sequência não atravessa a fronteira de página (decisão do
usuário, 2026-12-07): a abertura da página seguinte é emitida. Um objeto
com duas falhas iguais daria "em 2 regiões" para uma região só; nenhum
produtor emite isso — toda falha anexada a objeto é única.

Os blocos se unem com exatamente uma linha em branco. Um bloco HTML do
CommonMark (a tabela com mescla, item 8) termina na primeira linha em
branco, e um parágrafo colado ao `</table>` seria engolido por ele —
verificado no renderizador do GitHub. O Markdown termina com uma quebra de
linha; documento sem página nenhuma devolve string vazia.

O que o Markdown não mostra: a falha que não chegou a objeto nenhum (bloco
do OCR com falha só sobre texto nativo, falha de página sem nada roteado ao
OCR; frente A4 da reabertura da Fase 2) existe só em `falhas`. Toda falha
anexada a um nó de leitura vira marcador; o número de marcadores no texto
não é o número de falhas da lista.

Limite declarado (decisão do usuário, 2026-12-08): parágrafos numerados em
objetos vizinhos — "1. …", e o seguinte "3. …" — formam uma lista só quando
o Markdown é renderizado, e o renderizador pode renumerá-la (1, 2). O texto
cru, que é o que o LLM lê, continua com os números do documento; o item 7
da Fase 3 já aceitou esse risco para um parágrafo isolado que comece por
"1. ". No corpus, só o sumário do manual junta três sequências, sem
renumerar.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from pdf_extractor.fase1.orquestrador import mapear_geometria
from pdf_extractor.fase2.ocr import verificar_ambiente_do_ocr
from pdf_extractor.fase2.orquestrador import classificar_e_extrair
from pdf_extractor.fase3.cabecalho_rodape import detectar_cabecalhos_rodapes
from pdf_extractor.fase3.continuidade_tabela import detectar_continuidade_tabelas
from pdf_extractor.fase3.modelos import ContinuidadeTabela, ResultadoExtracao
from pdf_extractor.fase3.ordem_leitura import ordenar_pagina
from pdf_extractor.fase3.serializacao import (
    ContextoPagina,
    cabeca_da_cadeia,
    contexto_da_pagina,
    e_continuacao,
    e_imagem_serializavel,
    e_texto_serializavel,
    marca_de_continuacao,
    marcador_de_falha,
    nota_de_pagina_ocr,
    serializar_bloco_repetido,
    serializar_falha,
    serializar_imagem,
    serializar_tabela,
    serializar_texto,
)
from pdf_extractor.modelos import FalhaRegistrada, ObjetoGeometrico, Proveniencia

if TYPE_CHECKING:
    from surya.detection import DetectionPredictor
    from surya.inference.backends.llamacpp import LlamaCppBackend
    from surya.recognition import RecognitionPredictor


def extrair_para_markdown(
    caminho_arquivo: str | Path,
    det_predictor: DetectionPredictor | None = None,
    recognition_predictor: RecognitionPredictor | None = None,
    backend: LlamaCppBackend | None = None,
) -> ResultadoExtracao:
    """Converte um PDF em Markdown: Fase 1, Fase 2 e Fase 3, numa chamada.

    `det_predictor` (detector de linha de texto do Surya, Fase 1),
    `recognition_predictor` (OCR de página inteira, Fase 2) e `backend`
    (VLM de descrição de imagem, Fase 2) são criados aqui se omitidos. A
    Fase 2 configura o ambiente do Surya e do llama.cpp ao rodar — inclusive
    parando um servidor llama.cpp que encontre de pé, para subir o seu
    (`fase2.descricao.configurar_ambiente_descricao`) —, mesmo com os
    modelos passados. Um documento por processo: depois de um documento com
    imagem descrita pelo VLM, a chamada seguinte no mesmo processo levanta
    `RuntimeError` (ver a docstring do módulo).
    """
    # Antes da Fase 1, que custa minutos por documento: a Fase 2 recusaria
    # só na passada de OCR (revisão das decisões de 2026-12-08).
    verificar_ambiente_do_ocr()
    caminho = Path(caminho_arquivo)
    paginas = mapear_geometria(caminho, det_predictor)
    paginas_finais, falhas = classificar_e_extrair(paginas, caminho, recognition_predictor, backend)
    return ResultadoExtracao(markdown=montar_markdown(paginas_finais), falhas=tuple(falhas))


def montar_markdown(paginas: Sequence[Sequence[ObjetoGeometrico]]) -> str:
    """A Fase 3 inteira sobre a saída da Fase 2 (`classificar_e_extrair`):
    blocos repetidos, ordem de leitura, continuidade de tabela e
    serialização. Ver a docstring do módulo. Não altera os objetos de
    entrada."""
    blocos_repetidos, corpo = detectar_cabecalhos_rodapes([list(pagina) for pagina in paginas])
    ordenadas = [ordenar_pagina(objetos) for objetos in corpo]
    continuidades = detectar_continuidade_tabelas(ordenadas, blocos_repetidos)
    # Por identidade, como em toda a fase: duas tabelas iguais em páginas
    # diferentes são objetos distintos.
    pagina_do_objeto = {id(objeto): numero for numero, objetos in enumerate(ordenadas) for objeto in objetos}

    partes = [serializar_bloco_repetido(bloco) for bloco in blocos_repetidos]
    for numero, ordenados in enumerate(ordenadas):
        partes.extend(_colapsar_marcadores(_emitidos_da_pagina(numero, ordenados, continuidades, pagina_do_objeto)))
    markdown = "\n\n".join(parte for parte in partes if parte)
    return f"{markdown}\n" if markdown else ""


@dataclass(frozen=True)
class _Marcador:
    """Um marcador de falha ainda não emitido: o texto da variante singular,
    que decide se dois marcadores são iguais, e o que é preciso para
    escrever a variante com contagem."""

    singular: str
    falha: FalhaRegistrada
    proveniencia: Proveniencia | None


def _abertura_de_pagina(contexto: ContextoPagina) -> str:
    """A nota da página 100% OCR, ou `*(Página N)*` — página contada de 1."""
    return nota_de_pagina_ocr(contexto) or f"*(Página {contexto.numero + 1})*"


def _emitidos_da_pagina(
    numero: int,
    ordenados: Sequence[ObjetoGeometrico],
    continuidades: Sequence[ContinuidadeTabela],
    pagina_do_objeto: dict[int, int],
) -> list[str | _Marcador]:
    """O que a página emite, na ordem de leitura: a abertura, e o Markdown
    ou o marcador de cada nó, pelo despacho da docstring do módulo. String
    vazia é nó que não emitiu nada. `pagina_do_objeto` dá, pelo `id`, a
    página de cada nó do documento — a da cabeça de uma cadeia de tabela,
    para a marca de continuação."""
    contexto = contexto_da_pagina(numero, ordenados)
    emitidos: list[str | _Marcador] = [_abertura_de_pagina(contexto)]
    for objeto in ordenados:
        if objeto.falhas:
            serializar_falha(objeto)  # recusa conteúdo e falha juntos
            emitidos.extend(
                _Marcador(marcador_de_falha(falha, objeto.proveniencia), falha, objeto.proveniencia)
                for falha in objeto.falhas
            )
        elif e_texto_serializavel(objeto):
            emitidos.append(serializar_texto(objeto, contexto))
        elif objeto.estrutura_tabela is not None:
            if e_continuacao(objeto, continuidades):
                cabeca = cabeca_da_cadeia(objeto, continuidades)
                emitidos.append(marca_de_continuacao(pagina_do_objeto[id(cabeca)]))
            else:
                emitidos.append(serializar_tabela(objeto, continuidades))
        elif e_imagem_serializavel(objeto):
            emitidos.append(serializar_imagem(objeto))
        else:
            raise ValueError(
                "nó de leitura que nenhum serializador aceita, estado que a Fase 2 não produz "
                f"(página {numero + 1}, tipo_preliminar={objeto.tipo_preliminar!r}, "
                f"proveniencia={objeto.proveniencia!r}, conteudo={'presente' if objeto.conteudo else 'ausente'}, "
                f"contem_texto={objeto.contem_texto!r}, bbox={objeto.bbox})"
            )
    return emitidos


def _colapsar_marcadores(emitidos: Sequence[str | _Marcador]) -> list[str]:
    """Os blocos de Markdown da página, com cada sequência de marcadores
    iguais numa variante com contagem. O que não emitiu nada (string vazia)
    não interrompe a sequência; o que emitiu, interrompe."""
    blocos: list[str] = []
    corrente: _Marcador | None = None
    quantidade = 0

    def fechar() -> None:
        nonlocal corrente, quantidade
        if corrente is not None:
            blocos.append(marcador_de_falha(corrente.falha, corrente.proveniencia, quantidade))
        corrente, quantidade = None, 0

    for emitido in emitidos:
        if isinstance(emitido, _Marcador):
            if corrente is not None and emitido.singular == corrente.singular:
                quantidade += 1
            else:
                fechar()
                corrente, quantidade = emitido, 1
        elif emitido:
            fechar()
            blocos.append(emitido)
    fechar()
    return blocos
