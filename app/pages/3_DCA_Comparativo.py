import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

from src.app_state import sidebar_controls
from src.dca import simulate_dca_many, cagr_from_series, monthly_returns, max_drawdown_from_value
from src.ui_cards import inject_kpi_cards_css, kpi_card_html, render_kpi_cards


# -------------------------
# Reglas de validez de métricas (para evitar números engañosos)
# -------------------------
MIN_YEARS_FOR_CAGR = 3.0   # recomendado: >= 3 años
MIN_MONTHS_FOR_VOL = 24    # recomendado: >= 24 meses
MIN_MONTHS_FOR_MAXDD = 6   # opcional: si quieres evitar maxdd en ventanas ridículas

# -------------------------
# Formato ES
# -------------------------
def fmt_int_es(x: float) -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"{x:,.0f}".replace(",", ".")

def fmt_float_es(x: float, dec: int = 2) -> str:
    if x is None or pd.isna(x):
        return "—"
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def fmt_pct_es(x: float, dec: int = 2) -> str:
    if x is None or pd.isna(x):
        return "—"
    return fmt_float_es(x * 100, dec=dec) + "%"

# -------------------------
# Colores fijos por activo (1 color = 1 activo)
# -------------------------
from src.theme import KPI_ACTIVE_COLORS as COLORS

st.set_page_config(page_title="3 DCA Comparativo", layout="wide")
st.title("3) DCA Comparativo (COLCAP vs VOO vs VTI vs VT)")

df, _ = sidebar_controls(default_source="pkl", allow_asset_select=False)

st.sidebar.header("Simulación DCA")
contrib_cop = st.sidebar.number_input(
    "Aporte mensual",
    min_value=50_000,
    max_value=50_000_000,
    value=100_000,
    step=50_000,
)

# Qué activos comparar
specs = [
    {"name": "COLCAP", "price_col": "colcap", "currency": "COP"},
    {"name": "VOO", "price_col": "voo_usd", "currency": "USD"},
    {"name": "VTI", "price_col": "vti_usd", "currency": "USD"},
    {"name": "VT", "price_col": "vt_usd", "currency": "USD"},
]

# Simular todos
sims = simulate_dca_many(df, specs, contrib_cop=contrib_cop)

# Horizonte real del rango seleccionado (común para todos)
n_months = int(df["date"].dt.to_period("M").nunique())
years = n_months / 12.0

# Construir serie comparativa (valor en COP)
plot_df = pd.DataFrame({"date": list(sims.values())[0]["date"]})
for name, sim in sims.items():
    plot_df[name] = sim["value_cop"].values

# -------------------------
# Tabla de KPIs por activo (numérica)
# -------------------------
rows = []
for sp in specs:
    name = sp["name"]
    sim = sims[name]

    final_cop = float(sim["value_cop"].iloc[-1])
    contrib_cop_cum = float(sim["contrib_cop_cum"].iloc[-1])
    gain_cop = final_cop - contrib_cop_cum
    gain_pct = (final_cop / contrib_cop_cum - 1) if contrib_cop_cum > 0 else np.nan

    rets = monthly_returns(sim["value_cop"])

    # % meses positivos (sí se puede mostrar casi siempre, pero evita NaNs)
    pos_months = (rets.dropna() > 0).mean() if rets.dropna().shape[0] else np.nan

    # CAGR: solo si el horizonte es suficientemente largo
    if years >= MIN_YEARS_FOR_CAGR:
        cagr = cagr_from_series(sim["value_cop"])
    else:
        cagr = np.nan

    # Vol anual: solo si hay suficientes meses
    if n_months >= MIN_MONTHS_FOR_VOL and rets.dropna().shape[0] >= (MIN_MONTHS_FOR_VOL - 1):
        vol_ann = rets.std() * (12 ** 0.5)
    else:
        vol_ann = np.nan

    # MaxDD: opcional condicionar para que no salga 0% raro en ventanas cortas
    if n_months >= MIN_MONTHS_FOR_MAXDD:
        maxdd = max_drawdown_from_value(sim["value_cop"])
    else:
        maxdd = np.nan

    rows.append({
        "Activo": name,
        "Valor final (COP)": final_cop,
        "Aportes (COP)": contrib_cop_cum,
        "Ganancia (COP)": gain_cop,
        "Ganancia (%)": gain_pct,
        "CAGR aprox": cagr,
        "Vol anual": vol_ann,
        "MaxDD": maxdd,
        "% meses +": pos_months,
    })

