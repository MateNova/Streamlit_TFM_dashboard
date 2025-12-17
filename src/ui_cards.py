# src/ui_cards.py
from __future__ import annotations
import streamlit as st


def inject_kpi_cards_css() -> None:
    """Inyecta el CSS de las tarjetas KPI (una sola vez por página)."""
    st.markdown(
        """
<style>
.kpi4-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.kpi-card { padding: 14px 16px; border-radius: 14px; border: 1px solid rgba(255,255,255,0.10); background: rgba(255,255,255,0.03); }
.kpi-title { font-size: 0.9rem; opacity: .85; margin-bottom: 8px; display:flex; align-items:center; gap:10px; }
.dot { width: 10px; height: 10px; border-radius: 50%; display:inline-block; }
.kpi-main { font-size: 1.4rem; font-weight: 800; line-height: 1.15; }
.kpi-sub { font-size: 0.85rem; opacity: 0.8; margin-top: 6px; }
</style>
""",
        unsafe_allow_html=True,
    )


def kpi_card_html(title: str, main: str, sub: str, color: str = "#999999") -> str:
    """
    Devuelve el HTML de una tarjeta KPI.
    Importante: sin indentación al inicio (para que Streamlit no lo interprete como code block).
    """
    return (
        f"<div class='kpi-card'>"
        f"  <div class='kpi-title'><span class='dot' style='background:{color};'></span>{title}</div>"
        f"  <div class='kpi-main'>{main}</div>"
        f"  <div class='kpi-sub'>{sub}</div>"
        f"</div>"
    )


def render_kpi_cards(cards: list[str], cols: int = 4) -> None:
    """
    Renderiza una grilla de tarjetas KPI.
    cols por defecto 4 (tu estándar).
    """
    grid_class = f"kpi{cols}-grid" if cols == 4 else "kpi4-grid"
    st.markdown(f"<div class='{grid_class}'>" + "".join(cards) + "</div>", unsafe_allow_html=True)
