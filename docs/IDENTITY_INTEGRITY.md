
# Política de Integridade e Unicidade de Identidade

**Projeto:** AGENTE FINANCEIRO  
**Versão:** 1.0  
**Estado:** Proposta arquitetural  
**Domínio:** Integridade referencial, unicidade, temporalidade e prevenção de duplicidades.

---

## 1. Objetivo

Definir regras de integridade para as entidades de identidade financeira
do AGENTE FINANCEIRO.

Esta política complementa:

- `IDENTITY_RESOLUTION.md`
- `core/identifiers.py`

O objetivo é impedir:

- Duplicação de instrumentos.
- Associação de identificadores a entidades incorretas.
- Colisões entre códigos de diferentes provedores.
- Perda de histórico de identificadores.
- Sobreposição indevida de períodos de validade.
- Referências a entidades inexistentes.
- Resolução automática de identidades ambíguas.

As regras deverão ser aplicáveis aos quatro domínios:

- B3.
- INTERNATIONAL.
- MACRO.
- CRYPTO.

## 2. Princípios de integridade

### 2.1 Identidade interna

Cada entidade deverá possuir uma chave primária UUID.

O UUID deverá:

- Ser gerado uma única vez.
- Permanecer estável durante toda a vida da entidade.
- Não depender do ticker ou de qualquer identificador externo.
- Não ser reutilizado após exclusão lógica ou encerramento.
- Ser preservado durante alterações de atributos.

### 2.2 Identificadores externos

Identificadores externos não serão considerados chaves primárias internas.

Cada registro deverá possuir:

- Identificador interno.
- Tipo do identificador.
- Valor original.
- Namespace.
- Escopo.
- Entidade relacionada.
- Período de validade.
- Fonte de origem.
- Estado de validação.

### 2.3 Integridade referencial

Toda referência entre entidades deverá apontar para uma entidade existente.

Exemplos:

- Uma listagem deverá referenciar um instrumento existente.
- Um alias de instrumento deverá referenciar um instrumento existente.
- Um ticker deverá referenciar uma listagem existente.
- Uma observação de mercado deverá referenciar a entidade correspondente.

A aplicação não poderá considerar uma referência válida apenas
porque recebeu um UUID sintaticamente correto.

A existência da entidade deverá ser confirmada na camada de persistência.

## 3. Modelo de unicidade

A unicidade será definida de acordo com o tipo de identificador.

Não deverá existir uma regra universal baseada somente no valor textual.

### 3.1 UUID

Regra:

- UUID globalmente único dentro da respectiva tabela de entidades.

Restrição futura:

- PRIMARY KEY.

### 3.2 ISIN

Regra:

- O ISIN deverá ser validado antes de participar da resolução.
- A identidade deverá ser única dentro do escopo de aplicação definido.
- O mesmo ISIN não poderá identificar simultaneamente instrumentos
  incompatíveis.

O sistema deverá considerar a natureza do instrumento e a fonte
responsável pela confirmação.

Não será permitido presumir que qualquer código com 12 caracteres
é um ISIN válido.

A validação deverá incluir o algoritmo de checksum aplicável.

### 3.3 Ticker

O ticker deverá ser contextualizado.

Chave lógica proposta:

- Namespace.
- MIC ou identificador equivalente do mercado.
- Símbolo.
- Período de validade.

O mesmo ticker poderá existir em mercados diferentes.

A coincidência de ticker não comprova identidade econômica.

Quando o mercado não possuir MIC, deverá ser utilizado um identificador
de mercado interno ou externo devidamente documentado.

### 3.4 Identificador de provedor

Chave lógica proposta:

- Namespace do provedor.
- Tipo de identificador.
- Valor do identificador.
- Escopo do provedor.
- Período de validade.

O mesmo código textual poderá existir em provedores diferentes.

Um código não poderá ser associado automaticamente a dois instrumentos
incompatíveis dentro do mesmo escopo e período.

### 3.5 Séries macroeconômicas

Chave lógica proposta:

- Instituição responsável.
- Código oficial da série.
- País ou região.
- Versão metodológica, quando aplicável.

