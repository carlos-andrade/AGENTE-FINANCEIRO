# CONTRATOS DO AGENTE DE MERCADO B3

**Projeto:** AGENTE FINANCEIRO  
**Documento:** `docs/B3_AGENT_CONTRACTS.md`  
**Versão:** 0.4.0  
**Escopo:** V1.0 — somente leitura  
**Domínio:** `Domain.B3`  
**Identificador do agente:** `b3.market`  
**Estado:** Especificação técnica consolidada — proposta para implementação  
**Universo-alvo:** Mercado completo da B3, com implementação progressiva.

---

## Histórico de versões

| Versão | Alteração |
|---|---|
| 0.3.0 | Especificação inicial consolidada do agente B3. |
| 0.4.0 | Harmonização da política de fontes, jurisdição, aquisição e uso de dados; preservação dos contratos técnicos e do escopo de implementação progressiva. |

## 1. Objetivo

Definir os contratos, as responsabilidades, os limites e os critérios técnicos do Agente de Mercado B3, componente do AGENTE FINANCEIRO.

O agente deverá pesquisar, consultar, receber, normalizar e validar informações referentes aos instrumentos e mercados abrangidos pela B3, produzindo resultados estruturados, rastreáveis e sustentados por evidências.

A implementação deverá respeitar:

- Os contratos compartilhados do Core.
- A arquitetura modular existente.
- O roteamento explícito do orquestrador.
- A política institucional de dados.
- A política transversal de jurisdição, aquisição e uso de dados.
- A legislação aplicável às atividades concretas de acesso e uso.
- Os requisitos de segurança, qualidade, evidência e proveniência.
- A restrição de somente leitura da V1.0.

Este documento especifica o comportamento esperado. Não declara que o agente, seus conectores ou suas funcionalidades já estejam implementados.

## 2. Universo operacional

### 2.1 Decisão de escopo

O universo-alvo aprovado para o Agente B3 é o **mercado completo da B3, com implementação progressiva**.

A arquitetura deverá permitir a incorporação gradual das diferentes categorias de instrumentos e dados, sem exigir que todas sejam implementadas simultaneamente.

A abrangência pretendida inclui:

1. Ações.
2. BDRs.
3. ETFs.
4. FIIs.
5. Outros fundos e veículos listados.
6. Índices de mercado.
7. Contratos futuros.
8. Opções.
9. Contratos a termo.
10. Instrumentos de renda fixa listados.
11. Derivativos e instrumentos adicionais admitidos pela B3.
12. Eventos corporativos.
13. Informações cadastrais e especificações dos instrumentos.
14. Dados de negociação e mercado associados às categorias suportadas.

A disponibilidade de informação, a viabilidade técnica e a legitimidade jurídica das atividades concretas de aquisição e uso serão avaliadas por fonte e capacidade. A relação é uma taxonomia de cobertura pretendida, não uma declaração de disponibilidade operacional.

Dados públicos e gratuitos são candidatos válidos à aquisição. A ausência de provedor comercial contratado, API formal, licença comercial identificada ou autorização individual expressa não constitui, isoladamente, motivo suficiente para rejeitar uma fonte ou bloquear uma implementação.

### 2.2 Implementação progressiva

Cada categoria deverá passar por uma etapa própria de habilitação.

Uma categoria somente poderá ser anunciada como suportada quando possuir:

- Fonte identificada.
- Mecanismo de acesso tecnicamente disponível e legitimamente utilizável para a atividade pretendida.
- Avaliação da legislação aplicável e das condições específicas pertinentes.
- Identificação de instrumentos definida.
- Contrato de consulta validado.
- Modelo de dados compatível.
- Regras de qualidade implementadas.
- Evidências e proveniência integradas.
- Testes identificáveis e aprovados.
- Registro explícito das capacidades no agente.

A avaliação jurídica não substitui os requisitos técnicos. A ausência de suporte a uma categoria não deverá ser mascarada por conversões artificiais, estimativas ou substituição silenciosa por outra categoria.

### 2.3 Cobertura operacional

A cobertura deverá ser registrada por categoria e capacidade.

Estados conceituais:

- `PLANNED`: prevista no universo-alvo.
- `SPECIFIED`: requisitos e contratos documentados.
- `SOURCE_PENDING`: fonte ou mecanismo de acesso ainda não habilitado.
- `IMPLEMENTED`: implementação existente no código.
- `TESTED`: testes correspondentes aprovados.
- `AVAILABLE`: capacidade habilitada e disponível para execução, atendidos os requisitos técnicos, de segurança e legais pertinentes.
- `SUSPENDED`: capacidade temporariamente indisponível.
- `RETIRED`: capacidade descontinuada.

Esses estados são uma classificação documental proposta. Não constituem enumeração existente no Core.

Uma capacidade só poderá ser considerada operacional quando os critérios de habilitação forem atendidos. Documentação isolada não comprova implementação.

## 3. Princípios obrigatórios

1. Somente leitura na V1.0.
2. Nenhum envio de ordens.
3. Nenhuma movimentação financeira.
4. Nenhuma operação em contas de corretoras ou exchanges.
5. Nenhuma execução de transações em nome do usuário.
6. Nenhum acesso sem a autorização necessária, nem contorno de autenticação ou mecanismos de segurança.
7. Nenhum dado inventado ou apresentado como observado sem evidência.
8. Nenhuma substituição silenciosa de dados ausentes.
9. Nenhuma confirmação arbitrária de identidade.
10. Nenhuma perda de proveniência durante transformações.
11. Nenhuma seleção automática de outro agente pelo orquestrador.
12. Nenhuma capacidade declarada como disponível sem implementação e validação.
13. Nenhuma proibição ou permissão absoluta inferida apenas de aviso genérico, ausência de licença comercial ou natureza pública do dado.

A complexidade da implementação não substitui evidência de funcionamento. A conformidade deverá ser avaliada conforme a legislação aplicável e a atividade concreta, sem presunções automáticas de proibição ou autorização irrestrita.

## 4. Integração com a arquitetura existente

### 4.1 Identidade do agente

Identificador proposto:

`b3.market`

Domínio:

`Domain.B3`

O agente deverá ser integrado ao registro do orquestrador por meio de `AgentDescriptor`.

O descritor deverá anunciar somente os tipos de tarefa efetivamente implementados e habilitados.

### 4.2 Responsabilidades por módulo

| Módulo | Responsabilidade |
|---|---|
| `agents/b3/` | Comportamento e coordenação do agente B3 |
| `institutions/brazil/b3/` | Adaptadores e integrações com fontes B3 |
| `core/` | Contratos compartilhados, identidade, evidência e resolução |
| `data/` | Tratamento e mecanismos compartilhados de dados |
| `orchestrator/` | Registro, roteamento e execução |

