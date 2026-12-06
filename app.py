import streamlit as st
st.set_page_config(page_title="SmartInvest", layout="wide", initial_sidebar_state="expanded")

import pandas as pd
import altair as alt
from streamlit_option_menu import option_menu

from ui.components import inyectar_css, TOOLTIPS, formatear_moneda
from data.extractor import descargar_datos_mercado
from models.calculators import calcular_puntajes
from data.news import (
    obtener_macro_argentina, 
    obtener_macro_internacional, 
    obtener_noticias_acciones, 
    generar_analisis_ia_fundamental, 
    obtener_valuaciones_mercado, 
    obtener_datos_gics,
    obtener_datos_merval,
    obtener_eventos_macro_eeuu
)

APP_VERSION = "v16.1 - Fundamental Research Engine"

inyectar_css()

if 'datos_cargados' not in st.session_state:
    st.session_state.datos_cargados = False

with st.sidebar:
    st.write("")
    modo_estrategia = st.selectbox("Estrategia activa:", ["Crecimiento (Agresivo)", "Fortaleza (Defensivo)"])
    st.write("")
    menu_seccion = option_menu(
        menu_title=None,
        options=["Datos y Valuación", "Comparativa", "Evolución Financiera", "Análisis Técnico", "Top 10 Elite", "Noticias de Mercado"],
        icons=['buildings', 'bar-chart-line', 'graph-up-arrow', 'activity', 'trophy', 'newspaper'],
        menu_icon="cast", default_index=0,
        styles={
            "container": {"padding": "0!important", "background-color": "transparent"},
            "icon": {"color": "#a3a8b8", "font-size": "16px"},
            "nav-link": {"font-size": "14px", "text-align": "left", "margin": "0px", "--hover-color": "#1f2430", "color": "#a3a8b8", "white-space": "nowrap"},
            "nav-link-selected": {"background-color": "#4d8bf0", "color": "#ffffff", "font-weight": "600"},
        }
    )

st.markdown(f"""
    <div style="margin-top: -30px; margin-bottom: 25px;">
        <h1 style="margin: 0; padding: 0; font-size: 2.2rem; font-weight: 700; color: #ffffff; letter-spacing: -0.5px;">SmartInvest</h1>
        <p style="margin: 0; padding: 0; color: #8ba1b6; font-size: 0.9rem; font-weight: 500;">{APP_VERSION}</p>
    </div>
""", unsafe_allow_html=True)

col1, col2 = st.columns([4, 1])
with col1: tickers_raw = st.text_input("Tickers (separados por coma):", "BP, CVX, ET, PBR, TEN, VIST, XOM, AAPL.BA, MSFT.BA, NVDA.BA")
with col2:
    st.write("")
    st.write("")
    btn_analizar = st.button("Sincronizar Datos 🔄", use_container_width=True, type="primary")

def corregir_ticker(t): return "BRK-B" if t == "BRKB" else "BRK-A" if t == "BRKA" else t

if btn_analizar and tickers_raw:
    lista_tickers = [corregir_ticker(t.strip().upper()) for t in tickers_raw.split(",") if t.strip()][:30]
    with st.spinner('Procesando lógica institucional...'):
        tupla_tickers = tuple(lista_tickers)
        df_fun, df_tec, df_rev, df_eps, analisis = descargar_datos_mercado(tupla_tickers)
        if df_fun is not None:
            df_total, df_comp, puntos, posibles = calcular_puntajes(df_fun, lista_tickers, modo_estrategia)
            st.session_state.update({
                "datos_cargados": True, "df_total": df_total, "df_comp": df_comp,
                "df_rev": df_rev, "df_eps": df_eps, "df_tec": df_tec,
                "analisis": analisis, "puntos": puntos, "posibles": posibles, 
                "tickers": lista_tickers, "estrategia_cargada": modo_estrategia
            })
            st.rerun()

if st.session_state.get("datos_cargados") and st.session_state.get("estrategia_cargada") != modo_estrategia:
    datos_reconstruidos = []
    for t in st.session_state.tickers:
        if t in st.session_state.df_total.columns:
            fila = dict(zip(st.session_state.df_total.index, st.session_state.df_total[t]))
            fila["Ticker"] = t
            datos_reconstruidos.append(fila)
    if datos_reconstruidos:
        df_total, df_comp, puntos, posibles = calcular_puntajes(datos_reconstruidos, st.session_state.tickers, modo_estrategia)
        st.session_state.update({"df_total": df_total, "df_comp": df_comp, "puntos": puntos, "posibles": posibles, "estrategia_cargada": modo_estrategia})

def get_val(df, metric, ticker):
    try:
        val = df.loc[metric, ticker]
        return float(val) if not pd.isna(val) else None
    except: return None


# --- DEFINICIÓN DE FRAGMENTOS UX CON LAZY LOADING ---

