# Política de Dados e Fontes

**Projeto:** AGENTE FINANCEIRO  
**Versão:** 2.0.0  
**Aplicação:** Todos os domínios, agentes, conectores e pipelines  
**Política complementar:** `docs/SOURCE_JURISDICTION_AND_DATA_USE_POLICY.md`

## 1. Objetivo

Definir a hierarquia de fontes, os requisitos de qualidade, temporalidade, proveniência e os princípios de aquisição de dados do AGENTE FINANCEIRO.

A aquisição e utilização de informações deverão observar a legislação aplicável à jurisdição da fonte e às atividades concretamente realizadas, conforme detalhado em `SOURCE_JURISDICTION_AND_DATA_USE_POLICY.md`.

## 2. Hierarquia de fontes

1. **Fontes oficiais:** bolsas, bancos centrais, reguladores, governos e entidades responsáveis pela publicação dos dados.
2. **Fontes públicas primárias e secundárias:** conjuntos de dados abertos, portais institucionais, documentos e mecanismos públicos de consulta.
3. **Provedores comerciais ou especializados:** complementos para cobertura, histórico, consolidação, distribuição, conveniência ou qualidade.
4. **Outras fontes:** utilizadas para contextualização ou conferência, com origem e limitações explicitadas.

A hierarquia orienta a preferência e a avaliação da fonte. Não cria exclusividade de fornecedores, não exige contratação de provedor comercial quando houver fonte pública adequada e legitimamente acessível, e não substitui a avaliação de qualidade e proveniência.

## 3. Fontes institucionais brasileiras

### 3.1 Banco Central do Brasil (BCB)

Portal institucional: https://www.bcb.gov.br/  
Dados abertos: https://dadosabertos.bcb.gov.br/

Candidatos: séries temporais, estatísticas monetárias e de crédito, câmbio e informações de política monetária.

Séries, unidades, frequência, revisões, metodologia, endpoints e condições de acesso deverão ser documentados por conector.

### 3.2 Comissão de Valores Mobiliários (CVM)

Portal institucional: https://www.gov.br/cvm/pt-br  
Dados: https://dados.cvm.gov.br/

Candidatos: dados públicos de companhias abertas, fundos, demonstrações financeiras e documentos regulatórios.

Registrar emissor/fundo, tipo documental, período de referência, divulgação, versão e identificadores quando disponíveis.

### 3.3 B3

Portal institucional: https://www.b3.com.br/

Candidatos: instrumentos, cotações, negócios, índices, derivativos, informações cadastrais, eventos corporativos e dados históricos.

A B3 é fonte institucional prioritária para informações de seus mercados. Dados públicos e gratuitamente disponibilizados deverão ser considerados candidatos à aquisição, sem rejeição automática por ausência de provedor comercial ou por avisos genéricos.

A aquisição, o armazenamento, o processamento, a exibição e a redistribuição deverão observar a legislação efetivamente aplicável a cada atividade. Avisos e condições apresentados pela fonte deverão ser avaliados quanto à natureza, abrangência e fundamento; não constituem, isoladamente, proibição legal automática.

A obrigação de publicação e a possibilidade de reutilização são questões distintas e deverão ser avaliadas conforme as normas aplicáveis, sem presunção automática em qualquer sentido.

## 4. Outras fontes candidatas

### 4.1 Internacional e macroeconômica

Federal Reserve, ECB, SEC, FRED, Eurostat, bolsas e órgãos oficiais relevantes, respeitando a jurisdição competente para cada fonte e atividade.

### 4.2 Criptoativos

Documentação oficial de protocolos, dados públicos verificáveis de blockchain e APIs oficiais de exchanges ou provedores. Identificar rede, endpoint, unidade, timestamp, metodologia, condições de acesso e jurisdições potencialmente aplicáveis.

## 5. Metadados mínimos

Preservar, quando disponíveis:

- Identificador do instrumento ou série.
- Fonte e identificador original.
- Valor e unidade.
- Moeda.
- Período de referência.
- Instante de publicação.
- Instante de coleta ou recebimento.
- Fuso horário.
- Frequência e metodologia.
- Qualidade e validação.
- Versão ou revisão.
- URL de origem.
- Jurisdição de origem identificada.
- Finalidade e operação realizada, quando relevantes.
- Condições legais ou de uso conhecidas, sem presumir proibição pela ausência de declaração.

