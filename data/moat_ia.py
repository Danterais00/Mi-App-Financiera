import os
import json
import streamlit as st
from data.security_helpers import escapar_texto_ui

@st.cache_data(ttl=43200, show_spinner=False)
def evaluar_moat_y_riesgos_ia(ticker, empresa, sector_info="", metricas_resumen=""):
    """
    Evalúa cualitativamente el Economic Moat (Fuerte / Moderado / Débil),
    Asignación de Capital y Riesgos Específicos anclado en métricas financieras reales.
    Soporta claves tanto de Google AI Studio ('AIza...') como de Google Cloud / Vertex AI Express ('AQ....')
    con auto-descubrimiento dinámico de modelos activos.
    """
    api_key = None
    try:
        api_key = st.secrets.get("GEMINI_API_KEY") or st.secrets.get("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    except Exception:
        api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return {
            "moat": "No evaluado (Sin API Key)",
            "ventaja": "Configura GEMINI_API_KEY en Secrets de Streamlit para activar el análisis cualitativo.",
            "capital_allocation": "Revisar historial de recompras y ROIC en tabla comparativa.",
            "riesgos": "Revisar exposición sectorial, regulatoria y competitiva."
        }

    try:
        from google import genai
        api_key = str(api_key).strip().strip('"').strip("'")
        clientes = []
        if api_key.startswith("AQ."):
            try:
                clientes.append(genai.Client(vertexai=True, api_key=api_key))
            except Exception:
                pass
        clientes.append(genai.Client(api_key=api_key))

        modelos_base = [
            "gemini-3-flash-preview",
            "gemini-3.0-flash",
            "gemini-3.1-flash",
            "gemini-2.5-flash",
            "gemini-3-pro-preview",
            "gemini-2.5-pro"
        ]
        empresa_segura = escapar_texto_ui(empresa)
        ticker_seguro = escapar_texto_ui(ticker)
        sector_seguro = escapar_texto_ui(sector_info)
        evidencia_segura = escapar_texto_ui(metricas_resumen) if metricas_resumen else ""
        evidencia_txt = f"\nEvidencia financiera auditada: {evidencia_segura}" if evidencia_segura else ""
        prompt = f"""Actúa como analista institucional senior de renta variable. Evalúa la empresa {empresa_segura} (Ticker: {ticker_seguro}) {sector_seguro}.{evidencia_txt}
Sustenta tu análisis en la evidencia financiera provista (no inventes cifras).
Responde ÚNICAMENTE con un objeto JSON válido con exactamente estas 4 claves (en español, conciso y directo, máximo 25 palabras por campo):
- "moat": "Fuerte", "Moderado" o "Débil"
- "ventaja": fuente principal de ventaja competitiva respaldada por sus márgenes/ROIC
- "capital_allocation": calidad de asignación de capital según su ROIC, dilución/recompras y deuda
- "riesgos": 2 riesgos estructurales específicos del negocio y su sector"""

        for client in clientes:
            modelos_descubiertos = []
            try:
                for m in client.models.list():
                    m_name = str(getattr(m, "name", "") or "").replace("models/", "").strip()
                    metodos = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
                    if "gemini" in m_name.lower() and not any(x in m_name.lower() for x in ("embedding", "imagen", "veo", "aqa", "tts", "audio")):
                        if not metodos or any("generatecontent" in str(mt).lower() for mt in metodos):
                            modelos_descubiertos.append(m_name)
            except Exception:
                pass

            modelos_priorizados = []
            for pref in ("gemini-3", "gemini-2.5-flash", "gemini-2.5-pro", "gemini"):
                for md in modelos_descubiertos:
                    if pref in md.lower() and md not in modelos_priorizados:
                        modelos_priorizados.append(md)
            for mb in modelos_base:
                if mb not in modelos_priorizados:
                    modelos_priorizados.append(mb)

            for nombre_modelo in modelos_priorizados[:8]:
                try:
                    resp = client.models.generate_content(
                        model=nombre_modelo,
                        contents=prompt
                    )
                    txt = (getattr(resp, "text", None) or "").strip()
                    if not txt:
                        continue
                    if "```json" in txt:
                        txt = txt.split("```json")[1].split("```")[0].strip()
                    elif "```" in txt:
                        txt = txt.split("```")[1].split("```")[0].strip()
                    data = json.loads(txt)
                    return {
                        "moat": data.get("moat", "Moderado"),
                        "ventaja": data.get("ventaja", "-"),
                        "capital_allocation": data.get("capital_allocation", "-"),
                        "riesgos": data.get("riesgos", "-")
                    }
                except Exception:
                    continue
    except Exception:
        pass

    return {
        "moat": "Moderado (Fallback)",
        "ventaja": "Posición competitiva establecida en su segmento principal.",
        "capital_allocation": "Evaluar consistencia de ROIC y política de dividendos/recompras.",
        "riesgos": "Competencia sectorial, sensibilidad macroeconómica y ejecución operativa."
    }
