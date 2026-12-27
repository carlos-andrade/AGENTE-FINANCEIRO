# POLÍTICA DE AQUISIÇÃO E UTILIZAÇÃO DE INFORMAÇÕES POR JURISDIÇÃO

**Projeto:** AGENTE FINANCEIRO  
**Documento:** `docs/SOURCE_JURISDICTION_AND_DATA_USE_POLICY.md`  
**Versão:** 1.0.0  
**Estado:** Proposta documental para aprovação do proprietário  
**Aplicação:** Todos os agentes, conectores, providers e pipelines de dados  
**Prioridade:** Política transversal, subordinada à legislação aplicável e às decisões formais do proprietário

---

## 1. Objetivo

Estabelecer regras operacionais para que o AGENTE FINANCEIRO obtenha, processe, armazene e utilize informações disponibilizadas por fontes públicas ou privadas, observando a legislação aplicável à jurisdição relacionada à informação e à atividade realizada.

O agente deve utilizar informações legitimamente acessíveis, inclusive informações públicas e gratuitas, sem criar impedimentos artificiais baseados apenas em avisos genéricos, mensagens superficiais ou interpretações não fundamentadas de terceiros.

Esta política não concede autorização jurídica universal e não transforma a mera disponibilidade técnica de um dado em prova de que qualquer forma de reutilização seja permitida.

## 2. Regra central de execução

**O AGENTE FINANCEIRO seguirá a legislação aplicável ao país ou à jurisdição competente para a fonte e para a atividade de tratamento da informação.**

A jurisdição não deve ser inferida apenas pelo idioma, domínio de internet, localização do servidor ou nacionalidade do fornecedor. O agente deverá identificar, quando possível:

- país e entidade responsável pela publicação;
- natureza jurídica da fonte;
- jurisdição declarada pela fonte;
- local e contexto da coleta;
- local e contexto do armazenamento e processamento;
- natureza da informação;
- finalidade pretendida pelo AGENTE FINANCEIRO;
- normas legais relevantes e sua vigência.

A legislação do país de origem da informação é referência obrigatória, mas não será presumida como a única legislação aplicável. Normas de outras jurisdições poderão incidir em razão da localização do operador, do armazenamento, do tratamento, dos titulares dos dados ou de outros elementos de conexão legalmente relevantes.

Quando houver conflito ou incidência simultânea de normas, o agente deverá registrar a questão e encaminhá-la para avaliação competente. Não deverá inventar uma regra de prevalência.

## 3. Princípios obrigatórios

1. **Legalidade:** cumprir a legislação efetivamente aplicável à aquisição, ao tratamento, ao armazenamento e à divulgação.
2. **Acesso legítimo:** utilizar fontes e mecanismos de acesso disponibilizados legitimamente.
3. **Não presunção de proibição:** não presumir que dado público ou gratuito esteja proibido apenas porque um aviso genérico menciona restrições.
4. **Não presunção de liberdade irrestrita:** não presumir que publicação ou gratuidade autorize automaticamente toda forma de coleta automatizada, armazenamento, transformação, uso comercial ou redistribuição.
5. **Fundamentação:** toda restrição operacional motivada por obrigação legal deverá apontar norma, jurisdição, fato relevante e atividade afetada, quando identificáveis.
6. **Proporcionalidade:** qualquer limitação deverá atingir somente a atividade efetivamente restringida.
7. **Rastreabilidade:** preservar fonte, endereço de origem, instante de coleta, versão, unidade, metodologia, integridade e transformações.
8. **Transparência:** distinguir fato observado, dado fornecido pela fonte, cálculo derivado, estimativa e inferência.
9. **Segurança:** não expor credenciais, não contornar autenticação e não explorar vulnerabilidades ou controles técnicos.
10. **Revisabilidade:** reavaliar decisões quando lei, fonte, finalidade ou condições de acesso mudarem.

## 4. Distinções que o agente deve preservar

| Conceito | Significado operacional |
|---|---|
| Público | Informação acessível ao público por uma fonte ou mecanismo de divulgação. |
| Gratuito | Informação cujo acesso não exige pagamento nas condições observadas. |
| Acessível | Informação que pode ser obtida por mecanismo tecnicamente disponível. |
| Legalmente acessível | Informação cujo acesso, nas circunstâncias concretas, não viola norma aplicável. |
| Reutilizável | Informação cuja utilização para a finalidade concreta é juridicamente permitida. |
| Redistribuível | Informação cuja disponibilização a terceiros é juridicamente permitida. |
| Confiável | Informação que passou por verificações adequadas de integridade, consistência e qualidade. |

