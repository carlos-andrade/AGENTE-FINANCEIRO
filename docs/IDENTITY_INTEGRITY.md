
# Política de Integridade e Unicidade de Identidade

**Projeto:** AGENTE FINANCEIRO  
**Versão:** 1.2  
**Estado:** Proposta arquitetural  
**Domínio:** Integridade referencial, unicidade, temporalidade, proveniência e prevenção de duplicidades.

---

## 1. Objetivo

Definir regras de integridade para as entidades de identidade financeira do AGENTE FINANCEIRO.

Esta política complementa:

- `IDENTITY_RESOLUTION.md`
- `src/agente_financeiro/core/identifiers.py`

O objetivo é impedir:

- Duplicação indevida de instrumentos.
- Associação de identificadores a entidades incorretas.
- Colisões entre códigos de diferentes provedores.
- Perda do histórico de identificadores.
- Sobreposição indevida de períodos de validade.
- Referências a entidades inexistentes.
- Resolução automática de identidades ambíguas.
- Perda de proveniência das informações.
- Confusão entre validade externa e momento de registro interno.
- Alterações silenciosas no histórico de identidade.

As regras deverão ser aplicáveis aos quatro domínios:

- B3.
- INTERNATIONAL.
- MACRO.
- CRYPTO.

Esta política define requisitos conceituais e regras de integridade. Não determina antecipadamente o banco de dados definitivo.

---

## 2. Princípios de integridade

### 2.1 Identidade interna persistente

Cada entidade deverá possuir uma chave primária UUID.

O UUID deverá:

- Ser gerado uma única vez.
- Permanecer estável durante toda a vida da entidade.
- Não depender do ticker ou de qualquer identificador externo.
- Não ser reutilizado após exclusão lógica ou encerramento.
- Ser preservado durante alterações de atributos.
- Ser independente do provedor de dados.

O UUID será a referência interna do sistema.

### 2.2 Identificadores externos

Identificadores externos não serão considerados chaves primárias internas.

Cada registro de identificador deverá preservar, conforme aplicável:

- Identificador interno do registro.
- Tipo do identificador.
- Valor original recebido.
- Valor normalizado.
- Namespace.
- Escopo.
- Tipo de entidade identificada.
- Entidade relacionada.
- Fonte de origem.
- Período de validade externa.
- Período de registro interno.
- Estado do identificador.
- Evidências de validação.

A normalização não poderá destruir o valor original recebido.

### 2.3 Integridade referencial

Toda referência entre entidades deverá apontar para uma entidade existente.

Exemplos:

- Uma listagem deverá referenciar um instrumento existente.
- Um identificador de instrumento deverá referenciar um instrumento existente.
- Um ticker deverá referenciar uma listagem existente.
- Uma observação de mercado deverá referenciar a entidade correspondente.
- Um contrato deverá preservar sua relação com o ativo ou instrumento subjacente, quando aplicável.

A aplicação não poderá considerar uma referência válida apenas porque recebeu um UUID sintaticamente correto.

A existência da entidade deverá ser confirmada na camada de persistência.

### 2.4 Ausência de identidade presumida

A coincidência de nomes, símbolos, códigos ou atributos não será suficiente, isoladamente, para confirmar identidade.

Quando não houver evidência suficiente, a associação deverá permanecer pendente ou não resolvida.

### 2.5 Preservação de evidências

Toda decisão relevante deverá preservar:

- Fonte.
- Valor recebido.
- Momento de recebimento.
- Regra aplicada.
- Evidências consideradas.
- Resultado.
- Justificativa.
- Eventuais conflitos.

Uma decisão de identidade deverá ser reproduzível sempre que os dados e as regras de entrada forem os mesmos.

---

## 3. Modelo de unicidade

A unicidade será definida de acordo com o tipo de identificador, a entidade identificada, o namespace, o escopo e a temporalidade.

Não deverá existir uma regra universal baseada somente no valor textual.

### 3.1 UUID

Regra:

- UUID globalmente único dentro da respectiva tabela de entidades.
- UUID não reutilizável.
- UUID independente dos identificadores externos.

