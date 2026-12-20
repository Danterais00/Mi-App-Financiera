import streamlit as st
st.set_page_config(page_title="SmartInvest", layout="wide", initial_sidebar_state="expanded")

import pandas as pd
import altair as alt
from streamlit_option_menu import option_menu

from ui.components import inyectar_css, TOOLTIPS, formatear_moneda
from data.extractor import descargar_datos_mercado, analizar_ticker_tecnico_individual, escanear_checklist_cedears, obtener_ranking_liquidez_cedears, CEDEAR_LIQUIDOS
from models.calculators import calcular_puntajes
from data.moat_ia import evaluar_moat_y_riesgos_ia
from data.universo_byma import (
    obtener_universo_byma,
    normalizar_ticker_byma,
    parsear_archivo_cartera
)
from data.news import (
    obtener_macro_argentina, 
    obtener_macro_internacional, 
    obtener_noticias_acciones, 
    generar_analisis_ia_fundamental, 
    obtener_valuaciones_mercado, 
    obtener_datos_gics,
    obtener_datos_merval,
    obtener_eventos_macro_eeuu,
    obtener_renta_fija_argentina
)

APP_VERSION = "v20.24 - Screener Top 80 Dinámico (Liquidez 20 Ruedas + BYMA en Vivo)"

inyectar_css()
st.markdown('''
<style>
/* Opción B: Botón azul 'Sincronizando...' con ruedita girando al lado del texto dentro del mismo botón */
div[data-testid="stColumn"]:has(button[kind="primary"]) div[data-testid="stVerticalBlock"] {
    position: relative;
}
div[data-testid="stColumn"]:has(button[kind="primary"]) div[data-testid="stSpinner"] {
    position: absolute;
    top: 19px;
    left: calc(50% + 64px);
    transform: translate(-50%, -50%);
    z-index: 50;
    margin: 0 !important;
    padding: 0 !important;
    pointer-events: none;
    display: flex;
    align-items: center;
    justify-content: center;
}
div[data-testid="stColumn"]:has(button[kind="primary"]) div[data-testid="stSpinner"] > div {
    margin: 0 !important;
    padding: 0 !important;
}

/* Contenedor con scroll bidireccional y paneles fijos (Excel Freeze Panes) */
.freeze-table-container {
    max-height: 68vh;
    width: 100%;
    overflow: auto;
    border: 1px solid #2a2e39;
    border-radius: 8px;
    background-color: #12161f;
}
.freeze-table-container table.custom-table {
    border-collapse: separate;
    border-spacing: 0;
    width: max-content;
    min-width: 100%;
}
.freeze-table-container table.custom-table th,
.freeze-table-container table.custom-table td {
    border-bottom: 1px solid #2a2e39;
    border-right: 1px solid #2a2e39;
    white-space: nowrap;
}

/* Fila 1 fija arriba (Encabezado Indicador / Tickers) */
.freeze-table-container table.custom-table tr.row-sticky-1 th {
    position: sticky;
    top: 0;
    z-index: 20;
    background-color: #171b26 !important;
    height: 44px;
}

/* Fila 2 fija arriba (Empresa) */
.freeze-table-container table.custom-table tr.row-sticky-2 td {
    position: sticky;
    top: 44px;
    z-index: 19;
    background-color: #141923 !important;
    border-bottom: 2px solid #3a4152 !important;
}

/* Columna 1 fija a la izquierda (Indicador) - Aplicado a Comparativa, Datos y Valuación y Análisis Técnico */
.freeze-1col table.custom-table th.sticky-col-1,
.freeze-1col table.custom-table td.sticky-col-1,
.freeze-2col table.custom-table th.sticky-col-1,
.freeze-2col table.custom-table td.sticky-col-1 {
    position: sticky;
    left: 0;
    z-index: 15;
    background-color: #171b26 !important;
    min-width: 245px;
    max-width: 245px;
    width: 245px;
    box-sizing: border-box;
    text-align: left;
    padding-left: 14px;
    padding-right: 12px;
}

/* Columna 2 fija a la izquierda (REFERENCIA) - Solo en Comparativa (.freeze-2col) */
.freeze-2col table.custom-table th.sticky-col-2,
.freeze-2col table.custom-table td.sticky-col-2 {
    position: sticky;
    left: 245px;
    z-index: 15;
    background-color: #131822 !important;
    border-right: 2px solid #3a4152 !important;
    box-sizing: border-box;
}

/* Borde divisor fuerte en Columna 1 cuando solo hay 1 columna fija (.freeze-1col) */
.freeze-1col table.custom-table th.sticky-col-1,
.freeze-1col table.custom-table td.sticky-col-1 {
    border-right: 2px solid #3a4152 !important;
}

/* Intersecciones superiores izquierdas (Fila 1 y Fila 2 cruzando con Col 1 y Col 2) */
.freeze-1col table.custom-table tr.row-sticky-1 th.sticky-col-1,
.freeze-2col table.custom-table tr.row-sticky-1 th.sticky-col-1,
.freeze-2col table.custom-table tr.row-sticky-1 th.sticky-col-2 {
    z-index: 30 !important;
    background-color: #171b26 !important;
}
.freeze-1col table.custom-table tr.row-sticky-2 td.sticky-col-1,
.freeze-2col table.custom-table tr.row-sticky-2 td.sticky-col-1,
.freeze-2col table.custom-table tr.row-sticky-2 td.sticky-col-2 {
    z-index: 29 !important;
    background-color: #141923 !important;
}
</style>
''', unsafe_allow_html=True)

if 'datos_cargados' not in st.session_state:
    st.session_state.datos_cargados = False
if 'tickers_seleccionados' not in st.session_state:
    st.session_state.tickers_seleccionados = []
if 'carrito_tickers_final' not in st.session_state:
    st.session_state.carrito_tickers_final = []
if 'editor_version' not in st.session_state:
    st.session_state.editor_version = 0
if 'editor_base_tickers' not in st.session_state:
    st.session_state.editor_base_tickers = []
if 'editor_scope_actual' not in st.session_state:
    st.session_state.editor_scope_actual = ""
if 'seccion_activa' not in st.session_state:
    st.session_state.seccion_activa = "Selección de Cartera"
if 'nav_seq_cartera' not in st.session_state:
    st.session_state.nav_seq_cartera = 0
if 'nav_seq_mercado' not in st.session_state:
    st.session_state.nav_seq_mercado = 0
if 'nav_seq_tecnico' not in st.session_state:
    st.session_state.nav_seq_tecnico = 0

OPCIONES_CARTERA = ["Selección de Cartera", "Datos y Valuación", "Comparativa", "Evolución Financiera", "Top 5 Elite"]
OPCIONES_TECNICO = ["Análisis Técnico"]
OPCIONES_MERCADO = ["Macro y Renta Fija", "Valuaciones y Sectores", "Screener Merval", "Informe Estratégico IA", "Noticias de Cartera"]

def ir_a_seccion(nombre_seccion):
    st.session_state.seccion_activa = nombre_seccion
    if nombre_seccion in OPCIONES_CARTERA:
        st.session_state.nav_seq_cartera += 1
    elif nombre_seccion in OPCIONES_TECNICO:
        st.session_state.nav_seq_tecnico += 1
    elif nombre_seccion in OPCIONES_MERCADO:
        st.session_state.nav_seq_mercado += 1

en_cartera = st.session_state.seccion_activa in OPCIONES_CARTERA
en_tecnico = st.session_state.seccion_activa in OPCIONES_TECNICO
en_mercado = st.session_state.seccion_activa in OPCIONES_MERCADO

idx_cartera_actual = OPCIONES_CARTERA.index(st.session_state.seccion_activa) if en_cartera else 0
idx_tecnico_actual = OPCIONES_TECNICO.index(st.session_state.seccion_activa) if en_tecnico else 0
idx_mercado_actual = OPCIONES_MERCADO.index(st.session_state.seccion_activa) if en_mercado else 0

def _on_nav_cartera(key):
    val = st.session_state.get(key)
    if val:
        st.session_state.seccion_activa = val
        if not en_cartera:
            st.session_state.nav_seq_tecnico += 1
            st.session_state.nav_seq_mercado += 1

def _on_nav_tecnico(key):
    val = st.session_state.get(key)
    if val:
        st.session_state.seccion_activa = val
        if not en_tecnico:
            st.session_state.nav_seq_cartera += 1
            st.session_state.nav_seq_mercado += 1

def _on_nav_mercado(key):
    val = st.session_state.get(key)
    if val:
        st.session_state.seccion_activa = val
        if not en_mercado:
            st.session_state.nav_seq_cartera += 1
            st.session_state.nav_seq_tecnico += 1

estilo_sel_cartera = (
    {"background-color": "#4d8bf0", "color": "#ffffff", "font-weight": "600"}
    if en_cartera else
    {"background-color": "transparent", "color": "#a3a8b8", "font-weight": "400"}
)
estilo_sel_tecnico = (
    {"background-color": "#a78bfa", "color": "#0b0e14", "font-weight": "700"}
    if en_tecnico else
    {"background-color": "transparent", "color": "#a3a8b8", "font-weight": "400"}
)
estilo_sel_mercado = (
    {"background-color": "#2ecca6", "color": "#0b0e14", "font-weight": "700"}
    if en_mercado else
    {"background-color": "transparent", "color": "#a3a8b8", "font-weight": "400"}
)

with st.sidebar:
    st.markdown("<p style='color:#8ba1b6; font-size:0.75rem; font-weight:700; letter-spacing:0.8px; margin-bottom:4px;'>PERFIL DE EMBUDOS</p>", unsafe_allow_html=True)
    modo_estrategia = st.selectbox("Estrategia activa:", ["Crecimiento (Agresivo)", "Fortaleza (Defensivo)"], label_visibility="collapsed")
    st.write("")

    st.markdown("<p style='color:#8ba1b6; font-size:0.75rem; font-weight:700; letter-spacing:0.8px; margin-bottom:4px;'>📊 ANÁLISIS DE CARTERA</p>", unsafe_allow_html=True)
    option_menu(
        menu_title=None,
        options=OPCIONES_CARTERA,
        icons=['house-door', 'buildings', 'bar-chart-line', 'graph-up-arrow', 'trophy'],
        default_index=idx_cartera_actual,
        key=f"nav_cartera_{st.session_state.nav_seq_cartera}",
        on_change=_on_nav_cartera,
        styles={
            "container": {"padding": "0!important", "background-color": "transparent"},
            "icon": {"color": "#a3a8b8", "font-size": "15px"},
            "nav-link": {"font-size": "13.5px", "text-align": "left", "margin": "2px 0", "--hover-color": "#1f2430", "color": "#a3a8b8", "white-space": "nowrap"},
            "nav-link-selected": estilo_sel_cartera,
        }
    )

    st.write("")
    st.markdown("<p style='color:#8ba1b6; font-size:0.75rem; font-weight:700; letter-spacing:0.8px; margin-bottom:4px;'>📡 ANÁLISIS TÉCNICO</p>", unsafe_allow_html=True)
    option_menu(
        menu_title=None,
        options=OPCIONES_TECNICO,
        icons=['activity'],
        default_index=idx_tecnico_actual,
        key=f"nav_tecnico_{st.session_state.nav_seq_tecnico}",
        on_change=_on_nav_tecnico,
        styles={
            "container": {"padding": "0!important", "background-color": "transparent"},
            "icon": {"color": "#a3a8b8", "font-size": "15px"},
            "nav-link": {"font-size": "13.5px", "text-align": "left", "margin": "2px 0", "--hover-color": "#1f2430", "color": "#a3a8b8", "white-space": "nowrap"},
            "nav-link-selected": estilo_sel_tecnico,
        }
    )

    st.write("")
    st.markdown("<p style='color:#8ba1b6; font-size:0.75rem; font-weight:700; letter-spacing:0.8px; margin-bottom:4px;'>🌎 MERCADO & ESTRATEGIA IA</p>", unsafe_allow_html=True)
    option_menu(
        menu_title=None,
        options=OPCIONES_MERCADO,
        icons=['globe-americas', 'pie-chart', 'currency-dollar', 'robot', 'newspaper'],
        default_index=idx_mercado_actual,
        key=f"nav_mercado_{st.session_state.nav_seq_mercado}",
        on_change=_on_nav_mercado,
        styles={
            "container": {"padding": "0!important", "background-color": "transparent"},
            "icon": {"color": "#a3a8b8", "font-size": "15px"},
            "nav-link": {"font-size": "13.5px", "text-align": "left", "margin": "2px 0", "--hover-color": "#1f2430", "color": "#a3a8b8", "white-space": "nowrap"},
            "nav-link-selected": estilo_sel_mercado,
        }
    )

