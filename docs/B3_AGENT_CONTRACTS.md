# Contratos do Agente de Mercado B3

**Projeto:** AGENTE FINANCEIRO  
**Versão do documento:** 0.2.0  
**Escopo:** V1.0 — somente leitura  
**Estado:** Especificação técnica proposta  
**Domínio:** `Domain.B3`  
**Identificador do agente proposto:** `b3.market`

---

## 1. Objetivo

Definir os contratos funcionais e técnicos do Agente de Mercado B3, responsável por consultar, identificar, validar, normalizar e disponibilizar dados de instrumentos e mercados negociados na B3.

O agente deverá integrar-se à arquitetura do AGENTE FINANCEIRO, utilizando os contratos centrais, os mecanismos de evidência, a proveniência dos dados e o orquestrador já existentes.

Esta especificação estabelece uma fronteira entre:

- Identificação de instrumentos.
- Consulta de dados de mercado.
- Validação da integridade dos dados.
- Normalização dos resultados.
- Registro de evidências e proveniência.
- Comunicação dos resultados ao orquestrador.

Não define uma implementação de conexão com a B3, nem presume disponibilidade de APIs, feeds, licenças ou permissões de acesso.

## 2. Estado e classificação das definições

As definições deste documento devem ser interpretadas conforme a classificação abaixo:

| Classificação | Significado |
|---|---|
| Aprovado | Decisão explicitamente autorizada pelo proprietário. |
| Requisito | Condição obrigatória do produto. |
| Proposta | Solução técnica apresentada para avaliação. |
| Hipótese | Premissa ainda não validada. |
| Implementado | Comprovado no código do repositório. |
| Testado | Comprovado por execução identificável de testes. |
| Pendente | Trabalho ainda não concluído. |

### 2.1 Decisões e requisitos estabelecidos

- A V1.0 opera exclusivamente em modo de leitura.
- O agente não envia ordens, não movimenta recursos e não opera contas de corretoras.
- O roteamento é explícito: o `TaskRequest.agent_id` identifica o agente destinatário.
- O orquestrador valida a compatibilidade da solicitação e não escolhe automaticamente outro agente.
- Os contratos centrais do projeto são a referência de integração.
- Dados devem preservar fonte, temporalidade, unidade, metodologia, qualidade e proveniência.
- Dados ausentes não podem ser interpretados como zero.
- Divergências entre fontes devem ser identificadas, não ocultadas.

### 2.2 Universo de instrumentos

A taxonomia deste documento é extensível e contempla categorias de instrumentos negociados ou admitidos à negociação na B3.

**A cobertura operacional será implementada por fases.**

O primeiro subconjunto de instrumentos ainda depende de confirmação. Portanto, este documento não declara que todo o mercado B3 será coberto na primeira entrega.

## 3. Responsabilidades do agente

O agente deverá:

1. Receber solicitações encaminhadas pelo orquestrador.
2. Validar o tipo e os parâmetros da tarefa.
3. Identificar os instrumentos solicitados.
4. Consultar fontes autorizadas e disponíveis.
5. Preservar os dados originais recebidos.
6. Validar estrutura, tipos, unidades e temporalidade.
7. Normalizar os dados para os contratos internos.
8. Registrar evidências e proveniência.
9. Identificar lacunas, atrasos e divergências.
10. Produzir resultados estruturados.
11. Retornar `TaskResult` compatível com o contrato central.

### 3.1 Fora do escopo

Não são responsabilidades da V1.0:

- Enviar ordens de compra ou venda.
- Executar operações em corretoras.
- Movimentar recursos financeiros.
- Administrar carteiras de terceiros.
- Garantir disponibilidade de dados em tempo real.
- Contornar autenticação, limites ou controles de provedores.
- Produzir previsões de preços sem metodologia e validação próprias.
- Inferir dados inexistentes.
- Declarar cobertura de instrumentos não implementada.

## 4. Integração com a arquitetura central

O agente deverá reutilizar os componentes existentes, sem duplicar contratos ou criar modelos paralelos desnecessários.

### 4.1 TaskRequest

O agente recebe um `TaskRequest` contendo, entre outros campos:

- `task_id`
- `agent_id`
- `domain`
- `task_type`
- `parameters`
- `constraints`

A solicitação deve respeitar:

- `agent_id` correspondente ao agente registrado.
- `domain` igual a `Domain.B3`.
- `task_type` suportado pelo agente.
- `constraints.read_only` obrigatoriamente verdadeiro.

