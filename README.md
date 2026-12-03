# Dashboard de churn para provedores

![Capa do projeto](docs/capa.png)

Indicadores de **churn, ativações e crescimento líquido** da base de um provedor de internet, com gráficos mensais, por cidade e por motivo de cancelamento. Também expõe uma **API JSON** para outros sistemas.

> Roda em **modo demonstração** por padrão: base fictícia de 6.000 contratos em 3 anos, com sazonalidade e churn maior na zona rural.

## Regras

| Indicador | Cálculo |
|---|---|
| Base inicial | contratos ativos no último dia do mês anterior ao período |
| Churn % | (cancelados + negativados no período) ÷ base inicial |
| Crescimento líquido | ativações − cancelados − negativados |
| Situação de acesso | bloqueio automático, manual, financeiro em atraso e aguardando assinatura (status do IXC) |

## Como rodar

```bash
pip install -r requirements.txt
python app.py        # http://127.0.0.1:8051
```

```
GET /api/indicadores?inicio=2026-11-01&fim=2026-11-30
```

Para usar com o IXC Provedor: `CHURN_MODO=ixc` e as variáveis `DB_*` no `.env` (usuário **somente leitura**). Plano e motivo de cancelamento variam entre instalações do IXC; complete `SQL_IXC` em `dados.py` com as colunas da sua base.

## Estrutura

- `metricas.py`: cálculo puro com pandas, testado em `tests/`
- `dados.py`: base fictícia ou leitura do IXC
- `app.py`: Dash + Plotly (tema escuro, paleta segura para daltonismo) e a rota Flask da API

## Autor

Paulo Vinicius Santana · Gerente de Suporte, NOC e N2 · MTCNA / MTCRE
[LinkedIn](https://www.linkedin.com/in/paulo-vinicius-santana)
