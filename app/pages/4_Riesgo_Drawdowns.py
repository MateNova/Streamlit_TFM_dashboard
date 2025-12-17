import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

from src.app_state import sidebar_controls
from src.utils_fmt import format_es_number, format_date_yyyy_mm
from src.ui_cards import inject_kpi_cards_css, kpi_card_html, render_kpi_cards
from src.theme import KPI_ACTIVE_COLORS as COLORS


# -----------------------------
# Helpers de riesgo
# -----------------------------
def _to_numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def _monthly_returns(price: pd.Series) -> pd.Series:
    p = _to_numeric(price)
    r = p.pct_change()
    return r


def _drawdown(price: pd.Series) -> pd.Series:
    p = _to_numeric(price)
    peak = p.cummax()
    dd = p / peak - 1.0
    return dd


def _ann_vol_from_monthly(r: pd.Series) -> float:
    r = _to_numeric(r).dropna()
    if len(r) < 24:
        return np.nan
    return float(r.std(ddof=0) * np.sqrt(12))


def _cagr(price: pd.Series) -> float:
    p = _to_numeric(price).dropna()
    if len(p) < 36:
        return np.nan
    years = (p.index[-1] - p.index[0]).days / 365.25
    if years <= 0:
        return np.nan
    return float((p.iloc[-1] / p.iloc[0]) ** (1 / years) - 1)


def _pct_months_positive(r: pd.Series) -> float:
    r = _to_numeric(r).dropna()
    if len(r) < 6:
        return np.nan
    return float((r > 0).mean() * 100)


def _worst_month(r: pd.Series) -> float:
    r = _to_numeric(r).dropna()
    if len(r) < 6:
        return np.nan
    return float(r.min() * 100)


def _max_drawdown(dd: pd.Series) -> float:
    d = _to_numeric(dd).dropna()
    if len(d) < 6:
        return np.nan
    return float(d.min() * 100)


# -----------------------------
# Page
# -----------------------------
st.set_page_config(page_title="4 Riesgo y Drawdowns", layout="wide")
st.title("4) Riesgo y Drawdowns (caídas desde máximos)")

df, selected_assets = sidebar_controls(default_source="pkl", allow_asset_select=True)

required = {"date", "trm_cop"}
missing = required - set(df.columns)
if missing:
    st.error(f"Faltan columnas mínimas en el dataset: {sorted(list(missing))}")
    st.stop()

df = df.copy()
df["date"] = pd.to_datetime(df["date"]).dt.to_period("M").dt.to_timestamp("M")
df = df.sort_values("date").reset_index(drop=True)

# -----------------------------
# Selector: moneda de análisis
# -----------------------------
st.markdown(
    """
**Idea clave:** “Riesgo” aquí se mide como caídas desde máximos (**drawdowns**) y variabilidad de retornos.
- En **COP**, los ETFs reflejan también el impacto de la **TRM**.
- En **USD**, ves el comportamiento “puro” del ETF (sin TRM).
"""
)

mode = st.radio(
    "Moneda de análisis",
    options=["COP (incluye TRM)", "USD (solo ETFs)"],
    index=0,
    horizontal=True,
)

# -----------------------------
# Armar precios comparables
# -----------------------------
asset_map = {
    "colcap": ("COLCAP", "colcap"),
    "voo_usd": ("VOO", "voo_usd"),
    "vti_usd": ("VTI", "vti_usd"),
    "vt_usd": ("VT", "vt_usd"),
}

if not selected_assets:
    selected_assets = ["colcap", "voo_usd", "vti_usd", "vt_usd"]

labels = []
price_cols = []

for a in selected_assets:
    if a not in asset_map:
        continue
    lab, col = asset_map[a]
    labels.append(lab)
    price_cols.append(col)

if mode.startswith("USD"):
    # En USD solo tiene sentido para ETFs
    keep = [(lab, col) for lab, col in zip(labels, price_cols) if col.endswith("_usd")]
    if not keep:
        st.warning("En modo USD solo se pueden analizar ETFs (VOO/VTI/VT). Selecciona al menos uno.")
        st.stop()
    labels, price_cols = zip(*keep)
    labels, price_cols = list(labels), list(price_cols)

