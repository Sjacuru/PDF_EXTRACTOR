# Resultado do pipeline completo — Cinco_Pag_teste_inicial..pdf

- **Documento:** `Cinco_Pag_teste_inicial..pdf` — as 5 páginas inteiras, primeira vez que este documento passa pelos itens 1–6 da Fase 2 juntos
- **Pipeline exercitado:** Fase 1 completa (introspecção nativa + **detecção visual real**, sem atalho `visuais=[]`) → `classificar_pagina` → `reconstruir_tabela` → `ocr_pagina` (CPU local) → `reconciliar_pagina` → `descrever_pagina` (máquina canônica, GPU)
- **Item 7 (orquestrador) ainda não existe** — este script encadeia manualmente o que ele fará, como validação ad-hoc (`validar_pipeline_completo_5paginas.py`, scratchpad da sessão), não como código de produção
- **Renderização provisória:** ordenação naive por `(y0, x0)` por página — não é a Fase 3, que ainda não existe. Serve para inspeção humana do conteúdo, não para avaliar fluxo de leitura definitivo

> Artefato de inspeção humana. NÃO é golden-file — não há gabarito aprovado.

---

## Timing (execução agrupada por ferramenta, uma passada por etapa)

| Etapa | Tempo |
|---|---|
| Fase 1 completa (5 páginas, detector visual real) | 23,1s |
| Classificação + reconstrução de tabela (5 páginas) | ~0,9s |
| **OCR de página inteira (5 páginas, CPU)** | **822,6s** (165–170s/página) |
| Reconciliação (5 páginas) | ~0,0s |
| **Descrição VLM (5 páginas, máquina canônica GPU)** | **25,9s** |
| **Total** | **873,6s (~14,6min)** |

OCR domina >94% do tempo, mesmo padrão já visto nos itens 4/5. Descrição via GPU canônica é quase instantânea comparada a isso — reforça que a máquina canônica já paga a diferença de qualidade sem custo de tempo perceptível nesta etapa.

## Roteamento e falhas

906 objetos da Fase 1 → nenhum roteado a `PARSER_TABELA` (documento não tem grade vetorial real, consistente com achados anteriores) → maioria `ABSORVIDO_OCR`, um punhado por página a `DESCRICAO_VLM`. Consolidação de fragmentos de imagem (item 6) por página: 11→2, 5→3, 4→1, 3→2, 1→1 (24 fragmentos → 9 objetos finais, nenhuma falha de descrição).

**11 falhas no total, todas `VAZIO`** (objeto roteado a OCR sem bloco correspondente no resultado da página) — concentradas nas páginas 2 (4) e 5 (7), nenhuma no conteúdo visível abaixo (bboxes pequenos, provavelmente resíduo de fragmento vetorial sem conteúdo real).

## Achado real: DAN-0005 (texto rotacionado) — gatilho aparenta ter disparado

O mesmo elemento gráfico decorativo recorrente ("aspas grandes em azul escuro" com o texto **"O que diz a... Legislação/Jurisprudência" em laranja, disposto diagonalmente**) aparece 5 vezes no documento — e em **todas as 5**, o VLM de descrição relatou explicitamente a contradição: apesar do prompt afirmar que a imagem "sabidamente não contém texto legível", o texto está presente e visível (ver páginas 1, 3, 4×2, 5 no conteúdo abaixo). Ou seja: a Fase 1 classificou esse objeto como `contem_texto=False` mesmo com **detecção visual real** rodando (não é o atalho `visuais=[]` de validações anteriores) — o detector genuinamente não registrou conflito de texto sobre essa imagem.

DAN-0005 já previa exatamente este cenário como gatilho de reabertura: *"O PDF de 5 páginas não tem texto nativo... sua rotação só apareceria via polígono do Surya, hoje descartado."* Isto é evidência real, consistente com essa hipótese — mas **não é diagnóstico confirmado**: não foi investigado se o detector (a) nunca encontrou o texto diagonal, ou (b) encontrou e a conversão para bbox alinhada aos eixos descartou a sobreposição. As duas levam ao mesmo sintoma observado aqui. DAN-0005 atualizado com esta ocorrência; investigação mais profunda fica para quando o gatilho for formalmente reaberto.

---

## Documento reconstruído

**Total de falhas registradas em todo o documento: 11**


