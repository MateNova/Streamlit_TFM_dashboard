import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

from src.app_state import sidebar_controls
from src.prep import build_price_cop_df, build_price_usd_df, base100_many

# -------------------------
# Formato ES
# -------------------------
def fmt_float_es(x: float, dec: int = 1) -> str:
    if x is None or pd.isna(x):
        return "—"
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def fmt_pct_es(x: float, dec: int = 1) -> str:
    if x is None or pd.isna(x):
        return "—"
    return fmt_float_es(x * 100, dec=dec) + "%"

# -------------------------
# Labels y colores LIMPIOS
# -------------------------
ASSETS = ["COLCAP", "VOO", "VTI", "VT"]

# colores 
from src.theme import KPI_ACTIVE_COLORS as COLORS

st.set_page_config(page_title="8 Curiosidades", layout="wide")
st.title("8) Curiosidades: precios, Base 100 y efecto TRM")

df, _ = sidebar_controls(default_source="pkl", allow_asset_select=False)
df = df.sort_values("date").copy()

# Horizonte
n_months = int(df["date"].dt.to_period("M").nunique())
start_me = df["date"].min().date()
end_me = df["date"].max().date()

st.markdown("### Resumen del rango seleccionado")
st.info(f"Rango: {start_me} → {end_me} | Meses: {n_months}")

# ============================================================
# 1) Base 100 en COP (COLCAP + ETFs convertidos por TRM)
# ============================================================

st.markdown("## Rendimiento relativo (Base 100) en COP")

st.markdown(
    """
**¿Qué muestra esta gráfica?**  
Compara el **crecimiento relativo** de cada activo en el rango seleccionado, pero **medido en pesos colombianos (COP)**.

**Cómo leerla (Base 100):**
- Todos arrancan en **100** en el primer mes del rango.
- Si una línea llega a **150**, significa **+50%** de retorno total en el rango.
- Si llega a **80**, significa **-20%** en el rango.

**Importante:**  
- Aquí NO hay aportes mensuales (NO es DCA).  
- Es solo **precio relativo** (rendimiento del activo).
- Para ETFs (VOO, VTI, VT): se convierten a COP así: **precio_USD × TRM** (fin de mes).
"""
)

price_cop = build_price_cop_df(df)

# Renombrar a limpio (sin COP/USD en el nombre)
rename_cop = {
    "COLCAP (COP)": "COLCAP",
    "VOO (USD)": "VOO",
    "VTI (USD)": "VTI",
    "VT (USD)": "VT",
}
for k, v in rename_cop.items():
    if k in price_cop.columns:
        price_cop = price_cop.rename(columns={k: v})

needed_cop = ["date"] + ASSETS
missing = [c for c in needed_cop if c not in price_cop.columns]
if missing:
    st.error(f"Faltan columnas en price_cop: {missing}. Revisa build_price_cop_df().")
    st.stop()

# Base100
b100_cop = base100_many(price_cop, ASSETS, start_value=100.0, prefix="b100_")

# Retorno total del rango (para lectura rápida)
def total_return_from_b100(b100_series: pd.Series) -> float:
    s = pd.to_numeric(b100_series, errors="coerce").dropna()
    if len(s) < 2:
        return np.nan
    return (float(s.iloc[-1]) / float(s.iloc[0])) - 1.0

# Mostrar lectura rápida arriba
end_vals = {}
for a in ASSETS:
    end_vals[a] = total_return_from_b100(b100_cop[f"b100_{a}"])

# Top 1 / Bottom 1 (si hay datos)
valid = {k: v for k, v in end_vals.items() if pd.notna(v)}
if valid:
    best = max(valid, key=valid.get)
    worst = min(valid, key=valid.get)

    st.info(
        f"Lectura rápida del rango: **{best}** fue el que más subió "
        f"({fmt_pct_es(valid[best], dec=1)}), y **{worst}** el que menos "
        f"({fmt_pct_es(valid[worst], dec=1)}). "
        "Recuerda: esto es **precio en COP** (ETFs incluyen TRM)."
    )

# Gráfica
fig1 = go.Figure()
for name in ASSETS:
    fig1.add_trace(go.Scatter(
        x=b100_cop["date"],
        y=b100_cop[f"b100_{name}"],
        mode="lines",
        name=name,
        line=dict(color=COLORS.get(name, "#999999"), width=2.5),
    ))