# Construir DF de precios finales (COP o USD)
px_df = pd.DataFrame({"date": df["date"]})

if mode.startswith("COP"):
    # COLCAP ya está en COP; ETFs: USD * TRM
    trm = _to_numeric(df["trm_cop"])
    for lab, col in zip(labels, price_cols):
        s = _to_numeric(df[col])
        if col.endswith("_usd"):
            px_df[lab] = s * trm
        else:
            px_df[lab] = s
else:
    # USD (solo ETFs)
    for lab, col in zip(labels, price_cols):
        px_df[lab] = _to_numeric(df[col])

px_df = px_df.dropna(subset=labels, how="all").copy()

# -----------------------------
# KPIs cards (por activo)
# -----------------------------
inject_kpi_cards_css()

cards = []
kpi_rows = []

for lab in labels:
    p = px_df.set_index("date")[lab].dropna()
    r = _monthly_returns(p)
    dd = _drawdown(p)

    maxdd = _max_drawdown(dd)
    vol = _ann_vol_from_monthly(r) * 100 if pd.notna(_ann_vol_from_monthly(r)) else np.nan
    cagr = _cagr(p) * 100 if pd.notna(_cagr(p)) else np.nan
    pos = _pct_months_positive(r)
    worst = _worst_month(r)

    # KPI card: enfoque simple para no técnico
    color = COLORS.get(lab, "#999999")
    main = f"MaxDD: <b>{format_es_number(maxdd, 1)}%</b>" if pd.notna(maxdd) else "MaxDD: <b>—</b>"
    sub = ""
    if pd.notna(worst):
        sub = f"Peor mes: <b>{format_es_number(worst, 1)}%</b>"
    else:
        sub = "Peor mes: <b>—</b>"

    cards.append(kpi_card_html(lab, main, sub, color))

    kpi_rows.append(
        {
            "Activo": lab,
            "Max Drawdown (%)": maxdd,
            "Vol anual (%)": vol,
            "CAGR (%)": cagr,
            "% Meses positivos": pos,
            "Peor mes (%)": worst,
        }
    )

render_kpi_cards(cards)

st.caption(
    f"Rango: **{format_date_yyyy_mm(px_df['date'].min())} → {format_date_yyyy_mm(px_df['date'].max())}** · "
    f"Moneda: **{mode.split(' ')[0]}**"
)

# -----------------------------
# Gráfica 1: Drawdowns en el tiempo
# -----------------------------
st.markdown(
    """
### Drawdown en el tiempo
**Cómo leerla:** 0% = en máximo histórico.  
-10% significa “estoy 10% por debajo del máximo alcanzado hasta ese momento”.
"""
)

dd_df = px_df.set_index("date").copy()
for lab in labels:
    dd_df[lab] = _drawdown(dd_df[lab]) * 100

dd_long = dd_df.reset_index().melt(id_vars=["date"], value_vars=labels, var_name="Activo", value_name="Drawdown (%)")

fig1 = px.line(
    dd_long,
    x="date",
    y="Drawdown (%)",
    color="Activo",
    title="Drawdowns (%) — caídas desde máximos",
    color_discrete_map=COLORS,
)
fig1.update_layout(
    hovermode="x unified",
    xaxis_title="",
    margin=dict(l=10, r=10, t=60, b=10),
    legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
)
fig1.update_traces(hovertemplate="%{fullData.name}: %{y:,.1f}%<extra></extra>")
fig1.update_xaxes(hoverformat="%Y-%m")
st.plotly_chart(fig1, use_container_width=True)


# -----------------------------
# Gráfica 2: Max Drawdown por activo (barras)
# -----------------------------
st.markdown(
    """
### ¿Cuál fue la peor caída de cada activo?
Esta gráfica resume el **peor drawdown** del periodo por activo.
"""
)

kpi_df = pd.DataFrame(kpi_rows).sort_values("Max Drawdown (%)")

