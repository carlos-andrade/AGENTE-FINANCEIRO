
# Política de Identidade e Resolução de Instrumentos

**Projeto:** AGENTE FINANCEIRO  
**Versão:** 1.1  
**Estado:** Proposta arquitetural  
**Domínio:** Identificação, resolução, deduplicação e rastreabilidade de entidades financeiras.

---

## 1. Objetivo

Estabelecer uma política única para identificar entidades financeiras, resolver identificadores provenientes de diferentes fontes e impedir duplicidades na base canônica do AGENTE FINANCEIRO.

A política deverá atender aos seguintes domínios:

- B3 — mercado brasileiro.
- INTERNATIONAL — mercados internacionais.
- MACRO — indicadores e séries macroeconômicas.
- CRYPTO — criptoativos e mercados de negociação.

A identidade interna não poderá depender exclusivamente de símbolos, tickers, nomes comerciais ou códigos específicos de provedores.

Esta política deverá ser interpretada em conjunto com:

- `IDENTITY_INTEGRITY.md`
- `src/agente_financeiro/core/identifiers.py`
- As políticas gerais de proveniência, qualidade e auditoria de dados.

A resolução de identidade deverá ser determinística, explicável e auditável.

---

## 2. Princípios fundamentais

### 2.1 Identidade interna persistente

Toda entidade canônica deverá possuir um UUID interno.

O UUID será a referência persistente da entidade no sistema.

Ele:

- Não deverá ser calculado a partir do ticker.
- Não deverá depender do nome comercial.
- Não deverá depender da bolsa ou do provedor.
- Não deverá ser alterado quando os atributos da entidade mudarem.
- Não deverá ser reutilizado após encerramento ou exclusão lógica.

O UUID deverá permanecer estável durante todo o ciclo de vida da entidade.

### 2.2 Identificadores externos

Uma entidade poderá possuir vários identificadores externos.

Exemplos:

- ISIN.
- Símbolo de negociação.
- Código oficial de instituição.
- Código de provedor de dados.
- Identificador de contrato.
- Identificador de ativo em uma exchange.
- Endereço ou identificador de contrato blockchain.

Cada identificador deverá possuir contexto suficiente para evitar associações incorretas.

O registro deverá preservar, conforme aplicável:

- Tipo do identificador.
- Valor original.
- Valor normalizado.
- Namespace.
- Escopo.
- Tipo de entidade identificada.
- Entidade relacionada.
- Fonte emissora.
- Período de validade.
- Período de registro.
- Estado do identificador.
- Evidências de validação.

### 2.3 Ausência de identidade presumida

O sistema não poderá presumir que duas entidades são iguais apenas porque possuem:

- O mesmo ticker.
- O mesmo nome.
- O mesmo símbolo.
- O mesmo código textual.
- Características comerciais semelhantes.

Quando não houver evidência suficiente, a identidade deverá permanecer não resolvida ou pendente.

### 2.4 Rastreabilidade

Toda tentativa de resolução deverá preservar:

- Identificador recebido.
- Valor original.
- Fonte de origem.
- Namespace.
- Escopo.
- Data e hora da observação.
- Data e hora do recebimento.
- Regra de resolução aplicada.
- Evidências consideradas.
- Entidade eventualmente associada.
- Resultado da tentativa.
- Estado anterior e posterior da associação.
- Eventuais conflitos encontrados.
- Justificativa da decisão.

### 2.5 Separação entre identidade e observação

Uma observação de mercado não deverá ser utilizada como identidade.

Preço, volume, cotação, negócio, posição em livro de ofertas e outras informações de mercado pertencem à camada de observações.

A identidade deverá existir independentemente da existência de observações de mercado.

---

## 3. Separação das entidades

O modelo deverá distinguir as entidades conceituais utilizadas na identificação financeira.

### 3.1 Instrumento canônico

Representa um instrumento financeiro identificado pelo sistema.

Exemplos:

- Uma classe específica de ações.
- Um título de dívida.
- Um contrato futuro com vencimento determinado.
- Uma opção.
- Um ETF.
- Um instrumento de renda fixa.
- Um instrumento de negociação de criptoativos.

Cada instrumento deverá possuir UUID próprio.