Restrição futura:

- `PRIMARY KEY`.

### 3.2 ISIN

O ISIN identifica um instrumento financeiro.

Regras:

- Deve possuir 12 caracteres alfanuméricos.
- Deve ser validado pelo algoritmo de checksum aplicável.
- Deve ser normalizado para maiúsculas.
- Deve ser associado à entidade do tipo instrumento.
- Não poderá identificar simultaneamente instrumentos incompatíveis.
- Sua validade deverá ser verificada antes de participar da resolução.

Apenas possuir 12 caracteres não torna um valor um ISIN válido.

A existência de divergência entre fontes oficiais deverá produzir um conflito rastreável, e não uma associação automática.

Restrição futura:

- Unicidade do ISIN no escopo de identidade definido.
- Validação de formato e checksum.
- Integridade da associação com instrumento.

### 3.3 MIC

O MIC identifica um mercado, bolsa ou plataforma de negociação.

Regras:

- Deve ser tratado como identificador de mercado ou venue.
- Não deve ser confundido com identificador universal de instrumento.
- Não deve ser tratado como ticker.
- Deve preservar sua relação com a entidade de mercado correspondente.

O MIC poderá compor o contexto necessário para identificar uma listagem.

### 3.4 Ticker

O ticker deverá identificar uma listagem ou representação negociável, e não diretamente um instrumento abstrato.

Chave lógica proposta:

- Namespace, quando aplicável.
- Mercado ou venue.
- MIC ou identificador equivalente.
- Símbolo.
- Período de validade.

Regras:

- O mesmo ticker poderá existir em mercados diferentes.
- A coincidência de ticker não comprova identidade econômica.
- O ticker deverá possuir contexto de mercado.
- Mudanças de ticker deverão preservar o histórico.
- Tickers históricos não deverão ser sobrescritos.

Quando o mercado não possuir MIC, deverá ser utilizado um identificador de mercado interno ou externo devidamente documentado.

### 3.5 Identificador de provedor

Chave lógica proposta:

- Namespace do provedor.
- Tipo do identificador.
- Valor do identificador.
- Escopo do provedor.
- Entidade identificada.
- Período de validade.

Regras:

- O mesmo código textual poderá existir em provedores diferentes.
- O namespace deverá ser preservado.
- O escopo deverá ser obrigatório quando necessário para eliminar ambiguidades.
- Um código não poderá ser associado automaticamente a dois instrumentos incompatíveis dentro do mesmo escopo e período.
- A alteração de códigos deverá preservar o histórico anterior.

### 3.6 Séries macroeconômicas

A série macroeconômica deverá possuir identidade própria.

Chave lógica proposta:

- Instituição responsável.
- Código oficial da série.
- País ou região.
- Conceito econômico.
- Versão metodológica, quando aplicável.

A frequência, a unidade e a metodologia deverão ser atributos da definição da série ou de sua versão metodológica, conforme a natureza da fonte.

Regras:

- Séries com nomes semelhantes não serão automaticamente equivalentes.
- Alterações metodológicas deverão ser registradas.
- Uma mudança metodológica não deverá ser tratada automaticamente como continuidade ou como nova série.
- A decisão deverá considerar a documentação oficial da instituição responsável.

### 3.7 Identificadores blockchain

A identificação deverá considerar:

- Rede.
- Namespace.
- Tipo de entidade.
- Endereço ou identificador do contrato.
- Padrão técnico de endereço, quando aplicável.

Regras:

- Um endereço deverá ser interpretado dentro da rede correspondente.
- Endereços textualmente iguais em redes diferentes não serão automaticamente equivalentes.
- A normalização deverá respeitar as características da blockchain.
- O endereço de uma carteira não deverá ser confundido com a identidade de um ativo.
- O endereço de um contrato não deverá ser confundido com o identificador de uma carteira.

A associação de um contrato a um ativo deverá depender de evidências verificáveis.

---

## 4. Temporalidade e histórico

A identidade financeira exige preservação histórica.

O sistema deverá distinguir duas dimensões temporais.

