# AGENTE FINANCEIRO

Sistema de inteligência financeira multiagente para pesquisar, coletar, validar e analisar mercados e produzir relatórios fundamentados em evidências.

## Escopo V1.0
Quatro domínios em paralelo: B3, mercados internacionais, macroeconomia e criptoativos. A camada institucional brasileira inclui conectores próprios para Banco Central do Brasil (BCB), Comissão de Valores Mobiliários (CVM) e B3.

## Princípios
- Fontes oficiais prioritárias; provedores licenciados como complemento; fontes secundárias apenas quando adequadas.
- Proveniência, temporalidade e qualidade registradas.
- Cálculos quantitativos executados por código determinístico e testável.
- Comunicação entre agentes por contratos estruturados e versionados.
- Falhas, divergências e dados ausentes explicitados; nunca inventados.
- V1.0 não envia ordens, não movimenta recursos e não opera contas de corretoras ou exchanges.
- Não serão utilizadas Skills; os agentes e módulos serão próprios do projeto.

## Arquitetura
Monólito modular com agentes especializados. A separação em serviços será considerada somente quando houver necessidade demonstrada. Consulte docs/ para arquitetura, roadmap, política de dados, segurança e contratos.

## Estado
Scaffold e documentação inicial. Este commit não implementa conectores, coleta, modelos analíticos, interface ou agendamento. O ambiente de implantação ainda não foi confirmado; Windows 11 + VS Code é uma opção proposta, não uma decisão registrada.

## Desenvolvimento
Python 3.12 ou superior, dentro da faixa de pyproject.toml. Crie ambiente virtual, instale com pip install -e ".[dev]" e execute pytest.

## Segurança
Nunca versionar credenciais, tokens, chaves privadas ou arquivos .env preenchidos. .env.example é apenas um modelo. Conectores começam com permissões de leitura.