As restrições temporais e de qualidade deverão ser respeitadas quando fornecidas.

### 4.2 TaskResult

A resposta deverá utilizar o contrato central `TaskResult`.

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

O agente não deverá criar um formato alternativo de resposta para substituir `TaskResult`.

### 4.3 DataReference

As referências de dados deverão utilizar `DataReference`, preservando, conforme aplicável:

- Identificador da fonte.
- Tipo de dado.
- Data de referência.
- Data de publicação.
- Data de coleta.
- Frequência.
- Unidade.
- Moeda.
- Qualidade.
- Identificadores de evidência e proveniência.

### 4.4 Evidências e proveniência

Utilizar os modelos centrais existentes:

- `SourceReference`
- `EvidenceRecord`
- `ProvenanceRecord`
- `EvidenceAssessment`

O agente deverá manter a rastreabilidade entre o dado recebido, sua transformação e o resultado entregue.

Não deverá criar uma segunda estrutura institucional de evidências sem justificativa arquitetural e aprovação.

### 4.5 Identificação e resolução

Utilizar os componentes existentes em `core/identifiers.py` e `core/resolution.py`:

- `InstrumentIdentity`
- `MarketIdentity`
- `ListingIdentity`
- `ExternalIdentifier`
- `ResolutionRequest`
- `ResolutionCandidate`
- `ResolutionDecision`
- `ResolutionConflict`
- `ResolutionEngine`

A resolução de identidade deve ser conservadora.

Um ticker isolado não constitui evidência suficiente para confirmar a identidade de um instrumento.

## 5. Identificação do agente e tarefas

### 5.1 Identificador proposto

`b3.market`

O identificador deverá ser consistente com o registro de agentes e com o padrão de identificação do projeto.

### 5.2 Domínio

`Domain.B3`

### 5.3 Tipos de tarefa propostos

| Task type | Responsabilidade |
|---|---|
| `b3.instrument.resolve` | Resolver a identidade de um instrumento. |
| `b3.instrument.describe` | Consultar características e metadados. |
| `b3.market.quote` | Consultar cotações. |
| `b3.market.trades` | Consultar negócios realizados. |
| `b3.market.ohlcv` | Consultar séries OHLCV. |
| `b3.market.order_book` | Consultar livro de ofertas, quando autorizado. |
| `b3.market.indices` | Consultar dados de índices. |
| `b3.market.derivatives` | Consultar dados de derivativos. |
| `b3.market.corporate_actions` | Consultar eventos corporativos. |
| `b3.market.validate` | Validar dados previamente obtidos. |

A inclusão nesta tabela define uma capacidade contratual proposta, não comprova que a tarefa esteja implementada ou que exista fonte disponível.

O registro do agente deverá anunciar apenas tarefas efetivamente suportadas pela implementação correspondente.

## 6. Taxonomia de instrumentos

A taxonomia deverá permitir extensão sem obrigar a implementação simultânea de todas as categorias.

Categorias previstas:

1. Ações.
2. BDRs.
3. ETFs.
4. FIIs.
5. Outros fundos listados.
6. Índices.
7. Contratos futuros.
8. Opções.
9. Contratos a termo.
10. Instrumentos de renda fixa listados.
11. Outros instrumentos admitidos e autorizados.

A classificação operacional deverá ser compatível com `InstrumentType`, sem criar enumerações duplicadas quando o tipo já existir no Core.

A disponibilidade de cada categoria dependerá de:

- Fonte de dados identificada.
- Condições de acesso e licença verificadas.
- Identificação inequívoca do instrumento.
- Modelo de dados compatível.
- Testes de validação.
- Critérios de aceitação documentados.

## 7. Contrato conceitual de consulta

O contrato abaixo representa a estrutura lógica esperada para uma consulta. Não constitui uma classe Pydantic já implementada.

### 7.1 B3QuerySpec

| Campo | Finalidade |
|---|---|
| `schema_version` | Versão do contrato de consulta. |
| `query_type` | Tipo de consulta solicitada. |
| `instrument` | Identificador ou referência do instrumento. |
| `instrument_type` | Tipo de instrumento, quando conhecido. |
| `data_kind` | Natureza do dado solicitado. |
| `period` | Intervalo temporal solicitado. |
| `frequency` | Frequência desejada. |
| `adjustment_policy` | Política de ajustes aplicável. |
| `source_preference` | Preferência de fonte, quando permitida. |
| `include_metadata` | Indica se os metadados devem ser retornados. |

