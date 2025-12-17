from __future__ import annotations
import streamlit as st
import pandas as pd
from src.io import load_data

ASSETS = {
    "COLCAP (COP)": "colcap",
    "VOO (USD)": "voo_usd",
    "VTI (USD)": "vti_usd",
    "VT (USD)": "vt_usd",
}

def _to_month_end(ts: pd.Timestamp) -> pd.Timestamp:
    return pd.Timestamp(ts).to_period("M").to_timestamp("M")

def _available_month_ends(df: pd.DataFrame) -> list[pd.Timestamp]:
    months = df["date"].dropna().dt.to_period("M").drop_duplicates().sort_values()
    return [p.to_timestamp("M") for p in months]

def _start_from_last_months(max_me: pd.Timestamp, n_months: int) -> pd.Timestamp:
    """
    Devuelve el inicio como fin de mes, cubriendo n_months meses incluyendo el mes final.
    Ej: n_months=2 => (últimos 2 meses)
        n_months=3 => incluye últimos 3 meses
    """
    # restar (n_months-1) meses para incluir el último mes dentro del rango
    start = max_me - pd.DateOffset(months=n_months - 1)
    return _to_month_end(start)

def sidebar_controls(default_source: str = "pkl", allow_asset_select: bool = True):
    st.sidebar.header("Configuración")

    # source = st.sidebar.selectbox(
    #     "Fuente de datos",
    #     options=["pkl", "std", "es"],
    #     index=["pkl", "std", "es"].index(default_source),
    # )
    source = "pkl"  # Fuente fija (oculta al usuario)

    df = load_data(prefer=source).sort_values("date").copy()

    months = _available_month_ends(df)
    if not months:
        raise ValueError("No hay fechas válidas en la columna 'date'.")

    min_me = months[0]
    max_me = months[-1]  # último mes del dataset manda

    st.sidebar.subheader("Rango (mensual)")

    # Presets definidos en meses (más robusto)
    PRESETS = [
        ("Últimos 2 meses", 2),
        ("Últimos 3 meses", 3),
        ("Últimos 6 meses", 6),
        ("Último 1 año", 12),
        ("Últimos 2 años", 24),
        ("Últimos 5 años", 60),
        ("Últimos 10 años", 120),
        ("Últimos 15 años", 180),
    ]

    preset_labels = ["Personalizado"] + [p[0] for p in PRESETS] + ["Todo"]

    preset = st.sidebar.selectbox(
        "Atajo de rango",
        options=preset_labels,
        index=preset_labels.index("Últimos 5 años") if "Últimos 5 años" in preset_labels else 0,
        help="El rango siempre termina en el último mes disponible del dataset.",
    )

    if preset == "Todo":
        start_me = min_me
        end_me = max_me
    elif preset != "Personalizado":
        # buscar meses del preset
        n_months = dict(PRESETS)[preset]
        start_me = _start_from_last_months(max_me, n_months)
        # recortar al mínimo disponible
        if start_me < min_me:
            start_me = min_me
        end_me = max_me
    else:
        # Personalizado: año+mes inicio (fin siempre en max_me)
        years = sorted({d.year for d in months})
        year_sel = st.sidebar.selectbox(
            "Año inicio",
            options=years,
            index=max(0, len(years) - 10),
        )
        months_in_year = sorted({d.month for d in months if d.year == year_sel})
        month_sel = st.sidebar.selectbox(
            "Mes inicio",
            options=months_in_year,
            format_func=lambda m: f"{m:02d}",
            index=0,
        )

        start_me = _to_month_end(pd.Timestamp(year_sel, month_sel, 1))
        end_me = max_me

        # Si el mes exacto no existe (por huecos), ajusta al primer mes >= start_me
        if start_me not in months:
            candidates = [m for m in months if m >= start_me]
            start_me = candidates[0] if candidates else min_me

    # Normalizar fechas del df a fin de mes
    df["date"] = df["date"].dt.to_period("M").dt.to_timestamp("M")
    df_f = df[(df["date"] >= start_me) & (df["date"] <= end_me)].copy()

    # Selector de activos
    selected_assets = None
    if allow_asset_select:
        labels = list(ASSETS.keys())
        selected_labels = st.sidebar.multiselect(
            "Activos",
            options=labels,
            default=["COLCAP (COP)", "VOO (USD)", "VTI (USD)", "VT (USD)"],
        )
        selected_assets = [ASSETS[l] for l in selected_labels]

    # Info final
    st.sidebar.caption(f"Fin (fijo): {end_me.date()}")
    st.sidebar.caption(f"Rango: {start_me.date()} → {end_me.date()}")

    return df_f, selected_assets