---

## Página 1

<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
<h2>2. CONCEITOS E OBJETIVOS DA GESTÃO E FISCALIZAÇÃO DE CONTRATOS</h2>
<p>A Gestão e a Fiscalização de contratos são atividades complementares e têm como objetivo zelar pelo emprego adequado dos recursos públicos e têm definições e atribuições distintas, não sendo adequada a acumulação dessas atividades por um único responsável.</p>
<p>A imagem mostra duas mãos segurando peças de um quebra-cabeça, simbolizando conexão ou integração, sem texto ou elementos gráficos adicionais.</p>
<p>Os principais objetivos do acompanhamento e da fiscalização de contratos são:</p>
<ul style="list-style-type: none;"><li><input checked="" type="checkbox"/> Assegurar que os recursos públicos serão aplicados em conformidade com o interesse público;</li><li><input checked="" type="checkbox"/> Assegurar que o objeto contratado será entregue na quantidade, qualidade, na forma e tempo devidos;</li><li><input checked="" type="checkbox"/> Assegurar que os contratos administrativos sejam fielmente executados pelas partes, buscando a finalidade pública; e</li><li><input checked="" type="checkbox"/> Aferir o cumprimento das obrigações acessórias pelo contratado em conformidade com a legislação vigente.</li></ul>
<p>A INSTRUÇÃO NORMATIVA Nº 05/2017 editada pelo Governo Federal traz a seguinte definição:</p>
<h3>Instrução Normativa 05/2017</h3>
<p>A imagem mostra um logotipo estilizado com aspas grandes em azul escuro e o texto “O que diz a... Legislação” em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há texto legível, na verdade o texto está presente e claramente visível.</p>
<p>art. 39. As atividades de gestão e fiscalização da execução contratual são o conjunto de ações que tem por objetivo <b>aferir o cumprimento dos resultados previstos pela Administração</b> para os serviços contratados, <b>verificar a regularidade</b> das obrigações previdenciárias, fiscais e trabalhistas [...] com vista a <b>assegurar o cumprimento das cláusulas</b> avençadas e a solução de problemas relativos ao objeto.</p>
<p>Verifica-se, portanto, que a Administração Pública tem o papel de exercer a fiscalização de seus contratos como atividade de controle, buscando acompanhar o cumprimento das cláusulas acordadas e também verificando os resultados alcançados face ao que era esperado.</p>
<p>O desempenho das atividades de Gestão e Fiscalização, além dos aspectos legais, deve levar em consideração as dimensões de economicidade, eficiência, eficácia e efetividade.</p>

---

## Página 2

<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
<p>A imagem mostra um logotipo estilizado com formas geométricas — um círculo e um triângulo invertido — sobre fundo texturizado, sem texto legível, típico de carimbos ou selos oficiais usados em documentos administrativos brasileiros.</p>
<p>Economicidade - é a característica de algo que pode ser realizado com baixo custo e atendendo ao interesse público.</p>
<p>Efetividade – garantir que o resultado previsto seja alcançado gerando o impacto almejado.</p>
<p>Eficiência – é a adequada relação entre os custos incorridos e os benefícios advindos do alcance dos objetivos.</p>
<p>A imagem mostra uma seção de um documento administrativo brasileiro com elementos gráficos, incluindo formas geométricas e possivelmente parte de um logotipo ou carimbo, mas sem texto legível. Não é possível identificar claramente se é um gráfico, diagrama ou outro tipo de ilustração devido à baixa resolução e falta de contexto.</p>
<p>Eficácia – é atingir os objetivos da organização.</p>
<p>A imagem mostra uma assinatura manuscrita em tinta preta sobre fundo branco, com traços irregulares e textura de caneta ou pincel, típica de documentos oficiais brasileiros. Não há texto legível, apenas a forma da assinatura como elemento visual.</p>
<h3>3. O DEVER DE FISCALIZAR</h3>
<p>A Lei 14.133/2021 traz em seu bojo a obrigação de se fiscalizar os contratos.</p>
<h4>Art. 104, III da Lei 14.133/21</h4>
<p>“O regime jurídico dos contratos instituído por esta Lei confere à Administração, em relação a eles, as prerrogativas de:</p>
<p>III - fiscalizar sua execução. ”</p>
<h4>Art. 117 da Lei 14.133/21</h4>
<p>“A execução do contrato <b>deverá ser acompanhada e fiscalizada por 1 (um) ou mais fiscais do contrato</b>, representantes da Administração especialmente designados conforme requisitos estabelecidos no art. 7º desta Lei, ou pelos respectivos substitutos, permitida a contratação de terceiros para assisti-los e subsidiá-los com informações pertinentes a essa atribuição. ”</p>

