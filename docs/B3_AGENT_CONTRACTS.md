# Contratos de Domínio — Agente de Mercado B3

**Projeto:** AGENTE FINANCEIRO  
**Versão:** 0.1.0  
**Escopo:** V1.0 — somente leitura  
**Estado:** Especificação técnica proposta  
**Universo:** Mercado completo da B3  
**Dependência:** Core de contratos, identidade, evidências e orquestração

---

## 1. Objetivo

Definir os contratos específicos do Agente de Mercado B3, preservando compatibilidade com os contratos compartilhados do AGENTE FINANCEIRO.

O agente deverá receber solicitações de consulta e validação de dados de mercado, identificar os instrumentos envolvidos, validar os dados e devolver resultados estruturados e rastreáveis.

Esta especificação não implementa coleta, persistência, conectores ou execução financeira.

## 2. Princípios obrigatórios

1. Reutilizar os contratos compartilhados existentes.
2. Não duplicar os modelos de identidade do Core.
3. Não tratar ticker como identidade permanente.
4. Preservar temporalidade e proveniência.
5. Não converter ausência de dados em zero.
6. Não substituir silenciosamente dados divergentes.
7. Não misturar preços ajustados e não ajustados.
8. Não presumir parâmetros contratuais sem fonte e vigência.
9. Identificar dados sintéticos como sintéticos.
10. Respeitar as condições de acesso e utilização das fontes.
11. Manter a V1.0 exclusivamente de leitura.

## 3. Integração com o Core

### 3.1 Contratos reutilizados

| Componente | Responsabilidade |
|---|---|
| `TaskRequest` | Solicitação recebida pelo agente |
| `TaskResult` | Resultado devolvido |
| `TaskConstraints` | Restrições temporais e operacionais |
| `DataReference` | Referência dos dados utilizados |
| `ContractWarning` | Advertências estruturadas |
| `SourceReference` | Identificação da fonte |
| `EvidenceRecord` | Registro de evidência |
| `ProvenanceRecord` | Histórico de recebimento e transformação |
| `InstrumentIdentity` | Identidade do instrumento |
| `ListingIdentity` | Representação negociável |
| `ExternalIdentifier` | Identificadores externos |
| `ResolutionEngine` | Avaliação conservadora da identidade |

### 3.2 Identificador do agente

Identificador proposto:

`b3.market`

Domínio:

`Domain.B3`

O registro deverá declarar explicitamente os tipos de tarefa suportados.

### 3.3 Tipos de tarefa

Vocabulário inicial proposto:

| Identificador | Finalidade |
|---|---|
| `b3.instrument.resolve` | Resolver identidade de instrumento |
| `b3.instrument.describe` | Consultar atributos cadastrais |
| `b3.market.quote` | Consultar cotações |
| `b3.market.trades` | Consultar negócios |
| `b3.market.ohlcv` | Consultar séries OHLCV |
| `b3.market.order_book` | Consultar livro de ofertas |
| `b3.market.indices` | Consultar dados de índices |
| `b3.market.derivatives` | Consultar derivativos |
| `b3.market.corporate_actions` | Consultar eventos corporativos |
| `b3.market.validate` | Validar dados recebidos |

O registro definitivo deverá incluir somente capacidades efetivamente implementadas e testadas.

## 4. Taxonomia de instrumentos B3

A taxonomia específica do domínio deverá contemplar:

- Ações.
- BDRs.
- ETFs.
- Fundos imobiliários.
- Outros fundos listados.
- Índices.
- Futuros.
- Opções.
- Termo.
- Renda fixa listada.
- Outros instrumentos autorizados.

A classificação de domínio não deverá ser confundida com `InstrumentType` ou `AssetClass` do Core.

A implementação deverá estabelecer uma taxonomia B3 própria, com mapeamento explícito para os tipos genéricos do Core quando aplicável.

Novas categorias não deverão ser adicionadas aos enums globais sem justificativa de reutilização por outros domínios.

## 5. Contrato de entrada

O agente receberá um `TaskRequest`.

O campo `parameters` conterá a solicitação específica B3.

### 5.1 Estrutura conceitual de B3QuerySpec

| Campo | Tipo | Obrigatoriedade | Descrição |
|---|---|---|---|
| `schema_version` | string | Sim | Versão do schema de consulta |
| `query_type` | string | Sim | Tipo de consulta |
| `instrument` | objeto | Condicional | Identificação do instrumento |
| `instrument_type` | string | Condicional | Família do instrumento |
| `data_kind` | string | Condicional | Tipo de dado solicitado |
| `period` | objeto | Condicional | Intervalo temporal |
| `frequency` | string | Condicional | Granularidade solicitada |
| `adjustment_policy` | string | Condicional | Política de ajustes |
| `source_preference` | lista | Não | Fontes preferenciais |
| `include_metadata` | boolean | Não | Solicita metadados adicionais |

