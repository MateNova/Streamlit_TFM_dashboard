import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

from src.app_state import sidebar_controls
from src.ui_cards import inject_kpi_cards_css, kpi_card_html, render_kpi_cards
from src.utils_fmt import format_es_number, format_date_yyyy_mm
from src.theme import KPI_ACTIVE_COLORS as COLORS, ASSET_COLORS


# -----------------------------
# Helpers
# -----------------------------
def _to_num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def _monthly_returns(price: pd.Series) -> pd.Series:
    p = _to_num(price)
    return p.pct_change()


def _ann_vol(r: pd.Series) -> float:
    r = _to_num(r).dropna()
    if len(r) < 24:
        return np.nan
    return float(r.std(ddof=0) * np.sqrt(12))


def _pct_pos(r: pd.Series) -> float:
    r = _to_num(r).dropna()
    if len(r) < 6:
        return np.nan
    return float((r > 0).mean() * 100)


def _best_month(r: pd.Series) -> float:
    r = _to_num(r).dropna()
    if len(r) < 6:
        return np.nan
    return float(r.max() * 100)


def _worst_month(r: pd.Series) -> float:
    r = _to_num(r).dropna()
    if len(r) < 6:
        return np.nan
    return float(r.min() * 100)


# -----------------------------
# Page
# -----------------------------
st.set_page_config(page_title="6 Heatmap de retornos mensuales", layout="wide")
st.title("6) Heatmap de retornos mensuales (rachas buenas y malas)")

df, selected_assets = sidebar_controls(default_source="pkl", allow_asset_select=True)

required = {"date", "trm_cop"}
missing = required - set(df.columns)
if missing:
    st.error(f"Faltan columnas mínimas en el dataset: {sorted(list(missing))}")
    st.stop()

df = df.copy()
df["date"] = pd.to_datetime(df["date"]).dt.to_period("M").dt.to_timestamp("M")
df = df.sort_values("date").reset_index(drop=True)

# Activos disponibles (como en el resto del app)
ASSET_MAP = {
    "colcap": ("COLCAP", "colcap"),
    "voo_usd": ("VOO", "voo_usd"),
    "vti_usd": ("VTI", "vti_usd"),
    "vt_usd": ("VT", "vt_usd"),
}

if not selected_assets:
    selected_assets = ["colcap", "voo_usd", "vti_usd", "vt_usd"]

labels, cols = [], []
for a in selected_assets:
    if a in ASSET_MAP:
        lab, col = ASSET_MAP[a]
        labels.append(lab)
        cols.append(col)

# Selector didáctico (un activo a la vez para el heatmap)
st.markdown(
    """
**Idea clave:** el rendimiento no es una línea “suave”.  
Hay meses muy buenos y meses muy malos. El heatmap lo muestra claro, y por eso **aportar mes a mes (DCA)** suele ser más realista que “adivinar el mejor momento”.
"""
)

choice = st.selectbox("Selecciona un activo para ver su heatmap", options=labels, index=0)
choice_color = COLORS.get(choice, "#999999")

# Precios en COP (para que sea coherente con el público colombiano)
trm = _to_num(df["trm_cop"])
price = None

if choice == "COLCAP":
    price = _to_num(df["colcap"])
else:
    # ETF USD -> COP
    col = {"VOO": "voo_usd", "VTI": "vti_usd", "VT": "vt_usd"}[choice]
    price = _to_num(df[col]) * trm

tmp = pd.DataFrame({"date": df["date"], "price": price}).dropna().copy()
tmp = tmp.sort_values("date")

tmp["ret"] = _monthly_returns(tmp["price"]) * 100
tmp = tmp.dropna(subset=["ret"]).copy()

# -----------------------------
# KPIs (cards)
# -----------------------------
inject_kpi_cards_css()

vol = _ann_vol(tmp["ret"] / 100.0) * 100 if pd.notna(_ann_vol(tmp["ret"] / 100.0)) else np.nan
pos = _pct_pos(tmp["ret"] / 100.0)
best = _best_month(tmp["ret"] / 100.0)
worst = _worst_month(tmp["ret"] / 100.0)