@st.fragment
def render_nivel1_macro():
    st.markdown("### Contexto Macroeconómico")
    brecha_calculada = None
    with st.spinner("Sincronizando datos macroeconómicos y geopolíticos..."):
        macro_arg_data = obtener_macro_argentina()
        macro_int_data = obtener_macro_internacional()
        eventos_eeuu = obtener_eventos_macro_eeuu()
    col_arg, col_int = st.columns(2)
    
    with col_arg:
        st.subheader("🇦🇷 Mercado Argentino")
        rp = macro_arg_data.get("riesgo_pais") or {}
        merv = macro_arg_data.get("merval") or {}
        inf = macro_arg_data.get("inflacion")
        tamar = macro_arg_data.get("tasa_tamar")
        badlar = macro_arg_data.get("tasa_badlar")
        tna = macro_arg_data.get("tasa_tna")
        res_bcra = macro_arg_data.get("reservas")
        dolares = macro_arg_data.get("dolares", [])
        
        texto_rp_val = f"{rp.get('valor')} pb" if rp.get('valor') is not None else 'N/D'
        texto_merv_val = f"{merv.get('valor'):,.0f}" if merv.get('valor') is not None else 'N/D'
        texto_inf = f"{inf:.1f}%" if inf is not None else "N/D"
        texto_tamar = f"{tamar:.1f}%" if tamar is not None else "N/D"
        texto_badlar = f"{badlar:.1f}%" if badlar is not None else "N/D"
        texto_tna = f"{tna:.1f}%" if tna is not None else "N/D"
        texto_reservas = f"USD {res_bcra:,.0f} M" if res_bcra is not None else "N/D"
        texto_merv_usd = f"USD {macro_arg_data.get('merval_usd', {}).get('valor', 0):,.0f}" if macro_arg_data.get('merval_usd', {}).get('valor') else 'N/D'
        texto_al30 = f"${macro_arg_data.get('bono_al30', {}).get('valor', 0):,.2f}" if macro_arg_data.get('bono_al30', {}).get('valor') else 'N/D'
        
        html_caja = (
            f"<div style='background-color: #12161f; padding: 15px; border-radius: 8px; border: 1px solid #2a2e39; margin-bottom:15px; display: flex; justify-content: space-between; flex-wrap: wrap;'>"
            f"<div style='width: 24%; margin-bottom: 10px;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>MERVAL (ARS)</p><h4 style='margin:5px 0; color:#fff; font-size: 0.95rem;'>{texto_merv_val}</h4></div>"
            f"<div style='width: 24%; border-left: 1px solid #2a2e39; padding-left: 8px; margin-bottom: 10px;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>MERVAL (USD)</p><h4 style='margin:5px 0; color:#2ecca6; font-size: 0.95rem;'>{texto_merv_usd}</h4></div>"
            f"<div style='width: 24%; border-left: 1px solid #2a2e39; padding-left: 8px; margin-bottom: 10px;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>RIESGO PAÍS</p><h4 style='margin:5px 0; color:#fff; font-size: 0.95rem;'>{texto_rp_val}</h4></div>"
            f"<div style='width: 24%; border-left: 1px solid #2a2e39; padding-left: 8px; margin-bottom: 10px;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>BONO AL30</p><h4 style='margin:5px 0; color:#fff; font-size: 0.95rem;'>{texto_al30}</h4></div>"
            f"<div style='width: 24%; padding-top: 10px; border-top: 1px solid #2a2e39;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>INFLACIÓN</p><h4 style='margin:5px 0; color:#fff; font-size: 0.95rem;'>{texto_inf}</h4></div>"
            f"<div style='width: 24%; padding-top: 10px; border-top: 1px solid #2a2e39; border-left: 1px solid #2a2e39; padding-left: 8px;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>TASA TAMAR</p><h4 style='margin:5px 0; color:#ffd54f; font-size: 0.95rem;'>{texto_tamar}</h4></div>"
            f"<div style='width: 24%; padding-top: 10px; border-top: 1px solid #2a2e39; border-left: 1px solid #2a2e39; padding-left: 8px;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>TASA BADLAR</p><h4 style='margin:5px 0; color:#ffd54f; font-size: 0.95rem;'>{texto_badlar}</h4></div>"
            f"<div style='width: 24%; padding-top: 10px; border-top: 1px solid #2a2e39; border-left: 1px solid #2a2e39; padding-left: 8px;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>TNA (PF 30D)</p><h4 style='margin:5px 0; color:#ffd54f; font-size: 0.95rem;'>{texto_tna}</h4></div>"
            f"<div style='width: 100%; padding-top: 10px; margin-top: 10px; border-top: 1px solid #2a2e39; display: flex; justify-content: space-between; align-items: center;'><p style='margin:0; color:#a3a8b8; font-size:0.7rem; font-weight:bold;'>RESERVAS INTERNACIONALES BRUTAS (BCRA)</p><h4 style='margin:0; color:#2ecca6; font-size: 0.95rem;'>{texto_reservas}</h4></div>"
            f"</div>"
        )
        st.markdown(html_caja, unsafe_allow_html=True)
        
        if dolares:
            val_oficial = next((float(d['venta']) for d in dolares if d['nombre'] == 'Oficial'), None)
            val_ccl = next((float(d['venta']) for d in dolares if d['nombre'] == 'CCL'), None)
            brecha_calculada = ((val_ccl / val_oficial) - 1) * 100 if val_oficial and val_ccl else None
            html_arg = '<div class="table-container" style="margin-bottom: 30px;"><table class="custom-table" style="width: 100%;">'
            html_arg += '<tr><th style="text-align: left;">Tipo de Cambio</th><th>Venta</th><th>Compra</th></tr>'
            for d in dolares: 
                color_row = "background-color: rgba(46, 204, 166, 0.05);" if d['nombre'] == "Mayorista" else ""
                html_arg += f"<tr style='{color_row}'><td class='col-header' style='text-align: left;'>Dólar {d['nombre']}</td><td>${d['venta']}</td><td><span style='color:#8ba1b6;'>${d['compra']}</span></td></tr>"
            if brecha_calculada is not None: html_arg += f"<tr style='background-color: rgba(255, 213, 79, 0.05);'><td class='col-header' style='text-align: left; color: #ffd54f;'>Brecha (CCL / Oficial)</td><td colspan='2' style='color: #ffd54f; font-weight: bold; text-align: left; padding-left: 15px;'>{brecha_calculada:.1f}%</td></tr>"
            html_arg += '</table></div>'
            st.markdown(html_arg, unsafe_allow_html=True)

    with col_int:
        st.subheader("🌎 Mercado Internacional")
        def formatear_celda(valor, suffix="%"):
            if pd.isna(valor) or valor is None: return "<span style='color:#8ba1b6;'>-</span>"
            try:
                v_float = float(valor)
                if abs(v_float) < 0.001: return f"<span style='color:#8ba1b6;'>0.00{suffix}</span>"
                color = "#2ecca6" if v_float > 0 else "#ff6b6b"
                return f"<span style='color:{color}; font-weight:bold;'>{v_float:+.2f}{suffix}</span>"
            except: return "<span style='color:#8ba1b6;'>-</span>"

        html_int = '<div class="table-container"><table class="custom-table" style="width: 100%; font-size: 0.85rem;">'
        html_int += '<tr><th style="text-align: left;">Indicador Global</th><th>Cotización</th><th>Variación</th><th>1 Mes</th><th>6 Meses</th><th>12 Meses</th></tr>'
        for nombre, datos in macro_int_data.items():
            val = datos.get('valor')
            suffix = " pts" if "%" in nombre or "Yield Curve" in nombre else "%"
            val_str = f"{val:.2f}" if val is not None else "N/D"
            html_int += f"<tr><td class='col-header' style='text-align: left;'>{nombre}</td><td>{val_str}</td><td>{formatear_celda(datos.get('var_diaria'), suffix)}</td><td>{formatear_celda(datos.get('var_1m'), suffix)}</td><td>{formatear_celda(datos.get('var_6m'), suffix)}</td><td>{formatear_celda(datos.get('var_1y'), suffix)}</td></tr>"
        html_int += '</table></div>'
        st.markdown(html_int, unsafe_allow_html=True)

        st.write("")
        st.subheader("📅 Eventos Macro de EE.UU.")
        if eventos_eeuu:
            html_ev = '<div class="table-container"><table class="custom-table" style="width: 100%; font-size: 0.85rem;">'
            html_ev += '<tr><th style="text-align: left;">Evento de Alto Impacto</th><th>Fecha / Hora</th><th>Proyección</th><th>Resultado Actual</th></tr>'
            for ev in eventos_eeuu: html_ev += f"<tr><td class='col-header' style='text-align: left;'>{ev['Evento']}</td><td>{ev['Fecha/Hora']}</td><td>{ev['Proyección']}</td><td>{ev['Actual']}</td></tr>"
            html_ev += '</table></div>'
            st.markdown(html_ev, unsafe_allow_html=True)
        else:
            st.info("No hay eventos de alto impacto programados para los próximos días.")