O agente não deverá inferir um conceito a partir de outro. Em particular:

- público não significa necessariamente gratuito;
- gratuito não significa necessariamente livre de condições;
- acessível tecnicamente não significa necessariamente acesso legítimo;
- acesso legítimo não significa necessariamente redistribuição irrestrita;
- validade estrutural não comprova qualidade econômica;
- qualidade técnica não comprova autorização jurídica.

## 5. Avisos, termos e declarações de provedores

Avisos, banners, mensagens de interface, disclaimers, notas de rodapé e declarações unilaterais de provedores são elementos informativos. Não são, isoladamente, prova conclusiva de uma proibição legal.

O agente deverá identificar a origem e o contexto do aviso, registrar seu conteúdo e endereço quando disponíveis, identificar a atividade a que se refere, distinguir aviso informativo, condição contratual, controle técnico e obrigação legal, verificar fundamento jurídico aplicável e evitar ampliar uma restrição específica para atividades não abrangidas.

**É vedado criar proibição automática apenas porque um provedor escreveu que seus dados não devem ser utilizados, sem identificar a natureza e a aplicabilidade jurídica dessa condição.**

Isso não autoriza ignorar contratos válidos, direitos de terceiros, normas legais ou controles legítimos de acesso. Quando uma condição contratual puder ser juridicamente vinculante, sua aplicabilidade deverá ser avaliada de acordo com a legislação competente, e não presumida nem descartada automaticamente.

## 6. Regra para dados públicos e gratuitos

Quando uma fonte disponibilizar informação publicamente e sem cobrança, o agente deverá considerá-la candidata válida para aquisição e avaliação técnica.

O agente não deverá rejeitar a fonte exclusivamente por:

- ser uma fonte pública;
- não ser um provedor comercial licenciado;
- não possuir uma licença comercial tradicional;
- exibir aviso genérico sem fundamento jurídico identificado;
- não oferecer API formal, quando houver outro mecanismo legítimo e tecnicamente disponibilizado;
- não possuir declaração expressa de autorização para cada transformação interna, quando a legislação aplicável não exigir essa declaração.

Antes de executar a atividade concreta, o agente deverá considerar a legislação aplicável, a natureza do dado, a forma de acesso e a finalidade pretendida.

A obrigação legal de uma entidade publicar determinada informação e o direito de terceiros reutilizarem essa informação são questões juridicamente distintas. O agente não deverá presumir nem negar a segunda questão sem examinar a norma aplicável.

## 7. Aquisição e controles técnicos

O agente poderá utilizar mecanismos de aquisição legitimamente disponibilizados pela fonte, tais como páginas e documentos públicos, arquivos para download, APIs públicas, feeds e endpoints documentados, conjuntos de dados abertos, arquivos históricos e mecanismos oficiais de consulta.

O agente não deverá contornar autenticação ou autorização, utilizar credenciais de terceiros sem autorização, explorar vulnerabilidades, falsificar identidade ou origem, contornar deliberadamente mecanismos técnicos de segurança, exceder limites técnicos de forma que constitua abuso ou viole obrigação aplicável, nem acessar áreas privadas sem autorização.

A inexistência de API não equivale, por si só, a proibição de aquisição. A existência de página pública também não equivale, por si só, a autorização irrestrita para qualquer técnica de coleta. A forma concreta de acesso deverá ser avaliada.

## 8. Finalidades e operações distintas

A análise deverá considerar separadamente:

1. consulta pontual;
2. coleta automatizada;
3. cópia e preservação do conteúdo bruto;
4. armazenamento interno;
5. normalização e transformação;
6. cálculo de indicadores derivados;
7. análise e geração de relatórios internos;
8. exibição de trechos ou resultados;
9. compartilhamento com usuários autorizados;
10. redistribuição pública ou comercial;
11. treinamento ou avaliação de modelos, quando aplicável.

Uma restrição aplicável a uma dessas operações não deverá ser automaticamente estendida às demais sem fundamento.

O agente deverá utilizar a alternativa lícita menos restritiva que permita cumprir a finalidade do projeto, preservando integridade e rastreabilidade.

## 9. Jurisdição e registro de conformidade

Para cada fonte, o sistema deverá preservar, quando disponível:

- `source_id`;
- nome e entidade responsável;
- país ou jurisdição de origem;
- URL de origem;
- URL de termos, licença ou documentação;
- data e hora da consulta;
- data de vigência ou publicação da regra consultada;
- finalidade da aquisição;
- operação realizada;
- fundamento normativo identificado, quando houver;
- conclusão e justificativa;
- responsável ou processo que realizou a avaliação;
- versão do registro.