### 4.1 Tempo de validade

Representa quando determinada informação era considerada válida no mercado ou na fonte de origem.

Campos conceituais:

- `valid_from`
- `valid_until`

### 4.2 Tempo de registro

Representa quando o AGENTE FINANCEIRO recebeu e registrou determinada informação.

Campos conceituais:

- `recorded_at`
- `superseded_at`

Essa separação permite responder:

- Qual identificador era válido em determinada data?
- Quando o sistema tomou conhecimento de uma alteração?
- Qual informação estava disponível em determinado momento?
- Uma correção foi recebida posteriormente?
- O sistema conhecia a informação antes ou depois de determinada atualização?

### 4.3 Intervalos de validade

A política deverá adotar intervalos semiabertos:

`[valid_from, valid_until)`

O início pertence ao intervalo e o fim não pertence.

Regras:

- Um valor nulo em `valid_until` representa validade sem encerramento conhecido.
- Intervalos consecutivos serão permitidos.
- Sobreposições indevidas deverão ser impedidas.
- Registros históricos encerrados deverão permanecer disponíveis.
- A ausência de data deverá ser preservada.

A verificação de sobreposição deverá considerar a chave lógica completa, incluindo namespace e escopo.

### 4.4 Intervalos de registro

O tempo de registro deverá permitir reconstruir o histórico de conhecimento do sistema.

Regras:

- `recorded_at` deverá registrar o momento de entrada da informação.
- `superseded_at` deverá registrar quando o registro deixou de representar a versão vigente do conhecimento interno.
- A correção de uma informação não deverá apagar o registro anterior.
- Uma correção recebida posteriormente deverá preservar a possibilidade de reconstruir o estado anterior.

### 4.5 UTC e precisão temporal

Os timestamps internos deverão utilizar UTC.

A representação temporal deverá preservar a precisão efetivamente fornecida pela fonte.

Não será permitido inventar precisão temporal inexistente no dado original.

### 4.6 Ausência de datas

Quando a fonte não informar uma data de início ou encerramento, o sistema deverá preservar a ausência de informação.

Não deverá inventar datas para completar registros.

A data de recebimento pelo sistema não poderá ser confundida com a data efetiva de validade no mercado.

---

## 5. Integridade entre entidades

### 5.1 Instrumento e listagem

Uma listagem deverá referenciar exatamente um instrumento canônico.

Um instrumento poderá possuir várias listagens.

Exemplo conceitual:

Instrumento A
- Listagem A1.
- Listagem A2.
- Listagem A3.

A existência de várias listagens não implica duplicação do instrumento.

### 5.2 Instrumento e identificador externo

Um instrumento poderá possuir vários identificadores externos.

Cada registro de identificador deverá apontar para uma única entidade.

A associação deverá verificar:

- Tipo de entidade.
- Namespace.
- Escopo.
- Temporalidade.
- Compatibilidade do instrumento.
- Evidências disponíveis.

### 5.3 Listagem e ticker

Um ticker deverá identificar uma listagem, e não diretamente um instrumento abstrato.

A associação deverá preservar o contexto do mercado.

### 5.4 Mercado e MIC

O MIC deverá identificar o mercado ou venue correspondente.

A listagem deverá referenciar o mercado de negociação apropriado.

A existência de um MIC válido não comprova, por si só, a identidade de um instrumento.

### 5.5 Observações de mercado

Uma observação de mercado deverá referenciar uma entidade válida.

O sistema deverá distinguir:

- Observação vinculada ao instrumento.
- Observação vinculada à listagem.
- Observação vinculada ao mercado.
- Observação vinculada a um contrato ou instrumento derivativo.

O vínculo dependerá da natureza do dado recebido.

### 5.6 Contratos derivativos

Contratos derivativos deverão preservar seus atributos específicos.

Conforme o instrumento, deverão ser considerados:

- Ativo subjacente.
- Tipo de contrato.
- Mercado.
- Vencimento.
- Multiplicador.
- Moeda.
- Características contratuais.
- Identificador oficial.

Contratos com vencimentos diferentes não deverão ser tratados como a mesma identidade.

