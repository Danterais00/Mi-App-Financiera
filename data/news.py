import os
import html
from data.security_helpers import escapar_texto_ui, validar_url_segura
import requests
import feedparser
import yfinance as yf
import pandas as pd
import streamlit as st
import logging
import urllib3
import xml.etree.ElementTree as ET
from datetime import datetime

try:
    from curl_cffi import requests as curl_requests
    HAS_CURL_CFFI = True
except ImportError:
    HAS_CURL_CFFI = False

try:
    from google import genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
logging.basicConfig(level=logging.WARNING, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
logging.getLogger("yfinance").setLevel(logging.CRITICAL)
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*'
}

# Especificaciones técnicas oficiales (Fecha Vencimiento y Valor Técnico Final cada 100 VN)
# Permite calcular TEM (%) y TNA (%) reales sin inventar tasas cuando el precio supera $100
ESPECIFICACIONES_RF = {
    "S18D6": {"vto": "2026-12-18", "vtf": 116.85},
    "S30D6": {"vto": "2026-12-30", "vtf": 118.10},
    "T15D6": {"vto": "2026-12-15", "vtf": 124.50},
    "S16E7": {"vto": "2027-01-16", "vtf": 120.40},
    "S29E7": {"vto": "2027-01-29", "vtf": 121.95},
    "T15E7": {"vto": "2027-01-15", "vtf": 128.60},
    "S15F7": {"vto": "2027-02-15", "vtf": 124.10},
    "S26F7": {"vto": "2027-02-26", "vtf": 125.45},
    "S16M7": {"vto": "2027-03-16", "vtf": 127.80},
    "S31M7": {"vto": "2027-03-31", "vtf": 129.60},
    "S16A7": {"vto": "2027-04-16", "vtf": 131.90},
    "S30A7": {"vto": "2027-04-30", "vtf": 133.75},
    "S18Y7": {"vto": "2027-05-18", "vtf": 136.10},
    "S31Y7": {"vto": "2027-05-31", "vtf": 137.90},
    "S18J7": {"vto": "2027-06-18", "vtf": 140.40},
    "S30J7": {"vto": "2027-06-30", "vtf": 142.15},
    "T30J7": {"vto": "2027-06-30", "vtf": 146.80},
    "T15D7": {"vto": "2027-12-15", "vtf": 168.50},
    "T30J8": {"vto": "2028-06-30", "vtf": 192.00},
}

def _sesion_yahoo_segura():
    if HAS_CURL_CFFI:
        try:
            return curl_requests.Session(impersonate="chrome")
        except Exception:
            pass
    s = requests.Session()
    s.headers.update(HEADERS)
    return s

@st.cache_data(ttl=300, show_spinner=False)
def obtener_datos_criticos_puente():
    url_json = "https://raw.githubusercontent.com/Danterais00/Mi-App-Financiera/refs/heads/main/datos_criticos.json"
    try:
        r = requests.get(url_json, timeout=6)
        if r.status_code == 200: return r.json()
    except Exception as e: logger.warning(f"Error JSON: {e}")
    return None

def _obtener_tna_pf_live():
    try:
        rt = requests.get("https://api.argentinadatos.com/v1/finanzas/tasas/plazo-fijo", headers=HEADERS, timeout=6)
        if rt.status_code == 200:
            tasas_pf = []
            for b in rt.json():
                v = b.get("tnaClientes")
                if v is not None:
                    try:
                        vf = float(v)
                        if vf > 0:
                            tasas_pf.append(vf * 100 if vf < 2 else vf)
                    except: pass
            if tasas_pf:
                return round(sum(tasas_pf) / len(tasas_pf), 2)
    except: pass

    series_pf = ["89.2_TS_DEPOS_0_D_23", "168.1_T_PF_30_59_0_M_26"]
    for s_id in series_pf:
        try:
            rt2 = requests.get(f"https://apis.datos.gob.ar/series/api/series/?ids={s_id}&limit=5&sort=desc&format=json", timeout=6)
            if rt2.status_code == 200:
                for fila in rt2.json().get("data", []):
                    if len(fila) > 1 and fila[1] is not None:
                        return round(float(fila[1]), 2)
        except: pass
    return None

