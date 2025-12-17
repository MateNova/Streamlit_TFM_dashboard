import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

import streamlit as st
import pandas as pd

from src.app_state import sidebar_controls
from src.utils_fmt import format_date_yyyy_mm, format_es_int, format_es_number

st.set_page_config(page_title="TFM - Home", layout="wide")

st.title("TFM: Salario mínimo, TRM, IPC e inversión (COLCAP + ETFs)")

st.markdown(
    """
Este dashboard muestra, de forma simple, cómo se relacionan:
- **Salario mínimo (SMLV)** en Colombia,
- **inflación (IPC)** y **tipo de cambio (TRM)**,
- y el resultado de **ahorrar vs invertir** (COLCAP + ETFs internacionales).

Usa datos **mensuales (fin de mes)**.
"""
)

# ✅ rango solo del sidebar mensual (fuente fija pkl)
df_f, _ = sidebar_controls(default_source="pkl", allow_asset_select=False)

# Asegurar formato mensual sin hora (por si acaso)
df_f = df_f.copy()
df_f["date"] = pd.to_datetime(df_f["date"]).dt.to_period("M").dt.to_timestamp("M")

# -----------------------------
# KPIs arriba
# -----------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Filas (rango)", f"{len(df_f):,}".replace(",", "."))
c2.metric("Inicio", format_date_yyyy_mm(df_f["date"].min()))
c3.metric("Fin", format_date_yyyy_mm(df_f["date"].max()))
c4.metric("Columnas", str(df_f.shape[1]))

# -----------------------------
# Vista rápida (tabla limpia)
# -----------------------------
st.subheader("Vista rápida de los datos")

# Orden sugerido (si existen en el DF)
preferred_cols = [
    "date",
    "smlv_cop",
    "ipc_anual_yoy",
    "trm_cop",
    "colcap",
    "voo_usd",
    "vti_usd",
    "vt_usd",
]
cols = [c for c in preferred_cols if c in df_f.columns] + [c for c in df_f.columns if c not in preferred_cols]

preview = df_f[cols].head(20).copy()
preview["date"] = preview["date"].apply(format_date_yyyy_mm)

# Formateo suave (solo para que se lea mejor sin “hora” ni números eternos)
for c in ["smlv_cop", "trm_cop"]:
    if c in preview.columns:
        preview[c] = preview[c].apply(format_es_int)

for c in ["colcap", "voo_usd", "vti_usd", "vt_usd", "ipc_anual_yoy"]:
    if c in preview.columns:
        # IPC YoY con 2 decimales, precios igual
        preview[c] = preview[c].apply(lambda x: format_es_number(x, 2))

st.dataframe(preview, use_container_width=True)

st.caption("Home OK ✅")