### 5.7 Séries econômicas

Uma série econômica deverá possuir identidade própria.

Suas observações deverão referenciar a definição da série e, quando aplicável, a versão metodológica correspondente.

### 5.8 Criptoativos

O modelo deverá distinguir:

- Ativo cripto.
- Ativo nativo.
- Token.
- Contrato inteligente.
- Rede ou blockchain.
- Carteira ou conta.
- Exchange.
- Mercado de negociação.
- Par de negociação.
- Instrumento negociado.

Exemplos:

- BTC nativo.
- Token representativo de BTC em outra rede.
- BTC/USD.
- BTC/USDT.

Essas entidades não deverão ser consideradas equivalentes automaticamente.

Uma carteira não é um ativo. Um contrato não é necessariamente uma carteira. Um par de negociação não é a identidade do ativo subjacente.

---

## 6. Prevenção de duplicidades e resultados de resolução

A deduplicação deverá considerar evidências e regras de identidade.

Os resultados de uma tentativa de resolução serão:

### 6.1 UNIQUE

Nenhuma entidade conflitante foi encontrada.

A entidade poderá ser registrada, desde que todas as verificações de integridade sejam satisfeitas.

### 6.2 MATCH_CONFIRMED

Existe evidência suficiente de que o registro recebido corresponde a uma entidade existente.

O sistema poderá associar o novo identificador à entidade confirmada, respeitando as restrições de unicidade.

### 6.3 MATCH_PENDING

Existem evidências compatíveis, mas insuficientes para confirmação.

O registro deverá permanecer pendente.

Não deverá ser criado um vínculo definitivo enquanto a ambiguidade não for resolvida.

### 6.4 CONFLICT

Foram identificadas evidências incompatíveis.

A associação deverá ser bloqueada até resolução.

Não será permitido eliminar automaticamente registros para resolver conflitos.

### 6.5 Regras gerais de deduplicação

A deduplicação deverá:

- Preservar o registro original recebido.
- Preservar todas as evidências relevantes.
- Verificar a identidade da entidade.
- Considerar namespace e escopo.
- Considerar a temporalidade.
- Distinguir equivalência de similaridade.
- Registrar o resultado da tentativa.
- Permitir revisão posterior.

Não deverá existir um score arbitrário de confiança que substitua evidências documentadas.

A decisão deverá ser explicável e auditável.

---

## 7. Estados e ciclo de vida

Os estados deverão representar dimensões diferentes do processo.

Não será permitido utilizar um único campo para representar simultaneamente resultado de resolução, estado da associação, estado do identificador e ciclo de vida da entidade.

### 7.1 Resultado da tentativa de resolução

Representa o resultado de uma tentativa específica.

Valores permitidos:

- `UNIQUE`
- `MATCH_CONFIRMED`
- `MATCH_PENDING`
- `CONFLICT`

O resultado deverá ser registrado como evento ou resultado de uma tentativa.

Não representa o ciclo de vida da entidade.

### 7.2 Estado da resolução ou associação

Representa a situação atual da associação entre o identificador recebido e a entidade interna.

Valores permitidos:

- `UNRESOLVED` — ainda não existe associação confirmada.
- `CANDIDATE` — existe uma associação candidata em avaliação.
- `CONFIRMED` — associação confirmada com evidências suficientes.
- `CONFLICT` — existe conflito que impede a confirmação.

A mudança de estado deverá ser rastreável.

`RETIRED` não pertence a esta dimensão.

### 7.3 Estado do identificador

Representa a situação operacional do identificador externo.

Valores permitidos:

- `ACTIVE` — identificador vigente e utilizável.
- `INACTIVE` — identificador sem uso vigente, mas preservado.
- `DISPUTED` — identificador sob contestação.
- `SUPERSEDED` — identificador substituído por outro registro.
- `RETIRED` — identificador formalmente descontinuado.

O estado do identificador não determina, isoladamente, o estado da entidade associada.

Um identificador poderá ser `RETIRED` enquanto a entidade continuar `ACTIVE`.