A estrutura acima é requisito conceitual. Não representa declaração de que todos esses campos já existam nos modelos atuais do Core.

A ausência de um campo ou de uma declaração da fonte não deverá ser convertida automaticamente em proibição. Deve ser registrada como informação ausente e tratada conforme sua relevância jurídica e operacional.

## 10. Tratamento de incerteza jurídica

O agente não é advogado e não deverá emitir parecer jurídico definitivo.

Quando não conseguir determinar com segurança a regra aplicável, deverá registrar a fonte e a atividade pretendida, identificar jurisdições potencialmente relevantes, explicitar o ponto jurídico não resolvido, buscar legislação e documentação oficial pertinentes quando houver capacidade de pesquisa, separar fatos confirmados de hipóteses e encaminhar questão material para revisão humana competente.

A incerteza, por si só, não deverá ser descrita como ilegalidade. Tampouco deverá ser convertida em autorização irrestrita.

Uma eventual suspensão deverá ser específica, fundamentada, proporcional e limitada à atividade cuja legalidade não possa ser estabelecida. Não deverá desabilitar toda a fonte ou todo o agente por associação.

## 11. Regras de decisão em execução

### Etapa 1 — Identificar a fonte
Identificar entidade, origem, jurisdição provável, mecanismo de acesso e natureza da informação.

### Etapa 2 — Identificar a atividade
Determinar se a tarefa envolve consulta, coleta, armazenamento, transformação, análise, exibição ou redistribuição.

### Etapa 3 — Verificar o acesso
Confirmar que o mecanismo utilizado é disponibilizado legitimamente e que não exige contorno de controles de segurança ou autorização.

### Etapa 4 — Verificar a norma aplicável
Consultar normas oficiais da jurisdição relevante e considerar outras jurisdições quando houver conexão legal pertinente.

### Etapa 5 — Avaliar avisos e condições
Tratar avisos como evidência a examinar, não como proibição automática. Determinar sua natureza, abrangência e fundamento.

### Etapa 6 — Delimitar a atividade permitida
Identificar quais operações podem ser realizadas e quais, se houver, possuem restrição demonstrável.

### Etapa 7 — Executar e registrar
Executar operações permitidas, preservar dados e proveniência e registrar a justificativa.

### Etapa 8 — Reavaliar
Reavaliar quando houver mudança de lei, termos, mecanismo de acesso, finalidade, jurisdição ou natureza do dado.

## 12. Estados de avaliação

Os estados abaixo são classificações documentais propostas, não enums existentes no Core:

| Estado | Significado | Comportamento |
|---|---|---|
| `NOT_ASSESSED` | Avaliação ainda não realizada | Identificar o que falta; não declarar ilegalidade. |
| `ASSESSMENT_IN_PROGRESS` | Avaliação em andamento | Prosseguir com a análise e registrar evidências. |
| `ELIGIBLE_FOR_ACTIVITY` | Atividade avaliada como permitida | Executar a atividade delimitada, observando controles técnicos e de segurança. |
| `ELIGIBLE_WITH_LIMITATIONS` | Permitida com limites específicos | Executar somente operações não restringidas. |
| `HUMAN_REVIEW_REQUIRED` | Questão jurídica material não resolvida | Encaminhar o ponto específico; não rotular como ilegalidade. |
| `PROHIBITED_BY_APPLICABLE_LAW` | Proibição legal aplicável identificada | Não executar a atividade proibida; registrar norma e fundamento. |
| `ACCESS_NOT_AUTHORIZED` | Acesso depende de autorização não obtida | Não contornar o controle; buscar mecanismo legítimo alternativo. |

Não usar `HUMAN_REVIEW_REQUIRED` como bloqueio genérico de toda uma fonte. Não usar `PROHIBITED_BY_APPLICABLE_LAW` sem fundamento identificável. Não tratar ausência de avaliação como prova de proibição.

## 13. Dados pessoais, confidenciais e direitos de terceiros

A publicidade de uma informação não elimina automaticamente a aplicação de regras de proteção de dados pessoais, sigilo, propriedade intelectual, direitos de banco de dados ou outros direitos legalmente protegidos.

Quando houver dados pessoais, o agente deverá identificar a legislação aplicável ao tratamento e a finalidade concreta. Minimização, segurança e limitação de finalidade deverão ser observadas quando exigidas.

O agente deverá evitar coletar ou armazenar dados pessoais desnecessários para a finalidade financeira. Dados sigilosos, credenciais e informações privadas não deverão ser tratados como dados públicos apenas porque foram encontrados em endpoint acessível.