A frequência e a unidade deverão ser atributos da definição da série
ou de sua versão metodológica, conforme a natureza da fonte.

Não será permitido tratar séries com metodologias diferentes
como equivalentes apenas porque possuem nomes semelhantes.

### 3.6 Endereços blockchain

Chave lógica proposta:

- Rede.
- Namespace.
- Tipo de entidade.
- Endereço ou identificador do contrato.

O endereço deverá ser interpretado dentro da rede correspondente.

Não será permitido considerar endereços de redes diferentes
como a mesma entidade apenas porque possuem a mesma representação textual.

Regras de normalização deverão respeitar as características
da blockchain e do padrão de endereço.

## 4. Temporalidade

A identidade financeira exige preservação histórica.

O sistema deverá distinguir duas dimensões temporais.

### 4.1 Tempo de validade

Representa quando o identificador era considerado válido
no mercado ou na fonte de origem.

Campos conceituais:

- valid_from.
- valid_until.

### 4.2 Tempo de registro

Representa quando o AGENTE FINANCEIRO recebeu e registrou
a informação.

Campos conceituais:

- recorded_at.
- superseded_at.

A separação permite responder:

- Qual identificador era válido em determinada data?
- Quando o sistema tomou conhecimento da alteração?
- Qual informação estava disponível em determinado momento?
- Uma correção foi recebida posteriormente?

### 4.3 Intervalos de validade

A política deverá adotar intervalos semiabertos:

[valid_from, valid_until)

O início pertence ao intervalo e o fim não pertence.

Um valor nulo em valid_until representa validade sem encerramento conhecido.

Quando dois registros utilizarem a mesma chave lógica,
seus intervalos de validade não poderão se sobrepor.

Registros históricos encerrados deverão permanecer disponíveis
para auditoria.

### 4.4 Ausência de datas

Quando a fonte não informar uma data de início ou encerramento,
o sistema deverá preservar a ausência de informação.

Não deverá inventar datas para completar registros.

A data de recebimento pelo sistema não poderá ser confundida
com a data efetiva de validade no mercado.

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

### 5.2 Instrumento e alias

Um instrumento poderá possuir vários identificadores externos.

Cada identificador deverá apontar para uma única entidade
dentro de seu registro.

Não será permitido utilizar um alias para associar instrumentos
sem verificar namespace, escopo e temporalidade.

### 5.3 Listagem e ticker

Um ticker deverá identificar uma listagem, e não diretamente
um instrumento abstrato.

A associação deverá preservar o contexto do mercado.

### 5.4 Observações

Uma observação de mercado deverá referenciar uma entidade válida.

O sistema deverá distinguir:

- Observação vinculada ao instrumento.
- Observação vinculada à listagem.
- Observação vinculada a um mercado específico.

O vínculo dependerá da natureza do dado recebido.

## 6. Prevenção de duplicidades

A deduplicação deverá considerar evidências e regras de identidade.

Serão reconhecidos quatro resultados:

### 6.1 UNIQUE

Nenhuma entidade conflitante foi encontrada.

A entidade poderá ser registrada.

### 6.2 MATCH_CONFIRMED

Existe evidência suficiente de que o registro recebido
corresponde a uma entidade existente.

O sistema poderá associar o novo identificador à entidade confirmada,
respeitando as restrições de unicidade.

### 6.3 MATCH_PENDING

Existem evidências compatíveis, mas insuficientes para confirmação.

O registro deverá permanecer pendente.

### 6.4 CONFLICT

Foram identificadas evidências incompatíveis.

A associação deverá ser bloqueada até resolução.

Não será permitido eliminar automaticamente registros
para resolver conflitos.

## 7. Concorrência e transações

A implementação futura deverá impedir que duas operações simultâneas
criem a mesma associação lógica.

As operações críticas deverão:

- Executar dentro de transações.
- Verificar as restrições de unicidade no banco.
- Tratar conflitos de concorrência.
- Preservar a atomicidade.
- Evitar estados parcialmente registrados.

A validação feita somente na aplicação não será suficiente.

As restrições definitivas deverão existir também na persistência.

## 8. Alterações e encerramento de identificadores