menu_seccion = st.session_state.seccion_activa

st.markdown(f"""
    <div style="margin-top: -30px; margin-bottom: 18px;">
        <h1 style="margin: 0; padding: 0; font-size: 2.2rem; font-weight: 700; color: #ffffff; letter-spacing: -0.5px;">SmartInvest</h1>
        <p style="margin: 0; padding: 0; color: #8ba1b6; font-size: 0.9rem; font-weight: 500;">{APP_VERSION}</p>
    </div>
""", unsafe_allow_html=True)

def _sincronizar_estado_seleccion(nueva_lista, resetear_editor=True):
    """Sincroniza la lista maestra y el carrito inferior; solo remonta el editor cuando se pide explícitamente."""
    limpia = []
    for t in nueva_lista:
        if t and t not in limpia:
            limpia.append(t)
    limpia = limpia[:30]
    st.session_state.tickers_seleccionados = limpia
    st.session_state.carrito_tickers_final = list(limpia)
    if resetear_editor:
        st.session_state.editor_version += 1
        st.session_state.editor_base_tickers = list(limpia)

def _obtener_mapa_sectores():
    try:
        univ, _ = obtener_universo_byma()
        return {u["ticker"]: u["sector"] for u in univ}
    except Exception:
        return {}

def ejecutar_sincronizacion(lista_tickers, spinner_slot=None):
    lista_limpia = []
    for t in lista_tickers:
        if t and t not in lista_limpia:
            lista_limpia.append(t)
    lista_limpia = lista_limpia[:30]
    if not lista_limpia:
        st.warning("Selecciona al menos 1 activo antes de sincronizar.")
        return

    ctx = spinner_slot if spinner_slot is not None else st.container()
    with ctx:
        with st.spinner(""):
            df_fun, df_tec, df_rev, df_eps, analisis = descargar_datos_mercado(tuple(lista_limpia))
            if df_fun is not None:
                df_total, df_comp, top5_embudo, descartados_embudo = calcular_puntajes(df_fun, lista_limpia, modo_estrategia, mapa_sectores=_obtener_mapa_sectores())
                st.session_state.update({
                    "datos_cargados": True,
                    "df_total": df_total,
                    "df_comp": df_comp,
                    "df_rev": df_rev,
                    "df_eps": df_eps,
                    "df_tec": df_tec,
                    "analisis": analisis,
                    "top5_embudo": top5_embudo,
                    "descartados_embudo": descartados_embudo,
                    "tickers": lista_limpia,
                    "estrategia_cargada": modo_estrategia,
                })
                ir_a_seccion("Datos y Valuación")
                st.rerun()

if st.session_state.get("datos_cargados") and st.session_state.get("estrategia_cargada") != modo_estrategia:
    datos_reconstruidos = []
    for t in st.session_state.tickers:
        if t in st.session_state.df_total.columns:
            fila = dict(zip(st.session_state.df_total.index, st.session_state.df_total[t]))
            fila["Ticker"] = t
            datos_reconstruidos.append(fila)
    if datos_reconstruidos:
        df_total, df_comp, top5_embudo, descartados_embudo = calcular_puntajes(datos_reconstruidos, st.session_state.tickers, modo_estrategia, mapa_sectores=_obtener_mapa_sectores())
        st.session_state.update({
            "df_total": df_total,
            "df_comp": df_comp,
            "top5_embudo": top5_embudo,
            "descartados_embudo": descartados_embudo,
            "estrategia_cargada": modo_estrategia
        })

def get_val(df, metric, ticker):
    try:
        val = df.loc[metric, ticker]
        return float(val) if not pd.isna(val) else None
    except: return None

def render_barra_estado_cartera():
    tks = st.session_state.get("tickers", [])
    resumen_tks = ", ".join(tks[:10]) + (f" (+{len(tks)-10} más)" if len(tks) > 10 else "")
    c_info, c_btn1, c_btn2 = st.columns([3.8, 1.1, 0.9])
    with c_info:
        st.markdown(
            f"<div style='background-color:#12161f; border:1px solid #2a2e39; border-radius:8px; padding:10px 14px; font-size:0.86rem; color:#cbd5e1;'>"
            f"📌 <strong>Cartera activa ({len(tks)}):</strong> <span style='color:#2ecca6;'>{resumen_tks}</span>"
            f"</div>",
            unsafe_allow_html=True
        )
    with c_btn1:
        if st.button("✏️ Cambiar Selección", width="stretch"):
            st.session_state.editor_version += 1
            st.session_state.editor_base_tickers = list(st.session_state.tickers_seleccionados)
            ir_a_seccion("Selección de Cartera")
            st.rerun()
    with c_btn2:
        if st.button("Limpiar Caché 🧹", width="stretch"):
            st.cache_data.clear()
            st.session_state.datos_cargados = False
            st.toast("Caché limpiada correctamente.", icon="🧹")
            st.rerun()
    st.write("")


# ==============================================================================
# PANTALLA DE INICIO: FLUJO CRONOLÓGICO CON SCROLL FIJO EN EL EXPLORADOR
# ==============================================================================
def render_inicio_seleccion():
    st.header("🏠 Selección de Cartera (CEDEARs y Acciones Locales)")

    universo, fuente_live = obtener_universo_byma()
    locales_set = {u["ticker"] for u in universo if u["tipo"] == "Local ARS"}
    mapa_etiquetas = {
        u["ticker"]: f"{u['ticker']} — {u['nombre']} [{u['tipo']}]"
        for u in universo
    }
    for t_sel in st.session_state.tickers_seleccionados:
        if t_sel not in mapa_etiquetas:
            mapa_etiquetas[t_sel] = f"{t_sel} — Activo Personalizado"

    # --------------------------------------------------------------------------
    # PASO 1: FILTRAR UNIVERSO Y SECTOR
    # --------------------------------------------------------------------------
    col_f1, col_f2 = st.columns([1.8, 2.2])
    with col_f1:
        filtro_tipo = st.radio(
            "Filtrar universo:",
            ["Todos (CEDEARs + Local)", "Solo CEDEARs (Subyacente USD)", "Solo Acciones Locales (.BA)"],
            horizontal=False
        )
    with col_f2:
        sectores_base = sorted(list({u["sector"] for u in universo if u["sector"] not in ("Otros CEDEARs BYMA", "Panel General BYMA")}))
        extras = [s for s in ("Otros CEDEARs BYMA", "Panel General BYMA") if any(u["sector"] == s for u in universo)]
        sectores_disp = ["Todos los sectores"] + sectores_base + extras
        filtro_sector = st.selectbox("Filtrar por sector:", sectores_disp)

    # Si cambió el filtro de universo o sector, fijar nueva base para el editor sin saltar al tildar
    scope_actual = f"{filtro_tipo}|{filtro_sector}"
    if st.session_state.editor_scope_actual != scope_actual:
        st.session_state.editor_scope_actual = scope_actual
        st.session_state.editor_base_tickers = list(st.session_state.tickers_seleccionados)

    st.write("")

    # --------------------------------------------------------------------------
    # PASO 2: EXPLORADOR CON CASILLAS (65%) + IMPORTAR / MANUAL (35%)
    # --------------------------------------------------------------------------
    col_izq, col_der = st.columns([0.65, 0.35], gap="medium")

    with col_izq:
        st.markdown("#### 📋 Explorador con Casillas de Verificación (Tildar con el mouse)")
        base_set = set(st.session_state.editor_base_tickers)
        filas_filtradas = [
            {
                "Sel.": u["ticker"] in base_set,
                "Ticker": u["ticker"],
                "Empresa / Descripción": u["nombre"],
                "Mercado": u["tipo"],
                "Sector": u["sector"]
            }
            for u in universo
            if (filtro_tipo == "Todos (CEDEARs + Local)" or
                (filtro_tipo == "Solo CEDEARs (Subyacente USD)" and u["tipo"] == "CEDEAR → USD") or
                (filtro_tipo == "Solo Acciones Locales (.BA)" and u["tipo"] == "Local ARS"))
            and (filtro_sector == "Todos los sectores" or u["sector"] == filtro_sector)
        ]
        df_cat = pd.DataFrame(filas_filtradas)

        if not df_cat.empty:
            # La clave permanece constante mientras el usuario hace scroll y tilda en este filtro
            editor_key = f"ed_byma_{scope_actual}_v{st.session_state.editor_version}"

            def _on_editor_change():
                estado_ed = st.session_state.get(editor_key, {})
                edited_rows = estado_ed.get("edited_rows", {})
                nueva_lista = list(st.session_state.editor_base_tickers)
                for row_idx_str, cambios in edited_rows.items():
                    if "Sel." in cambios:
                        row_idx = int(row_idx_str)
                        if 0 <= row_idx < len(filas_filtradas):
                            t_objetivo = filas_filtradas[row_idx]["Ticker"]
                            if cambios["Sel."]:
                                if t_objetivo not in nueva_lista and len(nueva_lista) < 30:
                                    nueva_lista.append(t_objetivo)
                            else:
                                if t_objetivo in nueva_lista:
                                    nueva_lista.remove(t_objetivo)
                # resetear_editor=False evita remontar la tabla y conserva la posición del scroll
                _sincronizar_estado_seleccion(nueva_lista, resetear_editor=False)

            st.data_editor(
                df_cat,
                hide_index=True,
                width="stretch",
                disabled=["Ticker", "Empresa / Descripción", "Mercado", "Sector"],
                height=255,
                key=editor_key,
                on_change=_on_editor_change
            )
        else:
            st.info("No hay activos para esta combinación de filtros.")

    with col_der:
        st.markdown("#### 📂 Importar / Agregar Manual")
        archivo_subido = st.file_uploader(
            "Importar CSV/Excel (Broker / Comafi):",
            type=["csv", "xlsx", "xls", "txt"],
            key="uploader_cartera"
        )
        if archivo_subido is not None:
            detectados = parsear_archivo_cartera(archivo_subido, locales_set)
            if detectados:
                if st.button(f"📥 Cargar {len(detectados)} tickers del archivo", width="stretch", key="btn_cargar_archivo"):
                    _sincronizar_estado_seleccion(detectados, resetear_editor=True)
                    st.rerun()
            else:
                st.warning("Sin tickers válidos en el archivo.")

        manual_raw = st.text_input(
            "Agregar ticker manual (separados por coma):",
            placeholder="Ej: ISRG, VRTX, TGSU2.BA",
            key="input_manual_ticker"
        )
        if st.button("➕ Sumar a la lista", width="stretch", key="btn_sumar_manual") and manual_raw:
            nuevos = list(st.session_state.tickers_seleccionados)
            for raw_t in manual_raw.split(","):
                tn = normalizar_ticker_byma(raw_t, locales_set)
                if tn and tn not in nuevos and len(nuevos) < 30:
                    nuevos.append(tn)
            _sincronizar_estado_seleccion(nuevos, resetear_editor=True)
            st.rerun()

    st.write("")

    # --------------------------------------------------------------------------
    # PASO 3: BARRA CONSOLIDADORA DE TICKERS SELECCIONADOS (CARRITO VISUAL)
    # --------------------------------------------------------------------------
    st.markdown("#### 🧾 Cartera Seleccionada (Puedes quitar activos haciendo clic en la `×`)")
    opciones_carrito = list(dict.fromkeys([u["ticker"] for u in universo] + st.session_state.tickers_seleccionados))

    def _on_carrito_change():
        seleccion_widget = st.session_state.get("carrito_tickers_final", [])
        _sincronizar_estado_seleccion(seleccion_widget, resetear_editor=True)

    st.multiselect(
        "Tickers listos para analizar:",
        options=opciones_carrito,
        format_func=lambda x: mapa_etiquetas.get(x, x),
        max_selections=30,
        placeholder="Aquí irán apareciendo los tickers que tildes arriba o importes desde archivo...",
        label_visibility="collapsed",
        key="carrito_tickers_final",
        on_change=_on_carrito_change
    )

    st.write("---")

    # --------------------------------------------------------------------------
    # PASO 4: ESTADO FINAL Y BOTONES DE ACCIÓN
    # --------------------------------------------------------------------------
    c_act1, c_act2, c_act3 = st.columns([2.6, 1.1, 1.1])
    with c_act1:
        total_sel = len(st.session_state.tickers_seleccionados)
        badge_fuente = f"🟢 {len(universo)} activos BYMA en vivo" if fuente_live else f"🟡 {len(universo)} activos catálogo BYMA"
        st.markdown(f"**Activos seleccionados:** `{total_sel} / 30` · {badge_fuente}")
    with c_act2:
        if st.button("🗑️ Vaciar Lista", width="stretch"):
            _sincronizar_estado_seleccion([], resetear_editor=True)
            st.rerun()
    with c_act3:
        btn_slot = st.empty()
        spinner_placeholder = st.empty()
        btn_sync = btn_slot.button("Sincronizar Datos 🔄", type="primary", width="stretch")
    if btn_sync:
        btn_slot.button("Sincronizando...     ", type="primary", width="stretch", disabled=True)
        ejecutar_sincronizacion(st.session_state.tickers_seleccionados, spinner_slot=spinner_placeholder)
        btn_slot.button("Sincronizar Datos 🔄", type="primary", width="stretch")


