import numpy as np
import pandas as pd


# =============================
# Variaciones porcentuales
# =============================
def pct_change_safe(s: pd.Series, periods: int = 12) -> pd.Series:
    """
    % change seguro (devuelve NaN si no hay datos suficientes).
    Por defecto: YoY (12 meses) para series mensuales.
    """
    s = pd.to_numeric(s, errors="coerce")
    return s.pct_change(periods=periods) * 100


# =============================
# Base 100 (Series)
# =============================
def base100_series(s: pd.Series) -> pd.Series:
    """
    Convierte una serie a Base 100 usando el primer valor no nulo.
    Útil para comparaciones relativas (nivel).
    """
    s = pd.to_numeric(s, errors="coerce")
    first_valid = s.dropna()
    if first_valid.empty:
        return pd.Series(index=s.index, dtype="float64")
    base = first_valid.iloc[0]
    return (s / base) * 100


# =============================
# Formato numérico ES
# =============================
def format_es_number(x, decimals: int = 2) -> str:
    """
    Formato español:
    - miles con '.'
    - decimales con ','
    """
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return ""
    try:
        s = f"{float(x):,.{decimals}f}"
        # US -> ES: 1,234,567.89  =>  1.234.567,89
        return s.replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return ""


def format_es_int(x) -> str:
    """Formato entero en estilo ES."""
    return format_es_number(x, decimals=0)


# =============================
# Formato de fecha
# =============================
def format_date_yyyy_mm(d) -> str:
    """
    Fecha compacta YYYY-MM (sin hora).
    """
    try:
        return pd.to_datetime(d).strftime("%Y-%m")
    except Exception:
        return ""