O agente não deverá incorporar diretamente responsabilidades pertencentes ao Core ou aos adaptadores institucionais.

### 4.3 Fronteiras

O agente B3 será responsável por interpretar a solicitação, coordenar as operações necessárias, aplicar validações específicas do domínio e produzir o resultado.

Os adaptadores serão responsáveis pela comunicação com fontes e mecanismos de acesso tecnicamente disponíveis e legitimamente utilizáveis para a atividade pretendida, observada a legislação aplicável e as condições específicas pertinentes.

O Core será responsável pelos contratos e componentes compartilhados.

O orquestrador será responsável pela validação do destino e pela execução do agente indicado explicitamente na solicitação.

A implementação não deverá duplicar mecanismos já existentes.

## 5. Contratos compartilhados do Core

A implementação deverá reutilizar os componentes existentes. Esta especificação não cria nem altera os contratos do Core.

### 5.1 Solicitação: `TaskRequest`

Campos relevantes:

| Campo | Uso no agente |
|---|---|
| `contract_version` | Versão do contrato compartilhado |
| `task_id` | Identidade da tarefa |
| `parent_task_id` | Relação com tarefa pai, quando aplicável |
| `agent_id` | Identificador explícito do agente |
| `domain` | `Domain.B3` |
| `task_type` | Tipo de operação solicitado |
| `requested_at` | Momento da solicitação |
| `parameters` | Parâmetros específicos da consulta |
| `constraints` | Restrições da execução |

O agente deverá receber um `TaskRequest` validado.

Não deverá criar um segundo envelope de solicitação que duplique a responsabilidade de `TaskRequest`.

### 5.2 Restrições: `TaskConstraints`

Campos disponíveis:

- `date_from`
- `date_to`
- `reference_date`
- `max_data_age_seconds`
- `require_evidence`
- `allow_estimates`
- `read_only`

A V1.0 deverá preservar `read_only=True`.

Os parâmetros específicos do domínio deverão ser transportados em `TaskRequest.parameters` e validados por contratos próprios quando necessário.

A restrição temporal do envelope deverá ser respeitada pelos contratos específicos da consulta.

### 5.3 Resultado: `TaskResult`

O agente deverá retornar um `TaskResult`.

Campos relevantes:

- `task_id`
- `agent_id`
- `domain`
- `status`
- `generated_at`
- `data_as_of`
- `result`
- `sources`
- `evidence_ids`
- `provenance_ids`
- `warnings`

O resultado deverá manter a identidade da solicitação original.

Os estados deverão respeitar as regras de consistência já implementadas no Core:

- `SUCCESS` e `PARTIAL` exigem conteúdo estruturado em `result`.
- `FAILED` e `REJECTED` não podem conter resultado de negócio.

Falhas operacionais deverão ser representadas por advertências compatíveis com o contrato.

### 5.4 Referência de dados: `DataReference`

O contrato existente oferece:

| Campo existente | Semântica |
|---|---|
| `reference_id` | Identidade da referência |
| `source_id` | UUID da fonte |
| `data_kind` | Tipo de dado |
| `data_as_of` | Referência temporal dos dados |
| `published_at` | Momento de publicação |
| `collected_at` | Momento da coleta |
| `frequency` | Frequência |
| `unit` | Unidade |
| `currency` | Moeda |
| `quality` | Classificação de qualidade |
| `evidence_ids` | Evidências associadas |
| `provenance_ids` | Registros de proveniência |

O campo `reference_time` utilizado em descrições conceituais deverá ser mapeado para `data_as_of` quando representar a referência temporal do dado.

Não criar um segundo campo equivalente no envelope compartilhado.

O campo `source_id` deverá referenciar uma fonte identificada e possuir o tipo UUID exigido pelo Core.

### 5.5 Advertências: `ContractWarning`

O agente deverá reutilizar `ContractWarning`.

Cada advertência deverá conter:

- Código.
- Mensagem.
- Severidade.
- Detalhes estruturados.

Os códigos específicos B3 deverão respeitar o padrão de nomenclatura exigido pelo contrato.

## 6. Fontes, evidências e proveniência

### 6.1 `SourceReference`

Identifica e classifica a fonte.

Campos relevantes:

- `source_id`
- `namespace`
- `name`
- `publisher`
- `tier`
- `base_uri`
- `terms_uri`
- `license_reference`
- `is_active`
- `description`

A fonte B3 deverá ser registrada com classificação compatível com `SourceTier.OFFICIAL`.

A identificação de uma fonte não comprova, por si só, que toda operação sobre qualquer dado dessa fonte seja permitida. Da mesma forma, a ausência de licença comercial ou de termo específico identificado não cria, isoladamente, proibição automática.

`SourceReference` é um registro de identidade e classificação da fonte. Não deverá ser transformado em mecanismo genérico de bloqueio jurídico. Condições específicas, quando existentes e relevantes, deverão ser avaliadas conforme sua natureza, validade, alcance e compatibilidade com a legislação aplicável.

### 6.2 `EvidenceRecord`

Representa uma evidência documental ou técnica.

Campos relevantes:

- `evidence_id`
- `source_id`
- `evidence_type`
- `title`
- `reference_uri`
- `source_record_id`
- `content_sha256`
- `description`

O agente deverá preservar a relação entre os dados utilizados e suas evidências.

### 6.3 `ProvenanceRecord`

Registra a origem, o recebimento e o processamento.

Campos relevantes:

- `provenance_id`
- `source_id`
- `evidence_ids`
- `ingestion_method`
- `received_at`
- `source_published_at`
- `source_effective_at`
- `request_uri`
- `payload_sha256`
- `transformation_name`
- `transformation_version`
- `parent_provenance_ids`

O agente deverá preservar a cadeia de proveniência durante as transformações.

A semântica temporal deverá respeitar os campos efetivamente existentes. Não utilizar `collected_at` como se fosse um atributo já implementado em `ProvenanceRecord`: o registro utiliza `received_at`.

### 6.4 `EvidenceAssessment`

Quando houver avaliação contextual de evidência, utilizar o modelo existente.

A avaliação deverá identificar:

- Evidência avaliada.
- Resultado.
- Confiança.
- Método de validação.
- Momento da avaliação.
- Responsável.
- Justificativa.

Não confundir existência de evidência com confirmação automática de sua suficiência.

## 7. Identidade de instrumentos

### 7.1 Modelos existentes

O Core separa quatro conceitos:

| Modelo | Responsabilidade |
|---|---|
| `InstrumentIdentity` | Identidade interna do instrumento |
| `MarketIdentity` | Identidade do mercado |
| `ListingIdentity` | Listagem negociável em determinado mercado |
| `ExternalIdentifier` | Identificador externo associado a uma entidade |

