import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.app_state import sidebar_controls
from src.utils_fmt import format_es_number, format_date_yyyy_mm
from src.ui_cards import inject_kpi_cards_css, kpi_card_html, render_kpi_cards
from src.theme import ASSET_COLORS


# -----------------------------
# Helpers
# -----------------------------
def _to_num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def _base100(s: pd.Series) -> pd.Series:
    s = _to_num(s)
    first = s.dropna().iloc[0] if s.dropna().shape[0] else np.nan
    return (s / first) * 100


def _pct_change(s: pd.Series, periods: int = 1) -> pd.Series:
    s = _to_num(s)
    return s.pct_change(periods=periods)


def _safe_corr(a: pd.Series, b: pd.Series) -> float:
    x = _to_num(a)
    y = _to_num(b)
    tmp = pd.concat([x, y], axis=1).dropna()
    if len(tmp) < 6:
        return np.nan
    return float(tmp.iloc[:, 0].corr(tmp.iloc[:, 1]))


def _linfit(x: np.ndarray, y: np.ndarray):
    """y = m*x + c"""
    if len(x) < 6:
        return np.nan, np.nan
    m, c = np.polyfit(x, y, 1)
    return float(m), float(c)


# -----------------------------
# Page
# -----------------------------
st.set_page_config(page_title="5 TRM vs COLCAP", layout="wide")
st.title("5) TRM vs COLCAP: ¿cómo se relacionan?")

df, _ = sidebar_controls(default_source="pkl", allow_asset_select=False)

required = {"date", "trm_cop", "colcap"}
missing = required - set(df.columns)
if missing:
    st.error(f"Faltan columnas en el dataset: {sorted(list(missing))}")
    st.stop()

df = df.copy()
df["date"] = pd.to_datetime(df["date"]).dt.to_period("M").dt.to_timestamp("M")
df = df.sort_values("date").reset_index(drop=True)

df["trm"] = _to_num(df["trm_cop"])
df["colcap"] = _to_num(df["colcap"])

# Retornos mensuales (%)
df["r_trm"] = _pct_change(df["trm"], 1) * 100
df["r_colcap"] = _pct_change(df["colcap"], 1) * 100

# YoY (%)
df["yoy_trm"] = _pct_change(df["trm"], 12) * 100
df["yoy_colcap"] = _pct_change(df["colcap"], 12) * 100

# -----------------------------
# Narrativa simple
# -----------------------------
st.markdown(
    """
**Idea clave:** el COLCAP está en COP y la TRM refleja el valor del dólar en COP.  
A veces se mueven en direcciones opuestas, a veces no: **depende del periodo** y del contexto económico.

En esta página miramos la relación de dos formas:
- **Comparación en el tiempo** (Base 100)
- **Relación estadística simple** (retornos mensuales)
"""
)

# -----------------------------
# KPIs (tarjetas)
# -----------------------------
inject_kpi_cards_css()

last = df.dropna(subset=["trm", "colcap"]).iloc[-1]
first = df.dropna(subset=["trm", "colcap"]).iloc[0]

start = df["date"].min()
end = df["date"].max()

# Cambio total en el rango
trm_total = (last["trm"] / first["trm"] - 1) * 100
colcap_total = (last["colcap"] / first["colcap"] - 1) * 100

# Correlación retornos mensuales
corr_m = _safe_corr(df["r_trm"], df["r_colcap"])

# “Beta” simple: regresión colcap vs trm (retornos mensuales)
tmp = df[["r_trm", "r_colcap"]].dropna().copy()
m, c = _linfit(tmp["r_trm"].values, tmp["r_colcap"].values)  # m ~ sensibilidad (beta aprox)

cards = [
    kpi_card_html(
        "TRM (cambio total)",
        f"<b>{format_es_number(trm_total, 1)}%</b>",
        f"Rango: {format_date_yyyy_mm(start)} → {format_date_yyyy_mm(end)}",
        ASSET_COLORS.get("TRM", "#ff7f0e"),
    ),
    kpi_card_html(
        "COLCAP (cambio total)",
        f"<b>{format_es_number(colcap_total, 1)}%</b>",
        "Rendimiento nominal del índice (sin inflación).",
        ASSET_COLORS.get("COLCAP", "#1f77b4"),
    ),
    kpi_card_html(
        "Correlación (mensual)",
        f"<b>{format_es_number(corr_m, 2) if pd.notna(corr_m) else '—'}</b>",
        "Entre retornos mensuales TRM y COLCAP.",
        "#E99922",
    ),
    kpi_card_html(
        "Sensibilidad (beta aprox)",
        f"<b>{format_es_number(m, 2) if pd.notna(m) else '—'}</b>",
        "Pendiente: COLCAP vs TRM (retornos mensuales).",
        "#CA26F3",
    ),
]