### 7.4 Ciclo de vida da entidade

Representa a situação de existência operacional da entidade canônica.

Valores permitidos:

- `ACTIVE` — entidade ativa no modelo de identidade.
- `RETIRED` — entidade encerrada ou descontinuada.

O encerramento da entidade não deverá implicar exclusão de seu histórico.

Uma entidade `RETIRED` deverá continuar disponível para consultas históricas e auditoria.

### 7.5 Regras de transição

As transições deverão:

- Ser explicitamente definidas.
- Preservar estado anterior e posterior.
- Registrar o momento da alteração.
- Registrar a origem da decisão.
- Preservar justificativa e evidências.
- Impedir transições incompatíveis.

A implementação deverá validar transições permitidas antes de persistir alterações.

---

## 8. Proveniência e evidências

Toda informação utilizada para estabelecer ou alterar identidade deverá possuir proveniência.

### 8.1 Dados de proveniência

Sempre que aplicável, registrar:

- Fonte.
- Instituição ou provedor.
- Namespace.
- Referência original.
- Data e hora da coleta.
- Data e hora de recebimento.
- Identificador da execução de coleta.
- Versão do esquema de origem.
- Conteúdo original ou referência imutável ao conteúdo.
- Hash de integridade, quando aplicável.

### 8.2 Evidências de identidade

Poderão ser utilizadas:

- ISIN validado.
- Código oficial.
- Identificador de contrato.
- MIC e ticker contextualizados.
- Código de provedor.
- Características contratuais.
- Emissor.
- Classe do instrumento.
- Rede e contrato blockchain.
- Documentação institucional.

A evidência deverá ser compatível com o tipo de entidade que se pretende identificar.

### 8.3 Conflitos entre fontes

Quando duas fontes apresentarem informações incompatíveis:

1. Preservar os registros recebidos.
2. Registrar as fontes envolvidas.
3. Identificar os campos divergentes.
4. Avaliar a natureza e autoridade das fontes.
5. Bloquear associação automática quando a divergência afetar a identidade.
6. Registrar a decisão final e sua justificativa.

Uma fonte oficial terá prioridade contextual, mas divergências entre fontes oficiais não deverão ser resolvidas por presunção.

### 8.4 Integridade da evidência

A evidência utilizada deverá ser recuperável ou verificável.

Quando o conteúdo original não puder ser armazenado, deverá ser preservada uma referência adequada à fonte e ao registro recebido.

---

## 9. Concorrência e transações

A implementação futura deverá impedir que duas operações simultâneas criem a mesma associação lógica.

As operações críticas deverão:

- Executar dentro de transações.
- Verificar restrições de unicidade na persistência.
- Tratar conflitos de concorrência.
- Preservar atomicidade.
- Evitar estados parcialmente registrados.
- Registrar falhas relevantes.
- Garantir integridade referencial.

A validação feita somente na aplicação não será suficiente.

As restrições definitivas deverão existir também na persistência.

### 9.1 Idempotência

Operações de ingestão e resolução deverão avaliar mecanismos de idempotência.

A repetição de uma mesma entrada não deverá produzir duplicações indevidas.

A chave de idempotência deverá considerar o contexto da origem e a natureza do evento recebido.

### 9.2 Recuperação de falhas

Uma falha durante a criação de entidades relacionadas não poderá deixar referências órfãs.

A recuperação deverá preservar a consistência dos registros e permitir auditoria da operação interrompida.

---

## 10. Alterações, substituições e encerramento

Identificadores externos não deverão ser sobrescritos silenciosamente.

Quando houver alteração:

1. Preservar o registro anterior.
2. Encerrar sua validade, quando a fonte confirmar a data.
3. Registrar o novo identificador.
4. Preservar a fonte e o momento do recebimento.
5. Registrar a justificativa da alteração.
6. Verificar conflitos com registros existentes.
7. Atualizar o estado do identificador quando aplicável.
8. Registrar o evento de auditoria.

Quando a alteração for apenas uma correção de dado, o sistema deverá registrar a correção sem apagar o histórico anterior.

### 10.1 Encerramento de identificador

