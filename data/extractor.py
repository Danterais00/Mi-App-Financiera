import time
import re
import html
import requests
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st
from data.universo_byma import obtener_cotizaciones_byma_cedears, calcular_metricas_cedear_local

try:
    from curl_cffi import requests as curl_requests
    HAS_CURL_CFFI = True
except ImportError:
    HAS_CURL_CFFI = False

SEC_HEADERS = {
    "User-Agent": "SmartInvestResearch/1.0 (contact@smartinvest-app.org)",
    "Accept-Encoding": "gzip, deflate"
}

DOMINIOS_CONOCIDOS = {
    "AAPL": "apple.com", "MSFT": "microsoft.com", "NVDA": "nvidia.com",
    "GOOGL": "abc.xyz", "GOOG": "abc.xyz", "AMZN": "amazon.com",
    "META": "meta.com", "TSLA": "tesla.com", "MELI": "mercadolibre.com",
    "AMD": "amd.com", "AVGO": "broadcom.com", "QCOM": "qualcomm.com",
    "INTC": "intel.com", "TSM": "tsmc.com", "ASML": "asml.com",
    "ORCL": "oracle.com", "CRM": "salesforce.com", "ADBE": "adobe.com",
    "NFLX": "netflix.com", "DIS": "thewaltdisneycompany.com", "UBER": "uber.com",
    "GLOB": "globant.com", "PLTR": "palantir.com", "VIST": "vistaenergy.com",
    "YPF": "ypf.com", "YPFD.BA": "ypf.com", "PBR": "petrobras.com.br",
    "XOM": "exxonmobil.com", "CVX": "chevron.com", "BP": "bp.com",
    "SHEL": "shell.com", "SLB": "slb.com", "OXY": "oxy.com",
    "ET": "energytransfer.com", "TEN": "tenaris.com", "PAM": "pampaenergia.com",
    "PAMP.BA": "pampaenergia.com", "TGS": "tgs.com.ar", "TGSU2.BA": "tgs.com.ar",
    "JPM": "jpmorganchase.com", "BAC": "bankofamerica.com", "WFC": "wellsfargo.com",
    "C": "citigroup.com", "GS": "goldmansachs.com", "MS": "morganstanley.com",
    "BRK-B": "berkshirehathaway.com", "V": "visa.com", "MA": "mastercard.com",
    "NU": "nubank.com.br", "ITUB": "itau.com.br", "BBD": "bradesco.com.br",
    "GGAL": "gfgsa.com", "GGAL.BA": "gfgsa.com", "BMA": "macro.com.ar",
    "BMA.BA": "macro.com.ar", "BBAR.BA": "bbva.com.ar", "SUPV.BA": "supervielle.com.ar",
    "KO": "coca-colacompany.com", "PEP": "pepsico.com", "PG": "pg.com",
    "WMT": "walmart.com", "COST": "costco.com", "MCD": "mcdonalds.com",
    "NKE": "nike.com", "JNJ": "jnj.com", "LLY": "lilly.com",
    "UNH": "unitedhealthgroup.com", "PFE": "pfizer.com", "CAT": "caterpillar.com",
    "BA": "boeing.com", "GE": "geaerospace.com", "VALE": "vale.com",
    "RIO": "riotinto.com", "GOLD": "barrick.com", "FCX": "fcx.com",
    "CEPU.BA": "centralpuerto.com", "EDN.BA": "edenor.com", "TRAN.BA": "transener.com.ar",
    "ALUA.BA": "aluar.com.ar", "TXAR.BA": "ternium.com", "LOMA.BA": "lomanegra.com",
    "BYMA.BA": "byma.com.ar", "CRES.BA": "cresud.com.ar", "IRSA.BA": "irsa.com.ar",
    "TECO2.BA": "telecom.com.ar"
}

def _crear_sesion_yahoo():
    """Crea una sesión con huella de navegador real (Chrome) para evitar bloqueos 401/429."""
    if HAS_CURL_CFFI:
        try:
            return curl_requests.Session(impersonate="chrome")
        except Exception:
            pass
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    })
    return s

def _obtener_info_resiliente(ticker, sesion, max_reintentos=2):
    """Obtiene accion.info con corte rápido ante bloqueo 401/429 para pasar a Finviz/SEC."""
    accion = yf.Ticker(ticker, session=sesion)
    info = {}
    for intento in range(max_reintentos):
        try:
            raw = accion.info
            if isinstance(raw, dict) and len(raw) > 5 and (
                raw.get('longName') or raw.get('shortName') or
                raw.get('currentPrice') or raw.get('regularMarketPrice')
            ):
                info = raw
                break
        except Exception as e:
            err_str = str(e).lower()
            if "401" in err_str or "crumb" in err_str or "unauthorized" in err_str:
                break
        if intento < max_reintentos - 1:
            time.sleep(0.5)
            sesion = _crear_sesion_yahoo()
            accion = yf.Ticker(ticker, session=sesion)
    return accion, info, sesion