fig2 = px.bar(
    kpi_df,
    x="Max Drawdown (%)",
    y="Activo",
    orientation="h",
    title="Max Drawdown por activo (%)",
    color="Activo",
    color_discrete_map=COLORS,
    text="Max Drawdown (%)",   # 👈 etiqueta
)

fig2.update_layout(
    margin=dict(l=10, r=10, t=60, b=10),
    showlegend=False,
)

# Formato de etiquetas y hover
fig2.update_traces(
    texttemplate="%{x:.1f}%",        # -35.4%
    textposition="outside",          # fuera de la barra
    cliponaxis=False,                # que no se corte
    hovertemplate="%{y}: %{x:,.1f}%<extra></extra>",
)

# Un poco de espacio extra a la derecha para que quepan las etiquetas
fig2.update_xaxes(range=[
    kpi_df["Max Drawdown (%)"].min() * 1.1,
    0
])

st.plotly_chart(fig2, use_container_width=True)


# -----------------------------
# Gráfica 3: Distribución de retornos mensuales (boxplot)
# -----------------------------
st.markdown(
    """
### ¿Cómo se comportan los retornos mensuales?
No todo el riesgo se ve en una línea: aquí comparas la **dispersión** (variabilidad) de retornos mensuales.
"""
)

ret_df = px_df.set_index("date")[labels].pct_change().dropna().reset_index()
ret_long = ret_df.melt(id_vars=["date"], value_vars=labels, var_name="Activo", value_name="Retorno mensual")

fig3 = px.box(
    ret_long,
    x="Activo",
    y="Retorno mensual",
    points="outliers",
    title="Distribución de retornos mensuales",
    color="Activo",
    color_discrete_map=COLORS,
)
fig3.update_layout(margin=dict(l=10, r=10, t=60, b=10), showlegend=False)
fig3.update_traces(hovertemplate="%{x}: %{y:,.2%}<extra></extra>")
st.plotly_chart(fig3, use_container_width=True)


# -----------------------------
# Tabla resumen (para lectura rápida)
# -----------------------------
st.markdown("### Tabla resumen de riesgo")
st.caption("Reglas: Vol anual requiere ≥ 24 meses. CAGR requiere ≥ 36 meses.")

tbl = kpi_df.copy()

# Asegurar numéricos
num_cols = ["Max Drawdown (%)", "Vol anual (%)", "CAGR (%)", "% Meses positivos", "Peor mes (%)"]
for c in num_cols:
    if c in tbl.columns:
        tbl[c] = pd.to_numeric(tbl[c], errors="coerce")

styler = (
    tbl.style
    # Rojo en MaxDD (más negativo = peor = más rojo)
    .background_gradient(
        subset=["Max Drawdown (%)"],
        cmap="Reds",
        vmin=float(tbl["Max Drawdown (%)"].min()),
        vmax=0.0
    )
    # Verde en % meses positivos (más alto = mejor = más verde)
    .background_gradient(
        subset=["% Meses positivos"],
        cmap="Greens",
        vmin=0.0,
        vmax=100.0
    )
    # Formato a porcentaje con ES
    .format({
        "Max Drawdown (%)": lambda x: f"{format_es_number(x, 1)}%" if pd.notna(x) else "",
        "Vol anual (%)": lambda x: f"{format_es_number(x, 1)}%" if pd.notna(x) else "",
        "CAGR (%)": lambda x: f"{format_es_number(x, 1)}%" if pd.notna(x) else "",
        "% Meses positivos": lambda x: f"{format_es_number(x, 1)}%" if pd.notna(x) else "",
        "Peor mes (%)": lambda x: f"{format_es_number(x, 1)}%" if pd.notna(x) else "",
    })
)

st.dataframe(styler, use_container_width=True)


with st.expander("Notas (simple)"):
    st.markdown(
        """
- **Drawdown**: cuánto cae un activo desde su máximo previo.
- **Max Drawdown**: la peor caída del periodo (sirve para medir “dolor o tu posible tolerancia a perder”).
- **Boxplot**: te muestra qué tan “volátil” es cada activo en sus retornos mensuales.
- En modo **COP**, los ETFs incluyen el efecto TRM: eso puede aumentar o reducir riesgo.
"""
    )
