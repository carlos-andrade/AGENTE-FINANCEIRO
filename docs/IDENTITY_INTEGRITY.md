
# Política de Integridade e Unicidade de Identidade

**Projeto:** AGENTE FINANCEIRO  
**Versão:** 1.1  
**Estado:** Proposta arquitetural revisada  
**Domínio:** Integridade referencial, unicidade, temporalidade, proveniência e prevenção de duplicidades.

---

## 1. Objetivo

Definir as regras de integridade das entidades de identidade financeira do AGENTE FINANCEIRO.

Esta política complementa:

- `IDENTITY_RESOLUTION.md`
- `src/agente_financeiro/core/identifiers.py`

O objetivo é impedir:

- Duplicação indevida de instrumentos.
- Associação de identificadores a entidades incorretas.
- Colisões entre códigos de diferentes provedores.
- Perda de histórico de identificadores.
- Sobreposição indevida de períodos de validade.
- Referências a entidades inexistentes.
- Resolução automática de identidades ambíguas.
- Perda de proveniência das informações.
- Alterações históricas sem rastreabilidade.

As regras serão aplicáveis aos quatro domínios:

- B3.
- INTERNATIONAL.
- MACRO.
- CRYPTO.

A política define requisitos conceituais e de integridade. Não determina antecipadamente o banco de dados nem sua implementação física.

## 2. Princípios de integridade

### 2.1 Identidade interna

Cada entidade persistente deverá possuir uma chave primária UUID.

O UUID deverá:

- Ser gerado uma única vez.
- Permanecer estável durante toda a vida da entidade.
- Não depender de ticker ou identificador externo.
- Não ser reutilizado após exclusão lógica ou encerramento.
- Ser preservado durante alterações de atributos.
- Ser validado por integridade referencial na persistência.

O UUID identifica a entidade interna, não comprova sua identidade econômica.

### 2.2 Identificadores externos

Identificadores externos não serão utilizados como chaves primárias internas.

Cada registro deverá possuir, conceitualmente:

- Identificador interno.
- Tipo do identificador.
- Valor original.
- Namespace.
- Escopo.
- Entidade relacionada.
- Período de validade.
- Estado do identificador.
- Referência à proveniência.
- Data de registro.
- Histórico de alterações.

A normalização não poderá destruir o valor original recebido.

O sistema deverá preservar tanto a representação original quanto a representação normalizada utilizada na comparação, quando aplicável.

### 2.3 Integridade referencial

Toda referência entre entidades deverá apontar para uma entidade existente.

Exemplos:

- Uma listagem deverá referenciar um instrumento existente.
- Um identificador de instrumento deverá referenciar um instrumento existente.
- Um ticker deverá referenciar uma listagem existente.
- Uma série macroeconômica deverá referenciar sua definição canônica.
- Uma observação de mercado deverá referenciar a entidade correspondente.

A aplicação não poderá considerar uma referência válida apenas porque recebeu um UUID sintaticamente correto.

A existência e a compatibilidade da entidade deverão ser verificadas na camada de persistência e nas regras de domínio.

### 2.4 Separação de responsabilidades

O sistema deverá distinguir:

1. Identidade interna da entidade.
2. Identificadores externos associados.
3. Evidências utilizadas na resolução.
4. Estado da resolução.
5. Histórico temporal.
6. Proveniência dos dados.
7. Eventos de auditoria.

Esses conceitos não deverão ser comprimidos em um único campo ou modelo sem justificativa arquitetural.

## 3. Modelo de unicidade

A unicidade será definida de acordo com o tipo de identificador, namespace, escopo, entidade e temporalidade.

Não deverá existir uma regra universal baseada somente no valor textual.

### 3.1 UUID

Regra:

- UUID único dentro da respectiva tabela de entidades.

Restrição futura:

- PRIMARY KEY.

### 3.2 ISIN

O ISIN deverá identificar um instrumento financeiro, não uma listagem específica.

Regras:

- Validar formato e checksum conforme o padrão aplicável.
- Normalizar a representação para maiúsculas.
- Preservar o valor original recebido.
- Considerar a fonte responsável pela confirmação.
- Impedir associação simultânea a instrumentos incompatíveis.
- Registrar conflitos sem resolver automaticamente por coincidência textual.

