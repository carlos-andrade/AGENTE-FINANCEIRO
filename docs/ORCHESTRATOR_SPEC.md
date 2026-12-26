
# Especificação do Orquestrador — AGENTE FINANCEIRO

**Documento:** ORCHESTRATOR_SPEC.md  
**Versão:** 1.0  
**Estado:** PROPOSTA TÉCNICA  
**Escopo:** V1.0  
**Componente:** Core / Orquestração  
**Dependência conceitual:** Contratos tipados entre agentes

---

## 1. Objetivo

Definir a arquitetura lógica, as responsabilidades, o ciclo de vida das tarefas e os critérios de aceitação do orquestrador do AGENTE FINANCEIRO.

O orquestrador será responsável por coordenar a execução de tarefas entre os agentes do sistema, garantindo:

- Validação dos contratos de entrada e saída.
- Seleção controlada do agente responsável.
- Encaminhamento de tarefas.
- Controle do ciclo de vida da execução.
- Propagação de proveniência e temporalidade.
- Registro de advertências, falhas e resultados.
- Rastreabilidade entre tarefas relacionadas.
- Isolamento entre coordenação e lógica de domínio.

O orquestrador não deverá executar diretamente análises especializadas que pertençam aos agentes de domínio.

## 2. Escopo da V1.0

A primeira versão deverá estabelecer uma camada de coordenação modular, executada dentro do monólito da aplicação.

### 2.1 Incluído

1. Recepção de uma solicitação de tarefa.
2. Validação do envelope `TaskRequest`.
3. Verificação de compatibilidade da versão do contrato.
4. Identificação do agente destinatário.
5. Verificação de disponibilidade e capacidade declarada do agente.
6. Encaminhamento da solicitação.
7. Recepção e validação de `TaskResult`.
8. Verificação da correspondência entre tarefa solicitada e resultado recebido.
9. Controle dos estados da execução.
10. Propagação de advertências, evidências e referências de proveniência.
11. Tratamento controlado de falhas.
12. Registro estruturado dos eventos relevantes.

### 2.2 Fora do escopo inicial

Não fazem parte desta especificação como funcionalidades já implementadas:

- Execução distribuída entre servidores.
- Filas externas e mensageria.
- Comunicação HTTP ou RPC entre agentes.
- Escalonamento automático de infraestrutura.
- Execução autônoma de ordens financeiras.
- Acesso de escrita a corretoras ou exchanges.
- Movimentação de recursos financeiros.
- Aprendizado automático com resultados de execução.
- Retentativas automáticas sem política aprovada.
- Persistência definitiva de tarefas sem definição do mecanismo de armazenamento.
- Interface gráfica de administração.

A inclusão futura desses recursos dependerá de decisão arquitetural e documentação própria.

## 3. Princípios arquiteturais

### 3.1 Separação de responsabilidades

O orquestrador coordena. Os agentes executam tarefas especializadas.

O orquestrador não deverá incorporar regras de análise da B3, macroeconomia, mercados internacionais ou criptoativos.

### 3.2 Contratos tipados

A comunicação interna deverá utilizar os modelos definidos em `core/contracts.py`.

Tipos centrais:

- `TaskRequest`
- `TaskConstraints`
- `DataReference`
- `ContractWarning`
- `TaskResult`

A versão do contrato deverá ser verificada antes da execução.

### 3.3 Determinismo

Dadas a mesma solicitação, a mesma configuração de agentes e as mesmas condições operacionais, a decisão de roteamento deverá ser reproduzível.

Critérios de seleção não poderão depender de escolhas arbitrárias ou de estado oculto.

### 3.4 Rastreabilidade

Toda execução deverá preservar, quando aplicável:

- Identificador da tarefa.
- Identificador da tarefa de origem.
- Identificador do agente responsável.
- Versão do contrato.
- Instante de solicitação.
- Instante de execução.
- Estado final.
- Referências de dados.
- Advertências.
- Evidências.

### 3.5 Segurança

O orquestrador deverá operar com o princípio do menor privilégio.

Na V1.0, nenhuma tarefa poderá autorizar envio de ordens, movimentação de recursos ou operação de contas financeiras.

## 4. Responsabilidades do orquestrador

### 4.1 Recepção

Receber um objeto `TaskRequest`.

A recepção não deverá executar a tarefa imediatamente.

