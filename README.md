# TFM – Dashboard Streamlit (TRM, SMLV, IPC, COLCAP y ETFs)

Dashboard interactivo desarrollado en **Streamlit** para analizar el efecto del **tipo de cambio (TRM)** y la **inflación (IPC)** sobre el **poder adquisitivo del salario mínimo en Colombia (SMLV)**, y comparar dicho comportamiento frente a alternativas de inversión locales e internacionales: **COLCAP** y ETFs (**VOO, VTI, VT**).

🚀 App desplegada: https://tfm-trm-salario-colombia.streamlit.app/

---

## Objetivo del proyecto
- Medir el impacto de TRM e IPC sobre el salario (nominal y real).
- Comparar el desempeño relativo con COLCAP y ETFs internacionales.
- Permitir exploración por rangos de tiempo y activos.
- Simular una estrategia de aportes periódicos (**DCA**) y evaluar métricas de rendimiento y riesgo.

---

## Funcionalidades principales
- **Filtros consistentes**: rango temporal, selección de activos, moneda/escenario.
- **KPIs y métricas**: retornos, base 100, CAGR, volatilidad anualizada, drawdowns, % meses positivos.
- **Simulación DCA**: aportes periódicos, acumulación de unidades, valuación en COP/USD.
- **Multipágina (9 vistas)** orientadas a preguntas:
  1. Salario y poder adquisitivo (COP vs USD)
  2. Salario real e IPC
  3. DCA comparativo
  4. Riesgo y drawdowns
  5. TRM vs COLCAP
  6. Heatmap de retornos mensuales
  7. Cierre y recomendaciones
  8. Curiosidades (base 100 y efecto TRM)
  9. Home (visión general)

---

## Fuentes de datos
- **Banco de la República**: TRM, COLCAP y series macro relacionadas.
- **DANE / MinTrabajo**: IPC y SMLV.
- **Yahoo Finance (yfinance)**: precios de ETFs (VOO, VTI, VT).

**Frecuencia:** mensual (fin de mes).  
**Cobertura:** ✅ (ej. 2010–2025) *(ajusta esta la opción para modificar la fecha)*

> Nota ética: el proyecto utiliza datos públicos y agregados; no se procesan datos personales.

---

## Estructura del repositorio
```text
TFM/
│  README.md
│  requirements.txt
│  runtime.txt
│  .gitignore
│
├─ app/                      # UI Streamlit
│   ├─ Home.py
│   └─ pages/
│       ├─ 1_Salario_y_poder_adquisitivo.py
│       ├─ 2_Salario_real_e_IPC.py
│       ├─ 3_DCA_Comparativo.py
│       ├─ 4_Riesgo_Drawdowns.py
│       ├─ 5_TRM_vs_COLCAP.py
│       ├─ 6_Heatmap_Retornos.py
│       ├─ 7_Cierre_y_recomendaciones.py
│       └─ 8_Curiosidades_TRM_y_Base100.py
│
├─ src/                      # lógica (no UI)
│   ├─ io.py
│   ├─ prep.py
│   ├─ app_state.py
│   ├─ dca.py
│   ├─ theme.py
│   ├─ ui_cards.py
│   └─ utils_fmt.py
│
├─ etl/
│   └─ etl_consolidate_monthend.py
│
└─ data/
    └─ curated/              # datasets consolidados (csv/pkl)
```