Essa separação deverá ser preservada.

### 7.2 Instrumento, mercado e listagem

O instrumento representa a entidade financeira.

O mercado representa o ambiente de negociação.

A listagem representa a forma pela qual o instrumento é identificado e negociado em determinado mercado.

Um ticker não deverá ser tratado automaticamente como identidade definitiva do instrumento.

### 7.3 Identificadores externos

O Core define `ExternalIdentifierType`, incluindo:

- `ISIN`
- `MIC`
- `OFFICIAL`
- `PROVIDER`
- `TICKER`
- `SERIES_CODE`
- `CONTRACT`
- `BLOCKCHAIN_ADDRESS`
- `NETWORK_CODE`

Para o domínio B3, deverão ser respeitadas as regras já implementadas:

| Identificador | Entidade esperada |
|---|---|
| ISIN | Instrumento |
| Ticker | Listagem |
| MIC | Mercado |
| Identificador oficial | Conforme tipo e escopo definidos |
| Identificador de provedor | Conforme entidade e namespace |

O ticker exige escopo de mercado.

O ISIN exige instrumento e validação de formato e dígito verificador.

O MIC identifica mercado.

Identificadores externos deverão preservar namespace, escopo e validade temporal.

### 7.4 Vigência

A identificação deverá considerar:

- `valid_from`
- `valid_until`
- `recorded_at`
- `superseded_at`

Não presumir que o identificador atual era válido em períodos históricos.

Mudanças de símbolos, listagens, vencimentos ou especificações deverão preservar a temporalidade.

## 8. Resolução de identidade

### 8.1 Componente existente

O agente deverá reutilizar `ResolutionEngine`, `ResolutionRequest`, `ResolutionCandidate`, `ResolutionDecision` e `ResolutionConflict`.

O mecanismo existente:

- Não realiza I/O.
- Não consulta fontes.
- Não persiste resultados.
- Não procura candidatos.
- Avalia candidatos e evidências fornecidos.
- Aplica critérios conservadores de identidade e temporalidade.

### 8.2 Fluxo esperado

1. Receber o identificador solicitado.
2. Identificar seu tipo e entidade de referência.
3. Consultar fontes e mecanismos legitimamente acessíveis para a atividade pretendida, observada a legislação aplicável.
4. Registrar as evidências relacionadas.
5. Construir os candidatos conforme o contrato existente.
6. Informar se a busca foi completa.
7. Executar o `ResolutionEngine`.
8. Interpretar a decisão.
9. Registrar a decisão e as evidências correspondentes.
10. Impedir confirmação quando houver ambiguidade ou insuficiência de evidência.

### 8.3 Regras de resolução

- Símbolos iguais não provam identidade.
- Símbolos diferentes não provam entidades distintas.
- Identificadores externos devem possuir namespace.
- Identificadores temporais devem ser avaliados na data de referência.
- Conflitos devem ser preservados.
- Busca incompleta não permite confirmação definitiva.
- Múltiplos candidatos plausíveis exigem revisão.
- Evidência contraditória impede confirmação automática.

### 8.4 Limitação do ticker

O `ResolutionEngine` atual não considera `ExternalIdentifierType.TICKER` um identificador forte para confirmação automática.

Embora exista uma regra de mercado para ticker, o critério de confirmação automática utiliza uma lista restrita de tipos oficiais.

Portanto, o agente não deverá presumir que um ticker, isoladamente, possa produzir `MATCH_CONFIRMED`.

O comportamento atual deverá ser preservado até que exista uma decisão específica, acompanhada de análise de risco, testes e eventual alteração do Core.

### 8.5 Busca completa

A confirmação exige que os candidatos fornecidos correspondam ao conjunto declarado na solicitação de resolução e que a busca seja declarada completa.

A implementação deverá garantir que essa declaração seja fundamentada no processo de consulta efetivamente executado.

Não declarar busca completa apenas porque uma fonte retornou um resultado.

## 9. Taxonomia de instrumentos B3

### 9.1 Princípio

A taxonomia do domínio B3 deverá distinguir:

1. Classe de ativo.
2. Tipo de instrumento.
3. Categoria operacional.
4. Listagem.
5. Produto ou contrato.
6. Tipo de dado consultado.

Esses conceitos não são intercambiáveis.

### 9.2 Tipos existentes no Core

O enum `InstrumentType` atualmente possui:

- `STOCK`
- `ETF`
- `INDEX`
- `FUTURE`
- `OPTION`
- `FX_PAIR`
- `BOND`
- `INTEREST_RATE`
- `COMMODITY_CONTRACT`
- `CRYPTOCURRENCY`
- `ECONOMIC_SERIES`

O enum `AssetClass` possui:

- `EQUITY`
- `FIXED_INCOME`
- `DERIVATIVE`
- `FOREIGN_EXCHANGE`
- `COMMODITY`
- `CRYPTO_ASSET`
- `MARKET_INDEX`
- `ECONOMIC_INDICATOR`

O agente deverá reutilizar esses valores quando sua semântica for compatível.

### 9.3 Categorias B3 e mapeamento inicial

| Categoria de negócio | Mapeamento inicial a avaliar |
|---|---|
| Ações | `EQUITY` / `STOCK` |
| BDRs | `EQUITY` / tipo a definir conforme modelagem |
| ETFs de renda variável | `EQUITY` / `ETF` |
| ETFs de renda fixa | `FIXED_INCOME` / `ETF` |
| FIIs | Categoria de negócio própria; tipo a definir |
| Outros fundos listados | Categoria de negócio própria; tipo a definir |
| Índices | `MARKET_INDEX` / `INDEX` |
| Futuros de índices | `DERIVATIVE` / `FUTURE` |
| Futuros de moedas | `DERIVATIVE` ou classe compatível / `FUTURE` |
| Futuros de commodities | `COMMODITY` ou `DERIVATIVE`, conforme semântica / `COMMODITY_CONTRACT` ou `FUTURE` |
| Opções | `DERIVATIVE` / `OPTION` |
| Termo | `DERIVATIVE` / tipo a definir |
| Renda fixa listada | `FIXED_INCOME` / `BOND` ou tipo compatível |

O mapeamento acima é uma proposta inicial. Não autoriza classificar instrumentos de forma artificial quando os tipos existentes não representarem adequadamente sua natureza.

### 9.4 Lacunas do Core

O Core não possui atualmente tipos específicos para:

- BDR.
- FII.
- Fundo listado.
- Contrato a termo.

A implementação deverá inicialmente manter essas distinções no contexto específico do domínio, sem duplicar enums centrais desnecessariamente.

Se a lacuna impedir identificação ou validação inequívoca, deverá ser apresentada proposta de evolução do Core, com justificativa e testes próprios.

Nenhum valor novo deverá ser presumido como existente.

