"""
ETL - Consolidación TFM (fin de mes)
- Une ETFs (VOO, VTI, VT) + BanRep (TRM, COLCAP, IPC anual fin de mes) + SMLV anual
- Todo se alinea a FECHA FIN DE MES (calendar month-end). Para series diarias se toma el ÚLTIMO valor disponible del mes.
- Rango final: desde el primer mes con datos completos (por defecto: Sep-2010, por VOO) hasta el último mes con IPC.
Salidas (3 formatos):
1) CSV ES (Excel): separador ';'
2) CSV estándar: separador ','
3) Pickle: carga rápida en Streamlit
"""

from __future__ import annotations
import re
from pathlib import Path
import pandas as pd

# =========================
# Configuración
# =========================
DATA_RAW = Path(r"d:/Cosas Python/0TFM/raw")
DATA_CURATED = Path(r"d:/Cosas Python/0TFM/curated")
DATA_CURATED.mkdir(parents=True, exist_ok=True)

ETFS_FILE   = DATA_RAW / "etfs-voo-vti-vt.csv"
BANREP_FILE = DATA_RAW / "trm-colcap-ipc_mensual.xlsx"
SMLV_FILE   = DATA_RAW / "smlv_anual.xlsx"

FORCE_START_MONTHEND = None   # ejemplo: "2010-09-30"
FORCE_END_MONTHEND   = None   # ejemplo: "2025-11-30"

# Redondeo opcional (para Excel/visual) -> NO arregla parseo, solo presentación
ROUND_DECIMALS = 4  # usa 2 si quieres (pero ETFs suelen tener más precisión)

# =========================
# Helpers
# =========================
def normalize_cols(cols) -> list[str]:
    out = []
    for c in cols:
        c = str(c).strip().lower()
        c = re.sub(r"\s+", "_", c)
        c = re.sub(r"[^a-z0-9_]+", "_", c)
        c = re.sub(r"__+", "_", c).strip("_")
        out.append(c)
    return out

def to_num_es(s: pd.Series) -> pd.Series:
    """
    Parse numérico estilo español (Excel ES):
    - miles: '.'
    - decimales: ','
    Ej: '1.423.500,00' -> 1423500.00
    También soporta valores ya numéricos.
    """
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)

    x = s.astype(str).str.strip()
    x = x.str.replace(r"\s+", "", regex=True)

    # quitar símbolos comunes por si acaso
    x = x.str.replace("$", "", regex=False)
    x = x.str.replace("COP", "", regex=False)
    x = x.str.replace("USD", "", regex=False)

    # porcentaje
    pct = x.str.contains("%", na=False)
    x = x.str.replace("%", "", regex=False)

    # regla ES: quitar miles '.' y decimal ',' -> '.'
    x = x.str.replace(".", "", regex=False)
    x = x.str.replace(",", ".", regex=False)

    num = pd.to_numeric(x, errors="coerce")
    if pct.any():
        num.loc[pct] = num.loc[pct] / 100.0
    return num.astype(float)

def month_end_last(df: pd.DataFrame, date_col: str, value_col: str) -> pd.DataFrame:
    d = df.dropna(subset=[value_col]).sort_values(date_col).copy()
    d["month"] = d[date_col].dt.to_period("M")
    out = d.groupby("month", as_index=False).last()[["month", date_col, value_col]]
    out["date"] = out["month"].dt.to_timestamp("M")
    out = out.rename(columns={value_col: "value"})
    return out[["date", "value"]]

def expand_annual_to_monthend(smlv_year: pd.DataFrame, start_me: pd.Timestamp, end_me: pd.Timestamp) -> pd.DataFrame:
    months = pd.date_range(start_me, end_me, freq="ME")
    m = pd.DataFrame({"date": months})
    m["year"] = m["date"].dt.year
    m = m.merge(smlv_year, on="year", how="left")
    m["smlv_cop"] = m["smlv_cop"].ffill()
    return m[["date", "smlv_cop"]]

def pick_col_by_pattern(columns: list[str], pattern: str) -> str:
    for c in columns:
        if re.search(pattern, c):
            return c
    raise ValueError(f"No encontré columna que matchee patrón: {pattern}")