@st.fragment
def render_nivel2_valuaciones():
    st.markdown("### Mercado y Valuaciones Relativas")
    with st.spinner("Descargando métricas de valuación institucional (Precio, Target, Upside, PEG, P/E, ROE)..."):
        val_data = obtener_valuaciones_mercado()
        col_v1, col_v2 = st.columns(2)
        with col_v1:
            st.subheader("🇺🇸 Principales Índices y ETFs (USA)")
            if val_data["USA"]: st.dataframe(pd.DataFrame(val_data["USA"]).set_index("Activo"), use_container_width=True)
        with col_v2:
            st.subheader("🇦🇷 Principales ADRs (Argentina)")
            if val_data["ARG"]: st.dataframe(pd.DataFrame(val_data["ARG"]).set_index("Activo"), use_container_width=True)
        st.caption("💡 *Nota: Un P/E (Price-to-Earnings) bajo frente a sus pares puede indicar subvaluación.*")

@st.fragment
def render_nivel3_gics():
    st.markdown("### Sectores GICS (Estados Unidos)")
    st.write("Análisis cuantitativo de los 11 sectores oficiales de la economía para identificar oportunidades de capital.")
    with st.spinner("Calculando Momentum e Investment Score por Sector..."):
        datos_sectores = obtener_datos_gics()
        if datos_sectores:
            html_gics = '<div class="table-container"><table class="custom-table" style="width: 100%;">'
            html_gics += '<tr><th style="text-align: left;">Sector (ETF)</th><th>P/E Ratio</th><th>Rend. 1 Mes</th><th>Rend. 6 Meses</th><th>Rend. 12 Meses</th><th>Investment Score</th></tr>'
            for s in datos_sectores:
                pe_str = f"{s['P/E']:.2f}" if s.get('P/E') is not None else "N/D"
                v1m_c = "#2ecca6" if s['1M (%)'] > 0 else "#ff6b6b"
                v6m_c = "#2ecca6" if s['6M (%)'] > 0 else "#ff6b6b"
                v12m_c = "#2ecca6" if s.get('12M (%)', 0) > 0 else "#ff6b6b"
                sc = s['Score']
                if sc >= 75: sc_color = "#2ecca6" 
                elif sc >= 50: sc_color = "#ffd54f" 
                else: sc_color = "#ff6b6b"
                html_gics += f"<tr><td class='col-header' style='text-align: left;'>{s['Sector']} ({s['ETF']})</td><td>{pe_str}</td><td style='color:{v1m_c}; font-weight:bold;'>{s['1M (%)']:+.2f}%</td><td style='color:{v6m_c}; font-weight:bold;'>{s['6M (%)']:+.2f}%</td><td style='color:{v12m_c}; font-weight:bold;'>{s.get('12M (%)', 0):+.2f}%</td><td><span style='background-color: {sc_color}20; color: {sc_color}; padding: 4px 10px; border-radius: 12px; font-weight: bold;'>{sc} / 100</span></td></tr>"
            html_gics += '</table></div>'
            st.markdown(html_gics, unsafe_allow_html=True)
            st.write("")
            st.markdown("#### 🔍 Composición Principal de Sectores")
            col_exp1, col_exp2 = st.columns(2)
            with col_exp1:
                with st.expander("💻 Tecnología (XLK)"): st.write("Microsoft (MSFT), Apple (AAPL), Nvidia (NVDA)")
                with st.expander("🏦 Financiero (XLF)"): st.write("Berkshire Hathaway (BRK.B), JPMorgan (JPM), Visa (V)")
                with st.expander("🛢️ Energía (XLE)"): st.write("Exxon Mobil (XOM), Chevron (CVX), ConocoPhillips (COP)")
            with col_exp2:
                with st.expander("⚕️ Salud (XLV)"): st.write("Eli Lilly (LLY), UnitedHealth (UNH), Johnson & Johnson (JNJ)")
                with st.expander("🛒 Consumo Básico (XLP)"): st.write("Procter & Gamble (PG), Costco (COST), Walmart (WMT)")
                with st.expander("🏭 Industriales (XLI)"): st.write("Caterpillar (CAT), Union Pacific (UNP), Boeing (BA)")