### 4.2 Validação

Verificar:

- Estrutura do contrato.
- Versão compatível.
- Identificadores válidos.
- Domínio informado.
- Tipo de tarefa.
- Parâmetros.
- Restrições.
- Referências de dados, quando existentes.

Solicitações inválidas deverão ser rejeitadas antes do despacho.

### 4.3 Seleção do agente

O orquestrador deverá consultar um registro de agentes.

A seleção deverá considerar:

1. Domínio atendido.
2. Tipo de tarefa suportado.
3. Capacidade declarada.
4. Estado operacional.
5. Restrições da solicitação.
6. Compatibilidade entre a tarefa e o agente.

A seleção não deverá ser feita por simples correspondência textual sem validação.

Se nenhum agente compatível estiver disponível, a tarefa não deverá ser encaminhada.

### 4.4 Despacho

Após a validação e seleção, o orquestrador encaminhará a solicitação ao agente selecionado.

O mecanismo de despacho deverá ser abstraído por uma interface interna, evitando dependência direta do orquestrador em implementações específicas de agentes.

### 4.5 Recepção do resultado

O resultado deverá ser validado como `TaskResult`.

O orquestrador deverá verificar, no mínimo:

- Integridade estrutural.
- Versão do contrato.
- Correspondência do `task_id`.
- Identificação do agente.
- Estado declarado.
- Temporalidade.
- Referências de proveniência.
- Advertências e evidências.

Um resultado incompatível com a solicitação não poderá ser aceito como conclusão válida.

### 4.6 Encerramento

Depois da validação, o orquestrador deverá registrar o resultado e concluir o ciclo da tarefa.

Resultados parciais não deverão ser convertidos artificialmente em sucesso integral.

## 5. Ciclo de vida da tarefa

O ciclo lógico proposto é:

1. RECEIVED — solicitação recebida.
2. VALIDATING — contrato em validação.
3. REJECTED — solicitação rejeitada.
4. ROUTING — seleção do agente.
5. DISPATCHED — tarefa encaminhada.
6. RUNNING — agente executando.
7. RESULT_RECEIVED — resultado recebido.
8. RESULT_VALIDATING — resultado em validação.
9. COMPLETED — execução concluída.
10. PARTIAL — execução concluída com resultado parcial.
11. FAILED — execução encerrada com falha.
12. CANCELLED — execução cancelada.

Esses estados representam o ciclo operacional do orquestrador. Não substituem os estados de resultado definidos no contrato `TaskResult`.

### 5.1 Regras de transição

- Uma solicitação inválida deverá terminar em `REJECTED`.
- Uma solicitação válida poderá avançar para `ROUTING`.
- O despacho somente poderá ocorrer após a seleção de um agente compatível.
- `RUNNING` pressupõe que o agente aceitou a execução.
- O resultado recebido deverá passar por validação.
- `COMPLETED` exige resultado válido com estado `SUCCESS`.
- `PARTIAL` exige resultado válido com estado `PARTIAL`.
- `FAILED` representa falha operacional ou resultado de falha validado.
- `CANCELLED` representa cancelamento reconhecido pelo mecanismo de execução.

Nenhuma transição deverá ser presumida apenas porque uma chamada foi iniciada.

## 6. Registro de agentes

O sistema deverá possuir um registro central de agentes, denominado conceitualmente `AgentRegistry`.

Responsabilidades:

- Registrar agentes disponíveis.
- Identificar seus domínios.
- Identificar tipos de tarefas suportados.
- Consultar estado operacional.
- Fornecer informações necessárias ao roteamento.

O registro deverá separar a descrição das capacidades da implementação concreta do agente.

### 6.1 Capacidades declaradas

Cada agente deverá declarar, no mínimo:

- Identificador.
- Domínios atendidos.
- Tipos de tarefa suportados.
- Versões de contrato compatíveis.
- Estado de disponibilidade.

A estrutura executável desse registro será definida durante a implementação.

## 7. Interface de execução dos agentes

O orquestrador deverá depender de uma abstração de execução, e não de agentes concretos.

A interface conceitual deverá:

1. Receber um `TaskRequest`.
2. Executar a tarefa correspondente.
3. Retornar um `TaskResult`.
4. Preservar os identificadores e a proveniência.
5. Informar falhas de execução de maneira estruturada.