kpi = pd.DataFrame(rows)


# -------------------------
# KPIs visuales (4 tarjetas) ordenadas por Ganancia (%)
# -------------------------
inject_kpi_cards_css()

kpi_sorted_cards = kpi.sort_values("Ganancia (%)", ascending=False).reset_index(drop=True)

cards_html = []
for _, r in kpi_sorted_cards.iterrows():
    name = str(r["Activo"])
    final_cop = float(r["Valor final (COP)"])
    gain_pct = float(r["Ganancia (%)"])

    color = COLORS.get(name, "#999999")

    main = f"{fmt_int_es(final_cop)} COP"
    sub = f"Ganancia: <b>{fmt_pct_es(gain_pct, dec=1)}</b>"

    cards_html.append(
        kpi_card_html(
            title=name,
            main=main,
            sub=sub,
            color=color,
        )
    )

render_kpi_cards(cards_html)


# -------------------------
# Gráfico principal (4 activos) con colores fijos
# -------------------------
st.subheader("Evolución del portafolio con DCA (valor en COP)")

st.markdown(
    """
**¿Qué responde esta gráfica?**  
Si hubieras aportado la **misma cantidad en COP cada mes**, ¿cuánto dinero habrías acumulado en cada alternativa?

**Cómo leerla:**
- Todas las líneas parten “cerca” porque el DCA empieza con pocos aportes.
- La separación entre líneas muestra quién terminó con **más dinero** (no quién “subió más %” como precio).
- Para ETFs en USD: cada mes el aporte COP se convierte a USD con la **TRM del mes**, se compra el ETF y luego se vuelve a medir en COP.
"""
)

# Lectura rápida: quién termina arriba/abajo (final_value_cop)
finals = {sp["name"]: float(sims[sp["name"]]["value_cop"].iloc[-1]) for sp in specs}
best_name = max(finals, key=finals.get)
worst_name = min(finals, key=finals.get)

st.info(
    f"Lectura rápida del rango: el que más dinero acumuló fue **{best_name}** "
    f"({fmt_int_es(finals[best_name])} COP) y el que menos fue **{worst_name}** "
    f"({fmt_int_es(finals[worst_name])} COP)."
)

fig = go.Figure()
for sp in specs:
    name = sp["name"]
    fig.add_trace(go.Scatter(
        x=plot_df["date"],
        y=plot_df[name],
        mode="lines",
        name=name,
        line=dict(color=COLORS[name], width=2.5),
    ))

fig.update_layout(
    title="DCA comparativo - Valor del portafolio en COP",
    xaxis_title="",
    yaxis_title="COP",
    legend_title="Activo",
    hovermode="x unified",
)
st.plotly_chart(fig, use_container_width=True)

st.caption("Nota: ETFs en USD se convierten a COP usando TRM fin de mes del mismo periodo. Esta gráfica es ‘resultado económico con aportes’, no ‘rendimiento del precio’.")


# -------------------------
# Winner vs Loser vs Ahorro simple (2 gráficos en horizontal)
# -------------------------
st.subheader("Comparación clara: inversión vs ahorro simple")

st.markdown(
    """
**¿Qué responde esta sección?**  
Aquí comparamos el **mejor** y el **peor** del DCA contra el “ahorro simple” (guardar la plata sin invertir).

**Cómo leerla:**
- **Ahorro simple** = aportes acumulados (línea “piso”).
- Si la línea del activo está por encima del ahorro simple ⇒ **hubo ganancia**.
- Si está por debajo ⇒ **hubo pérdida**, a pesar de aportar mes a mes.
"""
)

winner_name = kpi_sorted_cards.loc[0, "Activo"]
loser_name  = kpi_sorted_cards.loc[len(kpi_sorted_cards) - 1, "Activo"]

any_sim = next(iter(sims.values()))
savings = any_sim[["date", "contrib_cop_cum"]].rename(columns={"contrib_cop_cum": "Ahorro simple"})