@st.fragment
def render_nivel4_merval():
    st.markdown("### 📈 Nivel 4: Screener Dinámico (Merval y Panel General)")
    st.write("Datos extraídos en vivo. Evaluación integral de liquidez (20 ruedas en ARS y USD), valuación y momento técnico.")
    
    with st.spinner("Analizando mercado y calculando RSI en vivo..."):
        merval_data = obtener_datos_merval()
        df_completo = pd.DataFrame(merval_data)
        
    if not df_completo.empty:
        cols_visibles = ["Ticker", "Precio (ARS)", "P/E", "P/BV", "Div Yield (%)", "Vol. 20d (M ARS)", "Vol. 20d (K USD)", "RSI", "Lectura"]
        cols_visibles = [c for c in cols_visibles if c in df_completo.columns]

        tab_lider, tab_general = st.tabs(["🏛️ Panel Principal (Alta Liquidez)", "🏢 Panel General (Mayor Riesgo/Retorno)"])
        
        def aplicar_estilos_merval(df):
            def color_rsi(val):
                try:
                    v = float(val)
                    if v > 70: return 'color: #ff4b4b; font-weight: bold'
                    elif v < 35: return 'color: #00ff00; font-weight: bold'
                    return ''
                except: return ''
            def color_pbv(val):
                try:
                    v = float(val)
                    if v < 1: return 'color: #00ff00; font-weight: bold'
                    return ''
                except: return ''
            def alert_vol(val):
                try:
                    v = float(val)
                    if v < 100: return 'color: #ff9900; font-style: italic'
                    return ''
                except: return ''
            
            formatos = {
                "Precio (ARS)": "{:,.2f}",
                "P/E": lambda x: f"{x:.2f}" if pd.notna(x) else "N/D",
                "P/BV": lambda x: f"{x:.2f}" if pd.notna(x) else "N/D",
                "Div Yield (%)": "{:.2f}%",
                "Vol. 20d (M ARS)": "{:,.2f}",
                "Vol. 20d (K USD)": lambda x: f"{x:,.1f}" if pd.notna(x) else "N/D",
                "RSI": lambda x: f"{x:.2f}" if pd.notna(x) else "N/D"
            }
            
            return (df.style
                    .format(formatos)
                    .map(color_rsi, subset=['RSI'])
                    .map(color_pbv, subset=['P/BV'])
                    .map(alert_vol, subset=['Vol. 20d (M ARS)']))

        with tab_lider:
            df_l = df_completo[df_completo["Panel"] == "Principal"][cols_visibles]
            if not df_l.empty:
                st.dataframe(aplicar_estilos_merval(df_l), hide_index=True, use_container_width=True)
            else: st.info("Sin datos disponibles para el Panel Principal.")
            
        with tab_general:
            df_g = df_completo[df_completo["Panel"] == "General"][cols_visibles]
            if not df_g.empty:
                st.dataframe(aplicar_estilos_merval(df_g), hide_index=True, use_container_width=True)
            else: st.info("Sin datos disponibles para el Panel General.")

    with st.expander("💡 ¿Cómo leer esta tabla para tomar decisiones? (Manual del Asesor)", expanded=False):
        st.markdown("""
        ### 1. El Riesgo Invisible: El Volumen (En Pesos y Dólares Reales)
-   **La regla:** Mira las columnas `Vol. 20d (M ARS)` y `Vol. 20d (K USD)`. Representan el monto promedio diario operado en las últimas 20 ruedas.
-   Si entras al Panel General y ves volúmenes menores a **$100M ARS** (menos de USD 60K diarios), entrar con mucho dinero es una trampa mortal. Te costará meses vender sin derrumbar el precio de tu propia acción. La aplicación colorea estos números en naranja.

        ### 2. Buscar "Valor" y "Renta" (Filtro Fundamental)
-   **La regla:** Mira la columna `P/BV` y `Div Yield (%)`.
-   Los `P/BV` marcados en **verde** (< 1.0x) son gangas contables (siempre verifica que no sea un *Value Trap* por distorsión inflacionaria).
-   Un `Div Yield` mayor a 3% significa que la empresa te paga un alquiler anual muy competitivo solo por sostener la acción.

        ### 3. Cuidado con el RSI Argentino (Filtro Técnico)
-   **🔴 RSI > 70:** Acción saturada de compradores. **Cuidado:** En Argentina, un salto fuerte del Dólar CCL arrastra el precio de la acción en pesos, disparando el RSI sin que la empresa mejore. Toma esto como señal para cobrar ganancias, no para comprar.
-   **🟢 RSI < 35:** Pánico de vendedores. Excelente momento para armar posición inicial si el `P/BV` también está en verde.
        """)