### 7.2 Regras

- Campos obrigatórios deverão ser definidos conforme o tipo de consulta.
- Parâmetros desconhecidos não poderão ser silenciosamente ignorados.
- Datas deverão possuir semântica temporal explícita.
- Frequências deverão ser compatíveis com o tipo de dado e a fonte.
- Preferências de fonte não poderão violar a hierarquia institucional ou as condições de licença.
- O contrato deverá ser validado antes de qualquer consulta externa.

## 8. Identidade do instrumento

A identidade de um instrumento deverá distinguir o ativo econômico, sua listagem e seus identificadores externos.

A identificação poderá considerar:

- `instrument_id`
- `symbol`
- `source_identifier`
- `identifier_type`
- `namespace`
- `scope`
- `reference_date`
- Mercado e bolsa.
- Moeda de cotação.
- Vigência do identificador.

### 8.1 Regras de resolução

1. Não presumir que símbolos iguais representam o mesmo instrumento.
2. Não presumir que símbolos diferentes representam instrumentos diferentes.
3. Preservar o identificador original fornecido pela fonte.
4. Registrar o namespace de cada identificador externo.
5. Considerar a validade temporal dos identificadores.
6. Registrar conflitos de identidade.
7. Não confirmar identidade sem evidência suficiente.
8. Encaminhar ambiguidades para resolução, sem selecionar arbitrariamente um candidato.

A confirmação deverá respeitar os critérios do `ResolutionEngine`.

## 9. Período e temporalidade

O agente deverá distinguir três referências temporais:

- **Reference time:** instante ou período ao qual o dado se refere.
- **Published at:** momento em que a fonte publicou o dado.
- **Collected at:** momento em que o sistema coletou o dado.

Essas referências não são intercambiáveis.

### 9.1 Regras temporais

- Datas e horários deverão possuir fuso explícito.
- Timestamps internos deverão ser normalizados para UTC.
- O fuso original da fonte deverá ser preservado como metadado quando disponível.
- Timestamps sem fuso não poderão ser tratados como UTC por presunção.
- Atrasos deverão ser mensurados em relação à referência temporal adequada.
- Dados históricos revisados deverão preservar a possibilidade de reconstrução da versão anterior.
- Revisões não poderão sobrescrever silenciosamente registros anteriores.

A data de coleta não representa necessariamente a data de atualização do mercado.

## 10. Contrato conceitual de observação

Cada observação deverá representar uma unidade identificável de informação de mercado.

Estrutura lógica proposta:

| Campo | Finalidade |
|---|---|
| `observation_id` | Identificador único da observação. |
| `instrument_id` | Identidade interna do instrumento. |
| `listing_id` | Identidade da listagem, quando aplicável. |
| `data_kind` | Tipo do dado. |
| `reference_time` | Referência temporal da observação. |
| `published_at` | Publicação pela fonte. |
| `collected_at` | Coleta pelo sistema. |
| `value` | Valor ou conteúdo observado. |
| `unit` | Unidade de medida. |
| `currency` | Moeda, quando aplicável. |
| `frequency` | Frequência do dado. |
| `source_id` | Identificador da fonte. |
| `quality` | Classificação de qualidade. |
| `evidence_ids` | Evidências relacionadas. |
| `provenance_ids` | Registros de proveniência relacionados. |

A estrutura deverá ser mapeada para os contratos centrais disponíveis, evitando duplicação de modelos.

Campos opcionais deverão ser explicitamente definidos. A ausência de informação não deverá ser representada por valores artificiais.

## 11. Semântica dos dados de mercado

### 11.1 Quote

Uma cotação deverá identificar, conforme a fonte disponibilizar:

- Instrumento.
- Preço.
- Tipo de preço.
- Moeda.
- Referência temporal.
- Publicação.
- Coleta.
- Condição de atraso.
- Fonte.
- Qualidade.

Não presumir que uma cotação representa o último negócio realizado.

### 11.2 Trades

Cada negócio deverá preservar, quando disponibilizado:

- Identificador original do negócio.
- Instrumento.
- Preço.
- Quantidade.
- Volume financeiro, quando fornecido ou calculável com segurança.
- Timestamp.
- Condições ou qualificadores do negócio.
- Fonte.

A ausência de identificador original deverá ser explicitada.