# ==============================================================================
# FRAGMENTOS DE MERCADO Y ESTRATEGIA IA (NIVELES 1 A 5)
# ==============================================================================

@st.fragment
def render_nivel1_macro():
    st.header("🌍 Nivel 1: Contexto Macroeconómico y Renta Fija")
    brecha_calculada = None
    with st.spinner(""):
        macro_arg_data = obtener_macro_argentina()
        macro_int_data = obtener_macro_internacional()
        eventos_eeuu = obtener_eventos_macro_eeuu()
        rf_arg = obtener_renta_fija_argentina()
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
        
        celdas_3x3 = [
            ("MERVAL (ARS)", texto_merv_val),
            ("MERVAL (USD)", texto_merv_usd),
            ("RIESGO PAÍS", texto_rp_val),
            ("BONO AL30", texto_al30),
            ("INFLACIÓN", texto_inf),
            ("RESERVAS BRUTAS (BCRA)", texto_reservas),
            ("TASA BADLAR", texto_badlar),
            ("TNA (PF 30D)", texto_tna),
            ("TASA TAMAR", texto_tamar),
        ]
        items_html = ""
        for idx_c, (lbl_c, val_c) in enumerate(celdas_3x3):
            borde_top = "border-top: 1px solid #2a2e39; padding-top: 12px;" if idx_c >= 3 else "padding-bottom: 12px;"
            borde_izq = "border-left: 1px solid #2a2e39; padding-left: 12px;" if (idx_c % 3) != 0 else "padding-right: 8px;"
            items_html += (
                f"<div style='box-sizing: border-box; {borde_top} {borde_izq} display: flex; flex-direction: column; justify-content: center;'>"
                f"<p style='margin:0; color:#a3a8b8; font-size:0.72rem; font-weight:700; letter-spacing:0.3px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;'>{lbl_c}</p>"
                f"<h4 style='margin:6px 0 0 0; color:#ffffff; font-size: 1.02rem; font-weight: 700;'>{val_c}</h4>"
                f"</div>"
            )
        html_caja = (
            f"<div style='background-color: #12161f; padding: 16px; border-radius: 8px; border: 1px solid #2a2e39; margin-bottom:15px; "
            f"display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));'>"
            f"{items_html}"
            f"</div>"
        )
        st.markdown(html_caja, unsafe_allow_html=True)
        
        if dolares:
            val_oficial = next((float(d['venta']) for d in dolares if d['nombre'] == 'Oficial'), None)
            val_ccl = next((float(d['venta']) for d in dolares if d['nombre'] == 'CCL'), None)
            brecha_calculada = ((val_ccl / val_oficial) - 1) * 100 if val_oficial and val_ccl else None
            html_arg = '<div class="table-container" style="margin-bottom: 20px;"><table class="custom-table" style="width: 100%;">'
            html_arg += '<tr><th style="text-align: left;">Tipo de Cambio</th><th>Venta</th><th>Compra</th></tr>'
            for d in dolares: 
                color_row = "background-color: rgba(46, 204, 166, 0.05);" if d['nombre'] == "Mayorista" else ""
                html_arg += f"<tr style='{color_row}'><td class='col-header' style='text-align: left;'>Dólar {d['nombre']}</td><td>${d['venta']}</td><td><span style='color:#8ba1b6;'>${d['compra']}</span></td></tr>"
            if brecha_calculada is not None: html_arg += f"<tr style='background-color: rgba(255, 213, 79, 0.05);'><td class='col-header' style='text-align: left; color: #ffd54f;'>Brecha (CCL / Oficial)</td><td colspan='2' style='color: #ffd54f; font-weight: bold; text-align: left; padding-left: 15px;'>{brecha_calculada:.1f}%</td></tr>"
            html_arg += '</table></div>'
            st.markdown(html_arg, unsafe_allow_html=True)

        st.subheader("💵 Renta Fija Argentina (Curva en Vivo)")
        tab_rf_ars, tab_rf_usd = st.tabs(["🇦🇷 Pesos (Lecaps / Boncaps / CER)", "🇺🇸 Dólares (Bonares / Globales / ONs)"])
        with tab_rf_ars:
            if rf_arg and rf_arg.get("pesos"):
                df_rf_p = pd.DataFrame(rf_arg["pesos"])[["Ticker", "Segmento", "Precio ($)", "TEM (%)", "TNA (%)", "Var. Día (%)", "Plazo / Vto"]]
                st.dataframe(df_rf_p, hide_index=True, width="stretch")
            else:
                st.info("Sin cotizaciones intradiarias de Lecaps/Boncaps disponibles en este momento.")
        with tab_rf_usd:
            if rf_arg and rf_arg.get("dolares"):
                df_rf_u = pd.DataFrame(rf_arg["dolares"])[["Ticker", "Segmento", "Moneda", "Precio", "Var. Día (%)"]]
                st.dataframe(df_rf_u, hide_index=True, width="stretch")
            else:
                st.info("Sin cotizaciones intradiarias de Soberanos/ONs disponibles en este momento.")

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
def render_valuaciones_y_sectores():
    st.header("📊 Niveles 2 y 3: Valuaciones Relativas y Sectores GICS")
    with st.spinner(""):
        val_data = obtener_valuaciones_mercado()
        datos_sectores = obtener_datos_gics()

    col_v1, col_v2 = st.columns(2)
    with col_v1:
        st.subheader("🇺🇸 Principales Índices y Líderes (USA)")
        if val_data["USA"]: st.dataframe(pd.DataFrame(val_data["USA"]).set_index("Activo"), width="stretch")
    with col_v2:
        st.subheader("🇦🇷 Principales ADRs (Argentina)")
        if val_data["ARG"]: st.dataframe(pd.DataFrame(val_data["ARG"]).set_index("Activo"), width="stretch")

    st.divider()
    st.subheader("🏢 Fortaleza Sectorial EE.UU. (11 Sectores GICS)")
    if datos_sectores:
        html_gics = '<div class="table-container"><table class="custom-table" style="width: 100%;">'
        html_gics += '<tr><th style="text-align: left;">Sector (ETF)</th><th>Rend. 1 Mes</th><th>Rend. 6 Meses</th><th>Rend. 12 Meses</th><th>Investment Score</th></tr>'
        for s in datos_sectores:
            v1m_c = "#2ecca6" if s['1M (%)'] > 0 else "#ff6b6b"
            v6m_c = "#2ecca6" if s['6M (%)'] > 0 else "#ff6b6b"
            v12m_c = "#2ecca6" if s.get('12M (%)', 0) > 0 else "#ff6b6b"
            sc = s['Score']
            sc_color = "#2ecca6" if sc >= 75 else "#ffd54f" if sc >= 50 else "#ff6b6b"
            html_gics += f"<tr><td class='col-header' style='text-align: left;'>{s['Sector']} ({s['ETF']})</td><td style='color:{v1m_c}; font-weight:bold;'>{s['1M (%)']:+.2f}%</td><td style='color:{v6m_c}; font-weight:bold;'>{s['6M (%)']:+.2f}%</td><td style='color:{v12m_c}; font-weight:bold;'>{s.get('12M (%)', 0):+.2f}%</td><td><span style='background-color: {sc_color}20; color: {sc_color}; padding: 4px 10px; border-radius: 12px; font-weight: bold;'>{sc} / 100</span></td></tr>"
        html_gics += '</table></div>'
        st.markdown(html_gics, unsafe_allow_html=True)

