# ADENDO — JURISDIÇÃO, AQUISIÇÃO E USO DE DADOS NO AGENTE B3

**Projeto:** AGENTE FINANCEIRO  
**Documento:** `docs/B3_DATA_USE_POLICY_ADDENDUM.md`  
**Versão:** 1.0.0  
**Aplicação:** `docs/B3_AGENT_CONTRACTS.md`  
**Estado:** Proposta normativa para incorporação à próxima versão da especificação B3  
**Escopo:** V1.0 — somente leitura

---

## 1. Finalidade e precedência

Este adendo harmoniza a especificação do Agente B3 com a política transversal `docs/SOURCE_JURISDICTION_AND_DATA_USE_POLICY.md` e com a política geral `docs/DATA_POLICY.md`.

Até sua incorporação em uma nova versão integral de `B3_AGENT_CONTRACTS.md`, este documento deverá ser lido em conjunto com a especificação B3. Em caso de conflito estritamente relacionado à aquisição, consulta, coleta, armazenamento, processamento ou reutilização de dados, prevalece a regra deste adendo, sem alterar os contratos técnicos do Core.

Este adendo não declara que qualquer fonte, endpoint ou atividade específica já foi juridicamente avaliada.

## 2. Princípio de aquisição

Dados disponibilizados publicamente e sem cobrança são fontes candidatas legítimas para aquisição pelo agente. A ausência de provedor comercial contratado, API formal, licença comercial identificada ou autorização individual expressa não constitui, isoladamente, motivo suficiente para rejeitar uma fonte ou bloquear uma implementação.

A publicação obrigatória de informações por uma entidade e a possibilidade de reutilização dessas informações são questões distintas. A avaliação deve considerar a legislação aplicável e a atividade concreta pretendida, sem presumir proibição nem autorização irrestrita.

A B3 é a fonte institucional prioritária para informações de seu mercado. O agente poderá avaliar fontes oficiais, públicas primárias, fontes secundárias e provedores especializados, sem exclusividade automática de fornecedor.

## 3. Jurisdição e atividade concreta

A avaliação deverá identificar, quando pertinente e disponível:

- país e jurisdição da entidade que publica a informação;
- natureza da entidade e da informação;
- legislação aplicável à publicação e à atividade pretendida;
- local e contexto da coleta, processamento e armazenamento;
- finalidade do uso;
- operação concreta pretendida;
- direitos de terceiros e condições específicas que possam incidir.

A legislação da jurisdição da fonte é referência obrigatória, mas não será presumida como a única legislação potencialmente aplicável a todas as atividades do sistema.

As atividades devem ser avaliadas separadamente:

1. consulta manual ou automatizada;
2. coleta e cópia;
3. armazenamento e retenção;
4. normalização e transformação;
5. cálculo e análise interna;
6. exibição de resultados;
7. compartilhamento;
8. redistribuição de dados ou bases;
9. utilização em relatórios ou modelos.

Uma conclusão aplicável a uma dessas atividades não deverá ser automaticamente estendida às demais.

## 4. Avisos, termos e condições

Avisos genéricos, disclaimers, mensagens de rodapé ou declarações unilaterais de uma página são elementos informativos. Não constituem, isoladamente, prova conclusiva de proibição legal nem devem produzir bloqueio automático no código.

Termos de uso, contratos, licenças, limites e condições específicas devem ser registrados e avaliados conforme sua natureza, validade, alcance e compatibilidade com a legislação aplicável. Não presumir que todo aviso seja contrato válido; tampouco presumir que a natureza pública do dado invalide qualquer condição juridicamente aplicável.

A ausência de licença comercial identificada ou de documentação completa não equivale automaticamente a ilegalidade. Quando existir dúvida material e concreta sobre uma atividade, registrar a incerteza e limitar a conclusão ao ponto não esclarecido, sem converter uma dúvida genérica em proibição de todo o acesso ou processamento.

## 5. Acesso legítimo e segurança técnica

A política não autoriza:

- acessar contas, áreas ou recursos sem autorização necessária;
- contornar autenticação ou mecanismos de segurança;
- explorar vulnerabilidades;
- utilizar credenciais de terceiros sem autorização;
- ocultar identidade para superar controles de segurança;
- provocar carga abusiva, indisponibilidade ou degradação de serviços;
- violar restrições legais aplicáveis.

