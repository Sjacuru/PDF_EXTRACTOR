# Metodologia

> Movido do `CLAUDE.md` em 2026-12-11, texto literal: modelos e regras de ADR, DAN e CONTEXT.md, o grill-me e o exemplo de rigor. O `CLAUDE.md` guarda os critérios de quando criar cada um e as diretrizes de Módulos Profundos e Micro-Passos.

### ADR (`docs/adr/`)

Numeração sequencial: `0001-slug.md`. Crie o diretório sob demanda — apenas quando o primeiro ADR for necessário.

**Modelo:**
# {Título curto}
{1-3 frases: contexto, decisão, motivo.}


**Seções opcionais** (apenas quando agregarem valor real):
- Frontmatter `Status`: `proposed | accepted | deprecated | superseded by ADR-NNNN`
- `Considered Options` — quando alternativas rejeitadas valerem a pena ser lembradas
- `Consequences` — quando efeitos posteriores não óbvios precisarem ser destacados

**Numeração:** examine `docs/adr/` em busca do maior número e incremente em um.

**Quando criar — as três condições devem ser verdadeiras:**
1. Difícil de reverter
2. Surpreendente sem contexto — um leitor futuro se perguntaria "por que fizeram isso dessa forma?"
3. Resultado de um trade-off real — existiam alternativas legítimas

**O que se qualifica:** formato arquitetural, escolhas de tecnologia com lock-in, decisões de limite/escopo (incluindo exclusões explícitas), desvios deliberados do caminho mais óbvio, restrições não visíveis no código, alternativas rejeitadas cuja rejeição não é óbvia.

---

### DAN (`docs/dan/`)

As Notas de Arquitetura Adiadas (Deferred Architecture Notes) capturam espaços estratégicos importantes demais para serem perdidos, mas intencionalmente não resolvidos. Diferentemente dos ADRs (decisões consolidadas), os DANs são documentos vivos que evoluem ao longo das fases.

**Use um DAN quando:**
- Uma área de design possui diretrizes estáveis, mas trade-offs em aberto que ainda não estão prontos para se tornarem ADRs
- Uma complexidade conhecida é intencionalmente adiada (com motivos documentados)
- Múltiplos gatilhos futuros podem alterar a abordagem de forma independente

**Numeração:** sequencial `0001-slug.md` em `docs/dan/`.

**Modelo:**
# DAN-{NNNN} — {Subsistema}: Arquitetura Adiada
<br>
**Status:** Active | Closed (decisões movidas para ADR-XXXX)
**ADR Relacionado:** (se houver)
**Última atualização:** {data}
<br>
## Diretrizes Estáveis       ← não revisitar a menos que um gatilho ocorra
## Restrições Conhecidas     ← requisitos obrigatórios que o módulo deve atender
## Áreas de Complexidade Adiadas  ← tabela com problemas adiados + motivo
## Ecossistema de Ferramentas Candidatas  ← direções de pesquisa, não compromissos (opcional)
## Não-Objetivos da Fase N   ← exclusões explícitas
## Gatilhos Futuros          ← eventos que exigem revisão deste DAN


**Quando encerrar um DAN:** marque `Status: Closed` e vincule os ADRs que resolveram as áreas adiadas. Não exclua o documento — DANs encerrados explicam por que determinados ADRs existem.

---

### CONTEXT.md (raiz)

Repositório de contexto único — um único `CONTEXT.md` na raiz.

**Modelo:**
# {Nome do Contexto}
{Uma ou duas frases de descrição.}
<br>
## Linguagem
**Termo**: Definição em uma frase do que É.
_Avoid_: sinônimos rejeitados
<br>
## Relacionamentos
- **Termo A** produz um ou mais **Termo B**
<br>
## Exemplo de diálogo
> Conversa entre desenvolvedor/especialista de domínio mostrando os termos interagindo naturalmente.
<br>
## Ambiguidades sinalizadas
- Termo usado de forma ambígua — resolvido: resolução clara.


**Regras:**
- Seja opinativo: escolha um único nome canônico, liste sinônimos rejeitados em _Avoid_.
- Uma frase por definição. Defina o que É, não o que faz.
- Apenas conceitos específicos do projeto — não termos gerais de programação.
- Mostre relacionamentos com cardinalidade quando for evidente.
- Sempre escreva um exemplo de diálogo.
- Sinalize e resolva qualquer termo usado de forma ambígua.
- **CONTEXT.md é apenas um glossário.** Sem detalhes de implementação, especificações ou anotações temporárias.

---

### grill-me

Arquivo de prompt: `docs/prompts/grill-me.md`.
Skill to-PRD: `docs/prompts/To-PRD.md`.
PDF de referência do IPMP: `docs/IPMP TCU2026 - Indicador_percepcao_maturidade.pdf`.

Use antes de projetar cada novo módulo para submeter o plano a um teste de estresse em relação ao modelo de domínio e às decisões documentadas. Atualize o CONTEXT.md e os ADRs em linha à medida que as decisões se consolidam — não acumule alterações para depois.

Durante uma sessão grill-me: desafie a terminologia com base no CONTEXT.md, refine linguagem imprecisa, faça testes de estresse com cenários concretos e faça referência cruzada com o código quando relevante.

---

## 3. Exemplo de Rigor Esperado: Processamento de PDF Complexo
*Para ilustrar o nível de granularidade e rigor exigido neste projeto, considere o seguinte cenário de exemplo para um módulo de extração de PDF:*

Se fôssemos construir um módulo cuja interface pública fosse apenas `extrair_para_markdown(caminho_arquivo)`, a sua implementação interna profunda exigiria a decomposição e validação individual de cada um dos seguintes micro-passos antes de qualquer codificação:
* **Fase 1: Mapeamento Geométrico e Layout:** Como mapear as coordenadas espaciais ($X, Y$) de cada elemento da página para identificar a hierarquia visual (o que é título, o que é tabela, o que é imagem).
* **Fase 2: Classificação e Seleção Dinâmica:** Como o sistema decide, para cada elemento detectado, qual ferramenta de baixo nível aplicar (ex: usar um motor OCR para uma imagem que contém texto, ou um parser estruturado para tabelas nativas).
* **Fase 3: Reconstrução Espacial:** Como ler os resultados individuais de cada ferramenta e remontá-los em uma estrutura linear (`.md` ou `.txt`) mantendo exatamente o fluxo de leitura e o alinhamento original do documento.

*Cada uma dessas fases de exemplo exigiria uma rodada própria de entrevista ("grill me"), revisão de arquitetura e aprovação do código correspondente pelo usuário antes de avançar para a próxima.*