### 5.2 Identificação do instrumento

O objeto `instrument` poderá conter:

- `instrument_id`
- `symbol`
- `source_identifier`
- `identifier_type`
- `namespace`
- `scope`
- `reference_date`

Pelo menos uma referência de identidade deverá ser informada nas consultas que dependam de instrumento específico.

Quando houver ambiguidade, o agente deverá solicitar resolução ou rejeitar a consulta. Não deverá escolher arbitrariamente um instrumento.

### 5.3 Período

O objeto `period` deverá permitir:

- `start`
- `end`
- `reference_date`

Datas e instantes deverão ser semanticamente diferenciados.

Períodos inválidos ou invertidos deverão ser rejeitados.

O agente deverá respeitar também as restrições de `TaskConstraints`.

### 5.4 Frequência

Vocabulário inicial:

- `tick`
- `second`
- `minute`
- `daily`
- `weekly`
- `monthly`
- `event`

A frequência deverá ser compatível com o tipo de dado e a disponibilidade da fonte.

## 6. Contrato de dados de mercado

O modelo normalizado de observação deverá representar:

| Campo | Significado |
|---|---|
| `observation_id` | Identificador da observação |
| `instrument_id` | Identidade interna do instrumento |
| `listing_id` | Representação negociável |
| `data_kind` | Natureza da informação |
| `reference_time` | Tempo de referência |
| `published_at` | Tempo de publicação |
| `collected_at` | Tempo de coleta |
| `value` | Valor ou conteúdo observado |
| `unit` | Unidade de medida |
| `currency` | Moeda, quando aplicável |
| `frequency` | Granularidade |
| `source_id` | Fonte responsável |
| `quality` | Classificação de qualidade |
| `evidence_ids` | Evidências associadas |
| `provenance_ids` | Proveniência associada |

Os campos acima constituem o modelo conceitual. A implementação deverá definir tipos precisos e validações Pydantic.

## 7. Semântica dos dados

### 7.1 Cotações

Uma cotação deverá distinguir:

- preço de abertura;
- preço máximo;
- preço mínimo;
- último preço;
- preço de fechamento;
- preço de referência;
- quantidade;
- volume financeiro;
- número de negócios.

Nem todos os campos são aplicáveis a todos os instrumentos.

### 7.2 OHLCV

Uma observação OHLCV deverá identificar:

- abertura;
- máxima;
- mínima;
- fechamento;
- volume;
- intervalo temporal;
- tipo de volume;
- política de ajuste;
- sessão ou período de referência.

O volume deverá possuir semântica explícita. Quantidade negociada e volume financeiro não são intercambiáveis.

### 7.3 Negócios

Registros de negócios deverão preservar, quando disponíveis:

- identificador original;
- instrumento;
- preço;
- quantidade;
- volume financeiro;
- instante;
- origem;
- atributos específicos da modalidade.

### 7.4 Livro de ofertas

Quando autorizado e disponível, deverá distinguir:

- lado comprador;
- lado vendedor;
- preço;
- quantidade;
- posição ou nível;
- instante da observação;
- profundidade efetivamente recebida.

O agente não poderá afirmar que possui livro completo quando recebeu somente níveis parciais.

## 8. Política de ajustes

Para séries de ações e instrumentos sujeitos a eventos corporativos, a política de ajustes deverá ser explícita.

Valores conceituais:

- `unadjusted`
- `split_adjusted`
- `corporate_action_adjusted`
- `provider_adjusted`
- `unknown`

A origem e a metodologia do ajuste deverão ser preservadas.

Não será permitido combinar séries com políticas diferentes sem transformação documentada.

## 9. Derivativos

Os instrumentos derivativos deverão preservar:

- instrumento subjacente;
- contrato;
- vencimento;
- tipo de derivativo;
- especificação contratual;
- unidade de negociação;
- multiplicador, quando aplicável;
- moeda;
- fonte da especificação;
- período de vigência.

Os parâmetros contratuais deverão ser versionados.

Um contrato futuro vencido não deverá ser confundido com outro contrato de mesmo ativo subjacente.

A identificação do contrato deverá considerar a vigência e o vencimento.

## 10. Qualidade e validação

O agente deverá classificar os dados conforme os estados existentes em `DataQuality`.

Validações mínimas:

1. Schema e tipos.
2. Identidade do instrumento.
3. Temporalidade.
4. Unidade e moeda.
5. Intervalos plausíveis.
6. Duplicatas.
7. Lacunas.
8. Continuidade.
9. Consistência interna.
10. Divergência entre fontes.
11. Atualidade.
12. Proveniência.

A ausência de dados deverá ser representada explicitamente.

Uma validação inconclusiva não poderá ser convertida em aprovação.

## 11. Resolução de identidade

O agente deverá utilizar os modelos existentes:

- `ResolutionRequest`
- `ResolutionCandidate`
- `ResolutionDecision`
- `ResolutionConflict`
- `ResolutionEngine`