A ausência de metadado deverá ser explicitada. Não deverá ser convertida automaticamente em dado inválido ou em impedimento jurídico, salvo quando o metadado for indispensável à segurança, à semântica ou à legalidade da operação concreta.

## 6. Temporalidade e qualidade

Distinguir data de referência, divulgação e coleta. Armazenar instantes técnicos em UTC e preservar o fuso original quando relevante.

Revisões não devem sobrescrever silenciosamente versões anteriores.

Validar esquema, tipos, unidades, intervalos plausíveis, duplicatas, lacunas, continuidade temporal e consistência entre fontes. Ausência de dado não equivale a zero. Estimativas e imputações devem ser explicitamente identificadas.

A qualidade técnica deverá ser avaliada independentemente da conformidade jurídica. Um dado legalmente acessível pode ser tecnicamente inválido; um dado tecnicamente válido pode estar sujeito a condições específicas de utilização.

## 7. Aquisição e conformidade

Antes de implementar um conector, identificar a fonte, sua jurisdição provável, o mecanismo de acesso, a finalidade e as operações pretendidas.

A análise deverá distinguir consulta, coleta automatizada, armazenamento, transformação, análise interna, exibição e redistribuição. Uma restrição relativa a uma operação não deverá ser automaticamente estendida às demais.

Avisos, disclaimers e mensagens genéricas não deverão gerar bloqueios automáticos. Qualquer restrição operacional por fundamento legal deverá identificar, quando possível, a norma aplicável, a jurisdição, o fato relevante e a atividade afetada.

O agente não deverá contornar autenticação, autorização, mecanismos de segurança ou controles legítimos de acesso. Não deverá explorar vulnerabilidades, falsificar identidade ou utilizar credenciais de terceiros sem autorização.

A ausência de API formal não equivale, por si só, a proibição de aquisição. O mecanismo concreto deverá ser legítimo e tecnicamente adequado.

A política detalhada de jurisdição, avaliação de avisos, estados de decisão e tratamento de incerteza está definida em `docs/SOURCE_JURISDICTION_AND_DATA_USE_POLICY.md`.

## 8. Proveniência e integridade

Cada conjunto de dados deverá preservar, quando disponíveis:

- Fonte e identificador original.
- URL ou endpoint de origem.
- Data e hora da aquisição.
- Payload original ou referência verificável.
- Hash de integridade, quando aplicável.
- Versão do parser e da transformação.
- Evidências associadas.
- Relação com dados derivados.
- Histórico de revisões e reprocessamentos.

Transformações deverão ser reproduzíveis. Dados originais não deverão ser substituídos silenciosamente por valores normalizados ou ajustados.

## 9. Regras de interpretação

- Não inventar dados.
- Não apresentar estimativas como observações.
- Não confundir ausência com zero.
- Não confundir cotação com negócio realizado.
- Não confundir volume financeiro com quantidade negociada.
- Não inferir VWAP intradiário, TWAP, agressor, Cumulative Delta ou livro de ofertas a partir de dados cuja granularidade não suporte esses cálculos.
- Não combinar séries com unidades, moedas, frequências ou metodologias incompatíveis sem transformação explícita.
- Não substituir silenciosamente fonte oficial por fonte secundária.
- Não declarar cobertura histórica sem evidência de completude.

## 10. Relação documental

Esta política deve ser lida em conjunto com:

- `docs/SOURCE_JURISDICTION_AND_DATA_USE_POLICY.md`
- `docs/B3_AGENT_CONTRACTS.md`
- `docs/ARCHITECTURE.md`
- contratos e documentação específicos de cada domínio.

Em caso de divergência, registrar o conflito e propor atualização coordenada. Não criar bloqueios genéricos nem permissões irrestritas por interpretação isolada.

## 11. Controle de versão

| Versão | Estado | Descrição |
|---|---|---|
| 1.0.0 | Superada | Política inicial de dados e fontes. |
| 2.0.0 | Proposta de atualização | Hierarquia ampliada, distinção entre conformidade e qualidade e alinhamento à política de jurisdição. |

**Fim do documento.**
