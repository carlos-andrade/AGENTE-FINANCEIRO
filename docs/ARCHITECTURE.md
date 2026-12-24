# Arquitetura — AGENTE FINANCEIRO V1.0

## Objetivo
Plataforma de inteligência financeira para pesquisar, coletar dados, analisar mercados, avaliar riscos e produzir relatórios fundamentados em evidências.

## Estilo arquitetural
A primeira implementação será um monólito modular com agentes especializados. Os módulos compartilham contratos e infraestrutura, mas mantêm responsabilidades delimitadas. Microsserviços, filas distribuídas e execução em múltiplos servidores ficam fora do escopo inicial até que métricas justifiquem essa complexidade.

## Domínios simultâneos
- B3 — mercado brasileiro.
- Internacional — mercados e instrumentos globais.
- Macro — indicadores, bancos centrais e eventos econômicos.
- Cripto — ativos digitais, mercados e dados on-chain.

## Camada institucional brasileira
A pasta institutions/brazil separa conectores por instituição: bcb (Banco Central do Brasil), cvm (Comissão de Valores Mobiliários) e b3. A origem institucional não deve ser confundida com o agente consumidor. Dados do BCB podem alimentar o agente macro; dados da CVM podem alimentar análises de emissores e fundos; dados da B3 podem alimentar o agente brasileiro.

## Componentes lógicos
1. Interface.
2. Orquestrador.
3. Agentes de domínio.
4. Conectores institucionais e de provedores.
5. Camada de dados para payloads brutos, dados normalizados e metadados.
6. Analytics com cálculos determinísticos.
7. Risco.
8. Auditoria e proveniência.
9. Relatórios.

## Fluxo
Coleta → preservação do bruto → validação → normalização → armazenamento → cálculo → análise por agente → auditoria → relatório. Revisões e reprocessamentos devem manter histórico.

## Decisões ainda abertas
Ambiente de execução; provedores licenciados e orçamento; banco operacional definitivo; modelos de IA; frequências de coleta e SLAs; interface e agendamento.

## Restrições
A V1.0 não envia ordens, não movimenta recursos e não realiza operações em corretoras ou exchanges. Não serão utilizadas Skills.