fig1.update_layout(
    title="Base 100 en COP (ETFs convertidos a COP con TRM del mes)",
    xaxis_title="",
    yaxis_title="Índice (Base 100)",
    hovermode="x unified",
    legend_title="Activo",
)

st.plotly_chart(fig1, use_container_width=True)

st.caption(
    "Nota: Base 100 compara rendimiento relativo del precio. "
    "DCA es otra cosa: inviertes mes a mes y el resultado depende del calendario de aportes."
)


# ============================================================
# 2) Base 100 en USD (solo ETFs, sin TRM)
# ============================================================

st.markdown("## Rendimiento relativo (Base 100) en USD (ETFs sin TRM)")

st.markdown(
    """
**¿Qué muestra esta gráfica?**  
Compara el **rendimiento del ETF en su moneda original (USD)**, o sea: **rendimiento puro del activo**.

**Cómo leerla (Base 100):**
- Todos arrancan en **100** en el primer mes del rango.
- Si una línea llega a **160**, significa **+60%** en USD en el rango.

**Importante:**
- Aquí NO aparece el efecto del dólar/peso (**sin TRM**).
- Si en COP (gráfica 1) un ETF se ve mejor/peor que aquí, esa diferencia viene del **movimiento de la TRM**.
"""
)

price_usd = build_price_usd_df(df)

# Renombrar a limpio
rename_usd = {
    "VOO (USD)": "VOO",
    "VTI (USD)": "VTI",
    "VT (USD)": "VT",
}
for k, v in rename_usd.items():
    if k in price_usd.columns:
        price_usd = price_usd.rename(columns={k: v})

etfs = ["VOO", "VTI", "VT"]
needed_usd = ["date"] + etfs
missing = [c for c in needed_usd if c not in price_usd.columns]
if missing:
    st.error(f"Faltan columnas en price_usd: {missing}. Revisa build_price_usd_df().")
    st.stop()

# Base100
b100_usd = base100_many(price_usd, etfs, start_value=100.0, prefix="b100_")

# Retorno total del rango (lectura rápida)
def total_return_from_b100(b100_series: pd.Series) -> float:
    s = pd.to_numeric(b100_series, errors="coerce").dropna()
    if len(s) < 2:
        return np.nan
    return (float(s.iloc[-1]) / float(s.iloc[0])) - 1.0

end_vals_usd = {a: total_return_from_b100(b100_usd[f"b100_{a}"]) for a in etfs}
valid_usd = {k: v for k, v in end_vals_usd.items() if pd.notna(v)}

if valid_usd:
    best = max(valid_usd, key=valid_usd.get)
    worst = min(valid_usd, key=valid_usd.get)
    st.info(
        f"Lectura rápida del rango (USD): **{best}** fue el ETF con mayor retorno "
        f"({fmt_pct_es(valid_usd[best], dec=1)}), y **{worst}** el menor "
        f"({fmt_pct_es(valid_usd[worst], dec=1)})."
    )

# Gráfica
fig2 = go.Figure()
for name in etfs:
    fig2.add_trace(go.Scatter(
        x=b100_usd["date"],
        y=b100_usd[f"b100_{name}"],
        mode="lines",
        name=name,
        line=dict(color=COLORS.get(name, "#999999"), width=2.5),
    ))

fig2.update_layout(
    title="Base 100 en USD (rendimiento puro del ETF, sin TRM)",
    xaxis_title="",
    yaxis_title="Índice (Base 100)",
    hovermode="x unified",
    legend_title="ETF",
)

st.plotly_chart(fig2, use_container_width=True)

st.caption(
    "Nota: si Base100 en COP (gráfica 1) difiere de Base100 en USD (esta gráfica), "
    "la diferencia viene del efecto TRM (apreciación/depreciación COP vs USD)."
)


# ============================================================
# 3) Efecto TRM: una sola línea (porque se superponen)
# ============================================================
st.markdown("## TRM: efecto del tipo de cambio")

