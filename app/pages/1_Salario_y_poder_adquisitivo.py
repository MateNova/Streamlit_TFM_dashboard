import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.app_state import sidebar_controls
from src.utils_fmt import (
    pct_change_safe,
    base100_series,
    format_es_number,
    format_es_int,
    format_date_yyyy_mm,
)
from src.ui_cards import inject_kpi_cards_css, kpi_card_html, render_kpi_cards

# -----------------------------
# Page
# -----------------------------
st.set_page_config(page_title="1 Salario y poder adquisitivo", layout="wide")
st.title("1) Salario y poder adquisitivo: COP vs USD (impacto TRM)")

df, _ = sidebar_controls(default_source="pkl", allow_asset_select=False)

# Validaciones mínimas
required_cols = {"date", "smlv_cop", "trm_cop"}
missing = required_cols - set(df.columns)
if missing:
    st.error(f"Faltan columnas en el dataset: {sorted(list(missing))}")
    st.stop()

df = df.copy()
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date").reset_index(drop=True)

# -----------------------------
# Variables derivadas
# -----------------------------
df["smlv_usd"] = (
    pd.to_numeric(df["smlv_cop"], errors="coerce")
    / pd.to_numeric(df["trm_cop"], errors="coerce")
)

df["smlv_usd_yoy_pct"] = pct_change_safe(df["smlv_usd"], periods=12)
df["trm_yoy_pct"] = pct_change_safe(df["trm_cop"], periods=12)

# -----------------------------
# Texto guía
# -----------------------------
st.markdown(
    """
**Idea clave:** en COP el SMLV suele subir (por decretos), pero **en USD puede bajar**
si la TRM sube más rápido.

Aquí se usa TRM **fin de mes**, coherente con una serie **mensual**.
"""
)

# -------------------------
# KPIs visuales (4 tarjetas)
# -------------------------
inject_kpi_cards_css()

from src.theme import PLOTLY_SERIES_COLORS as KPI_COLORS 

last = df.dropna(subset=["smlv_cop", "trm_cop", "smlv_usd"]).iloc[-1]
last_date = last["date"]

last_smlv_usd_yoy = df["smlv_usd_yoy_pct"].iloc[-1]
last_trm_yoy = df["trm_yoy_pct"].iloc[-1]

usd_por_1000 = 1000.0 / float(last["trm_cop"]) if float(last["trm_cop"]) != 0 else np.nan

cards = [
    kpi_card_html(
        "SMLV (COP) último mes",
        f"${format_es_int(last['smlv_cop'])} COP",
        "Valor nominal del salario mínimo.",
        KPI_COLORS["SMLV (COP)"],
    ),
    kpi_card_html(
        "TRM (COP/USD) último mes",
        f"${format_es_int(last['trm_cop'])}",
        (f"Variación anual (YoY): <b>{format_es_number(last_trm_yoy, 2)}%</b>" if pd.notna(last_trm_yoy)
         else "Variación anual (YoY): <b>—</b>"),
        KPI_COLORS["TRM (COP/USD)"],
    ),
    kpi_card_html(
        "SMLV (USD) último mes",
        f"${format_es_number(last['smlv_usd'], 2)} USD",
        (f"Variación anual (YoY): <b>{format_es_number(last_smlv_usd_yoy, 2)}%</b>" if pd.notna(last_smlv_usd_yoy)
         else "Variación anual (YoY): <b>—</b>"),
        KPI_COLORS["SMLV (USD)"],
    ),
    kpi_card_html(
        "USD por $1.000 COP (aprox)",
        f"${format_es_number(usd_por_1000, 4)}",
        "Cuántos USD compras con $1.000 COP a esa TRM.",
        KPI_COLORS["USD por $1.000 COP"],
    ),
]

render_kpi_cards(cards)
st.caption(f"Último mes disponible: **{format_date_yyyy_mm(last_date)}**.")


# -----------------------------
# Gráfica 1: SMLV (COP) + TRM
# -----------------------------
st.markdown(
    """
### SMLV en COP vs TRM (fin de mes)
**Cómo leerla:** si el SMLV sube pero la TRM también sube fuerte,
tu salario **pierde valor en USD** aunque en COP aumente.
"""
)

fig_dual = make_subplots(specs=[[{"secondary_y": True}]])

fig_dual.add_trace(
    go.Scatter(x=df["date"], y=df["smlv_cop"], mode="lines", name="SMLV"),
    secondary_y=False,
)

fig_dual.add_trace(
    go.Scatter(x=df["date"], y=df["trm_cop"], mode="lines", name="TRM"),
    secondary_y=True,
)

