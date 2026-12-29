# Contratos de Comunicação entre Agentes

**Projeto:** AGENTE FINANCEIRO
**Versão do contrato:** 1.0
**Módulo de implementação:** `src/agente_financeiro/core/contracts.py`
**Testes:** `tests/unit/test_contracts.py`
**Estado:** Implementado e validado por testes unitários

---

## 1. Objetivo 

Definir o padrão tipado de comunicação entre os componentes do AGENTE FINANCEIRO, estabelecendo envelopes consistentes para solicitação e retorno de tarefas.

Os contratos constituem a fronteira estrutural de comunicação entre o futuro orquestrador, agentes de domínio e demais componentes internos.

A implementação utiliza modelos Pydantic para validação de dados, tipagem, controle de campos, normalização temporal e proteção contra alterações acidentais dos objetos contratados.

Os contratos não executam tarefas, não realizam coleta de dados, não calculam indicadores, não consultam fontes externas e não implementam persistência.

## 2. Escopo da V1.0

A versão 1.0 estabelece:

- Envelope tipado de solicitação de tarefas.
- Envelope tipado de resultados.
- Identificação e versionamento dos contratos.
- Identificação de tarefas e relacionamento entre tarefas.
- Restrições de execução.
- Referências estruturadas a dados e fontes.
- Identificadores de evidências e proveniência.
- Advertências estruturadas.
- Estados de execução.
- Normalização de timestamps para UTC.
- Validação de consistência dos dados.
- Imutabilidade dos modelos e proteção recursiva dos dados estruturados.

A V1.0 permanece exclusivamente de leitura. Os contratos não autorizam envio de ordens, movimentação de recursos ou execução de operações em corretoras e exchanges.

## 3. Versionamento

A versão atual é identificada por:

`CONTRACT_VERSION = "1.0"`

Os modelos `TaskRequest` e `TaskResult` restringem o campo `contract_version` à versão 1.0.

Uma alteração incompatível na estrutura ou na semântica dos contratos deverá ser tratada por uma nova versão, preservando a compatibilidade necessária com os componentes que ainda utilizarem versões anteriores.

Não se deve alterar silenciosamente a semântica de um contrato já publicado.

## 4. Modelos implementados

### 4.1 ContractBaseModel

Classe-base compartilhada pelos modelos contratuais.

Configurações:

- `extra="forbid"`: rejeita campos não declarados.
- `frozen=True`: impede atribuições posteriores aos campos do modelo.
- `str_strip_whitespace=True`: remove espaços nas extremidades de strings.

Os modelos que contêm estruturas JSON também aplicam congelamento recursivo dos dados para impedir alterações acidentais em estruturas internas.

Essa proteção não deve ser interpretada como uma fronteira de segurança contra código deliberadamente malicioso.

### 4.2 TaskRequest

Representa uma solicitação de tarefa enviada a um agente.

| Campo | Tipo | Descrição |
|---|---|---|
| `contract_version` | Literal | Versão fixa do contrato: 1.0. |
| `task_id` | UUID | Identificador único da tarefa, gerado automaticamente quando omitido. |
| `parent_task_id` | UUID ou None | Identificador da tarefa de origem, quando houver. |
| `agent_id` | string | Identificador do agente destinatário. |
| `domain` | Domain | Domínio ao qual a tarefa pertence. |
| `task_type` | string | Identificador do tipo de tarefa solicitado. |
| `requested_at` | datetime | Instante da solicitação. |
| `parameters` | dict JSON | Parâmetros estruturados da solicitação. |
| `constraints` | TaskConstraints | Restrições aplicáveis à execução. |

Validações implementadas:

- Geração automática de UUID quando aplicável.
- Identificação do agente e do tipo de tarefa por padrões definidos.
- Rejeição de campos desconhecidos.
- Rejeição de timestamps sem fuso horário.
- Normalização dos timestamps para UTC.
- Rejeição de uma tarefa que referencie a si própria como tarefa de origem.
- Proteção recursiva dos parâmetros estruturados.

### 4.3 TaskConstraints

Representa os limites e as condições de execução.

| Campo | Tipo | Descrição |
|---|---|---|
| `date_from` | date ou None | Data inicial do intervalo solicitado. |
| `date_to` | date ou None | Data final do intervalo solicitado. |
| `reference_date` | date ou None | Data de referência. |
| `max_data_age_seconds` | int ou None | Idade máxima permitida para os dados, em segundos. |
| `require_evidence` | bool | Indica se a tarefa exige evidências. |
| `allow_estimates` | bool | Indica se estimativas são permitidas. |
| `read_only` | Literal[True] | Restringe o contrato ao modo de leitura. |

Validações implementadas:

- Rejeição de intervalos em que `date_to` seja anterior a `date_from`.
- Rejeição de valores negativos em `max_data_age_seconds`.
- Rejeição de qualquer valor diferente de `True` em `read_only`.

A existência do campo `read_only` expressa uma restrição contratual. A aplicação efetiva dessa restrição também dependerá dos componentes executores e de seus controles operacionais.

