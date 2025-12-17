import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

from src.app_state import sidebar_controls
from src.utils_fmt import (
    pct_change_safe,
    base100_series,
    format_es_number,
    format_es_int,
    format_date_yyyy_mm,
)
from src.prep import ipc_index_from_yoy
from src.ui_cards import inject_kpi_cards_css, kpi_card_html, render_kpi_cards

st.set_page_config(page_title="2 Salario real e inflación (IPC)", layout="wide")
st.title("2) Salario real e inflación (IPC)")

df, _ = sidebar_controls(default_source="pkl", allow_asset_select=False)

# -----------------------------
# Validaciones mínimas
# -----------------------------
required = {"date", "smlv_cop", "trm_cop"}
missing = required - set(df.columns)
if missing:
    st.error(f"Faltan columnas en el dataset: {sorted(list(missing))}")
    st.stop()

df = df.copy()
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date").reset_index(drop=True)

# -----------------------------
# Encontrar IPC (index o YoY)
# -----------------------------
ipc_index_col = None
ipc_yoy_col = None

for c in ["ipc_index", "ipc_cpi", "cpi_index", "ipc"]:
    if c in df.columns:
        ipc_index_col = c
        break

for c in ["ipc_yoy", "ipc_yoy_pct", "ipc_yoy_percent", "ipc_anual_yoy"]:
    if c in df.columns:
        ipc_yoy_col = c
        break

if ipc_index_col is None and ipc_yoy_col is None:
    st.error("No encontré IPC en la base. Revisa que exista `ipc_index` o una columna YoY de IPC.")
    st.stop()

# -----------------------------
# Construir IPC index si hace falta
# -----------------------------
if ipc_index_col is not None:
    df["ipc_index"] = pd.to_numeric(df[ipc_index_col], errors="coerce")
else:
    df["ipc_index"] = ipc_index_from_yoy(df[ipc_yoy_col], base=100.0)

# Mensaje NO técnico para público general
st.caption("Nota: el IPC se usa para convertir el salario a valores “reales”, es decir, descontando inflación.")

# -----------------------------
# Variables derivadas
# -----------------------------
df["smlv_usd"] = pd.to_numeric(df["smlv_cop"], errors="coerce") / pd.to_numeric(df["trm_cop"], errors="coerce")

ipc0 = df["ipc_index"].dropna().iloc[0] if df["ipc_index"].dropna().shape[0] > 0 else np.nan
df["deflator"] = df["ipc_index"] / ipc0

df["smlv_real_cop"] = pd.to_numeric(df["smlv_cop"], errors="coerce") / df["deflator"]
df["smlv_real_usd"] = df["smlv_real_cop"] / pd.to_numeric(df["trm_cop"], errors="coerce")

df["smlv_real_cop_yoy"] = pct_change_safe(df["smlv_real_cop"], periods=12)

# -----------------------------
# Colores fijos (misma serie = mismo color en todas las gráficas)
# -----------------------------

from src.theme import PLOTLY_SERIES_COLORS as COLOR_MAP 

# -----------------------------
# Narrativa
# -----------------------------
st.markdown(
    """
**Idea clave:** el salario puede subir “en papel”, pero lo que realmente importa es **cuánto puedes comprar** con ese dinero.  
Por eso aquí miramos el **salario real**, descontando inflación (IPC).
"""
)

# -------------------------
# KPIs visuales (4 tarjetas)
# -------------------------
inject_kpi_cards_css()
# Colores
from src.theme import PLOTLY_SERIES_COLORS as KPI_COLORS 

last = df.dropna(subset=["smlv_cop", "smlv_real_cop", "ipc_index"]).iloc[-1]
last_date = last["date"]

real_series = df["smlv_real_cop"].dropna()
real_change = ((real_series.iloc[-1] / real_series.iloc[0] - 1) * 100) if real_series.shape[0] > 1 else np.nan

last_real_yoy = df["smlv_real_cop_yoy"].iloc[-1]

cards = [
    kpi_card_html(
        "SMLV nominal (COP) último mes",
        f"${format_es_int(last['smlv_cop'])} COP",
        "El valor “en papel” (sin ajustar por inflación).",
        KPI_COLORS["SMLV nominal"],
    ),
    kpi_card_html(
        "SMLV real (COP) último mes",
        f"${format_es_int(last['smlv_real_cop'])} COP",
        "Ajustado por inflación (poder adquisitivo).",
        KPI_COLORS["SMLV real"],
    ),
    kpi_card_html(
        "Cambio real total (periodo)",
        f"{format_es_number(real_change, 2)}%",
        "Comparado contra el inicio del rango.",
        KPI_COLORS["Cambio real total"],
    ),
    kpi_card_html(
        "SMLV real YoY (último mes)",
        (f"{format_es_number(last_real_yoy, 2)}%" if pd.notna(last_real_yoy) else "—"),
        "Variación real vs el mismo mes del año anterior.",
        KPI_COLORS["SMLV real YoY"],
    ),
]

render_kpi_cards(cards)
st.caption(f"Último mes disponible: **{format_date_yyyy_mm(last_date)}**.")


# -----------------------------
# Gráfica 1: Nominal vs Real (COP)
# -----------------------------
st.markdown(
    """
### SMLV nominal vs SMLV real (COP)
**Cómo leerla:** si la línea “real” crece poco (o cae), la inflación se está comiendo el aumento.
"""
)