> **4 falha(s) nesta página:**
> - `vazio` em bbox=BoundingBox(x0=249.95999145507812, y0=156.7200164794922, x1=357.239990234375, y1=172.20001220703125): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=76.31999969482422, y0=315.1199951171875, x1=122.27999877929688, y1=354.7200012207031): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=249.95999145507812, y0=130.3199920654297, x1=357.239990234375, y1=145.3199920654297): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=294.0975036621094, y0=145.07249450683594, x1=311.6474914550781, y1=156.96749877929688): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região

---

## Página 3

<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
<p>O acórdão 2204/2010 reforça que a designação da fiscalização é ato obrigatório</p>
<h3><b>Acórdão 2204/2010 - Plenário</b></h3>
<p>A imagem mostra um logotipo com aspas grandes em azul escuro e o texto “O que diz a... Jurisprudência” em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há texto legível, na verdade o texto está presente e claramente visível.</p>
<p>“A designação dos fiscais do contrato nos termos prescritos em lei, <b>não é ato discricionário</b>, e sim um instrumento de controle <b>indispensável</b> que a administração exerce sobre o contratado que proporcionará o adequado cumprimento do cronograma de obras e da sua execução em aderência aos padrões especificados no projeto”.</p>
<p><b>IMPORTANTE</b></p>
<p>Para cada contrato celebrado, <b>deverão</b> ser designados fiscais para o respectivo acompanhamento de sua execução</p>
<h2><b>4. ASPECTOS RELACIONADOS À DESIGNAÇÃO, COMPOSIÇÃO DE COMISSÃO E PERFIL DE GESTORES E FISCAIS</b></h2>
<h3><b>4.1 Representantes da Administração</b></h3>
<p>De acordo com o Decreto Rio nº 51.629/2022, os gestores e fiscais de contratos, e os respectivos substitutos, serão representantes da Administração para acompanhar e fiscalizar a execução do contrato e devem ser, preferencialmente, servidores efetivos ou empregados públicos dos quadros permanentes da Administração Pública.</p>
<p>Nos casos em que não seja possível que todos os fiscais sejam do quadro permanente, recomenda-se que ao menos um dos componentes da comissão de fiscalização seja servidor público efetivo, concursado, da Administração Direta ou Indireta.</p>
<p>Somente no caso de impossibilidade efetiva de haver gestores e fiscais do quadro permanente, o órgão ou entidade deve designar gestores e fiscais os agentes públicos sem vínculo permanente.</p>

---

## Página 4

<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
<h2>4.2 Designação formal</h2>
<p>A designação deve ser realizada nominalmente com a identificação de matrícula e do contrato objeto da fiscalização, sendo publicada no Diário Oficial do Município de forma tempestiva.</p>
<p>Nos casos de designação de Fiscal Técnico, Fiscal Administrativo e Fiscal Setorial definidos detalhadamente no Subitem 4.6 deste Manual, a publicação da designação formal dos fiscais deve vincular respectivamente a matrícula dos agentes públicos ao perfil que irá desempenhar na fiscalização conforme §2º do art. 27 do Decreto Rio nº 51.629/2022.</p>
<p>Destaca-se o seguinte Acórdão do TCU:</p>
<p>A imagem mostra um logotipo com aspas grandes em azul escuro e o texto “O que diz a... Jurisprudência” em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há texto legível, na verdade o texto está presente e claramente visível.</p>
<h3>Acórdão TCU 3.676/2014-2ª Câmara</h3>
<p>[...]A nomeação genérica de servidores para atuarem como fiscais, sem especificação dos nomes nem dos contratos a serem fiscalizados, contraria o princípio da eficiência, por inviabilizar a atribuição de responsabilidade específica a determinado servidor.</p>
<p>O Agente Público deve atentar para o fato que mesmo que ele não tenha sido designado como fiscal mas tenha praticado, ato concernente ao de fiscal, como atestação, ele poderá ser responsabilizado.</p>
<h3>Acórdão 12489/2019 – Segunda Câmara</h3>
<p>A imagem mostra um logotipo com aspas grandes em azul escuro e o texto “O que diz a... Jurisprudência” em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há texto legível, na verdade o texto está presente e claramente visível.</p>
<p>“A ausência de designação formal não obsta a responsabilização do agente que tenha praticado atos concernentes à função de fiscal de contrato, como o atesto de notas fiscais”.</p>
<h2>4.3 Cientificação formal</h2>
<p>Os fiscais deverão ser cientificados formalmente, da indicação e das respectivas atribuições antes da formalização do ato de designação. (§ 4º, art.17 do Decreto Rio nº 51.629/2022).</p>
<p>Deverão ser fornecidos, logo após a cientificação formal de suas designações, o acesso ao processo administrativo da contratação e de todos os</p>