st.markdown(
    """
**¿Qué muestra esta curva?**  
Mide cuánto ha cambiado el **tipo de cambio (TRM)** respecto al inicio del rango.

**Cómo leerla (rápido):**
- **1.00** = TRM igual que al inicio (efecto “neutral”).
- **1.10** = el USD está ~**10% más caro** que al inicio → en COP, el tipo de cambio **aporta** ~+10% (manteniendo USD).
- **0.90** = el USD está ~**10% más barato** que al inicio → en COP, el tipo de cambio **resta** ~−10%.

> Importante: esto es **solo TRM**, no incluye el rendimiento del ETF.  
"""
)

# La forma más limpia (y exacta) es: índice Base100 de TRM
if "trm_cop" not in df.columns:
    st.error("No encuentro la columna 'trm_cop' en el dataframe.")
    st.stop()

trm_df = df[["date", "trm_cop"]].dropna().copy()
trm_df["TRM"] = trm_df["trm_cop"].astype(float)

first_trm = trm_df["TRM"].dropna().iloc[0]
trm_df["ratio_trm"] = trm_df["TRM"] / first_trm  # Base = 1.0 al inicio

fig3 = go.Figure()
fig3.add_trace(go.Scatter(
    x=trm_df["date"],
    y=trm_df["ratio_trm"],
    mode="lines",
    name="TRM (ratio)",
    line=dict(color=COLORS["Efecto TRM"], width=2.8),
))

fig3.update_layout(
    title="Efecto del tipo de cambio (TRM) — Base = 1.0 al inicio",
    xaxis_title="",
    yaxis_title="Ratio (Base = 1.0)",
    hovermode="x unified",
    legend_title="Serie",
)

st.plotly_chart(fig3, use_container_width=True)

# Texto final más claro (sin “aporta vs manteniéndote en USD” enredado)
last_ratio = float(trm_df["ratio_trm"].iloc[-1]) if len(trm_df) else np.nan
if pd.notna(last_ratio):
    delta = (last_ratio - 1.0) * 100
    st.caption(
        f"Nota: Al final del rango, la TRM está en **{last_ratio:.2f}x** vs el inicio "
        f"(cambio acumulado aprox: **{delta:+.1f}%**)."
    )


# ============================================================
# Tabla resumen: retornos totales del rango
# (SIN meter COP/USD en el nombre: lo ponemos en columna “Moneda”)
# ============================================================

st.markdown("## Resumen numérico del rango (retorno total)")

def total_return_from_b100(b100_series: pd.Series) -> float:
    s = pd.to_numeric(b100_series, errors="coerce").dropna()
    if len(s) < 2:
        return np.nan
    return (float(s.iloc[-1]) / float(s.iloc[0])) - 1.0

# --- TRM Base100 (siempre disponible para el resumen) ---
trm_df = df[["date", "trm_cop"]].dropna().copy()
trm_df["TRM"] = pd.to_numeric(trm_df["trm_cop"], errors="coerce")
trm_df = trm_df.dropna(subset=["TRM"]).sort_values("date")

if trm_df.shape[0] >= 2:
    first_trm = float(trm_df["TRM"].iloc[0])
    trm_df["b100_TRM"] = (trm_df["TRM"] / first_trm) * 100.0
else:
    trm_df["b100_TRM"] = np.nan

rows = []

# Helper para evitar KeyError si falta una columna b100
def safe_b100_return(df_b100: pd.DataFrame, col: str) -> float:
    if col not in df_b100.columns:
        return np.nan
    return total_return_from_b100(df_b100[col])

# COP: COLCAP + ETFs en COP (b100_cop debe existir antes)
for a in ASSETS:
    rows.append({
        "Serie": a,
        "Moneda": "COP",
        "Retorno total": safe_b100_return(b100_cop, f"b100_{a}"),
    })

# USD: ETFs en USD (b100_usd debe existir antes)
for a in etfs:
    rows.append({
        "Serie": a,
        "Moneda": "USD",
        "Retorno total": safe_b100_return(b100_usd, f"b100_{a}"),
    })

# TRM
rows.append({
    "Serie": "TRM",
    "Moneda": "COP/USD",
    "Retorno total": total_return_from_b100(trm_df["b100_TRM"]),
})

summary = pd.DataFrame(rows)

# Formato visual
summary["Retorno total"] = summary["Retorno total"].map(lambda x: fmt_pct_es(x, dec=1) if pd.notna(x) else "—")

st.dataframe(summary, use_container_width=True)

st.caption("Nota: esto es retorno total del precio (Base 100), no DCA. DCA es otra cosa: aporta mes a mes.")
