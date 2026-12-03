"""Carrega a tabela de contratos: fictícia (padrão) ou do IXC Provedor."""
from __future__ import annotations

import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

CIDADES = {"Centro": 0.30, "Jardim América": 0.22, "Vila Nova": 0.18, "Setor Norte": 0.15,
           "Parque das Águas": 0.10, "Zona Rural": 0.05}
PLANOS = {"300 Mega": 0.35, "500 Mega": 0.40, "1 Giga": 0.25}
MOTIVOS = {"Mudança de endereço": 0.28, "Preço": 0.22, "Instabilidade": 0.18, "Foi para concorrente": 0.16,
           "Problema financeiro": 0.10, "Outros": 0.06}


def demo(contratos: int = 6000, semente: int = 3, hoje: date | None = None) -> pd.DataFrame:
    """Base fictícia de ~3 anos com sazonalidade e churn maior na zona rural."""
    rng = np.random.default_rng(semente)
    hoje = pd.Timestamp(hoje or date.today())
    inicio = hoje - pd.Timedelta(days=3 * 365)
    escolha = lambda d, n: rng.choice(list(d), size=n, p=list(d.values()))

    ativacao = inicio + pd.to_timedelta(rng.integers(0, 3 * 365, contratos), unit="D")
    cidade = escolha(CIDADES, contratos)
    plano = escolha(PLANOS, contratos)
    risco = 0.0011 * np.where(cidade == "Zona Rural", 2.2, 1.0) * np.where(plano == "300 Mega", 1.4, 1.0)
    dias_ate_sair = rng.exponential(1 / risco)
    saida = ativacao + pd.to_timedelta(dias_ate_sair.astype(int), unit="D")
    saiu = saida <= hoje
    negativou = saiu & (rng.random(contratos) < 0.25)
    cancelou = saiu & ~negativou

    df = pd.DataFrame({
        "ativacao": ativacao,
        "cancelamento": pd.Series(saida).where(cancelou),
        "negativacao": pd.Series(saida).where(negativou),
        "cidade": cidade,
        "plano": plano,
        "motivo_cancelamento": pd.Series(escolha(MOTIVOS, contratos)).where(cancelou),
        "status_acesso": rng.choice(["A", "CA", "CM", "FA", "AA"], size=contratos, p=[0.86, 0.06, 0.02, 0.05, 0.01]),
    })
    return df


SQL_IXC = """
    SELECT cc.data_ativacao AS ativacao,
           NULLIF(cc.data_cancelamento, '0000-00-00') AS cancelamento,
           NULLIF(cc.data_negativacao, '0000-00-00') AS negativacao,
           cid.nome AS cidade, cc.status_internet AS status_acesso
      FROM cliente_contrato cc
      JOIN cliente c ON c.id = cc.id_cliente
      LEFT JOIN cidade cid ON cid.id = c.cidade
     WHERE c.tipo_pessoa = 'F' AND cc.data_ativacao IS NOT NULL
"""


def ixc() -> pd.DataFrame:
    """Lê os contratos do IXC Provedor. Use um usuário MySQL somente leitura.

    Plano e motivo de cancelamento variam de base para base no IXC; complete o SQL
    com as colunas da sua instalação para preencher esses gráficos.
    """
    import pymysql

    conn = pymysql.connect(host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "3306")),
                           user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
                           database=os.getenv("DB_NAME", "ixcprovedor"), charset="utf8mb4")
    try:
        df = pd.read_sql(SQL_IXC, conn)
    finally:
        conn.close()
    for col in ("ativacao", "cancelamento", "negativacao"):
        df[col] = pd.to_datetime(df[col], errors="coerce")
    for col in ("plano", "motivo_cancelamento"):
        if col not in df:
            df[col] = None
    return df


def carregar() -> pd.DataFrame:
    return ixc() if os.getenv("CHURN_MODO", "demo") == "ixc" else demo()


def mes_atual(hoje: date | None = None) -> tuple[date, date]:
    hoje = hoje or date.today()
    return hoje.replace(day=1), hoje


def mes_anterior(hoje: date | None = None) -> tuple[date, date]:
    fim = (hoje or date.today()).replace(day=1) - timedelta(days=1)
    return fim.replace(day=1), fim