render_kpi_cards(cards)
st.caption(f"Periodo seleccionado: **{format_date_yyyy_mm(start)} → {format_date_yyyy_mm(end)}**")

# -----------------------------
# Gráfica 1: Base100 (líneas) — comparación relativa
# -----------------------------
st.markdown(
    """
### Comparación relativa (Base 100)
**Cómo leerla:** Base 100 pone ambas series en el mismo punto inicial para comparar “quién se movió más”.
"""
)

b = df[["date", "trm", "colcap"]].dropna().copy()
b["TRM"] = _base100(b["trm"])
b["COLCAP"] = _base100(b["colcap"])

b_long = b[["date", "TRM", "COLCAP"]].melt(
    id_vars=["date"], var_name="Serie", value_name="Base100"
)

color_map = {
    "TRM": ASSET_COLORS.get("TRM", "#ff7f0e"),
    "COLCAP": ASSET_COLORS.get("COLCAP", "#1f77b4"),
}

fig1 = px.line(
    b_long,
    x="date",
    y="Base100",
    color="Serie",
    title="Base 100: TRM vs COLCAP",
    labels={"Base100": "Base 100"},
    color_discrete_map=color_map,
)
fig1.update_layout(
    hovermode="x unified",
    xaxis_title="",
    margin=dict(l=10, r=10, t=60, b=10),
    legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
)
fig1.update_traces(hovertemplate="%{fullData.name}: %{y:,.2f}<extra></extra>")
fig1.update_xaxes(hoverformat="%Y-%m")
st.plotly_chart(fig1, use_container_width=True)

# -----------------------------
# Gráfica 2: Dispersión (retornos mensuales) + cuadrantes
# -----------------------------
st.markdown(
    """
### Relación mensual (dispersión)
Cada punto es un mes:
- Eje X: retorno mensual TRM
- Eje Y: retorno mensual COLCAP

Los cuadrantes ayudan a ver meses donde suben/bajan al mismo tiempo.
"""
)

sc = df[["date", "r_trm", "r_colcap"]].dropna().copy()

fig2 = px.scatter(
    sc,
    x="r_trm",
    y="r_colcap",
    title="Relación mensual: variación TRM vs variación COLCAP",
    labels={
        "r_trm": "Variación mensual TRM (%)",
        "r_colcap": "Variación mensual COLCAP (%)",
    },
)

fig2.update_layout(margin=dict(l=10, r=10, t=60, b=10))

# Mostrar el mes en el tooltip (y formato claro)
fig2.update_traces(
    hovertemplate="Mes: %{customdata[0]}<br>TRM: %{x:,.2f}%<br>COLCAP: %{y:,.2f}%<extra></extra>",
    customdata=sc[["date"]].assign(date=lambda d: d["date"].dt.strftime("%Y-%m")).values
)

# Línea 0 (cuadrantes)
fig2.add_vline(x=0, line_width=1, line_dash="dot", opacity=0.6)
fig2.add_hline(y=0, line_width=1, line_dash="dot", opacity=0.6)

# Línea de tendencia simple (manual)
x = sc["r_trm"].values
y = sc["r_colcap"].values
m2, c2 = _linfit(x, y)
if pd.notna(m2):
    xline = np.array([x.min(), x.max()])
    yline = m2 * xline + c2
    fig2.add_trace(
        go.Scatter(
            x=xline,
            y=yline,
            mode="lines",
            name="Tendencia",
            line=dict(dash="dash"),
            hovertemplate="Tendencia<extra></extra>",
        )
    )

st.plotly_chart(fig2, use_container_width=True)

# -----------------------------
# Gráfica 3: Barras (retorno anual) TRM vs COLCAP
# -----------------------------
st.markdown(
    """
### Retorno anual (barras)
Esto resume “año a año” para evitar ruido mensual.
"""
)

yr = df[["date", "trm", "colcap"]].dropna().copy()
yr["year"] = yr["date"].dt.year

# usamos último valor de cada año (fin de año disponible)
yr_end = yr.groupby("year", as_index=False).last()

yr_end["TRM"] = _pct_change(yr_end["trm"], 1) * 100
yr_end["COLCAP"] = _pct_change(yr_end["colcap"], 1) * 100

bars = yr_end[["year", "TRM", "COLCAP"]].dropna().copy()
bars_long = bars.melt(id_vars=["year"], var_name="Serie", value_name="Variación anual (%)")

