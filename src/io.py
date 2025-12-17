from __future__ import annotations

from pathlib import Path
import pandas as pd
import streamlit as st

# Rutas (desde app/ hacia data/curated)
PROJECT_ROOT = Path(__file__).resolve().parents[1]  # .../TFM
DATA_CURATED = PROJECT_ROOT / "data" / "curated"

PKL_FILE = DATA_CURATED / "tfm_monthend.pkl"
CSV_STD_FILE = DATA_CURATED / "tfm_monthend_std.csv"
CSV_ES_FILE = DATA_CURATED / "tfm_monthend_es.csv"


@st.cache_data(show_spinner=False)
def load_data(prefer: str = "pkl") -> pd.DataFrame:
    """
    Carga el dataset consolidado.
    prefer:
      - "pkl" (recomendado para Streamlit)
      - "std" (csv con separador ,)
      - "es"  (csv con separador ;)
    """
    prefer = (prefer or "pkl").lower().strip()

    if prefer == "pkl" and PKL_FILE.exists():
        df = pd.read_pickle(PKL_FILE)
    elif prefer == "std" and CSV_STD_FILE.exists():
        df = pd.read_csv(CSV_STD_FILE, sep=",", encoding="utf-8")
    elif prefer == "es" and CSV_ES_FILE.exists():
        df = pd.read_csv(CSV_ES_FILE, sep=";", encoding="utf-8")
    else:
        # fallback automático
        if PKL_FILE.exists():
            df = pd.read_pickle(PKL_FILE)
        elif CSV_STD_FILE.exists():
            df = pd.read_csv(CSV_STD_FILE, sep=",", encoding="utf-8")
        elif CSV_ES_FILE.exists():
            df = pd.read_csv(CSV_ES_FILE, sep=";", encoding="utf-8")
        else:
            raise FileNotFoundError(
                f"No encontré dataset en {DATA_CURATED}. "
                f"Esperaba: {PKL_FILE.name} o {CSV_STD_FILE.name} o {CSV_ES_FILE.name}"
            )

    # Normalizar tipos
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    else:
        raise ValueError("El dataset no trae columna 'date'.")

    # Orden y limpieza mínima
    df = df.sort_values("date").reset_index(drop=True)

    # Asegurar que el resto (no date) sea numérico cuando se pueda
    for c in df.columns:
        if c == "date":
            continue
        df[c] = pd.to_numeric(df[c], errors="coerce")

    return df


def get_min_max_dates(df: pd.DataFrame):
    return df["date"].min(), df["date"].max()


def filter_by_date(df: pd.DataFrame, start_date, end_date) -> pd.DataFrame:
    mask = (df["date"] >= pd.to_datetime(start_date)) & (df["date"] <= pd.to_datetime(end_date))
    return df.loc[mask].copy()