A identidade do instrumento não deverá depender exclusivamente de sua representação comercial.

### 3.2 Listagem ou representação negociável

Representa a negociação de um instrumento em determinado mercado, bolsa ou plataforma.

Deverá permitir registrar:

- UUID da listagem.
- Instrumento relacionado.
- Mercado ou venue.
- MIC, quando aplicável.
- Símbolo utilizado naquele mercado.
- Moeda de negociação.
- Estado da listagem.
- Período de validade.

Uma listagem deverá referenciar exatamente um instrumento canônico.

Um instrumento poderá possuir várias listagens, desde que exista evidência suficiente de equivalência entre as representações negociáveis.

A existência de duas listagens não comprova, isoladamente, que dois instrumentos são economicamente idênticos.

### 3.3 Mercado ou venue

Representa a bolsa, mercado ou plataforma onde determinado instrumento ou listagem é negociado.

Deverá possuir identidade própria quando necessário ao modelo.

O MIC poderá ser utilizado para identificar o mercado ou venue correspondente.

O MIC não deverá ser confundido com:

- UUID de instrumento.
- ISIN.
- Ticker.
- Código de provedor.
- Identificador universal de ativo.

O mercado deverá ser resolvido antes de utilizar seu identificador como parte do contexto de uma listagem.

### 3.4 Alias ou identificador externo

Representa um código utilizado por uma instituição, bolsa, provedor ou sistema externo para referenciar uma entidade.

Um alias deverá conter, no mínimo:

- Tipo do identificador.
- Valor original.
- Fonte emissora.
- Namespace.
- Escopo.
- Tipo da entidade identificada.
- Entidade relacionada.
- Início da validade, quando conhecido.
- Fim da validade, quando conhecido.
- Estado do identificador.
- Evidências de validação.

Um alias não deverá ser associado a uma entidade sem verificar sua compatibilidade contextual.

### 3.5 Observação de mercado

Representa um dado recebido sobre determinado instrumento, listagem ou mercado em determinado instante.

Exemplos:

- Cotação.
- Preço.
- Volume.
- Negócio.
- Livro de ofertas.
- Open interest.
- Funding rate.

Uma observação não deverá ser utilizada como identidade.

O vínculo da observação deverá respeitar a natureza do dado recebido.

### 3.6 Série econômica

Representa uma série estatística ou macroeconômica publicada por uma instituição responsável.

Deverá possuir identidade própria, independente de instrumentos financeiros negociáveis.

A série deverá preservar sua instituição, código, conceito econômico e contexto metodológico.

### 3.7 Entidades do domínio CRYPTO

O domínio CRYPTO deverá distinguir:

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

Uma carteira não deverá ser tratada como ativo.

Um endereço de contrato não deverá ser tratado automaticamente como identidade do ativo.

Um par de negociação não deverá ser confundido com o ativo subjacente.

---

## 4. Regras de resolução

A resolução deverá obedecer a uma ordem lógica de avaliação de evidências.

A ordem não deverá ser interpretada como autorização para ignorar contradições entre fontes.

### Regra 1 — Identificador oficial inequívoco

Quando houver identificador oficial válido, contextualizado e compatível com o tipo de entidade, o sistema poderá utilizá-lo como evidência prioritária.

Exemplos:

- ISIN validado.
- Identificador oficial de contrato.
- Código institucional com escopo conhecido.
- Código oficial de série econômica.

A unicidade deverá ser verificada dentro do escopo aplicável.

Um identificador oficial deverá ser validado antes de participar da resolução.

A coincidência de identificadores não deverá eliminar a necessidade de verificar contradições relevantes.

### Regra 2 — Identificador de mercado contextualizado

Símbolos deverão ser interpretados em conjunto com:

- Mercado.
- Bolsa ou plataforma.
- MIC, quando aplicável.
- Moeda de negociação, quando relevante.
- Tipo de instrumento.
- Período de validade.

Um símbolo isolado nunca será considerado universalmente único.

O MIC identifica o mercado ou venue e deverá ser utilizado como contexto da listagem, não como identidade universal do instrumento.

### Regra 3 — Identificador de provedor