@st.fragment
def render_nivel4_merval():
    st.header("📈 Nivel 4: Screener Dinámico (Merval y Panel General)")
    st.write("Evaluación integral de liquidez (20 ruedas en ARS y USD), valuación contable y momento técnico.")
    
    with st.spinner(""):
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
                st.dataframe(aplicar_estilos_merval(df_l), hide_index=True, width="stretch")
            else: st.info("Sin datos disponibles para el Panel Principal.")
            
        with tab_general:
            df_g = df_completo[df_completo["Panel"] == "General"][cols_visibles]
            if not df_g.empty:
                st.dataframe(aplicar_estilos_merval(df_g), hide_index=True, width="stretch")
            else: st.info("Sin datos disponibles para el Panel General.")

    with st.expander("💡 ¿Cómo leer esta tabla para tomar decisiones?", expanded=False):
        st.markdown("""
        - **Volumen (Liquidez):** En Panel General, montos menores a **$100M ARS** diarios implican alto riesgo de iliquidez al salir.
        - **P/BV < 1.0x (Verde):** Cotiza por debajo de su valor libro contable.
        - **RSI < 35 (Verde) / > 70 (Rojo):** Sobreventa técnica vs. sobrecompra por suba del CCL o euforia.
        """)

@st.fragment
def render_nivel5_ia():
    st.header("🤖 Nivel 5: Informe Estratégico Fundamental (Renta Fija vs. Variable)")
    st.write("Integra la macro local e internacional, las tasas de Lecaps/Boncaps/CER, Soberanos (AL30/GD30) y ONs con las valuaciones bursátiles para recomendar la estrategia por perfil (**Conservador**, **Moderado**, **Agresivo**) y moneda (**Pesos** y **Dólares**).")
    
    if st.button("Generar Informe Fundamental y Estrategia", type="primary"):
        with st.spinner(""):
            macro_arg = obtener_macro_argentina()
            macro_int = obtener_macro_internacional()
            gics = obtener_datos_gics()
            resultado_ia = generar_analisis_ia_fundamental(macro_arg, macro_int, gics)

            if isinstance(resultado_ia, dict):
                modo = resultado_ia.get("modo")
                if modo == "ia_auto":
                    st.success(f"Informe redactado automáticamente en vivo (Motor: `{resultado_ia.get('modelo', 'Gemini')}`)")
                    st.markdown((
                        f"<div style='background-color: #12161f; padding: 25px 30px; border-radius: 12px; border-left: 5px solid #2ecca6; border-top: 1px solid #2a2e39; border-right: 1px solid #2a2e39; border-bottom: 1px solid #2a2e39; box-shadow: 0px 4px 15px rgba(0,0,0,0.2);'>"
                        f"<div style='font-size: 1.02rem; line-height: 1.75; color: #e2e8f0;'>{resultado_ia.get('contenido', '')}</div>"
                        f"</div>"
                    ), unsafe_allow_html=True)
                    with st.expander("📋 Ver Prompt y Datos Crudos Auditados", expanded=False):
                        st.code(resultado_ia.get("prompt", ""), language="markdown")
                elif modo == "fallback_prompt":
                    motivo_fallo = resultado_ia.get("motivo", "Sin detalle técnico.")
                    st.warning("Modo Respaldo Activo: No se pudo obtener respuesta automática de Gemini. Aquí tienes el diagnóstico técnico y el Prompt Maestro con todos los datos reales:")
                    st.error(f"🔍 **Diagnóstico de conexión Gemini API:** `{motivo_fallo}`")
                    st.code(resultado_ia.get("contenido", ""), language="markdown")
                else:
                    st.error(resultado_ia.get("contenido", "Error desconocido."))

@st.fragment
def render_noticias_cartera():
    st.header("📰 Titulares Recientes de tu Cartera")
    if st.session_state.get("datos_cargados"):
        render_barra_estado_cartera()
        with st.spinner(""):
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
    else:
        st.info("👈 Primero selecciona tus activos en **Selección de Cartera** y presiona **Sincronizar Datos 🔄**.")