def _parse_num_finviz(raw_str):
    """Convierte valores de tabla Finviz ('37.23', '32.40%', '2.45B', '-1.20%') a float."""
    if not raw_str:
        return None
    s = html.unescape(str(raw_str)).strip()
    if s in ("-", "N/A", "nan", "None", ""):
        return None
    es_pct = s.endswith("%")
    s = s.replace("%", "").replace(",", "").replace("$", "").strip()
    mult = 1.0
    if s.endswith("T"):
        mult = 1e12
        s = s[:-1]
    elif s.endswith("B"):
        mult = 1e9
        s = s[:-1]
    elif s.endswith("M"):
        mult = 1e6
        s = s[:-1]
    elif s.endswith("K"):
        mult = 1e3
        s = s[:-1]
    try:
        val = float(s) * mult
        return (val / 100.0) if es_pct else val
    except Exception:
        return None

@st.cache_data(ttl=21600)
def _obtener_respaldo_finviz(ticker):
    """
    Capa 2 Blindada: Extrae consenso institucional, precios objetivo, múltiplos futuros,
    Payout, Short Interest, Beta, nombre y dominio desde Finviz cuando Yahoo bloquea info.
    """
    if ticker.endswith(".BA"):
        return {}
    t_fv = ticker.replace(".", "-")
    url = f"https://finviz.com/quote.ashx?t={t_fv}"
    sesion = _crear_sesion_yahoo()
    try:
        resp = sesion.get(url, timeout=10)
        if resp.status_code != 200:
            return {}
        page = resp.text
        if "snapshot-table2" not in page and "Target Price" not in page:
            return {}

        # Extraer celdas clave-valor de la tabla principal de Finviz
        celdas = re.findall(r'<td[^>]*class="snapshot-td2[^"]*"[^>]*>(.*?)</td>', page, flags=re.DOTALL)
        limpias = [re.sub(r'<[^>]+>', '', c).strip() for c in celdas]
        kv = {}
        for i in range(0, len(limpias) - 1, 2):
            k = html.unescape(limpias[i]).strip()
            v = html.unescape(limpias[i + 1]).strip()
            if k:
                kv[k] = v

        # Extraer nombre oficial y dominio web desde encabezado de Finviz
        nombre_emp = None
        m_name = re.search(r'class="quote-header_ticker-wrapper_company[^"]*"[^>]*>(.*?)</a>', page, flags=re.DOTALL)
        if not m_name:
            m_name = re.search(r'<h2[^>]*class="[^"]*company[^"]*"[^>]*>(.*?)</h2>', page, flags=re.DOTALL)
        if m_name:
            nombre_emp = html.unescape(re.sub(r'<[^>]+>', '', m_name.group(1))).strip()

        dominio = None
        if m_name:
            m_href = re.search(r'href="https?://(?:www\.)?([^"/]+)', m_name.group(0))
            if m_href and "finviz.com" not in m_href.group(1):
                dominio = m_href.group(1).strip()

        return {
            "nombre": nombre_emp,
            "dominio": dominio,
            "precio": _parse_num_finviz(kv.get("Price")),
            "target": _parse_num_finviz(kv.get("Target Price")),
            "beta": _parse_num_finviz(kv.get("Beta")),
            "vol_prom": _parse_num_finviz(kv.get("Avg Volume")),
            "per": _parse_num_finviz(kv.get("P/E")),
            "forward_pe": _parse_num_finviz(kv.get("Forward P/E")),
            "peg": _parse_num_finviz(kv.get("PEG")),
            "ev_ebitda": _parse_num_finviz(kv.get("EV/EBITDA")),
            "recom": _parse_num_finviz(kv.get("Recom")),
            "payout": _parse_num_finviz(kv.get("Payout")),
            "short_float": _parse_num_finviz(kv.get("Short Float")),
            "div_yield": _parse_num_finviz(kv.get("Dividend %") or kv.get("Dividend TTM")),
            "mcap": _parse_num_finviz(kv.get("Market Cap")),
            "roe": _parse_num_finviz(kv.get("ROE")),
            "roa": _parse_num_finviz(kv.get("ROA")),
            "gross_margin": _parse_num_finviz(kv.get("Gross Margin")),
            "op_margin": _parse_num_finviz(kv.get("Oper. Margin")),
            "profit_margin": _parse_num_finviz(kv.get("Profit Margin")),
            "curr_ratio": _parse_num_finviz(kv.get("Current Ratio")),
            "quick_ratio": _parse_num_finviz(kv.get("Quick Ratio")),
            "debt_eq": _parse_num_finviz(kv.get("Debt/Eq")),
        }
    except Exception:
        return {}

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

