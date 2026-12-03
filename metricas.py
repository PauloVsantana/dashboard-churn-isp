"""Cálculo dos indicadores de churn a partir de uma tabela de contratos.

Colunas esperadas (uma linha por contrato):
  ativacao, cancelamento, negativacao  -> datas (NaT quando não houve)
  cidade, plano, motivo_cancelamento   -> texto
  status_acesso -> 'A' ativo | 'CA' bloqueio automático | 'CM' bloqueio manual
                   'FA' financeiro em atraso | 'AA' aguardando assinatura

Regras (iguais às usadas no dia a dia do provedor):
  base inicial = contratos ativos no último dia do mês anterior ao período
  churn %      = (cancelados + negativados no período) / base inicial
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta

import pandas as pd

STATUS_ACESSO = {"CA": "Bloqueio automático", "CM": "Bloqueio manual",
                 "FA": "Financeiro em atraso", "AA": "Aguardando assinatura"}


@dataclass
class Indicadores:
    base_inicial: int
    ativacoes: int
    cancelados: int
    negativados: int
    churn_pct: float
    crescimento_liquido: int
    bloqueio_auto: int
    bloqueio_manual: int
    financeiro_atraso: int
    aguardando_assinatura: int

    def dict(self) -> dict:
        return asdict(self)


def _ativos_em(df: pd.DataFrame, dia: pd.Timestamp) -> pd.Series:
    saiu = lambda col: df[col].notna() & (df[col] <= dia)
    return (df["ativacao"] <= dia) & ~saiu("cancelamento") & ~saiu("negativacao")


def indicadores(df: pd.DataFrame, inicio: date, fim: date) -> Indicadores:
    ini, fim_ts = pd.Timestamp(inicio), pd.Timestamp(fim)
    vespera = pd.Timestamp(inicio.replace(day=1) - timedelta(days=1))
    no_periodo = lambda col: df[col].between(ini, fim_ts)

    base = int(_ativos_em(df, vespera).sum())
    ativacoes = int(no_periodo("ativacao").sum())
    cancelados = int(no_periodo("cancelamento").sum())
    negativados = int(no_periodo("negativacao").sum())
    status = df.loc[_ativos_em(df, fim_ts), "status_acesso"].value_counts()
    return Indicadores(
        base_inicial=base,
        ativacoes=ativacoes,
        cancelados=cancelados,
        negativados=negativados,
        churn_pct=round((cancelados + negativados) / base * 100, 2) if base else 0.0,
        crescimento_liquido=ativacoes - cancelados - negativados,
        bloqueio_auto=int(status.get("CA", 0)),
        bloqueio_manual=int(status.get("CM", 0)),
        financeiro_atraso=int(status.get("FA", 0)),
        aguardando_assinatura=int(status.get("AA", 0)),
    )


def serie_mensal(df: pd.DataFrame, meses: int = 12, ate: date | None = None) -> pd.DataFrame:
    """Ativações, saídas e churn % de cada mês."""
    ate = pd.Timestamp(ate or date.today())
    linhas = []
    for p in pd.period_range(end=ate.to_period("M"), periods=meses, freq="M"):
        i = indicadores(df, p.start_time.date(), min(p.end_time, ate).date())
        linhas.append({"mes": p.strftime("%m/%Y"), "ativacoes": i.ativacoes,
                       "saidas": i.cancelados + i.negativados, "churn_pct": i.churn_pct})
    return pd.DataFrame(linhas)


def churn_por_grupo(df: pd.DataFrame, inicio: date, fim: date, coluna: str) -> pd.DataFrame:
    """Churn % por cidade ou por plano no período."""
    linhas = []
    for nome, grupo in df.groupby(coluna):
        i = indicadores(grupo, inicio, fim)
        linhas.append({coluna: nome, "base": i.base_inicial, "saidas": i.cancelados + i.negativados,
                       "churn_pct": i.churn_pct})
    return pd.DataFrame(linhas).sort_values("churn_pct", ascending=False)


def motivos(df: pd.DataFrame, inicio: date, fim: date) -> pd.Series:
    sel = df["cancelamento"].between(pd.Timestamp(inicio), pd.Timestamp(fim))
    return df.loc[sel, "motivo_cancelamento"].fillna("Não informado").value_counts()