A validação deverá incluir o algoritmo de checksum aplicável ao ISIN.

A presença de 12 caracteres alfanuméricos não comprova validade.

A unicidade deverá ser definida no nível do instrumento e dentro do escopo de identidade adotado pelo sistema.

A existência de múltiplas listagens do mesmo instrumento não deverá produzir duplicação de identidade.

A política não deverá presumir que todo instrumento possui ISIN.

### 3.3 Ticker

O ticker deverá identificar uma listagem, e não diretamente um instrumento abstrato.

Chave lógica proposta:

- Namespace ou fonte de identificação.
- MIC ou identificador equivalente do mercado.
- Símbolo.
- Período de validade.

Regras:

- O mesmo ticker poderá existir em mercados diferentes.
- A coincidência de ticker não comprova identidade econômica.
- Alterações de ticker deverão preservar o histórico.
- Reutilização histórica de ticker deverá ser permitida quando os períodos forem distintos e comprovados.
- A ausência de MIC deverá ser compensada por identificador de mercado documentado.

A unicidade temporal deverá impedir sobreposição indevida de identificadores equivalentes dentro do mesmo escopo.

### 3.4 Identificadores de provedores

Chave lógica proposta:

- Namespace do provedor.
- Tipo de identificador.
- Valor do identificador.
- Escopo do provedor.
- Período de validade.

Regras:

- O mesmo código textual poderá existir em provedores diferentes.
- O identificador deverá permanecer vinculado ao namespace de origem.
- A reutilização de códigos deverá ser tratada conforme as regras documentadas do provedor.
- Códigos não poderão ser associados automaticamente a instrumentos incompatíveis.
- A ausência de escopo deverá ser tratada como insuficiência de informação, não como autorização para associação.

### 3.5 Séries macroeconômicas

Chave lógica proposta:

- Instituição responsável.
- Código oficial da série.
- País ou região.
- Versão metodológica, quando aplicável.

A definição canônica da série deverá distinguir:

- Instituição produtora.
- Código oficial.
- Conceito econômico medido.
- Unidade de medida.
- Frequência.
- Cobertura geográfica.
- Metodologia.
- Histórico de revisões.

Frequência e unidade deverão pertencer à definição da série ou à sua versão metodológica, conforme a natureza da fonte.

Mudanças metodológicas deverão ser registradas.

Não será permitido tratar séries com metodologias diferentes como equivalentes apenas porque possuem nomes semelhantes.

Uma alteração de código oficial não deverá produzir automaticamente uma nova identidade econômica nem ser interpretada automaticamente como continuidade da anterior.

A decisão dependerá de evidências da instituição responsável.

### 3.6 Identidades no domínio CRYPTO

O domínio CRYPTO deverá distinguir entidades diferentes.

No mínimo:

- Ativo cripto.
- Ativo nativo de uma rede.
- Token.
- Contrato inteligente.
- Endereço de carteira ou conta.
- Rede blockchain.

Um endereço blockchain não deverá ser considerado automaticamente um ativo financeiro.

Chave lógica de um endereço ou contrato:

- Rede.
- Namespace.
- Tipo de entidade.
- Endereço ou identificador do contrato.

Regras:

- Endereços deverão ser interpretados dentro da rede correspondente.
- Redes diferentes não poderão ser consideradas equivalentes apenas pela representação textual.
- A normalização deverá respeitar o protocolo e o padrão de endereço.
- Contratos de tokens deverão ser diferenciados dos ativos nativos.
- Endereços de carteiras não deverão ser associados diretamente à identidade de um ativo.
- Identificadores de contratos deverão preservar a rede e o contexto de origem.

A implementação deverá revisar a modelagem atual de `BLOCKCHAIN_ADDRESS` antes de utilizá-la como associação direta a `CRYPTO_ASSET`.

## 4. Temporalidade

A identidade financeira exige preservação histórica.

O sistema deverá distinguir duas dimensões temporais independentes.

### 4.1 Tempo de validade

Representa quando o identificador era considerado válido no mercado ou na fonte de origem.

Campos conceituais:

- `valid_from`
- `valid_until`

### 4.2 Tempo de registro

Representa quando o AGENTE FINANCEIRO recebeu e registrou a informação.

Campos conceituais:

- `recorded_at`
- `superseded_at`

Esses campos deverão utilizar timestamps com fuso explícito, normalizados para UTC na persistência.

A separação permite responder:

- Qual identificador era válido em determinada data?
- Quando o sistema tomou conhecimento da alteração?
- Qual informação estava disponível em determinado momento?
- Uma correção foi recebida posteriormente?
- Qual versão da informação era conhecida antes de uma correção?

### 4.3 Intervalos de validade

A política deverá adotar intervalos semiabertos:

`[valid_from, valid_until)`

O início pertence ao intervalo e o fim não pertence.

Um valor nulo em `valid_until` representa ausência de encerramento conhecido.

Quando dois registros utilizarem a mesma chave lógica, seus intervalos de validade não poderão se sobrepor, desde que exista informação temporal suficiente para verificar a sobreposição.

A ausência de uma data não poderá ser convertida artificialmente em uma data conhecida.

Quando os limites temporais forem desconhecidos, o sistema deverá classificar a situação como temporalmente indeterminada.

Não poderá presumir que dois registros são temporalmente compatíveis apenas porque faltam datas.

### 4.4 Intervalos consecutivos

Intervalos consecutivos deverão ser permitidos.

Exemplo:

- Registro A: `[2026-01-01, 2026-07-01)`
- Registro B: `[2026-07-01, infinito)`

Os intervalos não se sobrepõem.

### 4.5 Correções temporais

Quando uma fonte corrigir uma data histórica:

- Preservar a informação anteriormente registrada.
- Registrar a nova informação.
- Preservar o momento de recebimento da correção.
- Identificar a fonte responsável.
- Registrar a justificativa ou referência da correção.
- Permitir reconstruir o estado anterior e o estado corrigido.

A correção não poderá apagar silenciosamente o histórico anterior.

### 4.6 Ausência de datas

Quando a fonte não informar uma data de início ou encerramento:

- Preservar a ausência de informação.
- Não inventar datas.
- Não utilizar `recorded_at` como substituto de `valid_from`.
- Registrar a limitação temporal da informação.
- Evitar conclusões que dependam de uma data não comprovada.

## 5. Integridade entre entidades

### 5.1 Instrumento e listagem

Uma listagem deverá referenciar exatamente um instrumento canônico.

Um instrumento poderá possuir várias listagens.

Exemplo conceitual:

Instrumento A:
- Listagem A1.
- Listagem A2.
- Listagem A3.

A existência de várias listagens não implica duplicação do instrumento.

### 5.2 Instrumento e identificadores

Um instrumento poderá possuir vários identificadores externos.

Cada registro de identificador deverá apontar para uma única entidade.

A associação deverá verificar:

- Namespace.
- Tipo.
- Escopo.
- Temporalidade.
- Fonte.
- Estado de validação.
- Evidências disponíveis.

Um identificador não poderá associar instrumentos incompatíveis sem resolução explícita do conflito.

### 5.3 Listagem e ticker

Um ticker deverá identificar uma listagem, e não diretamente um instrumento abstrato.

A associação deverá preservar o contexto do mercado e o histórico de mudanças.

### 5.4 Séries macroeconômicas

Uma observação de uma série deverá referenciar a definição da série correspondente.

Revisões de valores publicados deverão preservar a informação anterior e permitir identificar a versão conhecida pelo sistema em cada momento.

A revisão de um valor não deverá ser confundida com alteração da identidade da série.

### 5.5 Observações de mercado

Uma observação deverá referenciar uma entidade válida.

O sistema deverá distinguir:

- Observação vinculada ao instrumento.
- Observação vinculada à listagem.
- Observação vinculada a um mercado específico.
- Observação vinculada a uma série econômica.
- Observação vinculada a uma entidade cripto.

O vínculo dependerá da natureza do dado recebido.

## 6. Proveniência e evidências

A proveniência deverá ser tratada separadamente da identidade.

Cada evidência utilizada na resolução deverá permitir identificar:

- Fonte de origem.
- Namespace.
- Referência externa, quando disponível.
- Momento de coleta.
- Momento de registro.
- Conteúdo ou atributos utilizados na decisão.
- Estado de validação.
- Método de obtenção.
- Referência documental ou técnica, quando disponível.

