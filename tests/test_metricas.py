import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
import dados  # noqa: E402
import metricas  # noqa: E402

T = pd.Timestamp
NAT = pd.NaT


def base():
    return pd.DataFrame({
        "ativacao":     [T("2026-01-10"), T("2026-02-01"), T("2026-03-05"), T("2026-11-03"), T("2026-05-01")],
        "cancelamento": [NAT,             T("2026-11-15"), NAT,             NAT,             T("2026-10-20")],
        "negativacao":  [NAT,             NAT,             T("2026-11-20"), NAT,             NAT],
        "cidade": ["A", "A", "B", "B", "A"], "plano": ["x"] * 5,
        "motivo_cancelamento": [None, "Preço", None, None, "Mudança"],
        "status_acesso": ["A", "A", "FA", "A", "A"],
    })


def test_indicadores_do_mes():
    i = metricas.indicadores(base(), date(2026, 11, 1), date(2026, 11, 30))
    # Em 31/10: contratos 1, 2 e 3 ativos (o 5 cancelou em 20/10)
    assert i.base_inicial == 3
    assert (i.ativacoes, i.cancelados, i.negativados) == (1, 1, 1)
    assert i.churn_pct == 66.67
    assert i.crescimento_liquido == -1


def test_status_de_acesso_conta_so_quem_esta_ativo():
    i = metricas.indicadores(base(), date(2026, 11, 1), date(2026, 11, 30))
    assert i.financeiro_atraso == 0  # o contrato FA foi negativado


def test_motivos_e_grupos():
    df = base()
    assert metricas.motivos(df, date(2026, 11, 1), date(2026, 11, 30)).to_dict() == {"Preço": 1}
    g = metricas.churn_por_grupo(df, date(2026, 11, 1), date(2026, 11, 30), "cidade")
    assert set(g["cidade"]) == {"A", "B"}


def test_base_demo_tem_churn_realista():
    df = dados.demo(hoje=date(2026, 12, 1))
    i = metricas.indicadores(df, date(2026, 11, 1), date(2026, 11, 30))
    assert i.base_inicial > 1000
    assert 0.5 < i.churn_pct < 8
