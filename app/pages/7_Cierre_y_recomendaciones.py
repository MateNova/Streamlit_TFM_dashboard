import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

from src.io import load_data
from src.dca import simulate_dca_many
from src.utils_fmt import format_es_number, format_es_int, format_date_yyyy_mm
from src.ui_cards import inject_kpi_cards_css, kpi_card_html, render_kpi_cards


# -----------------------------
# Colores oficiales (consistentes)
# -----------------------------
ASSET_COLORS = {
    "COLCAP": "#1f77b4",  # azul
    "VOO": "#ff7f0e",     # naranja
    "VTI": "#2ca02c",     # verde
    "VT": "#9467bd",      # morado
}

SPECS = [
    {"name": "COLCAP", "price_col": "colcap",   "currency": "COP"},
    {"name": "VOO",    "price_col": "voo_usd",  "currency": "USD"},
    {"name": "VTI",    "price_col": "vti_usd",  "currency": "USD"},
    {"name": "VT",     "price_col": "vt_usd",   "currency": "USD"},
]


# -----------------------------
# Helpers
# -----------------------------
def _to_num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def _safe_df_for_specs(df: pd.DataFrame) -> pd.DataFrame:
    need = {"date", "trm_cop", "colcap", "voo_usd", "vti_usd", "vt_usd"}
    missing = need - set(df.columns)
    if missing:
        st.error(f"Faltan columnas en la base: {sorted(list(missing))}")
        st.stop()

    d = df.copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.to_period("M").dt.to_timestamp("M")
    d = d.sort_values("date").reset_index(drop=True)

    # asegurar numéricos
    for c in ["trm_cop", "colcap", "voo_usd", "vti_usd", "vt_usd"]:
        d[c] = _to_num(d[c])

    return d