## 10. Taxonomia de dados

### 10.1 `DataKind` existente

O Core oferece:

- `QUOTE`
- `TRADE`
- `OHLCV`
- `ORDER_BOOK`
- `OPEN_INTEREST`
- `FUNDING_RATE`
- `ECONOMIC_SERIES`
- `CORPORATE_ACTION`
- `ON_CHAIN_METRIC`
- `NEWS`
- `CALENDAR_EVENT`

### 10.2 `DataFrequency` existente

O Core oferece:

- `TICK`
- `SECOND`
- `MINUTE`
- `DAILY`
- `WEEKLY`
- `MONTHLY`
- `QUARTERLY`
- `ANNUAL`
- `EVENT`

A frequência deverá representar a granularidade real disponibilizada pela fonte.

Não converter uma frequência em outra sem transformação explícita e documentada.

### 10.3 Índices e derivativos

Índices e derivativos são categorias de instrumentos ou objetos de consulta, não necessariamente novos tipos de dado.

Por exemplo:

- Cotação de índice: `QUOTE`.
- Série histórica de índice: `OHLCV`, se a estrutura for compatível.
- Cotação de futuro: `QUOTE`.
- Negócios de opção: `TRADE`.
- Posição em aberto: `OPEN_INTEREST`.

A semântica deverá ser determinada pela natureza efetiva do dado.

### 10.4 Metadados cadastrais

O Core não possui atualmente um `DataKind` específico para metadados cadastrais de instrumentos.

A especificação não deverá inventar esse enum.

Se necessário, a consulta cadastral deverá utilizar um contrato específico do domínio e uma estrutura de resultado claramente identificada.

A eventual inclusão de um novo `DataKind` dependerá de avaliação de impacto no Core e nos demais domínios.

## 11. Tipos de tarefa do agente

Os tipos abaixo são identificadores propostos para capacidades do agente.

| Tipo de tarefa | Finalidade |
|---|---|
| `b3.instrument.resolve` | Resolver identidade de instrumento |
| `b3.instrument.describe` | Consultar metadados e especificações |
| `b3.market.quote` | Consultar cotações |
| `b3.market.trades` | Consultar negócios |
| `b3.market.ohlcv` | Consultar séries OHLCV |
| `b3.market.order_book` | Consultar livro de ofertas |
| `b3.market.indices` | Consultar dados de índices |
| `b3.market.derivatives` | Consultar informações de derivativos |
| `b3.market.corporate_actions` | Consultar eventos corporativos |
| `b3.market.validate` | Validar dados previamente obtidos |

A existência de um tipo nesta tabela não significa que ele esteja implementado.

O `AgentDescriptor.supported_task_types` deverá incluir somente capacidades efetivamente disponíveis.

Não registrar todas as tarefas antecipadamente como se fossem funcionais.

## 12. Contrato específico de consulta

### 12.1 Princípio

Os parâmetros específicos de uma tarefa B3 serão transportados em `TaskRequest.parameters`.

Quando a complexidade exigir validação tipada, a implementação poderá criar modelos Pydantic próprios para o domínio.

Esses modelos não deverão duplicar:

- `TaskRequest`
- `TaskConstraints`
- `TaskResult`
- `DataReference`

### 12.2 Estrutura conceitual de consulta

A estrutura lógica proposta contém:

| Campo | Finalidade |
|---|---|
| `schema_version` | Versão do contrato específico |
| `query_type` | Natureza da consulta |
| `instrument` | Identificador do instrumento ou listagem |
| `instrument_type` | Tipo do instrumento, quando conhecido |
| `data_kind` | Tipo de dado solicitado |
| `period` | Intervalo temporal |
| `frequency` | Frequência desejada |
| `adjustment_policy` | Política de ajuste |
| `source_preference` | Preferência de fonte, quando aplicável |
| `include_metadata` | Inclusão de metadados |

Esta estrutura é conceitual. Não constitui uma classe implementada.

### 12.3 Validação

O contrato específico deverá:

- Rejeitar campos desconhecidos.
- Validar tipos.
- Validar períodos.
- Validar compatibilidade entre tarefa, instrumento e dado.
- Validar frequência.
- Respeitar as restrições do `TaskConstraints`.
- Rejeitar parâmetros incompatíveis com a capacidade anunciada.
- Não presumir que a ausência de API ou licença comercial impeça a consulta.
- Não permitir acesso sem a autorização necessária nem contorno de mecanismos de segurança.

Parâmetros não reconhecidos não poderão ser ignorados silenciosamente.

## 13. Temporalidade

### 13.1 Referências temporais

O agente deverá distinguir:

- **Tempo de referência:** instante ou período ao qual o dado se refere.
- **Tempo de publicação:** momento em que a fonte disponibilizou o dado.
- **Tempo de recebimento/coleta:** momento em que o sistema recebeu o conteúdo.

Os três tempos possuem semânticas distintas.

### 13.2 Mapeamento para o Core

| Semântica | Campo aplicável |
|---|---|
| Referência temporal dos dados | `DataReference.data_as_of` |
| Publicação da fonte | `DataReference.published_at` |
| Coleta | `DataReference.collected_at` |
| Recebimento na proveniência | `ProvenanceRecord.received_at` |
| Publicação registrada na proveniência | `ProvenanceRecord.source_published_at` |
| Vigência temporal da informação | `ProvenanceRecord.source_effective_at` |

Campos específicos de observação poderão complementar essa estrutura quando necessário, sem alterar indevidamente o contrato compartilhado.

### 13.3 Regras

- Timestamps deverão possuir fuso explícito.
- O Core deverá normalizar timestamps para UTC.
- O fuso original deverá ser preservado como metadado quando disponível.
- Timestamps sem fuso não poderão ser tratados como UTC por presunção.
- Atrasos deverão ser avaliados conforme a referência temporal correta.
- Revisões históricas deverão preservar a possibilidade de reconstrução.
- Revisões não poderão sobrescrever silenciosamente dados anteriores.

A data de coleta não representa necessariamente a data de atualização do mercado.

## 14. Contrato conceitual de observação

Cada observação deverá representar uma unidade identificável de informação.

Estrutura lógica proposta:

| Campo | Finalidade |
|---|---|
| `observation_id` | Identificador da observação |
| `instrument_id` | Identidade interna do instrumento |
| `listing_id` | Identidade da listagem, quando aplicável |
| `data_kind` | Natureza do dado |
| `reference_time` | Tempo de referência |
| `published_at` | Publicação pela fonte |
| `collected_at` | Coleta pelo sistema |
| `value` | Valor ou conteúdo observado |
| `unit` | Unidade |
| `currency` | Moeda, quando aplicável |
| `frequency` | Frequência |
| `source_id` | Fonte |
| `quality` | Qualidade |
| `evidence_ids` | Evidências relacionadas |
| `provenance_ids` | Proveniência relacionada |