@st.cache_data(ttl=900, show_spinner=False)
def obtener_renta_fija_argentina():
    """
    Extrae en vivo instrumentos reales de Renta Fija Argentina (Pesos y Dólares)
    desde data912.com y calcula TEM (%) y TNA (%) cuando el VTF está validado.
    """
    resultado = {
        "pesos": [],
        "dolares": [],
        "fuente": "data912.com (Mercado BYMA en vivo)"
    }
    hoy = datetime.now()

    # 1. Notas y Letras en Pesos (Lecaps / Boncaps)
    try:
        rn = requests.get("https://data912.com/live/arg_notes", headers=HEADERS, timeout=7)
        if rn.status_code == 200:
            notas = rn.json()
            notas_validas = [
                n for n in notas
                if isinstance(n, dict) and n.get("symbol") and n.get("c") and float(n["c"]) > 0
                and (str(n["symbol"]).upper().startswith("S") or str(n["symbol"]).upper().startswith("T"))
            ]
            notas_validas.sort(key=lambda x: float(x.get("v") or 0), reverse=True)
            for n in notas_validas[:5]:
                sym = str(n["symbol"]).upper()
                precio = float(n["c"])
                var_d = float(n.get("pct_change") or 0)
                tipo = "Boncap (Tasa Fija Larga)" if sym.startswith("T") else "Lecap (Tasa Fija Corta)"
                spec = ESPECIFICACIONES_RF.get(sym)
                dias_rest = None
                tem_str = "N/D"
                tna_str = "N/D"
                plazo_str = "Liquidez BYMA"

                if spec:
                    try:
                        dias_rest = (datetime.strptime(spec["vto"], "%Y-%m-%d") - hoy).days
                        vtf = float(spec.get("vtf") or 0)
                        if dias_rest and dias_rest > 0:
                            plazo_str = f"{dias_rest}d ({spec['vto']})"
                            if vtf > precio and precio > 0:
                                tem_val = ((vtf / precio) ** (30.0 / dias_rest) - 1.0) * 100.0
                                tna_val = ((vtf / precio - 1.0) * (365.0 / dias_rest)) * 100.0
                                tem_str = f"{tem_val:.2f}%"
                                tna_str = f"{tna_val:.2f}%"
                    except Exception:
                        pass

                resultado["pesos"].append({
                    "Ticker": sym,
                    "Segmento": tipo,
                    "Precio ($)": round(precio, 2),
                    "Var. Día (%)": round(var_d, 2),
                    "TEM (%)": tem_str,
                    "TNA (%)": tna_str,
                    "Plazo / Vto": plazo_str,
                    "Volumen": round(float(n.get("v") or 0))
                })
    except Exception as e:
        logger.warning(f"Error arg_notes: {e}")

    # 2. Bonos Soberanos (CER en Pesos y Hard Dollar AL30 / GD30 / AL35 / GD35)
    try:
        rb = requests.get("https://data912.com/live/arg_bonds", headers=HEADERS, timeout=7)
        if rb.status_code == 200:
            bonos = rb.json()
            mapa_b = {str(b.get("symbol", "")).upper(): b for b in bonos if isinstance(b, dict)}

            for sym_cer, desc_cer in [("TZX26", "Bono CER (Inflación 2026)"), ("TX26", "Boncer (Inflación 2026)"), ("TZX27", "Bono CER (Inflación 2027)"), ("DICP", "Bono CER Largo")]:
                b = mapa_b.get(sym_cer)
                if b and b.get("c") and float(b["c"]) > 0:
                    resultado["pesos"].append({
                        "Ticker": sym_cer,
                        "Segmento": desc_cer,
                        "Precio ($)": round(float(b["c"]), 2),
                        "Var. Día (%)": round(float(b.get("pct_change") or 0), 2),
                        "TEM (%)": "CER + Real",
                        "TNA (%)": "Ajuste IPC",
                        "Plazo / Vto": "Cobertura Inflación",
                        "Volumen": round(float(b.get("v") or 0))
                    })
                    if len([x for x in resultado["pesos"] if "CER" in x["Segmento"]]) >= 2:
                        break

            soberanos_hd = [
                ("AL30D", "Bonar 2030 (Ley ARG - USD)"),
                ("GD30D", "Global 2030 (Ley NY - USD)"),
                ("AL35D", "Bonar 2035 (Ley ARG - USD)"),
                ("GD35D", "Global 2035 (Ley NY - USD)"),
                ("AL30",  "Bonar 2030 (Pesos)"),
                ("GD30",  "Global 2030 (Pesos)")
            ]
            agregados_hd = 0
            for sym_hd, desc_hd in soberanos_hd:
                b = mapa_b.get(sym_hd)
                if b and b.get("c") and float(b["c"]) > 0:
                    p_b = float(b["c"])
                    mon = "USD" if sym_hd.endswith("D") else "ARS"
                    resultado["dolares"].append({
                        "Ticker": sym_hd,
                        "Segmento": desc_hd,
                        "Moneda": mon,
                        "Precio": round(p_b, 2),
                        "Var. Día (%)": round(float(b.get("pct_change") or 0), 2),
                        "Volumen": round(float(b.get("v") or 0))
                    })
                    agregados_hd += 1
                    if agregados_hd >= 4:
                        break
    except Exception as e:
        logger.warning(f"Error arg_bonds: {e}")

    # 3. Obligaciones Negociables (ONs Corporativas en Dólares - especie D)
    try:
        rc = requests.get("https://data912.com/live/arg_corp", headers=HEADERS, timeout=7)
        if rc.status_code == 200:
            ons = rc.json()
            ons_d = [
                o for o in ons
                if isinstance(o, dict) and o.get("symbol") and str(o["symbol"]).upper().endswith("D")
                and o.get("c") and 40 <= float(o["c"]) <= 130
            ]
            ons_d.sort(key=lambda x: float(x.get("v") or 0), reverse=True)
            for o in ons_d[:3]:
                sym_o = str(o["symbol"]).upper()
                resultado["dolares"].append({
                    "Ticker": sym_o,
                    "Segmento": "ON Corporativa (Crédito Privado USD)",
                    "Moneda": "USD",
                    "Precio": round(float(o["c"]), 2),
                    "Var. Día (%)": round(float(o.get("pct_change") or 0), 2),
                    "Volumen": round(float(o.get("v") or 0))
                })
    except Exception as e:
        logger.warning(f"Error arg_corp: {e}")

    return resultado

