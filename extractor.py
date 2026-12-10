import re
import time
import requests
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as curl_requests
    HAS_CURL_CFFI = True
except ImportError:
    HAS_CURL_CFFI = False

SEC_HEADERS = {
    "User-Agent": "SmartInvestResearch/1.0 (contact@smartinvest-app.org)",
    "Accept-Encoding": "gzip, deflate"
}

WEB_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9"
}

def _crear_sesion_yahoo():
    """Crea una sesión con huella de navegador real (Chrome) para evitar bloqueos 401/429."""
    if HAS_CURL_CFFI:
        try:
            return curl_requests.Session(impersonate="chrome")
        except Exception:
            pass
    s = requests.Session()
    s.headers.update(WEB_HEADERS)
    return s

def _obtener_info_resiliente(ticker, sesion, yahoo_bloqueado):
    """Obtiene accion.info con corte rápido si Yahoo ya devolvió 401/429 en la sesión."""
    accion = yf.Ticker(ticker, session=sesion)
    if yahoo_bloqueado:
        return accion, {}, sesion, True

    info = {}
    for intento in range(2):
        try:
            raw = accion.info
            if isinstance(raw, dict) and len(raw) > 5 and (
                raw.get('longName') or raw.get('shortName') or
                raw.get('currentPrice') or raw.get('regularMarketPrice')
            ):
                info = raw
                return accion, info, sesion, False
        except Exception:
            pass
        if intento == 0:
            time.sleep(0.5)
            sesion = _crear_sesion_yahoo()
            accion = yf.Ticker(ticker, session=sesion)

    # Si tras 2 intentos falla en el primer ticker, marcar Yahoo info como bloqueado para no perder 45s
    return accion, {}, sesion, True

def _parse_num_finviz(val_str):
    if not val_str or val_str in ("-", "N/A"):
        return None
    s = val_str.strip().replace(",", "").replace("$", "")
    mult = 1.0
    if s.endswith("%"):
        s = s[:-1]
        mult = 0.01
    elif s.endswith("B"):
        s = s[:-1]
        mult = 1e9
    elif s.endswith("M"):
        s = s[:-1]
        mult = 1e6
    elif s.endswith("K"):
        s = s[:-1]
        mult = 1e3
    try:
        return float(s) * mult
    except Exception:
        return None

def _obtener_respaldo_finviz(ticker):
    """Capa 2: Extrae métricas de analistas y valuación futura desde Finviz sin API key."""
    t_clean = ticker.replace(".BA", "").replace("-", ".")
    url = f"https://finviz.com/quote.ashx?t={t_clean}"
    try:
        if HAS_CURL_CFFI:
            r = curl_requests.get(url, impersonate="chrome", timeout=10)
        else:
            r = requests.get(url, headers=WEB_HEADERS, timeout=10)
        if r.status_code != 200:
            return None

        soup = BeautifulSoup(r.text, "lxml")
        datos = {}

        # Nombre empresa y sitio web oficial
        title_link = soup.select_one("a.tab-link[href^='http']") or soup.select_one("h2.quote-header_ticker-wrapper_company a")
        if title_link:
            datos["empresa"] = title_link.get_text(strip=True)
            href = title_link.get("href", "")
            if href.startswith("http"):
                datos["website"] = href
        else:
            h2 = soup.select_one("h2.quote-header_ticker-wrapper_company")
            if h2:
                datos["empresa"] = h2.get_text(strip=True)

        # Tabla snapshot de ratios
        tabla = soup.find("table", class_="snapshot-table2")
        if not tabla:
            return datos if datos else None

        celdas = [td.get_text(strip=True) for td in tabla.find_all("td")]
        kv = {}
        for i in range(0, len(celdas) - 1, 2):
            kv[celdas[i]] = celdas[i + 1]

        datos["marketCap"] = _parse_num_finviz(kv.get("Market Cap"))
        datos["per"] = _parse_num_finviz(kv.get("P/E"))
        datos["forwardPE"] = _parse_num_finviz(kv.get("Forward P/E"))
        datos["pegRatio"] = _parse_num_finviz(kv.get("PEG"))
        datos["evEbitda"] = _parse_num_finviz(kv.get("EV/EBITDA"))
        datos["targetPrice"] = _parse_num_finviz(kv.get("Target Price"))
        datos["recom"] = _parse_num_finviz(kv.get("Recom"))
        datos["payoutRatio"] = _parse_num_finviz(kv.get("Payout"))
        datos["shortInterest"] = _parse_num_finviz(kv.get("Short Float"))
        datos["grossMargin"] = _parse_num_finviz(kv.get("Gross Margin"))
        datos["opMargin"] = _parse_num_finviz(kv.get("Oper. Margin"))
        datos["profitMargin"] = _parse_num_finviz(kv.get("Profit Margin"))
        datos["roe"] = _parse_num_finviz(kv.get("ROE"))
        datos["roa"] = _parse_num_finviz(kv.get("ROA"))
        datos["roic"] = _parse_num_finviz(kv.get("ROI"))
        datos["debtEq"] = _parse_num_finviz(kv.get("Debt/Eq"))
        datos["currRatio"] = _parse_num_finviz(kv.get("Current Ratio"))
        datos["quickRatio"] = _parse_num_finviz(kv.get("Quick Ratio"))
        datos["beta"] = _parse_num_finviz(kv.get("Beta"))

        div_raw = kv.get("Dividend %") or kv.get("Dividend TTM")
        if div_raw and "%" in div_raw:
            m_pct = re.search(r"([\d\.]+)%", div_raw)
            if m_pct:
                datos["divYield"] = float(m_pct.group(1)) / 100.0

        return datos
    except Exception:
        return None