A fonte de origem não deverá ser confundida com a entidade identificada.

Uma informação fornecida por um provedor não comprova automaticamente sua correção.

O sistema deverá distinguir:

- Informação recebida.
- Informação validada.
- Informação utilizada como evidência.
- Decisão de associação.
- Resultado da resolução.

Evidências contraditórias deverão ser preservadas para auditoria.

A hierarquia de fontes e a política de confiança deverão ser definidas em documento próprio, sem criar uma pontuação de confiança arbitrária nesta etapa.

## 7. Estados e resultados de resolução

O sistema deverá separar três dimensões.

### 7.1 Resultado da tentativa de resolução

Representa o resultado de uma operação específica.

Valores conceituais:

- `UNIQUE`: nenhuma entidade conflitante foi encontrada.
- `MATCH_CONFIRMED`: correspondência confirmada por evidências suficientes.
- `MATCH_PENDING`: evidências compatíveis, mas insuficientes.
- `CONFLICT`: evidências incompatíveis identificadas.

Esses resultados não representam, isoladamente, o ciclo de vida da entidade.

### 7.2 Estado da identidade

Representa a situação da associação entre a entidade e sua identidade reconhecida.

Estados conceituais:

- `UNRESOLVED`
- `CANDIDATE`
- `CONFIRMED`
- `CONFLICT`
- `RETIRED`

O significado e as transições deverão ser definidos em `IDENTITY_RESOLUTION.md`.

### 7.3 Estado do identificador

Representa a situação do registro do identificador externo.

Estados conceituais:

- `ACTIVE`
- `INACTIVE`
- `DISPUTED`
- `SUPERSEDED`
- `RETIRED`

A implementação deverá definir formalmente as transições permitidas.

Um identificador encerrado poderá continuar historicamente válido para consultas em datas anteriores.

### 7.4 Resolução ambígua

Quando houver evidências insuficientes:

- Não associar automaticamente.
- Preservar o registro recebido.
- Manter o resultado pendente.
- Registrar as evidências disponíveis.
- Permitir revisão posterior.

Quando houver conflito:

- Bloquear a associação automática.
- Preservar todos os registros envolvidos.
- Registrar a natureza do conflito.
- Exigir resolução explícita e auditável.

Nenhum registro poderá ser eliminado automaticamente para resolver conflito.

## 8. Prevenção de duplicidades

A deduplicação deverá considerar evidências e regras específicas de identidade.

A coincidência de nome, ticker ou valor textual não será suficiente para confirmar identidade.

A resolução deverá avaliar:

- Identificadores oficiais.
- Contexto de mercado.
- Namespace.
- Escopo.
- Temporalidade.
- Natureza do instrumento.
- Fonte.
- Compatibilidade dos atributos.
- Evidências contraditórias.

A criação de nova entidade deverá ser bloqueada quando existir correspondência confirmada ou conflito não resolvido que impeça uma decisão segura.

A aplicação deverá distinguir duplicidade real de:

- Listagens diferentes do mesmo instrumento.
- Instrumentos diferentes com nomes semelhantes.
- Códigos reutilizados em períodos distintos.
- Identificadores iguais em provedores diferentes.
- Séries econômicas com metodologias diferentes.
- Endereços iguais em redes diferentes.

## 9. Concorrência e transações

A implementação futura deverá impedir que operações simultâneas criem associações duplicadas.

As operações críticas deverão:

- Executar dentro de transações.
- Verificar restrições de unicidade no banco.
- Tratar conflitos de concorrência.
- Preservar atomicidade.
- Evitar estados parcialmente registrados.
- Garantir integridade referencial.
- Impedir sobreposição temporal indevida.

A validação feita somente na aplicação não será suficiente.

As restrições definitivas deverão existir também na persistência.

O mecanismo de concorrência deverá ser compatível com as garantias transacionais do banco escolhido.

A implementação deverá avaliar:

- Restrições únicas.
- Bloqueios apropriados.
- Níveis de isolamento.
- Restrições temporais.
- Repetição controlada de operações após conflitos transitórios.

A repetição de operações deverá ser idempotente quando aplicável.

A solução não poderá depender exclusivamente de uma consulta prévia seguida de inserção, pois duas operações simultâneas poderão observar o mesmo estado antes de gravar.