cards = [
    kpi_card_html(
        f"{choice}: mejor mes",
        (f"<b>{format_es_number(best, 1)}%</b>" if pd.notna(best) else "<b>—</b>"),
        "Mayor retorno mensual del periodo.",
        choice_color,
    ),
    kpi_card_html(
        f"{choice}: peor mes",
        (f"<b>{format_es_number(worst, 1)}%</b>" if pd.notna(worst) else "<b>—</b>"),
        "Menor retorno mensual del periodo.",
        choice_color,
    ),
    kpi_card_html(
        f"{choice}: meses positivos",
        (f"<b>{format_es_number(pos, 1)}%</b>" if pd.notna(pos) else "<b>—</b>"),
        "Porcentaje de meses con retorno > 0.",
        choice_color,
    ),
    kpi_card_html(
        f"{choice}: volatilidad anual",
        (f"<b>{format_es_number(vol, 1)}%</b>" if pd.notna(vol) else "<b>—</b>"),
        "Estimación desde retornos mensuales (requiere ≥24 meses).",
        choice_color,
    ),
]
render_kpi_cards(cards)

st.caption(
    f"Rango: **{format_date_yyyy_mm(tmp['date'].min())} → {format_date_yyyy_mm(tmp['date'].max())}** · "
    f"Moneda de análisis: **COP**"
)

# -----------------------------
# Heatmap (años vs meses)
# -----------------------------
st.markdown(
    """
### Heatmap (retornos mensuales)
**Cómo leerlo:** verde = mes positivo, rojo = mes negativo.  
Esto ayuda a entender que invertir tiene **rachas**, no es crecimiento lineal.
"""
)

hm = tmp.copy()
hm["year"] = hm["date"].dt.year
hm["month"] = hm["date"].dt.month

month_names = {
    1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic",
}
hm["Mes"] = hm["month"].map(month_names)

pivot = hm.pivot_table(index="year", columns="Mes", values="ret", aggfunc="mean")

# asegurar orden meses
ordered_months = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"]
pivot = pivot.reindex(columns=ordered_months)

# Convertir índice (años) a string para evitar decimales
pivot.index = pivot.index.astype(str)

fig1 = px.imshow(
    pivot,
    aspect="auto",
    title=f"Heatmap de retornos mensuales — {choice} (COP)",
    labels=dict(x="Mes", y="Año", color="Retorno mensual (%)"),
    color_continuous_scale="RdYlGn",
    zmin=-20, zmax=20,
)

# Forzar eje Y categórico (años sin decimales)
fig1.update_yaxes(type="category")
fig1.update_layout(margin=dict(l=10, r=10, t=60, b=10))
st.plotly_chart(fig1, use_container_width=True)



# -----------------------------
# Gráfica 2: Retorno anual (barras con color por signo)
# -----------------------------
st.markdown(
    """
### Retorno anual por activo
Las barras muestran el rendimiento **año a año**.
- Color base: año positivo  
- Rojo: año negativo  
**Nota:** si el último año no está completo (no hay diciembre), se marca como “parcial”.
"""
)

yy = tmp[["date", "price"]].dropna().copy()
yy["year"] = yy["date"].dt.year

# último dato disponible por año
yy_end = yy.groupby("year", as_index=False).last()

# retorno anual (fin de año vs fin de año anterior)
yy_end["ret_anual"] = yy_end["price"].pct_change() * 100
yy_end = yy_end.dropna(subset=["ret_anual"]).copy()

# detectar si el último año está completo (diciembre)
last_year = int(yy["year"].max())
last_year_last_month = int(yy[yy["year"] == last_year]["date"].max().month)
is_last_year_partial = last_year_last_month != 12

# etiqueta de año: marcar último año como parcial si aplica
yy_end["year_label"] = yy_end["year"].astype(str)
if is_last_year_partial:
    yy_end.loc[yy_end["year"] == last_year, "year_label"] = f"{last_year} (parcial)"

# Color por signo
yy_end["color"] = np.where(
    yy_end["ret_anual"] >= 0,
    choice_color,
    "#d62728",
)

fig2 = px.bar(
    yy_end,
    x="year_label",
    y="ret_anual",
    title=f"Retorno anual (%) — {choice} (en COP)",
)