# =========================
# Main
# =========================
def main() -> None:
    for p in [ETFS_FILE, BANREP_FILE, SMLV_FILE]:
        if not p.exists():
            raise FileNotFoundError(f"No existe: {p}")

    # ---- ETFs ----
    etfs = pd.read_csv(ETFS_FILE)
    etfs.columns = normalize_cols(etfs.columns)

    if "date" not in etfs.columns:
        raise ValueError(f"ETFs: no veo 'date'. Columnas: {list(etfs.columns)}")

    etfs["date"] = pd.to_datetime(etfs["date"], errors="coerce")
    etfs = etfs.dropna(subset=["date"]).copy()
    etfs["date"] = etfs["date"].dt.to_period("M").dt.to_timestamp("M")

    rename_map = {}
    for c in etfs.columns:
        if c == "voo_adjclose": rename_map[c] = "voo_usd"
        if c == "vti_adjclose": rename_map[c] = "vti_usd"
        if c == "vt_adjclose":  rename_map[c] = "vt_usd"
    etfs = etfs.rename(columns=rename_map)

    required_etfs = ["voo_usd", "vti_usd", "vt_usd"]
    missing_etfs = [c for c in required_etfs if c not in etfs.columns]
    if missing_etfs:
        raise ValueError(f"ETFs: faltan columnas {missing_etfs}. Columnas: {list(etfs.columns)}")

    # 🔥 CLAVE: asegurar que sean float (por si vienen como texto con formato ES)
    for c in required_etfs:
        etfs[c] = to_num_es(etfs[c])

    # ---- BanRep ----
    banrep = pd.read_excel(BANREP_FILE)
    banrep.columns = normalize_cols(banrep.columns)

    if "date" not in banrep.columns:
        raise ValueError(f"BanRep: no veo 'date'. Columnas: {list(banrep.columns)}")

    banrep["date"] = pd.to_datetime(banrep["date"], errors="coerce", dayfirst=True)
    banrep = banrep.dropna(subset=["date"]).copy()

    trm_col    = "trm_cop"    if "trm_cop" in banrep.columns    else pick_col_by_pattern(list(banrep.columns), r"^trm")
    colcap_col = "colcap_cop" if "colcap_cop" in banrep.columns else pick_col_by_pattern(list(banrep.columns), r"colcap")
    ipc_col    = pick_col_by_pattern(list(banrep.columns), r"inflaci.*dato_fin_de_mes")

    banrep["trm_cop"] = to_num_es(banrep[trm_col])
    banrep["colcap"] = to_num_es(banrep[colcap_col])
    banrep["ipc_anual_fin_de_mes"] = to_num_es(banrep[ipc_col])

    trm_me = month_end_last(banrep, "date", "trm_cop").rename(columns={"value": "trm_cop"})
    colcap_me = month_end_last(banrep, "date", "colcap").rename(columns={"value": "colcap"})
    ipc_me = month_end_last(banrep, "date", "ipc_anual_fin_de_mes").rename(columns={"value": "ipc_anual_yoy"})

    # ---- SMLV ----
    smlv = pd.read_excel(SMLV_FILE)
    smlv.columns = normalize_cols(smlv.columns)

    if "date" not in smlv.columns or "smlv" not in smlv.columns:
        raise ValueError(f"SMLV: revisa columnas. Tengo: {list(smlv.columns)}")

    smlv["date"] = pd.to_datetime(smlv["date"], errors="coerce", dayfirst=True)
    smlv = smlv.dropna(subset=["date"]).copy()
    smlv["smlv_cop"] = to_num_es(smlv["smlv"])
    smlv["year"] = smlv["date"].dt.year
    smlv_year = smlv.groupby("year", as_index=False)["smlv_cop"].last()

    # ---- Rango ----
    end_me = pd.to_datetime(FORCE_END_MONTHEND) if FORCE_END_MONTHEND else ipc_me["date"].max()

    if FORCE_START_MONTHEND:
        start_me = pd.to_datetime(FORCE_START_MONTHEND)
    else:
        idx = etfs["voo_usd"].first_valid_index()
        if idx is None:
            raise ValueError("VOO está vacío. Revisa el CSV de ETFs.")
        start_me = etfs.loc[idx, "date"]

    base = pd.DataFrame({"date": pd.date_range(start_me, end_me, freq="ME")})
    smlv_me = expand_annual_to_monthend(smlv_year, start_me, end_me)

    # ---- Merge ----
    out = base.merge(smlv_me, on="date", how="left")
    out = out.merge(ipc_me, on="date", how="left")
    out = out.merge(trm_me, on="date", how="left")
    out = out.merge(colcap_me, on="date", how="left")
    out = out.merge(etfs[["date", "voo_usd", "vti_usd", "vt_usd"]], on="date", how="left")

    # Validación
    nulls = out.isna().sum()
    if nulls.drop(labels=["date"]).sum() > 0:
        raise ValueError(f"Quedaron nulos al consolidar.\n{nulls}")

    # Redondeo opcional (solo presentación)
    num_cols = [c for c in out.columns if c != "date"]
    out[num_cols] = out[num_cols].round(ROUND_DECIMALS)

    # ---- Export 3 formatos ----
    stem = f"tfm_monthend_{start_me.strftime('%Y-%m')}_{end_me.strftime('%Y-%m')}"

    out_csv_es = DATA_CURATED / f"{stem}_es.csv"
    out.to_csv(out_csv_es, index=False, sep=";", encoding="utf-8")

    out_csv_std = DATA_CURATED / f"{stem}_std.csv"
    out.to_csv(out_csv_std, index=False, sep=",", encoding="utf-8")

    out_pkl = DATA_CURATED / f"{stem}.pkl"
    out.to_pickle(out_pkl)

    print("OK ->")
    print(f"  ES  (sep=';'): {out_csv_es}")
    print(f"  STD (sep=','): {out_csv_std}")
    print(f"  PKL           : {out_pkl}")
    print(out.head(3))
    print(out.tail(3))

if __name__ == "__main__":
    main()
