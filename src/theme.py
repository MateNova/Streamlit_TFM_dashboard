# src/theme.py
ASSET_COLORS = {
    "COLCAP": "#1f77b4",
    "VOO": "#ff7f0e",
    "VTI": "#2ca02c",
    "VT": "#9467bd",
    "TRM": "#ff7f0e",
    "Efecto_TRM": "#d62728",
    "IPC": "#ff7f0e",
    "SMLV_COP": "#1f77b4",
    "SMLV_USD": "#2ca02c",
    "SMLV_REAL": "#2ca02c",
    "Otros": "#9467bd",
}

# Para Plotly color_discrete_map (etiquetas humanas)
PLOTLY_SERIES_COLORS = {
    "SMLV nominal (COP)": ASSET_COLORS["SMLV_COP"],
    "SMLV (COP)": ASSET_COLORS["SMLV_COP"],
    "SMLV nominal": ASSET_COLORS["SMLV_COP"],
    "SMLV real (COP)": ASSET_COLORS["SMLV_REAL"],
    "SMLV real (USD)": ASSET_COLORS["SMLV_REAL"],
    "SMLV real": ASSET_COLORS["SMLV_REAL"],
    "SMLV real YoY": ASSET_COLORS["IPC"],
    "IPC": ASSET_COLORS["IPC"],
    "IPC (índice)": ASSET_COLORS["IPC"],
    "SMLV nominal Base100": ASSET_COLORS["SMLV_COP"],
    "SMLV real Base100": ASSET_COLORS["SMLV_REAL"],
    "IPC Base100": ASSET_COLORS["IPC"],
    "TRM Base100": ASSET_COLORS["TRM"],
    "TRM (COP/USD)": ASSET_COLORS["TRM"],
    "SMLV (USD) Base100": ASSET_COLORS["SMLV_USD"],
    "SMLV (USD)": ASSET_COLORS["SMLV_USD"],
    "USD por $1.000 COP": ASSET_COLORS["Otros"],
    "Cambio real total": ASSET_COLORS["Otros"],
}

# Para KPIs por “Activo” (DCA)
KPI_ACTIVE_COLORS = {
    "COLCAP": ASSET_COLORS["COLCAP"],
    "VOO": ASSET_COLORS["VOO"],
    "VTI": ASSET_COLORS["VTI"],
    "VT": ASSET_COLORS["VT"],
    "SMLV": ASSET_COLORS["SMLV_COP"],
    "TRM": ASSET_COLORS["TRM"],
    "Efecto TRM": ASSET_COLORS["Efecto_TRM"],
}
