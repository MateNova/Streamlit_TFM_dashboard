import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import streamlit as st
import pandas as pd
import plotly.express as px

from src.app_state import sidebar_controls
from src.dca import simulate_dca, cagr_from_series, monthly_returns, max_drawdown_from_value

# -------------------------
# Helpers de formato (ES)
# -------------------------
def fmt_int_es(x: float) -> str:
    """Entero con miles '.'"""
    if x is None or pd.isna(x):
        return "—"
    return f"{x:,.0f}".replace(",", ".")

def fmt_float_es(x: float, dec: int = 2) -> str:
    """Float con miles '.' y decimal ','"""
    if x is None or pd.isna(x):
        return "—"
    s = f"{x:,.{dec}f}"
    # 1,234.56 -> 1.234,56
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def fmt_pct_es(x: float, dec: int = 2) -> str:
    """Proporción -> porcentaje con decimal ','"""
    if x is None or pd.isna(x):
        return "—"
    return fmt_float_es(x * 100, dec=dec) + "%"

# -------------------------
# UI
# -------------------------
st.title("2) DCA Simulador (aportes mensuales)")

df, _ = sidebar_controls(default_source="pkl", allow_asset_select=False)

st.sidebar.header("Simulación DCA")

asset = st.sidebar.selectbox(
    "Activo",
    options=[
        ("COLCAP (COP)", "colcap", "COP"),
        ("VOO (USD)", "voo_usd", "USD"),
        ("VTI (USD)", "vti_usd", "USD"),
        ("VT (USD)", "vt_usd", "USD"),
    ],
    format_func=lambda x: x[0],
)

contrib_cop = st.sidebar.number_input(
    "Aporte mensual (COP)",
    min_value=50_000,
    max_value=50_000_000,
    value=100_000,
    step=50_000,
)

label, price_col, currency = asset
st.subheader(f"Simulación: {label}")

sim = simulate_dca(df, price_col=price_col, contrib_cop=contrib_cop, currency=currency)

# -------------------------
# KPIs base (COP)
# -------------------------
final_value_cop = float(sim["value_cop"].iloc[-1])
total_contrib_cop = float(sim["contrib_cop_cum"].iloc[-1])
gain_cop = final_value_cop - total_contrib_cop
gain_pct = (final_value_cop / total_contrib_cop - 1) if total_contrib_cop > 0 else 0.0

# Métricas riesgo
cagr = cagr_from_series(sim["value_cop"])
rets = monthly_returns(sim["value_cop"])
vol_ann = (rets.std() * (12 ** 0.5)) if rets.dropna().shape[0] > 2 else float("nan")
maxdd = max_drawdown_from_value(sim["value_cop"])
pos_months = (rets.dropna() > 0).mean() if rets.dropna().shape[0] else float("nan")

# Si es USD, métricas en moneda del activo
final_value_asset = float(sim["value_asset"].iloc[-1])  # USD para ETFs
total_contrib_asset = float(sim["contrib_asset"].sum())
gain_asset = final_value_asset - total_contrib_asset

# -------------------------
# KPIs sin recorte (HTML) + grids 3 y 4 columnas
# -------------------------
st.markdown("""
<style>
.kpi-grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.kpi-grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.kpi-card { padding: 14px 16px; border-radius: 14px; border: 1px solid rgba(255,255,255,0.10); background: rgba(255,255,255,0.03); }
.kpi-label { font-size: 0.85rem; opacity: 0.8; margin-bottom: 6px; }
.kpi-value { font-size: 1.45rem; font-weight: 700; line-height: 1.1; word-break: break-word; }
.kpi-sub { font-size: 0.8rem; opacity: 0.75; margin-top: 6px; }
</style>
""", unsafe_allow_html=True)

def kpi_card(label: str, value: str, sub: str = "") -> str:
    sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
    return (
        '<div class="kpi-card">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'{sub_html}'
        '</div>'
    )

def kpi_grid(cards: list[str], cols: int = 3) -> None:
    cls = "kpi-grid-3" if cols == 3 else "kpi-grid-4"
    html = f'<div class="{cls}">' + "".join(cards) + "</div>"
    st.markdown(html, unsafe_allow_html=True)

# Fila 1: 3 valores (COP grandes)
kpi_grid([
    kpi_card("Valor final (COP)", fmt_int_es(final_value_cop)),
    kpi_card("Aportes (COP)", fmt_int_es(total_contrib_cop)),
    kpi_card("Ganancia (COP)", fmt_int_es(gain_cop), sub=fmt_pct_es(gain_pct, dec=1)),
], cols=3)

st.markdown("<br>", unsafe_allow_html=True)

# Fila 2: 4 valores (porcentajes cortos)
kpi_grid([
    kpi_card("Max Drawdown", fmt_pct_es(maxdd, dec=1)),
    kpi_card("CAGR aprox", fmt_pct_es(cagr, dec=2) if pd.notna(cagr) else "—"),
    kpi_card("Vol anualizada", fmt_pct_es(vol_ann, dec=2) if pd.notna(vol_ann) else "—"),
    kpi_card("% meses positivos", fmt_pct_es(pos_months, dec=1) if pd.notna(pos_months) else "—"),
], cols=4)

# Vista en USD (si aplica)
if currency.upper() == "USD":
    st.markdown("### Vista en USD (moneda del activo)")
    kpi_grid([
        kpi_card("Valor final (USD)", fmt_float_es(final_value_asset, dec=2)),
        kpi_card("Aportes (USD)", fmt_float_es(total_contrib_asset, dec=2)),
        kpi_card("Ganancia (USD)", fmt_float_es(gain_asset, dec=2)),
    ], cols=3)

# -------------------------
# Gráfico principal
# -------------------------
fig = px.line(
    sim,
    x="date",
    y=["value_cop", "contrib_cop_cum"],
    title="Valor del portafolio (COP) vs aportes acumulados (COP)",
    labels={"value": "COP", "variable": "Serie"},
)
st.plotly_chart(fig, use_container_width=True)

# Extra: si es USD, gráfico en USD también
if currency.upper() == "USD":
    fig2 = px.line(
        sim,
        x="date",
        y=["value_asset", "contrib_asset"],
        title="Valor del portafolio (USD) vs aportes mensuales (USD)",
        labels={"value": "USD", "variable": "Serie"},
    )
    st.plotly_chart(fig2, use_container_width=True)

# Tabla
with st.expander("Ver tabla de simulación (últimos 24 meses)"):
    show_cols = [
        "date", "price", "trm",
        "contrib_cop", "contrib_asset",
        "units_bought", "units",
        "value_asset", "value_cop",
        "contrib_cop_cum"
    ]
    st.dataframe(sim[show_cols].tail(24), use_container_width=True)

st.caption(
    "Notas: compra a precio fin de mes. Para ETFs (USD), el aporte en COP se convierte a USD usando TRM del mes."
)
