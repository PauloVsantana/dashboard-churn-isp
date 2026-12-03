"""Dashboard de churn para provedores de internet.

Rode:  python app.py  → http://127.0.0.1:8051
API:   GET /api/indicadores?inicio=2026-11-01&fim=2026-11-30
"""
from __future__ import annotations

import os
from datetime import date

import dash_bootstrap_components as dbc
import plotly.graph_objects as go
from dash import Dash, Input, Output, dcc, html
from dotenv import load_dotenv
from flask import jsonify, request

import dados
import metricas

load_dotenv()
DF = dados.carregar()

# Paleta (modo escuro) validada para daltonismo; uma cor por entidade, sempre a mesma
AZUL, LARANJA = "#338ced", "#e76624"
TEXTO, TEXTO_FRACO, GRADE, FUNDO = "#efefef", "#9c9c9c", "#3a3a3a", "#222222"

app = Dash(__name__, external_stylesheets=[dbc.themes.DARKLY, dbc.icons.BOOTSTRAP], title="Churn do provedor")
server = app.server


@server.get("/api/indicadores")
def api_indicadores():
    try:
        inicio = date.fromisoformat(request.args["inicio"])
        fim = date.fromisoformat(request.args["fim"])
    except (KeyError, ValueError):
        return jsonify({"erro": "Informe inicio e fim no formato AAAA-MM-DD"}), 400
    if fim < inicio:
        return jsonify({"erro": "fim antes do início"}), 400
    return jsonify(metricas.indicadores(DF, inicio, fim).dict())


def estilo(fig: go.Figure, titulo: str) -> go.Figure:
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=15, color=TEXTO), x=0, xanchor="left"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXTO_FRACO, family="system-ui, sans-serif"),
        margin=dict(l=10, r=10, t=50, b=10), hoverlabel=dict(bgcolor="#2b2b2b", font_color=TEXTO),
        legend=dict(orientation="h", y=1.12, x=1, xanchor="right"), bargap=0.35,
    )
    fig.update_xaxes(showgrid=False, linecolor=GRADE)
    fig.update_yaxes(gridcolor=GRADE, zeroline=False)
    return fig


def tile(titulo, valor, detalhe="", icone="bi-graph-up", destaque=False):
    return dbc.Col(dbc.Card(dbc.CardBody([
        html.Div([html.I(className=f"bi {icone} me-2"), titulo], className="small text-muted"),
        html.H2(valor, className="mb-0 fw-semibold" + (" text-warning" if destaque else "")),
        html.Div(detalhe, className="small text-muted"),
    ]), className="h-100"), lg=2, md=4, sm=6, className="mb-3")


inicio_padrao, fim_padrao = dados.mes_anterior()  # último mês fechado
app.layout = dbc.Container([
    dbc.Row([
        dbc.Col(html.H3([html.I(className="bi bi-activity me-2"), "Churn do provedor"]), md=7),
        dbc.Col(dcc.DatePickerRange(id="periodo", start_date=inicio_padrao, end_date=fim_padrao,
                                    display_format="DD/MM/YYYY", first_day_of_week=0), md=5,
                className="text-md-end"),
    ], className="my-3 align-items-center"),
    html.Div(id="tiles"),
    dbc.Row([
        dbc.Col(dbc.Card(dcc.Graph(id="g-mensal", config={"displayModeBar": False})), lg=8, className="mb-3"),
        dbc.Col(dbc.Card(dcc.Graph(id="g-churn", config={"displayModeBar": False})), lg=4, className="mb-3"),
    ]),
    dbc.Row([
        dbc.Col(dbc.Card(dcc.Graph(id="g-cidade", config={"displayModeBar": False})), lg=6, className="mb-3"),
        dbc.Col(dbc.Card(dcc.Graph(id="g-motivos", config={"displayModeBar": False})), lg=6, className="mb-3"),
    ]),
    html.Div(id="acesso"),
    html.Footer("Base fictícia no modo demonstração." if os.getenv("CHURN_MODO", "demo") == "demo" else "",
                className="text-muted small my-4"),
], fluid=True)