def build_compare_df(name: str) -> pd.DataFrame:
    sim = sims[name][["date", "value_cop"]].rename(columns={"value_cop": name})
    out = savings.merge(sim, on="date", how="inner")
    out["Promedio 4 activos"] = plot_df[[sp["name"] for sp in specs]].mean(axis=1).values
    return out

# Lectura rápida: diferencia final vs ahorro simple (COP)
last_savings = float(savings["Ahorro simple"].iloc[-1])
last_win = float(sims[winner_name]["value_cop"].iloc[-1])
last_lose = float(sims[loser_name]["value_cop"].iloc[-1])

st.info(
    f"Lectura rápida: al final del rango, **{winner_name}** quedó "
    f"{'por encima' if last_win >= last_savings else 'por debajo'} del ahorro simple por "
    f"**{fmt_int_es(abs(last_win - last_savings))} COP**. "
    f"En cambio **{loser_name}** quedó "
    f"{'por encima' if last_lose >= last_savings else 'por debajo'} por "
    f"**{fmt_int_es(abs(last_lose - last_savings))} COP**."
)

colA, colB = st.columns(2)

with colA:
    df_w = build_compare_df(winner_name)
    fig_w = go.Figure()
    fig_w.add_trace(go.Scatter(
        x=df_w["date"], y=df_w[winner_name], mode="lines",
        name=winner_name, line=dict(color=COLORS[winner_name], width=2.5)
    ))
    fig_w.add_trace(go.Scatter(
        x=df_w["date"], y=df_w["Ahorro simple"], mode="lines",
        name="Ahorro simple", line=dict(color=COLORS.get("Ahorro simple", "#7f7f7f"), width=2)
    ))
    fig_w.add_trace(go.Scatter(
        x=df_w["date"], y=df_w["Promedio 4 activos"], mode="lines",
        name="Promedio 4 activos",
        line=dict(color=COLORS.get("Promedio 4 activos", "#bcbd22"), width=1.8, dash="dot")
    ))
    fig_w.update_layout(
        title=f"Mayor ganancia (DCA): {winner_name} vs Ahorro simple",
        hovermode="x unified",
        xaxis_title="",
        yaxis_title="COP",
    )
    st.plotly_chart(fig_w, use_container_width=True)

with colB:
    df_l = build_compare_df(loser_name)
    fig_l = go.Figure()
    fig_l.add_trace(go.Scatter(
        x=df_l["date"], y=df_l[loser_name], mode="lines",
        name=loser_name, line=dict(color=COLORS[loser_name], width=2.5)
    ))
    fig_l.add_trace(go.Scatter(
        x=df_l["date"], y=df_l["Ahorro simple"], mode="lines",
        name="Ahorro simple", line=dict(color=COLORS.get("Ahorro simple", "#7f7f7f"), width=2)
    ))
    fig_l.add_trace(go.Scatter(
        x=df_l["date"], y=df_l["Promedio 4 activos"], mode="lines",
        name="Promedio 4 activos",
        line=dict(color=COLORS.get("Promedio 4 activos", "#bcbd22"), width=1.8, dash="dot")
    ))
    fig_l.update_layout(
        title=f"Menor ganancia (DCA): {loser_name} vs Ahorro simple",
        hovermode="x unified",
        xaxis_title="",
        yaxis_title="COP",
    )
    st.plotly_chart(fig_l, use_container_width=True)

st.caption("Ahorro simple = aportes acumulados sin inversión (sin rentabilidad). Promedio 4 activos = referencia visual, no es un portafolio real.")


# -------------------------
# Tabla KPI con sombreado (mejor/peor + MaxDD + Vol)
# -------------------------
st.subheader("KPIs por activo (DCA)")

st.markdown(
    f"""
**Cómo leer esta tabla (sin enredarse):**
- **Ganancia (%)**: qué tanto crecieron tus aportes (resultado DCA).
- **CAGR aprox**: crecimiento anual compuesto (solo si el rango es largo).
- **Vol anual**: qué tan “movido” fue el camino (más = más incertidumbre).
- **MaxDD**: peor caída desde un máximo (más negativo = peor susto).
- **% meses +**: proporción de meses con retorno positivo.

**Horizonte del análisis:** {n_months} meses (~{years:.1f} años).  
*CAGR se muestra si ≥ {MIN_YEARS_FOR_CAGR} años. Vol si ≥ {MIN_MONTHS_FOR_VOL} meses.*
"""
)