Identificadores externos não deverão ser sobrescritos silenciosamente.

Quando houver alteração:

1. Preservar o registro anterior.
2. Encerrar sua validade, quando a fonte confirmar a data.
3. Registrar o novo identificador.
4. Preservar a fonte e o momento do recebimento.
5. Registrar a justificativa da alteração.
6. Verificar conflitos com registros existentes.

Quando a alteração for apenas uma correção de dado,
o sistema deverá registrar a correção sem apagar o histórico anterior.

## 9. Exclusão e retenção

Entidades com histórico financeiro associado não deverão ser
fisicamente eliminadas por operações comuns.

A política deverá privilegiar:

- Exclusão lógica.
- Encerramento de validade.
- Preservação de auditoria.
- Rastreabilidade de alterações.

A eliminação física somente poderá ocorrer mediante política formal
de retenção, requisitos legais e avaliação de dependências.

## 10. Restrições futuras de banco de dados

A implementação de persistência deverá avaliar:

- PRIMARY KEY para UUID.
- FOREIGN KEY para relações entre entidades.
- UNIQUE para chaves naturais e compostas.
- CHECK para regras locais de integridade.
- Índices para consultas de resolução.
- Restrições temporais para impedir sobreposição de intervalos.
- Transações para operações concorrentes.

A implementação específica dependerá do banco escolhido.

Não se deverá presumir que todos os mecanismos de integridade
temporal estejam disponíveis de maneira idêntica em diferentes bancos.

## 11. Auditoria

Toda alteração relevante deverá preservar:

- Entidade afetada.
- Identificador anterior.
- Identificador novo.
- Fonte da informação.
- Data de validade.
- Data de registro.
- Regra aplicada.
- Resultado da validação.
- Justificativa.
- Responsável ou processo executor.

A auditoria deverá permitir reconstruir a sequência das decisões.

## 12. Testes obrigatórios

A implementação deverá possuir testes para:

### Identidade

- UUID duplicado rejeitado.
- UUID persistente após alteração de atributos.
- Ticker igual em mercados diferentes permitido.
- Identificadores de provedores diferentes não colidirem.

### Integridade referencial

- Listagem com instrumento inexistente rejeitada.
- Alias com entidade inexistente rejeitado.
- Observação com referência inexistente rejeitada.

### Unicidade

- ISIN duplicado em instrumentos incompatíveis rejeitado.
- Ticker duplicado dentro do mesmo escopo e período rejeitado.
- Código de provedor duplicado no mesmo namespace e escopo rejeitado.
- Mesmo código em namespaces diferentes permitido.

### Temporalidade

- Intervalos consecutivos permitidos.
- Intervalos sobrepostos rejeitados.
- Histórico encerrado preservado.
- Data de registro distinta da data de validade.

### Conflitos

- Correspondência inequívoca confirmada.
- Correspondência ambígua mantida pendente.
- Conflito bloqueado.
- Decisão registrada em auditoria.

### Concorrência

- Duas operações simultâneas não criarem duplicidade.
- Transação incompleta não deixar referências órfãs.

## 13. Critérios de aprovação

A política será considerada implementada quando:

- Todas as entidades possuírem identidade interna persistente.
- Todas as referências forem verificadas.
- Identificadores externos possuírem escopo.
- Unicidade for aplicada na persistência.
- Histórico temporal for preservado.
- Sobreposições indevidas forem impedidas.
- Conflitos forem registrados e auditáveis.
- Operações concorrentes respeitarem as restrições.
- Os testes demonstrarem integridade referencial e ausência
  de associações indevidas.

## 14. Sequência de implementação

A implementação deverá seguir esta ordem:

1. Revisar os modelos de domínio.
2. Definir o modelo de persistência.
3. Implementar repositórios.
4. Criar constraints e índices.
5. Implementar controle temporal.
6. Implementar resolução de identidade.
7. Implementar registro de conflitos.
8. Implementar auditoria.
9. Executar testes de integração.
10. Validar concorrência e recuperação de falhas.

Nenhuma ingestão de dados financeiros deverá depender
de entidades cuja integridade ainda não tenha sido confirmada.
