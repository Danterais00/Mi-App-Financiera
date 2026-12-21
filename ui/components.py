import streamlit as st
import pandas as pd
from data.security_helpers import escapar_texto_ui, validar_url_segura, validar_tamano_archivo

def inyectar_css():
    st.markdown("""
    <style>
        .stApp { font-family: 'Inter', sans-serif; }
        .table-container { 
            overflow-x: auto; margin-bottom: 2.5rem; border-radius: 12px; 
            box-shadow: 0 4px 15px rgba(0,0,0,0.2); border: 1px solid #2a2e39; background-color: #12161f;
        }
        .custom-table { width: 100%; border-collapse: collapse; text-align: center; font-size: 0.9rem; }
        .custom-table th { 
            background-color: #171b26; color: #a3a8b8; padding: 14px 15px; 
            border-bottom: 1px solid #2a2e39; font-weight: 600; white-space: nowrap;
            font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.5px;
        }
        .custom-table td { padding: 12px 15px; border-bottom: 1px solid #1f2430; color: #e2e8f0; }
        .custom-table tr:last-child td { border-bottom: none; }
        .custom-table tr:hover td { background-color: #1a1f2b; transition: background-color 0.2s ease; }
        .col-header { font-weight: 600; background-color: #12161f !important; border-right: 1px solid #1f2430; color: #ffffff; }
        .col-ref { font-weight: 600; background-color: #161b26 !important; border-right: 1px solid #1f2430; color: #4d8bf0; font-size: 0.85rem; }
        .highlight-green { color: #2ecca6 !important; font-weight: bold; background-color: rgba(46, 204, 166, 0.05) !important;}
        .highlight-red { color: #ff6b6b !important; font-weight: bold; background-color: rgba(255, 107, 107, 0.05) !important;}
        
        .company-logo {
            width: 22px;
            height: 22px;
            border-radius: 50%;
            vertical-align: middle;
            margin-right: 8px;
            object-fit: cover;
            background-color: white;
            padding: 1px;
        }
        .top10-logo {
            width: 45px;
            height: 45px;
            border-radius: 50%;
            margin-bottom: 6px;
            object-fit: cover;
            background-color: white;
            padding: 2px;
            border: 2px solid #2a2e39;
        }
    </style>
    """, unsafe_allow_html=True)