A assinatura Python definitiva deverá ser estabelecida após a revisão dos contratos locais e da estrutura atual do pacote.

Não se deve criar uma interface incompatível com os modelos já implementados.

## 8. Tratamento de falhas

As falhas deverão ser classificadas para evitar que situações distintas sejam tratadas como equivalentes.

### 8.1 Falha de validação

Ocorre quando a solicitação ou o resultado não respeita o contrato.

Comportamento esperado: rejeitar o objeto inválido e registrar a causa.

### 8.2 Agente indisponível

Ocorre quando não existe agente compatível em condição de execução.

Comportamento esperado: não despachar e registrar a indisponibilidade.

### 8.3 Falha de execução

Ocorre quando o agente não consegue concluir a tarefa.

Comportamento esperado: registrar a falha e preservar o contexto disponível.

### 8.4 Falha de comunicação

Ocorre quando o mecanismo de despacho ou recepção não consegue concluir a interação.

Comportamento esperado: registrar a falha operacional e não declarar sucesso.

### 8.5 Resultado inconsistente

Ocorre quando o resultado recebido não corresponde à tarefa ou viola as regras de integridade.

Comportamento esperado: rejeitar o resultado e registrar a inconsistência.

## 9. Timeout, cancelamento e retentativas

Esses mecanismos exigem política explícita.

### 9.1 Timeout

A execução deverá possuir limite temporal configurável.

O mecanismo deverá distinguir:

- Tempo de espera pelo agente.
- Tempo de execução.
- Tempo de recepção e validação do resultado.

Os valores padrão e a origem da configuração permanecem pendentes de decisão.

### 9.2 Cancelamento

O cancelamento deverá ser uma operação controlada.

O orquestrador deverá registrar a solicitação e o reconhecimento do cancelamento.

Não deverá declarar uma tarefa cancelada enquanto o mecanismo de execução não confirmar que ela foi interrompida ou encerrada.

### 9.3 Retentativas

Retentativas automáticas não serão habilitadas por padrão na primeira implementação.

Antes de implementá-las, será necessário definir:

- Quais falhas permitem nova tentativa.
- Número máximo de tentativas.
- Intervalo entre tentativas.
- Estratégia de espera.
- Idempotência.
- Tratamento de resultados duplicados.
- Preservação do identificador da tarefa original.

Uma nova tentativa não poderá provocar execução financeira duplicada. A V1.0 não executa operações financeiras, mas a regra de idempotência deverá existir desde a arquitetura inicial.

## 10. Proveniência e auditoria

A execução deverá preservar as informações necessárias à reconstrução do fluxo.

O registro de auditoria deverá permitir responder:

- Qual solicitação foi recebida?
- Qual agente foi selecionado?
- Por que esse agente foi selecionado?
- Quando o despacho ocorreu?
- Qual resultado foi recebido?
- O resultado foi validado?
- Quais advertências foram produzidas?
- Quais fontes e referências sustentam o resultado?
- Qual foi o estado final?

A auditoria não deverá depender exclusivamente de mensagens de texto livre.

Os dados de origem deverão preservar, sempre que aplicável, fonte, identificador, instante, unidade, periodicidade e metodologia.

## 11. Observabilidade

O orquestrador deverá produzir registros estruturados para:

- Recepção de tarefas.
- Validação.
- Seleção de agentes.
- Despacho.
- Início de execução.
- Recepção de resultados.
- Validação de resultados.
- Encerramento.
- Falhas e cancelamentos.

Métricas futuras poderão incluir:

- Quantidade de tarefas recebidas.
- Quantidade de tarefas concluídas.
- Taxa de falhas.
- Taxa de resultados parciais.
- Tempo de espera.
- Tempo de execução.
- Tempo total do ciclo.
- Distribuição de tarefas por agente.

Métricas não deverão ser confundidas com evidências de desempenho financeiro.

## 12. Segurança e limites operacionais

A V1.0 deverá manter os seguintes limites:

- Conectores externos somente para leitura.
- Nenhum envio de ordens.
- Nenhuma movimentação de recursos.
- Nenhuma operação de contas de corretoras ou exchanges.
- Nenhuma exposição de credenciais em logs.
- Nenhuma inclusão de tokens ou segredos nos contratos.
- Validação dos dados recebidos de fontes externas.
- Separação entre dados observados, cálculos e inferências.