Não criar identificadores que possam ser confundidos com identificadores oficiais da fonte.

### 11.3 OHLCV

Séries OHLCV deverão distinguir:

- Open.
- High.
- Low.
- Close.
- Volume.

Quando disponíveis, deverão preservar também:

- Volume financeiro.
- Quantidade de negócios.
- Início e fim do intervalo.
- Frequência.
- Tipo de sessão.
- Política de ajuste.
- Fonte e qualidade.

Validações mínimas:

- `high` não poderá ser inferior a `low`.
- `high` deverá ser compatível com `open` e `close`.
- `low` deverá ser compatível com `open` e `close`.
- Volume não poderá ser negativo.
- Unidade e moeda deverão ser consistentes.
- Lacunas temporais deverão ser identificadas, não preenchidas automaticamente.

### 11.4 Order book

Quando houver fonte autorizada, o livro de ofertas deverá preservar:

- Lado da oferta.
- Preço.
- Quantidade.
- Nível.
- Timestamp.
- Fonte.
- Profundidade efetivamente disponibilizada.

A ausência de níveis não significa ausência de liquidez.

Não reconstruir um livro completo a partir de dados parciais sem identificar explicitamente a limitação.

### 11.5 Índices

Dados de índices deverão identificar:

- Código e identidade do índice.
- Valor.
- Data e hora de referência.
- Metodologia, quando disponível.
- Moeda ou unidade.
- Fonte.
- Condição de divulgação e atraso.

Não confundir valor de índice com preço negociável de um instrumento.

### 11.6 Derivativos

Os dados de derivativos deverão preservar, quando disponíveis:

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

Não presumir que contratos com códigos semelhantes possuem especificações idênticas.

As especificações deverão ser temporalmente válidas para o contrato consultado.

## 12. Política de ajustes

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
3. Registrar a origem e a metodologia do ajuste.
4. Identificar eventos corporativos relevantes.
5. Preservar o valor original disponibilizado pela fonte.
6. Identificar quando a política de ajuste for desconhecida.

A transformação de uma série deverá ser reproduzível e rastreável.

## 13. Hierarquia de fontes

A política geral de dados do projeto estabelece a seguinte hierarquia:

1. Fontes oficiais.
2. Provedores licenciados.
3. Fontes públicas secundárias para contexto e conferência.

Para o domínio B3, a fonte institucional de referência é a própria B3.

Portal institucional: https://www.b3.com.br/

A utilização de qualquer fonte dependerá de avaliação específica de:

- Disponibilidade.
- Autorização de acesso.
- Licença.
- Limites de consulta.
- Atribuição.
- Redistribuição.
- Retenção.
- Autenticação.
- Condições comerciais.

A existência de informação pública não implica autorização irrestrita para coleta automatizada, armazenamento ou redistribuição.

Nenhum controle técnico ou contratual poderá ser contornado.

## 14. Qualidade e validação

A classificação deverá reutilizar `DataQuality`, quando compatível com a situação observada.

Estados existentes relevantes:

- `VALID`
- `INCOMPLETE`
- `DELAYED`
- `SUSPECT`
- `INVALID`
- `UNVERIFIED`

### 14.1 Validações estruturais

- Schema.
- Campos obrigatórios.
- Tipos de dados.
- Formatos.
- Identificadores.
- Unidades.
- Moedas.
- Valores permitidos.

### 14.2 Validações temporais

- Timestamp válido.
- Fuso conhecido.
- Ordem temporal coerente.
- Data de publicação.
- Data de coleta.
- Frequência compatível.
- Atraso identificável.
- Vigência dos identificadores e especificações.

### 14.3 Validações quantitativas

- Valores numéricos válidos.
- Quantidades não negativas.
- Preços compatíveis com as regras do instrumento.
- Consistência OHLC.
- Unidade e moeda coerentes.
- Ausência de duplicatas indevidas.
- Continuidade temporal avaliada conforme calendário e sessão aplicáveis.

### 14.4 Validações entre fontes

Quando houver fontes independentes:

- Comparar referências temporais equivalentes.
- Comparar unidades e moedas equivalentes.
- Identificar diferenças.
- Preservar os valores originais.
- Registrar metodologia de comparação.
- Não selecionar automaticamente o valor mais conveniente.

Divergências deverão produzir evidências e advertências.

### 14.5 Dados ausentes