fig2.update_traces(
    marker_color=yy_end["color"],
    texttemplate="%{y:.1f}%",
    textposition="outside",
    cliponaxis=False,
    hovertemplate="Año: %{x}<br>Retorno: %{y:.1f}%<extra></extra>",
)

fig2.update_layout(
    margin=dict(l=10, r=10, t=60, b=10),
    showlegend=False,
    xaxis_title="",
    yaxis_title="Retorno anual (%)",
)

# Forzar eje X categórico (evita 2023.5, 2024.5...)
fig2.update_xaxes(type="category")

st.plotly_chart(fig2, use_container_width=True)

# -----------------------------
# Extra (solo ETFs): COP vs USD (comparación anual)
# -----------------------------
if choice != "COLCAP":
    st.markdown(
        """
### ¿Por qué en COP puede verse distinto a USD?
Para ETFs (VOO/VTI/VT) hay dos historias al mismo tiempo:

- **En USD:** rendimiento “puro” del ETF.
- **En COP:** rendimiento del ETF **+** efecto del dólar (TRM).

Cuando el dólar baja (TRM cae), puede “comerse” parte de la ganancia en USD.
"""
    )

    # Precio en USD del ETF (serie original)
    col_usd = {"VOO": "voo_usd", "VTI": "vti_usd", "VT": "vt_usd"}[choice]
    price_usd = _to_num(df[col_usd])

    tmp_usd = pd.DataFrame({"date": df["date"], "price": price_usd}).dropna().copy()
    tmp_usd = tmp_usd.sort_values("date")

    # Retorno mensual USD
    tmp_usd["ret"] = _monthly_returns(tmp_usd["price"]) * 100
    tmp_usd = tmp_usd.dropna(subset=["ret"]).copy()

    # Retorno anual USD (mismo método que COP: fin de año vs fin de año anterior)
    yy_u = tmp_usd[["date", "price"]].dropna().copy()
    yy_u["year"] = yy_u["date"].dt.year
    yy_u_end = yy_u.groupby("year", as_index=False).last()
    yy_u_end["ret_anual"] = yy_u_end["price"].pct_change() * 100
    yy_u_end = yy_u_end.dropna(subset=["ret_anual"]).copy()

    # Etiqueta "parcial" si aplica en USD (misma regla)
    last_year_u = int(yy_u["year"].max())
    last_year_u_last_month = int(yy_u[yy_u["year"] == last_year_u]["date"].max().month)
    is_last_year_u_partial = last_year_u_last_month != 12

    yy_u_end["year_label"] = yy_u_end["year"].astype(str)
    if is_last_year_u_partial:
        yy_u_end.loc[yy_u_end["year"] == last_year_u, "year_label"] = f"{last_year_u} (parcial)"

    # Colores por signo (USD usa el mismo color base del activo)
    yy_u_end["color"] = np.where(yy_u_end["ret_anual"] >= 0, choice_color, "#d62728")

    # Alinear años comunes entre COP y USD (para comparar manzana con manzana)
    cop_years = set(yy_end["year_label"].astype(str).tolist())
    usd_years = set(yy_u_end["year_label"].astype(str).tolist())
    common = [y for y in yy_end["year_label"].astype(str).tolist() if y in usd_years]

    yy_c_plot = yy_end[yy_end["year_label"].astype(str).isin(common)].copy()
    yy_u_plot = yy_u_end[yy_u_end["year_label"].astype(str).isin(common)].copy()

    colA, colB = st.columns(2)

    with colA:
        fig_c = px.bar(
            yy_c_plot,
            x="year_label",
            y="ret_anual",
            title=f"Retorno anual (%) — {choice} en COP",
        )
        fig_c.update_traces(
            marker_color=yy_c_plot["color"],
            texttemplate="%{y:.1f}%",
            textposition="outside",
            cliponaxis=False,
            hovertemplate="Año: %{x}<br>Retorno: %{y:.1f}%<extra></extra>",
        )
        fig_c.update_layout(
            margin=dict(l=10, r=10, t=60, b=10),
            showlegend=False,
            xaxis_title="",
            yaxis_title="Retorno anual (%)",
        )
        fig_c.update_xaxes(type="category")
        st.plotly_chart(fig_c, use_container_width=True)

    with colB:
        fig_u = px.bar(
            yy_u_plot,
            x="year_label",
            y="ret_anual",
            title=f"Retorno anual (%) — {choice} en USD",
        )
        fig_u.update_traces(
            marker_color=yy_u_plot["color"],
            texttemplate="%{y:.1f}%",
            textposition="outside",
            cliponaxis=False,
            hovertemplate="Año: %{x}<br>Retorno: %{y:.1f}%<extra></extra>",
        )
        fig_u.update_layout(
            margin=dict(l=10, r=10, t=60, b=10),
            showlegend=False,
            xaxis_title="",
            yaxis_title="Retorno anual (%)",
        )
        fig_u.update_xaxes(type="category")
        st.plotly_chart(fig_u, use_container_width=True)