Essa estrutura não constitui modelo Pydantic implementado.

O mapeamento deverá reutilizar `DataReference`, `EvidenceRecord` e `ProvenanceRecord` sempre que suas semânticas forem compatíveis.

A necessidade de persistência, identificadores de observação e versionamento deverá ser tratada na etapa de modelagem de dados.

## 15. Semântica dos dados de mercado

### 15.1 Cotações

Uma cotação deverá identificar, quando disponibilizado:

- Instrumento ou listagem.
- Preço.
- Tipo de preço.
- Moeda.
- Referência temporal.
- Publicação.
- Coleta.
- Condição de atraso.
- Fonte.
- Qualidade.

Não presumir que cotação representa o último negócio realizado.

### 15.2 Negócios

Cada negócio deverá preservar, quando disponibilizado:

- Identificador original.
- Instrumento.
- Preço.
- Quantidade.
- Volume financeiro.
- Timestamp.
- Qualificadores ou condições.
- Fonte.

A ausência de identificador original deverá ser explicitada.

Identificadores internos não poderão ser apresentados como identificadores oficiais da fonte.

### 15.3 OHLCV

Séries deverão preservar:

- Open.
- High.
- Low.
- Close.
- Volume.

Quando disponíveis:

- Volume financeiro.
- Quantidade de negócios.
- Início e fim do intervalo.
- Frequência.
- Sessão.
- Política de ajuste.
- Fonte.
- Qualidade.

Validações mínimas:

- `high` não poderá ser inferior a `low`.
- `high` deverá ser compatível com `open` e `close`.
- `low` deverá ser compatível com `open` e `close`.
- Volume não poderá ser negativo.
- Unidade e moeda deverão ser consistentes.
- Lacunas deverão ser identificadas.
- A sessão e o calendário aplicáveis deverão ser considerados.

Não preencher lacunas automaticamente.

### 15.4 Livro de ofertas

Quando a fonte disponibilizar dados de livro de ofertas, preservar:

- Lado da oferta.
- Preço.
- Quantidade.
- Nível.
- Timestamp.
- Fonte.
- Profundidade efetivamente disponibilizada.

A ausência de níveis não significa ausência de liquidez.

Não reconstruir um livro completo a partir de dados parciais sem identificar explicitamente a limitação.

### 15.5 Índices

Dados de índices deverão identificar:

- Identidade do índice.
- Valor.
- Referência temporal.
- Metodologia, quando disponível.
- Unidade.
- Fonte.
- Condição de divulgação e atraso.

Não confundir valor de índice com preço negociável de instrumento.

### 15.6 Derivativos

Preservar, quando disponibilizado:

- Instrumento subjacente.
- Tipo de contrato.
- Código do contrato.
- Vencimento.
- Data de negociação.
- Preço.
- Unidade de negociação.
- Multiplicador.
- Moeda.
- Especificação contratual.
- Fonte.
- Vigência da especificação.

Não presumir que contratos com códigos semelhantes possuam especificações idênticas.

As especificações deverão ser temporalmente válidas para o contrato consultado.

### 15.7 Eventos corporativos

Quando disponíveis, preservar:

- Instrumento relacionado.
- Tipo do evento.
- Identificador original.
- Data de anúncio.
- Data de referência.
- Data de efetivação.
- Condições.
- Fonte.
- Evidências.
- Revisões.

Não alterar séries históricas sem registrar a transformação e a metodologia utilizadas.

## 16. Política de ajustes

Séries de preços deverão informar sua política de ajuste.

Valores conceituais:

- `unadjusted`
- `split_adjusted`
- `corporate_action_adjusted`
- `provider_adjusted`
- `unknown`

Regras:

1. Não presumir que dados históricos estejam ajustados.
2. Não combinar séries com políticas incompatíveis sem transformação explícita.
3. Registrar origem e metodologia do ajuste.
4. Identificar eventos corporativos relevantes.
5. Preservar o valor original disponibilizado pela fonte.
6. Identificar quando a política for desconhecida.

A transformação deverá ser reproduzível e rastreável.

Esses valores são parte da especificação do domínio, não enumeração já existente no Core.

## 17. Fontes, jurisdição e uso de dados

### 17.1 Hierarquia de fontes

A seleção de fontes deverá considerar pertinência, origem, confiabilidade, granularidade, metodologia, disponibilidade e adequação à atividade pretendida.

Ordem de preferência:

1. Fontes oficiais e institucionais.
2. Fontes públicas primárias e secundárias pertinentes.
3. Provedores comerciais ou especializados.
4. Outras fontes cuja origem e metodologia possam ser avaliadas.

Para o domínio B3, a fonte institucional de referência é a própria B3.

Portal institucional: https://www.b3.com.br/

Provedores licenciados são opções relevantes, mas não constituem requisito universal quando houver fonte pública adequada e legitimamente acessível. Não haverá exclusividade automática de fornecedor.

### 17.2 Jurisdição e atividade concreta

A avaliação deverá identificar, quando pertinente e disponível:

- País e jurisdição da entidade que publica a informação.
- Natureza da entidade e da informação.
- Legislação aplicável à publicação e à atividade pretendida.
- Local e contexto da coleta, processamento e armazenamento.
- Finalidade do uso.
- Operação concreta pretendida.
- Direitos de terceiros e condições específicas que possam incidir.

A legislação da jurisdição da fonte é referência obrigatória, mas não será presumida como a única legislação potencialmente aplicável a todas as atividades do sistema.

As atividades deverão ser avaliadas separadamente:

1. Consulta manual ou automatizada.
2. Coleta e cópia.
3. Armazenamento e retenção.
4. Normalização e transformação.
5. Cálculo e análise interna.
6. Exibição de resultados.
7. Compartilhamento.
8. Redistribuição de dados ou bases.
9. Utilização em relatórios ou modelos.

Uma conclusão aplicável a uma dessas atividades não deverá ser automaticamente estendida às demais.

### 17.3 Dados públicos, avisos e condições específicas

Dados disponibilizados publicamente e sem cobrança são candidatos válidos à aquisição. A ausência de provedor comercial contratado, API formal, licença comercial identificada ou autorização individual expressa não constitui, isoladamente, motivo suficiente para rejeitar uma fonte ou bloquear uma implementação.

A publicação obrigatória de informações por uma entidade e a possibilidade de reutilização dessas informações são questões distintas. A natureza pública e gratuita do dado não implica autorização irrestrita; também não implica proibição de consulta, coleta ou uso.

Avisos genéricos, disclaimers, mensagens de rodapé ou declarações unilaterais são elementos informativos. Não constituem, isoladamente, prova conclusiva de proibição legal e não deverão produzir bloqueio automático no código.