Códigos de provedores deverão ser resolvidos dentro do espaço de nomes daquele provedor.

A resolução deverá considerar:

- Namespace.
- Tipo do identificador.
- Valor.
- Escopo.
- Entidade identificada.
- Período de validade.

O mesmo código textual poderá existir em provedores diferentes.

Um código de provedor não deverá ser tratado como identificador oficial universal.

### Regra 4 — Evidências complementares

Quando necessário, poderão ser utilizadas evidências adicionais:

- Classe do ativo.
- Tipo do instrumento.
- Emissor.
- Moeda.
- Vencimento.
- Data de emissão.
- Características contratuais.
- Mercado de negociação.
- Identificação do subjacente.
- Rede blockchain.
- Endereço de contrato.
- Metodologia de série econômica.

Essas evidências deverão ser compatíveis com a entidade que se pretende identificar.

Evidências complementares não deverão substituir identificadores oficiais quando estes forem exigidos.

### Regra 5 — Verificação de temporalidade

A resolução deverá considerar a validade do identificador na data relevante.

Um identificador que foi válido no passado não deverá ser considerado automaticamente válido no presente.

A consulta deverá distinguir:

- Data de validade externa.
- Data de registro interno.
- Data da observação recebida.
- Data da decisão de resolução.

### Regra 6 — Não resolução

Se houver ambiguidade, inconsistência ou ausência de evidências suficientes, o sistema deverá manter o registro como não resolvido ou pendente.

É proibido associar automaticamente um registro apenas porque o símbolo, nome ou código textual coincide.

### Regra 7 — Conflito entre evidências

Quando houver evidências contraditórias, o sistema deverá bloquear a associação automática.

Uma fonte oficial terá prioridade contextual, mas divergências entre fontes oficiais não deverão ser resolvidas por presunção.

O conflito deverá ser preservado e encaminhado para avaliação.

---

## 5. Política de deduplicação

A deduplicação deverá operar sobre evidências de identidade, não sobre similaridade textual isolada.

O sistema deverá reconhecer quatro resultados de tentativa de resolução.

### 5.1 UNIQUE

Nenhuma entidade conflitante foi encontrada dentro do escopo avaliado.

A entidade poderá ser registrada, desde que todas as verificações de integridade sejam satisfeitas.

### 5.2 MATCH_CONFIRMED

Existe evidência suficiente de que o registro recebido corresponde a uma entidade canônica existente.

O sistema poderá associar o novo identificador à entidade confirmada, respeitando as restrições de unicidade e temporalidade.

### 5.3 MATCH_PENDING

Existem evidências compatíveis, mas insuficientes para confirmação.

O caso deverá permanecer pendente de validação.

Não deverá ser criado um vínculo definitivo enquanto a ambiguidade não for resolvida.

### 5.4 CONFLICT

Existem identificadores incompatíveis ou evidências contraditórias.

A resolução automática deverá ser bloqueada.

Nenhum registro poderá ser descartado apenas por parecer duplicado.

### 5.5 Regras gerais de deduplicação

A deduplicação deverá:

- Preservar o registro original recebido.
- Preservar as evidências utilizadas.
- Verificar a identidade da entidade.
- Considerar namespace e escopo.
- Considerar a temporalidade.
- Distinguir equivalência de similaridade.
- Registrar o resultado da tentativa.
- Permitir revisão posterior.
- Preservar a justificativa da decisão.

Não deverá existir score arbitrário de confiança que substitua evidências documentadas.

A decisão deverá ser explicável e auditável.

---

## 6. Tratamento de conflitos

Os conflitos deverão ser registrados e auditáveis.

Exemplos:

- Mesmo ISIN associado a instrumentos incompatíveis.
- Mesmo símbolo utilizado por emissores diferentes.
- Mesmo código de provedor associado a dois instrumentos.
- Vencimento divergente para um contrato futuro.
- Moeda de negociação incompatível com a listagem existente.
- Mesmo endereço textual em redes diferentes.
- Código de série associado a conceitos econômicos incompatíveis.
- Divergência entre fontes oficiais.

O sistema deverá:

1. Preservar os dados originais.
2. Registrar as fontes envolvidas.
3. Identificar os campos divergentes.
4. Registrar o conflito.
5. Impedir associação automática insegura.
6. Encaminhar o caso para resolução.
7. Registrar a decisão e sua justificativa.
8. Preservar o histórico da decisão.

A resolução de um conflito não deverá apagar as evidências que deram origem ao problema.

---

## 7. Histórico e temporalidade

Identificadores externos poderão mudar ao longo do tempo.

O sistema deverá preservar duas dimensões temporais independentes.

### 7.1 Tempo de validade

Representa quando determinado identificador era considerado válido no mercado ou na fonte de origem.

Campos conceituais:

- `valid_from`
- `valid_until`

### 7.2 Tempo de registro

Representa quando o AGENTE FINANCEIRO recebeu e registrou determinada informação.

Campos conceituais:

- `recorded_at`
- `superseded_at`

A separação permite responder:

- Qual identificador era válido em determinada data?
- Quando o sistema tomou conhecimento de uma alteração?
- Qual informação estava disponível em determinado momento?
- Uma correção foi recebida posteriormente?
- Qual era o estado conhecido antes de uma atualização?

### 7.3 Intervalos de validade

A política deverá adotar intervalos semiabertos:

`[valid_from, valid_until)`

O início pertence ao intervalo e o fim não pertence.

Regras:

- Um valor nulo em `valid_until` representa validade sem encerramento conhecido.
- Intervalos consecutivos serão permitidos.
- Sobreposições indevidas deverão ser impedidas.
- Registros históricos encerrados deverão permanecer disponíveis.
- A ausência de datas deverá ser preservada.

A verificação de sobreposição deverá considerar a chave lógica completa, incluindo namespace e escopo.

### 7.4 Intervalos de registro

O tempo de registro deverá permitir reconstruir o histórico de conhecimento do sistema.

Regras:

- `recorded_at` registra o momento de entrada da informação.
- `superseded_at` registra quando o registro deixou de representar a versão vigente do conhecimento interno.
- Correções não deverão apagar o registro anterior.
- Alterações recebidas posteriormente deverão permitir reconstruir o estado anterior.

### 7.5 Data de validação

A validação deverá ser registrada como evento ou informação específica do processo de resolução.

A data de validação não substitui:

- `valid_from`
- `valid_until`
- `recorded_at`
- `superseded_at`

### 7.6 UTC e ausência de datas

Os timestamps internos deverão utilizar UTC.

Quando a fonte não informar uma data de início ou encerramento, o sistema deverá preservar a ausência de informação.

Não deverá inventar datas para completar registros.

A data de recebimento pelo sistema não poderá ser confundida com a data efetiva de validade no mercado.

---

## 8. Regras específicas por domínio

### 8.1 B3 — Mercado brasileiro

A resolução deverá considerar:

- Identificação do emissor.
- Classe e tipo do ativo.
- ISIN, quando disponível e validado.
- Símbolo de negociação.
- Mercado e MIC, quando aplicável.
- Moeda de negociação.
- Identificação específica de contratos derivativos.
- Características contratuais.

O ticker deverá ser contextualizado pelo mercado e pela listagem correspondente.

Contratos futuros com vencimentos diferentes deverão possuir identidades distintas.

A identidade de um contrato derivativo não deverá ser inferida apenas pelo símbolo do ativo subjacente.

Quando houver identificador oficial de contrato, este deverá ser validado e preservado.

### 8.2 INTERNATIONAL — Mercados internacionais

A resolução deverá considerar:

- Identificadores internacionais.
- Bolsa ou venue.
- MIC.
- Moeda de negociação.
- Classe do ativo.
- Emissor.
- Características específicas do instrumento.
- Identificadores de provedores.

Não presumir que símbolos iguais em bolsas diferentes representam o mesmo instrumento.

Duas listagens poderão representar o mesmo instrumento econômico somente quando houver evidência suficiente dessa equivalência.

A moeda de negociação deverá ser tratada como atributo da representação negociável quando aplicável.

### 8.3 MACRO — Macroeconomia

Séries econômicas deverão possuir identidade própria.

A identidade deverá considerar:

- Instituição responsável.
- Código oficial da série.
- Indicador econômico.
- País ou região.
- Conceito econômico.
- Versão metodológica, quando aplicável.