fig_dual.update_layout(
    title="SMLV (COP) y TRM (COP/USD) — fin de mes",
    hovermode="x unified",
    margin=dict(l=10, r=10, t=60, b=10),
    legend=dict(orientation="v", yanchor="top", y=1.02, xanchor="left", x=1.02),
)

fig_dual.update_yaxes(title_text="SMLV (COP)", tickformat=",.0f", secondary_y=False)
fig_dual.update_yaxes(title_text="TRM (COP/USD)", secondary_y=True)
fig_dual.update_xaxes(hoverformat="%Y-%m")

st.plotly_chart(fig_dual, use_container_width=True)


# -----------------------------
# Gráfica 2: SMLV en USD
# -----------------------------
st.markdown(
    """
### SMLV medido en USD (SMLV / TRM)
Cuando esta curva baja, el salario **compra menos dólares**.
"""
)

fig_usd = px.line(
    df,
    x="date",
    y="smlv_usd",
    title="SMLV en USD (SMLV / TRM) — fin de mes",
)

fig_usd.update_layout(
    hovermode="x unified",
    xaxis_title="",
    yaxis_title="SMLV (USD)",
    margin=dict(l=10, r=10, t=60, b=10),
    legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
)

fig_usd.update_traces(
    name="SMLV (USD)",
    hovertemplate="SMLV (USD): %{y:.2f}<extra></extra>",
)

fig_usd.update_xaxes(hoverformat="%Y-%m")

st.plotly_chart(fig_usd, use_container_width=True)

# -----------------------------
# Gráfica 3: Base 100
# -----------------------------
st.markdown(
    """
### Comparación relativa (Base 100)
**Pregunta:** ¿qué se movió más en el periodo?
"""
)

tmp = df[["date", "smlv_usd", "trm_cop"]].dropna().copy()
tmp["SMLV (USD)"] = base100_series(tmp["smlv_usd"])
tmp["TRM"] = base100_series(tmp["trm_cop"])

tmp_long = tmp.melt(
    id_vars=["date"],
    value_vars=["SMLV (USD)", "TRM"],
    var_name="Serie",
    value_name="Base100",
)

fig_b100 = px.line(
    tmp_long,
    x="date",
    y="Base100",
    color="Serie",
    title="Base 100: SMLV en USD vs TRM",
)

fig_b100.update_layout(
    hovermode="x unified",
    xaxis_title="",
    yaxis_title="Base 100",
    margin=dict(l=10, r=10, t=60, b=10),
    legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
)

fig_b100.update_traces(
    hovertemplate="%{fullData.name}: %{y:.2f}<extra></extra>",
)

fig_b100.update_xaxes(hoverformat="%Y-%m")

st.plotly_chart(fig_b100, use_container_width=True)

# -----------------------------
# Tabla: últimos 24 meses
# -----------------------------
st.markdown("### Detalle (últimos 24 meses)")
st.caption("Son las **24 últimas observaciones mensuales** disponibles.")

tail = df[
    ["date", "smlv_cop", "trm_cop", "smlv_usd", "trm_yoy_pct", "smlv_usd_yoy_pct"]
].tail(24).copy()

tail["date"] = tail["date"].apply(format_date_yyyy_mm)

tail_show = tail.copy()
tail_show["smlv_cop"] = tail_show["smlv_cop"].apply(format_es_int)
tail_show["trm_cop"] = tail_show["trm_cop"].apply(format_es_int)
tail_show["smlv_usd"] = tail_show["smlv_usd"].apply(lambda x: format_es_number(x, 2))
tail_show["trm_yoy_pct"] = tail_show["trm_yoy_pct"].apply(
    lambda x: f"{format_es_number(x, 2)}%" if pd.notna(x) else ""
)
tail_show["smlv_usd_yoy_pct"] = tail_show["smlv_usd_yoy_pct"].apply(
    lambda x: f"{format_es_number(x, 2)}%" if pd.notna(x) else ""
)

tail_show = tail_show.rename(
    columns={
        "date": "Mes",
        "smlv_cop": "SMLV (COP)",
        "trm_cop": "TRM (COP/USD)",
        "smlv_usd": "SMLV (USD)",
        "trm_yoy_pct": "TRM YoY",
        "smlv_usd_yoy_pct": "SMLV USD YoY",
    }
)

st.dataframe(tail_show, use_container_width=True)

with st.expander("Notas metodológicas"):
    st.markdown(
        """
- TRM **fin de mes** (serie mensual).
- Conversión simple: **SMLV (COP) / TRM (COP/USD)**.
- El análisis de **poder adquisitivo real (IPC)** va en una página separada.
"""
    )