Termos de uso, contratos, licenças, limites e condições específicas, quando existentes, deverão ser avaliados conforme sua natureza, validade, alcance e compatibilidade com a legislação aplicável. Não presumir que todo aviso seja contrato válido; tampouco presumir que a natureza pública do dado invalide qualquer condição juridicamente aplicável.

A ausência de licença comercial identificada ou de documentação completa não equivale automaticamente a ilegalidade. Quando existir dúvida material e concreta sobre uma atividade, registrar a incerteza e limitar a conclusão ao ponto não esclarecido, sem converter uma dúvida genérica em proibição de todo o acesso ou processamento.

### 17.4 Acesso legítimo e segurança técnica

A política não autoriza:

- Acessar contas, áreas ou recursos sem a autorização necessária.
- Contornar autenticação ou mecanismos de segurança.
- Explorar vulnerabilidades.
- Utilizar credenciais de terceiros sem autorização.
- Ocultar identidade para superar controles de segurança.
- Provocar carga abusiva, indisponibilidade ou degradação de serviços.
- Violar restrições legais aplicáveis.

A inexistência de API não significa, por si só, que a informação não possa ser consultada ou coletada por outro mecanismo tecnicamente disponível e juridicamente legítimo.

Limites técnicos deverão ser avaliados em seu contexto. Não transformar automaticamente qualquer limite operacional ou mensagem de erro em proibição jurídica geral; não contornar controles de segurança ou restrições legais concretas.

### 17.5 Fontes alternativas

Fontes alternativas poderão complementar a fonte oficial quando:

- A fonte estiver identificada.
- A origem e a metodologia puderem ser avaliadas.
- A proveniência for preservada.
- As diferenças metodológicas forem documentadas.
- Os dados não forem apresentados como dados oficiais da B3 sem fundamento.
- A atividade concreta de aquisição e uso for compatível com a legislação aplicável.

A existência ou não de licença comercial não deverá ser utilizada como único critério de seleção.

Fontes secundárias não deverão substituir silenciosamente uma fonte institucional.

### 17.6 Registro de avaliação

Quando pertinente e disponível, registrar:

- Jurisdição considerada.
- Fonte e URL de origem.
- Data e hora da consulta ou avaliação.
- Finalidade e operação pretendida.
- Condições específicas identificadas.
- Fundamento ou referência normativa considerada.
- Resultado e limitações da avaliação.

A ausência de um desses metadados não deverá, isoladamente, bloquear uma atividade, salvo quando a informação for indispensável para determinar a legitimidade, segurança ou semântica daquela atividade.

O agente não deverá produzir parecer jurídico automatizado nem declarar legalidade universal. Deverá preservar fatos, referências, incertezas e escopo da avaliação.

## 18. Qualidade e validação

### 18.1 Reutilização de `DataQuality`

O Core define:

- `VALID`
- `INCOMPLETE`
- `DELAYED`
- `SUSPECT`
- `INVALID`
- `UNVERIFIED`

O agente deverá reutilizar esses estados.

### 18.2 Validações estruturais

- Schema.
- Campos obrigatórios.
- Tipos.
- Formatos.
- Identificadores.
- Unidades.
- Moedas.
- Valores permitidos.

### 18.3 Validações temporais

- Timestamp válido.
- Fuso conhecido.
- Ordem temporal coerente.
- Publicação.
- Coleta.
- Frequência.
- Atraso.
- Vigência de identificadores.
- Vigência de especificações.

### 18.4 Validações quantitativas

- Valores numéricos válidos.
- Quantidades não negativas.
- Preços compatíveis com as regras do instrumento.
- Consistência OHLC.
- Unidade e moeda coerentes.
- Duplicatas indevidas.
- Continuidade temporal avaliada conforme calendário e sessão.

### 18.5 Validações entre fontes

Quando houver fontes independentes:

- Comparar referências temporais equivalentes.
- Comparar unidades e moedas equivalentes.
- Identificar diferenças.
- Preservar os valores originais.
- Registrar metodologia.
- Não selecionar automaticamente o valor mais conveniente.

Divergências deverão produzir advertências e evidências.

### 18.6 Dados ausentes

- Ausência não equivale a zero.
- Campo desconhecido não equivale a campo inválido.
- Dado não publicado não equivale a falha de coleta.
- Estimativas deverão ser identificadas.
- Imputações não poderão ser introduzidas silenciosamente.

### 18.7 Separação entre conformidade, qualidade e proveniência

A conformidade jurídica, a qualidade dos dados e a proveniência são dimensões independentes.

- **Conformidade:** avalia a legitimidade da atividade concreta de acesso e uso.
- **Qualidade:** avalia integridade, consistência, completude, precisão e adequação dos dados.
- **Proveniência:** registra origem, publicação, coleta, transformações e cadeia de evidências.

Uma fonte pública não é automaticamente confiável. Uma fonte confiável não é automaticamente adequada a toda finalidade. Uma avaliação jurídica favorável não comprova qualidade. Uma validação estrutural não comprova legitimidade jurídica.

Nenhuma dessas dimensões deverá ser utilizada como substituta das demais.

## 19. Advertências do domínio B3

Os códigos abaixo são propostas de nomenclatura.

| Código | Significado e uso |
|---|---|
| `B3_SOURCE_UNAVAILABLE` | Fonte indisponível |
| `B3_SOURCE_UNAUTHORIZED` | Usar somente quando houver fundamento concreto para concluir que o acesso necessário não está autorizado |
| `B3_DATA_DELAYED` | Dado atrasado |
| `B3_DATA_INCOMPLETE` | Dado incompleto |
| `B3_DATA_SUSPECT` | Dado suspeito |
| `B3_DATA_INVALID` | Dado inválido |
| `B3_DATA_GAP` | Lacuna identificada |
| `B3_DUPLICATE_OBSERVATION` | Observação duplicada |
| `B3_IDENTITY_AMBIGUOUS` | Identidade ambígua |
| `B3_IDENTITY_UNCONFIRMED` | Identidade não confirmada |
| `B3_SOURCE_DIVERGENCE` | Divergência entre fontes |
| `B3_ADJUSTMENT_UNKNOWN` | Política de ajuste desconhecida |
| `B3_UNSUPPORTED_INSTRUMENT` | Instrumento não suportado |
| `B3_UNSUPPORTED_FREQUENCY` | Frequência não suportada |
| `B3_TEMPORAL_INCONSISTENCY` | Inconsistência temporal |
| `B3_SEARCH_INCOMPLETE` | Busca incompleta |
| `B3_SPECIFICATION_UNAVAILABLE` | Especificação indisponível |
| `B3_DATA_USE_ASSESSMENT_PENDING` | Avaliação de atividade específica ainda não concluída, quando material para aquela atividade |