A inexistência de API não significa, por si só, que a informação não possa ser consultada ou coletada por outro mecanismo tecnicamente disponível e juridicamente legítimo.

Limites técnicos devem ser avaliados em seu contexto. Não transformar automaticamente qualquer limite operacional ou mensagem de erro em proibição jurídica geral; não contornar controles de segurança ou restrições legais concretas.

## 6. Regras substitutivas para a especificação B3

As referências abaixo identificam as regras da versão 0.3.0 que devem ser interpretadas ou substituídas na próxima versão integral.

### 6.1 Seção 2.1 — Universo operacional

Onde consta “conforme disponibilidade e autorização”, interpretar como “conforme disponibilidade de informação e viabilidade técnica e jurídica das atividades concretas de aquisição e uso”.

A cobertura-alvo continua sendo o mercado completo da B3, com implementação progressiva. A expressão não cria requisito universal de licença comercial ou autorização individual.

### 6.2 Seção 2.2 — Implementação progressiva

O critério “Licença e permissões avaliadas” deverá ser substituído por:

- legislação aplicável às atividades concretas identificada e avaliada na medida pertinente;
- condições específicas de acesso e uso identificadas quando existentes e relevantes;
- segurança e legitimidade do mecanismo de acesso verificadas.

A categoria também deverá possuir fonte identificada, contrato de consulta, identificação de instrumentos, modelo de dados, qualidade, evidência, proveniência e testes. A avaliação jurídica não substitui os requisitos técnicos.

### 6.3 Seção 3 — Princípios obrigatórios

A regra genérica “Nenhuma coleta que viole controles técnicos ou contratuais das fontes” deverá ser interpretada de acordo com a seção 5 deste adendo: não contornar autenticação, segurança, autorização necessária ou restrição legal concreta. A existência de aviso genérico ou de condição não avaliada não equivale automaticamente a uma violação comprovada.

### 6.4 Seção 4.3 — Fronteiras

Onde consta “fontes externas autorizadas”, utilizar “fontes e mecanismos de acesso tecnicamente disponíveis e legitimamente utilizáveis, observada a legislação aplicável e as condições específicas pertinentes”.

### 6.5 Seção 6.1 — SourceReference

A identificação de uma fonte não comprova, por si só, que toda operação sobre qualquer dado dessa fonte seja permitida. Da mesma forma, a ausência de licença comercial ou de termo específico identificado não cria, isoladamente, proibição automática.

`SourceReference` permanece um registro de identidade e classificação da fonte; não deverá ser transformado em mecanismo genérico de bloqueio jurídico.

### 6.6 Seção 8.2 — Resolução de identidade

Onde consta “Consultar fontes autorizadas”, utilizar “Consultar fontes e mecanismos legitimamente acessíveis para a atividade pretendida, observada a legislação aplicável”.

As regras de evidência, completude de busca e resolução conservadora permanecem inalteradas.

### 6.7 Seção 17 — Hierarquia de fontes e conformidade

A hierarquia deverá ser:

1. Fontes oficiais e institucionais.
2. Fontes públicas primárias e secundárias pertinentes.
3. Provedores comerciais ou especializados.
4. Outras fontes cuja origem e metodologia possam ser avaliadas.

Provedores licenciados são opções relevantes, mas não constituem requisito universal quando houver fonte pública adequada e legitimamente acessível.

A avaliação anterior à implementação de um conector deverá considerar, conforme a atividade concreta: disponibilidade, legislação aplicável, mecanismo de acesso, autenticação, segurança, condições específicas, limites técnicos, atribuição, retenção, armazenamento, compartilhamento e redistribuição.

A afirmação de que informação pública não implica autorização irrestrita permanece válida, mas deve ser acompanhada da regra complementar: a natureza pública e gratuita da informação também não implica proibição de coleta ou uso. A conclusão depende da legislação e da atividade concreta.

Não contornar autenticação, autorização necessária, mecanismos de segurança ou restrições legais. Não converter avisos genéricos em bloqueios automáticos.

Fontes alternativas poderão complementar a fonte oficial quando sua origem, metodologia, temporalidade, qualidade e proveniência forem preservadas. A existência ou não de licença comercial não deve ser usada como único critério de seleção.

### 6.8 Seção 19 — Advertências

`B3_SOURCE_UNAUTHORIZED` deverá ser reservado a situações em que exista fundamento concreto para concluir que o acesso necessário não está autorizado.