# Trabajamos SIEMPRE con numérico para estilos
kpi_display = kpi.copy()

# Orden recomendado para lectura rápida
kpi_display = kpi_display.sort_values("Ganancia (%)", ascending=False).reset_index(drop=True)

def _norm_01(s: pd.Series) -> pd.Series:
    s = pd.to_numeric(s, errors="coerce")
    s = s.replace([np.inf, -np.inf], np.nan)
    if s.dropna().empty:
        return s
    mn, mx = s.min(), s.max()
    if pd.isna(mn) or pd.isna(mx) or mx == mn:
        return pd.Series(1.0, index=s.index)
    return (s - mn) / (mx - mn)

def style_kpi(df_: pd.DataFrame) -> pd.DataFrame:
    styles = pd.DataFrame("", index=df_.index, columns=df_.columns)

    # indices de mejor/peor por Ganancia (%)
    g = pd.to_numeric(df_["Ganancia (%)"], errors="coerce")
    best_idx = g.idxmax() if g.dropna().shape[0] else None
    worst_idx = g.idxmin() if g.dropna().shape[0] else None

    # --- Resaltar fila completa mejor/peor (sutil) ---
    if best_idx is not None:
        styles.loc[best_idx, :] += "border: 1px solid rgba(46,204,113,0.45);"
    if worst_idx is not None:
        styles.loc[worst_idx, :] += "border: 1px solid rgba(231,76,60,0.40);"

    # --- Ganancia (%) por signo (verde/rojo con intensidad) ---
    pos = g[g >= 0].dropna()
    neg = g[g < 0].dropna()

    if len(pos) > 0:
        pos_norm = _norm_01(pos)
        for i, v in pos_norm.items():
            alpha = 0.10 + 0.25 * float(v)  # 0.10..0.35
            fw = "700" if (best_idx is not None and i == best_idx) else "400"
            styles.loc[i, "Ganancia (%)"] += f"background-color: rgba(46, 204, 113, {alpha}); font-weight:{fw};"

    if len(neg) > 0:
        magn = (-neg)  # magnitud del negativo
        neg_norm = _norm_01(magn)
        for i, v in neg_norm.items():
            alpha = 0.10 + 0.25 * float(v)
            fw = "700" if (worst_idx is not None and i == worst_idx) else "400"
            styles.loc[i, "Ganancia (%)"] += f"background-color: rgba(231, 76, 60, {alpha}); font-weight:{fw};"

    # --- MaxDD (ámbar por magnitud |dd|) ---
    dd = pd.to_numeric(df_["MaxDD"], errors="coerce")
    dd_magn = dd.abs()
    dd_norm = _norm_01(dd_magn)
    for i, v in dd_norm.dropna().items():
        alpha = 0.08 + 0.22 * float(v)  # más suave
        styles.loc[i, "MaxDD"] += f"background-color: rgba(243, 156, 18, {alpha});"

    # --- Vol anual (gris-azulado suave por nivel) ---
    vol = pd.to_numeric(df_["Vol anual"], errors="coerce")
    vol_norm = _norm_01(vol)
    for i, v in vol_norm.dropna().items():
        alpha = 0.06 + 0.18 * float(v)
        styles.loc[i, "Vol anual"] += f"background-color: rgba(52, 152, 219, {alpha});"

    return styles

# Styler (sobre numérico)
styler = (
    kpi_display.style
    .apply(style_kpi, axis=None)
    .format({
        "Valor final (COP)": lambda x: fmt_int_es(x),
        "Aportes (COP)": lambda x: fmt_int_es(x),
        "Ganancia (COP)": lambda x: fmt_int_es(x),
        "Ganancia (%)": lambda x: fmt_pct_es(x, dec=1),
        "CAGR aprox": lambda x: fmt_pct_es(x, dec=2) if pd.notna(x) else "—",
        "Vol anual": lambda x: fmt_pct_es(x, dec=2) if pd.notna(x) else "—",
        "MaxDD": lambda x: fmt_pct_es(x, dec=1) if pd.notna(x) else "—",
        "% meses +": lambda x: fmt_pct_es(x, dec=1) if pd.notna(x) else "—",
    })
)