@st.cache_data(ttl=86400)
def _cargar_mapa_cik_sec():
    """Descarga el directorio oficial Ticker -> CIK de la SEC (EE.UU.)."""
    try:
        r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=SEC_HEADERS, timeout=10)
        if r.status_code == 200:
            data = r.json()
            mapa = {}
            for item in data.values():
                t = str(item.get("ticker", "")).upper().strip()
                cik = str(item.get("cik_str", "")).zfill(10)
                if t and cik:
                    mapa[t] = {
                        "cik": cik,
                        "title": item.get("title", t)
                    }
            return mapa
    except Exception:
        pass
    return {}

def _extraer_serie_anual_sec(facts_gaap, tags):
    """Extrae serie anual (10-K / 20-F / 40-F) y detecta automáticamente la unidad monetaria."""
    for tag in tags:
        nodo = facts_gaap.get(tag)
        if not nodo:
            continue
        units = nodo.get("units", {})
        moneda_detectada = None
        valores = None
        for u_key in units.keys():
            if u_key in ("USD", "BRL", "CNY", "JPY", "EUR", "GBP", "CAD", "ARS", "MXN", "CHF", "KRW", "TWD"):
                moneda_detectada = u_key
                valores = units[u_key]
                break
        if valores is None:
            valores = units.get("shares") or next(iter(units.values()), None)
        if not valores:
            continue

        anuales = {}
        for v in valores:
            form = str(v.get("form", ""))
            fp = str(v.get("fp", ""))
            val = v.get("val")
            end = str(v.get("end", ""))
            start = str(v.get("start", ""))
            if val is None or not end:
                continue
            if form in ("10-K", "20-F", "40-F") and fp == "FY":
                if start:
                    try:
                        dias = (pd.to_datetime(end) - pd.to_datetime(start)).days
                        if dias < 300:
                            continue
                    except Exception:
                        pass
                yr = end[:4]
                anuales[yr] = float(val)
        if anuales:
            ordenados = sorted(anuales.items(), key=lambda x: x[0], reverse=True)
            serie = pd.Series([x[1] for x in ordenados], index=[x[0] for x in ordenados])
            return serie, moneda_detectada
    return None, None

def _obtener_respaldo_sec_edgar(ticker):
    """Capa 3: Extrae datos contables oficiales desde SEC EDGAR + moneda real de reporte."""
    ticker_limpio = ticker.replace(".BA", "").replace("-", ".")
    mapa = _cargar_mapa_cik_sec()
    meta = mapa.get(ticker_limpio) or mapa.get(ticker)
    if not meta:
        return None
    try:
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{meta['cik']}.json"
        r = requests.get(url, headers=SEC_HEADERS, timeout=12)
        if r.status_code != 200:
            return None
        facts = r.json().get("facts", {})
        gaap = facts.get("us-gaap") or facts.get("ifrs-full") or {}
        if not gaap:
            return None

        rev_s, m_rev = _extraer_serie_anual_sec(gaap, [
            "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "Revenue"
        ])
        gp_s, _ = _extraer_serie_anual_sec(gaap, ["GrossProfit"])
        ebit_s, _ = _extraer_serie_anual_sec(gaap, ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"])
        ni_s, m_ni = _extraer_serie_anual_sec(gaap, ["NetIncomeLoss", "ProfitLoss"])
        ocf_s, _ = _extraer_serie_anual_sec(gaap, ["NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities"])
        capex_s, _ = _extraer_serie_anual_sec(gaap, ["PaymentsToAcquirePropertyPlantAndEquipment", "CapitalExpenditure"])
        eq_s, m_eq = _extraer_serie_anual_sec(gaap, ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "Equity"])
        assets_s, _ = _extraer_serie_anual_sec(gaap, ["Assets"])
        debt_s, _ = _extraer_serie_anual_sec(gaap, ["LongTermDebtNoncurrent", "LongTermDebt", "DebtCurrent"])
        cash_s, _ = _extraer_serie_anual_sec(gaap, ["CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents"])
        ca_s, _ = _extraer_serie_anual_sec(gaap, ["AssetsCurrent"])
        cl_s, _ = _extraer_serie_anual_sec(gaap, ["LiabilitiesCurrent"])
        shares_s, _ = _extraer_serie_anual_sec(gaap, ["CommonStockSharesOutstanding", "WeightedAverageNumberOfDilutedSharesOutstanding"])
        eps_s, _ = _extraer_serie_anual_sec(gaap, ["EarningsPerShareDiluted", "EarningsPerShareBasic"])

        moneda_sec = m_rev or m_ni or m_eq or "USD"

        fcf_s = None
        if ocf_s is not None and capex_s is not None:
            comunes = [c for c in ocf_s.index if c in capex_s.index]
            if comunes:
                fcf_s = pd.Series([float(ocf_s[c]) - abs(float(capex_s[c])) for c in comunes], index=comunes)

        return {
            "empresa": meta["title"],
            "moneda": moneda_sec,
            "rev_s": rev_s,
            "gp_s": gp_s,
            "ebit_s": ebit_s,
            "ni_s": ni_s,
            "ocf_s": ocf_s,
            "fcf_s": fcf_s,
            "eq_s": eq_s,
            "assets_s": assets_s,
            "debt_s": debt_s,
            "cash_s": cash_s,
            "ca_s": ca_s,
            "cl_s": cl_s,
            "shares_s": shares_s,
            "eps_s": eps_s
        }
    except Exception:
        return None