def _build_kpi_table(sim_dict: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, s in sim_dict.items():
        if s.empty:
            continue
        final_value = float(s["value_cop"].iloc[-1])
        contrib = float(s["contrib_cop_cum"].iloc[-1])
        gain = final_value - contrib
        gain_pct = (gain / contrib * 100) if contrib > 0 else np.nan
        rows.append({
            "Activo": name,
            "Aportes (COP)": contrib,
            "Valor final (COP)": final_value,
            "Ganancia (COP)": gain,
            "Ganancia (%)": gain_pct
        })
    out = pd.DataFrame(rows)
    if not out.empty:
        out = out.sort_values("Valor final (COP)", ascending=False).reset_index(drop=True)
    return out


def _render_cards_from_kpi(kpi: pd.DataFrame, contrib_label: str):
    inject_kpi_cards_css()

    cards = []
    for _, r in kpi.iterrows():
        name = r["Activo"]
        color = ASSET_COLORS.get(name, "#999999")

        main = f"<b>${format_es_int(r['Valor final (COP)'])} COP</b>"
        sub = f"Ganancia: <b>{format_es_number(r['Ganancia (%)'], 1)}%</b>"

        cards.append(
            kpi_card_html(
                f"{name} — {contrib_label}",
                main,
                sub,
                color
            )
        )
    render_kpi_cards(cards)


def _fmt_money_hover(y):
    # Plotly usa separadores US; forzamos formato ES con separators=".,"
    return y


def _style_text_sign(v):
    if pd.isna(v):
        return ""
    return "color:#2ca02c; font-weight:700;" if v >= 0 else "color:#d62728; font-weight:700;"


# -----------------------------
# Page
# -----------------------------
st.set_page_config(page_title="7 Cierre", layout="wide")
st.title("7) Cierre: invertir no es magia, es constancia (DCA)")

st.markdown(
    """
**Mensaje final:**  
Invertir **no te hace rico rápido**, pero la constancia (aportar mes a mes) + tiempo + diversificación
pueden construir un patrimonio grande.

Abajo dejamos un “simulador final” con **todo el histórico** para que veas el efecto del tiempo.
"""
)

# Cargar TODO el histórico (rango fijo)
df_all = load_data(prefer="pkl")
df_all = _safe_df_for_specs(df_all)

start_all = df_all["date"].min()
end_all = df_all["date"].max()

st.caption(f"Rango fijo (histórico completo): **{format_date_yyyy_mm(start_all)} → {format_date_yyyy_mm(end_all)}**")


# -----------------------------
# Resumen breve de lo visto
# -----------------------------
with st.expander("Qué aprendimos en este dashboard (resumen corto)"):
    st.markdown(
        """
- El salario en **COP** puede subir, pero en **USD** puede caer si el dólar sube (TRM).
- El salario “real” depende de la inflación (IPC): subir nominalmente **no garantiza** más poder adquisitivo.
- Invertir tiene **rachas** (meses buenos y malos): por eso el DCA es una estrategia práctica.
- Riesgo importa: drawdowns grandes existen; hay que pensar en horizonte y tolerancia.
- En ETFs internacionales, el rendimiento en COP incluye **mercado + TRM** (puede ayudar o perjudicar).
"""
    )


# -----------------------------
# Simulador final: 4 aportes fijos
# -----------------------------
st.markdown("## Simulador final (DCA) — 4 diferentes aportes mensuales")

tabs = st.tabs(["$50.000/mes", "$100.000/mes", "$500.000/mes", "$1.000.000/mes"])
contribs = [50_000, 100_000, 500_000, 1_000_000]

for tab, contrib in zip(tabs, contribs):
    with tab:
        contrib_label = f"${format_es_int(contrib)}/mes"

        sims = simulate_dca_many(df_all, SPECS, contrib_cop=float(contrib))
        kpi = _build_kpi_table(sims)

        if kpi.empty:
            st.warning("No pude calcular la simulación con el rango actual.")
            continue

        # Cards (valor final + ganancia %)
        _render_cards_from_kpi(kpi, contrib_label)

        # Evolución (líneas) en COP
        st.markdown("### Evolución del valor acumulado (COP)")
        lines = []
        for name, s in sims.items():
            lines.append(pd.DataFrame({
                "date": s["date"],
                "Activo": name,
                "Valor (COP)": s["value_cop"]
            }))
        lines = pd.concat(lines, ignore_index=True).dropna()

        fig = px.line(
            lines,
            x="date",
            y="Valor (COP)",
            color="Activo",
            title=f"Valor del portafolio con aportes {contrib_label} (DCA)",
            color_discrete_map=ASSET_COLORS,
        )
        fig.update_layout(
            hovermode="x unified",
            margin=dict(l=10, r=10, t=60, b=10),
            legend=dict(orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
            separators=".,",  # miles '.' y decimales ','
        )
        fig.update_traces(hovertemplate="%{fullData.name}: %{y:,.0f}<extra></extra>")
        fig.update_xaxes(title_text="", hoverformat="%Y-%m")
        st.plotly_chart(fig, use_container_width=True)

        # Tabla resumen (formato + estilo simple)
        st.markdown("### Tabla resumen (lectura rápida)")

        show = kpi.copy()
        # formateo en tabla ancho no-styler primero (para ordenar bien)
        show["Aportes (COP)"] = pd.to_numeric(show["Aportes (COP)"], errors="coerce")
        show["Valor final (COP)"] = pd.to_numeric(show["Valor final (COP)"], errors="coerce")
        show["Ganancia (COP)"] = pd.to_numeric(show["Ganancia (COP)"], errors="coerce")
        show["Ganancia (%)"] = pd.to_numeric(show["Ganancia (%)"], errors="coerce")

        # styler: texto verde/rojo en Ganancia (%)
        styler = (
            show.style
            .applymap(_style_text_sign, subset=["Ganancia (%)"])
            .format({
                "Aportes (COP)": lambda x: format_es_int(x) if pd.notna(x) else "",
                "Valor final (COP)": lambda x: format_es_int(x) if pd.notna(x) else "",
                "Ganancia (COP)": lambda x: format_es_int(x) if pd.notna(x) else "",
                "Ganancia (%)": lambda x: f"{format_es_number(x, 1)}%" if pd.notna(x) else "",
            })
            .hide(axis="index")
        )
        st.dataframe(styler, use_container_width=True)


# -----------------------------
# Cierre (honesto) + aspectos reales
# -----------------------------
st.markdown("## Lo importante que NO modelamos aquí (para ser justos)")

st.markdown(
    """
Este dashboard muestra la lógica macro (TRM, IPC, rachas, DCA), pero en la vida real hay cosas que también pesan:

- **Comisiones y spreads** (compra/venta, conversión de moneda).
- **Impuestos** (ganancias, dividendos, retenciones).
- **Dividendos**: aquí trabajamos como si fuera “precio” (no reinversión explícita).
- **Reglas locales** y cambios del entorno económico.

En Colombia (2025) hay condiciones e instrumentos con **tratamientos fiscales favorables** en algunos casos,
y también existen alternativas para exponerse a mercados internacionales desde plataformas locales.
(Esto no es asesoría legal/tributaria: solo un recordatorio de que el “neto” puede diferir del “bruto”.)
"""
)

with st.expander("Cierre final (para llevarse en 30 segundos)"):
    st.markdown(
        """
- Si tu horizonte es corto, vas a sufrir con la volatilidad: **no hay atajos**.
- Si tu horizonte es largo, el tiempo + constancia + diversificación tienden a mejorar la probabilidad de un buen resultado.
- “Adivinar el mejor mes” suele fallar; **DCA** suele ser más realista para una persona normal.
- La pregunta clave no es “¿cuál activo sube más?” sino:
  **¿cuánto puedo aportar mes a mes sin romper mi vida, y por cuántos años?**
"""
    )