@app.callback(
    Output("tiles", "children"), Output("g-mensal", "figure"), Output("g-churn", "figure"),
    Output("g-cidade", "figure"), Output("g-motivos", "figure"), Output("acesso", "children"),
    Input("periodo", "start_date"), Input("periodo", "end_date"),
)
def atualizar(ini, fim):
    ini, fim = date.fromisoformat(ini[:10]), date.fromisoformat(fim[:10])
    i = metricas.indicadores(DF, ini, fim)
    n = lambda v: f"{v:,}".replace(",", ".")

    tiles = dbc.Row([
        tile("Base inicial", n(i.base_inicial), "ativos no fim do mês anterior", "bi-people"),
        tile("Ativações", n(i.ativacoes), "no período", "bi-plus-circle"),
        tile("Cancelados", n(i.cancelados), "no período", "bi-x-circle"),
        tile("Negativados", n(i.negativados), "no período", "bi-exclamation-circle"),
        tile("Churn", f"{i.churn_pct:.2f}%".replace(".", ","), "(cancelados + negativados) ÷ base",
             "bi-arrow-down-right", destaque=True),
        tile("Crescimento líquido", ("+" if i.crescimento_liquido >= 0 else "") + n(i.crescimento_liquido),
             "ativações − saídas", "bi-arrow-up-right"),
    ])

    serie = metricas.serie_mensal(DF, 12, fim)
    mensal = go.Figure([
        go.Bar(name="Ativações", x=serie["mes"], y=serie["ativacoes"], marker_color=AZUL,
               hovertemplate="%{x}<br>Ativações: %{y}<extra></extra>"),
        go.Bar(name="Saídas", x=serie["mes"], y=serie["saidas"], marker_color=LARANJA,
               hovertemplate="%{x}<br>Saídas: %{y}<extra></extra>"),
    ])
    mensal.update_traces(marker_line_width=0)
    estilo(mensal, "Ativações × saídas por mês").update_layout(barmode="group", bargroupgap=0.08)

    churn = go.Figure(go.Scatter(x=serie["mes"], y=serie["churn_pct"], mode="lines+markers",
                                 line=dict(color=LARANJA, width=2), marker=dict(size=8),
                                 hovertemplate="%{x}<br>Churn: %{y:.2f}%<extra></extra>"))
    estilo(churn, "Churn % mensal").update_yaxes(ticksuffix="%", rangemode="tozero")

    cid = metricas.churn_por_grupo(DF, ini, fim, "cidade").sort_values("churn_pct")
    cidade = go.Figure(go.Bar(
        x=cid["churn_pct"], y=cid["cidade"], orientation="h", marker_color=LARANJA,
        text=[f"{v:.2f}%" for v in cid["churn_pct"]], textposition="outside", textfont_color=TEXTO_FRACO,
        customdata=cid[["base", "saidas"]],
        hovertemplate="%{y}<br>Churn: %{x:.2f}%<br>Saídas: %{customdata[1]} de %{customdata[0]}<extra></extra>",
    ))
    estilo(cidade, "Churn por cidade no período").update_xaxes(ticksuffix="%", showgrid=True, gridcolor=GRADE)

    mot = metricas.motivos(DF, ini, fim).sort_values()
    motivos = go.Figure(go.Bar(x=mot.values, y=mot.index, orientation="h", marker_color=AZUL,
                               text=mot.values, textposition="outside", textfont_color=TEXTO_FRACO,
                               hovertemplate="%{y}: %{x} cancelamento(s)<extra></extra>"))
    estilo(motivos, "Motivos de cancelamento no período")
    if mot.empty:
        motivos.add_annotation(text="Sem motivos registrados", showarrow=False, font_color=TEXTO_FRACO)

    acesso = dbc.Card(dbc.CardBody([
        html.Div("Situação de acesso da base hoje", className="small text-muted mb-2"),
        dbc.Row([
            dbc.Col([html.I(className="bi bi-lock me-1"), f"Bloqueio automático: {n(i.bloqueio_auto)}"], md=3),
            dbc.Col([html.I(className="bi bi-person-lock me-1"), f"Bloqueio manual: {n(i.bloqueio_manual)}"], md=3),
            dbc.Col([html.I(className="bi bi-cash-coin me-1"), f"Financeiro em atraso: {n(i.financeiro_atraso)}"], md=3),
            dbc.Col([html.I(className="bi bi-pen me-1"), f"Aguardando assinatura: {n(i.aguardando_assinatura)}"], md=3),
        ]),
    ]))
    return tiles, mensal, churn, cidade, motivos, acesso


if __name__ == "__main__":
    app.run(debug=os.getenv("DEBUG") == "1", host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8051")))