- Ausência não equivale a zero.
- Campo desconhecido não equivale a campo inválido.
- Dado não publicado não equivale a dado indisponível por falha.
- Estimativas deverão ser identificadas.
- Imputações não poderão ser introduzidas silenciosamente.

## 15. Estados de execução

O agente deverá utilizar os estados definidos no contrato central `TaskResult`.

### SUCCESS

A tarefa foi concluída e o resultado atende aos critérios solicitados.

### PARTIAL

Foi possível obter parte do resultado, mas existem lacunas, limitações ou advertências relevantes.

### FAILED

A execução não pôde produzir um resultado válido por falha operacional ou técnica.

### REJECTED

A solicitação não foi aceita por incompatibilidade contratual, restrição de segurança, parâmetro inválido ou ausência de capacidade suportada.

O resultado deverá obedecer às regras de consistência do contrato central.

Falhas e rejeições não deverão ser mascaradas como resultados parciais.

## 16. Advertências padronizadas

Os códigos abaixo são propostas de nomenclatura. Sua implementação deverá ser centralizada e documentada.

| Código | Significado |
|---|---|
| `B3_SOURCE_UNAVAILABLE` | Fonte indisponível. |
| `B3_SOURCE_UNAUTHORIZED` | Acesso não autorizado. |
| `B3_LICENSE_UNVERIFIED` | Condições de licença não verificadas. |
| `B3_DATA_DELAYED` | Dado atrasado. |
| `B3_DATA_INCOMPLETE` | Dado incompleto. |
| `B3_DATA_SUSPECT` | Dado suspeito. |
| `B3_DATA_INVALID` | Dado inválido. |
| `B3_DATA_GAP` | Lacuna identificada. |
| `B3_DUPLICATE_OBSERVATION` | Observação duplicada. |
| `B3_IDENTITY_AMBIGUOUS` | Identidade ambígua. |
| `B3_IDENTITY_UNCONFIRMED` | Identidade não confirmada. |
| `B3_SOURCE_DIVERGENCE` | Divergência entre fontes. |
| `B3_ADJUSTMENT_UNKNOWN` | Política de ajuste desconhecida. |
| `B3_UNSUPPORTED_INSTRUMENT` | Instrumento não suportado. |
| `B3_UNSUPPORTED_FREQUENCY` | Frequência não suportada. |
| `B3_TEMPORAL_INCONSISTENCY` | Inconsistência temporal. |

Advertências deverão conter contexto suficiente para diagnóstico, sem expor credenciais ou informações sensíveis.

## 17. Proveniência e auditoria

Cada resultado deverá permitir reconstruir sua origem e seu processamento.

A proveniência deverá identificar, conforme aplicável:

- Fonte.
- Identificador original.
- Momento de coleta.
- Momento de publicação.
- Referência temporal.
- Versão ou revisão.
- Transformações realizadas.
- Validações executadas.
- Evidências relacionadas.
- Resultado da avaliação de qualidade.

Transformações deverão ser determinísticas sempre que possível.

O agente deverá preservar os dados originais necessários à auditoria, respeitando as condições de licença e retenção.

## 18. Segurança e conformidade

Requisitos obrigatórios:

- Somente leitura na V1.0.
- Nenhuma execução de ordens.
- Nenhuma movimentação financeira.
- Nenhum armazenamento de credenciais em código-fonte.
- Segredos somente em mecanismos seguros de configuração.
- Nenhuma credencial em logs.
- Respeito aos limites de acesso das fontes.
- Respeito às licenças e condições de redistribuição.
- Validação de parâmetros antes de consultas externas.
- Tratamento seguro de respostas externas.
- Registro de falhas sem exposição de dados sensíveis.

O agente não deverá implementar mecanismos para contornar autenticação, bloqueios, limites ou controles institucionais.

## 19. Testes exigidos

A implementação deverá possuir testes unitários e de integração compatíveis com a arquitetura do projeto.

### 19.1 Contratos

- Parâmetros obrigatórios.
- Tipos inválidos.
- Campos desconhecidos.
- Valores incompatíveis.
- Imutabilidade, quando aplicável.
- Compatibilidade com `TaskRequest` e `TaskResult`.

### 19.2 Identidade

- Símbolo válido.
- Símbolo inexistente.
- Identificadores externos.
- Identificadores com vigências diferentes.
- Colisão de símbolos.
- Ambiguidade.
- Evidência insuficiente.
- Conflito entre candidatos.

### 19.3 Temporalidade