def _extraer_serie_anual_sec(facts_us_gaap, tags):
    """Extrae serie anual (10-K / 20-F) ordenada del año más reciente al más antiguo desde SEC EDGAR."""
    for tag in tags:
        nodo = facts_us_gaap.get(tag)
        if not nodo:
            continue
        units = nodo.get("units", {})
        valores = units.get("USD") or units.get("shares") or units.get("USD/shares")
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
            return pd.Series([x[1] for x in ordenados], index=[x[0] for x in ordenados])
    return None

def _obtener_respaldo_sec_edgar(ticker):
    """Plan B Oficial: Extrae datos contables reales desde SEC EDGAR cuando Yahoo bloquea."""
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

        rev_s = _extraer_serie_anual_sec(gaap, [
            "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "Revenue"
        ])
        gp_s = _extraer_serie_anual_sec(gaap, ["GrossProfit"])
        ebit_s = _extraer_serie_anual_sec(gaap, ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"])
        da_s = _extraer_serie_anual_sec(gaap, ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization"])
        ni_s = _extraer_serie_anual_sec(gaap, ["NetIncomeLoss", "ProfitLoss"])
        ocf_s = _extraer_serie_anual_sec(gaap, ["NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities"])
        capex_s = _extraer_serie_anual_sec(gaap, ["PaymentsToAcquirePropertyPlantAndEquipment", "CapitalExpenditure"])
        div_paid_s = _extraer_serie_anual_sec(gaap, ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"])
        eq_s = _extraer_serie_anual_sec(gaap, ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "Equity"])
        assets_s = _extraer_serie_anual_sec(gaap, ["Assets"])
        debt_s = _extraer_serie_anual_sec(gaap, ["LongTermDebtNoncurrent", "LongTermDebt", "DebtCurrent"])
        cash_s = _extraer_serie_anual_sec(gaap, ["CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents"])
        ca_s = _extraer_serie_anual_sec(gaap, ["AssetsCurrent"])
        cl_s = _extraer_serie_anual_sec(gaap, ["LiabilitiesCurrent"])
        shares_s = _extraer_serie_anual_sec(gaap, ["CommonStockSharesOutstanding", "WeightedAverageNumberOfDilutedSharesOutstanding"])
        eps_s = _extraer_serie_anual_sec(gaap, ["EarningsPerShareDiluted", "EarningsPerShareBasic"])

        fcf_s = None
        if ocf_s is not None and capex_s is not None:
            comunes = [c for c in ocf_s.index if c in capex_s.index]
            if comunes:
                fcf_s = pd.Series([float(ocf_s[c]) - abs(float(capex_s[c])) for c in comunes], index=comunes)

        return {
            "empresa": meta["title"],
            "rev_s": rev_s,
            "gp_s": gp_s,
            "ebit_s": ebit_s,
            "da_s": da_s,
            "ni_s": ni_s,
            "ocf_s": ocf_s,
            "fcf_s": fcf_s,
            "div_paid_s": div_paid_s,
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

def _sumar_ttm_estricto(serie_q):
    if serie_q is None or len(serie_q) < 4:
        return None
    s4 = serie_q.head(4).dropna()
    if len(s4) < 4:
        return None
    return float(s4.sum())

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
    cache_fx[par] = None
    return None

def _calcular_div_yield_fiel(accion, info, p_actual, fv_div_yield=None):
    if not p_actual or p_actual <= 0:
        return fv_div_yield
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
    raw_dy = info.get('dividendYield')
    if raw_dy is not None and not pd.isna(raw_dy):
        val = float(raw_dy)
        if val > 0.35:
            val = val / 100.0
        if 0 <= val < 0.35:
            return val
    return fv_div_yield

@st.cache_data(ttl=21600, show_spinner=False)
def _descargar_datos_cached(lista_tickers, _schema_version="v19_4_ttm_strict_entry_score_roic_wacc_fix"):
    datos_fundamentales = []
    datos_tecnicos = []
    datos_revenue = []
    datos_eps = []
    analisis_completo = {}
    fechas_headers = []
    cache_fx = {}
    info_validos = 0

    sesion = _crear_sesion_yahoo()
    mapa_byma_live, ccl_mercado_live = obtener_cotizaciones_byma_cedears()

    retornos_spy = None
    try:
        hist_spy = yf.Ticker("SPY", session=sesion).history(period="1y")['Close']
        if len(hist_spy) > 60:
            retornos_spy = hist_spy.pct_change().dropna()
    except Exception:
        pass

    for idx_t, ticker in enumerate(lista_tickers):
        if idx_t > 0:
            time.sleep(0.35)

        accion, info, sesion = _obtener_info_resiliente(ticker, sesion)
        yahoo_ok = isinstance(info, dict) and len(info) > 5

        try:
            hist = accion.history(period="max")
        except Exception:
            hist = pd.DataFrame()

        # Capa 2: Finviz siempre disponible para acciones internacionales / subyacentes CEDEARs
        fv = _obtener_respaldo_finviz(ticker) if not ticker.endswith(".BA") else {}
        if yahoo_ok or bool(fv):
            info_validos += 1

        p_actual = info.get('currentPrice') or info.get('regularMarketPrice') or info.get('previousClose')
        if (not p_actual or pd.isna(p_actual)) and not hist.empty:
            p_actual = float(hist['Close'].iloc[-1])
        if (not p_actual or pd.isna(p_actual)) and fv.get("precio"):
            p_actual = fv["precio"]

        if not p_actual or pd.isna(p_actual):
            continue

        trade_curr = info.get('currency') or ('ARS' if ticker.endswith('.BA') else 'USD')
        fin_curr = info.get('financialCurrency') or ('USD' if ticker.endswith('.BA') else trade_curr)
        fx_fin_to_trade = _obtener_fx_rate(fin_curr, trade_curr, cache_fx, sesion)
        if fx_fin_to_trade is None:
            # Evita mezclar monedas distintas sin tipo de cambio validado
            continue

        # Estados financieros Yahoo
        try: df_q = accion.quarterly_financials
        except Exception: df_q = pd.DataFrame()
        try: df_bs = accion.quarterly_balance_sheet
        except Exception: df_bs = pd.DataFrame()
        try: df_cf = accion.quarterly_cashflow
        except Exception: df_cf = pd.DataFrame()

        try: df_y = accion.financials
        except Exception: df_y = pd.DataFrame()
        try: df_bs_y = accion.balance_sheet
        except Exception: df_bs_y = pd.DataFrame()
        try: df_cf_y = accion.cashflow
        except Exception: df_cf_y = pd.DataFrame()

        # Capa 3: SEC EDGAR si Yahoo no devolvió balances completos
        sec_data = None
        if (df_q is None or df_q.empty) and (df_y is None or df_y.empty):
            sec_data = _obtener_respaldo_sec_edgar(ticker)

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

        rev_ttm = _sumar_ttm_estricto(rev_s_ttm)
        if rev_ttm is None:
            rev_y_tmp = _obtener_serie_ingresos(df_y)
            if rev_y_tmp is not None and not rev_y_tmp.empty:
                rev_ttm = float(rev_y_tmp.iloc[0])
            elif sec_data and sec_data.get("rev_s") is not None:
                rev_ttm = float(sec_data["rev_s"].iloc[0])

        gp_ttm = _sumar_ttm_estricto(gp_s_ttm)
        if gp_ttm is None:
            gp_y_tmp = _buscar_fila(df_y, ["Gross Profit"])
            if gp_y_tmp is not None and not gp_y_tmp.empty:
                gp_ttm = float(gp_y_tmp.iloc[0])
            elif sec_data and sec_data.get("gp_s") is not None:
                gp_ttm = float(sec_data["gp_s"].iloc[0])

        ebit_ttm = _sumar_ttm_estricto(ebit_s_ttm)
        if ebit_ttm is None:
            ebit_y_tmp = _buscar_fila(df_y, ["Operating Income", "EBIT"])
            if ebit_y_tmp is not None and not ebit_y_tmp.empty:
                ebit_ttm = float(ebit_y_tmp.iloc[0])
            elif sec_data and sec_data.get("ebit_s") is not None:
                ebit_ttm = float(sec_data["ebit_s"].iloc[0])

        int_raw = _sumar_ttm_estricto(int_s_ttm)
        if int_raw is None:
            int_y_tmp = _buscar_fila(df_y, ["Interest Expense", "Interest Expense Non Operating"])
            if int_y_tmp is not None and not int_y_tmp.empty:
                int_raw = float(int_y_tmp.iloc[0])
        int_ttm = abs(int_raw) if int_raw is not None else None

        tax_ttm = _sumar_ttm_estricto(tax_s_ttm)
        pretax_ttm = _sumar_ttm_estricto(pretax_s_ttm)
        ebitda_ttm = _sumar_ttm_estricto(ebitda_s_ttm)
        if ebitda_ttm is None:
            ebitda_y_tmp = _buscar_fila(df_y, ["EBITDA", "Normalized EBITDA"])
            if ebitda_y_tmp is not None and not ebitda_y_tmp.empty:
                ebitda_ttm = float(ebitda_y_tmp.iloc[0])
            elif ebit_ttm is not None and sec_data and sec_data.get("da_s") is not None:
                ebitda_ttm = ebit_ttm + abs(float(sec_data["da_s"].iloc[0]))

        ni_ttm = _sumar_ttm_estricto(ni_s_ttm)
        if ni_ttm is None:
            ni_y_tmp = _buscar_fila(df_y, ["Net Income", "Net Income Common Stockholders"])
            if ni_y_tmp is not None and not ni_y_tmp.empty:
                ni_ttm = float(ni_y_tmp.iloc[0])
            elif sec_data and sec_data.get("ni_s") is not None:
                ni_ttm = float(sec_data["ni_s"].iloc[0])

        eps_ttm = _sumar_ttm_estricto(eps_s_ttm)
        if eps_ttm is None and sec_data and sec_data.get("eps_s") is not None:
            eps_ttm = float(sec_data["eps_s"].iloc[0])

        ocf_ttm = _sumar_ttm_estricto(ocf_s_ttm)
        if ocf_ttm is None and ocf_y_s is not None and not ocf_y_s.empty:
            ocf_ttm = float(ocf_y_s.iloc[0])
        elif ocf_ttm is None and sec_data and sec_data.get("ocf_s") is not None:
            ocf_ttm = float(sec_data["ocf_s"].iloc[0])

        fcf_ttm = _sumar_ttm_estricto(fcf_s_ttm)
        if fcf_ttm is None and fcf_y_s is not None and not fcf_y_s.empty:
            fcf_ttm = float(fcf_y_s.iloc[0])
        elif fcf_ttm is None and sec_data and sec_data.get("fcf_s") is not None:
            fcf_ttm = float(sec_data["fcf_s"].iloc[0])

        # Stock-Based Compensation (SBC) TTM estricto -> Anual -> SEC EDGAR
        sbc_s_ttm = _buscar_fila(df_cf, ["Stock Based Compensation", "Share Based Compensation"])
        sbc_raw = _sumar_ttm_estricto(sbc_s_ttm)
        sbc_ttm = abs(sbc_raw) if sbc_raw is not None else None
        if sbc_ttm is None:
            sbc_y_s = _buscar_fila(df_cf_y, ["Stock Based Compensation", "Share Based Compensation"])
            if sbc_y_s is not None and not sbc_y_s.empty:
                sbc_ttm = abs(float(sbc_y_s.iloc[0]))
            elif sec_data:
                # Intentar extraer ShareBasedCompensation si existe en facts
                sbc_ttm = 0.0
        if sbc_ttm is None:
            sbc_ttm = 0.0

        # Recompras Netas de Acciones (Buybacks) y Dividendos Pagados en Efectivo
        rep_s_ttm = _buscar_fila(df_cf, ["Repurchase Of Capital Stock", "Common Stock Repurchased", "Net Common Stock Issuance"])
        buybacks_ttm = None
        if rep_s_ttm is not None and len(rep_s_ttm) >= 1:
            # En Yahoo cashflow, las recompras suelen venir como salida negativa
            val_rep = float(rep_s_ttm.head(4).sum())
            if val_rep < 0:
                buybacks_ttm = abs(val_rep)
        if buybacks_ttm is None:
            rep_y_s = _buscar_fila(df_cf_y, ["Repurchase Of Capital Stock", "Common Stock Repurchased"])
            if rep_y_s is not None and not rep_y_s.empty and float(rep_y_s.iloc[0]) < 0:
                buybacks_ttm = abs(float(rep_y_s.iloc[0]))

        div_paid_ttm = None
        div_cf_ttm_s = _buscar_fila(df_cf, ["Cash Dividends Paid", "Common Stock Dividend Paid"])
        if div_cf_ttm_s is not None and len(div_cf_ttm_s) >= 1:
            div_paid_ttm = abs(float(div_cf_ttm_s.head(4).sum()))
        if div_paid_ttm is None:
            div_cf_y_s = _buscar_fila(df_cf_y, ["Cash Dividends Paid", "Common Stock Dividend Paid"])
            if div_cf_y_s is not None and not div_cf_y_s.empty:
                div_paid_ttm = abs(float(div_cf_y_s.iloc[0]))
            elif sec_data and sec_data.get("div_paid_s") is not None:
                div_paid_ttm = abs(float(sec_data["div_paid_s"].iloc[0]))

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
        if op_margin is None:
            op_margin = fv.get("op_margin")

        cash_conv = None
        if ocf_ttm is not None and ni_ttm and ni_ttm > 0:
            # Descuenta SBC para evitar inflación artificial de caja en empresas tech
            ocf_adj = ocf_ttm - (sbc_ttm or 0.0)
            cash_conv = ocf_adj / ni_ttm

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

        # --- CAGRs HISTÓRICOS ---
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

        # --- MÉTRICAS DE VALUACIÓN Y CONSENSO (YAHOO -> FINVIZ -> CÁLCULO AUTÓNOMO) ---
        v_justo = info.get('targetMeanPrice') or fv.get("target")
        upside = ((v_justo / p_actual) - 1) if p_actual and v_justo else None

        vol_prom = info.get('averageVolume') or fv.get("vol_prom")
        if not vol_prom and not hist.empty and 'Volume' in hist.columns:
            vol_prom = float(hist['Volume'].tail(20).mean())

        beta_val = info.get('beta') if info.get('beta') is not None else fv.get("beta")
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

        mcap = info.get('marketCap') or fv.get("mcap") or (shares * p_actual if shares and p_actual else None)

        per_val = info.get('trailingPE') or fv.get("per")
        if per_val is None and ni_ttm and ni_ttm > 0 and mcap and mcap > 0:
            ni_ttm_trade = ni_ttm * fx_fin_to_trade
            per_val = mcap / ni_ttm_trade
        elif per_val is None and eps_ttm and eps_ttm > 0:
            eps_ttm_trade = eps_ttm * fx_fin_to_trade
            per_val = p_actual / eps_ttm_trade

        fwd_pe = info.get('forwardPE') or fv.get("forward_pe")
        if fwd_pe is None and info.get('forwardEps') and float(info['forwardEps']) > 0:
            fwd_pe = p_actual / float(info['forwardEps'])
        if fwd_pe is None and per_val and per_val > 0 and eps_cagr and -0.30 < eps_cagr < 0.60:
            fwd_pe = per_val / (1.0 + eps_cagr)

        peg_val = info.get('pegRatio') if info.get('pegRatio') is not None else info.get('trailingPegRatio')
        if peg_val is None:
            peg_val = fv.get("peg")
        if peg_val is None and per_val and per_val > 0 and eps_cagr and eps_cagr > 0.02:
            peg_val = per_val / (eps_cagr * 100.0)

        ev_ebitda_val = info.get('enterpriseToEbitda') or fv.get("ev_ebitda")
        if ev_ebitda_val is None and mcap and mcap > 0 and ebitda_ref and ebitda_ref > 0:
            ebitda_trade = ebitda_ref * fx_fin_to_trade
            ev_est = mcap + ((debt or 0.0) - (cash or 0.0)) * fx_fin_to_trade
            if ev_est > 0 and ebitda_trade > 0:
                ev_ebitda_val = ev_est / ebitda_trade

        consenso_val = info.get('recommendationMean') or fv.get("recom")

        margen_neto = info.get('profitMargins')
        if margen_neto is None and ni_ttm is not None and rev_ttm and rev_ttm > 0:
            margen_neto = ni_ttm / rev_ttm
        if margen_neto is None:
            margen_neto = fv.get("profit_margin")

        gross = info.get('grossProfits')
        rev = info.get('totalRevenue')
        gross_margin = (gross / rev) if (gross and rev and rev > 0) else None
        if gross_margin is None and gp_ttm is not None and rev_ttm and rev_ttm > 0:
            gross_margin = gp_ttm / rev_ttm
        if gross_margin is None:
            gross_margin = fv.get("gross_margin")

        roe_val = info.get('returnOnEquity')
        if roe_val is None and ni_ttm is not None and equity and equity > 0:
            roe_val = ni_ttm / equity
        if roe_val is None:
            roe_val = fv.get("roe")

        roa_val = info.get('returnOnAssets')
        if roa_val is None and ni_ttm is not None and assets and assets > 0:
            roa_val = ni_ttm / assets
        if roa_val is None:
            roa_val = fv.get("roa")

        fcf_info = info.get('freeCashflow')
        if fcf_ttm is not None:
            fcf_bruto_trade = fcf_ttm * fx_fin_to_trade
        elif fcf_info is not None and not pd.isna(fcf_info):
            fcf_bruto_trade = float(fcf_info) * fx_fin_to_trade
        else:
            fcf_bruto_trade = None

        sbc_trade = (sbc_ttm or 0.0) * fx_fin_to_trade
        fcf_trade = (fcf_bruto_trade - sbc_trade) if fcf_bruto_trade is not None else None
        fcf_yield = (fcf_trade / mcap) if (fcf_trade is not None and mcap and mcap > 0) else None
        fcf_adj_fin = (fcf_trade / fx_fin_to_trade) if (fcf_trade is not None and fx_fin_to_trade > 0) else None
        fcf_margin = (fcf_adj_fin / rev_ttm) if (fcf_adj_fin is not None and rev_ttm and rev_ttm > 0) else None
        sbc_pct_rev = ((sbc_ttm / rev_ttm) if (sbc_ttm and rev_ttm and rev_ttm > 0) else 0.0)
        beta_eff = beta_val if (beta_val is not None and 0.4 <= beta_val <= 2.2) else 1.0
        wacc_est = 0.043 + beta_eff * 0.052
        roic_wacc_spread = (roic_val - wacc_est) if roic_val is not None else None

        # Shareholder Yield = (Dividendos Pagados + Recompras Netas) / Market Cap
        div_yield_fiel = _calcular_div_yield_fiel(accion, info, p_actual, fv.get("div_yield"))
        buyback_yield = ((buybacks_ttm * fx_fin_to_trade) / mcap) if (buybacks_ttm and mcap and mcap > 0) else 0.0
        div_cash_yield = ((div_paid_ttm * fx_fin_to_trade) / mcap) if (div_paid_ttm and mcap and mcap > 0) else (div_yield_fiel or 0.0)
        shareholder_yield = round(div_cash_yield + buyback_yield, 5) if (div_cash_yield > 0 or buyback_yield > 0) else div_yield_fiel

        de_val = (info.get('debtToEquity') / 100) if info.get('debtToEquity') is not None else None
        if de_val is None and debt is not None and equity and equity > 0:
            de_val = debt / equity
        if de_val is None:
            de_val = fv.get("debt_eq")

        cr_val = info.get('currentRatio')
        if cr_val is None and curr_assets is not None and curr_liab and curr_liab > 0:
            cr_val = curr_assets / curr_liab
        if cr_val is None:
            cr_val = fv.get("curr_ratio")

        qr_val = info.get('quickRatio')
        if qr_val is None and curr_assets is not None and curr_liab and curr_liab > 0:
            qr_val = (curr_assets - inventory) / curr_liab
        if qr_val is None:
            qr_val = fv.get("quick_ratio")


        payout_val = info.get('payoutRatio') if info.get('payoutRatio') is not None else fv.get("payout")
        if payout_val is None and ni_ttm and ni_ttm > 0:
            div_cf_s = _buscar_fila(df_cf_y, ["Cash Dividends Paid", "Common Stock Dividend Paid"])
            if div_cf_s is not None and not div_cf_s.empty:
                payout_val = abs(float(div_cf_s.iloc[0])) / ni_ttm
            elif sec_data and sec_data.get("div_paid_s") is not None:
                payout_val = abs(float(sec_data["div_paid_s"].iloc[0])) / ni_ttm

        short_val = info.get('shortPercentOfFloat') if info.get('shortPercentOfFloat') is not None else fv.get("short_float")

        nombre_empresa = (
            info.get('longName')
            or fv.get("nombre")
            or (sec_data.get("empresa") if sec_data else None)
            or ticker
        )

        domain = DOMINIOS_CONOCIDOS.get(ticker) or fv.get("dominio")
        if not domain:
            website = info.get('website')
            if website and isinstance(website, str):
                domain = website.split('//')[-1].split('/')[0].replace('www.', '')
        logo_url = (
            f"https://www.google.com/s2/favicons?domain={domain}&sz=128"
            if domain else "https://www.google.com/s2/favicons?domain=finance.yahoo.com&sz=128"
        )

        cedear_info = calcular_metricas_cedear_local(ticker, p_actual, mapa_byma_live, ccl_mercado_live) if not ticker.endswith(".BA") else None
        datos_fundamentales.append({
            "Ticker": ticker, "Empresa": nombre_empresa,
            "Precio": p_actual, "Fair Value (Target)": v_justo, "Upside (%)": upside,
            "Beta": beta_val, "Volumen Promedio": vol_prom,
            "PER": per_val, "Forward P/E": fwd_pe,
            "PEG Ratio": peg_val, "EV/EBITDA": ev_ebitda_val,
            "Consenso (1-5)": consenso_val,
            "ROIC (%)": roic_val, "ROIC - WACC Spread": roic_wacc_spread, "Tendencia ROIC": tendencia_roic,
            "Gross Margin (%)": gross_margin, "Operating Margin (%)": op_margin, "Margen Neto (%)": margen_neto, "FCF Margin (%)": fcf_margin,
            "ROE (%)": roe_val, "ROA (%)": roa_val,
            "Cash Conversion": cash_conv, "FCF Yield (%)": fcf_yield, "SBC / Ventas (%)": sbc_pct_rev, "Dilución Acciones (%)": dilucion_yoy,
            "Interest Coverage": int_cov, "Net Debt / EBITDA": net_debt_ebitda,
            "Debt/Equity": de_val, "Current Ratio": cr_val, "Quick Ratio": qr_val,
            "Revenue CAGR (%)": rev_cagr, "EPS CAGR (%)": eps_cagr, "FCF CAGR (%)": fcf_cagr,
            "Div Yield (%)": div_yield_fiel, "Shareholder Yield (%)": shareholder_yield,
            "Payout Ratio (%)": payout_val, "Short Interest (%)": short_val,
            "CEDEAR Precio (ARS)": (cedear_info["precio_ars"] if cedear_info else None),
            "CEDEAR Ratio": (cedear_info["ratio"] if cedear_info else None),
            "CCL Implícito ($)": (cedear_info["ccl_implicito"] if cedear_info else None),
            "Prima CCL (%)": (cedear_info["prima_pct"] if cedear_info else None),
            "Liquidez BYMA (M ARS)": (cedear_info["volumen_ars_m"] if cedear_info else None),
        })

        rsi_val, dist_sma, dist_sma50, dist_ath, rs_spy_6m, estado_rsi = None, None, None, None, None, "Neutral"
        entry_score = 50
        entry_label = "Neutral (Esperar confirmación)"
        try:
            if len(hist) >= 14:
                close_s = hist['Close'].dropna()
                ath = close_s.max()
                dist_ath = ((p_actual / ath) - 1) * 100 if ath else None
                sma50_val = float(close_s.rolling(window=50).mean().iloc[-1]) if len(close_s) >= 50 else None
                sma200_val = float(close_s.rolling(window=200).mean().iloc[-1]) if len(close_s) >= 200 else None
                if sma50_val and sma50_val > 0:
                    dist_sma50 = ((p_actual / sma50_val) - 1) * 100
                if sma200_val and sma200_val > 0:
                    dist_sma = ((p_actual / sma200_val) - 1) * 100
                
                delta = close_s.diff()
                gain = delta.where(delta > 0, 0).ewm(alpha=1/14, adjust=False).mean()
                loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
                if loss.iloc[-1] != 0:
                    rsi_val = 100 - (100 / (1 + (gain.iloc[-1] / loss.iloc[-1])))
                else:
                    rsi_val = 100 if gain.iloc[-1] > 0 else 50
                
                if rsi_val < 30: estado_rsi = "Oportunidad (Sobreventa)"
                elif rsi_val > 70: estado_rsi = "Eufórico (Sobrecompra)"

                if retornos_spy is not None and len(close_s) >= 126 and len(retornos_spy) >= 120:
                    ret_6m_act = (float(close_s.iloc[-1]) / float(close_s.iloc[-126])) - 1.0
                    ret_6m_spy = float((1.0 + retornos_spy.tail(126)).prod() - 1.0)
                    rs_spy_6m = round((ret_6m_act - ret_6m_spy) * 100.0, 2)

                # Cálculo de Entry Score (0-100): Tendencia (35) + Momentum RSI (30) + Fuerza Relativa SPY (20) + Descuento ATH (15)
                pts_tend = 15.0
                if sma200_val and sma50_val:
                    if p_actual > sma200_val and sma50_val > sma200_val:
                        # Pullback saludable cerca de SMA50 en tendencia alcista
                        if dist_sma50 is not None and -4.0 <= dist_sma50 <= 4.0:
                            pts_tend = 35.0
                        else:
                            pts_tend = 27.0
                    elif p_actual > sma200_val:
                        pts_tend = 22.0
                    elif dist_sma is not None and -12.0 <= dist_sma <= 0.0:
                        pts_tend = 18.0
                    else:
                        pts_tend = 8.0

                pts_mom = 15.0
                if rsi_val is not None:
                    if 30.0 <= rsi_val <= 48.0:
                        pts_mom = 30.0
                    elif rsi_val < 30.0:
                        pts_mom = 26.0
                    elif 48.0 < rsi_val <= 62.0:
                        pts_mom = 20.0
                    elif 62.0 < rsi_val <= 70.0:
                        pts_mom = 12.0
                    else:
                        pts_mom = 4.0

                pts_rs = 10.0
                if rs_spy_6m is not None:
                    if rs_spy_6m >= 10.0: pts_rs = 20.0
                    elif rs_spy_6m >= 0.0: pts_rs = 15.0
                    elif rs_spy_6m >= -10.0: pts_rs = 8.0
                    else: pts_rs = 3.0

                pts_ath = 7.0
                if dist_ath is not None:
                    if -25.0 <= dist_ath <= -8.0:
                        pts_ath = 15.0
                    elif -8.0 < dist_ath <= 0.0:
                        pts_ath = 10.0
                    elif -40.0 <= dist_ath < -25.0:
                        pts_ath = 11.0
                    else:
                        pts_ath = 5.0

                entry_score = int(round(min(100.0, max(0.0, pts_tend + pts_mom + pts_rs + pts_ath))))
                if entry_score >= 78:
                    entry_label = "Favorable (Buen punto técnico)"
                elif entry_score >= 62:
                    entry_label = "Interesante (Zona razonable)"
                elif entry_score >= 45:
                    entry_label = "Neutral (Esperar confirmación)"
                else:
                    entry_label = "Desfavorable (Extendido / Débil)"
        except Exception:
            pass
        
        datos_tecnicos.append({
            "Ticker": ticker,
            "Dist. Máx Histórico": dist_ath,
            "RSI (14d)": rsi_val,
            "Estado RSI": estado_rsi,
            "Dist. Media 50d": dist_sma50,
            "Dist. Media 200d": dist_sma,
            "Fuerza Rel. 6M vs SPY": rs_spy_6m,
            "Entry Score (0-100)": entry_score
        })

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
            "dist_sma50": dist_sma50, "rs_spy_6m": rs_spy_6m,
            "entry_score": entry_score, "entry_label": entry_label,
            "logo_url": logo_url
        }

    return datos_fundamentales, datos_tecnicos, datos_revenue, datos_eps, analisis_completo, info_validos

def descargar_datos_mercado(lista_tickers):
    """Wrapper inteligente: evita envenenar el caché si ambas fuentes tuvieron un bloqueo temporal."""
    res = _descargar_datos_cached(lista_tickers)
    datos_fundamentales, datos_tecnicos, datos_revenue, datos_eps, analisis_completo, info_validos = res
    if len(lista_tickers) > 0 and info_validos == 0:
        _descargar_datos_cached.clear()
    return datos_fundamentales, datos_tecnicos, datos_revenue, datos_eps, analisis_completo