### 4.4 DataReference

Representa uma referência rastreável a dados utilizados durante o processamento.

| Campo | Tipo | Descrição |
|---|---|---|
| `reference_id` | UUID | Identificador da referência, gerado automaticamente. |
| `source_id` | UUID | Identificador da fonte de origem. |
| `data_kind` | DataKind | Classificação do tipo de dado. |
| `data_as_of` | datetime ou None | Referência temporal dos dados. |
| `published_at` | datetime ou None | Instante de publicação da informação. |
| `collected_at` | datetime | Instante da coleta, gerado automaticamente quando omitido. |
| `frequency` | DataFrequency ou None | Frequência dos dados. |
| `unit` | string ou None | Unidade de medida. |
| `currency` | string ou None | Código de moeda com três letras maiúsculas. |
| `quality` | DataQuality | Classificação da qualidade dos dados. |
| `evidence_ids` | tuple de UUID | Identificadores das evidências associadas. |
| `provenance_ids` | tuple de UUID | Identificadores das referências de proveniência. |

Validações implementadas:

- Geração automática do identificador da referência.
- Geração automática do timestamp de coleta.
- Normalização dos timestamps para UTC.
- Rejeição de timestamps sem fuso horário.
- Validação do formato do código de moeda.
- Rejeição de identificadores duplicados de evidência.
- Rejeição de identificadores duplicados de proveniência.

A referência identifica e organiza informações sobre a origem dos dados. Ela não comprova, por si só, a autenticidade ou a qualidade da fonte.

### 4.5 ContractWarning

Representa uma advertência estruturada produzida durante o processamento.

| Campo | Tipo | Descrição |
|---|---|---|
| `code` | string | Código identificador da advertência. |
| `message` | string | Descrição textual da ocorrência. |
| `severity` | WarningSeverity | Nível de severidade. |
| `details` | dict JSON | Informações complementares estruturadas. |

Severidades disponíveis:

- `INFO`
- `WARNING`
- `ERROR`

O código segue um padrão de letras maiúsculas, números e sublinhados, começando por uma letra maiúscula.

O campo `details` permite informações complementares estruturadas sem depender exclusivamente de texto livre.

### 4.6 TaskResult

Representa o resultado produzido por um agente após uma solicitação.

| Campo | Tipo | Descrição |
|---|---|---|
| `contract_version` | Literal | Versão fixa do contrato: 1.0. |
| `task_id` | UUID | Identificador da tarefa correspondente. |
| `agent_id` | string | Identificador do agente responsável pelo resultado. |
| `domain` | Domain | Domínio do processamento. |
| `status` | TaskStatus | Estado final da tarefa. |
| `generated_at` | datetime | Instante de geração do resultado. |
| `data_as_of` | datetime ou None | Referência temporal dos dados utilizados. |
| `result` | dict JSON ou None | Conteúdo estruturado do resultado. |
| `sources` | tuple de DataReference | Referências aos dados utilizados. |
| `evidence_ids` | tuple de UUID | Identificadores das evidências associadas. |
| `provenance_ids` | tuple de UUID | Identificadores da proveniência associada. |
| `warnings` | tuple de ContractWarning | Advertências produzidas durante o processamento. |

Validações implementadas:

- Normalização dos timestamps para UTC.
- Rejeição de timestamps sem fuso horário.
- Rejeição de identificadores duplicados de evidência.
- Rejeição de identificadores duplicados de proveniência.
- Proteção recursiva do conteúdo estruturado.
- Verificação de consistência entre o estado e a presença do resultado.

## 5. Estados de execução

O enum `TaskStatus` define quatro estados:

| Estado | Significado | Exigência sobre `result` |
|---|---|---|
| `SUCCESS` | Processamento concluído com sucesso. | Deve conter resultado estruturado. |
| `PARTIAL` | Processamento concluído parcialmente. | Deve conter resultado estruturado. |
| `FAILED` | Processamento não concluído por falha. | Deve ser None. |
| `REJECTED` | Solicitação rejeitada. | Deve ser None. |

A validação impede que um resultado de negócio seja apresentado como resultado de uma tarefa com estado `FAILED` ou `REJECTED`.

O contrato não implementa a máquina de estados, o agendamento, as tentativas, os timeouts ou a recuperação de tarefas. Esses comportamentos pertencem a componentes de execução ainda separados dos modelos contratuais.

## 6. Temporalidade e UTC

Os timestamps contratuais devem possuir informação explícita de fuso horário.

A implementação:

1. Rejeita valores sem fuso horário.
2. Aceita timestamps com fuso horário válido.
3. Normaliza os valores aceitos para UTC.

Os campos temporais não são intercambiáveis:

- `requested_at`: momento da solicitação.
- `generated_at`: momento da geração do resultado.
- `collected_at`: momento da coleta.
- `published_at`: momento da publicação pela fonte.
- `data_as_of`: referência temporal dos dados.

Essa distinção é necessária para preservar a integridade temporal e permitir análises posteriores sobre atualização, latência e defasagem dos dados.