Frequência, unidade e metodologia deverão ser tratadas como atributos da definição ou da versão metodológica, conforme a natureza da fonte.

Regras:

- Uma série econômica não deverá ser modelada como ação ou título.
- Séries com nomes semelhantes não deverão ser consideradas equivalentes automaticamente.
- Alterações metodológicas deverão ser registradas.
- A continuidade ou descontinuidade de uma série deverá ser avaliada com base na documentação da instituição responsável.
- A identidade da série deverá ser independente de suas observações.

### 8.4 CRYPTO — Criptoativos

Deverá distinguir:

- Ativo cripto.
- Ativo nativo.
- Token.
- Rede ou blockchain.
- Contrato inteligente.
- Carteira ou conta.
- Exchange.
- Mercado de negociação.
- Par de negociação.
- Instrumento negociado.

BTC nativo em uma rede e um token representativo de BTC em outra não deverão ser considerados automaticamente a mesma entidade.

Pares como BTC/USDT e BTC/USD deverão ser representações de negociação distintas.

Um endereço de carteira não deverá ser tratado como identidade do ativo.

Um endereço de contrato deverá ser interpretado no contexto de sua rede.

A identidade de um token deverá considerar sua rede e seu contrato, quando aplicável.

A resolução de ativos em exchanges deverá preservar o contexto do mercado e do instrumento negociado.

---

## 9. Resultados, estados e ciclo de vida

O sistema deverá separar quatro dimensões.

### 9.1 Resultado da tentativa de resolução

Representa o resultado de uma tentativa específica.

Valores permitidos:

- `UNIQUE`
- `MATCH_CONFIRMED`
- `MATCH_PENDING`
- `CONFLICT`

O resultado deverá ser preservado como evento ou registro da tentativa.

### 9.2 Estado da resolução ou associação

Representa a situação atual da associação entre o identificador recebido e a entidade interna.

Valores permitidos:

- `UNRESOLVED` — identidade ainda não resolvida.
- `CANDIDATE` — candidato a associação.
- `CONFIRMED` — associação confirmada.
- `CONFLICT` — conflito identificado.

A mudança de estado deverá ser rastreável.

### 9.3 Estado do identificador

Representa a situação operacional do identificador externo.

Valores permitidos:

- `ACTIVE` — identificador vigente e utilizável.
- `INACTIVE` — identificador sem uso vigente, mas preservado.
- `DISPUTED` — identificador sob contestação.
- `SUPERSEDED` — identificador substituído por outro registro.
- `RETIRED` — identificador formalmente descontinuado.

O estado do identificador não determina, isoladamente, o ciclo de vida da entidade.

### 9.4 Ciclo de vida da entidade

Representa a situação da entidade canônica.

Valores permitidos:

- `ACTIVE` — entidade ativa no modelo de identidade.
- `RETIRED` — entidade encerrada ou descontinuada.

Uma entidade encerrada deverá continuar disponível para consultas históricas e auditoria.

### 9.5 Regras de separação

Não será permitido utilizar `RETIRED` como resultado de resolução ou estado de associação.

Um identificador poderá estar `RETIRED` enquanto a entidade permanecer `ACTIVE`.

Uma entidade poderá estar `RETIRED` enquanto seus identificadores históricos permanecerem registrados.

O encerramento de um identificador não deverá encerrar automaticamente a entidade.

### 9.6 Transições

As transições deverão:

- Ser explicitamente definidas.
- Preservar o estado anterior.
- Preservar o estado posterior.
- Registrar o momento da alteração.
- Registrar a origem da decisão.
- Preservar justificativa e evidências.
- Impedir transições incompatíveis.

---

## 10. Auditoria e proveniência

Toda decisão de resolução deverá registrar:

- Data e hora.
- Fonte.
- Identificador de entrada.
- Valor original.
- Namespace.
- Escopo.
- Resultado da resolução.
- Regra aplicada.
- Evidências utilizadas.
- Entidade candidata ou confirmada.
- Estado anterior.
- Estado posterior.
- Justificativa.
- Responsável ou processo que executou a decisão.
- Identificador da execução, quando aplicável.

