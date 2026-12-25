
# Política de Identidade e Resolução de Instrumentos

**Projeto:** AGENTE FINANCEIRO  
**Versão:** 1.0  
**Estado:** Proposta arquitetural  
**Domínio:** Identificação, deduplicação e rastreabilidade de instrumentos financeiros.

---

## 1. Objetivo

Estabelecer uma política única para identificar instrumentos financeiros,
resolver identificadores provenientes de diferentes fontes e impedir
duplicidades na base canônica do AGENTE FINANCEIRO.

A política deverá atender aos seguintes domínios:

- B3 — mercado brasileiro.
- INTERNATIONAL — mercados internacionais.
- MACRO — indicadores e séries macroeconômicas.
- CRYPTO — criptoativos e mercados de negociação.

A identidade interna não poderá depender exclusivamente de símbolos,
tickers, nomes comerciais ou códigos específicos de provedores.

## 2. Princípios fundamentais

### 2.1 Identidade interna persistente

Todo instrumento canônico deverá possuir um UUID interno.

O UUID será a chave primária da entidade no sistema.

Ele não deverá ser recalculado a partir do ticker, nome, bolsa ou provedor.

### 2.2 Identificadores externos

Um instrumento poderá possuir vários identificadores externos.

Exemplos:

- ISIN.
- MIC.
- Símbolo de negociação.
- Código oficial da instituição.
- Código de provedor de dados.
- Identificador de contrato.
- Identificador de ativo em uma exchange.

Todo identificador externo deverá possuir contexto suficiente
para evitar associações incorretas.

### 2.3 Ausência de identidade presumida

O sistema não poderá presumir que dois instrumentos são iguais
apenas porque possuem o mesmo ticker ou nome.

Quando não houver evidência suficiente, a identidade deverá
permanecer não resolvida.

### 2.4 Rastreabilidade

Toda resolução deverá preservar:

- Identificador recebido.
- Fonte de origem.
- Data e hora da observação.
- Regra de resolução aplicada.
- Instrumento associado.
- Grau e fundamento da confiança.
- Eventuais conflitos encontrados.

## 3. Separação das entidades

O modelo deverá distinguir quatro conceitos.

### 3.1 Instrumento canônico

Representa o instrumento financeiro ou a entidade econômica
identificada pelo sistema.

Exemplos:

- Uma classe específica de ações.
- Um título de dívida.
- Um contrato futuro com vencimento determinado.
- Um ETF.
- Um criptoativo.

### 3.2 Listagem ou representação negociável

Representa a negociação de um instrumento em determinado mercado,
bolsa ou plataforma.

Deverá permitir registrar:

- Instrumento relacionado.
- Mercado ou venue.
- MIC, quando aplicável.
- Símbolo utilizado naquele mercado.
- Moeda de negociação.
- Estado da listagem.
- Período de validade.

Duas listagens poderão estar associadas ao mesmo instrumento,
desde que exista evidência suficiente dessa equivalência.

### 3.3 Alias ou identificador externo

Representa um código utilizado por uma instituição, bolsa,
provedor ou sistema externo para referenciar uma entidade.

Um alias deverá conter, no mínimo:

- Tipo do identificador.
- Valor original.
- Fonte emissora.
- Escopo do identificador.
- Entidade relacionada.
- Início da validade, quando conhecido.
- Fim da validade, quando conhecido.
- Estado de validação.

### 3.4 Observação de mercado

Representa um dado recebido sobre determinado instrumento
ou listagem em determinado instante.

Uma observação não deverá ser utilizada como identidade.

Preço, volume, cotação, negócio e posição em livro de ofertas
pertencem à camada de observações, não à camada de identidade.

## 4. Regras de resolução

A resolução deverá obedecer à seguinte ordem lógica.

### Regra 1 — Identificador oficial inequívoco

Quando houver identificador oficial válido e contextualizado,
o sistema poderá utilizá-lo como evidência prioritária.

Exemplos:

- ISIN validado.
- Identificador oficial de contrato.
- Código institucional com escopo conhecido.

A unicidade deverá ser verificada dentro do escopo aplicável.

### Regra 2 — Identificador de mercado contextualizado

Símbolos deverão ser interpretados em conjunto com o mercado,
a bolsa ou plataforma e, quando necessário, a moeda.

Um símbolo isolado nunca será considerado universalmente único.

### Regra 3 — Identificador de provedor

Códigos de provedores deverão ser resolvidos dentro do espaço
de nomes daquele provedor.

O mesmo código textual poderá existir em provedores diferentes.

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

Essas evidências não deverão substituir identificadores
oficiais quando estes forem exigidos.

### Regra 5 — Não resolução

Se houver ambiguidade, inconsistência ou ausência de evidências,
o sistema deverá manter o registro como não resolvido.

É proibido associar automaticamente um registro apenas
porque o símbolo ou nome coincide.

## 5. Política de deduplicação

A deduplicação deverá operar sobre evidências de identidade,
não sobre similaridade textual isolada.

O sistema deverá reconhecer três situações:

**A. Correspondência confirmada**