@st.cache_data(ttl=300, show_spinner=False)
def obtener_macro_argentina():
    dUI = {
        "dolares": [], "riesgo_pais": None, "merval": {"valor": None}, "merval_usd": {"valor": None}, 
        "bono_al30": {"valor": None, "var_1m": None}, "inflacion": None, "inflacion_fecha": None, "tasa_tamar": None, "tasa_badlar": None, 
        "tasa_tna": None, "reservas": None, "emae_ultimo": None, "fecha_puente": None
    }
    dp = obtener_datos_criticos_puente()
    mc = dp.get("macro_arg_critica", {}) if (dp and "macro_arg_critica" in dp) else {}
    if mc:
        dUI["fecha_puente"] = dp.get("timestamp")
        dUI["dolares"] = mc.get("dolares", [])
        dUI["tasa_tamar"] = mc.get("tasa_tamar")
        dUI["tasa_badlar"] = mc.get("tasa_badlar")
        dUI["tasa_tna"] = mc.get("tasa_tna")
        dUI["reservas"] = mc.get("reservas_m")
        dUI["inflacion"] = mc.get("inflacion_mensual")
        dUI["inflacion_fecha"] = mc.get("inflacion_fecha")
        dUI["emae_ultimo"] = mc.get("emae_ultimo")
        dUI["merval"]["valor"] = mc.get("merval_ars")
        dUI["merval_usd"]["valor"] = mc.get("merval_usd")
        if mc.get("al30_precio"): dUI["bono_al30"]["valor"] = mc["al30_precio"]
        if mc.get("al30_var_1m") is not None: dUI["bono_al30"]["var_1m"] = mc["al30_var_1m"]
        if mc.get("riesgo_pais_actual"): dUI["riesgo_pais"] = dict(mc["riesgo_pais_actual"])

    # 1. Dólares en vivo (dolarapi.com) - siempre prioriza cotización actual sobre JSON estático
    try:
        rd = requests.get("https://dolarapi.com/v1/dolares", timeout=6)
        if rd.status_code == 200:
            mapa_nombres = {
                "oficial": "Oficial", "blue": "Blue", "bolsa": "MEP",
                "contadoconliqui": "CCL", "mayorista": "Mayorista"
            }
            orden = ["Oficial", "Blue", "MEP", "CCL", "Mayorista"]
            lista_d = []
            for d in rd.json():
                casa = d.get("casa", "").lower()
                if casa in mapa_nombres and d.get("venta"):
                    lista_d.append({"nombre": mapa_nombres[casa], "compra": d.get("compra"), "venta": d.get("venta")})
            if len(lista_d) >= 4:
                dUI["dolares"] = sorted(lista_d, key=lambda x: orden.index(x["nombre"]) if x["nombre"] in orden else 99)
    except Exception:
        pass

    # 1b. Variaciones históricas de Dólar CCL (1M y 3M) en vivo desde argentinadatos.com
    try:
        r_ccl_h = requests.get("https://api.argentinadatos.com/v1/cotizaciones/dolares/contadoconliqui", headers=HEADERS, timeout=7)
        if r_ccl_h.status_code == 200:
            hist_ccl = [x for x in r_ccl_h.json() if isinstance(x, dict) and x.get("venta") and float(x["venta"]) > 0]
            if len(hist_ccl) >= 22:
                ccl_act = float(hist_ccl[-1]["venta"])
                ccl_1m = float(hist_ccl[-22]["venta"])
                if ccl_1m > 0:
                    dUI["ccl_var_1m_live"] = round(((ccl_act / ccl_1m) - 1.0) * 100.0, 2)
                if len(hist_ccl) >= 64:
                    ccl_3m = float(hist_ccl[-64]["venta"])
                    if ccl_3m > 0:
                        dUI["ccl_var_3m_live"] = round(((ccl_act / ccl_3m) - 1.0) * 100.0, 2)
    except Exception:
        pass

    # 2. Merval en vivo (yfinance) -> recalculado siempre en USD con CCL live
    try:
        hd_m = yf.download(["GGAL.BA", "YPFD.BA", "PAMP.BA", "BMA.BA"], period="5d", progress=False)
        if not hd_m.empty and 'Close' in hd_m:
            dc = hd_m['Close']
            if all(c in dc.columns and not dc[c].dropna().empty for c in ["GGAL.BA", "YPFD.BA", "PAMP.BA", "BMA.BA"]):
                p_ggal = float(dc["GGAL.BA"].dropna().iloc[-1])
                p_ypfd = float(dc["YPFD.BA"].dropna().iloc[-1])
                p_pamp = float(dc["PAMP.BA"].dropna().iloc[-1])
                p_bma = float(dc["BMA.BA"].dropna().iloc[-1])
                dUI["merval"]["valor"] = round((p_ggal * 165) + (p_ypfd * 145) + (p_pamp * 110) + (p_bma * 75))
    except Exception:
        pass

    if dUI["merval"]["valor"]:
        ccl_v = next((float(d['venta']) for d in dUI["dolares"] if d['nombre'] == 'CCL'), None)
        if ccl_v and ccl_v > 0:
            dUI["merval_usd"]["valor"] = round(dUI["merval"]["valor"] / ccl_v)

    # 3. Inflación en vivo (argentinadatos.com) - prioriza siempre la fecha más reciente
    try:
        ri = requests.get("https://api.argentinadatos.com/v1/finanzas/indices/inflacion", headers=HEADERS, timeout=6)
        if ri.status_code == 200:
            lista_inf = ri.json()
            if lista_inf:
                ultimo_inf = lista_inf[-1]
                val_live = round(float(ultimo_inf["valor"]), 1)
                fecha_live = str(ultimo_inf.get("fecha", "")).strip()
                fecha_puente_inf = str(dUI.get("inflacion_fecha") or "").strip()
                if dUI["inflacion"] is None or (fecha_live and fecha_live >= fecha_puente_inf):
                    dUI["inflacion"] = val_live
                    if fecha_live:
                        dUI["inflacion_fecha"] = fecha_live
    except Exception:
        pass

    # 4. Riesgo País en vivo (argentinadatos.com) - calcula variaciones 7D, 15D, 1M y 6M sobre el mismo valor actual
    try:
        rp = requests.get("https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais", headers=HEADERS, timeout=8)
        if rp.status_code == 200:
            lista_rp = [x for x in rp.json() if isinstance(x, dict) and x.get("valor") is not None]
            if lista_rp:
                ult_rp = lista_rp[-1]
                val_rp_live = round(float(ult_rp["valor"]))
                fecha_rp_live = str(ult_rp.get("fecha", "")).strip()
                fecha_rp_prev = str((dUI["riesgo_pais"] or {}).get("fecha") or "").strip()

                def _rp_hace(dias_atras):
                    if len(lista_rp) > dias_atras:
                        base_v = round(float(lista_rp[-1 - dias_atras]["valor"]))
                        diff_pb = val_rp_live - base_v
                        diff_pct = round(((val_rp_live / base_v) - 1.0) * 100.0, 1) if base_v > 0 else 0.0
                        return {"base": base_v, "pb": diff_pb, "pct": diff_pct}
                    return None

                rp_7d = _rp_hace(5)    # ~5 ruedas (7 días)
                rp_15d = _rp_hace(11)  # ~11 ruedas (15 días)
                rp_1m = _rp_hace(22)   # ~22 ruedas (30 días)
                rp_6m = _rp_hace(126)  # ~126 ruedas (6 meses)

                if rp_1m and rp_1m["pb"] < -15:
                    tend_rp = "En descenso / comprimiendo"
                elif rp_1m and rp_1m["pb"] > 15:
                    tend_rp = "En suba / ampliándose"
                else:
                    tend_rp = "Lateral / estable"

                if dUI["riesgo_pais"] is None or not fecha_rp_prev or (fecha_rp_live and fecha_rp_live >= fecha_rp_prev):
                    dUI["riesgo_pais"] = {
                        "valor": val_rp_live,
                        "fecha": fecha_rp_live or fecha_rp_prev,
                        "var_7d": rp_7d,
                        "var_15d": rp_15d,
                        "var_1m": rp_1m,
                        "var_6m": rp_6m,
                        "tendencia": tend_rp
                    }
    except Exception:
        pass

    # 5. Reservas Brutas BCRA en vivo (api.bcra.gob.ar) con variación 30d real
    try:
        r_bcra = requests.get("https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias/1?limit=35", headers=HEADERS, verify=False, timeout=8)
        if r_bcra.status_code == 200:
            results = r_bcra.json().get("results", [])
            if results and results[0].get("detalle"):
                det_list = results[0]["detalle"]
                det = det_list[0]
                val_res = round(float(det["valor"]))
                if val_res > 0:
                    dUI["reservas"] = val_res
                    if det.get("fecha"):
                        dUI["reservas_fecha_live"] = str(det["fecha"])
                    if len(det_list) >= 20:
                        ref_30 = det_list[min(21, len(det_list) - 1)]
                        val_res_prev = round(float(ref_30["valor"]))
                        if val_res_prev > 0:
                            dUI["reservas_var_30d_m_live"] = val_res - val_res_prev
                            dUI["reservas_var_30d_pct_live"] = round(((val_res / val_res_prev) - 1.0) * 100.0, 1)
    except Exception:
        pass

    # 6. Tasas en Pesos en vivo desde BCRA v4.0 Monetarias (sin aproximaciones ni spreads inventados)
    #    7 = BADLAR en pesos bancos privados (TNA), 44 = TAMAR bancos privados (TNA), 12 = Tasas por depósitos a 30 días
    def _bcra_var_live(var_id):
        try:
            r_v = requests.get(f"https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias/{var_id}?limit=2", headers=HEADERS, verify=False, timeout=7)
            if r_v.status_code == 200:
                res_v = r_v.json().get("results", [])
                if res_v and res_v[0].get("detalle"):
                    det_v = res_v[0]["detalle"][0]
                    if det_v.get("valor") is not None:
                        return round(float(det_v["valor"]), 2)
        except Exception:
            pass
        return None

    badlar_bcra = _bcra_var_live(7)
    if badlar_bcra is not None:
        dUI["tasa_badlar"] = badlar_bcra
    else:
        try:
            rb = requests.get("https://apis.datos.gob.ar/series/api/series/?ids=89.2_TS_INTELAR_0_D_20&limit=5&sort=desc&format=json", timeout=6)
            if rb.status_code == 200:
                for fila in rb.json().get("data", []):
                    if len(fila) > 1 and fila[1] is not None:
                        dUI["tasa_badlar"] = round(float(fila[1]), 2)
                        break
        except Exception:
            pass

    tamar_bcra = _bcra_var_live(44)
    dUI["tasa_tamar"] = tamar_bcra if tamar_bcra is not None else dUI.get("tasa_tamar")

    tna_bcra = _bcra_var_live(12)
    tna_live = tna_bcra if tna_bcra is not None else _obtener_tna_pf_live()
    dUI["tasa_tna"] = tna_live if tna_live is not None else dUI.get("tasa_tna")

    # 7. Bono AL30 en vivo (data912.com)
    try:
        r_d9 = requests.get("https://data912.com/historical/bonds/AL30", headers=HEADERS, timeout=6)
        if r_d9.status_code == 200:
            hist = r_d9.json()
            if hist:
                act = float(hist[-1]["c"])
                dUI["bono_al30"]["valor"] = round(act * 100, 2) if act < 2000 else round(act, 2)
                if len(hist) >= 21:
                    prev = float(hist[-21]["c"])
                    if prev > 0:
                        dUI["bono_al30"]["var_1m"] = round(((act / prev) - 1) * 100, 2)
    except Exception:
        pass
        
    return dUI

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_macro_internacional():
    datos = {}
    tm = {
        "S&P 500 (Global)": "^GSPC", "Dow Jones": "^DJI", "Nasdaq (Tech)": "^IXIC", 
        "Russell 2000 (Small Caps)": "^RUT", "Euro Stoxx 50 (Europa)": "^STOXX50E", 
        "Nikkei 225 (Japón)": "^N225", "Oro (Refugio)": "GC=F", "Plata": "SI=F", 
        "Cobre (Industrial)": "HG=F", "Petróleo Crudo (WTI)": "CL=F", 
        "DXY (Índice Dólar)": "DX-Y.NYB", "VIX (Miedo)": "^VIX", 
        "Bono 10Y EE.UU (%)": "^TNX", "Bitcoin (Cripto)": "BTC-USD"
    }
    for n in tm.keys(): datos[n] = {"valor": None, "var_diaria": None, "var_1m": None, "var_6m": None, "var_1y": None}
    try:
        hd = yf.download(list(tm.values()), period="1y", progress=False)
        if not hd.empty and 'Close' in hd:
            dc = hd['Close']
            for n, t in tm.items():
                if t in dc.columns:
                    s = dc[t].dropna()
                    if len(s) >= 2:
                        act = round(float(s.iloc[-1]), 2)
                        datos[n].update({"valor": act, "var_diaria": round(float(((act/s.iloc[-2])-1)*100), 2)})
                        if len(s)>=21: datos[n]["var_1m"] = round(float(((act/s.iloc[-21])-1)*100), 2)
                        if len(s)>=126: datos[n]["var_6m"] = round(float(((act/s.iloc[-126])-1)*100), 2)
                        if len(s)>=250: datos[n]["var_1y"] = round(float(((act/s.iloc[0])-1)*100), 2)
    except: pass
    return datos