# -----------------------------
# Tabla: últimos 24 meses (formato ancho por activo)
# -----------------------------
st.markdown("### Detalle comparativo (últimos 24 meses)")
st.caption("Comparación mensual en COP para **todos los activos seleccionados** (valor y retorno mensual).")

# Base con últimos 24 meses del rango seleccionado
base = pd.DataFrame({"date": df["date"]}).dropna().copy()
base = base.sort_values("date").tail(24).reset_index(drop=True)
base["Mes"] = base["date"].apply(format_date_yyyy_mm)

out = pd.DataFrame({"Mes": base["Mes"]})
base_dates = base["date"].values

for lab, col in zip(labels, cols):

    # precio en COP
    if lab == "COLCAP":
        price_series = _to_num(df["colcap"])
    else:
        price_series = _to_num(df[col]) * _to_num(df["trm_cop"])

    tmp_a = pd.DataFrame({
        "date": df["date"],
        f"{lab} (COP)": price_series
    }).dropna().sort_values("date").copy()

    # retorno mensual %
    tmp_a[f"{lab} (%)"] = tmp_a[f"{lab} (COP)"].pct_change() * 100

    # quedarnos con los mismos 24 meses de base (por fecha)
    tmp_a = tmp_a[tmp_a["date"].isin(base_dates)].copy()

    # merge al output (por Mes)
    tmp_a["Mes"] = tmp_a["date"].apply(format_date_yyyy_mm)
    tmp_a = tmp_a[["Mes", f"{lab} (COP)", f"{lab} (%)"]]

    out = out.merge(tmp_a, on="Mes", how="left")

# ---- Styler: texto verde/rojo SOLO en columnas (%) ----
pct_cols = [c for c in out.columns if c.endswith("(%)")]

def _color_sign(v):
    if pd.isna(v):
        return ""
    return "color: #2ca02c; font-weight: 700;" if v >= 0 else "color: #d62728; font-weight: 700;"

fmt_map = {}
for c in out.columns:
    if c.endswith("(COP)"):
        fmt_map[c] = lambda x: format_es_number(x, 0) if pd.notna(x) else ""
    elif c.endswith("(%)"):
        fmt_map[c] = lambda x: f"{format_es_number(x, 2)}%" if pd.notna(x) else ""

styler = (
    out.style
    .applymap(_color_sign, subset=pct_cols)
    .format(fmt_map)
    .hide(axis="index")
)

st.dataframe(styler, use_container_width=True)


# Notas
with st.expander("Notas (simple)"):
    st.markdown(
        """
- El heatmap muestra por qué invertir no es “subir siempre”: hay meses rojos inevitables y meses muy buenos.
- Por eso, **aportar mes a mes (DCA)** reduce el riesgo de entrar justo en un mal momento.
- En ETFs internacionales hay **dos efectos simultáneos**:
  - **Rendimiento del activo** (en USD).
  - **Efecto del dólar (TRM)** al convertir a COP.
- Cuando el dólar baja, una buena rentabilidad en USD puede verse **reducida o anulada en COP**.
- Cuando el dólar sube, el efecto puede ser el contrario y **amplificar las ganancias**.
- Para ver cómo estos efectos se traducen en dinero real aportando cada mes, revisa la página **DCA Comparativo**.
"""
    )
