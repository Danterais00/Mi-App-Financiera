import os
import json
import streamlit as st

@st.cache_data(ttl=43200, show_spinner=False)
def evaluar_moat_y_riesgos_ia(ticker, empresa, sector_info="", metricas_resumen=""):
    """
    Evalúa cualitativamente el Economic Moat (Fuerte / Moderado / Débil),
    Asignación de Capital y Riesgos Específicos anclado en métricas financieras reales.
    Soporta claves tanto de Google AI Studio ('AIza...') como de Google Cloud / Vertex AI Express ('AQ....').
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

        modelos_candidatos = [
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemini-2.0-flash"
        ]
        evidencia_txt = f"\nEvidencia financiera auditada: {metricas_resumen}" if metricas_resumen else ""
        prompt = f"""Actúa como analista institucional senior de renta variable. Evalúa la empresa {empresa} (Ticker: {ticker}) {sector_info}.{evidencia_txt}
Sustenta tu análisis en la evidencia financiera provista (no inventes cifras).
Responde ÚNICAMENTE con un objeto JSON válido con exactamente estas 4 claves (en español, conciso y directo, máximo 25 palabras por campo):
- "moat": "Fuerte", "Moderado" o "Débil"
- "ventaja": fuente principal de ventaja competitiva respaldada por sus márgenes/ROIC
- "capital_allocation": calidad de asignación de capital según su ROIC, dilución/recompras y deuda
- "riesgos": 2 riesgos estructurales específicos del negocio y su sector"""

        for client in clientes:
            for nombre_modelo in modelos_candidatos:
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