- Timestamp UTC.
- Timestamp com offset.
- Timestamp sem fuso.
- Publicação posterior à coleta.
- Dados atrasados.
- Lacunas temporais.
- Revisões históricas.

### 19.4 Dados de mercado

- Quote.
- Trades.
- OHLCV.
- Order book.
- Índices.
- Derivativos.
- Eventos corporativos.

Os testes deverão considerar apenas as categorias implementadas na respectiva fase.

### 19.5 Qualidade e proveniência

- Dados válidos.
- Dados incompletos.
- Dados inválidos.
- Duplicatas.
- Divergências.
- Ausência de dados.
- Evidência ausente.
- Proveniência incompleta.
- Transformação reproduzível.

### 19.6 Integração com o orquestrador

- Agente registrado.
- Agente desabilitado.
- Domínio incompatível.
- Tipo de tarefa não suportado.
- Identidade de execução preservada.
- Resultado compatível com a solicitação.
- Rejeição de solicitações inválidas.
- Nenhum fallback para outro agente.

## 20. Critérios de aceitação da especificação

A Fase 0 será considerada documentalmente concluída quando:

1. A especificação estiver versionada no repositório.
2. Os contratos centrais utilizados estiverem identificados.
3. A fronteira entre Core, agente e fontes estiver definida.
4. Os tipos de tarefa estiverem documentados.
5. A taxonomia de instrumentos estiver definida como extensível.
6. A cobertura operacional inicial estiver identificada como pendente de confirmação.
7. A política de identidade estiver definida.
8. As regras temporais estiverem documentadas.
9. Os requisitos de qualidade estiverem definidos.
10. As exigências de evidência e proveniência estiverem definidas.
11. Os requisitos de segurança estiverem definidos.
12. Os critérios de teste estiverem documentados.
13. As propostas estiverem claramente separadas das decisões aprovadas.

A conclusão documental não significa que o agente esteja implementado.

## 21. Pendências para as próximas fases

| Item | Estado |
|---|---|
| Confirmar o primeiro subconjunto de instrumentos | Pendente |
| Identificar fontes efetivamente disponíveis | Pendente |
| Verificar licenças e condições de acesso | Pendente |
| Definir contratos Pydantic específicos, se necessários | Pendente |
| Definir adaptadores de fonte | Pendente |
| Definir estratégia de armazenamento bruto | Pendente |
| Definir normalização e persistência | Pendente |
| Implementar validações específicas | Pendente |
| Registrar o agente no orquestrador | Pendente |
| Implementar testes do agente | Pendente |
| Atualizar documentação de arquitetura e roadmap | Pendente |

Nenhum item deverá ser marcado como implementado sem evidência no código e nos testes.

## 22. Organização arquitetural proposta

A implementação deverá respeitar a separação modular existente.

Responsabilidades conceituais:

- `agents/b3/`: comportamento e coordenação do agente de domínio.
- `institutions/brazil/b3/`: integração com fontes institucionais B3.
- `core/`: contratos, identidade, evidência, proveniência e componentes compartilhados.
- `data/`: mecanismos compartilhados de tratamento e armazenamento de dados.
- `orchestrator/`: registro, roteamento e execução.

Essa organização não autoriza criar arquivos ou interfaces sem verificar a estrutura atual e os contratos existentes.

O agente deverá consumir adaptadores de fonte por interfaces explícitas. A implementação concreta de cada adaptador dependerá da fonte selecionada e de sua autorização de uso.

## 23. Controle de alterações

Toda alteração nesta especificação deverá:

- Preservar o histórico de versões.
- Registrar a motivação da mudança.
- Identificar requisitos afetados.
- Distinguir decisão aprovada de proposta.
- Ser compatível com os contratos centrais.
- Ser acompanhada de testes quando afetar comportamento implementado.

Alterações de contrato que afetem outros agentes ou o orquestrador deverão ser avaliadas quanto à compatibilidade.

---

## Estado final do documento

**Documento:** `docs/B3_AGENT_CONTRACTS.md`  
**Versão:** 0.2.0  
**Estado:** Especificação técnica proposta.  
**Implementação do agente:** Pendente.  
**Conectores B3:** Pendentes.  
**Testes específicos do agente:** Pendentes.  
**Subconjunto operacional inicial:** Pendente de confirmação.

A especificação define a fronteira técnica do agente, mas não declara funcionalidades inexistentes como implementadas.