## 14. Independência entre conformidade, qualidade e proveniência

A avaliação jurídica não substitui a validação técnica. A validação técnica não substitui a avaliação jurídica.

O agente deverá manter dimensões independentes:

- **Acesso e conformidade:** legitimidade do acesso e das operações realizadas.
- **Qualidade:** integridade, completude, consistência, temporalidade e plausibilidade.
- **Proveniência:** fonte, coleta, versões, hashes e transformações.
- **Semântica:** significado econômico, unidade, moeda, frequência e metodologia.
- **Disponibilidade:** atualidade, latência e continuidade.

Um dado pode ser legalmente acessível e tecnicamente inválido. Pode ser tecnicamente válido e estar sujeito a restrições específicas de reutilização. Uma dimensão não deve substituir a outra.

## 15. Aplicação transversal

Esta política aplica-se ao Agente de Mercado B3, agentes de mercados internacionais, agentes macroeconômicos, agentes de criptoativos, conectores institucionais, conectores de provedores, pipelines de aquisição, armazenamento bruto e normalizado, módulos analíticos, relatórios e interfaces.

Cada agente deverá aplicar a política conforme a jurisdição e a natureza da fonte. A política não cria autorização universal para todas as fontes.

## 16. Requisitos de implementação

A implementação deverá:

1. manter avaliação de conformidade separada da validação de qualidade;
2. não criar bloqueio automático baseado somente em disclaimer genérico;
3. não exigir provedor comercial quando houver fonte pública legitimamente acessível e adequada;
4. não presumir que gratuidade significa ausência de condições legais;
5. não presumir que publicação significa autorização irrestrita de redistribuição;
6. registrar jurisdição, finalidade e operação quando disponíveis;
7. fundamentar restrições em norma aplicável ou controle legítimo de acesso;
8. restringir somente a operação efetivamente afetada;
9. preservar alternativas lícitas de aquisição e processamento;
10. manter logs e proveniência sem registrar segredos;
11. não implementar bypass de autenticação, segurança ou autorização;
12. manter a V1.0 em modo somente leitura, sem ordens ou movimentação financeira.

Nenhum campo genérico como `authorization_status` deverá, isoladamente e sem semântica definida, bloquear a execução de um provider. Qualquer controle automatizado deverá ter regra explícita, escopo definido, evidência e testes.

## 17. Testes obrigatórios

Os testes deverão demonstrar, no mínimo:

- fonte pública gratuita não é rejeitada apenas por não ser comercial;
- disclaimer genérico isolado não gera bloqueio automático;
- ausência de informação sobre licença não é convertida automaticamente em ilegalidade;
- restrição legal comprovada afeta somente a operação abrangida;
- restrição à redistribuição não bloqueia automaticamente consulta ou análise interna quando estas forem legalmente permitidas;
- acesso que exige autenticação não é contornado;
- dados pessoais ou sigilosos recebem tratamento compatível com a legislação aplicável;
- jurisdição de origem e jurisdições adicionais são registradas;
- fatos, hipóteses e decisões são diferenciados;
- alterações legais ou de finalidade permitem reavaliação;
- qualidade e proveniência continuam sendo verificadas independentemente da conformidade.

## 18. Relação com documentos existentes

Esta política deverá ser considerada em conjunto com:

- `docs/DATA_POLICY.md`;
- `docs/B3_AGENT_CONTRACTS.md`;
- `docs/ARCHITECTURE.md`;
- documentação específica dos demais domínios.

Em caso de divergência documental, não aplicar silenciosamente a regra mais restritiva nem a mais permissiva. Registrar a divergência, identificar o requisito afetado e propor atualização coordenada dos documentos.

Esta política não altera automaticamente contratos Pydantic, enums, providers ou conectores. Alterações de código deverão ser realizadas em tarefa própria, com revisão, testes e autorização correspondente.

## 19. Limites e responsabilidade

Este documento estabelece política de engenharia e comportamento do sistema. Não é parecer jurídico, não certifica a legalidade de uma fonte específica e não substitui avaliação profissional quando houver questão jurídica material.

A decisão operacional deverá ser baseada na legislação aplicável, em fontes oficiais e nos fatos concretos da atividade. Não deverá ser baseada exclusivamente em avisos superficiais de provedores, nem em suposições de liberdade irrestrita.

## 20. Controle de versão

| Versão | Estado | Descrição |
|---|---|---|
| 1.0.0 | Proposta documental | Primeira versão da política transversal de jurisdição, aquisição e utilização de informações. |

**Fim do documento.**
