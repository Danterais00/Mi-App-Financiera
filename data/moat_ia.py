import os
import json
import streamlit as st

@st.cache_data(ttl=43200, show_spinner=False)
def evaluar_moat_y_riesgos_ia(ticker, empresa, sector_info=""):
    """
    Evalúa cualitativamente el Economic Moat (Fuerte / Moderado / Débil),
    Asignación de Capital y Riesgos Específicos usando cascada resiliente de modelos Gemini.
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
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        modelos_candidatos = [
            "gemini-3.5-flash-lite",
            "gemini-3.8-flash",
            "gemini-4-hydrogen",
            "gemini-2.5-flash-lite",
            "gemini-2.0-flash"
        ]
        prompt = f"""Actúa como analista institucional senior de renta variable. Evalúa la empresa {empresa} (Ticker: {ticker}) {sector_info}.
Responde ÚNICAMENTE con un objeto JSON válido con exactamente estas 4 claves (en español, conciso y directo, máximo 25 palabras por campo):
- "moat": "Fuerte", "Moderado" o "Débil"
- "ventaja": fuente principal de ventaja competitiva (costos de cambio, efecto red, escala, marca o intangibles)
- "capital_allocation": calidad histórica de asignación de capital de la directiva
- "riesgos": 2 riesgos estructurales específicos (disrupción, regulación, concentración o ciclo)"""

        for nombre_modelo in modelos_candidatos:
            try:
                model = genai.GenerativeModel(nombre_modelo)
                resp = model.generate_content(prompt)
                txt = getattr(resp, "text", "").strip()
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
