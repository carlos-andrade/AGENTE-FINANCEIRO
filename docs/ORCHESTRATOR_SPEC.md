# Especificação do Orquestrador de Agentes

**Projeto:** AGENTE FINANCEIRO  
**Versão documental:** 1.1  
**Escopo:** V1.0 — monólito modular  
**Estado:** especificação técnica alinhada à decisão de roteamento explícito; implementação sujeita à validação local.

---

## 1. Objetivo

Definir responsabilidades, limites, contratos, roteamento e ciclo de vida do orquestrador do AGENTE FINANCEIRO.

O orquestrador coordena tarefas entre agentes, valida a compatibilidade do destino indicado, despacha a execução, valida o resultado e registra o estado da tarefa. Não incorpora lógica analítica própria dos agentes de domínio.

## 2. Decisão arquitetural aprovada: roteamento explícito

Na V1.0, o agente destinatário é obrigatoriamente informado em `TaskRequest.agent_id`.

O orquestrador **não seleciona automaticamente**, não procura um agente alternativo e não altera o destino solicitado. Sua responsabilidade é validar o agente explicitamente indicado.

A política de roteamento verifica:

1. Existência do `agent_id` no `AgentRegistry`.
2. Estado `enabled` do agente.
3. Compatibilidade do domínio solicitado.
4. Compatibilidade do tipo de tarefa solicitado.

Se qualquer validação falhar, a solicitação é rejeitada antes do despacho. Não há fallback para outro agente.

Roteamento automático, balanceamento, seleção por prioridade ou escolha baseada em disponibilidade são possibilidades futuras e exigem decisão arquitetural e evolução explícita do contrato. Não fazem parte da V1.0.

## 3. Escopo da V1.0

### 3.1 Incluído no desenho e implementação atual

- Recepção de `TaskRequest`.
- Uso obrigatório do `TaskRequest.agent_id` como destino.
- Validação do destino no registro de agentes.
- Validação de domínio e tipo de tarefa.
- Despacho síncrono por abstração `AgentExecutor`.
- Recepção e validação de `TaskResult`.
- Verificação de `task_id`, `agent_id` e `domain` do resultado.
- Rastreamento em memória do ciclo de vida.
- Tratamento de rejeição, falha, sucesso e resultado parcial.
- Testes unitários com executores simulados.

### 3.2 Fora do escopo

- Roteamento ou seleção automática de agentes.
- Fallback para agentes alternativos.
- Execução distribuída.
- Filas externas, mensageria, HTTP ou RPC.
- Persistência durável do histórico.
- Timeout, retries e concorrência controlada.
- Interface gráfica de administração.
- Envio de ordens, movimentação de recursos ou operação de contas financeiras.

A V1.0 permanece somente leitura. Nenhuma capacidade de execução financeira é concedida pelo orquestrador.

## 4. Componentes e responsabilidades

| Componente | Responsabilidade |
|---|---|
| `OrchestratorService` | Coordenar validação, roteamento, execução e encerramento. |
| `AgentRegistry` | Registrar, consultar e remover descritores de agentes em memória. |
| `AgentDescriptor` | Declarar identificador, domínios, tipos de tarefa e habilitação. |
| `RoutingPolicy` | Validar o agente solicitado; não escolher outro agente. |
| `AgentExecutor` | Abstração síncrona para executar a tarefa no agente validado. |
| `ExecutionTracker` | Registrar estados e histórico em memória. |
| `TaskRequest` | Contrato de entrada, incluindo `agent_id` obrigatório. |
| `TaskResult` | Contrato de saída do agente. |

## 5. Fluxo operacional

1. Receber `TaskRequest`.
2. Criar registro `RECEIVED`.
3. Avançar para `VALIDATING`.
4. Avançar para `ROUTING`.
5. Consultar exatamente o agente identificado por `request.agent_id`.
6. Validar existência, habilitação, domínio e tipo de tarefa.
7. Em caso de incompatibilidade, encerrar como `REJECTED`, sem despacho.
8. Em caso de compatibilidade, avançar para `DISPATCHED` e `RUNNING`.
9. Invocar `AgentExecutor.execute(agent, request)`.
10. Em exceção do executor, encerrar como `FAILED`.
11. Ao receber resposta, avançar para `RESULT_RECEIVED` e `RESULT_VALIDATING`.
12. Validar tipo e identidade do resultado.
13. Em divergência, encerrar como `FAILED`, sem aceitar o resultado.
14. Mapear o `TaskStatus` validado para o estado terminal do orquestrador.

O orquestrador não altera silenciosamente os identificadores nem tenta executar a solicitação em outro agente.

## 6. Ciclo de vida e transições

Estados definidos:

- `RECEIVED`
- `VALIDATING`
- `ROUTING`
- `DISPATCHED`
- `RUNNING`
- `RESULT_RECEIVED`
- `RESULT_VALIDATING`
- `COMPLETED`
- `PARTIAL`
- `FAILED`
- `REJECTED`
- `CANCELLED`