O orquestrador não deverá ampliar permissões de agentes.

## 13. Arquitetura lógica proposta

A organização conceitual será:

- Orchestrator: coordenação do ciclo de vida.
- AgentRegistry: registro e consulta de agentes.
- AgentExecutor: abstração de execução.
- ContractValidator: validação de contratos.
- RoutingPolicy: critérios de seleção.
- ExecutionTracker: acompanhamento dos estados.
- AuditRecorder: registro de eventos e proveniência.

Esses nomes representam responsabilidades arquiteturais. Não significam que classes ou módulos com esses nomes já existam.

A implementação deverá preservar o monólito modular e evitar abstrações desnecessárias.

## 14. Critérios de aceitação

A implementação futura somente será considerada aceita quando demonstrar:

1. Recepção de `TaskRequest` válido.
2. Rejeição de solicitação inválida.
3. Identificação correta de agente compatível.
4. Rejeição quando não houver agente compatível.
5. Despacho para o agente selecionado.
6. Recepção de `TaskResult`.
7. Rejeição de resultado incompatível.
8. Preservação dos identificadores de tarefa.
9. Preservação de advertências e proveniência.
10. Transições de estado válidas.
11. Tratamento de falhas sem declarar sucesso indevido.
12. Registro dos eventos relevantes.
13. Testes unitários para os caminhos normais e excepcionais.
14. Testes de integração entre orquestrador e agente simulado.
15. Execução limpa do Ruff e da suíte de testes.

Nenhum critério será considerado atendido apenas pela existência deste documento.

## 15. Estratégia de implementação

A implementação deverá ocorrer em etapas pequenas e verificáveis.

### Etapa 1 — Revisão das dependências

- Confirmar os contratos tipados no ambiente local.
- Confirmar a estrutura atual de `core/`.
- Identificar interfaces e configurações já existentes.
- Evitar duplicação de responsabilidades.

### Etapa 2 — Registro de agentes

- Definir o modelo de capacidade.
- Implementar o registro.
- Testar registro, consulta e indisponibilidade.

### Etapa 3 — Política de roteamento

- Definir critérios determinísticos.
- Implementar seleção.
- Testar compatibilidade e ausência de agente elegível.

### Etapa 4 — Execução

- Definir a abstração de execução.
- Implementar despacho interno.
- Integrar agente simulado.
- Validar o retorno.

### Etapa 5 — Ciclo de vida

- Implementar transições de estado.
- Tratar rejeição, falha e resultado parcial.
- Testar caminhos excepcionais.

### Etapa 6 — Auditoria e observabilidade

- Estruturar eventos.
- Preservar proveniência.
- Testar rastreabilidade ponta a ponta.

### Etapa 7 — Validação

- Ruff.
- Pytest unitário.
- Pytest de integração.
- Revisão de cobertura.
- Revisão dos limites de segurança.

## 16. Decisões pendentes

Os itens abaixo permanecem como propostas, não decisões aprovadas:

1. Mecanismo de persistência do histórico de execução.
2. Modelo de configuração de timeout.
3. Política de cancelamento.
4. Política de retentativas.
5. Estratégia de concorrência.
6. Limites de execução simultânea por agente.
7. Política de prioridade entre tarefas.
8. Formato definitivo dos eventos de auditoria.
9. Interface executável do `AgentExecutor`.
10. Estratégia de recuperação após reinicialização da aplicação.

Essas decisões deverão ser tomadas antes da implementação dos mecanismos correspondentes.

## 17. Relação com os contratos entre agentes

Esta especificação depende dos contratos definidos em `docs/AGENT_CONTRACTS.md` e implementados em `core/contracts.py`.

A especificação do orquestrador não substitui os contratos.

Alterações nos contratos deverão ser avaliadas quanto à compatibilidade com o ciclo de vida, o roteamento e a execução.

A versão dos contratos e a versão do orquestrador deverão ser controladas de maneira independente.

## 18. Estado documental

**Estado:** PROPOSTA TÉCNICA.

Este documento especifica o comportamento esperado do orquestrador. Não comprova implementação, integração, persistência ou execução operacional.

A implementação somente poderá ser classificada como concluída após evidência de código, testes identificáveis e validação dos critérios de aceitação.