@st.fragment
def render_nivel5_ia():
    st.markdown("### 🤖 Nivel 5: Informe de Investigación Fundamental")
    st.write("Compila el contexto macroeconómico, sectorial y de valuación de compañías para generar un análisis 100% fundamental.")
    
    if st.button("Generar Informe Fundamental", type="primary"):
        with st.spinner("Compilando datos macroeconómicos, sectoriales y fundamentales..."):
            macro_arg = obtener_macro_argentina()
            macro_int = obtener_macro_internacional()
            gics = obtener_datos_gics()
            analisis_texto = generar_analisis_ia_fundamental(macro_arg, macro_int, gics)
            st.markdown((
                f"<div style='background-color: #12161f; padding: 25px 30px; border-radius: 12px; border-left: 5px solid #2ecca6; border-top: 1px solid #2a2e39; border-right: 1px solid #2a2e39; border-bottom: 1px solid #2a2e39; box-shadow: 0px 4px 15px rgba(0,0,0,0.2);'>"
                f"<div style='font-size: 1.05rem; line-height: 1.8; color: #e2e8f0;'>{analisis_texto}</div>"
                f"</div>"
            ), unsafe_allow_html=True)

@st.fragment
def render_noticias_cartera():
    st.subheader("📰 Titulares Recientes de tu Cartera")
    if st.session_state.get("datos_cargados"):
        with st.spinner("Rastreando agencias de noticias..."):
            noticias = obtener_noticias_acciones(st.session_state.tickers)
            for ticker, headlines in noticias.items():
                if headlines:
                    st.markdown(f"#### 🔵 {ticker}")
                    for h in headlines:
                        st.markdown((
                            f"<div style='background-color: #171b26; padding: 12px; border-radius: 6px; border-left: 4px solid #4d8bf0; margin-bottom:10px;'>"
                            f"<a href='{h['link']}' target='_blank' style='color: #e2e8f0; text-decoration: none; font-weight: 600; font-size: 0.95rem;'>{h['titulo']}</a>"
                            f"<p style='margin: 5px 0 0 0; color: #8ba1b6; font-size: 0.75rem;'>{h['fecha']}</p>"
                            f"</div>"
                        ), unsafe_allow_html=True)
                    st.write("")
    else: st.info("👈 Ingresa los tickers y presiona 'Sincronizar Datos' en la barra lateral.")

# --- RENDERIZADO PRINCIPAL ---
if menu_seccion == "Noticias de Mercado":
    st.header("Terminal de Decisiones de Inversión")
    tab_n1, tab_n2, tab_n3, tab_n4, tab_n5, tab_noticias = st.tabs([
        "🌍 Nivel 1: Macro", 
        "📊 Nivel 2: Valuaciones", 
        "🏢 Nivel 3: Sectores GICS", 
        "📈 Nivel 4: Merval",
        "🤖 Nivel 5: IA Cuantitativa",
        "📰 Noticias Cartera"
    ])
    with tab_n1: render_nivel1_macro()
    with tab_n2: render_nivel2_valuaciones()
    with tab_n3: render_nivel3_gics()
    with tab_n4: render_nivel4_merval()
    with tab_n5: render_nivel5_ia()
    with tab_noticias: render_noticias_cartera()