---

## Página 5

<p>MANUAL DE<br/>GESTÃO E FISCALIZAÇÃO<br/>DE CONTRATOS</p>
<p>documentos e informações necessárias ao pleno exercício de suas funções. (§ 8º, do art.17 do Decreto Rio nº 51.629/2022).</p>
<p>É recomendável que o órgão disponibilize termo de ciência para assinatura do fiscal.</p>
<h4><b>4.4 Recusa do representante da Administração</b></h4>
<p>Via de regra, o representante da administração não pode se negar a ser fiscal.</p>
<p>A impossibilidade de rejeitar a função se fundamenta no dever que os agentes públicos têm de <b>cumprir ordens superiores, exceto quando ilegais.</b></p>
<p>O servidor <b>deverá acumular suas tarefas normais</b> do cargo que ocupa na administração pública com as de fiscal de contrato, <b>sob pena de, não o fazendo, cometer insubordinação.</b></p>
<p>Para os contratos de aquisições e serviços comuns, a argumentação de não conhecer o objeto pode ser considerada refutável. O desconhecimento do objeto do contrato, exceto no caso de contratação de serviços complexos e especializados, não é motivo para que o agente público se oponha a exercer a função, já que desempenhar a fiscalização de contratos pressupõe estudar o objeto e entender em detalhes o contrato.</p>
<h4><b>Acórdão 468/2007 – Plenário</b></h4>
<p>A imagem mostra um logotipo com aspas grandes em azul escuro e o texto “O que diz a... Jurisprudência” em laranja, disposto diagonalmente entre aspas — embora o usuário tenha afirmado que não há texto legível, na verdade o texto está presente e claramente visível.</p>
<p>O servidor designado para exercer o encargo de fiscal <b>não pode oferecer recusa</b>, porquanto não se trata de ordem ilegal. Entretanto, tem a opção de expor ao superior hierárquico as deficiências e limitações que possam impedi-lo de cumprir diligentemente suas obrigações. A opção que não se aceita é uma atuação a esmo (com imprudência, negligência, omissão, ausência de cautela e de zelo profissional), sob pena de configurar grave infração à norma legal.</p>
<h4><b>4.4.1 – Possibilidade de recusa por conflito de interesse</b></h4>
<p>De acordo com o art. 19 do Decreto Rio nº 51.629/2022, são hipóteses de conflito de interesse que geram impedimento na designação para funções de</p>

> **7 falha(s) nesta página:**
> - `vazio` em bbox=BoundingBox(x0=72.95999908447266, y0=320.6399841308594, x1=228.3599853515625, y1=352.91998291015625): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=72.95999908447266, y0=352.79998779296875, x1=228.3599853515625, y1=384.5999755859375): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=101.39999389648438, y0=346.91998291015625, x1=103.08749389648438, y1=358.4549865722656): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=105.61500549316406, y0=346.44000244140625, x1=118.7175064086914, y1=358.7025146484375): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=121.36499786376953, y0=346.8000183105469, x1=141.4425048828125, y1=358.45501708984375): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=143.96249389648438, y0=346.4324951171875, x1=173.89500427246094, y1=358.93499755859375): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região
> - `vazio` em bbox=BoundingBox(x0=176.17498779296875, y0=346.9200134277344, x1=186.7574920654297, y1=358.69500732421875): roteado para OCR (ABSORVIDO_OCR), mas nenhum bloco do OCR de página inteira cobriu esta região