st.dataframe(styler, use_container_width=True)

st.caption(
    "Nota: esto resume el resultado del DCA en el rango elegido. "
    "En ventanas cortas, algunas métricas (CAGR/Vol) se ocultan para no mostrar números engañosos."
)


# -------------------------
# Detalle de simulación (limpio, explicado y formateado ES)
# -------------------------
with st.expander("Detalle de simulación (elige un activo)"):
    pick = st.selectbox("Activo", options=[sp["name"] for sp in specs])

    sim_df = sims[pick].copy()

    st.markdown(
        "Aquí ves el **detalle de las 24 últimas compras mensuales (DCA)**: "
        "cómo se convierte el aporte, cuántas unidades se compran y cómo evoluciona el valor acumulado."
    )

    # Columnas a mostrar (ordenadas y útiles)
    show_cols = [
        "date",
        "price",
        "trm",
        "contrib_cop",
        "contrib_asset",
        "units_bought",
        "units",
        "value_asset",
        "value_cop",
        "contrib_cop_cum",
    ]
    show_cols = [c for c in show_cols if c in sim_df.columns]

    view = sim_df[show_cols].tail(24).copy()

    # Date sin hora
    if "date" in view.columns:
        view["date"] = pd.to_datetime(view["date"], errors="coerce").dt.date

    # ---------- Formato ES ----------
    def _fmt_es_num(x, dec: int = 2) -> str:
        if x is None or pd.isna(x):
            return "—"
        s = f"{float(x):,.{dec}f}"
        return s.replace(",", "X").replace(".", ",").replace("X", ".")

    def _fmt_es_int(x) -> str:
        if x is None or pd.isna(x):
            return "—"
        return f"{float(x):,.0f}".replace(",", ".")

    def _fmt_es_6(x) -> str:
        if x is None or pd.isna(x):
            return "—"
        return _fmt_es_num(x, dec=6)

    # Mapa de formatos por columna
    fmt_map = {}

    if "price" in view.columns:
        fmt_map["price"] = (lambda v: _fmt_es_num(v, 2))     # 2 dec
    if "trm" in view.columns:
        fmt_map["trm"] = (lambda v: _fmt_es_num(v, 2))       # 2 dec

    if "contrib_cop" in view.columns:
        fmt_map["contrib_cop"] = _fmt_es_int                # COP: entero
    if "contrib_cop_cum" in view.columns:
        fmt_map["contrib_cop_cum"] = _fmt_es_int            # COP acumulado: entero

    # ✅ Siempre con 2 decimales (como pediste)
    if "contrib_asset" in view.columns:
        fmt_map["contrib_asset"] = (lambda v: _fmt_es_num(v, 2))
    if "value_asset" in view.columns:
        fmt_map["value_asset"] = (lambda v: _fmt_es_num(v, 2))
    if "value_cop" in view.columns:
        fmt_map["value_cop"] = (lambda v: _fmt_es_num(v, 2))

    # Unidades: alta precisión para no “aplanar”
    if "units_bought" in view.columns:
        fmt_map["units_bought"] = _fmt_es_6
    if "units" in view.columns:
        fmt_map["units"] = _fmt_es_6

    # Mostrar tabla con estilos/formatos
    styler = view.style.format(fmt_map)
    st.dataframe(styler, use_container_width=True)

    st.markdown(
        """
**¿Qué significa cada columna?**

- **date**: fecha fin de mes (momento de la compra).
- **price**: precio del activo ese mes (COP para COLCAP, USD para ETFs).
- **trm**: TRM del mes (COP/USD).
- **contrib_cop**: aporte mensual fijo en COP.
- **contrib_asset**: aporte en moneda del activo (ETFs: COP ÷ TRM).
- **units_bought**: unidades compradas ese mes.
- **units**: unidades acumuladas.
- **value_asset**: valor del portafolio en moneda del activo.
- **value_cop**: valor del portafolio expresado en COP.
- **contrib_cop_cum**: aportes acumulados en COP.
"""
    )