def _buscar_fila(df, candidatos):
    if df is None or df.empty:
        return None
    for nombre in candidatos:
        if nombre in df.index:
            s = pd.to_numeric(df.loc[nombre], errors='coerce').dropna()
            if not s.empty:
                return s
    return None

def _obtener_serie_ingresos(df_fin):
    rev_s = _buscar_fila(df_fin, ["Total Revenue", "Operating Revenue"])
    if rev_s is not None and not rev_s.empty:
        return rev_s
    gp_s = _buscar_fila(df_fin, ["Gross Profit"])
    cost_s = _buscar_fila(df_fin, ["Reconciled Cost Of Revenue", "Cost Of Revenue"])
    if gp_s is not None and cost_s is not None:
        fechas_comunes = [c for c in gp_s.index if c in cost_s.index]
        if fechas_comunes:
            return pd.Series([float(gp_s[c]) + float(cost_s[c]) for c in fechas_comunes], index=fechas_comunes)
    return None

def _obtener_serie_ocf(df_cf):
    ocf_s = _buscar_fila(df_cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
    if ocf_s is not None and not ocf_s.empty:
        return ocf_s
    fcf_s = _buscar_fila(df_cf, ["Free Cash Flow"])
    capex_s = _buscar_fila(df_cf, ["Capital Expenditure", "Capital Expenditures"])
    if fcf_s is not None and capex_s is not None:
        fechas_comunes = [c for c in fcf_s.index if c in capex_s.index]
        if fechas_comunes:
            return pd.Series([float(fcf_s[c]) + abs(float(capex_s[c])) for c in fechas_comunes], index=fechas_comunes)
    return None

def _obtener_serie_fcf(df_cf):
    fcf_s = _buscar_fila(df_cf, ["Free Cash Flow"])
    if fcf_s is not None and not fcf_s.empty:
        return fcf_s
    ocf_s = _buscar_fila(df_cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
    capex_s = _buscar_fila(df_cf, ["Capital Expenditure", "Capital Expenditures"])
    if ocf_s is not None and capex_s is not None:
        fechas_comunes = [c for c in ocf_s.index if c in capex_s.index]
        if fechas_comunes:
            return pd.Series([float(ocf_s[c]) - abs(float(capex_s[c])) for c in fechas_comunes], index=fechas_comunes)
    return None

def _calcular_cagr(serie_anual):
    if serie_anual is None or len(serie_anual) < 2:
        return None
    s = serie_anual.dropna()
    if len(s) < 2:
        return None
    v_final = float(s.iloc[0])
    v_inicial = float(s.iloc[-1])
    n_periodos = len(s) - 1
    if v_inicial > 0 and v_final > 0 and n_periodos > 0:
        return (v_final / v_inicial) ** (1.0 / n_periodos) - 1.0
    return None

def _obtener_fx_rate(moneda_origen, moneda_destino, cache_fx, sesion):
    if not moneda_origen or not moneda_destino or moneda_origen == moneda_destino:
        return 1.0
    par = f"{moneda_origen}{moneda_destino}=X"
    if par in cache_fx:
        return cache_fx[par]
    try:
        hist_fx = yf.Ticker(par, session=sesion).history(period="5d")['Close'].dropna()
        if not hist_fx.empty:
            rate = float(hist_fx.iloc[-1])
            if rate > 0:
                cache_fx[par] = rate
                return rate
    except Exception:
        pass
    cache_fx[par] = 1.0
    return 1.0

def _calcular_div_yield_fiel(accion, info, p_actual, finviz_data):
    if not p_actual or p_actual <= 0:
        return None
    div_rate = info.get('dividendRate')
    if div_rate is not None and not pd.isna(div_rate) and float(div_rate) > 0:
        dy = float(div_rate) / p_actual
        if 0 < dy < 0.35:
            return dy
    try:
        divs = accion.dividends
        if divs is not None and not divs.empty:
            cutoff = divs.index.max() - pd.Timedelta(days=366)
            div_12m = float(divs[divs.index >= cutoff].sum())
            if div_12m > 0:
                dy = div_12m / p_actual
                if 0 < dy < 0.35:
                    return dy
    except Exception:
        pass
    if finviz_data and finviz_data.get("divYield") is not None:
        return finviz_data["divYield"]
    raw_dy = info.get('dividendYield')
    if raw_dy is not None and not pd.isna(raw_dy):
        val = float(raw_dy)
        if val > 0.35:
            val = val / 100.0
        return val if 0 <= val < 0.35 else None
    return 0.0 if raw_dy == 0 else None

@st.cache_data(ttl=21600)
def _descargar_datos_cached(lista_tickers, _schema_version="v11_cascada_yahoo_finviz_sec"):
    datos_fundamentales = []
    datos_tecnicos = []
    datos_revenue = []
    datos_eps = []
    analisis_completo = {}
    fechas_headers = []
    cache_fx = {}
    datos_completos_ok = 0

    sesion = _crear_sesion_yahoo()
    yahoo_bloqueado = False

    retornos_spy = None
    try:
        hist_spy = yf.Ticker("SPY", session=sesion).history(period="1y")['Close']
        if len(hist_spy) > 60:
            retornos_spy = hist_spy.pct_change().dropna()
    except Exception:
        pass

    for idx_t, ticker in enumerate(lista_tickers):
        if idx_t > 0:
            time.sleep(0.30)

        accion, info, sesion, yahoo_bloqueado = _obtener_info_resiliente(ticker, sesion, yahoo_bloqueado)
        yahoo_ok = isinstance(info, dict) and len(info) > 5

        try:
            hist = accion.history(period="max")
        except Exception:
            hist = pd.DataFrame()

        p_actual = info.get('currentPrice') or info.get('regularMarketPrice') or info.get('previousClose')
        if (not p_actual or pd.isna(p_actual)) and not hist.empty:
            p_actual = float(hist['Close'].iloc[-1])

        if not p_actual or pd.isna(p_actual):
            continue

        # Capa 2: Finviz si Yahoo info vino bloqueado o incompleto
        finviz_data = None
        if not yahoo_ok or info.get('targetMeanPrice') is None or info.get('forwardPE') is None:
            finviz_data = _obtener_respaldo_finviz(ticker)

        if yahoo_ok or (finviz_data and len(finviz_data) > 3):
            datos_completos_ok += 1

        # Estados financieros Yahoo (solo consultar si no está bloqueado el crumb)
        df_q = pd.DataFrame()
        df_bs = pd.DataFrame()
        df_cf = pd.DataFrame()
        df_y = pd.DataFrame()
        df_bs_y = pd.DataFrame()
        df_cf_y = pd.DataFrame()

        if not yahoo_bloqueado:
            try: df_q = accion.quarterly_financials
            except Exception: pass
            try: df_bs = accion.quarterly_balance_sheet
            except Exception: pass
            try: df_cf = accion.quarterly_cashflow
            except Exception: pass
            try: df_y = accion.financials
            except Exception: pass
            try: df_bs_y = accion.balance_sheet
            except Exception: pass
            try: df_cf_y = accion.cashflow
            except Exception: pass

        # Capa 3: SEC EDGAR si Yahoo no entregó estados financieros
        sec_data = None
        if (df_q is None or df_q.empty) and (df_y is None or df_y.empty):
            sec_data = _obtener_respaldo_sec_edgar(ticker)

        # Detección de moneda real de los estados financieros (Yahoo -> SEC -> Default)
        trade_curr = info.get('currency') or ('ARS' if ticker.endswith('.BA') else 'USD')
        fin_curr = info.get('financialCurrency') or (sec_data.get("moneda") if sec_data else None) or ('USD' if ticker.endswith('.BA') else trade_curr)
        fx_fin_to_trade = _obtener_fx_rate(fin_curr, trade_curr, cache_fx, sesion)

        # --- SERIES TRIMESTRALES CON RESPALDO ANUAL Y SEC EDGAR ---
        rev_s_ttm = _obtener_serie_ingresos(df_q)
        gp_s_ttm = _buscar_fila(df_q, ["Gross Profit"])
        ebit_s_ttm = _buscar_fila(df_q, ["Operating Income", "EBIT"])
        int_s_ttm = _buscar_fila(df_q, ["Interest Expense", "Interest Expense Non Operating"])
        tax_s_ttm = _buscar_fila(df_q, ["Tax Provision"])
        pretax_s_ttm = _buscar_fila(df_q, ["Pretax Income"])
        ebitda_s_ttm = _buscar_fila(df_q, ["EBITDA", "Normalized EBITDA"])
        ni_s_ttm = _buscar_fila(df_q, ["Net Income", "Net Income Common Stockholders"])
        eps_s_ttm = _buscar_fila(df_q, ["Basic EPS", "Diluted EPS", "BasicEps"])

        ocf_s_ttm = _obtener_serie_ocf(df_cf)
        fcf_s_ttm = _obtener_serie_fcf(df_cf)
        ocf_y_s = _obtener_serie_ocf(df_cf_y)
        fcf_y_s = _obtener_serie_fcf(df_cf_y)

        rev_ttm = float(rev_s_ttm.head(4).sum()) if rev_s_ttm is not None and len(rev_s_ttm) >= 1 else None
        if rev_ttm is None:
            rev_y_tmp = _obtener_serie_ingresos(df_y)
            if rev_y_tmp is not None and not rev_y_tmp.empty:
                rev_ttm = float(rev_y_tmp.iloc[0])
            elif sec_data and sec_data.get("rev_s") is not None:
                rev_ttm = float(sec_data["rev_s"].iloc[0])

        gp_ttm = float(gp_s_ttm.head(4).sum()) if gp_s_ttm is not None and len(gp_s_ttm) >= 1 else None
        if gp_ttm is None and sec_data and sec_data.get("gp_s") is not None:
            gp_ttm = float(sec_data["gp_s"].iloc[0])

        ebit_ttm = float(ebit_s_ttm.head(4).sum()) if ebit_s_ttm is not None and len(ebit_s_ttm) >= 1 else None
        if ebit_ttm is None:
            ebit_y_tmp = _buscar_fila(df_y, ["Operating Income", "EBIT"])
            if ebit_y_tmp is not None and not ebit_y_tmp.empty:
                ebit_ttm = float(ebit_y_tmp.iloc[0])
            elif sec_data and sec_data.get("ebit_s") is not None:
                ebit_ttm = float(sec_data["ebit_s"].iloc[0])

        int_ttm = abs(float(int_s_ttm.head(4).sum())) if int_s_ttm is not None and len(int_s_ttm) >= 1 else None
        tax_ttm = float(tax_s_ttm.head(4).sum()) if tax_s_ttm is not None and len(tax_s_ttm) >= 1 else None
        pretax_ttm = float(pretax_s_ttm.head(4).sum()) if pretax_s_ttm is not None and len(pretax_s_ttm) >= 1 else None
        ebitda_ttm = float(ebitda_s_ttm.head(4).sum()) if ebitda_s_ttm is not None and len(ebitda_s_ttm) >= 1 else None

        ni_ttm = float(ni_s_ttm.head(4).sum()) if ni_s_ttm is not None and len(ni_s_ttm) >= 1 else None
        if ni_ttm is None:
            ni_y_tmp = _buscar_fila(df_y, ["Net Income", "Net Income Common Stockholders"])
            if ni_y_tmp is not None and not ni_y_tmp.empty:
                ni_ttm = float(ni_y_tmp.iloc[0])
            elif sec_data and sec_data.get("ni_s") is not None:
                ni_ttm = float(sec_data["ni_s"].iloc[0])

        eps_ttm = float(eps_s_ttm.head(4).sum()) if eps_s_ttm is not None and len(eps_s_ttm) >= 4 else None
        if eps_ttm is None and sec_data and sec_data.get("eps_s") is not None:
            eps_ttm = float(sec_data["eps_s"].iloc[0])

        ocf_ttm = float(ocf_s_ttm.head(4).sum()) if ocf_s_ttm is not None and len(ocf_s_ttm) >= 1 else None
        if ocf_ttm is None and ocf_y_s is not None and not ocf_y_s.empty:
            ocf_ttm = float(ocf_y_s.iloc[0])
        elif ocf_ttm is None and sec_data and sec_data.get("ocf_s") is not None:
            ocf_ttm = float(sec_data["ocf_s"].iloc[0])

        fcf_ttm = float(fcf_s_ttm.head(4).sum()) if fcf_s_ttm is not None and len(fcf_s_ttm) >= 1 else None
        if fcf_ttm is None and fcf_y_s is not None and not fcf_y_s.empty:
            fcf_ttm = float(fcf_y_s.iloc[0])
        elif fcf_ttm is None and sec_data and sec_data.get("fcf_s") is not None:
            fcf_ttm = float(sec_data["fcf_s"].iloc[0])

        # --- BALANCE TRIMESTRAL CON RESPALDO ANUAL Y SEC EDGAR ---
        bs_ref = df_bs if (df_bs is not None and not df_bs.empty) else df_bs_y
        eq_s = _buscar_fila(bs_ref, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"])
        assets_s = _buscar_fila(bs_ref, ["Total Assets"])
        debt_s = _buscar_fila(bs_ref, ["Total Debt", "Long Term Debt"])
        cash_s = _buscar_fila(bs_ref, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
        ca_s = _buscar_fila(bs_ref, ["Current Assets"])
        cl_s = _buscar_fila(bs_ref, ["Current Liabilities"])
        inv_s = _buscar_fila(bs_ref, ["Inventory"])
        shares_s = _buscar_fila(bs_ref, ["Ordinary Shares Number", "Share Issued"])

        equity = float(eq_s.iloc[0]) if eq_s is not None else (float(sec_data["eq_s"].iloc[0]) if sec_data and sec_data.get("eq_s") is not None else None)
        assets = float(assets_s.iloc[0]) if assets_s is not None else (float(sec_data["assets_s"].iloc[0]) if sec_data and sec_data.get("assets_s") is not None else None)
        debt = float(debt_s.iloc[0]) if debt_s is not None else (float(sec_data["debt_s"].iloc[0]) if sec_data and sec_data.get("debt_s") is not None else None)
        cash = float(cash_s.iloc[0]) if cash_s is not None else (float(sec_data["cash_s"].iloc[0]) if sec_data and sec_data.get("cash_s") is not None else 0.0)
        curr_assets = float(ca_s.iloc[0]) if ca_s is not None else (float(sec_data["ca_s"].iloc[0]) if sec_data and sec_data.get("ca_s") is not None else None)
        curr_liab = float(cl_s.iloc[0]) if cl_s is not None else (float(sec_data["cl_s"].iloc[0]) if sec_data and sec_data.get("cl_s") is not None else None)
        inventory = float(inv_s.iloc[0]) if inv_s is not None else 0.0
        shares = float(shares_s.iloc[0]) if shares_s is not None else (float(sec_data["shares_s"].iloc[0]) if sec_data and sec_data.get("shares_s") is not None else None)

        # --- CÁLCULOS DE CALIDAD, CAJA Y SOLVENCIA ---
        tax_rate = 0.21
        if tax_ttm is not None and pretax_ttm and pretax_ttm > 0:
            tr_calc = tax_ttm / pretax_ttm
            if 0 <= tr_calc <= 0.50:
                tax_rate = tr_calc

        roic_val = None
        if ebit_ttm is not None and equity is not None:
            nopat = ebit_ttm * (1.0 - tax_rate)
            inv_capital = equity + (debt or 0.0) - cash
            if inv_capital > 0:
                roic_val = nopat / inv_capital
        if roic_val is None and finviz_data and finviz_data.get("roic") is not None:
            roic_val = finviz_data["roic"]

        tendencia_roic = "-"
        try:
            ebit_y = _buscar_fila(df_y, ["Operating Income", "EBIT"])
            if ebit_y is None and sec_data: ebit_y = sec_data.get("ebit_s")
            eq_y = _buscar_fila(df_bs_y, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"])
            if eq_y is None and sec_data: eq_y = sec_data.get("eq_s")
            debt_y = _buscar_fila(df_bs_y, ["Total Debt", "Long Term Debt"])
            if debt_y is None and sec_data: debt_y = sec_data.get("debt_s")
            cash_y = _buscar_fila(df_bs_y, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
            if cash_y is None and sec_data: cash_y = sec_data.get("cash_s")

            if ebit_y is not None and eq_y is not None:
                fechas_comunes = [c for c in ebit_y.index if c in eq_y.index]
                if len(fechas_comunes) >= 2:
                    roics_hist = []
                    for c in fechas_comunes:
                        ic_c = float(eq_y[c]) + (float(debt_y[c]) if debt_y is not None and c in debt_y.index else 0.0) - (float(cash_y[c]) if cash_y is not None and c in cash_y.index else 0.0)
                        if ic_c > 0:
                            roics_hist.append((float(ebit_y[c]) * (1.0 - tax_rate)) / ic_c)
                    if len(roics_hist) >= 2:
                        diff_roic = roics_hist[0] - roics_hist[-1]
                        if diff_roic > 0.015:
                            tendencia_roic = "Expansión ▲"
                        elif diff_roic < -0.015:
                            tendencia_roic = "Deterioro ▼"
                        else:
                            tendencia_roic = "Estable ●"
        except Exception:
            pass

        op_margin = info.get('operatingMargins')
        if op_margin is None and ebit_ttm is not None and rev_ttm and rev_ttm > 0:
            op_margin = ebit_ttm / rev_ttm
        if op_margin is None and finviz_data and finviz_data.get("opMargin") is not None:
            op_margin = finviz_data["opMargin"]

        cash_conv = None
        if ocf_ttm is not None and ni_ttm and ni_ttm > 0:
            cash_conv = ocf_ttm / ni_ttm

        int_cov = None
        if ebit_ttm is not None and int_ttm and int_ttm > 0:
            int_cov = ebit_ttm / int_ttm

        net_debt_ebitda = None
        ebitda_ref = ebitda_ttm if (ebitda_ttm and ebitda_ttm > 0) else (info.get('ebitda') / fx_fin_to_trade if info.get('ebitda') and fx_fin_to_trade > 0 else None)
        if debt is not None and ebitda_ref and ebitda_ref > 0:
            net_debt = debt - cash
            net_debt_ebitda = net_debt / ebitda_ref

        dilucion_yoy = None
        shares_y = _buscar_fila(df_bs_y, ["Ordinary Shares Number", "Share Issued"])
        if shares_y is None and sec_data:
            shares_y = sec_data.get("shares_s")
        try:
            if shares_y is not None and len(shares_y) >= 2 and shares_y.iloc[1] > 0:
                dilucion_yoy = (float(shares_y.iloc[0]) / float(shares_y.iloc[1])) - 1.0
        except Exception:
            pass

        # --- CAGRs HISTÓRICOS CON RESPALDO ANUAL Y SEC EDGAR ---
        rev_y = _obtener_serie_ingresos(df_y)
        if rev_y is None and sec_data:
            rev_y = sec_data.get("rev_s")

        eps_y = _buscar_fila(df_y, ["Diluted EPS", "Basic EPS", "BasicEps"])
        if eps_y is None and sec_data:
            eps_y = sec_data.get("eps_s")
        if eps_y is None:
            ni_y = _buscar_fila(df_y, ["Net Income", "Net Income Common Stockholders"])
            if ni_y is None and sec_data:
                ni_y = sec_data.get("ni_s")
            if ni_y is not None:
                if shares_y is not None and not shares_y.empty:
                    fechas_eps = [c for c in ni_y.index if c in shares_y.index and shares_y[c] > 0]
                    if len(fechas_eps) >= 2:
                        eps_y = pd.Series([float(ni_y[c]) / float(shares_y[c]) for c in fechas_eps], index=fechas_eps)
                elif shares and shares > 0:
                    eps_y = ni_y / shares

        fcf_cagr_serie = fcf_y_s if (fcf_y_s is not None and not fcf_y_s.empty) else (sec_data.get("fcf_s") if sec_data else None)

        rev_cagr = _calcular_cagr(rev_y)
        eps_cagr = _calcular_cagr(eps_y)
        fcf_cagr = _calcular_cagr(fcf_cagr_serie)

        # --- MÉTRICAS DE MERCADO (YAHOO -> FINVIZ -> CÁLCULO DIRECTO) ---
        v_justo = info.get('targetMeanPrice') or (finviz_data.get("targetPrice") if finviz_data else None)
        upside = ((v_justo / p_actual) - 1) if p_actual and v_justo else None

        vol_prom = info.get('averageVolume')
        if not vol_prom and not hist.empty and 'Volume' in hist.columns:
            vol_prom = float(hist['Volume'].tail(20).mean())

        beta_val = info.get('beta') or (finviz_data.get("beta") if finviz_data else None)
        if beta_val is None and retornos_spy is not None and len(hist) > 60:
            try:
                ret_act = hist['Close'].tail(252).pct_change().dropna()
                df_align = pd.concat([ret_act, retornos_spy], axis=1, join='inner').dropna()
                if len(df_align) > 40:
                    cov = np.cov(df_align.iloc[:, 0], df_align.iloc[:, 1])[0][1]
                    var_m = np.var(df_align.iloc[:, 1])
                    if var_m > 0:
                        beta_val = round(float(cov / var_m), 2)
            except Exception:
                pass

        mcap = info.get('marketCap') or (finviz_data.get("marketCap") if finviz_data else None) or (shares * p_actual if shares and p_actual else None)

        per_val = info.get('trailingPE') or (finviz_data.get("per") if finviz_data else None)
        if per_val is None and ni_ttm and ni_ttm > 0 and mcap and mcap > 0:
            ni_ttm_trade = ni_ttm * fx_fin_to_trade
            per_val = mcap / ni_ttm_trade
        elif per_val is None and eps_ttm and eps_ttm > 0:
            eps_ttm_trade = eps_ttm * fx_fin_to_trade
            per_val = p_actual / eps_ttm_trade

        fwd_pe = info.get('forwardPE') or (finviz_data.get("forwardPE") if finviz_data else None)
        if fwd_pe is None and info.get('forwardEps') and float(info['forwardEps']) > 0:
            fwd_pe = p_actual / float(info['forwardEps'])

        peg_val = info.get('pegRatio') if info.get('pegRatio') is not None else info.get('trailingPegRatio')
        if peg_val is None and finviz_data:
            peg_val = finviz_data.get("pegRatio")

        ev_ebitda = info.get('enterpriseToEbitda') or (finviz_data.get("evEbitda") if finviz_data else None)
        consenso = info.get('recommendationMean') or (finviz_data.get("recom") if finviz_data else None)
        payout = info.get('payoutRatio') if info.get('payoutRatio') is not None else (finviz_data.get("payoutRatio") if finviz_data else None)
        short_int = info.get('shortPercentOfFloat') if info.get('shortPercentOfFloat') is not None else (finviz_data.get("shortInterest") if finviz_data else None)

        margen_neto = info.get('profitMargins')
        if margen_neto is None and ni_ttm is not None and rev_ttm and rev_ttm > 0:
            margen_neto = ni_ttm / rev_ttm
        if margen_neto is None and finviz_data:
            margen_neto = finviz_data.get("profitMargin")

        gross = info.get('grossProfits')
        rev = info.get('totalRevenue')
        gross_margin = (gross / rev) if (gross and rev and rev > 0) else None
        if gross_margin is None and gp_ttm is not None and rev_ttm and rev_ttm > 0:
            gross_margin = gp_ttm / rev_ttm
        if gross_margin is None and finviz_data:
            gross_margin = finviz_data.get("grossMargin")

        roe_val = info.get('returnOnEquity')
        if roe_val is None and ni_ttm is not None and equity and equity > 0:
            roe_val = ni_ttm / equity
        if roe_val is None and finviz_data:
            roe_val = finviz_data.get("roe")

        roa_val = info.get('returnOnAssets')
        if roa_val is None and ni_ttm is not None and assets and assets > 0:
            roa_val = ni_ttm / assets
        if roa_val is None and finviz_data:
            roa_val = finviz_data.get("roa")

        fcf_info = info.get('freeCashflow')
        if fcf_info is not None and not pd.isna(fcf_info):
            fcf_trade = float(fcf_info) * fx_fin_to_trade
        elif fcf_ttm is not None:
            fcf_trade = fcf_ttm * fx_fin_to_trade
        else:
            fcf_trade = None

        fcf_yield = (fcf_trade / mcap) if (fcf_trade is not None and mcap and mcap > 0) else None

        de_val = (info.get('debtToEquity') / 100) if info.get('debtToEquity') is not None else None
        if de_val is None and debt is not None and equity and equity > 0:
            de_val = debt / equity
        if de_val is None and finviz_data:
            de_val = finviz_data.get("debtEq")

        cr_val = info.get('currentRatio')
        if cr_val is None and curr_assets is not None and curr_liab and curr_liab > 0:
            cr_val = curr_assets / curr_liab
        if cr_val is None and finviz_data:
            cr_val = finviz_data.get("currRatio")

        qr_val = info.get('quickRatio')
        if qr_val is None and curr_assets is not None and curr_liab and curr_liab > 0:
            qr_val = (curr_assets - inventory) / curr_liab
        if qr_val is None and finviz_data:
            qr_val = finviz_data.get("quickRatio")

        div_yield_fiel = _calcular_div_yield_fiel(accion, info, p_actual, finviz_data)

        nombre_empresa = (
            info.get('longName') or
            (finviz_data.get("empresa") if finviz_data else None) or
            (sec_data.get("empresa") if sec_data else None) or
            ticker
        )
        website = info.get('website') or (finviz_data.get("website") if finviz_data else None)
        domain = None
        if website and isinstance(website, str):
            domain = website.split('//')[-1].split('/')[0].replace('www.', '')
        logo_url = f"https://www.google.com/s2/favicons?domain={domain}&sz=128" if domain else "https://www.google.com/s2/favicons?domain=finance.yahoo.com&sz=128"

        datos_fundamentales.append({
            "Ticker": ticker, "Empresa": nombre_empresa,
            "Precio": p_actual, "Fair Value (Target)": v_justo, "Upside (%)": upside,
            "Beta": beta_val, "Volumen Promedio": vol_prom,
            "PER": per_val, "Forward P/E": fwd_pe,
            "PEG Ratio": peg_val, "EV/EBITDA": ev_ebitda,
            "Consenso (1-5)": consenso,
            "ROIC (%)": roic_val, "Tendencia ROIC": tendencia_roic,
            "Gross Margin (%)": gross_margin, "Operating Margin (%)": op_margin, "Margen Neto (%)": margen_neto,
            "ROE (%)": roe_val, "ROA (%)": roa_val,
            "Cash Conversion": cash_conv, "FCF Yield (%)": fcf_yield, "Dilución Acciones (%)": dilucion_yoy,
            "Interest Coverage": int_cov, "Net Debt / EBITDA": net_debt_ebitda,
            "Debt/Equity": de_val, "Current Ratio": cr_val, "Quick Ratio": qr_val,
            "Revenue CAGR (%)": rev_cagr, "EPS CAGR (%)": eps_cagr, "FCF CAGR (%)": fcf_cagr,
            "Div Yield (%)": div_yield_fiel,
            "Payout Ratio (%)": payout, "Short Interest (%)": short_int
        })

        rsi_val, dist_sma, dist_ath, estado_rsi = None, None, None, "Neutral"
        try:
            if len(hist) >= 14:
                close_s = hist['Close']
                ath = close_s.max()
                dist_ath = ((p_actual / ath) - 1) * 100 if ath else None
                if len(hist) >= 200:
                    dist_sma = ((p_actual / close_s.rolling(window=200).mean().iloc[-1]) - 1) * 100
                
                delta = close_s.diff()
                gain = delta.where(delta > 0, 0).ewm(alpha=1/14, adjust=False).mean()
                loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
                if loss.iloc[-1] != 0:
                    rsi_val = 100 - (100 / (1 + (gain.iloc[-1] / loss.iloc[-1])))
                else:
                    rsi_val = 100 if gain.iloc[-1] > 0 else 50
                
                if rsi_val < 30: estado_rsi = "Oportunidad (Sobreventa)"
                elif rsi_val > 70: estado_rsi = "Eufórico (Sobrecompra)"
        except Exception:
            pass
        
        datos_tecnicos.append({"Ticker": ticker, "Dist. Máx Histórico": dist_ath, "RSI (14d)": rsi_val, "Estado RSI": estado_rsi, "Dist. Media 200d": dist_sma})

        icon_r, icon_e = '●', '●'
        try:
            if df_q is not None and not df_q.empty:
                if not fechas_headers:
                    for idx, d in enumerate(df_q.columns[:5][::-1]):
                        fechas_headers.append(f"Trim {5-idx}<br><small style='color:#888;'>{d.strftime('%m/%y')}</small>")

                if rev_s_ttm is not None and not rev_s_ttm.empty:
                    rev_s = rev_s_ttm.head(5).iloc[::-1]
                    fila_r = {"Ticker": ticker}
                    for i, v in enumerate(rev_s):
                        if i < len(fechas_headers): fila_r[fechas_headers[i]] = float(v) * fx_fin_to_trade
                    if len(rev_s) == 5 and rev_s.iloc[0] != 0:
                        r_growth = (rev_s.iloc[-1] - rev_s.iloc[0]) / abs(rev_s.iloc[0])
                        icon_r = '<span style="color:#2ecca6;">▲</span>' if r_growth > 0.05 else '<span style="color:#ff6b6b;">▼</span>' if r_growth < -0.05 else '<span style="color:#ffd54f;">●</span>'
                    fila_r["Tendencia"] = icon_r
                    datos_revenue.append(fila_r)

                eps_s = _buscar_fila(df_q, ["Basic EPS", "Diluted EPS", "BasicEps"])
                if eps_s is None and ni_s_ttm is not None:
                    acciones_ref = shares or (info.get('sharesOutstanding'))
                    if acciones_ref and acciones_ref > 0:
                        eps_s = ni_s_ttm / acciones_ref

                if eps_s is not None and not eps_s.empty:
                    eps_s = eps_s.head(5).iloc[::-1]
                    fila_e = {"Ticker": ticker}
                    for i, v in enumerate(eps_s):
                        if i < len(fechas_headers): fila_e[fechas_headers[i]] = float(v) * fx_fin_to_trade
                    if len(eps_s) == 5 and eps_s.iloc[0] != 0:
                        e_growth = (eps_s.iloc[-1] - eps_s.iloc[0]) / abs(eps_s.iloc[0])
                        icon_e = '<span style="color:#2ecca6;">▲</span>' if e_growth > 0.05 else '<span style="color:#ff6b6b;">▼</span>' if e_growth < -0.05 else '<span style="color:#ffd54f;">●</span>'
                    fila_e["Tendencia"] = icon_e
                    datos_eps.append(fila_e)
        except Exception:
            pass

        analisis_completo[ticker] = {
            "nombre": nombre_empresa, "rev_t": icon_r, "eps_t": icon_e,
            "net_margin": margen_neto if margen_neto is not None else -1, "upside_val": upside,
            "beta_val": beta_val if beta_val is not None else 99, "rsi_val": rsi_val, "dist_sma": dist_sma,
            "logo_url": logo_url
        }

    return datos_fundamentales, datos_tecnicos, datos_revenue, datos_eps, analisis_completo, datos_completos_ok

def descargar_datos_mercado(lista_tickers):
    """Wrapper inteligente: evita envenenar el caché si ninguna fuente entregó datos completos."""
    res = _descargar_datos_cached(lista_tickers)
    datos_fundamentales, datos_tecnicos, datos_revenue, datos_eps, analisis_completo, datos_completos_ok = res
    if len(lista_tickers) > 0 and datos_completos_ok == 0:
        _descargar_datos_cached.clear()
    return datos_fundamentales, datos_tecnicos, datos_revenue, datos_eps, analisis_completo