g1 = df[["date", "smlv_cop", "smlv_real_cop"]].dropna().copy()
g1_long = g1.melt(id_vars=["date"], value_vars=["smlv_cop", "smlv_real_cop"], var_name="Serie", value_name="Valor")

map_names = {"smlv_cop": "SMLV nominal", "smlv_real_cop": "SMLV real"}
g1_long["Serie"] = g1_long["Serie"].map(map_names)

fig1 = px.line(
    g1_long,
    x="date",
    y="Valor",
    color="Serie",
    title="SMLV nominal vs real (COP)",
    color_discrete_map=COLOR_MAP,
)

fig1.update_layout(
    hovermode="x unified",
    xaxis_title="",
    yaxis_title="Valor en COP",
    margin=dict(l=10, r=10, t=60, b=10),
    legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
)

# Hover con separador de miles (Plotly default miles=','), sin repetir fecha
fig1.update_traces(hovertemplate="%{fullData.name}: %{y:,.0f}<extra></extra>")
fig1.update_xaxes(hoverformat="%Y-%m")

st.plotly_chart(fig1, use_container_width=True)

# -----------------------------
# Gráfica 2: SMLV real en USD
# -----------------------------
st.markdown(
    """
### SMLV real medido en USD
Aquí ves el poder adquisitivo real **y además** el efecto TRM (porque pasas a USD).
"""
)

g2 = df[["date", "smlv_real_usd"]].dropna().copy()

fig2 = px.line(
    g2,
    x="date",
    y="smlv_real_usd",
    title="SMLV real en USD — fin de mes",
)

fig2.update_layout(
    hovermode="x unified",
    xaxis_title="",
    yaxis_title="SMLV real en USD",
    margin=dict(l=10, r=10, t=60, b=10),
    legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
)

fig2.update_traces(
    name="SMLV real (USD)",
    hovertemplate="SMLV real (USD): %{y:,.2f}<extra></extra>",
)
fig2.update_xaxes(hoverformat="%Y-%m")

st.plotly_chart(fig2, use_container_width=True)

# -----------------------------
# Gráfica 3: Base100 (Nominal vs Real) + IPC
# -----------------------------
st.markdown(
    """
### Comparación relativa (Base 100): Nominal vs Real + IPC
**Pregunta:** ¿quién “se comió” el aumento?  
Si el **IPC** sube más rápido que el **salario real**, el poder adquisitivo no mejora mucho.
"""
)

tmp = df[["date", "smlv_cop", "smlv_real_cop", "ipc_index"]].dropna().copy()
tmp["SMLV nominal"] = base100_series(tmp["smlv_cop"])
tmp["SMLV real"] = base100_series(tmp["smlv_real_cop"])
tmp["IPC"] = base100_series(tmp["ipc_index"])

tmp_long = tmp.melt(
    id_vars=["date"],
    value_vars=["SMLV nominal", "SMLV real", "IPC"],
    var_name="Serie",
    value_name="Base100",
)

fig3 = px.line(
    tmp_long,
    x="date",
    y="Base100",
    color="Serie",
    title="Base 100: SMLV nominal vs real vs IPC",
    color_discrete_map=COLOR_MAP,
)

fig3.update_layout(
    hovermode="x unified",
    xaxis_title="",
    yaxis_title="Base 100",
    margin=dict(l=10, r=10, t=60, b=10),
    legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
)

fig3.update_traces(hovertemplate="%{fullData.name}: %{y:,.2f}<extra></extra>")
fig3.update_xaxes(hoverformat="%Y-%m")

st.plotly_chart(fig3, use_container_width=True)

# -----------------------------
# Tabla: últimos 24 meses (formato ES)
# -----------------------------
st.markdown("### Detalle (últimos 24 meses)")
st.caption("Son las **24 últimas observaciones mensuales** del rango seleccionado.")

cols = ["date", "smlv_cop", "smlv_real_cop", "ipc_index", "smlv_real_usd", "smlv_real_cop_yoy"]
tail = df[cols].tail(24).copy()
tail["date"] = tail["date"].apply(format_date_yyyy_mm)

tail_show = tail.copy()
tail_show["smlv_cop"] = tail_show["smlv_cop"].apply(format_es_int)
tail_show["smlv_real_cop"] = tail_show["smlv_real_cop"].apply(format_es_int)
tail_show["ipc_index"] = tail_show["ipc_index"].apply(lambda x: format_es_number(x, 2))
tail_show["smlv_real_usd"] = tail_show["smlv_real_usd"].apply(lambda x: format_es_number(x, 2))
tail_show["smlv_real_cop_yoy"] = tail_show["smlv_real_cop_yoy"].apply(
    lambda x: f"{format_es_number(x, 2)}%" if pd.notna(x) else ""
)

tail_show = tail_show.rename(
    columns={
        "date": "Mes",
        "smlv_cop": "SMLV nominal (COP)",
        "smlv_real_cop": "SMLV real (COP)",
        "ipc_index": "IPC (índice)",
        "smlv_real_usd": "SMLV real (USD)",
        "smlv_real_cop_yoy": "SMLV real YoY",
    }
)

st.dataframe(tail_show, use_container_width=True)

with st.expander("Notas metodológicas"):
    st.markdown(
        """
- **Salario real (COP)**: salario ajustado por inflación (IPC), para comparar en “pesos constantes”.
- **Salario real (USD)**: salario real convertido a dólares con la TRM del mes.
"""
    )