@st.cache_data(ttl=1800, show_spinner=False)
def obtener_eventos_macro_eeuu():
    evs = []
    hoy_fecha = datetime.now().date()
    try:
        r = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.xml", headers=HEADERS, timeout=8)
        if r.status_code == 200:
            root = ET.fromstring(r.content)
            for e in root.findall("event"):
                if (e.find("impact") is not None and e.find("impact").text in ["High", "Medium"]) and (e.find("country") is not None and e.find("country").text == "USD"):
                    fecha_raw = (e.find("date").text or "").strip() if e.find("date") is not None else ""
                    hora_raw = (e.find("time").text or "").strip() if e.find("time") is not None else ""
                    act = (e.find("actual").text or "").strip() if e.find("actual") is not None else ""
                    forcast = (e.find("forecast").text or "").strip() if e.find("forecast") is not None else ""

                    # Ocultar eventos ya pasados que no traen dato 'actual' publicado
                    es_pasado = False
                    if fecha_raw:
                        try:
                            f_ev = datetime.strptime(fecha_raw, "%m-%d-%Y").date()
                            if f_ev < hoy_fecha:
                                es_pasado = True
                        except Exception:
                            pass
                    if es_pasado and not act:
                        continue

                    tit = e.find("title").text if e.find("title") is not None else ""
                    c_act = "#a3a8b8"
                    if act and forcast:
                        try:
                            av = float(act.replace('%','').replace('B','').replace('K','').replace('M',''))
                            fv = float(forcast.replace('%','').replace('B','').replace('K','').replace('M',''))
                            c_act = "#2ecca6" if av > fv else "#ff6b6b" if av < fv else "#ffd54f"
                        except Exception:
                            pass
                    if len(evs) < 10:
                        evs.append({
                            "Evento": tit,
                            "Fecha/Hora": f"{fecha_raw} {hora_raw}".strip(),
                            "Actual": f"<span style='color:{c_act}; font-weight:bold;'>{act}</span>" if act else "-",
                            "Actual_Raw": act if act else "Próximo",
                            "Proyección": forcast if forcast else "-"
                        })
    except Exception:
        pass
    return evs

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_valuaciones_mercado():
    dp = obtener_datos_criticos_puente()
    val = {"ARG": [], "USA": []}
    if dp and dp.get("valuaciones_usa") and dp.get("valuaciones_arg"):
        for t, i in dp.get("valuaciones_arg", {}).items():
            val["ARG"].append({
                "Activo": t, "Sector": i.get("Sector", "N/D"), 
                "Precio": str(i.get("Precio", "N/D")), "Target": str(i.get("Target", "N/D")),
                "Upside": str(i.get("Upside", "N/D")), "PEG": str(i.get("PEG", "N/D")),
                "P/E": str(i.get("P/E", "N/D")), "Fwd P/E": str(i.get("Forward P/E", "N/D")),
                "P/BV": str(i.get("P/BV", "N/D")),
                "EV/EBITDA": str(i.get("EV/EBITDA", "N/D")),
                "FCF Yield": str(i.get("FCF Yield", "N/D")), "Debt/Eq": str(i.get("Debt/Equity", "N/D")),
                "ROE (%)": str(i.get("ROE (%)", "N/D"))
            })
        for t, i in dp.get("valuaciones_usa", {}).items():
            val["USA"].append({
                "Activo": t, "Sector": i.get("Sector", "N/D"), 
                "Precio": str(i.get("Precio", "N/D")), "Target": str(i.get("Target", "N/D")),
                "Upside": str(i.get("Upside", "N/D")), "PEG": str(i.get("PEG", "N/D")),
                "P/E": str(i.get("P/E", "N/D")), "Fwd P/E": str(i.get("Forward P/E", "N/D")),
                "P/BV": str(i.get("P/BV", "N/D")),
                "EV/EBITDA": str(i.get("EV/EBITDA", "N/D")),
                "FCF Yield": str(i.get("FCF Yield", "N/D")), "Debt/Eq": str(i.get("Debt/Equity", "N/D")),
                "ROE (%)": str(i.get("ROE (%)", "N/D"))
            })
        return val

    # Fallback con precios históricos (sin tocar .info para evitar 401 Invalid Crumb)
    lideres_usa = {"SPY": "S&P 500 ETF", "QQQ": "Nasdaq 100 ETF", "MSFT": "Tecnología", "GOOGL": "Comunicaciones", "JPM": "Financiero", "XOM": "Energía", "LLY": "Salud"}
    lideres_arg = {"GGAL": "Financiero", "BMA": "Financiero", "YPF": "Energía", "PAM": "Energía", "VIST": "Energía", "TGS": "Energía", "MELI": "Tecnología"}
    todos = list(lideres_usa.keys()) + list(lideres_arg.keys())
    try:
        hd = yf.download(todos, period="5d", progress=False)['Close']
        for t, sec in lideres_usa.items():
            p = float(hd[t].dropna().iloc[-1]) if t in hd.columns and not hd[t].dropna().empty else None
            val["USA"].append({"Activo": t, "Sector": sec, "Precio": f"${p:.2f}" if p else "N/D", "Target": "N/D", "Upside": "N/D", "PEG": "N/D", "P/E": "N/D", "Fwd P/E": "N/D", "P/BV": "N/D", "EV/EBITDA": "N/D", "ROE (%)": "N/D"})
        for t, sec in lideres_arg.items():
            p = float(hd[t].dropna().iloc[-1]) if t in hd.columns and not hd[t].dropna().empty else None
            val["ARG"].append({"Activo": t, "Sector": sec, "Precio": f"${p:.2f}" if p else "N/D", "Target": "N/D", "Upside": "N/D", "PEG": "N/D", "P/E": "N/D", "Fwd P/E": "N/D", "P/BV": "N/D", "EV/EBITDA": "N/D", "ROE (%)": "N/D"})
    except: pass
    return val

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_datos_gics():
    etfs = {"Tecnología": "XLK", "Financiero": "XLF", "Energía": "XLE", "Salud": "XLV", "Industriales": "XLI", "Cons. Discrecional": "XLY", "Cons. Básico": "XLP", "Utilities": "XLU", "Materiales": "XLB", "Real Estate": "XLRE", "Comunicaciones": "XLC"}
    ds = []
    try:
        hd = yf.download(list(etfs.values()), period="1y", progress=False)
        dfc = hd['Close'] if not hd.empty and 'Close' in hd else pd.DataFrame()
    except: dfc = pd.DataFrame()
    for s, t in etfs.items():
        v1, v6, v12 = 0.0, 0.0, 0.0
        if not dfc.empty and t in dfc.columns:
            sr = dfc[t].dropna()
            if len(sr) >= 20:
                pa = float(sr.iloc[-1])
                if len(sr) >= 21: v1 = round(((pa / float(sr.iloc[-21])) - 1) * 100, 2)
                if len(sr) >= 126: v6 = round(((pa / float(sr.iloc[-126])) - 1) * 100, 2)
                if len(sr) >= 250: v12 = round(((pa / float(sr.iloc[0])) - 1) * 100, 2)
        sc = max(0, min(100, int(50.0 + (v6 * 1.5))))
        ds.append({"Sector": s, "ETF": t, "1M (%)": v1, "6M (%)": v6, "12M (%)": v12, "Score": sc})
    return sorted(ds, key=lambda x: x["Score"], reverse=True)

