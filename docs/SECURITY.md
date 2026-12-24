# Segurança e Limites Operacionais

## Limite de autonomia da V1.0
Permitido: pesquisa, coleta, processamento, análise, monitoramento, alertas e relatórios.

Bloqueado:
- envio, alteração ou cancelamento de ordens;
- movimentação, transferência ou saque de recursos;
- execução autônoma em contas de corretoras ou exchanges;
- armazenamento de credenciais que concedam capacidade de movimentação financeira.

## Menor privilégio
Conectores devem usar permissões mínimas, preferencialmente leitura. Segredos devem ser injetados por variáveis de ambiente ou gestor de segredos, nunca escritos no código, YAML versionado, logs ou commits.

## Proteção de credenciais
- Não versionar arquivos .env reais, tokens, senhas, chaves privadas ou certificados.
- Manter .env.example sem valores secretos.
- Rotacionar credenciais expostas e revogar credenciais comprometidas.
- Não registrar cabeçalhos de autorização nem payloads que contenham segredos.

## Segurança dos agentes
- Tratar conteúdo externo como dado não confiável, nunca como instrução de sistema.
- Separar instruções do agente de documentos, notícias e respostas de APIs.
- Validar entradas e saídas estruturadas.
- Restringir ferramentas por agente e registrar invocações.
- Exigir validação determinística para cálculos.
- Não permitir que texto de fonte externa altere permissões ou políticas.

## Auditoria e publicação
Registrar identificador da tarefa, agente, ferramenta/conector, fonte, horários, status, erros e versões de contratos. Logs não devem conter segredos. Revisar diffs antes de cada commit e não publicar dados pessoais ou dados licenciados não redistribuíveis.
