from graphviz import Digraph
import os

dot = Digraph(comment='Pipeline ETL', format='png')

# Ajustes del grafo (padding extra para que no recorte)
dot.attr(
    rankdir='LR',
    pad='0.35',          # padding externo del grafo
    margin='0.2',        # margen externo
    dpi='300'            # mejora calidad del PNG
)

# Ajustes por defecto de nodos (margen interno para que no corte texto)
dot.attr('node',
    shape='box',
    style='rounded',
    fontname='DejaVu Sans',
    fontsize='12',
    margin='0.25,0.18'   # (x,y) margen interno del texto
)

dot.node('A', '''Fuentes de datos
-------------------
Banco de la República
• SMLV  • IPC
• TRM   • COLCAP

Yahoo Finance (yfinance)
• VTI  • VOO  • VT
''')

dot.node('B', '''ETL y Transformación
-------------------
• Limpieza
• Normalización
• Fin de mes (último cotizado)
• Armonización temporal
  (2010–2025)
''')

dot.node('C', '''Dataset consolidado
-------------------
• CSV (auditoría)
• PKL (carga eficiente)
''')

dot.node('D', '''Dashboard Streamlit
-------------------
• KPIs
• Gráficos
• Simulador DCA
''')

dot.edges([('A', 'B'), ('B', 'C'), ('C', 'D')])

current_dir = os.path.dirname(os.path.abspath(__file__))
output_path = os.path.join(current_dir, 'pipeline_etl')

dot.render(output_path, cleanup=True)