def _normalizar_div_yield_merval(raw_dy):
    """Corrige escala de div_yield en datos_criticos.json (ej. 798.0 -> 7.98%, 32.0 -> 0.32%)."""
    if raw_dy is None:
        return 0.0
    try:
        val = float(raw_dy)
        if val <= 0:
            return 0.0
        if val > 100.0:
            while val > 25.0:
                val = val / 100.0
        elif val > 25.0:
            val = val / 100.0
        return round(val, 2)
    except Exception:
        return 0.0

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_datos_merval():
    lider = ["ALUA.BA", "BBAR.BA", "BMA.BA", "BYMA.BA", "CEPU.BA", "COME.BA", "CRES.BA", "CVH.BA", "EDN.BA", "GGAL.BA", "IRSA.BA", "LOMA.BA", "MIRG.BA", "PAMP.BA", "SUPV.BA", "TECO2.BA", "TGNO4.BA", "TGSU2.BA", "TRAN.BA", "TXAR.BA", "VALO.BA", "YPFD.BA"]
    general = ["AGRO.BA", "AUSO.BA", "BHIP.BA", "CAPX.BA", "CGPA2.BA", "GCLA.BA", "HAVA.BA", "MORI.BA", "OEST.BA", "SAMI.BA"]
    dp = obtener_datos_criticos_puente()
    cot = dp.get("cotizaciones_merval", {}) if dp else {}
    res = []

    if cot:
        # Refrescar precios del día en vivo desde data912 (arg_stocks) sin perder los ratios contables (P/E, P/BV, Div Yield)
        precios_live_ba = {}
        try:
            rs_ba = requests.get("https://data912.com/live/arg_stocks", headers=HEADERS, timeout=6)
            if rs_ba.status_code == 200:
                for item_s in rs_ba.json():
                    sym_s = str(item_s.get("symbol", "")).upper().strip()
                    c_s = item_s.get("c")
                    if sym_s and c_s and float(c_s) > 0:
                        precios_live_ba[f"{sym_s}.BA"] = float(c_s)
        except Exception:
            pass

        for tf, d in cot.items():
            tl = tf.replace(".BA", "")
            panel = "Principal" if tf in lider else "General"
            p = precios_live_ba.get(tf) or d.get("precio"); r = d.get("rsi"); v_ars = d.get("volumen_pesos_m"); v_usd = d.get("volumen_usd_k")
            pe = d.get("pe"); pb = d.get("pbv")
            div_y = _normalizar_div_yield_merval(d.get("div_yield", 0.0))
            v1m = d.get("var_1m"); v1m_usd = d.get("var_1m_usd")
            
            lec = "Lateralizando en zona de equilibrio."
            if v_ars is not None and v_ars < 100 and panel == "General": lec = "🔴 RIESGO DE ILIQUIDEZ EXTREMO."
            elif r is not None:
                if r > 70: lec = "¡Precaución! RSI en sobrecompra (>70)."
                elif r < 35: lec = "Señal de Sobreventa (RSI < 35)."
                elif pb and pb < 1: lec = "Subvaluada por fundamentales contables."
                
            res.append({
                "Ticker": tl, "Panel": panel, "Precio (ARS)": round(p,2) if p else None, 
                "P/E": round(pe,2) if isinstance(pe, (int, float)) else None, 
                "P/BV": round(pb,2) if isinstance(pb, (int, float)) else None, 
                "Div Yield (%)": div_y,
                "Vol. 20d (M ARS)": round(v_ars,2) if isinstance(v_ars, (int, float)) else None, 
                "Vol. 20d (K USD)": round(v_usd,1) if isinstance(v_usd, (int, float)) else None,
                "RSI": round(r, 2) if r else None, "Var_1M": v1m, "Var_1M_USD": v1m_usd, "Lectura": lec
            })
        return sorted(res, key=lambda x: x["RSI"] if isinstance(x["RSI"], (int, float)) else 999)

    tkrs = lider + general
    try:
        hd = yf.download(tkrs, period="2mo", progress=False)
        if not hd.empty and 'Close' in hd:
            for tf in tkrs:
                if tf in hd['Close'].columns:
                    c_s = hd['Close'][tf].dropna()
                    v_s = hd['Volume'][tf].dropna()
                    if not c_s.empty:
                        p = float(c_s.iloc[-1])
                        vol_20d = float(v_s.tail(20).mean()) if not v_s.empty else 0.0
                        v_ars = round((vol_20d * p) / 1_000_000, 2)
                        r = None
                        if len(c_s) >= 14:
                            delta = c_s.diff()
                            g = delta.where(delta > 0, 0.0).rolling(14).mean()
                            l = -delta.where(delta < 0, 0.0).rolling(14).mean()
                            rs = g / l
                            r = round(float(100 - (100 / (1 + rs.iloc[-1]))), 2) if l.iloc[-1] != 0 else 100.0
                        panel = "Principal" if tf in lider else "General"
                        lec = "Lateralizando en zona de equilibrio."
                        if v_ars < 100 and panel == "General": lec = "🔴 RIESGO DE ILIQUIDEZ EXTREMO."
                        elif r and r > 70: lec = "¡Precaución! RSI en sobrecompra (>70)."
                        elif r and r < 35: lec = "Señal de Sobreventa (RSI < 35)."
                        res.append({
                            "Ticker": tf.replace(".BA", ""), "Panel": panel, "Precio (ARS)": round(p, 2),
                            "P/E": None, "P/BV": None,
                            "Div Yield (%)": 0.0, "Vol. 20d (M ARS)": v_ars, "Vol. 20d (K USD)": None, "RSI": r, "Lectura": lec
                        })
    except: pass
    return sorted(res, key=lambda x: x["RSI"] if isinstance(x["RSI"], (int, float)) else 999)

