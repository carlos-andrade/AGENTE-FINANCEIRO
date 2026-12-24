# Contratos entre Agentes — proposta inicial

## Objetivo
Padronizar a comunicação entre orquestrador, agentes de domínio, conectores, analytics, risco e auditoria. Esta documentação define requisitos conceituais; os modelos Pydantic executáveis serão implementados nas Fases 0 e 1.

## Envelope mínimo de tarefa
- contract_version: versão do contrato.
- task_id: identificador único.
- parent_task_id: tarefa de origem, quando houver.
- agent_id: agente responsável.
- domain: b3, international, macro ou crypto.
- task_type: tipo de trabalho solicitado.
- requested_at: instante de solicitação em UTC.
- parameters: parâmetros validados.
- constraints: limites, período e escopo.

## Envelope mínimo de resultado
- contract_version e task_id.
- agent_id e domain.
- status: success, partial, failed ou rejected.
- generated_at: instante de geração em UTC.
- data_as_of: referência temporal dos dados.
- sources: fontes e identificadores de origem.
- result: conteúdo estruturado e tipado.
- warnings: limitações, lacunas e divergências.
- evidence: referências que sustentam as conclusões.

## Regras
1. Não usar texto livre como único formato de integração.
2. Rejeitar versões incompatíveis ou payloads inválidos.
3. Diferenciar falha, ausência de dados e resultado parcial.
4. Propagar proveniência e temporalidade em todas as etapas.
5. Não converter inferência em fato observado.
6. Cálculos devem incluir metodologia, parâmetros e versão do código.
7. Resultados devem ser auditáveis e reproduzíveis sempre que possível.

Exemplo documental: um resultado pode conter contract_version, task_id, agent_id, domain, status, generated_at, data_as_of, sources, result, warnings e evidence. Não representa coleta real.