bar_colors = {
    "TRM": ASSET_COLORS.get("TRM", "#ff7f0e"),
    "COLCAP": ASSET_COLORS.get("COLCAP", "#1f77b4"),
}

fig3 = px.bar(
    bars_long,
    x="year",
    y="Variación anual (%)",
    color="Serie",
    barmode="group",
    title="Variación anual (%): TRM vs COLCAP",
    color_discrete_map=bar_colors,
)
fig3.update_xaxes(title_text="") #borrar
fig3.update_traces(hovertemplate="%{fullData.name}: %{y:,.1f}%<extra></extra>")
st.plotly_chart(fig3, use_container_width=True)

# -----------------------------
# Gráfica 4: Histogramas separados (retornos mensuales) con colores fijos
# -----------------------------
st.markdown(
    """
### Distribución de retornos mensuales
Estos histogramas muestran qué tan frecuentes son meses “buenos” y “malos”.
Más dispersión = más volatilidad.
"""
)

h = df[["r_trm", "r_colcap"]].dropna().copy()

colA, colB = st.columns(2)

with colA:
    fig4a = px.histogram(
        h,
        x="r_trm",
        nbins=30,
        title="TRM",
        labels={"r_trm": "Variación mensual TRM (%)"},
        color_discrete_sequence=[ASSET_COLORS.get("TRM", "#ff7f0e")],
    )
    fig4a.update_yaxes(title_text="Frecuencia")
    fig4a.update_layout(margin=dict(l=10, r=10, t=60, b=10), showlegend=False)
    fig4a.update_traces(hovertemplate="TRM: %{x:,.2f}%<br>Frecuencia: %{y}<extra></extra>")
    st.plotly_chart(fig4a, use_container_width=True)

with colB:
    fig4b = px.histogram(
        h,
        x="r_colcap",
        nbins=30,
        title="COLCAP",
        labels={"r_colcap": "Variación mensual COLCAP (%)"},
        color_discrete_sequence=[ASSET_COLORS.get("COLCAP", "#1f77b4")],
    )
    fig4b.update_yaxes(title_text="Frecuencia")
    fig4b.update_layout(margin=dict(l=10, r=10, t=60, b=10), showlegend=False)
    fig4b.update_traces(hovertemplate="COLCAP: %{x:,.2f}%<br>Frecuencia: %{y}<extra></extra>")
    st.plotly_chart(fig4b, use_container_width=True)


# -----------------------------
# Tabla (últimos 24 meses) con texto verde/rojo en variaciones
# -----------------------------
st.markdown("### Detalle (últimos 24 meses)")
st.caption("Son las **24 últimas observaciones mensuales** del rango seleccionado.")

tail = df[["date", "trm", "colcap", "r_trm", "r_colcap"]].tail(24).copy()
tail["Mes"] = tail["date"].apply(format_date_yyyy_mm)

tbl = pd.DataFrame({
    "Mes": tail["Mes"],
    "TRM": pd.to_numeric(tail["trm"], errors="coerce"),
    "COLCAP": pd.to_numeric(tail["colcap"], errors="coerce"),
    "TRM variación mensual (%)": pd.to_numeric(tail["r_trm"], errors="coerce"),
    "COLCAP variación mensual (%)": pd.to_numeric(tail["r_colcap"], errors="coerce"),
}).reset_index(drop=True)

def _color_sign(v):
    if pd.isna(v):
        return ""
    return "color: #2ca02c; font-weight: 700;" if v >= 0 else "color: #d62728; font-weight: 700;"

styler = (
    tbl.style
    .applymap(_color_sign, subset=["TRM variación mensual (%)", "COLCAP variación mensual (%)"])
    .format({
        "TRM": lambda x: format_es_number(x, 0) if pd.notna(x) else "",
        "COLCAP": lambda x: format_es_number(x, 1) if pd.notna(x) else "",
        "TRM variación mensual (%)": lambda x: f"{format_es_number(x, 2)}%" if pd.notna(x) else "",
        "COLCAP variación mensual (%)": lambda x: f"{format_es_number(x, 2)}%" if pd.notna(x) else "",
    })
    .hide(axis="index")
)

st.dataframe(styler, use_container_width=True)

#Notas
with st.expander("Notas (simple)"):
    st.markdown(
        """
- Esto **no** prueba causalidad. Solo muestra relación estadística en el periodo seleccionado.
- La correlación puede cambiar mucho según el rango (por eso el selector temporal importa).
- Si quieres conectar esto con “invertir en ETFs”, la Page DCA y la Page de Curiosidades muestran el efecto TRM sobre inversión internacional.
"""
    )
