Descrição
Divida um plano, especificação ou PRD em issues independentes e facilmente assumíveis no rastreador de projetos, utilizando fatias verticais (tracer bullets). Use quando o usuário desejar converter um plano em issues, criar tickets de implementação ou decompor o trabalho em tarefas menores.
Importante: caso informações necessárias para o próximo passo estejam ausentes, faça perguntas ao usuário para obter os detalhes faltantes.

Transformar em Issues
Divida um plano em issues independentes utilizando fatias verticais (vertical slices / tracer bullets).
Processo
1. Coletar contexto
Trabalhe com tudo o que já estiver disponível no contexto da conversa.
Se o usuário fornecer uma referência de issue (número, URL ou caminho), busque essa issue no rastreador e leia seu conteúdo completo, incluindo comentários.

2. Explorar o código-fonte (opcional)
Caso ainda não tenha explorado o código-base, faça isso para compreender o estado atual do projeto.
Os títulos e descrições das issues devem:

Utilizar a terminologia oficial do domínio do projeto.
Respeitar as ADRs (Architecture Decision Records) relevantes para a área que será modificada.


3. Criar as fatias verticais
Divida o plano em issues do tipo tracer bullet.
Cada issue deve ser uma fatia vertical fina, percorrendo todas as camadas da aplicação de ponta a ponta, e não uma divisão horizontal por camada.
As fatias podem ser:

HITL (Human In The Loop): exigem interação humana, como decisões arquiteturais ou revisão de design.
AFK: podem ser implementadas, testadas e mescladas sem intervenção humana.

Sempre que possível, prefira AFK em vez de HITL.
Regras

Cada fatia deve entregar um fluxo completo através de todas as camadas (banco de dados, API, interface, testes etc.).
Uma fatia concluída deve ser demonstrável ou validável de forma independente.
Prefira muitas fatias pequenas a poucas fatias grandes.


4. Validar com o usuário
Apresente a decomposição proposta em uma lista numerada.
Para cada fatia, exiba:

Título: nome curto e descritivo
Tipo: HITL ou AFK
Bloqueada por: quais outras fatias precisam ser concluídas primeiro (se houver)
Histórias de usuário cobertas: quais histórias de usuário são atendidas (quando existirem no material original)

Em seguida, pergunte ao usuário:

O nível de granularidade está adequado? (muito grosseiro ou muito detalhado)
As dependências estão corretas?
Alguma fatia deve ser unida ou dividida?
As classificações HITL e AFK estão corretas?

Repita esse processo até que o usuário aprove a estrutura.

5. Publicar as issues no rastreador
Após a aprovação da decomposição, publique uma nova issue para cada fatia.
Essas issues devem ser consideradas prontas para agentes AFK, portanto publique-as com os rótulos de triagem apropriados, salvo instrução contrária.
Publique as issues em ordem de dependência (primeiro os bloqueadores), para que seja possível referenciar identificadores reais nos campos de dependência.

Modelo da Issue
Issue Pai
Referência para a issue principal no rastreador.

Omitir esta seção caso a origem não seja uma issue existente.


O que construir
Descrição concisa desta fatia vertical.
Descreva o comportamento de ponta a ponta, focando na experiência e funcionalidade entregues, e não na implementação camada por camada.
Evite:

Caminhos específicos de arquivos
Trechos extensos de código

Exceção: quando um protótipo produzir uma definição precisa (máquina de estados, reducer, schema, formato de tipos etc.) que comunique melhor uma decisão arquitetural do que um texto descritivo.
Nesse caso:

Inclua apenas a parte relevante.
Informe brevemente que a definição veio de um protótipo.
Mantenha somente os trechos que carreguem decisões importantes.


Critérios de aceitação

 Critério 1
 Critério 2
 Critério 3


Bloqueada por

Referência para a issue bloqueadora (se houver)

ou

Nenhuma. Pode ser iniciada imediatamente.


Observação
Não feche nem modifique a issue pai.