`B3_LICENSE_UNVERIFIED` não deverá ser utilizado como bloqueio genérico para toda fonte pública sem licença comercial identificada. Se mantido, deverá descrever estritamente a ausência de informação sobre licença quando essa informação for material para a atividade avaliada. A advertência não equivale a uma conclusão de ilegalidade.

Quando necessário, poderão ser utilizadas advertências específicas de avaliação pendente ou condição não esclarecida, sem bloquear automaticamente operações que não dependam daquela condição.

### 6.9 Seção 22 — Segurança

Manter integralmente os requisitos de somente leitura, proteção de credenciais, validação de parâmetros, tratamento seguro de respostas e prevenção de exposição de dados sensíveis.

As expressões genéricas “Respeito aos limites das fontes” e “Respeito às licenças” deverão ser interpretadas conforme a legislação aplicável, a natureza e validade das condições específicas e a atividade concreta.

A vedação de contornar controles deverá especificar autenticação, autorização necessária, mecanismos de segurança e restrições legais concretas. Não deverá ser interpretada como proibição automática de consultar informação pública por não existir API ou licença comercial.

### 6.10 Seções 25 e 26 — Fases e pendências

Na Fase 2, substituir “Selecionar fonte autorizada” por “Selecionar fonte e mecanismo de acesso tecnicamente adequados e legitimamente utilizáveis para a atividade pretendida”.

Substituir “A escolha de fonte dependerá de verificação de acesso e licença” por “A escolha de fonte dependerá de avaliação da legislação aplicável, da legitimidade do mecanismo de acesso e das condições específicas pertinentes à atividade”.

Na tabela de pendências, substituir “Verificação de licenças” por “Avaliação da legislação e das condições aplicáveis às atividades concretas de aquisição e uso”.

## 7. Separação entre conformidade, qualidade e proveniência

A conformidade jurídica, a qualidade dos dados e a proveniência são dimensões independentes.

- **Conformidade:** avalia a legitimidade da atividade concreta de acesso e uso.
- **Qualidade:** avalia integridade, consistência, completude, precisão e adequação dos dados.
- **Proveniência:** registra origem, publicação, coleta, transformações e cadeia de evidências.

Uma fonte pública não é automaticamente confiável. Uma fonte confiável não é automaticamente adequada a toda finalidade. Uma avaliação jurídica favorável não comprova qualidade. Uma validação estrutural não comprova legitimidade jurídica.

Nenhuma dessas dimensões deverá ser utilizada como substituta das demais.

## 8. Requisitos de implementação

A política deverá orientar o agente e os adaptadores sem criar bloqueios genéricos baseados exclusivamente em:

- ausência de provedor comercial;
- ausência de licença comercial identificada;
- ausência de API formal;
- aviso ou disclaimer genérico;
- ausência de autorização individual não exigida pela legislação aplicável.

Uma restrição operacional deverá estar associada a um fundamento identificável, à atividade afetada e ao escopo da restrição. Quando a informação for insuficiente, registrar a incerteza e sua consequência específica.

A política não exige que o agente produza parecer jurídico automatizado. Exige que não transforme pressupostos não verificados em proibições ou permissões absolutas.

## 9. Limites preservados

Este adendo não altera:

- contratos Pydantic do Core;
- `TaskRequest`, `TaskResult` ou `DataReference`;
- identidade de instrumentos e regras de resolução;
- roteamento explícito do orquestrador;
- exigências de evidência e proveniência;
- validações de qualidade e temporalidade;
- universo-alvo completo da B3 com implementação progressiva;
- restrição de somente leitura da V1.0;
- proibição de envio de ordens, movimentação financeira ou operação de contas.

Este adendo também não declara que qualquer conector, fonte ou atividade esteja implementado, testado ou juridicamente validado.

## 10. Controle de versão e incorporação

Na próxima revisão integral de `docs/B3_AGENT_CONTRACTS.md`:

1. Incorporar as regras deste adendo diretamente nas seções correspondentes.
2. Remover as redações contraditórias da versão anterior.
3. Referenciar `docs/SOURCE_JURISDICTION_AND_DATA_USE_POLICY.md`.
4. Referenciar `docs/DATA_POLICY.md`.
5. Atualizar versão, histórico e estado documental.
6. Manter a distinção entre requisitos, propostas, implementação e testes.

**Fim do documento.**