## 7. Proveniência e evidências

A estrutura de rastreabilidade utiliza identificadores UUID para relacionar referências, evidências e proveniência.

Os contratos distinguem:

- `source_id`: identificação da fonte.
- `reference_id`: identificação da referência de dados.
- `evidence_ids`: identificadores das evidências.
- `provenance_ids`: identificadores da proveniência.

O modelo organiza as referências, mas não implementa armazenamento de evidências, resolução de identificadores, auditoria externa ou verificação documental.

A responsabilidade por manter os registros efetivamente disponíveis e verificáveis deverá ser atribuída aos componentes de dados e auditoria.

## 8. Estruturas JSON e imutabilidade

Os campos estruturados dos contratos utilizam valores compatíveis com JSON.

A implementação protege os modelos contra alterações acidentais após sua criação, incluindo estruturas aninhadas nos campos:

- `TaskRequest.parameters`
- `ContractWarning.details`
- `TaskResult.result`

A proteção recursiva também separa os dados internos das referências mutáveis originalmente fornecidas na entrada.

Essa imutabilidade é uma proteção de integridade dentro do uso normal dos modelos. Não substitui isolamento de processos, controles de acesso, validação de entrada externa ou mecanismos de segurança.

A serialização dos modelos deverá preservar os tipos e valores necessários à comunicação entre componentes.

## 9. Regras de comunicação

Os componentes que utilizarem os contratos devem observar as seguintes regras:

1. Utilizar os modelos tipados para estruturar solicitações e resultados.
2. Respeitar a versão do contrato.
3. Não adicionar campos não declarados.
4. Preservar os identificadores das tarefas.
5. Manter a distinção entre sucesso, resultado parcial, falha e rejeição.
6. Não utilizar texto livre como único formato de integração.
7. Preservar a temporalidade dos dados.
8. Propagar referências de fontes, evidências e proveniência quando disponíveis.
9. Não converter inferências em fatos observados.
10. Não omitir advertências relevantes.
11. Respeitar as restrições de leitura da V1.0.

## 10. Limites da implementação atual

Os contratos implementados não representam um sistema completo de comunicação ou execução distribuída.

Não estão implementados por este módulo:

- Orquestrador de tarefas.
- Registro e descoberta de agentes.
- Despacho e distribuição de tarefas.
- Comunicação HTTP, RPC, filas ou mensageria.
- Persistência dos envelopes.
- Controle de concorrência.
- Retentativas automáticas.
- Timeouts e cancelamento.
- Máquina de estados operacional.
- Gestão de credenciais.
- Autenticação e autorização entre agentes.
- Validação da autenticidade de fontes externas.
- Execução de cálculos financeiros.
- Coleta de dados de mercado.
- Envio de ordens ou movimentação de recursos.

Essas funcionalidades exigem módulos próprios, contratos adicionais e testes específicos.

## 11. Testes e validação

A implementação dos contratos foi submetida às seguintes verificações, com resultados registrados no ambiente de desenvolvimento:

| Verificação | Resultado registrado |
|---|---:|
| Ruff nos arquivos de contratos e testes | Aprovado |
| Testes específicos de contratos | 37 aprovados |
| Testes unitários do projeto | 172 aprovados |

Ambiente registrado: Python 3.12.10, pytest 8.4.2.

Os testes cobrem, entre outros aspectos:

- Geração de identificadores.
- Versionamento.
- Validação de campos.
- Identificadores de agentes.
- Normalização temporal.
- Rejeição de timestamps sem fuso.
- Restrições de datas.
- Modo somente leitura.
- Validação de referências.
- Estados dos resultados.
- Advertências estruturadas.
- Imutabilidade dos modelos.
- Proteção recursiva de estruturas JSON.
- Separação dos dados internos em relação aos objetos de entrada.

Os resultados acima correspondem à execução registrada. Uma nova alteração no código exige nova execução dos testes para confirmar a manutenção desses resultados.

## 12. Critérios para evolução

Antes de ampliar os contratos, qualquer alteração deverá considerar:

- Compatibilidade entre versões.
- Preservação dos identificadores.
- Integridade temporal.
- Proveniência e rastreabilidade.
- Validação de estruturas de entrada.
- Imutabilidade.
- Serialização.
- Compatibilidade com os agentes consumidores.
- Testes unitários e de integração.

Novos campos ou estados não devem ser adicionados apenas por conveniência. Cada inclusão deve possuir finalidade definida, semântica documentada e testes correspondentes.

## 13. Estado documental

**Situação:** especificação da versão 1.0 dos contratos implementados.

**Próxima etapa arquitetural:** utilizar estes contratos como base para especificar o orquestrador, incluindo seu ciclo de vida de tarefas, despacho, tratamento de falhas, rastreabilidade e integração com agentes.

A implementação do orquestrador deverá ocorrer somente após a revisão e validação desta documentação.

---

**Referência de implementação:** `src/agente_financeiro/core/contracts.py`
**Referência de testes:** `tests/unit/test_contracts.py`