TOOLTIPS = {
    "Precio": "Última cotización de mercado disponible.",
    "Fair Value (Target)": "Precio objetivo promedio proyectado por analistas institucionales a 12 meses.",
    "Upside (%)": "Potencial de suba o baja entre el Precio actual y el Fair Value (Target).",
    "Beta": "Volatilidad relativa respecto al S&P 500 (1.0 = igual al mercado; >1.5 = alta volatilidad).",
    "Volumen Promedio": "Cantidad promedio diaria de acciones negociadas.",
    "PER": "0-20: Rango razonable. Mide cuánto pagas por los beneficios del pasado.",
    "Forward P/E": "Mide cuánto pagas por los beneficios estimados del próximo año.",
    "PEG Ratio": "< 1.5 indica que la empresa está barata respecto a su crecimiento esperado.",
    "EV/EBITDA": "Valor real de adquisición incluyendo deuda. < 12 es atractivo.",
    "Div Yield (%)": "Rendimiento anual en dividendos sobre el precio actual de la acción.",
    "Payout Ratio (%)": "Porcentaje de ganancias destinado a pagar dividendos. > 70% es riesgoso.",
    "Short Interest (%)": "Porcentaje de acciones apostadas a la baja. > 10% indica pesimismo institucional.",
    "Consenso (1-5)": "1.0 = Fuerte Compra | 3.0 = Mantener | 5.0 = Fuerte Venta.",
    "ROIC (%)": "Retorno sobre el Capital Invertido (NOPAT / Capital Invertido). El indicador rey de creación de valor.",
    "ROIC - WACC Spread": "Diferencia entre el retorno sobre el capital invertido y el costo de capital estimado. Positivo = crea valor económico.",
    "FCF Margin (%)": "Flujo de Caja Libre ajustado por SBC dividido por Ventas Totales.",
    "Tendencia ROIC": "Evolución del ROIC entre el inicio y el final de los últimos años fiscales disponibles.",
    "Operating Margin (%)": "Margen Operativo (EBIT / Ingresos). Mide eficiencia operativa real antes de intereses e impuestos.",
    "Margen Neto (%)": "Porcentaje de ventas convertido en ganancia limpia.",
    "Gross Margin (%)": "Margen Bruto. Mide poder de fijación de precios y foso económico (Moat).",
    "ROE (%)": "Rentabilidad sobre el capital de los accionistas.",
    "ROA (%)": "Rentabilidad sobre los activos totales.",
    "Cash Conversion": "Operating Cash Flow / Net Income. Ideal >= 1.0x (confirma que la ganancia contable es caja real).",
    "FCF Yield (%)": "Flujo de Caja Libre ajustado por Stock-Based Compensation sobre capitalización bursátil.",
    "SBC / Ventas (%)": "Compensación en acciones (Stock-Based Compensation) sobre ventas. Alto porcentaje diluye al accionista.",
    "Shareholder Yield (%)": "Retorno total al accionista combinando dividendos pagados y recompras netas de acciones.",
    "Dilución Acciones (%)": "Variación anual de acciones emitidas. Negativo = recompra (bueno); > +3% = dilución.",
    "Interest Coverage": "EBIT / Gasto por Intereses. Ideal > 5.0x para pagar deuda con holgura.",
    "Net Debt / EBITDA": "Años de EBITDA necesarios para pagar la deuda neta. Ideal < 2.0x.",
    "Debt/Equity": "Nivel de apalancamiento/deuda respecto al patrimonio.",
    "Current Ratio": "Liquidez de corto plazo (Activo Corriente / Pasivo Corriente). Ideal > 1.2x.",
    "Quick Ratio": "Prueba ácida de liquidez sin depender de inventarios.",
    "Revenue CAGR (%)": "Tasa de crecimiento anual compuesto de ingresos (período fiscal disponible).",
    "EPS CAGR (%)": "Tasa de crecimiento anual compuesto del beneficio por acción.",
    "FCF CAGR (%)": "Tasa de crecimiento anual compuesto del flujo de caja libre.",
    "CEDEAR Precio (ARS)": "Cotización actual del CEDEAR en pesos argentinos en BYMA.",
    "CEDEAR Ratio": "Cantidad de CEDEARs necesarios para equivaler a 1 acción subyacente en EE.UU.",
    "CCL Implícito ($)": "Tipo de cambio implícito pagado al comprar el CEDEAR en pesos respecto al subyacente en USD.",
    "Prima CCL (%)": "Sobreprecio (+) o descuento (-) del CCL implícito del CEDEAR frente al dólar CCL de referencia.",
    "Liquidez BYMA (M ARS)": "Monto efectivo operado en la rueda local de BYMA (millones de ARS). Menor a $30M indica baja liquidez local.",
    "Tendencia Semanal": "Método Weinstein (SMA 30 semanas): Etapa 2 Alcista es ideal para acumular; Etapa 4 Bajista sugiere evitar.",
    "Posición Corto/Mediano Plazo": "Distancia del precio actual frente a EMA 21d y SMA 50d. Un retroceso moderado (-2% a -5%) en tendencia alcista suele dar buen punto de entrada.",
    "Posición Largo Plazo (SMA 200d)": "Distancia frente al promedio de 200 ruedas. Entre 0% y +10% sobre SMA 200d indica tendencia alcista sana sin sobreextensión.",
    "Distancia Máximo Histórico": "Cuánto cayó o cuán cerca está el activo respecto de su récord histórico (ATH) en USD.",
    "Momentum (RSI + MACD)": "RSI < 35 indica sobreventa (posible rebote); RSI > 70 indica sobrecompra. MACD Alcista confirma giro positivo del impulso.",
    "Fuerza Tendencia (DMI / ADX)": "El ADX mide la intensidad de la tendencia (0-100): >= 25 es tendencia con fuerza; 20-24 moderada/estable; < 20 lateral sin fuerza.",
    "Volumen Hoy vs. Promedio": "Compara el volumen operado hoy contra el promedio de las últimas 20 ruedas (1.00x = normal). Volumen bajo en caídas indica ausencia de venta fuerte.",
    "Estructura (18 meses)": "Detecta patrones horizontales de los últimos 18 meses (Doble/Triple Piso o Techo) y apoyos dinámicos en medias móviles.",
    "Corrección Fibonacci (18m)": "Retrocesos (38.2%, 50%, 61.8%) y extensiones (127.2%, 161.8%) sobre el impulso mayor de los últimos 18 meses.",
    "Piso Clave USD (CEDEAR ARS)": "Soporte técnico más cercano en USD y su equivalente estimado en pesos por CEDEAR al CCL actual.",
    "Próximo Techo USD (CEDEAR ARS)": "Resistencia u objetivo técnico superior en USD y su equivalente estimado en pesos por CEDEAR.",
    "Relación Beneficio / Riesgo": "Cuántos dólares de ganancia potencial hasta el techo hay por cada $1 USD de riesgo hasta el Stop ATR.",
    "Puntaje de Entrada (0-100)": "Nota compuesta de Tendencia (30), Momentum (25), Fuerza ADX (20), Fuerza Relativa vs S&P 500 (15) y Beneficio/Riesgo (10).",
    "Conclusión / Qué Hacer": "Síntesis accionable para mediano y largo plazo combinando estructura USD, momentum y prima CCL local."
}

def formatear_moneda(n):
    if pd.isna(n) or n == 0: return "-"
    p = "$" if n >= 0 else "-$"
    num = abs(n)
    if num >= 1e12: return f"{p}{num/1e12:.2f}T"
    if num >= 1e9: return f"{p}{num/1e9:.2f}B"
    return f"{p}{num/1e6:.2f}M" if num >= 1e6 else f"{p}{num:,.2f}"

def renderizar_logo_seguro(url: object, alt_text: str, clase_css: str = "company-logo") -> str:
    """Devuelve un <img> escapado solo si la URL es http/https válida."""
    url_valida = validar_url_segura(url)
    if not url_valida:
        return ""
    return (
        f'<img src="{escapar_texto_ui(url_valida)}" '
        f'alt="{escapar_texto_ui(alt_text)}" '
        f'class="{escapar_texto_ui(clase_css)}" />'
    )

def validar_archivo_subido_ui(uploaded_file, max_bytes: int | None = None) -> tuple[bool, str]:
    """Valida tamaño y presencia de un archivo subido en Streamlit."""
    if uploaded_file is None:
        return False, "No se seleccionó ningún archivo."
    tam = getattr(uploaded_file, "size", None)
    ok = validar_tamano_archivo(tam, max_bytes) if max_bytes is not None else validar_tamano_archivo(tam)
    if not ok:
        return False, "El archivo supera el tamaño máximo permitido o tiene un tamaño inválido."
    return True, "OK"