A resolução deverá receber candidatos e evidências previamente obtidos.

O `ResolutionEngine` não realiza pesquisa externa, coleta ou persistência.

Resultados de resolução:

- `UNIQUE`
- `MATCH_CONFIRMED`
- `MATCH_PENDING`
- `CONFLICT`

O agente deverá respeitar a semântica implementada pelo Core.

Ticker isolado não será suficiente para confirmar automaticamente uma identidade.

## 12. Contrato de saída

O resultado será devolvido em `TaskResult.result`.

Estrutura conceitual:

```json
{
  "schema_version": "1.0",
  "query_type": "b3.market.quote",
  "execution_status": "success",
  "instruments": [],
  "observations": [],
  "validation": {
    "status": "valid",
    "checks": [],
    "issues": []
  },
  "coverage": {
    "requested_period": null,
    "actual_period": null,
    "frequency": null
  },
  "limitations": []
}
```

O exemplo é estrutural. Não representa dados reais.

O envelope `TaskResult` continuará responsável por:

- `task_id`
- `agent_id`
- `domain`
- `status`
- `generated_at`
- `data_as_of`
- `sources`
- `evidence_ids`
- `provenance_ids`
- `warnings`

Os estados terminais deverão respeitar as regras do contrato compartilhado.

## 13. Regras de estado

| TaskStatus | Regra |
|---|---|
| `SUCCESS` | Resultado completo e válido para a solicitação |
| `PARTIAL` | Resultado útil, mas com limitações ou cobertura incompleta |
| `FAILED` | Falha técnica que impediu a conclusão |
| `REJECTED` | Solicitação inválida, incompatível ou não autorizada |

Uma consulta sem registros não deverá ser automaticamente considerada falha.

O significado de ausência deverá ser representado no resultado e acompanhado de justificativa.

## 14. Advertências padronizadas

Códigos iniciais propostos:

- `B3_INSTRUMENT_NOT_FOUND`
- `B3_INSTRUMENT_AMBIGUOUS`
- `B3_IDENTITY_CONFLICT`
- `B3_SOURCE_UNAVAILABLE`
- `B3_DATA_NOT_AVAILABLE`
- `B3_DATA_DELAYED`
- `B3_DATA_INCOMPLETE`
- `B3_DATA_DUPLICATED`
- `B3_DATA_GAP_DETECTED`
- `B3_DATA_CONFLICT`
- `B3_UNIT_MISMATCH`
- `B3_TEMPORAL_MISMATCH`
- `B3_ADJUSTMENT_UNKNOWN`
- `B3_CONTRACT_SPECIFICATION_MISSING`
- `B3_LICENSE_RESTRICTION`

Os códigos deverão respeitar o padrão de `ContractWarning`.

## 15. Segurança e conformidade

O agente não poderá:

- enviar ordens;
- movimentar recursos;
- operar contas;
- contornar autenticação;
- contornar limites de acesso;
- redistribuir dados sem autorização;
- armazenar credenciais em payloads;
- apresentar dados sintéticos como reais.

A integração com cada fonte dependerá de avaliação de documentação, licença, autorização, limites e condições de uso.

## 16. Testes da Fase 0

Os contratos deverão possuir testes para:

- estrutura válida de consulta;
- campos obrigatórios;
- campos desconhecidos;
- intervalos temporais inválidos;
- instrumento sem identificação;
- identidade ambígua;
- frequência incompatível;
- política de ajuste inválida;
- dados OHLCV inconsistentes;
- timestamps sem fuso;
- divergência entre fontes;
- dados incompletos;
- resultado parcial;
- resultado rejeitado;
- preservação de evidências e proveniência;
- serialização compatível com `TaskResult`.

Os testes deverão utilizar dados sintéticos identificados.

## 17. Critérios de conclusão da Fase 0

A Fase 0 será considerada concluída quando:

1. Os modelos de entrada estiverem definidos.
2. Os modelos de saída estiverem definidos.
3. A taxonomia B3 estiver documentada.
4. A semântica de dados estiver definida.
5. A política de identidade estiver integrada conceitualmente ao Core.
6. A política temporal estiver documentada.
7. As regras de qualidade estiverem definidas.
8. Os códigos de advertência estiverem padronizados.
9. Os contratos estiverem compatíveis com o orquestrador.
10. Os testes dos contratos estiverem implementados e aprovados.

## 18. Pendências

- Confirmar a taxonomia definitiva dos instrumentos.
- Definir os schemas Pydantic.
- Definir a estratégia de serialização.
- Definir a política de consultas sem resultado.
- Definir os limites de tamanho de resposta.
- Mapear os tipos de dados disponíveis por fonte.
- Revisar documentação e condições de uso da B3.

---

**Estado:** documento de especificação inicial.  
**Implementação:** pendente.  
**Testes:** pendentes.  
**Publicação:** não autorizada nesta etapa.