Transições relevantes:

| Estado de origem | Estados permitidos |
|---|---|
| `RECEIVED` | `VALIDATING`, `CANCELLED` |
| `VALIDATING` | `ROUTING`, `REJECTED`, `FAILED`, `CANCELLED` |
| `ROUTING` | `DISPATCHED`, `REJECTED`, `FAILED`, `CANCELLED` |
| `DISPATCHED` | `RUNNING`, `FAILED`, `CANCELLED` |
| `RUNNING` | `RESULT_RECEIVED`, `FAILED`, `CANCELLED` |
| `RESULT_RECEIVED` | `RESULT_VALIDATING`, `FAILED` |
| `RESULT_VALIDATING` | `COMPLETED`, `PARTIAL`, `FAILED`, `REJECTED` |

`REJECTED` possui dois caminhos distintos: rejeição de roteamento antes do despacho e rejeição válida devolvida pelo agente após a validação do resultado.

`TaskStatus.REJECTED` exige `result=None`, conforme `TaskResult`. Uma rejeição válida do agente deve encerrar o rastreador em `OrchestrationState.REJECTED`, sem ser convertida em falha técnica.

## 7. Integridade do resultado

O resultado somente será aceito se:

- For uma instância válida de `TaskResult`.
- `result.task_id` corresponder a `request.task_id`.
- `result.agent_id` corresponder ao `request.agent_id`.
- `result.agent_id` corresponder ao agente efetivamente despachado.
- `result.domain` corresponder ao domínio solicitado.
- As regras internas de consistência de `TaskResult` forem respeitadas.

Resultado inconsistente não poderá ser tratado como sucesso ou resultado parcial. O serviço produz `FAILED` com advertência `RESULT_IDENTITY_MISMATCH`.

## 8. Registro de agentes

`AgentRegistry` mantém descritores em memória, com acesso protegido por `RLock`.

O registro aceita somente `AgentDescriptor`. Duplicidade de identificador produz `DuplicateAgentError`. Consulta a identificador inexistente produz `AgentNotFoundError`.

O registro não instancia agentes, não executa tarefas e não persiste dados.

## 9. Tratamento de falhas

- **Destino inexistente ou incompatível:** `REJECTED`, antes do despacho.
- **Exceção do executor:** `FAILED`, com advertência `AGENT_EXECUTION_FAILED`.
- **Tipo ou identidade de resultado inválidos:** `FAILED`, com advertência `RESULT_IDENTITY_MISMATCH`.
- **Resultado `FAILED` válido:** estado terminal `FAILED`.
- **Resultado `PARTIAL` válido:** estado terminal `PARTIAL`.
- **Resultado `REJECTED` válido:** estado terminal `REJECTED`.
- **Resultado `SUCCESS` válido:** estado terminal `COMPLETED`.

As mensagens de erro não devem incluir credenciais, tokens ou segredos.

## 10. Limites e itens não implementados

A implementação atual é síncrona e mantém o rastreamento somente em memória. Não comprova persistência, recuperação após reinicialização, timeout, retries, cancelamento operacional, execução concorrente, observabilidade distribuída ou integração com agentes de domínio reais.

Esses mecanismos dependem de decisões e especificações próprias. Não devem ser inferidos a partir da existência dos componentes atuais.

## 11. Critérios de validação

A validação local deverá demonstrar:

1. Registro e consulta de `AgentDescriptor`.
2. Rejeição de objeto incorreto no registro.
3. Roteamento para o agente explicitamente indicado.
4. Rejeição de agente inexistente, desabilitado ou incompatível.
5. Ausência de seleção alternativa.
6. Execução simulada com resultado `SUCCESS`.
7. Execução simulada com resultado `PARTIAL`.
8. Execução simulada com resultado `FAILED`.
9. Execução simulada com resultado `REJECTED`.
10. Tratamento de exceção do executor.
11. Rejeição de resultados com `task_id`, `agent_id` ou `domain` divergentes.
12. Rejeição de objeto que não seja `TaskResult`.
13. Validação de tipos e transições do `ExecutionTracker`.
14. Ruff e suíte unitária aprovados no ambiente local.

A existência desta especificação não comprova que os critérios foram executados ou aprovados.

## 12. Estado e evolução

**Decisão aprovada:** roteamento explícito por `TaskRequest.agent_id` na V1.0.

**Implementação:** componentes do orquestrador presentes na branch `main`, sujeitos à aplicação desta correção e validação local.

**Pendente:** persistência, timeout, retries, concorrência, cancelamento operacional, auditoria durável, métricas e integração com agentes de domínio reais.

Roteamento automático permanece fora do escopo da V1.0 e não deve ser introduzido sem nova decisão explícita.
