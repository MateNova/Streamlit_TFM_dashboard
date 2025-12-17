from __future__ import annotations
import pandas as pd
import numpy as np

def simulate_dca(
    df: pd.DataFrame,
    price_col: str,
    contrib_cop: float,
    trm_col: str = "trm_cop",
    currency: str = "COP",  # "COP" o "USD"
) -> pd.DataFrame:
    """
    Simula DCA mensual comprando al precio fin de mes.

    - Si currency="COP": compra unidades con contrib_cop / price
    - Si currency="USD": convierte contrib_cop a USD usando TRM del mes: contrib_usd = contrib_cop / trm
                        luego compra unidades: contrib_usd / price_usd

    Retorna un DF con:
      date, price, contrib_cop, contrib_asset, units_bought, units, value_cop, value_asset
    """
    d = df[["date", price_col, trm_col]].copy()
    d = d.dropna(subset=["date", price_col, trm_col]).sort_values("date").reset_index(drop=True)

    if contrib_cop <= 0:
        raise ValueError("contrib_cop debe ser > 0")

    d["price"] = d[price_col].astype(float)
    d["trm"] = d[trm_col].astype(float)

    d["contrib_cop"] = float(contrib_cop)

    if currency.upper() == "COP":
        d["contrib_asset"] = d["contrib_cop"]  # en COP
        d["units_bought"] = d["contrib_asset"] / d["price"]
    elif currency.upper() == "USD":
        d["contrib_asset"] = d["contrib_cop"] / d["trm"]  # en USD
        d["units_bought"] = d["contrib_asset"] / d["price"]
    else:
        raise ValueError("currency debe ser 'COP' o 'USD'")

    d["units"] = d["units_bought"].cumsum()

    # Valor en moneda del activo
    d["value_asset"] = d["units"] * d["price"]

    # Valor en COP (si el activo está en USD, multiplicamos por TRM)
    if currency.upper() == "COP":
        d["value_cop"] = d["value_asset"]
    else:
        d["value_cop"] = d["value_asset"] * d["trm"]

    # Aportes acumulados
    d["contrib_cop_cum"] = d["contrib_cop"].cumsum()

    return d


def cagr_from_series(value_series: pd.Series, periods_per_year: int = 12) -> float:
    """
    CAGR aproximado usando primer y último valor.
    """
    v = value_series.dropna().astype(float)
    if len(v) < 2:
        return np.nan
    start, end = float(v.iloc[0]), float(v.iloc[-1])
    if start <= 0:
        return np.nan
    n_periods = len(v) - 1
    years = n_periods / periods_per_year
    if years <= 0:
        return np.nan
    return (end / start) ** (1 / years) - 1


def monthly_returns(value_series: pd.Series) -> pd.Series:
    v = value_series.astype(float)
    return v.pct_change()


def max_drawdown_from_value(value_series: pd.Series) -> float:
    v = value_series.dropna().astype(float)
    if len(v) < 2:
        return np.nan
    peak = v.cummax()
    dd = (v / peak) - 1.0
    return float(dd.min())


def simulate_dca_many(df: pd.DataFrame, specs: list[dict], contrib_cop: float) -> dict[str, pd.DataFrame]:
    """
    specs: lista de dicts con:
      - name: etiqueta
      - price_col: columna precio
      - currency: "COP" o "USD"
    retorna dict[name] = sim_df
    """
    out = {}
    for sp in specs:
        out[sp["name"]] = simulate_dca(
            df=df,
            price_col=sp["price_col"],
            contrib_cop=contrib_cop,
            currency=sp["currency"],
        )
    return out