O encerramento de um identificador não implica encerramento da entidade.

A entidade poderá continuar ativa com outro identificador.

### 10.2 Encerramento de entidade

O encerramento de uma entidade deverá preservar:

- UUID.
- Identificadores anteriores.
- Listagens históricas.
- Observações vinculadas.
- Eventos de auditoria.
- Evidências de resolução.
- Relações históricas.

### 10.3 Reativação

A eventual reativação de entidade ou identificador deverá ser uma operação explícita e auditável.

Não deverá apagar o histórico de encerramento anterior.

---

## 11. Exclusão e retenção

Entidades com histórico financeiro associado não deverão ser fisicamente eliminadas por operações comuns.

A política deverá privilegiar:

- Exclusão lógica.
- Encerramento de validade.
- Preservação de auditoria.
- Rastreabilidade de alterações.
- Retenção histórica.
- Integridade referencial.

A eliminação física somente poderá ocorrer mediante política formal de retenção, requisitos legais e avaliação de dependências.

A implementação deverá considerar obrigações legais, contratuais e de licenciamento aplicáveis aos dados utilizados.

---

## 12. Restrições futuras de banco de dados

A implementação de persistência deverá avaliar:

- `PRIMARY KEY` para UUID.
- `FOREIGN KEY` para relações entre entidades.
- `UNIQUE` para chaves naturais e compostas.
- `CHECK` para regras locais de integridade.
- Índices para consultas de resolução.
- Restrições temporais para impedir sobreposição de intervalos.
- Transações para operações concorrentes.
- Mecanismos de idempotência.
- Estratégias de retenção histórica.
- Auditoria de alterações.

A implementação específica dependerá do banco escolhido.

Não se deverá presumir que todos os mecanismos de integridade temporal estejam disponíveis de maneira idêntica em diferentes bancos.

### 12.1 Unicidade contextual

As restrições de unicidade deverão considerar a chave lógica completa.

Exemplos:

- ISIN e instrumento.
- Namespace e código de provedor.
- Mercado e ticker.
- Rede e endereço blockchain.
- Instituição e código de série econômica.

Não aplicar unicidade global somente sobre o valor textual quando o contexto fizer parte da identidade.

### 12.2 Integridade temporal

A persistência deverá avaliar mecanismos capazes de impedir intervalos incompatíveis para a mesma chave lógica.

A estratégia deverá preservar a distinção entre validade externa e tempo de registro interno.

---

## 13. Auditoria

Toda alteração relevante deverá preservar:

- Entidade afetada.
- Identificador anterior.
- Identificador novo.
- Fonte da informação.
- Data de validade.
- Data de registro.
- Regra aplicada.
- Resultado da validação.
- Evidências utilizadas.
- Estado anterior.
- Estado posterior.
- Justificativa.
- Responsável ou processo executor.
- Identificador da execução, quando aplicável.

A auditoria deverá permitir reconstruir a sequência das decisões.

Os eventos de auditoria não deverão ser alterados silenciosamente.

Decisões automatizadas deverão ser reproduzíveis sempre que os dados e as regras de entrada forem os mesmos.

---

## 14. Testes obrigatórios

A implementação deverá possuir testes unitários, de integração e de persistência.

### 14.1 Identidade

- UUID duplicado rejeitado.
- UUID persistente após alteração de atributos.
- Ticker igual em mercados diferentes permitido.
- Identificadores de provedores diferentes não colidirem.
- Instrumentos com vencimentos diferentes permanecerem distintos.
- Instrumento com várias listagens ser permitido.

### 14.2 Integridade referencial

- Listagem com instrumento inexistente rejeitada.
- Identificador com entidade inexistente rejeitado.
- Observação com referência inexistente rejeitada.
- Contrato com referência inválida ao subjacente rejeitado, quando exigida.
- Relação com mercado inexistente rejeitada.

### 14.3 Unicidade