@st.fragment
def render_analisis_tecnico_independiente():
    st.header("📡 Análisis Técnico Independiente (Búsqueda Individual)")
    with st.expander("🔎 Screener Checklist & Ranking de Liquidez BYMA (Top 80 · Promedio 20 Ruedas)", expanded=False):
        tab_chk_sc, tab_liq_all = st.tabs([
            "🎯 Escanear Checklist (Top 80 Líquidos)",
            "💧 Todos los CEDEARs Operados (Ranking de Liquidez)"
        ])

        with tab_chk_sc:
            st.caption("Selecciona dinámicamente el Top 80 de CEDEARs con mayor volumen promedio en las últimas 20 ruedas hábiles en BYMA (funciona 24/7, incluso fines de semana) más volumen de hoy en vivo, y evalúa los 6 criterios del Checklist.")
            c_sc1, c_sc2, c_sc3 = st.columns([1.4, 1.4, 1.0])
            with c_sc1:
                min_ok_sel = st.slider("Mínimo de criterios en verde:", min_value=1, max_value=6, value=5, key="slider_min_chk_cedears")
            with c_sc2:
                min_liq_sel = st.number_input("Liquidez mín. 20 ruedas (M ARS):", min_value=0.0, max_value=5000.0, value=30.0, step=10.0, key="input_min_liq_cedears")
            with c_sc3:
                st.write("")
                btn_scan = st.button("Escanear Top 80 🚀", type="primary", width="stretch", key="btn_scan_checklist_cedears")

            if btn_scan:
                with st.spinner("Calculando liquidez de 20 ruedas en BYMA y escaneando el Top 80 en Yahoo Finance..."):
                    aprobados_sc, todos_sc, rueda_abierta_sc = escanear_checklist_cedears(
                        top_n=80,
                        min_coincidencias=min_ok_sel,
                        min_liquidez_ars_m=min_liq_sel
                    )
                    st.session_state["screener_chk_aprobados"] = aprobados_sc
                    st.session_state["screener_chk_todos"] = todos_sc
                    st.session_state["screener_chk_min"] = min_ok_sel
                    st.session_state["screener_chk_min_liq"] = min_liq_sel
                    st.session_state["screener_chk_rueda"] = rueda_abierta_sc

            if "screener_chk_todos" in st.session_state:
                aprobados_sc = st.session_state.get("screener_chk_aprobados", [])
                todos_sc = st.session_state.get("screener_chk_todos", [])
                min_used = st.session_state.get("screener_chk_min", 5)
                min_liq_used = st.session_state.get("screener_chk_min_liq", 30.0)
                rueda_abierta_sc = st.session_state.get("screener_chk_rueda", False)
                estado_mkt = "🟢 Rueda BYMA abierta (muestra Prom. 20d + Volumen Hoy)" if rueda_abierta_sc else "🕒 Mercado local cerrado / sin rueda hoy (filtrado por Promedio de 20 Ruedas en ARS)"
                st.caption(estado_mkt)

                cols_sc = ["Ticker", "Precio (USD)", "Prom. 20d (M ARS)", "Hoy BYMA (M ARS)", "Cumple", "Tendencia Semanal", "Puntaje Entrada", "Faltante(s)"]
                if aprobados_sc:
                    st.success(f"{len(aprobados_sc)} de {len(todos_sc)} CEDEARs del Top 80 cumplen ≥ {min_used} / 6 en verde y ≥ ${min_liq_used:,.0f}M ARS de liquidez.")
                    st.dataframe(pd.DataFrame(aprobados_sc)[cols_sc], hide_index=True, use_container_width=True)
                else:
                    st.warning(f"Ninguno de los {len(todos_sc)} CEDEARs del Top 80 alcanzó ≥ {min_used} / 6 en verde con ≥ ${min_liq_used:,.0f}M ARS de liquidez.")
                if todos_sc:
                    with st.expander(f"Ver ranking técnico completo del Top {len(todos_sc)} evaluado", expanded=False):
                        st.dataframe(pd.DataFrame(todos_sc)[cols_sc], hide_index=True, use_container_width=True)

        with tab_liq_all:
            st.caption("Consultá todos los CEDEARs con operatoria registrada antes de correr el análisis técnico, ordenados de mayor a menor por su liquidez promedio de las últimas 20 ruedas en millones de ARS.")
            if st.button("Actualizar Ranking de Liquidez 💧", width="stretch", key="btn_ver_todos_operados_byma"):
                with st.spinner("Consultando panel completo de BYMA y volumen promedio de 20 ruedas..."):
                    ranking_all, rueda_all = obtener_ranking_liquidez_cedears()
                    st.session_state["ranking_liquidez_all"] = ranking_all
                    st.session_state["ranking_liquidez_rueda"] = rueda_all

            if "ranking_liquidez_all" in st.session_state:
                ranking_all = st.session_state.get("ranking_liquidez_all", [])
                rueda_all = st.session_state.get("ranking_liquidez_rueda", False)
                if ranking_all:
                    msg_r = "🟢 Rueda BYMA en vivo" if rueda_all else "🕒 Fuera de rueda (ordenado por Promedio 20 Ruedas)"
                    st.info(f"{msg_r} · **{len(ranking_all)} CEDEARs operados** detectados. Los primeros 80 conforman el **Top 80** del Screener.")
                    cols_liq = ["#", "Ticker", "Empresa", "Prom. 20 Ruedas (M ARS)", "Hoy BYMA (M ARS)", "Precio CEDEAR (ARS)"]
                    df_liq_all = pd.DataFrame(ranking_all)
                    cols_liq_ok = [c for c in cols_liq if c in df_liq_all.columns]
                    st.dataframe(df_liq_all[cols_liq_ok], hide_index=True, use_container_width=True)
                else:
                    st.warning("No se pudieron recuperar datos de liquidez en este momento.")

    st.caption("Ingresá un ticker manualmente (ej.: AAPL, NVDA, MSFT, GGAL, YPFD). Se normaliza automáticamente con el catálogo BYMA y usa una descarga liviana de precios (OHLCV).")

    try:
        univ_t, _ = obtener_universo_byma()
        locales_set_t = {u["ticker"] for u in univ_t if u["tipo"] == "Local ARS"}
    except Exception:
        locales_set_t = set()

    col_inp, col_btn = st.columns([3.0, 1.0])
    with col_inp:
        raw_tk = st.text_input(
            "Ticker a analizar:",
            placeholder="Ej: AAPL, VIST, GGAL.BA",
            label_visibility="collapsed",
            key="input_ticker_tecnico_indep"
        )
    with col_btn:
        btn_analizar = st.button("Analizar 🔍", type="primary", width="stretch", key="btn_analizar_tec_indep")

    if btn_analizar and raw_tk:
        tk_norm = normalizar_ticker_byma(raw_tk.strip(), locales_set_t)
        if tk_norm:
            st.session_state["ultimo_ticker_tecnico"] = tk_norm

    tk_activo = st.session_state.get("ultimo_ticker_tecnico")
    if not tk_activo:
        st.info("Escribí un ticker arriba y presioná **Analizar 🔍** para ver el Checklist de Entrada (4 Pilares), niveles clave y el gráfico interactivo.")
        return

    with st.spinner(f"Analizando {tk_activo}..."):
        meta_g = analizar_ticker_tecnico_individual(tk_activo)

    if not meta_g:
        st.error(f"No se pudo obtener historial de precios suficiente para **{tk_activo}**. Verificá que el ticker exista en Yahoo Finance o BYMA.")
        return

    p_act = meta_g.get("precio_actual")
    sop_u = meta_g.get("soporte_usd")
    res_u = meta_g.get("resistencia_usd")
    stp_u = meta_g.get("stop_atr_usd")
    rr_v = meta_g.get("rr_ratio")
    brk_t = meta_g.get("entry_breakdown", "")
    e_sc_g = meta_g.get("entry_score", 50)
    tend_w = meta_g.get("tend_semanal", "-")
    pat_t = meta_g.get("patron_chartista", "-")
    fib_t = meta_g.get("fib_estado_str", "-")

    def _fmt_ema_linea(etiqueta, dist_v, precio_v):
        if dist_v is None:
            return None
        pos = "por encima" if dist_v >= 0 else "por debajo"
        p_txt = f" (${precio_v:,.2f})" if precio_v is not None else ""
        return f"El precio está {abs(dist_v):.1f}% {pos} de la {etiqueta}{p_txt}"

    ema_lineas = [
        _fmt_ema_linea("EMA 9d", meta_g.get("dist_ema9"), meta_g.get("ema9_usd")),
        _fmt_ema_linea("EMA 21d", meta_g.get("dist_ema21"), meta_g.get("ema21_usd")),
        _fmt_ema_linea("EMA 50d", meta_g.get("dist_sma50"), meta_g.get("sma50_usd")),
        _fmt_ema_linea("EMA 200d", meta_g.get("dist_sma"), meta_g.get("ema200_usd")),
    ]
    ema_lineas = [x for x in ema_lineas if x]
    ema_html_val = "<br>".join(ema_lineas) if ema_lineas else "-"

    d_ath = meta_g.get("dist_ath")
    ath_u = meta_g.get("ath_usd")
    if d_ath is not None:
        ath_val = f"{d_ath:+.1f}% (${ath_u:,.2f})" if ath_u else f"{d_ath:+.1f}%"
    else:
        ath_val = "-"

    piso_techo_val = f"${sop_u:,.2f} / ${res_u:,.2f}" if (sop_u and res_u) else "-"
    if rr_v is not None and stp_u is not None:
        rr_val_str = f"1:{rr_v:.2f} (Stop ATR: ${stp_u:,.2f})"
    elif stp_u is not None:
        rr_val_str = f"Stop ATR: ${stp_u:,.2f}"
    else:
        rr_val_str = "-"

    puntaje_val_str = f"{e_sc_g} / 100 — {brk_t}" if brk_t else f"{e_sc_g} / 100"

    fibo_ventanas = meta_g.get("fibo_ventanas") or {}
    fibo_sel = st.radio(
        "Ventana de Fibonacci:",
        options=["18 meses", "3 años", "5 años"],
        horizontal=True,
        key="radio_fibo_ventana_indep"
    )
    fibo_obj = fibo_ventanas.get(fibo_sel)
    fib_t_dyn = fibo_obj["estado"] if fibo_obj else fib_t

    wma_d = meta_g.get("wma200_d_usd")
    wma_w = meta_g.get("wma200_w_usd")
    dist_wma_d = meta_g.get("dist_wma200_d")
    wma_parts = []
    if wma_d is not None and dist_wma_d is not None:
        pos_w = "por encima" if dist_wma_d >= 0 else "por debajo"
        wma_parts.append(f"Diaria: ${wma_d:,.2f} (precio {abs(dist_wma_d):.1f}% {pos_w})")
    if wma_w is not None:
        wma_parts.append(f"Semanal: ${wma_w:,.2f}")
    wma_html_val = "<br>".join(wma_parts) if wma_parts else "-"

    dd_5y = meta_g.get("dd_5y")
    dd_hist = meta_g.get("dd_hist")
    dd_parts = []
    if dd_5y is not None:
        dd_parts.append(f"5 años: {dd_5y:.1f}% ({meta_g.get('dd_5y_peak', '')} → {meta_g.get('dd_5y_trough', '')})")
    if dd_hist is not None:
        dd_parts.append(f"Histórico: {dd_hist:.1f}% ({meta_g.get('dd_hist_peak', '')} → {meta_g.get('dd_hist_trough', '')})")
    dd_html_val = "<br>".join(dd_parts) if dd_parts else "-"

    sec_nom = meta_g.get("sector_nombre")
    sec_etf = meta_g.get("sector_etf")
    sec_rs = meta_g.get("rs_sector_6m")
    sec_tend = meta_g.get("sector_tendencia")
    if sec_etf:
        rs_txt = f" · Rel. 6M vs {sec_etf}: {sec_rs:+.1f}%" if sec_rs is not None else ""
        t_txt = f" · Tendencia {sec_etf}: {sec_tend}" if sec_tend else ""
        sec_val_str = f"{sec_nom} ({sec_etf}){t_txt}{rs_txt}"
    else:
        sec_val_str = "-"

    datos_tec_rows = [
        ("Precio Actual", f"${p_act:,.2f}" if p_act is not None else "-"),
        ("Tendencia Semanal", tend_w),
        ("Distancia a EMAs", ema_html_val),
        ("WMA 200 (Ref. Ponderada)", wma_html_val),
        ("Dist. Máx. Histórico (ATH)", ath_val),
        ("Max Drawdown (Ciclos)", dd_html_val),
        ("Patrón / Nivel Clave", pat_t),
        (f"Fibonacci ({fibo_sel})", fib_t_dyn),
        ("Piso / Techo (USD)", piso_techo_val),
        ("Ratio Riesgo / Beneficio", rr_val_str),
        ("Contexto Sectorial (ETF)", sec_val_str),
        ("Puntaje de Entrada", puntaje_val_str),
    ]
    st.markdown(f"**📊 Datos técnicos ({tk_activo})**")
    filas_html = "".join(
        f"<tr><td style='padding:8px 12px; font-weight:600; color:#cbd5e1; width:28%; border-bottom:1px solid #2a2e39; vertical-align:top;'>{k}</td>"
        f"<td style='padding:8px 12px; color:#e2e8f0; border-bottom:1px solid #2a2e39; white-space:normal; word-wrap:break-word; line-height:1.5;'>{v}</td></tr>"
        for k, v in datos_tec_rows
    )
    st.markdown(
        f"<table style='width:100%; border-collapse:collapse; background-color:#12161f; border:1px solid #2a2e39; border-radius:8px; overflow:hidden; margin-bottom:16px; font-size:0.88rem;'>"
        f"<thead><tr style='background-color:#171b26;'><th style='text-align:left; padding:9px 12px; color:#8ba1b6; border-bottom:1px solid #2a2e39;'>Indicador</th>"
        f"<th style='text-align:left; padding:9px 12px; color:#8ba1b6; border-bottom:1px solid #2a2e39;'>Valor</th></tr></thead>"
        f"<tbody>{filas_html}</tbody></table>",
        unsafe_allow_html=True
    )

    chk_rows = meta_g.get("checklist_entrada", [])
    chk_ok = meta_g.get("checklist_ok", 0)
    if chk_rows:
        st.markdown(f"**🎯 Checklist de Entrada ({tk_activo}) — {chk_ok} / {len(chk_rows)} señales coinciden**")
        st.dataframe(pd.DataFrame(chk_rows), hide_index=True, use_container_width=True)

    recs = meta_g.get("chart_records", [])
    if recs:
        df_g = pd.DataFrame(recs)
        df_g["Fecha"] = pd.to_datetime(df_g["Fecha"])
        cols_serie = [c for c in ["Precio", "EMA9", "EMA21", "EMA50", "EMA200"] if c in df_g.columns]
        df_lines = df_g.melt(id_vars=["Fecha"], value_vars=cols_serie, var_name="Serie", value_name="Valor").dropna()
        escala_colores = alt.Scale(
            domain=["Precio", "EMA9", "EMA21", "EMA50", "EMA200"],
            range=["#ffffff", "#2ecca6", "#ffd54f", "#ff6b6b", "#c084fc"]
        )
        escala_grosores = alt.Scale(
            domain=["Precio", "EMA9", "EMA21", "EMA50", "EMA200"],
            range=[3.2, 1.7, 1.7, 1.7, 1.8]
        )
        base_price = alt.Chart(df_lines).mark_line().encode(
            x=alt.X("Fecha:T", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("Valor:Q", title="Precio", scale=alt.Scale(zero=False)),
            color=alt.Color("Serie:N", scale=escala_colores, legend=alt.Legend(orient="top", title=None)),
            size=alt.Size("Serie:N", scale=escala_grosores, legend=None),
            tooltip=[alt.Tooltip("Fecha:T", format="%Y-%m-%d"), "Serie:N", alt.Tooltip("Valor:Q", format="$.2f")]
        )
        capas = [base_price]
        niveles_h = []
        if meta_g.get("resistencia_usd"):
            niveles_h.append({"Nivel": f"Techo: {meta_g.get('tipo_techo_str', '')}", "PrecioNivel": meta_g["resistencia_usd"], "Color": "#4d8bf0"})
        if meta_g.get("soporte_usd"):
            niveles_h.append({"Nivel": f"Piso: {meta_g.get('tipo_piso_str', '')}", "PrecioNivel": meta_g["soporte_usd"], "Color": "#2ecca6"})
        if meta_g.get("stop_atr_usd"):
            niveles_h.append({"Nivel": f"Stop ATR (${meta_g['stop_atr_usd']:,.2f})", "PrecioNivel": meta_g["stop_atr_usd"], "Color": "#ff6b6b"})
        if meta_g.get("fib_382_usd"):
            niveles_h.append({"Nivel": f"Fibo 38.2% (${meta_g['fib_382_usd']:,.2f})", "PrecioNivel": meta_g["fib_382_usd"], "Color": "#c084fc"})
        if meta_g.get("fib_618_usd"):
            niveles_h.append({"Nivel": f"Fibo 61.8% (${meta_g['fib_618_usd']:,.2f})", "PrecioNivel": meta_g["fib_618_usd"], "Color": "#f472b6"})
        if meta_g.get("dist_ath") is not None and meta_g["dist_ath"] >= -3.0 and meta_g.get("fib_ext_1272_usd"):
            niveles_h.append({"Nivel": f"Fibo Ext. 127.2% (${meta_g['fib_ext_1272_usd']:,.2f})", "PrecioNivel": meta_g["fib_ext_1272_usd"], "Color": "#34d399"})
        if niveles_h:
            reglas = alt.Chart(pd.DataFrame(niveles_h)).mark_rule(strokeDash=[5, 4], strokeWidth=1.5).encode(
                y="PrecioNivel:Q",
                color=alt.Color("Color:N", scale=None),
                tooltip=["Nivel:N"]
            )
            capas.append(reglas)
        chart_precio = alt.layer(*capas).properties(height=300)

        df_rsi = df_g[["Fecha", "RSI"]].dropna()
        rsi_line = alt.Chart(df_rsi).mark_line(color="#a78bfa", strokeWidth=1.8).encode(
            x=alt.X("Fecha:T", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("RSI:Q", title="RSI (14d)", scale=alt.Scale(domain=[0, 100])),
            tooltip=[alt.Tooltip("Fecha:T", format="%Y-%m-%d"), alt.Tooltip("RSI:Q", format=".1f")]
        )
        bandas_rsi = alt.Chart(pd.DataFrame({"y": [30, 70]})).mark_rule(strokeDash=[3, 3], color="#64748b").encode(y="y:Q")
        chart_rsi = alt.layer(rsi_line, bandas_rsi).properties(height=120)
        st.altair_chart(alt.vconcat(chart_precio, chart_rsi).configure_view(strokeOpacity=0), width="stretch")


# ==============================================================================
# ENRUTAMIENTO PRINCIPAL
# ==============================================================================
if menu_seccion == "Selección de Cartera":
    render_inicio_seleccion()
elif menu_seccion == "Análisis Técnico":
    render_analisis_tecnico_independiente()
elif menu_seccion == "Macro y Renta Fija":
    render_nivel1_macro()
elif menu_seccion == "Valuaciones y Sectores":
    render_valuaciones_y_sectores()
elif menu_seccion == "Screener Merval":
    render_nivel4_merval()
elif menu_seccion == "Informe Estratégico IA":
    render_nivel5_ia()
elif menu_seccion == "Noticias de Cartera":
    render_noticias_cartera()
else:
    if st.session_state.get("datos_cargados"):
        render_barra_estado_cartera()
        dft = st.session_state.df_total

        if menu_seccion == "Datos y Valuación":
            st.header("Valuación Futura y Perfil de Mercado")
            filas_mostrar = ["Empresa", "Precio", "Fair Value (Target)", "Upside (%)", "Beta", "Volumen Promedio", "Forward P/E", "PEG Ratio", "EV/EBITDA", "Consenso (1-5)", "CEDEAR Precio (ARS)", "CEDEAR Ratio", "CCL Implícito ($)", "Prima CCL (%)", "Liquidez BYMA (M ARS)"]
            filas_reales = [f for f in filas_mostrar if f in dft.index]
            df_val = dft.loc[filas_reales]
            h1 = '<div class="table-container freeze-table-container freeze-1col"><table class="custom-table"><tr class="row-sticky-1"><th class="sticky-col-1">Indicador</th>'
            for col in df_val.columns:
                logo_html = f'<img src="{st.session_state.analisis[col]["logo_url"]}" class="company-logo" onerror="this.style.display=\'none\'">' if col in st.session_state.analisis and st.session_state.analisis[col].get("logo_url") else ''
                h1 += f'<th>{logo_html}{col}</th>'
            h1 += '</tr>'
            for idx in df_val.index:
                t_text = TOOLTIPS.get(idx, "")
                sty = "cursor: help; border-bottom: 1px dotted #888;" if t_text else ""
                row_cls = ' class="row-sticky-2"' if idx == "Empresa" else ''
                h1 += f'<tr{row_cls}><td class="col-header sticky-col-1" title="{t_text}"><span style="{sty}">{idx}</span></td>'
                for col in df_val.columns:
                    val = df_val.loc[idx, col]; cls = ""
                    if pd.isna(val) or val is None: v_sh = "-"
                    elif idx == "Beta":
                        v_b = float(val)
                        v_sh = f"<span style='color:#2ecca6;'>⇠</span> {v_b:.2f}" if v_b <= 1 else f"<span style='color:#ffd54f;'>⇡</span> {v_b:.2f}" if v_b <= 1.5 else f"<span style='color:#ff6b6b;'>⇢</span> {v_b:.2f}"
                    elif idx == "Upside (%)":
                        v_sh = f"{float(val)*100:.2f}%"
                        if float(val) > 0: cls = "highlight-green"
                    elif idx in ["Precio", "Fair Value (Target)", "CEDEAR Precio (ARS)", "CCL Implícito ($)"]: v_sh = f"${float(val):,.2f}"
                    elif idx == "CEDEAR Ratio": v_sh = f"{int(float(val))}:1"
                    elif idx == "Prima CCL (%)":
                        v_pr = float(val)
                        v_sh = f"{v_pr:+.2f}%"
                        if v_pr <= -0.5: cls = "highlight-green"
                        elif v_pr >= 2.5: cls = "highlight-red"
                    elif idx == "Liquidez BYMA (M ARS)":
                        v_liq = float(val)
                        v_sh = f"${v_liq:,.1f}M"
                        if v_liq < 30.0: cls = "highlight-red"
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
            h2 = '<div class="table-container freeze-table-container freeze-2col"><table class="custom-table"><tr class="row-sticky-1"><th class="sticky-col-1">Indicador</th>'
            for col in df_comp.columns:
                if col == "REFERENCIA": h2 += f'<th class="sticky-col-2">{col}</th>'
                else:
                    logo_html = f'<img src="{st.session_state.analisis[col]["logo_url"]}" class="company-logo" onerror="this.style.display=\'none\'">' if col in st.session_state.analisis and st.session_state.analisis[col].get("logo_url") else ''
                    h2 += f'<th>{logo_html}{col}</th>'
            h2 += '</tr>'
            for idx in df_comp.index:
                t_text = TOOLTIPS.get(idx, "")
                sty = "cursor: help; border-bottom: 1px dotted #888;" if t_text else ""
                row_cls = ' class="row-sticky-2"' if idx == "Empresa" else ''
                h2 += f'<tr{row_cls}><td class="col-header sticky-col-1" title="{t_text}"><span style="{sty}">{idx}</span></td>'
                for col in df_comp.columns:
                    val = df_comp.loc[idx, col]; cls = ""
                    if col == "REFERENCIA": h2 += f'<td class="col-ref sticky-col-2">{val}</td>'; continue
                    elif pd.isna(val) or val is None: v_sh = "-"
                    elif idx == "Empresa": v_sh = f"<b>{val}</b>"
                    else:
                        try:
                            v_n = float(val)
                            if "%" in idx: v_sh = f"{v_n*100:.2f}%"
                            elif idx in ["Cash Conversion", "Interest Coverage", "Net Debt / EBITDA", "Current Ratio", "Quick Ratio", "Debt/Equity"]: v_sh = f"{v_n:.2f}x"
                            elif idx == "PER": v_sh = f"{v_n:.2f}"
                            else: v_sh = f"{v_n:.2f}"
                        except: v_sh = str(val)
                    h2 += f'<td class="{cls}">{v_sh}</td>'
                h2 += '</tr>'
            st.markdown(h2 + '</table></div>', unsafe_allow_html=True)

        elif menu_seccion == "Evolución Financiera":
            st.header("Evolución Financiera Histórica")
            df_r, df_e = st.session_state.df_rev, st.session_state.df_eps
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
                ).properties(height=250).configure_view(strokeOpacity=0), width="stretch")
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
                ).properties(height=250).configure_view(strokeOpacity=0), width="stretch")

        elif menu_seccion == "Análisis Técnico":
            st.header("📡 Radar Técnico de Mediano y Largo Plazo (Subyacente USD & CEDEAR ARS)")
            st.caption("Integra tendencia semanal (SMA 30W Weinstein), medias dinámicas (EMA 21, SMA 50/200), DMI/ADX, RSI, MACD, volumen relativo, patrones de Doble/Triple Piso-Techo y máximos históricos (ATH).")
            df_tec = pd.DataFrame(st.session_state.df_tec).set_index("Ticker").T
            if not df_tec.empty:
                h6 = '<div class="table-container freeze-table-container freeze-1col"><table class="custom-table"><tr class="row-sticky-1"><th class="sticky-col-1">Indicador Técnico</th>'
                for col in df_tec.columns:
                    logo_html = f'<img src="{st.session_state.analisis[col]["logo_url"]}" class="company-logo" onerror="this.style.display=\'none\'">' if col in st.session_state.analisis and st.session_state.analisis[col].get("logo_url") else ''
                    h6 += f'<th>{logo_html}{col}</th>'
                h6 += '</tr>'
                for idx in df_tec.index:
                    t_text = TOOLTIPS.get(idx, "")
                    sty = "cursor: help; border-bottom: 1px dotted #888;" if t_text else ""
                    row_cls = ' class="row-sticky-2"' if idx == "Empresa" else ''
                    h6 += f'<tr{row_cls}><td class="col-header sticky-col-1" title="{t_text}"><span style="{sty}">{idx}</span></td>'
                    for col in df_tec.columns:
                        val = df_tec.loc[idx, col]; cls = ""
                        if pd.isna(val) or val is None or val == "-":
                            v_sh = "-"
                        elif idx == "Empresa":
                            v_sh = f"<b>{val}</b>"
                        elif idx == "Tendencia Semanal":
                            v_sh = str(val)
                            if "Alcista" in v_sh: cls = "highlight-green"
                            elif "Bajista" in v_sh: cls = "highlight-red"
                        elif idx == "Posición Corto/Mediano Plazo":
                            v_sh = str(val)
                            if "Retroceso sano" in v_sh: cls = "highlight-green"
                            elif "Extendido" in v_sh: cls = "highlight-red"
                        elif idx == "Posición Largo Plazo (SMA 200d)":
                            v_sh = str(val)
                            if "Zona óptima" in v_sh or "Alcista" in v_sh: cls = "highlight-green"
                            elif "Debajo" in v_sh: cls = "highlight-red"
                        elif idx == "Momentum (RSI + MACD)":
                            v_sh = str(val)
                            if "Sobreventa" in v_sh or ("oportunidad" in v_sh and "Alcista" in v_sh): cls = "highlight-green"
                            elif "Sobrecompra" in v_sh: cls = "highlight-red"
                        elif idx == "Fuerza Tendencia (DMI / ADX)":
                            v_sh = str(val)
                            if "alcista con fuerza" in v_sh: cls = "highlight-green"
                            elif "bajista con fuerza" in v_sh: cls = "highlight-red"
                        elif idx == "Volumen Hoy vs. Promedio":
                            v_sh = str(val)
                            if "Alto" in v_sh or "sin presión vendedora" in v_sh: cls = "highlight-green"
                        elif idx in ("Estructura (18 meses)", "Corrección Fibonacci (18m)"):
                            v_sh = str(val)
                            if "Piso" in v_sh or "Zona Dorada" in v_sh or "Retroceso 50.0%" in v_sh or "Retroceso 38.2%" in v_sh or "Ext." in v_sh or "Sobre 38.2%" in v_sh:
                                cls = "highlight-green"
                            elif "Techo" in v_sh or "Debajo de 61.8%" in v_sh:
                                cls = "highlight-red"
                        elif idx == "Relación Beneficio / Riesgo":
                            v_sh = str(val)
                            if "Favorable" in v_sh: cls = "highlight-green"
                            elif "Ajustado" in v_sh: cls = "highlight-red"
                        elif idx == "Puntaje de Entrada (0-100)":
                            v_sh = str(val)
                            if "Muy bueno" in v_sh or "Bueno" in v_sh: cls = "highlight-green"
                            elif "Desfavorable" in v_sh: cls = "highlight-red"
                        elif idx == "Conclusión / Qué Hacer":
                            v_sh = str(val)
                            if "🟢" in v_sh: cls = "highlight-green"
                            elif "🔴" in v_sh or "🟠" in v_sh: cls = "highlight-red"
                        else:
                            v_sh = str(val)
                        h6 += f'<td class="{cls}">{v_sh}</td>'
                    h6 += '</tr>'
                st.markdown(h6 + '</table></div>', unsafe_allow_html=True)

            # Selector de Inspección Gráfica Individual (toma automáticamente los activos sincronizados en la sesión)
            st.write("")
            st.subheader("📈 Inspección Gráfica Individual (Precio USD, EMA 9/21, SMA 50/200, Pisos/Techos & RSI)")
            tickers_disp = [t for t in st.session_state.get("tickers", []) if t in st.session_state.analisis]
            if tickers_disp:
                col_sel_g, col_kpi_g = st.columns([1.3, 2.7])
                with col_sel_g:
                    tk_graf = st.selectbox(
                        "Seleccionar activo de tu cartera sincronizada:",
                        options=tickers_disp,
                        format_func=lambda x: f"{x} — {st.session_state.analisis[x].get('nombre', x)}",
                        key="select_grafico_tecnico"
                    )
                meta_g = st.session_state.analisis.get(tk_graf, {})
                with col_kpi_g:
                    sop_u = meta_g.get("soporte_usd")
                    res_u = meta_g.get("resistencia_usd")
                    stp_u = meta_g.get("stop_atr_usd")
                    brk_t = meta_g.get("entry_breakdown", "")
                    e_sc_g = meta_g.get("entry_score", 50)
                    brk_line = f"<span style='color:#8ba1b6; font-size:0.80rem;'>Desglose Puntaje ({e_sc_g}/100): {brk_t}</span>" if brk_t else ""
                    st.markdown((
                        f"<div style='background-color:#12161f; border:1px solid #2a2e39; border-radius:8px; padding:10px 14px; font-size:0.84rem; color:#cbd5e1; margin-top:16px;'>"
                        f"Piso: <span style='color:#2ecca6; font-weight:bold;'>${sop_u:,.2f}</span> · "
                        f"Techo: <span style='color:#4d8bf0; font-weight:bold;'>${res_u:,.2f}</span> · "
                        f"Stop ATR: <span style='color:#ff6b6b; font-weight:bold;'>${stp_u:,.2f}</span><br>"
                        f"{brk_line}"
                        f"</div>"
                    ) if (sop_u and res_u and stp_u) else f"<div style='padding-top:26px; color:#cbd5e1;'>{brk_line}</div>", unsafe_allow_html=True)

                chk_rows = meta_g.get("checklist_entrada", [])
                chk_ok = meta_g.get("checklist_ok", 0)
                if chk_rows:
                    st.markdown(f"**🎯 Checklist de Entrada ({tk_graf}) — {chk_ok} / {len(chk_rows)} señales coinciden**")
                    st.dataframe(pd.DataFrame(chk_rows), hide_index=True, use_container_width=True)

                recs = meta_g.get("chart_records", [])
                if recs:
                    df_g = pd.DataFrame(recs)
                    df_g["Fecha"] = pd.to_datetime(df_g["Fecha"])

                    # Panel superior: Precio (línea más gruesa) + EMA9 (verde) + EMA21 (amarillo) + SMA50 (rojo) + SMA200 (lila)
                    cols_serie = [c for c in ["Precio", "EMA9", "EMA21", "SMA50", "SMA200"] if c in df_g.columns]
                    df_lines = df_g.melt(id_vars=["Fecha"], value_vars=cols_serie, var_name="Serie", value_name="Valor").dropna()
                    escala_colores = alt.Scale(
                        domain=["Precio", "EMA9", "EMA21", "SMA50", "SMA200"],
                        range=["#ffffff", "#2ecca6", "#ffd54f", "#ff6b6b", "#c084fc"]
                    )
                    escala_grosores = alt.Scale(
                        domain=["Precio", "EMA9", "EMA21", "SMA50", "SMA200"],
                        range=[3.2, 1.7, 1.7, 1.7, 1.8]
                    )
                    base_price = alt.Chart(df_lines).mark_line().encode(
                        x=alt.X("Fecha:T", title=None, axis=alt.Axis(format="%b %y")),
                        y=alt.Y("Valor:Q", title="Precio Subyacente (USD)", scale=alt.Scale(zero=False)),
                        color=alt.Color("Serie:N", scale=escala_colores, legend=alt.Legend(orient="top", title=None)),
                        size=alt.Size("Serie:N", scale=escala_grosores, legend=None),
                        tooltip=[alt.Tooltip("Fecha:T", format="%Y-%m-%d"), "Serie:N", alt.Tooltip("Valor:Q", format="$.2f")]
                    )

                    capas = [base_price]
                    niveles_h = []
                    if meta_g.get("resistencia_usd"):
                        niveles_h.append({"Nivel": f"Techo: {meta_g.get('tipo_techo_str', '')}", "PrecioNivel": meta_g["resistencia_usd"], "Color": "#4d8bf0"})
                    if meta_g.get("soporte_usd"):
                        niveles_h.append({"Nivel": f"Piso: {meta_g.get('tipo_piso_str', '')}", "PrecioNivel": meta_g["soporte_usd"], "Color": "#2ecca6"})
                    if meta_g.get("stop_atr_usd"):
                        niveles_h.append({"Nivel": f"Stop ATR (${meta_g['stop_atr_usd']:,.2f})", "PrecioNivel": meta_g["stop_atr_usd"], "Color": "#ff6b6b"})
                    if meta_g.get("fib_382_usd"):
                        niveles_h.append({"Nivel": f"Fibo 38.2% (${meta_g['fib_382_usd']:,.2f})", "PrecioNivel": meta_g["fib_382_usd"], "Color": "#c084fc"})
                    if meta_g.get("fib_618_usd"):
                        niveles_h.append({"Nivel": f"Fibo 61.8% (${meta_g['fib_618_usd']:,.2f})", "PrecioNivel": meta_g["fib_618_usd"], "Color": "#f472b6"})
                    if meta_g.get("dist_ath") is not None and meta_g["dist_ath"] >= -3.0 and meta_g.get("fib_ext_1272_usd"):
                        niveles_h.append({"Nivel": f"Fibo Ext. 127.2% (${meta_g['fib_ext_1272_usd']:,.2f})", "PrecioNivel": meta_g["fib_ext_1272_usd"], "Color": "#34d399"})

                    if niveles_h:
                        df_niv = pd.DataFrame(niveles_h)
                        reglas = alt.Chart(df_niv).mark_rule(strokeDash=[5, 4], strokeWidth=1.5).encode(
                            y="PrecioNivel:Q",
                            color=alt.Color("Color:N", scale=None),
                            tooltip=["Nivel:N"]
                        )
                        capas.append(reglas)

                    chart_precio = alt.layer(*capas).properties(height=300)

                    # Panel inferior: RSI (14d) con bandas 30 y 70
                    df_rsi = df_g[["Fecha", "RSI"]].dropna()
                    rsi_line = alt.Chart(df_rsi).mark_line(color="#a78bfa", strokeWidth=1.8).encode(
                        x=alt.X("Fecha:T", title=None, axis=alt.Axis(format="%b %y")),
                        y=alt.Y("RSI:Q", title="RSI (14d)", scale=alt.Scale(domain=[0, 100])),
                        tooltip=[alt.Tooltip("Fecha:T", format="%Y-%m-%d"), alt.Tooltip("RSI:Q", format=".1f")]
                    )
                    bandas_rsi = alt.Chart(pd.DataFrame({"y": [30, 70]})).mark_rule(strokeDash=[3, 3], color="#64748b").encode(y="y:Q")
                    chart_rsi = alt.layer(rsi_line, bandas_rsi).properties(height=120)

                    chart_combinado = alt.vconcat(chart_precio, chart_rsi).configure_view(strokeOpacity=0)
                    st.altair_chart(chart_combinado, width="stretch")
                else:
                    st.info("No hay suficiente historial diario para graficar este activo.")

        elif menu_seccion == "Top 5 Elite":
            es_agresivo = "Agresivo" in modo_estrategia
            st.header(f"🏆 Embudo Fundamental Top 5: {'Crecimiento (Agresivo)' if es_agresivo else 'Fortaleza (Defensivo)'}")
            st.caption("Filtro secuencial de 3 niveles: 1) Calidad, Caja y Solvencia → 2) Tracción y Valoración DCF → 3) Foso Económico (IA) y Contexto.")

            top5 = st.session_state.get("top5_embudo", [])
            descartados = st.session_state.get("descartados_embudo", [])
            ana = st.session_state.analisis

            total_analizados = len(st.session_state.get("tickers", []))
            total_descartados = len(descartados)
            total_aprobados = max(0, total_analizados - total_descartados)
            calidad_prom = round(sum(x["ScoreTotal"] for x in top5) / len(top5), 1) if top5 else 0.0
            entradas_fav = sum(1 for x in top5 if ana.get(x["Ticker"], {}).get("entry_score", 0) >= 65)

            st.markdown((
                f"<div style='background-color:#12161f; border:1px solid #2a2e39; border-radius:10px; padding:12px 16px; margin-bottom:14px; "
                f"display:grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap:10px;'>"
                f"<div><p style='margin:0; color:#8ba1b6; font-size:0.72rem; font-weight:700;'>CARTERA ANALIZADA</p><h4 style='margin:4px 0 0 0; color:#ffffff; font-size:1.05rem;'>{total_analizados} activos</h4></div>"
                f"<div style='border-left:1px solid #2a2e39; padding-left:12px;'><p style='margin:0; color:#8ba1b6; font-size:0.72rem; font-weight:700;'>APROBADOS NIVEL 1</p><h4 style='margin:4px 0 0 0; color:#2ecca6; font-size:1.05rem;'>{total_aprobados} / {total_analizados}</h4></div>"
                f"<div style='border-left:1px solid #2a2e39; padding-left:12px;'><p style='margin:0; color:#8ba1b6; font-size:0.72rem; font-weight:700;'>QUALITY SCORE TOP 5</p><h4 style='margin:4px 0 0 0; color:#ffffff; font-size:1.05rem;'>{calidad_prom} / 100</h4></div>"
                f"<div style='border-left:1px solid #2a2e39; padding-left:12px;'><p style='margin:0; color:#8ba1b6; font-size:0.72rem; font-weight:700;'>TIMING FAVORABLE (≥65)</p><h4 style='margin:4px 0 0 0; color:#ffd54f; font-size:1.05rem;'>{entradas_fav} en Top 5</h4></div>"
                f"</div>"
            ), unsafe_allow_html=True)

            if not top5:
                st.warning("Ninguna empresa de la cartera superó los filtros eliminatorios de calidad, caja y valoración (Nivel 1 y Nivel 2). Revisa el detalle de descartes abajo.")
            else:
                st.write("---")
                for i, item in enumerate(top5):
                    ticker = item["Ticker"]
                    empresa = item["Empresa"]
                    d = item["Datos"]
                    dcf = item["DCF"]
                    ev_roic = get_val(dft, "ROIC (%)", ticker)
                    ev_opm = get_val(dft, "Operating Margin (%)", ticker)
                    ev_nd = get_val(dft, "Net Debt / EBITDA", ticker)
                    ev_rev = get_val(dft, "Revenue CAGR (%)", ticker)
                    ev_parts = []
                    if ev_roic is not None: ev_parts.append(f"ROIC {ev_roic*100:.1f}%")
                    if ev_opm is not None: ev_parts.append(f"Mg.Op {ev_opm*100:.1f}%")
                    if ev_nd is not None: ev_parts.append(f"DeudaNeta/EBITDA {ev_nd:.2f}x")
                    if ev_rev is not None: ev_parts.append(f"RevCAGR {ev_rev*100:+.1f}%")
                    moat_info = evaluar_moat_y_riesgos_ia(
                        ticker,
                        empresa,
                        sector_info=f"(Sector: {item.get('Sector', 'General')})",
                        metricas_resumen=", ".join(ev_parts)
                    )

                    col_box, col_text = st.columns([1.1, 3.9])
                    with col_box:
                        logo_html = f'<img src="{ana[ticker]["logo_url"]}" class="top10-logo" onerror="this.style.display=\'none\'">' if ticker in ana and ana[ticker].get("logo_url") else ''
                        moat_label = moat_info.get("moat", "Moderado")
                        moat_color = "#2ecca6" if "Fuerte" in moat_label else "#ffd54f" if "Moderado" in moat_label else "#ff6b6b"
                        st.markdown((
                            f"<div style='background-color: #12161f; padding: 14px 8px; border-radius: 12px; border: 1px solid #2a2e39; text-align: center;'>"
                            f"<p style='color:#a3a8b8; margin:0 0 6px 0; font-size: 0.75rem;'>Puesto #{i+1}</p>"
                            f"{logo_html}"
                            f"<h2 style='margin: 4px 0; color:#ffffff; font-size: 1.6rem;'>{ticker}</h2>"
                            f"<p style='color:#2ecca6; margin:2px 0; font-size: 1.02rem;'><b>Calidad: {item['ScoreTotal']} / 100</b></p>"
                            f"<p style='color:#8ba1b6; margin:3px 0; font-size: 0.70rem;'>N1: {item['ScoreN1']} · N2: {item['ScoreN2']} · N3: {item['ScoreN3']}</p>"
                            f"<p style='color:{'#2ecca6' if item.get('CoberturaPct', 100) >= 60 else '#ffd54f'}; margin:2px 0; font-size: 0.70rem; font-weight:600;'>{item.get('Sector', 'General')} · Cob: {item.get('CoberturaPct', 100)}%</p>"
                            f"<span style='display:inline-block; margin-top:6px; background-color:{moat_color}20; color:{moat_color}; padding:3px 10px; border-radius:10px; font-size:0.75rem; font-weight:600;'>Moat: {moat_label}</span>"
                            f"</div>"
                        ), unsafe_allow_html=True)

                    with col_text:
                        roic = get_val(dft, "ROIC (%)", ticker)
                        op_m = get_val(dft, "Operating Margin (%)", ticker)
                        cc = get_val(dft, "Cash Conversion", ticker)
                        ic = get_val(dft, "Interest Coverage", ticker)
                        nd_eb = get_val(dft, "Net Debt / EBITDA", ticker)
                        rev_c = get_val(dft, "Revenue CAGR (%)", ticker)
                        eps_c = get_val(dft, "EPS CAGR (%)", ticker)
                        fcf_y = get_val(dft, "FCF Yield (%)", ticker)
                        fwd_pe = get_val(dft, "Forward P/E", ticker)

                        roe_v = get_val(dft, "ROE (%)", ticker)
                        roa_v = get_val(dft, "ROA (%)", ticker)
                        n1_parts = []
                        if item.get("Sector") == "Financiero":
                            if roe_v is not None: n1_parts.append(f"ROE: <strong>{roe_v*100:.1f}%</strong>")
                            if roa_v is not None: n1_parts.append(f"ROA: <strong>{roa_v*100:.2f}%</strong>")
                        else:
                            if roic is not None: n1_parts.append(f"ROIC: <strong>{roic*100:.1f}%</strong> ({d.get('Tendencia ROIC', '-')})")
                            if op_m is not None: n1_parts.append(f"Margen Op.: <strong>{op_m*100:.1f}%</strong>")
                            if cc is not None: n1_parts.append(f"Cash Conv.: <strong>{cc:.2f}x</strong>")
                            if ic is not None: n1_parts.append(f"Int. Cov.: <strong>{ic:.1f}x</strong>")
                            if nd_eb is not None: n1_parts.append(f"Deuda Neta/EBITDA: <strong>{nd_eb:.2f}x</strong>")

                        n2_parts = []
                        if rev_c is not None: n2_parts.append(f"Rev CAGR: <strong>{rev_c*100:+.1f}%</strong>")
                        if eps_c is not None: n2_parts.append(f"EPS CAGR: <strong>{eps_c*100:+.1f}%</strong>")
                        if fcf_y is not None: n2_parts.append(f"FCF Yield: <strong>{fcf_y*100:.2f}%</strong>")
                        if fwd_pe is not None: n2_parts.append(f"Forward P/E: <strong>{fwd_pe:.1f}x</strong>")
                        if dcf:
                            ms = dcf["margen_seguridad"]
                            g_imp = dcf.get("g_implicito")
                            ms_color = "#2ecca6" if ms >= 15 else "#ffd54f" if ms >= 0 else "#ff6b6b"
                            imp_str = f" · Crec. Implícito Mercado: <strong>{g_imp:+.1f}%/año</strong>" if g_imp is not None else ""
                            n2_parts.append(f"DCF Base (Adj. SBC): <strong>${dcf['base']:,.2f}</strong> (<span style='color:{ms_color}; font-weight:bold;'>Margen Seg.: {ms:+.1f}%</span>{imp_str})")

                        r_rsi = ana[ticker].get("rsi_val")
                        d_sma = ana[ticker].get("dist_sma")
                        e_sc = ana[ticker].get("entry_score", 50)
                        e_lbl = ana[ticker].get("entry_label", "Neutral")
                        rs_spy = ana[ticker].get("rs_spy_6m")
                        rs_txt = f" · Rel. SPY 6M: {rs_spy:+.1f}%" if rs_spy is not None else ""
                        dic_t5 = ana[ticker].get("dictamen_tec", e_lbl)
                        tend_w5 = ana[ticker].get("tend_semanal", "")
                        w_txt = f" · {tend_w5}" if tend_w5 and "Sin datos" not in tend_w5 else ""
                        if r_rsi and d_sma is not None:
                            tec_str = f"<strong>{dic_t5}</strong> · Entry Score {e_sc}/100{w_txt} · RSI {r_rsi:.1f} · {d_sma:+.1f}% vs SMA200{rs_txt}"
                        else:
                            tec_str = f"<strong>{dic_t5}</strong> · Entry Score {e_sc}/100"

                        c_ars = get_val(dft, "CEDEAR Precio (ARS)", ticker)
                        c_ccl = get_val(dft, "CCL Implícito ($)", ticker)
                        c_pri = get_val(dft, "Prima CCL (%)", ticker)
                        c_liq = get_val(dft, "Liquidez BYMA (M ARS)", ticker)
                        cedear_html_line = ""
                        if c_ars is not None and c_ccl is not None:
                            pri_color = "#2ecca6" if (c_pri is not None and c_pri <= 0) else "#ff6b6b" if (c_pri is not None and c_pri >= 2.5) else "#ffd54f"
                            liq_badge = f" · Liq. BYMA: <strong>${c_liq:,.1f}M ARS</strong>{' ⚠️ <em>(Baja liquidez local)</em>' if (c_liq is not None and c_liq < 30.0) else ''}" if c_liq is not None else ""
                            cedear_html_line = f"<p style='margin: 0;'><strong>• Operativa CEDEAR (BYMA):</strong> ${c_ars:,.2f} ARS · CCL Implícito: <strong>${c_ccl:,.2f}</strong> (<span style='color:{pri_color}; font-weight:bold;'>Prima: {c_pri:+.2f}%</span>){liq_badge}</p>"

                        html_ficha = (
                            f"<div style='font-size: 0.88rem; line-height: 1.5; color: #cbd5e1; padding: 2px 0;'>"
                            f"<p style='margin: 0 0 6px 0; color:#ffffff; font-weight: 600; font-size: 1.0rem;'>{empresa} — Dictamen Institucional</p>"
                            f"<p style='margin: 0 0 4px 0;'><strong>• Nivel 1 (Calidad y Solvencia):</strong> {' · '.join(n1_parts) if n1_parts else 'Aprobado.'}</p>"
                            f"<p style='margin: 0 0 4px 0;'><strong>• Nivel 2 (Tracción y Valoración):</strong> {' · '.join(n2_parts) if n2_parts else 'Aprobado.'}</p>"
                            f"<p style='margin: 0 0 4px 0;'><strong>• Nivel 3 (Foso y Gestión IA):</strong> {moat_info.get('ventaja', '-')} | <em>Capital:</em> {moat_info.get('capital_allocation', '-')}</p>"
                            f"<p style='margin: 0 0 4px 0;'><strong>• Riesgos Clave:</strong> {moat_info.get('riesgos', '-')}</p>"
                            f"<p style='margin: 0 0 4px 0;'><strong>• Contexto Técnico:</strong> {tec_str}</p>"
                            f"{cedear_html_line}"
                            f"</div>"
                        )
                        st.markdown(html_ficha, unsafe_allow_html=True)

                        if dcf:
                            df_dcf_chart = pd.DataFrame([
                                {"Escenario": "1. Precio Actual", "Valor": dcf["precio"], "Color": "#8ba1b6"},
                                {"Escenario": "2. DCF Pesimista", "Valor": dcf["pesimista"], "Color": "#ff6b6b"},
                                {"Escenario": "3. DCF Base", "Valor": dcf["base"], "Color": "#2ecca6"},
                                {"Escenario": "4. DCF Optimista", "Valor": dcf["optimista"], "Color": "#4d8bf0"}
                            ])
                            chart_dcf = alt.Chart(df_dcf_chart).mark_bar(cornerRadiusEnd=6, height=18).encode(
                                x=alt.X("Valor:Q", title="Valor por Acción (USD)"),
                                y=alt.Y("Escenario:N", title=None, sort=None),
                                color=alt.Color("Color:N", scale=None),
                                tooltip=["Escenario", alt.Tooltip("Valor:Q", format="$.2f")]
                            ).properties(height=115).configure_view(strokeOpacity=0)
                            st.altair_chart(chart_dcf, width="stretch")

                    st.write("---")

            if descartados:
                with st.expander(f"🚫 Empresas Descartadas por el Embudo ({len(descartados)})", expanded=True):
                    df_desc = pd.DataFrame(descartados)
                    st.dataframe(df_desc, hide_index=True, width="stretch")
    else:
        st.info("👈 Primero selecciona tus activos en **Selección de Cartera** y presiona **Sincronizar Datos 🔄**.")
        if st.button("Ir a Selección de Cartera 🏠", type="primary"):
            ir_a_seccion("Selección de Cartera")
            st.rerun()