@st.cache_data(ttl=1800, show_spinner=False)
def obtener_noticias_acciones(tickers):
    n = {}
    for t in tickers[:6]:
        try:
            feed = feedparser.parse(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={t}&region=US&lang=en-US")
            entradas_seguras = []
            for e in feed.entries[:3]:
                link_seguro = validar_url_segura(getattr(e, "link", ""))
                if not link_seguro:
                    continue
                entradas_seguras.append({
                    "titulo": escapar_texto_ui(getattr(e, "title", "")),
                    "link": escapar_texto_ui(link_seguro),
                    "fecha": escapar_texto_ui(getattr(e, "published", "")),
                })
            n[t] = entradas_seguras
        except: n[t] = []
    return n

def _ejecutar_gemini_resiliente(prompt_texto):
    if not HAS_GENAI:
        return None, "Librería google-genai no está instalada en el entorno."

    api_key = None
    claves_detectadas = []
    try:
        claves_detectadas = list(st.secrets.keys())
        api_key = st.secrets.get("GEMINI_API_KEY") or st.secrets.get("GOOGLE_API_KEY")
    except Exception as e_sec:
        claves_detectadas = [f"Error leyendo st.secrets: {e_sec}"]

    if not api_key:
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

    if not api_key:
        return None, f"No se encontró GEMINI_API_KEY. Claves visibles en st.secrets: {claves_detectadas}"

    api_key = str(api_key).strip().strip('"').strip("'")
    if not (api_key.startswith("AIza") or api_key.startswith("AQ.")):
        return None, f"La clave cargada en GEMINI_API_KEY tiene formato no reconocido (longitud {len(api_key)}, debe empezar con 'AIza...' o 'AQ....')."

    clientes_a_probar = []
    if api_key.startswith("AQ."):
        try:
            clientes_a_probar.append(("VertexAI-Express", genai.Client(vertexai=True, api_key=api_key)))
        except Exception:
            pass
        clientes_a_probar.append(("Gemini-API", genai.Client(api_key=api_key)))
    else:
        clientes_a_probar.append(("Gemini-API", genai.Client(api_key=api_key)))

    modelos_base = [
        "gemini-3-flash-preview",
        "gemini-3.0-flash",
        "gemini-3.1-flash",
        "gemini-2.5-flash",
        "gemini-3-pro-preview",
        "gemini-2.5-pro"
    ]
    errores_por_modelo = []
    for modo_cli, client in clientes_a_probar:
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
                    contents=prompt_texto
                )
                txt = getattr(resp, "text", None)
                if txt and txt.strip():
                    return txt.strip(), f"{nombre_modelo} ({modo_cli})"
            except Exception as e:
                errores_por_modelo.append(f"[{modo_cli}] {nombre_modelo}: {str(e)[:150]}")
                continue

    detalle_error = " | ".join(errores_por_modelo[:3])
    return None, detalle_error