- ISIN inválido rejeitado.
- ISIN com checksum inválido rejeitado.
- ISIN duplicado em instrumentos incompatíveis rejeitado.
- Ticker duplicado dentro do mesmo escopo e período rejeitado.
- Código de provedor duplicado no mesmo namespace e escopo rejeitado.
- Mesmo código em namespaces diferentes permitido.
- Endereços de redes diferentes não colidirem indevidamente.
- Séries macroeconômicas com identidades distintas permanecerem separadas.

### 14.4 Temporalidade

- Intervalos consecutivos permitidos.
- Intervalos sobrepostos rejeitados quando incompatíveis.
- Histórico encerrado preservado.
- Data de registro distinta da data de validade.
- Correção posterior preservada.
- Ausência de datas não preenchida artificialmente.
- Timestamps normalizados para UTC.

### 14.5 Deduplicação e resolução

- Correspondência inequívoca confirmada.
- Correspondência ambígua mantida pendente.
- Conflito bloqueado.
- Identificador novo associado a entidade existente somente com evidência suficiente.
- Decisão registrada em auditoria.
- Repetição idempotente não produzir duplicação.

### 14.6 Estados

- Resultado da tentativa separado do estado da associação.
- Estado do identificador separado do ciclo de vida da entidade.
- `RETIRED` não aceito como estado de resolução.
- Identificador `RETIRED` com entidade `ACTIVE` permitido.
- Entidade `RETIRED` com histórico preservado.
- Transições incompatíveis rejeitadas.

### 14.7 Proveniência

- Fonte obrigatória quando exigida pela regra.
- Evidência vinculada à tentativa de resolução.
- Conflito entre fontes preservado.
- Justificativa da decisão registrada.
- Conteúdo original recuperável ou verificável.

### 14.8 Concorrência

- Duas operações simultâneas não criarem duplicidade.
- Transação incompleta não deixar referências órfãs.
- Conflito de unicidade tratado corretamente.
- Repetição de operação não corromper o histórico.

---

## 15. Critérios de aprovação

A política será considerada implementável quando:

- Todas as entidades possuírem identidade interna persistente.
- Todas as referências forem verificadas.
- Identificadores externos possuírem escopo adequado.
- Unicidade for aplicada na persistência.
- ISIN possuir validação de checksum.
- MIC for tratado como identificador de mercado.
- Ticker estiver contextualizado por mercado.
- Instrumento e listagem forem entidades distintas.
- Histórico temporal for preservado.
- Tempo de validade e tempo de registro forem independentes.
- Sobreposições indevidas forem impedidas.
- Conflitos forem registrados e auditáveis.
- Estados e ciclo de vida estiverem separados.
- Evidências e proveniência forem rastreáveis.
- Operações concorrentes respeitarem as restrições.
- Os testes demonstrarem integridade referencial e ausência de associações indevidas.

---

## 16. Sequência de implementação

A implementação deverá seguir esta ordem:

1. Revisar os modelos de domínio.
2. Harmonizar a política de identidade e resolução.
3. Definir o modelo de persistência.
4. Definir as entidades e relações.
5. Implementar repositórios.
6. Criar constraints e índices.
7. Implementar controle temporal.
8. Implementar resolução de identidade.
9. Implementar registro de conflitos.
10. Implementar proveniência e evidências.
11. Implementar auditoria.
12. Criar testes unitários e de integração.
13. Executar testes de concorrência.
14. Validar recuperação de falhas.
15. Realizar revisão de integridade antes da ingestão financeira.

Nenhuma ingestão de dados financeiros deverá depender de entidades cuja integridade ainda não tenha sido confirmada.

---

## 17. Governança da política

Esta política deverá ser tratada como documento arquitetural controlado.

Alterações futuras deverão:

- Incrementar a versão.
- Registrar a justificativa.
- Identificar as seções alteradas.
- Avaliar impactos nos modelos Python.
- Avaliar impactos na persistência.
- Avaliar impactos nos testes.
- Preservar compatibilidade com `IDENTITY_RESOLUTION.md`.

Nenhuma alteração de identidade deverá ser introduzida exclusivamente por conveniência de implementação quando contrariar os princípios desta política.

A decisão arquitetural deverá preceder a implementação técnica.
