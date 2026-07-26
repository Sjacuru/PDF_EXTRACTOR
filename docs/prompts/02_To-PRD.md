# Nome

**to-prd**

# Descrição

Transforme o contexto atual da conversa em um **PRD (Product Requirements Document)** e publique-o no sistema de rastreamento de issues (Issue Tracker) do projeto.

Utilize esta habilidade quando o usuário desejar criar um PRD a partir do contexto atual da conversa.

Esta habilidade deve utilizar o contexto atual da conversa e o entendimento da base de código para produzir o PRD. **Não entreviste o usuário**; apenas sintetize o que já é conhecido.

O sistema de rastreamento de issues e o vocabulário de rótulos (labels) de triagem devem ter sido fornecidos previamente. Caso não tenham sido, solicite ao usuário que os localize e os salve em um arquivo dentro deste projeto, informando também sua localização.

---

# Processo

1. Explore o repositório para compreender o estado atual da base de código, caso isso ainda não tenha sido feito.

2. Utilize, ao longo de todo o PRD, o vocabulário do glossário de domínio do projeto e respeite todas as ADRs (Architecture Decision Records) relacionadas à área que será modificada.

3. Esboce os principais módulos que precisarão ser construídos ou modificados para implementar a funcionalidade.

4. Procure ativamente oportunidades para extrair **módulos profundos (Deep Modules)** que possam ser testados de forma isolada.

   Um **módulo profundo**, em oposição a um **módulo superficial (Shallow Module)**, encapsula uma grande quantidade de funcionalidade por meio de uma interface simples, estável e facilmente testável.

5. Confirme com o usuário se esses módulos correspondem às suas expectativas.

6. Confirme com o usuário quais módulos ele deseja que possuam testes.

7. Escreva o PRD utilizando o modelo abaixo.

8. Publique o PRD no sistema de rastreamento de issues.

9. Aplique o rótulo (label) de triagem **ready-for-agent**. Não é necessária qualquer triagem adicional.

---

# Modelo do PRD

## Problema (Problem Statement)

Descreva o problema enfrentado pelo usuário sob a perspectiva do próprio usuário.

---

## Solução (Solution)

Descreva a solução para o problema sob a perspectiva do usuário.

---

## Histórias de Usuário (User Stories)

Produza uma lista **longa** e numerada de histórias de usuário.

Cada história deve seguir o formato:

> Como um(a) `<tipo de usuário>`, eu quero `<funcionalidade>`, para que `<benefício obtido>`.

Exemplo:

1. Como um cliente de banco em dispositivo móvel, eu quero visualizar o saldo das minhas contas, para que eu possa tomar decisões mais informadas sobre meus gastos.

A lista de histórias de usuário deve ser **extremamente abrangente**, cobrindo todos os aspectos da funcionalidade.

---

## Decisões de Implementação (Implementation Decisions)

Liste todas as decisões de implementação que foram tomadas.

Isso pode incluir, entre outros:

* módulos que serão construídos ou modificados;
* interfaces desses módulos que serão alteradas;
* esclarecimentos técnicos fornecidos pelo desenvolvedor;
* decisões arquiteturais;
* alterações de esquema (schema);
* contratos de API;
* interações específicas entre componentes.

**Não inclua** caminhos específicos de arquivos nem trechos de código, pois eles podem tornar-se obsoletos rapidamente.

**Exceção:** caso um protótipo tenha produzido um trecho de código que represente uma decisão de maneira mais precisa do que uma descrição textual (por exemplo, uma máquina de estados, um reducer, um schema ou uma definição de tipos), esse trecho pode ser incorporado à decisão correspondente. Nesse caso:

* inclua apenas as partes que representam a decisão;
* informe brevemente que o trecho foi originado de um protótipo;
* remova qualquer conteúdo que represente apenas uma demonstração funcional.

---

## Decisões de Teste (Testing Decisions)

Liste todas as decisões relacionadas aos testes.

Inclua:

* uma descrição do que caracteriza um bom teste (testar apenas o comportamento externo, nunca detalhes de implementação);
* quais módulos serão testados;
* referências a testes semelhantes já existentes na base de código (prior art).

---

## Fora do Escopo (Out of Scope)

Descreva claramente quais aspectos **não fazem parte** deste PRD.

---

## Observações Adicionais (Further Notes)

Inclua quaisquer observações adicionais relevantes sobre a funcionalidade.