`B3_LICENSE_UNVERIFIED` deixa de ser advertência genérica obrigatória. Se futuramente for utilizado, deverá descrever estritamente a ausência de informação sobre licença quando essa informação for material para a atividade avaliada. Não equivale a uma conclusão de ilegalidade e não deverá, isoladamente, bloquear operações não dependentes daquela condição.

As advertências deverão ser construídas com `ContractWarning`.

Os códigos não constituem uma enumeração existente. Sua centralização em módulo próprio deverá ser avaliada durante a implementação.

## 20. Estados de execução

O agente deverá utilizar os estados de `TaskResult`.

### SUCCESS

A tarefa foi concluída e o resultado atende aos critérios solicitados.

### PARTIAL

Foi possível produzir parte do resultado, mas existem lacunas ou limitações relevantes.

### FAILED

A execução não pôde produzir resultado válido por falha operacional ou técnica.

### REJECTED

A solicitação não foi aceita por incompatibilidade contratual, restrição de segurança, parâmetro inválido ou capacidade não suportada.

Falhas e rejeições não deverão ser mascaradas como resultados parciais.

A escolha do estado deverá obedecer às regras de consistência do Core. Uma restrição de acesso ou uso deverá estar associada a fundamento concreto, atividade afetada e escopo da restrição; aviso genérico ou licença comercial não identificada, isoladamente, não justificam rejeição automática.

## 21. Integração com o orquestrador

### 21.1 Roteamento explícito

O agente será registrado por meio de `AgentDescriptor`.

O `TaskRequest.agent_id` deverá identificar explicitamente `b3.market`.

O orquestrador deverá verificar:

- Existência do agente.
- Habilitação.
- Compatibilidade do domínio.
- Compatibilidade do tipo de tarefa.

Não haverá seleção automática de outro agente.

### 21.2 Execução

A implementação deverá respeitar o protocolo `AgentExecutor`.

O resultado deverá preservar:

- `task_id` original.
- `agent_id` original.
- `domain` original.

O agente não deverá alterar a identidade da solicitação.

### 21.3 Capacidades anunciadas

O descritor deverá anunciar apenas os tipos de tarefa implementados e habilitados.

Não registrar capacidades futuras como disponíveis.

A inclusão de novas tarefas no descritor deverá acompanhar a implementação e seus testes.

## 22. Segurança

Requisitos obrigatórios:

- Somente leitura.
- Nenhuma ordem ou transação.
- Nenhuma movimentação financeira.
- Nenhum armazenamento de credenciais em código-fonte.
- Segredos somente em mecanismos seguros de configuração.
- Nenhuma credencial em logs.
- Avaliação contextual de limites técnicos e condições específicas aplicáveis.
- Validação de parâmetros antes de consultas externas.
- Tratamento seguro das respostas.
- Registro de falhas sem exposição de dados sensíveis.
- Preservação da integridade e rastreabilidade dos dados.

O agente não deverá implementar mecanismos para contornar autenticação, autorização necessária, mecanismos de segurança ou restrições legais concretas.

A ausência de API formal, licença comercial identificada ou aviso específico não constitui, isoladamente, proibição automática de consulta a dados públicos. Condições contratuais e avisos deverão ser avaliados conforme sua natureza, validade, alcance e compatibilidade com a legislação aplicável.

A política não autoriza exploração de vulnerabilidades, acesso a áreas restritas sem autorização, uso indevido de credenciais ou comportamento que provoque abuso de infraestrutura.

## 23. Testes exigidos

A implementação deverá possuir testes unitários e de integração compatíveis com a arquitetura do projeto.

### 23.1 Contratos

- Parâmetros obrigatórios.
- Tipos inválidos.
- Campos desconhecidos.
- Valores incompatíveis.
- Imutabilidade, quando aplicável.
- Compatibilidade com `TaskRequest`.
- Compatibilidade com `TaskResult`.
- Restrições `read_only`.

### 23.2 Identidade

- Instrumento válido.
- Listagem válida.
- Mercado válido.
- Identificadores externos.
- ISIN inválido.
- Ticker sem escopo.
- Identificadores com vigências diferentes.
- Colisão de símbolos.
- Ambiguidade.
- Evidência insuficiente.
- Conflito entre candidatos.

### 23.3 Resolução

- Busca completa.
- Busca incompleta.
- Conjunto de candidatos divergente.
- Nenhum candidato.
- Candidato único com evidência.
- Múltiplos candidatos.
- Evidência contraditória.
- Incompatibilidade temporal.
- Incompatibilidade de domínio.
- Comportamento conservador de ticker.

### 23.4 Temporalidade

- Timestamp UTC.
- Timestamp com offset.
- Timestamp sem fuso.
- Publicação posterior à coleta.
- Dados atrasados.
- Lacunas.
- Revisões históricas.

### 23.5 Dados de mercado

Os testes deverão abranger as capacidades implementadas em cada fase:

- Quote.
- Trades.
- OHLCV.
- Order book.
- Índices.
- Derivativos.
- Eventos corporativos.
- Metadados cadastrais.

Não exigir implementação de categorias ainda não habilitadas.

### 23.6 Qualidade e proveniência

- Dados válidos.
- Dados incompletos.
- Dados inválidos.
- Duplicatas.
- Divergências.
- Ausência de dados.
- Evidência ausente.
- Proveniência incompleta.
- Transformação reproduzível.

### 23.7 Fontes, acesso e uso de dados

- Fonte pública sem provedor comercial contratado não deverá ser rejeitada somente por esse motivo.
- Ausência de API formal não deverá ser interpretada automaticamente como proibição.
- Ausência de licença comercial identificada não deverá produzir bloqueio automático.
- Aviso genérico não deverá produzir bloqueio automático.
- Condição específica material deverá ser registrada e avaliada conforme a atividade.
- Restrição concreta deverá identificar fundamento, atividade afetada e escopo.
- Acesso sem autorização necessária deverá ser rejeitado.
- Tentativa de contornar autenticação ou mecanismo de segurança deverá ser impedida.
- Consulta, coleta, armazenamento, processamento, exibição e redistribuição deverão ser tratados como atividades distintas.
- Conformidade não deverá ser confundida com qualidade ou proveniência.

### 23.8 Orquestrador

- Agente registrado.
- Agente desabilitado.
- Domínio incompatível.
- Tipo de tarefa não suportado.
- Identidade da execução preservada.
- Resultado compatível com a solicitação.
- Rejeição de solicitações inválidas.
- Nenhum fallback para outro agente.

## 24. Critérios de aceitação da especificação

A Fase documental será considerada concluída quando:

1. A especificação estiver versionada no repositório.
2. O universo-alvo estiver definido como mercado completo da B3 com implementação progressiva.
3. A diferença entre cobertura-alvo e cobertura operacional estiver explícita.
4. Os contratos centrais utilizados estiverem identificados.
5. A fronteira entre Core, agente e fontes estiver definida.
6. Os tipos de tarefa estiverem documentados.
7. A taxonomia de instrumentos estiver definida.
8. As lacunas de tipos do Core estiverem registradas.
9. A política de identidade estiver definida.
10. As limitações do `ResolutionEngine` estiverem documentadas.
11. As regras temporais estiverem documentadas.
12. Os requisitos de qualidade estiverem definidos.
13. As exigências de evidência e proveniência estiverem definidas.
14. Os requisitos de segurança estiverem definidos.
15. A política de jurisdição e uso de dados estiver referenciada.
16. Os critérios de teste estiverem documentados.
17. Propostas e decisões estiverem claramente separadas.
18. Nenhuma funcionalidade futura estiver apresentada como implementada.
19. Avisos genéricos e ausência de licença comercial não forem tratados como bloqueios automáticos.
20. Restrições concretas de segurança e legais permanecerem preservadas.

A conclusão documental não significa que o agente esteja implementado.

## 25. Fases de implementação

As fases abaixo são uma proposta de execução progressiva.

### Fase 0 — Especificação e compatibilidade

Objetivos:

- Consolidar a especificação.
- Validar os contratos compartilhados.
- Definir fronteiras arquiteturais.
- Definir taxonomia.
- Registrar lacunas.
- Definir critérios de aceitação.
- Harmonizar as políticas de dados, jurisdição e uso.

Resultado esperado: documentação tecnicamente consistente.

### Fase 1 — Fundação do agente

Objetivos:

- Definir contrato específico de consulta.
- Definir estrutura interna do agente.
- Definir tratamento de advertências.
- Definir registro de capacidades.
- Implementar testes de contratos.
- Integrar o agente ao protocolo do orquestrador.

A fase não deverá anunciar conectores inexistentes.

### Fase 2 — Fontes e identidade

Objetivos:

- Selecionar fonte e mecanismo de acesso tecnicamente adequados e legitimamente utilizáveis para a atividade pretendida.
- Avaliar a legislação aplicável e as condições específicas pertinentes.
- Implementar adaptador de consulta.
- Registrar fonte.
- Obter candidatos de instrumentos.
- Construir evidências e proveniência.
- Integrar resolução de identidade.
- Testar ambiguidades e conflitos.

A avaliação deverá considerar a atividade concreta. Não exigir licença comercial ou provedor pago como condição universal para fontes públicas.

### Fase 3 — Primeiras consultas de mercado

Objetivos:

- Implementar capacidades de consulta selecionadas.
- Normalizar dados.
- Validar temporalidade.
- Preservar dados originais.
- Produzir `DataReference`.
- Retornar `TaskResult` rastreável.

A ordem das categorias será definida por dependências técnicas, disponibilidade de dados, qualidade e viabilidade jurídica das atividades concretas.

### Fase 4 — Expansão da cobertura

Objetivos:

- Incorporar novas categorias.
- Expandir tipos de instrumentos.
- Incorporar dados adicionais.
- Ampliar testes.
- Avaliar lacunas do Core.
- Atualizar documentação.

Cada nova capacidade deverá ser habilitada individualmente.

### Fase 5 — Consolidação operacional

Objetivos:

- Avaliar qualidade e confiabilidade.
- Revisar desempenho.
- Validar rastreabilidade.
- Avaliar as atividades de aquisição e uso conforme a legislação aplicável.
- Consolidar documentação.
- Avaliar cobertura real.

A conclusão desta fase dependerá de evidências técnicas e testes.

## 26. Pendências

| Item | Estado |
|---|---|
| Universo-alvo completo da B3 | Definido |
| Implementação progressiva | Definida |
| Contratos compartilhados | Identificados |
| Compatibilidade conceitual | Auditada documentalmente |
| Política de jurisdição e uso de dados | Documentada em política transversal; incorporação técnica pendente |
| Contrato Pydantic específico | Pendente |
| Primeiro conjunto de fontes | Pendente |
| Avaliação da legislação e das condições aplicáveis às atividades concretas | Pendente por fonte e atividade |
| Adaptadores B3 | Pendentes |
| Persistência de dados | Pendente |
| Estratégia de armazenamento bruto | Pendente |
| Regras de normalização | Pendente |
| Implementação do agente | Pendente |
| Testes específicos | Pendentes |
| Registro operacional no orquestrador | Pendente |
| Cobertura operacional por categoria | Pendente |

## 27. Controle de alterações

Toda alteração deverá:

- Preservar o histórico.
- Registrar motivação.
- Identificar requisitos afetados.
- Distinguir decisão aprovada de proposta.
- Ser compatível com os contratos centrais.
- Ser acompanhada de testes quando afetar comportamento implementado.
- Ser avaliada quanto ao impacto em outros agentes e no orquestrador.
- Manter coerência com as políticas transversais de dados e jurisdição.

Alterações no Core deverão ser propostas separadamente quando não forem estritamente necessárias à especificação documental.

## 28. Políticas relacionadas

Esta especificação deverá ser lida em conjunto com:

- `docs/DATA_POLICY.md` — política geral de dados.
- `docs/SOURCE_JURISDICTION_AND_DATA_USE_POLICY.md` — política transversal de jurisdição, aquisição e uso de dados.
- `docs/ARCHITECTURE.md` — arquitetura do produto.
- `docs/AGENT_CONTRACTS.md` — contratos compartilhados dos agentes.
- `docs/ORCHESTRATOR_SPEC.md` — especificação do orquestrador.

Em matéria de aquisição e uso de dados, esta especificação de domínio complementa as políticas transversais. Se houver divergência, deverá prevalecer a interpretação que preserve a legislação aplicável, a segurança e a avaliação da atividade concreta, sem criar bloqueios genéricos baseados apenas em avisos superficiais ou ausência de licença comercial.

## 29. Estado final do documento

**Documento:** `docs/B3_AGENT_CONTRACTS.md`  
**Versão:** 0.4.0  
**Estado:** Especificação técnica consolidada, proposta para implementação.  
**Universo-alvo:** Mercado completo da B3.  
**Estratégia:** Implementação progressiva.  
**Domínio:** `Domain.B3`.  
**Identificador do agente:** `b3.market`.  
**Implementação do agente:** Pendente.  
**Conectores B3:** Pendentes.  
**Testes específicos do agente:** Pendentes.  
**Cobertura operacional:** Pendente de implementação e validação por categoria.

A especificação define a estrutura e os critérios de evolução do agente. Não declara funcionalidades inexistentes como implementadas e não autoriza operações financeiras.

---

**Fim do documento.**