## 10. Alterações e encerramento de identificadores

Identificadores externos não deverão ser sobrescritos silenciosamente.

Quando houver alteração confirmada:

1. Preservar o registro anterior.
2. Encerrar sua validade, quando a fonte confirmar a data.
3. Registrar o novo identificador.
4. Preservar a fonte e o momento do recebimento.
5. Registrar a justificativa da alteração.
6. Verificar conflitos com registros existentes.
7. Registrar o evento de auditoria.

Quando a alteração for apenas uma correção de dado, o sistema deverá preservar a versão anterior e registrar a nova versão.

Não deverá ser criado um novo instrumento apenas porque seu ticker ou identificador externo mudou.

Da mesma forma, não deverá ser presumida continuidade de identidade sem evidências suficientes.

## 11. Exclusão e retenção

Entidades com histórico financeiro associado não deverão ser fisicamente eliminadas por operações comuns.

A política deverá privilegiar:

- Exclusão lógica.
- Encerramento de validade.
- Preservação de auditoria.
- Rastreabilidade de alterações.
- Preservação de relacionamentos históricos.

A eliminação física somente poderá ocorrer mediante política formal de retenção, requisitos legais e avaliação de dependências.

A exclusão lógica não poderá invalidar registros históricos ou comprometer a interpretação de observações financeiras anteriores.

## 12. Restrições futuras de banco de dados

A implementação de persistência deverá avaliar:

- PRIMARY KEY para UUID.
- FOREIGN KEY para relações entre entidades.
- UNIQUE para chaves naturais e compostas.
- CHECK para regras locais de integridade.
- Índices para consultas de resolução.
- Restrições temporais para impedir sobreposição de intervalos.
- Transações para operações concorrentes.
- Estratégias de histórico bitemporal.
- Integridade entre registros de identidade e proveniência.
- Mecanismos de auditoria.

As restrições deverão ser definidas por tipo de identificador.

Não deverá existir uma restrição universal baseada apenas no valor textual.

A implementação específica dependerá do banco escolhido.

Não se deverá presumir que todos os mecanismos de integridade temporal estejam disponíveis de maneira idêntica em diferentes bancos.

Quando o banco não oferecer restrições temporais nativas, deverá existir mecanismo transacional equivalente, validado por testes de concorrência.

A escolha entre PostgreSQL, DuckDB ou outra tecnologia será realizada em etapa arquitetural própria.

## 13. Auditoria

Toda alteração relevante deverá preservar:

- Entidade afetada.
- Identificador anterior.
- Identificador novo.
- Fonte da informação.
- Evidência utilizada.
- Data de validade.
- Data de registro.
- Regra aplicada.
- Resultado da validação.
- Estado anterior.
- Estado posterior.
- Justificativa.
- Responsável ou processo executor.

Os eventos de auditoria deverão ser preservados de forma que alterações posteriores não apaguem a sequência histórica.

A auditoria deverá permitir reconstruir:

- O estado de uma identidade em determinado momento.
- A informação disponível ao sistema naquele momento.
- A fonte que originou a informação.
- A regra que produziu a decisão.
- As evidências que sustentaram a associação.
- Eventuais correções posteriores.

## 14. Testes obrigatórios

A implementação deverá possuir testes para as categorias seguintes.

### 14.1 Identidade

- UUID duplicado rejeitado.
- UUID persistente após alteração de atributos.
- Várias listagens associadas ao mesmo instrumento permitidas.
- Ticker igual em mercados diferentes permitido.
- Identificadores de provedores diferentes não colidirem.
- Nome semelhante não produzir associação automática.

### 14.2 ISIN

- ISIN com formato inválido rejeitado.
- ISIN com checksum inválido rejeitado.
- ISIN válido aceito.
- ISIN duplicado em instrumentos incompatíveis rejeitado.
- Instrumento com várias listagens não produzir duplicidade de identidade.

### 14.3 Integridade referencial

- Listagem com instrumento inexistente rejeitada.
- Identificador com entidade inexistente rejeitado.
- Observação com referência inexistente rejeitada.
- Referência a entidade encerrada preservada quando necessária ao histórico.

### 14.4 Unicidade