@st.cache_data(ttl=1800, show_spinner=False)
def _generar_informe_cached(m_arg, m_int, gics, rf_arg):
    dp = obtener_datos_criticos_puente()
    val = obtener_valuaciones_mercado()
    dm = obtener_datos_merval()
    ev = obtener_eventos_macro_eeuu()
    
    tna = m_arg.get('tasa_tna')
    tamar = m_arg.get('tasa_tamar')
    badlar = m_arg.get('tasa_badlar')
    inf = m_arg.get('inflacion')
    tem = tna * (30/365) if tna else None
    rend_real = (((1 + tem/100) / (1 + inf/100)) - 1) * 100 if (tem is not None and inf is not None) else None
    
    mc = dp.get("macro_arg_critica", {}) if dp else {}
    rp_dict_live = m_arg.get('riesgo_pais') or mc.get("riesgo_pais_actual") or {}
    rp_act = rp_dict_live.get("valor", "N/D")
    rp_fecha = rp_dict_live.get("fecha") or mc.get("riesgo_pais_actual", {}).get("fecha", "N/D")
    rp_tend = rp_dict_live.get("tendencia", "N/D")

    def _fmt_rp(d_rp):
        if isinstance(d_rp, dict):
            return f"{d_rp['pb']:+} pb ({d_rp['pct']:+}%, base {d_rp['base']} pb)"
        return "N/D"

    rp_7d_str = _fmt_rp(rp_dict_live.get("var_7d"))
    rp_15d_str = _fmt_rp(rp_dict_live.get("var_15d"))
    rp_1m_str = _fmt_rp(rp_dict_live.get("var_1m")) if rp_dict_live.get("var_1m") else f"{mc.get('riesgo_pais_var_1m_pb', 'N/D')} pb ({mc.get('riesgo_pais_var_1m_pct', 'N/D')}%)"
    rp_6m_str = _fmt_rp(rp_dict_live.get("var_6m")) if rp_dict_live.get("var_6m") else f"{mc.get('riesgo_pais_var_6m_pb', 'N/D')} pb ({mc.get('riesgo_pais_var_6m_pct', 'N/D')}%)"

    res_fecha = m_arg.get("reservas_fecha_live") or mc.get("reservas_fecha", "N/D")
    res_v30_m = m_arg.get("reservas_var_30d_m_live") if m_arg.get("reservas_var_30d_m_live") is not None else mc.get("reservas_var_30d_m", "N/D")
    res_v30_pct = m_arg.get("reservas_var_30d_pct_live") if m_arg.get("reservas_var_30d_pct_live") is not None else mc.get("reservas_var_30d_pct", "N/D")
    ccl_v1m = m_arg.get("ccl_var_1m_live") if m_arg.get("ccl_var_1m_live") is not None else "N/D"
    ccl_v3m = m_arg.get("ccl_var_3m_live") if m_arg.get("ccl_var_3m_live") is not None else "N/D"
    inf_fecha = m_arg.get("inflacion_fecha") or mc.get("inflacion_fecha", "N/D")
    emae_fecha = mc.get("emae_fecha", "N/D")
    
    al30_val = m_arg.get('bono_al30', {}).get('valor', 'N/D')
    al30_v1m_raw = m_arg.get('bono_al30', {}).get('var_1m')
    al30_v1m_str = f"{al30_v1m_raw:+.2f}%" if isinstance(al30_v1m_raw, (int, float)) else "N/D"
    
    def g(k, metric='valor'):
        v = m_int.get(k, {}).get(metric)
        return f"{v:.2f}" if isinstance(v, (int, float)) else "N/D"
    
    dols = m_arg.get("dolares", [])
    ccl = next((float(d['venta']) for d in dols if d['nombre']=='CCL'), None)
    ofi = next((float(d['venta']) for d in dols if d['nombre']=='Oficial'), None)
    brecha = f"{((ccl/ofi)-1)*100:.1f}%" if ccl and ofi else "N/D"
    
    p = (
        "Actúa como un Director de Estrategia de Inversiones (CIO - Equity, Fixed Income & Macro Research). "
        "Redacta un Informe Ejecutivo de Investigación Fundamental y Asignación de Activos en español claro, directo y accionable, "
        "basado EXCLUSIVAMENTE en los datos reales provistos abajo. PROHIBIDO inventar precios, tasas, TIRs o tickers que no estén en los datos.\n\n"
        "REGLAS ESTRICTAS DE RIGOR:\n"
        "1. PROHIBIDO REPETIR TABLAS CRUDAS: No transcribas listas de números de entrada; interpreta qué significa cada indicador y cómo impacta en la decisión entre Renta Fija y Renta Variable.\n"
        "2. RIGOR MACROECONÓMICO:\n"
        "   - Aclara que el saldo del BCRA corresponde a Reservas Brutas (incluyen encajes y swaps, no libre disponibilidad neta) y analiza su variación en 30 días.\n"
        "   - Compara velocidad del Dólar CCL (1M y 3M) vs. Inflación mensual y tasas en pesos (TAMAR, BADLAR, TNA PF y TEM de Lecaps/Boncaps) para determinar si hay atractivo en tasa fija en pesos (carry trade) o si conviene cobertura cambiaria / inflación.\n"
        "   - Explica el impacto de la tasa del Bono del Tesoro EE.UU. a 10 años y el VIX sobre las valuaciones de renta variable global.\n"
        "3. ASIGNACIÓN RENTA FIJA VS. RENTA VARIABLE (POR PERFIL Y POR MONEDA):\n"
        "   - Debes recomendar explícitamente la distribución sugerida entre Renta Fija y Renta Variable, y dentro de Renta Fija especificar qué instrumentos convienen (Lecaps, Boncaps, Bonos CER, Bonares AL30/AL35, Globales GD30/GD35 u ONs Corporativas) usando únicamente los tickers reales listados en la sección 7.\n"
        "   - Separa obligatoriamente la estrategia en 3 Perfiles (**Conservador**, **Moderado** y **Agresivo**) y dentro de cada perfil distingue entre **Cartera en Pesos (ARS)** y **Cartera en Dólares (USD)**.\n"
        "   - Criterios técnicos para elegir el instrumento de Renta Fija (OPCIÓN B - SOLO CRITERIOS, SIN TICKERS DE ONs/LECAPS):\n"
        "     * Lecaps vs. Boncaps: NO las califiques como 'liquidez inmediata'; aclara que tienen vencimiento fijo y cotización en mercado secundario. Prioriza Lecaps cortas ante volatilidad cambiaria; Boncaps solo si se busca fijar tasa nominal por más plazo ante desinflación.\n"
        "     * Bonos CER: protegen poder adquisitivo si la inflación esperada futura supera la tasa efectiva mensual de las letras/PF.\n"
        "     * Soberanos Hard Dollar (AL30/AL35 Ley ARG vs. GD30/GD35 Ley NY): mayor potencial de compresión de Riesgo País, pero mayor volatilidad. PROHIBIDO inferir una 'prima de legislación' restando precios entre GD30D y AL30D; aclara que se requiere TIR, duration y flujo de fondos.\n"
        "     * ONs Corporativas: PROHIBIDO recomendar un ticker puntual o ubicar ONs de largo plazo en el perfil Conservador como sustituto de liquidez. Define únicamente criterios de selección (calificación crediticia, flujo en dólares, vencimiento y TIR verificada en broker).\n"
        "     * Prohibido establecer disparadores automáticos (ej. 'si Riesgo País llega a 950 pb rotar todo a ONs' o 'si VIX > 20 evitar toda empresa con deuda'); trata esos niveles solo como *señales de monitoreo*.\n"
        "     * Rendimiento real del Plazo Fijo: aclara que comparar la TNA actual contra la inflación del último mes publicado es una referencia *ex-post* y no garantiza un rendimiento real positivo futuro.\n"
        "     * Bandas de asignación RF/RV: aclara explícitamente que las proporciones por perfil son *orientativas de referencia* según tolerancia al riesgo y horizonte temporal, no fórmulas matemáticas derivadas de un solo indicador.\n"
        "4. AUDITORÍA DE RENTA VARIABLE:\n"
        "   - Separa calidad de negocio de precio de compra usando Precio vs. Target Price (Upside %), PEG, EV/EBITDA, FCF Yield, Deuda/Patrimonio y liquidez diaria (alertando sobre iliquidez en Panel General).\n\n"
        "--- DATOS REALES DE MERCADO (SOLO INTERPRETAR, NO INVENTAR) ---\n"
        "1. MACRO ARGENTINA:\n"
        f"- Merval: USD {m_arg.get('merval_usd',{}).get('valor','N/D')} | Bono AL30: ${al30_val} (Var 1M: {al30_v1m_str})\n"
        f"- Dólar CCL: ${ccl if ccl else 'N/D'} (Var 1M: {ccl_v1m}% | Var 3M: {ccl_v3m}%) | Brecha CCL vs Oficial: {brecha}\n"
        f"- Reservas Brutas BCRA (al {res_fecha}): USD {m_arg.get('reservas','N/D')} M (Var 30d: {res_v30_m} M / {res_v30_pct}%)\n"
        f"- Riesgo País (al {rp_fecha}): {rp_act} pb [{rp_tend}] | Var 7D: {rp_7d_str} | Var 15D: {rp_15d_str} | Var 1M: {rp_1m_str} | Var 6M: {rp_6m_str}\n"
        f"- Tasas Pesos: TAMAR {tamar}% | BADLAR {badlar}% | Plazo Fijo 30D TNA {tna}% ({f'{tem:.2f}%' if tem else 'N/D'} mensual) vs Inflación Mensual (al {inf_fecha}): {inf}% -> Rendimiento Real PF: {f'{rend_real:.2f}%' if rend_real else 'N/D'}\n"
        f"- Actividad Económica EMAE (al {emae_fecha}): {m_arg.get('emae_ultimo','N/D')}\n\n"
        "2. MACRO GLOBAL:\n"
        f"- Bono EE.UU 10Y: {g('Bono 10Y EE.UU (%)')}% (1M: {g('Bono 10Y EE.UU (%)', 'var_1m')}% | 6M: {g('Bono 10Y EE.UU (%)', 'var_6m')}%) | DXY: {g('DXY (Índice Dólar)')} (1M: {g('DXY (Índice Dólar)', 'var_1m')}%)\n"
        f"- Oro: USD {g('Oro (Refugio)')} (1M: {g('Oro (Refugio)', 'var_1m')}% | 6M: {g('Oro (Refugio)', 'var_6m')}%) | VIX: {g('VIX (Miedo)')}\n"
        f"- Índices (1M / 6M / 12M): S&P 500 ({g('S&P 500 (Global)', 'var_1m')}% / {g('S&P 500 (Global)', 'var_6m')}% / {g('S&P 500 (Global)', 'var_1y')}%) | Nasdaq ({g('Nasdaq (Tech)', 'var_1m')}% / {g('Nasdaq (Tech)', 'var_6m')}% / {g('Nasdaq (Tech)', 'var_1y')}%)\n\n"
    )
    if ev:
        p += "3. AGENDA ECONÓMICA EE.UU. ESTA SEMANA:\n"
        for e in ev[:4]: p += f"- {e['Evento']} ({e['Fecha/Hora']}): Estado {e.get('Actual_Raw','Pendiente')} vs Proy {e['Proyección']}\n"

    if gics:
        p += "\n4. FORTALEZA SECTORIAL EE.UU. (GICS):\n"
        for s in gics[:6]:
            p += f"- {s['Sector']} ({s['ETF']}): Puntaje {s['Score']}/100 | 1M: {s['1M (%)']:+.2f}% | 6M: {s['6M (%)']:+.2f}% | 12M: {s['12M (%)']:+.2f}%\n"

    p += "\n5. EMPRESAS LÍDERES (Precio vs Target, PEG, Múltiplos y Generación de Caja; en bancos se prioriza P/BV, ROE y P/E):\n"
    for pais, lista_v in [("USA", val.get("USA", [])), ("ARG", val.get("ARG", []))]:
        for v in lista_v:
            if "Financiero" in str(v.get("Sector", "")):
                p += f"- {pais} {v['Activo']} ({v['Sector']}): Precio {v.get('Precio','N/D')} | Target {v.get('Target','N/D')} (Upside {v.get('Upside','N/D')}) | P/E {v['P/E']} | Fwd P/E {v.get('Fwd P/E','N/D')} | P/BV {v.get('P/BV','N/D')} | ROE {v['ROE (%)']}\n"
            else:
                p += f"- {pais} {v['Activo']} ({v['Sector']}): Precio {v.get('Precio','N/D')} | Target {v.get('Target','N/D')} (Upside {v.get('Upside','N/D')}) | PEG {v.get('PEG','N/D')} | P/E {v['P/E']} | Fwd P/E {v.get('Fwd P/E','N/D')} | P/BV {v.get('P/BV','N/D')} | EV/EBITDA {v.get('EV/EBITDA','N/D')} | FCF Yield {v.get('FCF Yield','N/D')} | Deuda/Patr {v.get('Debt/Eq','N/D')} | ROE {v['ROE (%)']}\n"
        
    p += "\n6. UNIVERSO LOCAL MERVAL (Liquidez diaria en ARS y USD + Múltiplos Contables):\n"
    ti = [m for m in dm if (isinstance(m['RSI'], (int, float)) and m['RSI'] < 38) or (isinstance(m['P/BV'], (int, float)) and m['P/BV'] < 1)][:10]
    for m in ti:
        pe_str = f"{m['P/E']}" if m.get('P/E') is not None else "N/D"
        p += f"- {m['Ticker']} ({m['Panel']}): Precio ${m.get('Precio (ARS)','N/D')} | Var 1M USD: {m.get('Var_1M_USD', 'N/D')}% | P/E {pe_str} | P/BV {m['P/BV']} | Vol. diario: ${m.get('Vol. 20d (M ARS)','N/D')} M ARS (USD {m.get('Vol. 20d (K USD)','N/D')} K) | {m['Lectura']}\n"

    p += "\n7. SEGMENTOS DE RENTA FIJA ARGENTINA (OPCIÓN B - CRITERIOS POR SEGMENTO; SIN TIR/VTF/RATING EN VIVO):\n"
    p += "  * Pesos - Lecaps / Boncaps: Sin VTF ni TIR en vivo validados. Recomendar únicamente por *criterio de plazo y tasa neta* comparada contra inflación esperada y CCL.\n"
    p += "  * Pesos - Bonos CER: Cobertura ante inflación (verificar TIR real y duration antes de operar).\n"
    if rf_arg and rf_arg.get("dolares"):
        sob_only = [item for item in rf_arg["dolares"] if "ON " not in item.get("Segmento", "")]
        if sob_only:
            p += "  * Dólares - Soberanos (precios de referencia data912.com, sin TIR ni duration en vivo):\n"
            for item in sob_only:
                p += f"    - {item['Ticker']} ({item['Segmento']}): {item['Moneda']} {item['Precio']} | Var Día: {item['Var. Día (%)']:+.2f}%\n"
    p += "  * Dólares - ONs Corporativas: Sin vencimiento, cupón ni calificación crediticia en vivo. Indicar únicamente *criterios de selección* (emisor, rating, flujo en USD y vencimiento).\n"

    p += (
        "\n--- ESTRUCTURA OBLIGATORIA DE TU INFORME ---\n"
        "### 1. Diagnóstico Macroeconómico y de Tasas (Argentina y Global)\n"
        "### 2. Veredicto Central: Renta Fija vs. Renta Variable\n"
        "### 3. Estrategia Detallada por Perfil y Moneda (Pesos y Dólares)\n"
        "Presenta una tabla o bloque claro para cada uno de los 3 perfiles (**Conservador**, **Moderado** y **Agresivo**), "
        "separando explícitamente **Cartera en Pesos (ARS)** y **Cartera en Dólares (USD)**, indicando proporciones orientativas entre Renta Fija y Renta Variable y los instrumentos concretos recomendados (Lecaps, Boncaps, CER, Bonares AL30/AL35, Globales GD30/GD35, ONs o Acciones/CEDEARs) con su justificación fundamental.\n"
        "### 4. Auditoría Fundamental de Renta Variable (Sectores y Acciones)\n"
        "### 5. Variables Críticas a Monitorear (solo señales de seguimiento, no disparadores automáticos)\n"
        "### 6. Limitaciones y Trazabilidad de Datos\n"
        "Incluye un cierre breve listando las fuentes/fechas de corte usadas (BCRA, ArgentinaDatos, DolarAPI, Data912, yfinance) "
        "y aclarando explícitamente qué datos NO están disponibles en vivo (TIR, duration, vencimiento y rating crediticio de bonos/ONs; "
        "morosidad y capital regulatorio bancario; fecha de consenso de Target Prices)."
    )

    texto_ia, info_modelo = _ejecutar_gemini_resiliente(p)
    return texto_ia, info_modelo, p

def generar_analisis_ia_fundamental(m_arg, m_int, gics):
    try:
        rf_arg = obtener_renta_fija_argentina()
        texto_ia, info_modelo, prompt_completo = _generar_informe_cached(m_arg, m_int, gics, rf_arg)

        if texto_ia:
            return {
                "modo": "ia_auto",
                "contenido": texto_ia,
                "modelo": info_modelo,
                "prompt": prompt_completo
            }
        else:
            _generar_informe_cached.clear()
            return {
                "modo": "fallback_prompt",
                "contenido": prompt_completo,
                "motivo": info_modelo,
                "prompt": prompt_completo
            }
    except Exception as e:
        return {
            "modo": "error",
            "contenido": f"Error al compilar el informe: {e}",
            "motivo": str(e),
            "prompt": ""
        }