### 10.1 Proveniência da informação

Sempre que aplicável, registrar:

- Instituição ou provedor.
- Referência original.
- Data e hora da coleta.
- Data e hora de recebimento.
- Versão do esquema de origem.
- Conteúdo original ou referência imutável.
- Hash de integridade, quando aplicável.

### 10.2 Evidências

As evidências deverão ser compatíveis com o tipo de entidade que se pretende identificar.

Poderão incluir:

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

### 10.3 Reprodutibilidade

Decisões automatizadas deverão ser reproduzíveis sempre que os dados e regras de entrada forem os mesmos.

A versão da regra de resolução utilizada deverá ser identificável.

A auditoria deverá permitir reconstruir o raciocínio operacional da decisão sem depender de informações não registradas.

---

## 11. Restrições de integridade

O sistema deverá impedir:

- UUID duplicado.
- Associação de alias sem escopo quando o escopo for necessário.
- Associação automática baseada somente em ticker.
- Associação baseada exclusivamente em nome comercial.
- Utilização de MIC como identidade universal de instrumento.
- Perda de histórico de identificadores.
- Exclusão silenciosa de registros conflitantes.
- Mistura entre instrumento, listagem, mercado e observação de mercado.
- Associação de contratos com vencimentos diferentes como se fossem o mesmo contrato.
- Associação de ativos blockchain sem considerar a rede.
- Confusão entre carteira, contrato e ativo.
- Confusão entre série econômica e instrumento financeiro.
- Utilização de identificador inválido como evidência de identidade confirmada.
- Sobreposição temporal indevida de identificadores incompatíveis.

Nenhuma integração de mercado deverá depender de resolução de identidade não validada.

---

## 12. Diretriz de implementação

A implementação deverá ser incremental.

Ordem prevista:

1. Definir o modelo canônico de entidades.
2. Definir o modelo de instrumento.
3. Definir o modelo de mercado e listagem.
4. Definir o modelo de identificadores externos.
5. Definir o modelo de proveniência e evidências.
6. Implementar a resolução de identidade.
7. Implementar a detecção de conflitos.
8. Implementar histórico temporal.
9. Implementar auditoria.
10. Criar testes unitários e de integração.
11. Validar as regras de unicidade e integridade na persistência.
12. Validar a resolução nos quatro domínios.

A implementação deverá utilizar Python, Pydantic e as estruturas de persistência definidas pelo projeto.

A resolução não deverá depender de um banco de dados específico antes da decisão arquitetural correspondente.

Nenhuma ingestão de dados financeiros deverá utilizar associação não confirmada como identidade definitiva.

---

## 13. Critérios de aprovação

A política será considerada implementável quando:

- A identidade interna for independente do ticker.
- Um instrumento puder possuir múltiplos identificadores externos.
- Uma listagem puder ser diferenciada do instrumento.
- O mercado possuir identidade própria quando necessário.
- MIC for tratado como identificador de mercado.
- ISIN possuir validação de checksum.
- Identificadores de provedores possuírem namespace e escopo adequados.
- A temporalidade externa e interna estiver separada.
- Conflitos forem detectados e preservados.
- Evidências forem rastreáveis.
- Estados de resolução e ciclo de vida estiverem separados.
- O histórico puder ser reconstruído.
- Casos ambíguos não forem associados automaticamente.
- Séries macroeconômicas possuírem identidade própria.
- Ativos, contratos, carteiras e pares de negociação em CRYPTO forem diferenciados.
- Os testes demonstrarem ausência de associações indevidas.
- As decisões automatizadas forem reproduzíveis.

---

## 14. Governança da política

Esta política deverá ser tratada como documento arquitetural controlado.

Alterações futuras deverão:

- Incrementar a versão.
- Registrar a justificativa.
- Identificar as seções alteradas.
- Avaliar impactos nos modelos Python.
- Avaliar impactos na persistência.
- Avaliar impactos nos testes.
- Preservar compatibilidade com `IDENTITY_INTEGRITY.md`.

Nenhuma alteração de identidade deverá ser introduzida exclusivamente por conveniência de implementação quando contrariar os princípios desta política.

A decisão arquitetural deverá preceder a implementação técnica.
