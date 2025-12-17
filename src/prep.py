from __future__ import annotations
import pandas as pd
import numpy as np


# Pag 11 IPC
def ipc_index_from_yoy(ipc_yoy_pct: pd.Series, base: float = 100.0) -> pd.Series:
    """
    Reconstruye un índice IPC (base=100) a partir de una serie YoY% mensual.

    Supuesto: la variación YoY del mes t es:
      IPC_index[t] / IPC_index[t-12] - 1 = yoy[t]
    Entonces: IPC_index[t] = IPC_index[t-12] * (1 + yoy[t])

    Nota: Esto genera un índice consistente para deflactar, pero depende de que el YoY sea mensual.
    """
    yoy = pd.to_numeric(ipc_yoy_pct, errors="coerce") / 100.0
    idx = pd.Series(index=yoy.index, dtype="float64")

    if len(yoy) == 0:
        return idx

    # inicializar primeros 12 meses con base (no afecta comparativos Base100, pero sí niveles)
    idx.iloc[:12] = base

    for i in range(12, len(yoy)):
        if pd.isna(yoy.iloc[i]) or pd.isna(idx.iloc[i - 12]):
            idx.iloc[i] = np.nan
        else:
            idx.iloc[i] = idx.iloc[i - 12] * (1.0 + yoy.iloc[i])

    return idx


# Pag 60 TRM y Base 100
def add_returns(df: pd.DataFrame, col: str, out_col: str | None = None) -> pd.DataFrame:
    """Retorno mensual simple: (P_t / P_{t-1}) - 1"""
    out_col = out_col or f"ret_{col}"
    df = df.sort_values("date").copy()
    df[out_col] = df[col].pct_change()
    return df

def add_log_returns(df: pd.DataFrame, col: str, out_col: str | None = None) -> pd.DataFrame:
    """Retorno log: ln(P_t / P_{t-1})"""
    out_col = out_col or f"logret_{col}"
    df = df.sort_values("date").copy()
    df[out_col] = np.log(df[col] / df[col].shift(1))
    return df


def base100(
    df: pd.DataFrame,
    col: str,
    start_value: float = 100.0,
    out_col: str | None = None,
) -> pd.DataFrame:
    """
    Índice base 100 desde el primer valor válido y > 0.
    - Evita arranques raros cuando el primer valor es 0 / NaN.
    """
    out_col = out_col or f"b100_{col}"
    d = df.copy()

    s = pd.to_numeric(d[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
    first_valid = s.dropna()

    if first_valid.empty:
        d[out_col] = np.nan
        return d

    first = float(first_valid.iloc[0])
    if first <= 0:
        d[out_col] = np.nan
        return d

    d[out_col] = (s / first) * float(start_value)
    return d


def build_price_cop_df(
    df: pd.DataFrame,
    *,
    trm_col: str = "trm_cop",
    colcap_col: str = "colcap",
    voo_col: str = "voo_usd",
    vti_col: str = "vti_usd",
    vt_col: str = "vt_usd",
) -> pd.DataFrame:
    """
    Construye un DF de 'precios en COP' para comparar rendimiento de los ACTIVOS (no del DCA).
    - COLCAP ya viene en COP (índice)
    - ETFs en USD se convierten a COP: precio_usd * TRM del mes
    """
    need = ["date", trm_col, colcap_col, voo_col, vti_col, vt_col]
    d = df[need].copy()

    d["COLCAP (COP)"] = pd.to_numeric(d[colcap_col], errors="coerce")
    trm = pd.to_numeric(d[trm_col], errors="coerce")

    d["VOO (USD)"] = pd.to_numeric(d[voo_col], errors="coerce") * trm
    d["VTI (USD)"] = pd.to_numeric(d[vti_col], errors="coerce") * trm
    d["VT (USD)"]  = pd.to_numeric(d[vt_col], errors="coerce")  * trm

    return d[["date", "COLCAP (COP)", "VOO (USD)", "VTI (USD)", "VT (USD)"]]


def base100_many(
    df: pd.DataFrame,
    cols: list[str],
    start_value: float = 100.0,
    prefix: str = "b100_",
) -> pd.DataFrame:
    """
    Aplica base100() a varias columnas y devuelve DF con columnas base100.
    """
    out = df.copy()
    for c in cols:
        out = base100(out, c, start_value=start_value, out_col=f"{prefix}{c}")
    keep = ["date"] + [f"{prefix}{c}" for c in cols]
    return out[keep]


def build_price_usd_df(
    df: pd.DataFrame,
    *,
    voo_col: str = "voo_usd",
    vti_col: str = "vti_usd",
    vt_col: str = "vt_usd",
) -> pd.DataFrame:
    """
    Precios en USD (ETFs). Sirve para ver rendimiento puro del ETF sin TRM.
    """
    d = df[["date", voo_col, vti_col, vt_col]].copy()
    d["VOO (USD)"] = pd.to_numeric(d[voo_col], errors="coerce")
    d["VTI (USD)"] = pd.to_numeric(d[vti_col], errors="coerce")
    d["VT (USD)"]  = pd.to_numeric(d[vt_col], errors="coerce")
    return d[["date", "VOO (USD)", "VTI (USD)", "VT (USD)"]]


def base100_many_inplace(
    df: pd.DataFrame,
    cols: list[str],
    start_value: float = 100.0,
    prefix: str = "b100_",
) -> pd.DataFrame:
    """
    Devuelve df con columnas base100 añadidas (no recorta columnas).
    """
    out = df.copy()
    for c in cols:
        out = base100(out, c, start_value=start_value, out_col=f"{prefix}{c}")
    return out


def max_drawdown(price: pd.Series) -> float:
    """Max drawdown de una serie de precios (float)."""
    p = price.astype(float)
    running_max = p.cummax()
    dd = (p / running_max) - 1.0
    return float(dd.min())

def drawdown_series(price: pd.Series) -> pd.Series:
    p = price.astype(float)
    running_max = p.cummax()
    return (p / running_max) - 1.0