else:
    if st.session_state.get("datos_cargados"):
        dft = st.session_state.df_total
        if menu_seccion == "Datos y Valuación":
            st.header("Valuación Futura y Perfil de Mercado")
            filas_mostrar = ["Empresa", "Precio", "Fair Value (Target)", "Upside (%)", "Beta", "Volumen Promedio", "Forward P/E", "PEG Ratio", "EV/EBITDA", "Consenso (1-5)"]
            filas_reales = [f for f in filas_mostrar if f in dft.index]
            df_val = dft.loc[filas_reales]
            h1 = '<div class="table-container"><table class="custom-table"><tr><th>Indicador</th>'
            for col in df_val.columns:
                logo_html = f'<img src="{st.session_state.analisis[col]["logo_url"]}" class="company-logo" onerror="this.style.display=\'none\'">' if col in st.session_state.analisis and st.session_state.analisis[col].get("logo_url") else ''
                h1 += f'<th>{logo_html}{col}</th>'
            h1 += '</tr>'
            for idx in df_val.index:
                t_text = TOOLTIPS.get(idx, "")
                sty = "cursor: help; border-bottom: 1px dotted #888;" if t_text else ""
                h1 += f'<tr><td class="col-header" title="{t_text}"><span style="{sty}">{idx}</span></td>'
                for col in df_val.columns:
                    val = df_val.loc[idx, col]; cls = ""
                    if pd.isna(val) or val is None: v_sh = "-"
                    elif idx == "Beta":
                        v_b = float(val)
                        v_sh = f"<span style='color:#2ecca6;'>⇠</span> {v_b:.2f}" if v_b <= 1 else f"<span style='color:#ffd54f;'>⇡</span> {v_b:.2f}" if v_b <= 1.5 else f"<span style='color:#ff6b6b;'>⇢</span> {v_b:.2f}"
                    elif idx == "Upside (%)":
                        v_sh = f"{float(val)*100:.2f}%"
                        if float(val) > 0: cls = "highlight-green"
                    elif idx in ["Precio", "Fair Value (Target)"]: v_sh = f"${float(val):,.2f}"
                    elif idx == "Consenso (1-5)":
                        v_c = float(val); v_sh = f"{v_c:.1f}"
                        if v_c <= 2.5: cls = "highlight-green"
                    elif idx == "Empresa": v_sh = f"<b>{val}</b>"
                    elif idx == "Volumen Promedio": v_sh = f"{float(val)/1e6:.2f}M"
                    else: 
                        v_sh = f"{float(val):.2f}"
                        if idx == "PEG Ratio" and float(val) < 1.5: cls = "highlight-green"
                        elif idx == "EV/EBITDA" and float(val) < 12: cls = "highlight-green"
                    h1 += f'<td class="{cls}">{v_sh}</td>'
                h1 += '</tr>'
            st.markdown(h1 + '</table></div>', unsafe_allow_html=True)
        elif menu_seccion == "Comparativa":
            st.header(f"Ratios Contables (Evaluados como: {modo_estrategia})")
            df_comp = st.session_state.df_comp
            h2 = '<div class="table-container"><table class="custom-table"><tr><th>Indicador</th>'
            for col in df_comp.columns:
                if col == "REFERENCIA": h2 += f'<th>{col}</th>'
                else:
                    logo_html = f'<img src="{st.session_state.analisis[col]["logo_url"]}" class="company-logo" onerror="this.style.display=\'none\'">' if col in st.session_state.analisis and st.session_state.analisis[col].get("logo_url") else ''
                    h2 += f'<th>{logo_html}{col}</th>'
            h2 += '</tr>'
            for idx in df_comp.index:
                t_text = TOOLTIPS.get(idx, "")
                sty = "cursor: help; border-bottom: 1px dotted #888;" if t_text else ""
                h2 += f'<tr><td class="col-header" title="{t_text}"><span style="{sty}">{idx}</span></td>'
                for col in df_comp.columns:
                    val = df_comp.loc[idx, col]; cls = ""
                    if col == "REFERENCIA": h2 += f'<td class="col-ref">{val}</td>'; continue
                    elif pd.isna(val) or val is None: v_sh = "-"
                    elif idx == "Empresa": v_sh = f"<b>{val}</b>"
                    else:
                        try:
                            v_n = float(val)
                            if "%" in idx: v_sh = f"{v_n*100:.2f}%"
                            elif idx in ["Current Ratio", "Quick Ratio", "Debt/Equity", "PER"]: v_sh = f"{v_n:.2f}"
                            else: v_sh = str(v_n)
                        except: v_sh = str(val)
                    h2 += f'<td class="{cls}">{v_sh}</td>'
                h2 += '</tr>'
            st.markdown(h2 + '</table></div>', unsafe_allow_html=True)
        elif menu_seccion == "Evolución Financiera":
            st.header("Evolución Financiera Histórica")
            df_r, df_e = st.session_state.df_rev, st.session_state.df_eps
            
            # --- TEST QUIRÚRGICO TEMPORAL DE EPS ---
            with st.expander("🔬 Diagnóstico EPS en Vivo (Temporal)", expanded=True):
                import yfinance as yf
                st.write("**Registros en `df_eps`:**", len(df_e))
                for t_test in st.session_state.tickers[:3]:
                    q_test = yf.Ticker(t_test).quarterly_financials
                    filas_eps = [idx for idx in q_test.index if "EPS" in str(idx).upper() or "NET INCOME" in str(idx).upper()] if q_test is not None and not q_test.empty else []
                    st.write(f"**{t_test}** → Filas disponibles:", filas_eps)

            if df_r:
                st.subheader("Ingresos (Total Revenue)")
                df_rev_pd = pd.DataFrame(df_r).set_index("Ticker")
                h3 = '<div class="table-container"><table class="custom-table"><tr><th>Ticker</th>'
                for c in df_rev_pd.columns: h3 += f'<th>{c}</th>'
                h3 += '</tr>'
                for t_idx in df_rev_pd.index:
                    logo_html = f'<img src="{st.session_state.analisis[t_idx]["logo_url"]}" class="company-logo" onerror="this.style.display=\'none\'">' if t_idx in st.session_state.analisis and st.session_state.analisis[t_idx].get("logo_url") else ''
                    h3 += f'<tr><td class="col-header">{logo_html}{t_idx}</td>'
                    for c in df_rev_pd.columns:
                        val = df_rev_pd.loc[t_idx, c]
                        v_sh = str(val) if c == "Tendencia" else formatear_moneda(val)
                        h3 += f'<td>{v_sh}</td>'
                    h3 += '</tr>'
                st.markdown(h3 + '</table></div>', unsafe_allow_html=True)
                df_p = df_rev_pd.drop(columns=["Tendencia"]).reset_index().melt(id_vars="Ticker")
                df_p['v_b'] = pd.to_numeric(df_p['value'], errors='coerce') / 1e9
                df_p['Trimestre'] = df_p['variable'].str.split('<').str[0]
                st.altair_chart(alt.Chart(df_p).mark_line(point=True).encode(
                    x=alt.X('Trimestre', sort=None), y=alt.Y('v_b', title='Billions (USD)'), color='Ticker',
                    tooltip=['Ticker', 'Trimestre', 'v_b']
                ).properties(height=250).configure_view(strokeOpacity=0), use_container_width=True)
            if df_e:
                st.divider()
                st.subheader("Beneficio por Acción (EPS)")
                df_eps_pd = pd.DataFrame(df_e).set_index("Ticker")
                h4 = '<div class="table-container"><table class="custom-table"><tr><th>Ticker</th>'
                for c in df_eps_pd.columns: h4 += f'<th>{c}</th>'
                h4 += '</tr>'
                for t_idx in df_eps_pd.index:
                    logo_html = f'<img src="{st.session_state.analisis[t_idx]["logo_url"]}" class="company-logo" onerror="this.style.display=\'none\'">' if t_idx in st.session_state.analisis and st.session_state.analisis[t_idx].get("logo_url") else ''
                    h4 += f'<tr><td class="col-header">{logo_html}{t_idx}</td>'
                    for c in df_eps_pd.columns:
                        val = df_eps_pd.loc[t_idx, c]
                        v_sh = str(val) if c == "Tendencia" else f"{val:.2f}" if pd.notna(val) else "-"
                        h4 += f'<td>{v_sh}</td>'
                    h4 += '</tr>'
                st.markdown(h4 + '</table></div>', unsafe_allow_html=True)
                df_p_eps = df_eps_pd.drop(columns=["Tendencia"]).reset_index().melt(id_vars="Ticker")
                df_p_eps['value'] = pd.to_numeric(df_p_eps['value'], errors='coerce')
                df_p_eps['Trimestre'] = df_p_eps['variable'].str.split('<').str[0]
                st.altair_chart(alt.Chart(df_p_eps).mark_line(point=True).encode(
                    x=alt.X('Trimestre', sort=None), y=alt.Y('value', title='EPS (USD)'), color='Ticker', tooltip=['Ticker', 'Trimestre', 'value']
                ).properties(height=250).configure_view(strokeOpacity=0), use_container_width=True)
        elif menu_seccion == "Análisis Técnico":
            st.header("Osciladores y Tendencias")
            df_tec = pd.DataFrame(st.session_state.df_tec).set_index("Ticker").T
            if not df_tec.empty:
                h6 = '<div class="table-container"><table class="custom-table"><tr><th>Indicador Técnico</th>'
                for col in df_tec.columns:
                    logo_html = f'<img src="{st.session_state.analisis[col]["logo_url"]}" class="company-logo" onerror="this.style.display=\'none\'">' if col in st.session_state.analisis and st.session_state.analisis[col].get("logo_url") else ''
                    h6 += f'<th>{logo_html}{col}</th>'
                h6 += '</tr>'
                for idx in df_tec.index:
                    h6 += f'<tr><td class="col-header">{idx}</td>'
                    for col in df_tec.columns:
                        val = df_tec.loc[idx, col]; cls = ""
                        if pd.isna(val) or val is None: v_sh = "-"
                        elif "Dist." in idx:
                            v_f = float(val); v_sh = f"{'+' if v_f > 0 else ''}{v_f:.2f}%"
                            if "200d" in idx and 0 <= v_f <= 5: cls = "highlight-green"
                        elif "RSI" in idx and "Estado" not in idx: v_sh = f"{float(val):.2f}"
                        elif "Estado" in idx:
                            v_sh = str(val)
                            if "Oportunidad" in val: cls = "highlight-green"
                            elif "Eufórico" in val: cls = "highlight-red"
                        else: v_sh = str(val)
                        h6 += f'<td class="{cls}">{v_sh}</td>'
                    h6 += '</tr>'
                st.markdown(h6 + '</table></div>', unsafe_allow_html=True)
        elif menu_seccion == "Top 10 Elite":
            es_agresivo = "Agresivo" in modo_estrategia
            st.header(f"🏆 Selección Elite: {'Growth (Agresivo)' if es_agresivo else 'Value (Defensivo)'}")
            ana = st.session_state.analisis
            puntos = st.session_state.puntos
            posibles = st.session_state.posibles
            scores = []
            for t in st.session_state.tickers:
                if t in ana:
                    b_val = ana[t].get("beta_val")
                    u_val = ana[t].get("upside_val")
                    limite_beta = 1.5 if es_agresivo else 1.0
                    if b_val is not None and b_val <= limite_beta:
                        p_f = puntos.get(t, 0)
                        p_c = (1 if "2ecca6" in ana[t].get("rev_t", "") else 0) + (1 if "2ecca6" in ana[t].get("eps_t", "") else 0)
                        p_u = 1 if (u_val is not None and u_val > 0) else 0
                        total = (p_f + p_c + p_u)
                        scores.append({
                            "t": t, "total": total, "pf": p_f, "pc": p_c, "b": b_val, "u": u_val,
                            "m": ana[t].get("net_margin"), "rsi": ana[t].get("rsi_val"), "dsma": ana[t].get("dist_sma"),
                            "ef": (p_f/posibles[t]*100) if posibles.get(t,0)>0 else 0
                        })
            top10 = sorted(scores, key=lambda x: (x['total'], x['ef'], x['pc'], x['m'] if x['m'] else 0), reverse=True)[:10]
            if not top10: st.warning(f"Ninguna acción cumple el filtro estricto de riesgo de esta estrategia (Beta < {1.5 if es_agresivo else 1.0}).")
            else:
                st.write("---")
                for i, s in enumerate(top10):
                    col_box, col_text = st.columns([1, 4])
                    ticker = s['t']
                    with col_box:
                        logo_html = f'<img src="{st.session_state.analisis[ticker]["logo_url"]}" class="top10-logo" onerror="this.style.display=\'none\'">' if ticker in st.session_state.analisis and st.session_state.analisis[ticker].get("logo_url") else ''
                        st.markdown((
                            f"<div style='background-color: #12161f; padding: 12px 5px; border-radius: 12px; border: 1px solid #2a2e39; text-align: center; height: 100%; display: flex; flex-direction: column; justify-content: center; align-items: center;'>"
                            f"<p style='color:#a3a8b8; margin:0 0 5px 0; font-size: 0.75rem;'>Puesto #{i+1}</p>"
                            f"{logo_html}"
                            f"<h2 style='margin: 4px 0; color:#ffffff; font-size: 1.6rem;'>{ticker}</h2>"
                            f"<p style='color:#2ecca6; margin:0; font-size: 0.95rem;'><b>{s['total']} Puntos</b></p>"
                            f"</div>"
                        ), unsafe_allow_html=True)
                    with col_text:
                        roe = get_val(dft, "ROE (%)", ticker); net_margin = get_val(dft, "Margen Neto (%)", ticker)
                        fwd_pe = get_val(dft, "Forward P/E", ticker); peg = get_val(dft, "PEG Ratio", ticker)
                        evebitda = get_val(dft, "EV/EBITDA", ticker); div_yield = get_val(dft, "Div Yield (%)", ticker)
                        payout = get_val(dft, "Payout Ratio (%)", ticker); consenso = get_val(dft, "Consenso (1-5)", ticker)
                        deuda = get_val(dft, "Debt/Equity", ticker)
                        if es_agresivo:
                            fun_parts = []
                            if roe and roe > 0.15: fun_parts.append(f"ROE sobresaliente del <strong>{roe*100:.1f}%</strong>")
                            if net_margin and net_margin > 0.10: fun_parts.append(f"márgenes netos del <strong>{net_margin*100:.1f}%</strong>")
                            if deuda is not None and deuda < 1.0: fun_parts.append(f"deuda controlada (Debt/Equity: <strong>{deuda:.2f}</strong>)")
                            fun_str = "Excelente eficiencia de capital, con " + " y ".join(fun_parts) + "." if fun_parts else f"Cumple con {s['pf']} métricas institucionales de rentabilidad."
                        else:
                            fun_parts = []
                            if div_yield and div_yield > 0.02:
                                dy_str = f"rendimiento por dividendo del <strong>{div_yield*100:.1f}%</strong>"
                                if payout and payout < 0.6: dy_str += f" (seguro, Payout del <strong>{payout*100:.1f}%</strong>)"
                                fun_parts.append(dy_str)
                            if roe and roe > 0.10: fun_parts.append(f"sólida rentabilidad (ROE <strong>{roe*100:.1f}%</strong>)")
                            fun_str = "Destaca por su perfil de valor, ofreciendo " + " y ".join(fun_parts) + "." if fun_parts else f"Cumple con {s['pf']} métricas de solvencia defensiva."
                        mom_text = "Fuerte impulso alcista tanto en ingresos como en ganancias recientes." if s['pc'] == 2 else "Señales positivas en el crecimiento operativo reciente." if s['pc'] == 1 else "Estabilidad operativa sin un crecimiento expansivo en el corto plazo."
                        val_parts = [f"Beta: <strong>{s['b']:.2f}</strong>"]
                        if es_agresivo:
                            if fwd_pe: val_parts.append(f"Forward P/E: <strong>{fwd_pe:.1f}</strong>")
                            if peg and peg < 1.5: val_parts.append(f"PEG Ratio excepcional de <strong>{peg:.1f}</strong>")
                        else:
                            if evebitda and evebitda < 12: val_parts.append(f"Atractivo EV/EBITDA de <strong>{evebitda:.1f}</strong>")
                            elif fwd_pe and fwd_pe < 20: val_parts.append(f"Valoración razonable (Forward P/E: <strong>{fwd_pe:.1f}</strong>)")
                        if s['u'] and s['u'] > 0: val_parts.append(f"Upside analistas: <strong>{s['u']*100:.1f}%</strong>")
                        if consenso and consenso <= 2.5: val_parts.append(f"Consenso: <strong>Compra ({consenso:.1f}/5)</strong>")
                        riesgo_str = " | ".join(val_parts) + "."
                        r, d = s['rsi'], s['dsma']
                        tec_str = "Faltan datos históricos para emitir juicio técnico."
                        if r and d:
                            if r < 30: tec_str = f"🟢 <strong>COMPRA FUERTE:</strong> RSI en <strong>{r:.1f}</strong> indica sobreventa."
                            elif 0 <= d <= 5: tec_str = f"🟢 <strong>ENTRADA IDEAL:</strong> Rebote inminente sobre media de 200 días."
                            elif r > 70: tec_str = f"🔴 <strong>PRECAUCIÓN:</strong> RSI en <strong>{r:.1f}</strong> (euforia); alto riesgo de recorte."
                            elif d < 0: tec_str = f"🟡 <strong>ALERTA BAJISTA:</strong> Cotizando un <strong>{abs(d):.1f}%</strong> por debajo de media móvil de 200."
                            else: tec_str = f"⚪ <strong>ZONA NEUTRAL:</strong> RSI en <strong>{r:.1f}</strong>, tendencia estable."
                        
                        html_text = (
                            f"<div style='font-size: 0.88rem; line-height: 1.4; color: #cbd5e1; padding: 4px 0;'>"
                            f"<p style='margin: 0 0 6px 0; color:#ffffff; font-weight: 600; font-size: 0.95rem;'>💡 Racional de Inversión:</p>"
                            f"<p style='margin: 0 0 4px 0;'><strong>• Fundamental:</strong> {fun_str}</p>"
                            f"<p style='margin: 0 0 4px 0;'><strong>• Momentum:</strong> {mom_text}</p>"
                            f"<p style='margin: 0 0 4px 0;'><strong>• Perfil / Valoración:</strong> {riesgo_str}</p>"
                            f"<p style='margin: 0 0 0 0;'><strong>• Timing Técnico:</strong> {tec_str}</p>"
                            f"</div>"
                        )
                        st.markdown(html_text, unsafe_allow_html=True)
                    st.write("---")
    else:
        st.info("👈 Ingresa los tickers y presiona 'Sincronizar Datos' para comenzar el análisis.")
