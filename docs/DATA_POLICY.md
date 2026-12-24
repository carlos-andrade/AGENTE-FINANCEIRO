# Política de Dados e Fontes

## Hierarquia
1. Fontes oficiais: bolsas, bancos centrais, reguladores, governos e entidades responsáveis pelo dado.
2. Provedores licenciados: complemento para cobertura, histórico, consolidação ou distribuição.
3. Fontes públicas secundárias: contextualização ou conferência, após avaliação de adequação.

A hierarquia não dispensa avaliação de qualidade, metodologia, licença, custo, disponibilidade e termos de uso.

## Fontes institucionais brasileiras

### Banco Central do Brasil (BCB)
Portal institucional: https://www.bcb.gov.br/
Dados abertos: https://dadosabertos.bcb.gov.br/
Candidatos: séries temporais, estatísticas monetárias e de crédito, câmbio e informações de política monetária. Séries, unidades, frequência, revisões e endpoints serão documentados por conector.

### Comissão de Valores Mobiliários (CVM)
Portal institucional: https://www.gov.br/cvm/pt-br
Dados: https://dados.cvm.gov.br/
Candidatos: dados públicos de companhias abertas, fundos, demonstrações financeiras e documentos regulatórios. Registrar emissor/fundo, tipo documental, período de referência, divulgação e versão quando disponíveis.

### B3
Portal institucional: https://www.b3.com.br/
Candidatos: instrumentos, cotações, negócios, índices, derivativos e dados históricos. Acesso, distribuição, histórico e uso deverão respeitar contratos e condições da B3.

## Outras fontes candidatas
Internacional e macro: Federal Reserve, ECB, SEC, FRED e Eurostat, além de bolsas e órgãos oficiais relevantes por jurisdição.

Cripto: documentação oficial de protocolos, dados públicos verificáveis de blockchain e APIs oficiais de exchanges ou provedores, após revisão de termos e limites.

## Metadados mínimos
Identificador do instrumento ou série; fonte e identificador original; valor e unidade; moeda; período de referência; instante de publicação; instante de coleta; fuso horário; frequência e metodologia; qualidade e validação; versão/revisão; licença ou condição de uso conhecida.

## Temporalidade e qualidade
Distinguir data de referência, divulgação e coleta. Armazenar instantes técnicos em UTC e preservar o fuso original quando relevante. Revisões não devem sobrescrever silenciosamente versões anteriores. Validar esquema, tipos, unidades, intervalos plausíveis, duplicatas, lacunas, continuidade temporal e consistência entre fontes. Ausência de dado não equivale a zero. Estimativas e imputações devem ser explicitamente identificadas.

## Conformidade
Antes de implementar um conector, revisar termos de uso, licença, limites de requisição, atribuição, redistribuição, retenção e autenticação. Não contornar controles de acesso.