Existe evidência suficiente para associar o novo identificador
a uma entidade canônica existente.

**B. Correspondência provável**

Existem evidências compatíveis, mas insuficientes para associação
automática. O caso deverá permanecer pendente de validação.

**C. Conflito**

Existem identificadores incompatíveis ou evidências contraditórias.
A resolução automática deverá ser bloqueada.

Nenhum registro poderá ser descartado apenas por parecer duplicado.

## 6. Tratamento de conflitos

Os conflitos deverão ser registrados e auditáveis.

Exemplos:

- Mesmo ISIN associado a instrumentos incompatíveis.
- Mesmo símbolo utilizado por emissores diferentes.
- Mesmo código de provedor associado a dois instrumentos.
- Vencimento divergente para um contrato futuro.
- Moeda de negociação incompatível com a listagem existente.

O sistema deverá:

1. Preservar os dados originais.
2. Registrar o conflito.
3. Impedir associação automática insegura.
4. Encaminhar o caso para resolução.
5. Registrar a decisão e sua justificativa.

## 7. Histórico e temporalidade

Identificadores externos poderão mudar ao longo do tempo.

O sistema deverá preservar:

- Data de início da validade.
- Data de encerramento da validade.
- Data de recebimento da informação.
- Data de validação.
- Fonte responsável pela informação.

Não será permitido sobrescrever silenciosamente um alias histórico.

A temporalidade deverá permitir reconstruir a identidade conhecida
em determinado momento.

## 8. Regras específicas por domínio

### 8.1 B3

Deverá considerar:

- Identificação do emissor.
- Classe e tipo do ativo.
- ISIN, quando disponível e validado.
- Símbolo de negociação.
- Mercado e MIC, quando aplicável.
- Identificação específica de contratos derivativos.

Contratos futuros com vencimentos diferentes deverão possuir
identidades distintas.

### 8.2 Mercados internacionais

Deverá considerar:

- Identificadores internacionais.
- Bolsa ou venue.
- MIC.
- Moeda de negociação.
- Classe do ativo.
- Características específicas do instrumento.

Não presumir que símbolos iguais em bolsas diferentes
representam o mesmo instrumento.

### 8.3 Macroeconomia

Séries econômicas deverão possuir identidade própria.

A identidade deverá considerar:

- Instituição responsável.
- Código da série.
- Indicador econômico.
- País ou região.
- Unidade de medida.
- Frequência.
- Metodologia, quando relevante.

Uma série econômica não deverá ser modelada como ação ou título.

### 8.4 Criptoativos

Deverá distinguir:

- Ativo cripto.
- Rede ou blockchain.
- Token ou contrato inteligente.
- Par de negociação.
- Exchange.
- Instrumento negociado.

BTC em uma rede e um token representativo de BTC em outra
não deverão ser considerados automaticamente a mesma entidade.

Pares como BTC/USDT e BTC/USD deverão ser representações
de negociação distintas.

## 9. Estados de identidade

O sistema deverá suportar os seguintes estados:

- UNRESOLVED — identidade ainda não resolvida.
- CANDIDATE — candidato a associação.
- CONFIRMED — identidade confirmada.
- CONFLICT — conflito identificado.
- RETIRED — identificador ou entidade descontinuada.

A transição entre estados deverá ser rastreável.

## 10. Auditoria

Toda decisão de resolução deverá registrar:

- Data e hora.
- Fonte.
- Identificador de entrada.
- Resultado da resolução.
- Regra aplicada.
- Evidências utilizadas.
- Estado anterior e posterior.
- Responsável ou processo que executou a decisão.

Decisões automatizadas deverão ser reproduzíveis
sempre que os dados e regras de entrada forem os mesmos.

## 11. Restrições de integridade

O sistema deverá impedir:

- UUID duplicado.
- Associação de alias sem escopo quando o escopo for necessário.
- Associação automática baseada somente em ticker.
- Perda de histórico de identificadores.
- Exclusão silenciosa de registros conflitantes.
- Mistura entre instrumento, listagem e observação de mercado.
- Associação de contratos com vencimentos diferentes
  como se fossem o mesmo contrato.

## 12. Diretriz de implementação

A implementação deverá ser incremental.

Ordem prevista:

1. Definir o modelo canônico de instrumento.
2. Definir o modelo de alias.
3. Definir o modelo de listagem.
4. Implementar a resolução de identidade.
5. Implementar a detecção de conflitos.
6. Implementar histórico e auditoria.
7. Criar testes unitários e de integração.

A implementação deverá utilizar Python, Pydantic e as estruturas
de persistência definidas pelo projeto.

Nenhuma integração de mercado deverá depender de resolução
de identidade não validada.

## 13. Critério de aprovação

A política será considerada implementável quando:

- A identidade interna for independente do ticker.
- Um instrumento puder possuir múltiplos aliases.
- Uma listagem puder ser diferenciada do instrumento.
- Identificadores de provedores possuírem escopo.
- Conflitos forem detectados e preservados.
- O histórico puder ser reconstruído.
- Casos ambíguos não forem associados automaticamente.
- Os testes demonstrarem ausência de associações indevidas.