- Ticker duplicado dentro do mesmo escopo e período rejeitado.
- Ticker igual em períodos não sobrepostos permitido.
- Código de provedor duplicado no mesmo namespace e escopo rejeitado quando incompatível.
- Mesmo código em namespaces diferentes permitido.
- Identificador de mercado contextualizado corretamente.

### 14.5 Séries macroeconômicas

- Séries com instituições diferentes não colidirem.
- Códigos iguais em contextos diferentes não produzirem associação indevida.
- Alteração metodológica preservar histórico.
- Revisão de valor não alterar identidade da série.

### 14.6 CRYPTO

- Mesmo endereço em redes diferentes não produzir identidade automática comum.
- Contrato de token distinguido de carteira.
- Ativo nativo distinguido de token.
- Endereço inválido rejeitado conforme o padrão da rede.
- Identificador de contrato contextualizado pela rede.

### 14.7 Temporalidade

- Intervalos consecutivos permitidos.
- Intervalos sobrepostos rejeitados quando a chave lógica for a mesma.
- Histórico encerrado preservado.
- Data de registro distinta da data de validade.
- Correção posterior preservando a informação anterior.
- Datas ausentes não serem inventadas.
- Intervalos indeterminados não serem tratados como comprovadamente compatíveis.

### 14.8 Resolução

- Correspondência inequívoca confirmada.
- Correspondência ambígua mantida pendente.
- Conflito bloqueado.
- Resultado da tentativa separado do estado da identidade.
- Estado do identificador independente do estado da identidade.
- Decisão registrada em auditoria.

### 14.9 Proveniência e auditoria

- Fonte de origem preservada.
- Evidências contraditórias preservadas.
- Alteração rastreável.
- Histórico reconstruível.
- Decisão associada à regra aplicada.

### 14.10 Concorrência

- Duas operações simultâneas não criarem duplicidade.
- Transação incompleta não deixar referências órfãs.
- Conflito de unicidade ser tratado corretamente.
- Repetição idempotente não produzir registros duplicados.
- Operações concorrentes não criarem sobreposição temporal indevida.

## 15. Critérios de aprovação

A política será considerada implementada quando:

- Todas as entidades possuírem identidade interna persistente.
- Todas as referências forem verificadas.
- Identificadores externos possuírem namespace e escopo apropriados.
- Unicidade for aplicada na persistência.
- ISIN possuir validação de checksum.
- Histórico temporal for preservado.
- Temporalidade bitemporal estiver implementada.
- Sobreposições indevidas forem impedidas.
- Conflitos forem registrados e auditáveis.
- Proveniência for rastreável.
- Estados de identidade e identificadores forem independentes.
- Operações concorrentes respeitarem as restrições.
- Testes demonstrarem integridade referencial e ausência de associações indevidas.
- Os quatro domínios respeitarem suas regras específicas.

## 16. Sequência de implementação

A implementação deverá seguir esta ordem:

1. Revisar os modelos de domínio.
2. Revisar `IDENTITY_RESOLUTION.md`.
3. Definir o modelo conceitual definitivo de identidade.
4. Definir proveniência e evidências.
5. Definir o modelo temporal bitemporal.
6. Avaliar e selecionar a tecnologia de persistência.
7. Definir o modelo físico de dados.
8. Implementar repositórios.
9. Criar constraints e índices.
10. Implementar controle temporal.
11. Implementar resolução de identidade.
12. Implementar registro de conflitos.
13. Implementar auditoria.
14. Executar testes de integração.
15. Validar concorrência e recuperação de falhas.

Nenhuma ingestão de dados financeiros deverá depender de entidades cuja integridade ainda não tenha sido confirmada.

## 17. Governança da política

Esta política é uma especificação arquitetural.

Sua existência não significa que todos os mecanismos descritos estejam implementados.

Alterações futuras deverão:

- Preservar a coerência com `IDENTITY_RESOLUTION.md`.
- Preservar a coerência com os modelos de domínio.
- Ser acompanhadas de testes.
- Registrar a justificativa arquitetural.
- Manter histórico de versões.
- Não introduzir regras de unicidade sem escopo documentado.

Qualquer divergência entre política, modelo de domínio e persistência deverá ser tratada como pendência de integridade.

A política somente poderá ser considerada definitiva após revisão cruzada dos documentos e aprovação do modelo conceitual.
