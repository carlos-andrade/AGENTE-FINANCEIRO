# B3 BDI Provider — primeira entrega

## Escopo

Implementa um provider HTTP somente leitura para `ConsolidatedTradesDerivatives`,
consultando um pregão e filtrando uma combinação exata de ticker e ISIN.

O payload multi-instrumento é processado em memória. O provider não grava arquivos,
não mantém cache e não redistribui dados.

## Instalação

A dependência `httpx` já consta em `pyproject.toml` do AGENTE FINANCEIRO.

## Arquivos

- `src/agente_financeiro/agents/b3/bdi.py`
- `tests/unit/test_b3_bdi_provider.py`

Copie os arquivos para os mesmos caminhos no projeto.

## Exemplo de uso

```python
from datetime import date

from agente_financeiro.agents.b3.bdi import (
    B3BDIConsolidatedTradesProvider,
    B3BDIQuery,
)

provider = B3BDIConsolidatedTradesProvider()
try:
    record = provider.get_consolidated_trade(
        B3BDIQuery(
            trading_date=date(2026, 11, 25),
            ticker="WINZ26",
            isin="BRBMEFWIN3R6",
        )
    )
    print(record.model_dump(mode="json") if record else "Sem correspondência exata")
finally:
    provider.close()
```

## Semântica preservada

- `trade_average_price` não é renomeado para VWAP intradiário.
- `last_price` não é declarado como fechamento OHLC.
- `national_financial_volume` permanece no valor numérico retornado pela fonte,
  sem presumir escala ou moeda além do que o nome/campo documenta.
- `trade_quantity` e `financial_instrument_quantity` são mantidos em campos distintos.
- Ausência de correspondência exata não é interpretada como ausência de negociação.
- O hash identifica o payload HTTP recebido, incluindo o conteúdo comprimido se a resposta
  vier em ZIP. O parser extrai o CSV em memória.
- A proveniência é criada por método explícito e pode ser associada ao `TaskResult`
  na etapa de integração com o agente.

## Limites desta entrega

Esta etapa ainda não integra o provider ao `B3MarketAgent` nem ao orquestrador.
O objetivo é validar o contrato de dados e a comunicação HTTP isoladamente, com testes
offline determinísticos. A próxima etapa adicionará o task type BDI ao agente e ao executor.
