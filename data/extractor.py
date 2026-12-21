import time
import re
import html
import requests
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st
from data.universo_byma import obtener_cotizaciones_byma_cedears, calcular_metricas_cedear_local, obtener_universo_byma
from models.technicals import calcular_rsi_wilder, calcular_sma, calcular_ema, calcular_rvol_previo
from data.security_helpers import escapar_texto_ui, validar_url_segura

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
def _descargar_datos_cached(lista_tickers, _schema_version="v20_25_auditoria_completa"):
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
        logo_candidato = (
            f"https://www.google.com/s2/favicons?domain={escapar_texto_ui(domain)}&sz=128"
            if domain else "https://www.google.com/s2/favicons?domain=finance.yahoo.com&sz=128"
        )
        logo_url = validar_url_segura(logo_candidato) or "https://www.google.com/s2/favicons?domain=finance.yahoo.com&sz=128"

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

        rsi_val, dist_sma, dist_sma50, dist_ema21, dist_ath, rs_spy_6m, estado_rsi = None, None, None, None, None, None, "Neutral"
        tend_semanal = "Sin datos semanales"
        macd_estado = "-"
        dmi_estado = "-"
        adx_val, di_plus_val, di_minus_val = None, None, None
        rvol_val = None
        soporte_usd, resistencia_usd, stop_atr_usd = None, None, None
        dist_soporte_pct, pot_resistencia_pct, rr_ratio = None, None, None
        soporte_cedear_ars, resistencia_cedear_ars = None, None
        fib_382_usd, fib_500_usd, fib_618_usd = None, None, None
        fib_ext_1272_usd, fib_ext_1618_usd = None, None
        fib_estado_str = "-"
        fib_cedear_ars = None
        patron_chartista = "Sin patrón múltiple activo"
        tipo_piso_str = "-"
        tipo_techo_str = "-"
        dictamen_tec = "🟡 MANTENER / OBSERVACIÓN"
        entry_score = 50
        entry_label = "Neutral (Esperar confirmación)"
        checklist_entrada = []
        checklist_ok = 0
        chart_records = []

        try:
            if len(hist) >= 14:
                df_h = hist[['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close']).copy()
                close_s = df_h['Close']
                high_s = df_h['High'] if 'High' in df_h.columns else close_s
                low_s = df_h['Low'] if 'Low' in df_h.columns else close_s
                vol_s = df_h['Volume'] if 'Volume' in df_h.columns else pd.Series(dtype=float)

                ath = float(close_s.max())
                dist_ath = ((p_actual / ath) - 1.0) * 100.0 if ath > 0 else None

                # EMAs y SMAs (EMA 9 corto plazo + EMA 21 impulso dinámico + SMA 50 intermedia + SMA 200 estructural)
                ema9_s = close_s.ewm(span=9, adjust=False).mean()
                ema21_s = close_s.ewm(span=21, adjust=False).mean()
                sma50_s = close_s.rolling(window=50).mean()
                sma200_s = close_s.rolling(window=200).mean()

                ema21_val = float(ema21_s.iloc[-1]) if len(close_s) >= 21 and pd.notna(ema21_s.iloc[-1]) else None
                ema21_prev5 = float(ema21_s.iloc[-6]) if len(close_s) >= 26 and pd.notna(ema21_s.iloc[-6]) else None
                sma50_val = float(sma50_s.iloc[-1]) if len(close_s) >= 50 and pd.notna(sma50_s.iloc[-1]) else None
                sma50_prev10 = float(sma50_s.iloc[-11]) if len(close_s) >= 60 and pd.notna(sma50_s.iloc[-11]) else None
                sma200_val = float(sma200_s.iloc[-1]) if len(close_s) >= 200 and pd.notna(sma200_s.iloc[-1]) else None

                if ema21_val and ema21_val > 0:
                    dist_ema21 = ((p_actual / ema21_val) - 1.0) * 100.0
                if sma50_val and sma50_val > 0:
                    dist_sma50 = ((p_actual / sma50_val) - 1.0) * 100.0
                if sma200_val and sma200_val > 0:
                    dist_sma = ((p_actual / sma200_val) - 1.0) * 100.0

                # 1. Visión Semanal (Método Weinstein: EMA 10W + SMA 30W + Pendiente)
                try:
                    close_w = close_s.resample('W-FRI').last().dropna()
                    if len(close_w) >= 34:
                        sma30w_s = close_w.rolling(window=30).mean()
                        sma30w_act = float(sma30w_s.iloc[-1])
                        sma30w_prev = float(sma30w_s.iloc[-5])
                        pendiente_w = (sma30w_act / sma30w_prev) - 1.0 if sma30w_prev > 0 else 0.0
                        if p_actual > sma30w_act and pendiente_w > 0.003:
                            tend_semanal = "Etapa 2: Alcista ▲"
                        elif p_actual < sma30w_act and pendiente_w < -0.003:
                            tend_semanal = "Etapa 4: Bajista ▼"
                        else:
                            tend_semanal = "Etapa 1/3: Lateral ●"
                except Exception:
                    pass

                # 2. RSI (14d) Serie completa (Wilder)
                delta = close_s.diff()
                gain = delta.where(delta > 0, 0.0).ewm(alpha=1/14, adjust=False).mean()
                loss = (-delta.where(delta < 0, 0.0)).ewm(alpha=1/14, adjust=False).mean()
                rs_series = gain / loss.replace(0, np.nan)
                rsi_series = 100.0 - (100.0 / (1.0 + rs_series))
                rsi_series = rsi_series.fillna(100.0)
                rsi_val = float(rsi_series.iloc[-1])

                if rsi_val < 30: estado_rsi = "Oportunidad (Sobreventa)"
                elif rsi_val > 70: estado_rsi = "Eufórico (Sobrecompra)"

                # 3. MACD (12, 26, 9)
                ema12 = close_s.ewm(span=12, adjust=False).mean()
                ema26 = close_s.ewm(span=26, adjust=False).mean()
                macd_line = ema12 - ema26
                signal_line = macd_line.ewm(span=9, adjust=False).mean()
                macd_hist = float(macd_line.iloc[-1] - signal_line.iloc[-1])
                if float(macd_line.iloc[-1]) > float(signal_line.iloc[-1]):
                    macd_estado = "Alcista ▲" if macd_hist > 0 else "Alcista"
                else:
                    macd_estado = "Bajista ▼"

                # 4. ATR (14d) + DMI / ADX (14d) (Wilder)
                tr1 = high_s - low_s
                tr2 = (high_s - close_s.shift(1)).abs()
                tr3 = (low_s - close_s.shift(1)).abs()
                tr_s = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
                atr14_s = tr_s.ewm(alpha=1/14, adjust=False).mean()
                atr14 = float(atr14_s.iloc[-1]) if len(tr_s) >= 14 else (p_actual * 0.03)

                if len(df_h) >= 28:
                    up_move = high_s.diff()
                    down_move = -low_s.diff()
                    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
                    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
                    atr_safe = atr14_s.replace(0, np.nan)
                    plus_di_s = 100.0 * (plus_dm.ewm(alpha=1/14, adjust=False).mean() / atr_safe)
                    minus_di_s = 100.0 * (minus_dm.ewm(alpha=1/14, adjust=False).mean() / atr_safe)
                    dx_s = 100.0 * ((plus_di_s - minus_di_s).abs() / (plus_di_s + minus_di_s).replace(0, np.nan))
                    adx_s = dx_s.ewm(alpha=1/14, adjust=False).mean()

                    if pd.notna(adx_s.iloc[-1]) and pd.notna(plus_di_s.iloc[-1]) and pd.notna(minus_di_s.iloc[-1]):
                        adx_val = round(float(adx_s.iloc[-1]), 1)
                        di_plus_val = round(float(plus_di_s.iloc[-1]), 1)
                        di_minus_val = round(float(minus_di_s.iloc[-1]), 1)
                        if adx_val >= 25.0:
                            dmi_estado = f"Tendencia alcista con fuerza (ADX {adx_val:.0f})" if di_plus_val > di_minus_val else f"Tendencia bajista con fuerza (ADX {adx_val:.0f})"
                        elif adx_val >= 20.0:
                            dmi_estado = f"Tendencia alcista moderada / estable (ADX {adx_val:.0f})" if di_plus_val > di_minus_val else f"Tendencia bajista moderada (ADX {adx_val:.0f})"
                        else:
                            dmi_estado = f"Sin fuerza / lateralizando (ADX {adx_val:.0f})"

                # 5. Volumen Relativo (RVOL 20d)
                if not vol_s.empty and len(vol_s) >= 20:
                    vol_prom20 = float(vol_s.tail(20).mean())
                    if vol_prom20 > 0:
                        rvol_val = round(float(vol_s.iloc[-1]) / vol_prom20, 2)

                # 6. Detección de Pisos Estáticos (Doble/Triple Piso), Techos Estáticos (Doble/Triple Techo),
                #    Pisos/Techos Dinámicos (EMA21 / SMA50) y Máximos Históricos (ATH)
                ventana_chart = df_h.tail(378)  # ~18 meses para patrones de mediano/largo plazo
                lows_w = ventana_chart['Low'] if 'Low' in ventana_chart.columns else ventana_chart['Close']
                highs_w = ventana_chart['High'] if 'High' in ventana_chart.columns else ventana_chart['Close']

                # Extraer pivotes estructurales separados al menos 15 ruedas entre sí
                pivotes_min = []
                roll_min_15 = lows_w.rolling(15, center=True).min()
                for idx_i in range(len(lows_w)):
                    if pd.notna(roll_min_15.iloc[idx_i]) and lows_w.iloc[idx_i] == roll_min_15.iloc[idx_i]:
                        val_m = float(lows_w.iloc[idx_i])
                        if not pivotes_min or (idx_i - pivotes_min[-1][0]) >= 15:
                            pivotes_min.append((idx_i, val_m))
                        elif val_m < pivotes_min[-1][1]:
                            pivotes_min[-1] = (idx_i, val_m)

                pivotes_max = []
                roll_max_15 = highs_w.rolling(15, center=True).max()
                for idx_i in range(len(highs_w)):
                    if pd.notna(roll_max_15.iloc[idx_i]) and highs_w.iloc[idx_i] == roll_max_15.iloc[idx_i]:
                        val_x = float(highs_w.iloc[idx_i])
                        if not pivotes_max or (idx_i - pivotes_max[-1][0]) >= 15:
                            pivotes_max.append((idx_i, val_x))
                        elif val_x > pivotes_max[-1][1]:
                            pivotes_max[-1] = (idx_i, val_x)

                # Agrupar pivotes dentro de franja +-2.5% para identificar Doble / Triple Piso y Doble / Triple Techo
                patrones_detectados = []
                piso_multiple_usd = None
                techo_multiple_usd = None

                if len(pivotes_min) >= 2:
                    ultimos_mins = pivotes_min[-6:]
                    mejor_cluster_min = []
                    for _, base_v in ultimos_mins:
                        cluster = [v for _, v in ultimos_mins if abs(v - base_v) / base_v <= 0.025]
                        if len(cluster) >= len(mejor_cluster_min):
                            mejor_cluster_min = cluster
                    if len(mejor_cluster_min) >= 3:
                        piso_multiple_usd = round(float(np.mean(mejor_cluster_min)), 2)
                        patrones_detectados.append(f"Triple Piso Estático (${piso_multiple_usd:,.2f})")
                    elif len(mejor_cluster_min) == 2:
                        piso_multiple_usd = round(float(np.mean(mejor_cluster_min)), 2)
                        patrones_detectados.append(f"Doble Piso Estático (${piso_multiple_usd:,.2f})")

                if len(pivotes_max) >= 2:
                    ultimos_maxs = pivotes_max[-6:]
                    mejor_cluster_max = []
                    for _, base_x in ultimos_maxs:
                        cluster = [v for _, v in ultimos_maxs if abs(v - base_x) / base_x <= 0.025]
                        if len(cluster) >= len(mejor_cluster_max):
                            mejor_cluster_max = cluster
                    if len(mejor_cluster_max) >= 3:
                        techo_multiple_usd = round(float(np.mean(mejor_cluster_max)), 2)
                        patrones_detectados.append(f"Triple Techo Estático (${techo_multiple_usd:,.2f})")
                    elif len(mejor_cluster_max) == 2:
                        techo_multiple_usd = round(float(np.mean(mejor_cluster_max)), 2)
                        patrones_detectados.append(f"Doble Techo Estático (${techo_multiple_usd:,.2f})")

                # Determinar Soporte Estático / Dinámico activo
                soportes_candidatos = [v for _, v in pivotes_min if v < p_actual * 0.99]
                if piso_multiple_usd and piso_multiple_usd < p_actual * 1.02:
                    soporte_usd = piso_multiple_usd
                elif soportes_candidatos:
                    soporte_usd = round(max(soportes_candidatos[-3:]), 2)
                else:
                    soporte_usd = round(float(lows_w.tail(252).quantile(0.12)), 2)
                if soporte_usd >= p_actual:
                    soporte_usd = round(p_actual * 0.92, 2)

                # Evaluar Piso Dinámico (EMA 21 / SMA 50 en tendencia alcista)
                ema21_alcista = ema21_val is not None and ema21_prev5 is not None and ema21_val > ema21_prev5
                sma50_alcista = sma50_val is not None and sma50_prev10 is not None and sma50_val > sma50_prev10

                if ema21_alcista and dist_ema21 is not None and -2.5 <= dist_ema21 <= 3.0:
                    tipo_piso_str = f"Dinámico EMA21 (${ema21_val:,.2f})"
                    if not patrones_detectados:
                        patrones_detectados.append(f"Apoyo Piso Dinámico EMA21 (${ema21_val:,.2f})")
                elif sma50_alcista and dist_sma50 is not None and -3.5 <= dist_sma50 <= 3.5:
                    tipo_piso_str = f"Dinámico SMA50 (${sma50_val:,.2f})"
                    if not patrones_detectados:
                        patrones_detectados.append(f"Apoyo Piso Dinámico SMA50 (${sma50_val:,.2f})")
                elif piso_multiple_usd:
                    tipo_piso_str = f"Estático Múltiple (${soporte_usd:,.2f})"
                else:
                    tipo_piso_str = f"Estático Pivote (${soporte_usd:,.2f})"

                # Determinar Resistencia Estática / Dinámica / Máximo Histórico (ATH)
                techos_candidatos = [v for _, v in pivotes_max if v > p_actual * 1.01]
                if techo_multiple_usd and techo_multiple_usd > p_actual * 0.985:
                    resistencia_usd = techo_multiple_usd
                elif techos_candidatos:
                    resistencia_usd = round(min(techos_candidatos[-3:]), 2)
                else:
                    resistencia_usd = round(ath, 2)
                if resistencia_usd <= p_actual:
                    resistencia_usd = round(max(ath, p_actual * 1.10), 2)

                if dist_ath is not None and dist_ath >= -1.5:
                    tipo_techo_str = f"En Máx. Histórico ATH (${ath:,.2f})"
                    patrones_detectados.insert(0, f"Zona Máx. Histórico ATH (${ath:,.2f})")
                elif not ema21_alcista and ema21_val is not None and dist_ema21 is not None and -3.0 <= dist_ema21 <= 2.0:
                    tipo_techo_str = f"Techo Dinámico EMA21 (${ema21_val:,.2f})"
                elif techo_multiple_usd:
                    tipo_techo_str = f"Estático Múltiple (${resistencia_usd:,.2f})"
                else:
                    tipo_techo_str = f"Estático Pivote (${resistencia_usd:,.2f})"

                # 6b. Retrocesos (38.2%, 50.0%, 61.8%) y Extensiones (127.2%, 161.8%) de Fibonacci
                #     sobre el impulso estructural de los últimos 12-18 meses (Swing Low -> Swing High)
                swing_low_fib = float(lows_w.min())
                swing_high_fib = float(highs_w.max())
                idx_min_fib = lows_w.idxmin()
                idx_max_fib = highs_w.idxmax()
                rango_fib = swing_high_fib - swing_low_fib

                if rango_fib > 0 and swing_high_fib > 0:
                    fib_382_usd = round(swing_high_fib - 0.382 * rango_fib, 2)
                    fib_500_usd = round(swing_high_fib - 0.500 * rango_fib, 2)
                    fib_618_usd = round(swing_high_fib - 0.618 * rango_fib, 2)
                    fib_ext_1272_usd = round(swing_high_fib + 0.272 * rango_fib, 2)
                    fib_ext_1618_usd = round(swing_high_fib + 0.618 * rango_fib, 2)

                    impulso_alcista = idx_max_fib >= idx_min_fib
                    if impulso_alcista:
                        if dist_ath is not None and dist_ath >= -1.5:
                            fib_estado_str = f"Ext. 127.2%: ${fib_ext_1272_usd:,.2f} | 161.8%: ${fib_ext_1618_usd:,.2f}"
                            patrones_detectados.insert(0, f"Extensión Fibo 127.2% (${fib_ext_1272_usd:,.2f})")
                        elif abs(p_actual - fib_618_usd) / p_actual <= 0.03:
                            fib_estado_str = f"Zona Dorada 61.8% (${fib_618_usd:,.2f})"
                            patrones_detectados.insert(0, f"Retroceso Fibo 61.8% (${fib_618_usd:,.2f})")
                        elif abs(p_actual - fib_500_usd) / p_actual <= 0.03:
                            fib_estado_str = f"Retroceso 50.0% (${fib_500_usd:,.2f})"
                            patrones_detectados.insert(0, f"Retroceso Fibo 50.0% (${fib_500_usd:,.2f})")
                        elif abs(p_actual - fib_382_usd) / p_actual <= 0.03:
                            fib_estado_str = f"Retroceso 38.2% (${fib_382_usd:,.2f})"
                            patrones_detectados.insert(0, f"Retroceso Fibo 38.2% (${fib_382_usd:,.2f})")
                        elif p_actual > fib_382_usd:
                            fib_estado_str = f"Sobre 38.2% (${fib_382_usd:,.2f}) · 61.8%: ${fib_618_usd:,.2f}"
                        elif p_actual > fib_618_usd:
                            fib_estado_str = f"Entre 38.2% (${fib_382_usd:,.2f}) y 61.8% (${fib_618_usd:,.2f})"
                        else:
                            fib_estado_str = f"Debajo de 61.8% (${fib_618_usd:,.2f})"
                    else:
                        # Impulso bajista previo: los retrocesos actúan como resistencias de rebote
                        if abs(p_actual - fib_618_usd) / p_actual <= 0.03:
                            fib_estado_str = f"Techo Rebote 61.8% (${fib_618_usd:,.2f})"
                        elif abs(p_actual - fib_382_usd) / p_actual <= 0.03:
                            fib_estado_str = f"Techo Rebote 38.2% (${fib_382_usd:,.2f})"
                        else:
                            fib_estado_str = f"Rebote 38.2%: ${fib_382_usd:,.2f} | 61.8%: ${fib_618_usd:,.2f}"

                patron_chartista = " | ".join(patrones_detectados[:2]) if patrones_detectados else f"ATH: ${ath:,.2f} ({dist_ath:+.1f}%)"

                # Si rompe máximos históricos (ATH), usar Extensión Fibo 127.2% como objetivo técnico real
                objetivo_tecnico_usd = resistencia_usd
                if dist_ath is not None and dist_ath >= -1.5 and fib_ext_1272_usd and fib_ext_1272_usd > p_actual:
                    objetivo_tecnico_usd = fib_ext_1272_usd

                stop_atr_usd = round(max(0.01, soporte_usd - (1.5 * atr14)), 2)
                dist_soporte_pct = round(((p_actual / soporte_usd) - 1.0) * 100.0, 2) if soporte_usd > 0 else None
                pot_resistencia_pct = round(((objetivo_tecnico_usd / p_actual) - 1.0) * 100.0, 2) if p_actual > 0 else None

                riesgo_usd = max(0.01, p_actual - stop_atr_usd)
                beneficio_usd = max(0.0, objetivo_tecnico_usd - p_actual)
                rr_ratio = round(beneficio_usd / riesgo_usd, 2) if riesgo_usd > 0 else None

                # Traducción a pesos por CEDEAR usando ratio oficial y CCL de mercado
                if cedear_info and cedear_info.get("ratio") and ccl_mercado_live and ccl_mercado_live > 0:
                    ratio_c = float(cedear_info["ratio"])
                    soporte_cedear_ars = round((soporte_usd / ratio_c) * ccl_mercado_live, 2)
                    resistencia_cedear_ars = round((resistencia_usd / ratio_c) * ccl_mercado_live, 2)
                    if fib_618_usd:
                        fib_cedear_ars = round((fib_618_usd / ratio_c) * ccl_mercado_live, 2)

                # 7. Fuerza Relativa 6M vs SPY
                if retornos_spy is not None and len(close_s) >= 126 and len(retornos_spy) >= 120:
                    ret_6m_act = (float(close_s.iloc[-1]) / float(close_s.iloc[-126])) - 1.0
                    ret_6m_spy = float((1.0 + retornos_spy.tail(126)).prod() - 1.0)
                    rs_spy_6m = round((ret_6m_act - ret_6m_spy) * 100.0, 2)

                # 8. Entry Score (0-100) integrando Tendencia/EMAs (30), RSI/MACD (25), DMI/ADX (20), RS SPY (15), R/R (10)
                en_soporte_fibo = (
                    ("Zona Dorada 61.8%" in fib_estado_str) or
                    ("Retroceso 50.0%" in fib_estado_str)
                )

                pts_tend = 12.0
                if sma200_val and sma50_val and ema21_val:
                    if p_actual > sma200_val and sma50_val > sma200_val:
                        if (dist_ema21 is not None and -3.0 <= dist_ema21 <= 3.0) or (dist_sma50 is not None and -4.5 <= dist_sma50 <= 4.5) or en_soporte_fibo:
                            pts_tend = 30.0
                        else:
                            pts_tend = 23.0
                    elif p_actual > sma200_val:
                        pts_tend = 22.0 if en_soporte_fibo else 18.0
                    elif (piso_multiple_usd and dist_soporte_pct is not None and dist_soporte_pct <= 4.0) or en_soporte_fibo:
                        pts_tend = 17.0
                    else:
                        pts_tend = 6.0

                pts_mom = 12.0
                if rsi_val is not None:
                    if 32.0 <= rsi_val <= 48.0: pts_mom = 21.0
                    elif rsi_val < 32.0: pts_mom = 19.0
                    elif 48.0 < rsi_val <= 62.0: pts_mom = 15.0
                    elif 62.0 < rsi_val <= 70.0: pts_mom = 9.0
                    else: pts_mom = 3.0
                if "Alcista" in macd_estado:
                    pts_mom = min(25.0, pts_mom + 4.0)

                pts_dmi = 10.0
                if adx_val is not None and di_plus_val is not None and di_minus_val is not None:
                    if di_plus_val > di_minus_val and adx_val >= 25.0:
                        pts_dmi = 20.0
                    elif di_plus_val > di_minus_val and adx_val >= 18.0:
                        pts_dmi = 15.0
                    elif di_minus_val > di_plus_val and adx_val >= 25.0:
                        pts_dmi = 3.0
                    else:
                        pts_dmi = 9.0

                pts_rs = 8.0
                if rs_spy_6m is not None:
                    if rs_spy_6m >= 10.0: pts_rs = 15.0
                    elif rs_spy_6m >= 0.0: pts_rs = 11.0
                    elif rs_spy_6m >= -10.0: pts_rs = 6.0
                    else: pts_rs = 2.0

                pts_rr = 5.0
                if rr_ratio is not None:
                    if rr_ratio >= 2.2: pts_rr = 10.0
                    elif rr_ratio >= 1.5: pts_rr = 8.0
                    elif rr_ratio >= 1.0: pts_rr = 5.0
                    else: pts_rr = 2.0

                entry_score = int(round(min(100.0, max(0.0, pts_tend + pts_mom + pts_dmi + pts_rs + pts_rr))))
                entry_breakdown = (
                    f"Tendencia {int(round(pts_tend))}/30 · Momentum {int(round(pts_mom))}/25 · "
                    f"Fuerza ADX {int(round(pts_dmi))}/20 · Rel. SPY {int(round(pts_rs))}/15 · Benef./Riesgo {int(round(pts_rr))}/10"
                )
                if entry_score >= 78:
                    entry_label = "Muy bueno para acumular"
                elif entry_score >= 62:
                    entry_label = "Bueno para acumular por tramos"
                elif entry_score >= 45:
                    entry_label = "Neutral — esperar confirmación"
                else:
                    entry_label = "Desfavorable — evitar o esperar"

                # 9. Propuesta Explicita de ENTRADA / MANTENER / SALIDA (Mediano y Largo Plazo)
                es_alcista_est = ("Etapa 2" in tend_semanal) or (sma200_val is not None and p_actual > sma200_val)
                es_bajista_est = ("Etapa 4" in tend_semanal) and (sma200_val is not None and p_actual < sma200_val)
                dmi_bajista_fuerte = (di_minus_val is not None and di_plus_val is not None and di_minus_val > di_plus_val and (adx_val or 0) >= 23.0)
                dmi_alcista = (di_plus_val is not None and di_minus_val is not None and di_plus_val > di_minus_val)
                prima_ccl_act = cedear_info.get("prima_pct") if cedear_info else None

                en_ext_1618 = (fib_ext_1618_usd is not None and p_actual >= fib_ext_1618_usd * 0.985)

                if es_bajista_est or (sma200_val is not None and p_actual < sma200_val and "Bajista" in macd_estado and dmi_bajista_fuerte):
                    dictamen_tec = "🔴 SALIDA / EVITAR (Quiebre estructural y DMI bajista)"
                elif rsi_val >= 70 and en_ext_1618:
                    dictamen_tec = "🟠 TOMA PARCIAL (Objetivo Extensión Fibo 161.8% alcanzado)"
                elif rsi_val >= 72 and (pot_resistencia_pct is not None and pot_resistencia_pct <= 3.0):
                    dictamen_tec = "🟠 TOMA PARCIAL / SALIDA (Sobrecompra en resistencia)"
                elif es_alcista_est and rsi_val > 68:
                    dictamen_tec = "🟡 MANTENER / NO PERSEGUIR (Extendido, esperar EMA21)"
                elif es_alcista_est and dist_ath is not None and dist_ath >= -2.0 and (rvol_val is not None and rvol_val >= 1.25) and dmi_alcista:
                    if prima_ccl_act is not None and prima_ccl_act >= 2.5:
                        dictamen_tec = "🟡 RUPTURA ATH USD (Esperar compresión prima CCL)"
                    else:
                        dictamen_tec = "🟢 ENTRADA (Ruptura Máx. Histórico → Obj. Fibo 127.2%)"
                elif (es_alcista_est or piso_multiple_usd is not None) and (
                    (dist_ema21 is not None and -2.5 <= dist_ema21 <= 3.0) or
                    (dist_sma50 is not None and -4.5 <= dist_sma50 <= 3.5) or
                    (dist_soporte_pct is not None and dist_soporte_pct <= 5.5) or
                    en_soporte_fibo
                ) and not dmi_bajista_fuerte:
                    if prima_ccl_act is not None and prima_ccl_act >= 2.5:
                        dictamen_tec = "🟡 BUEN PISO USD (Prima CCL elevada > 2.5%)"
                    else:
                        if "Zona Dorada 61.8%" in fib_estado_str:
                            soporte_tag = "Zona Dorada Fibo 61.8%"
                        elif "Retroceso 50.0%" in fib_estado_str:
                            soporte_tag = "Retroceso Fibo 50.0%"
                        elif piso_multiple_usd:
                            soporte_tag = "Doble/Triple Piso"
                        else:
                            soporte_tag = "Piso Dinámico EMA21/SMA50"
                        dictamen_tec = f"🟢 ENTRADA (Acumulación en {soporte_tag})"
                elif es_alcista_est:
                    dictamen_tec = "🟡 MANTENER (Tendencia sana, esperar retroceso)"
                else:
                    dictamen_tec = "🟡 ESPERAR CONFIRMACIÓN (Lateral / Sin tendencia)"

                # 9b. Checklist de Entrada (4 Pilares: Volumen, MACD, RSI 44-55, DMI con ADX >= 20)
                checklist_entrada = []
                checklist_ok = 0

                if rvol_val is not None:
                    if rvol_val >= 1.2:
                        vol_estado = "🟢 Coincide"
                        vol_lectura = f"Volumen {rvol_val:.2f}x (≥ 1.2x media 20d): confirma interés comprador."
                        checklist_ok += 1
                    elif rvol_val >= 1.0:
                        vol_estado = "🟡 Neutral"
                        vol_lectura = f"Volumen {rvol_val:.2f}x (en línea con la media, falta confirmación)."
                    else:
                        vol_estado = "🔴 No coincide"
                        vol_lectura = f"Volumen {rvol_val:.2f}x (bajo la media de 20 ruedas)."
                    checklist_entrada.append({
                        "Indicador": "Volumen (RVOL 20d)",
                        "Valor Actual": f"{rvol_val:.2f}x",
                        "Situación": vol_estado,
                        "Interpretación": vol_lectura
                    })

                try:
                    macd_diff = (macd_line - signal_line).dropna()
                    if len(macd_diff) >= 6:
                        macd_act = float(macd_diff.iloc[-1])
                        cruzo_reciente = any(
                            float(macd_diff.iloc[i]) > 0 and float(macd_diff.iloc[i - 1]) <= 0
                            for i in range(-5, 0)
                        )
                        if cruzo_reciente and macd_act > 0:
                            macd_sit = "🟢 Cruce reciente"
                            macd_lec = "Línea azul cruzó sobre la roja en las últimas 5 ruedas."
                            checklist_ok += 1
                        elif macd_act > 0:
                            macd_sit = "🟡 Vigente"
                            macd_lec = "Línea azul sobre la roja (cruce ocurrido hace más de 5 ruedas)."
                        else:
                            macd_sit = "🔴 En contra"
                            macd_lec = "Línea azul por debajo de la roja (sin señal de entrada)."
                        checklist_entrada.append({
                            "Indicador": "MACD (12, 26, 9)",
                            "Valor Actual": f"{float(macd_line.iloc[-1]):.2f} / {float(signal_line.iloc[-1]):.2f}",
                            "Situación": macd_sit,
                            "Interpretación": macd_lec
                        })
                except Exception:
                    pass

                if rsi_val is not None:
                    if 44.0 <= rsi_val <= 55.0:
                        rsi_sit = "🟢 Coincide"
                        rsi_lec = f"RSI {rsi_val:.1f} dentro de la zona bisagra (44–55)."
                        checklist_ok += 1
                    elif rsi_val < 44.0:
                        rsi_sit = "🟡 Por debajo"
                        rsi_lec = f"RSI {rsi_val:.1f} (< 44): aún sin recuperar zona neutral."
                    else:
                        rsi_sit = "🔴 Extendido"
                        rsi_lec = f"RSI {rsi_val:.1f} (> 55): fuera del rango de inicio 44–55."
                    checklist_entrada.append({
                        "Indicador": "RSI (14d)",
                        "Valor Actual": f"{rsi_val:.1f}",
                        "Situación": rsi_sit,
                        "Interpretación": rsi_lec
                    })

                try:
                    if len(df_h) >= 28 and adx_val is not None and di_plus_val is not None and di_minus_val is not None:
                        di_diff = (plus_di_s - minus_di_s).dropna()
                        cruzo_dmi_rec = len(di_diff) >= 6 and any(
                            float(di_diff.iloc[i]) > 0 and float(di_diff.iloc[i - 1]) <= 0
                            for i in range(-5, 0)
                        )
                        if di_plus_val > di_minus_val and adx_val >= 20.0:
                            if cruzo_dmi_rec:
                                dmi_sit = "🟢 Cruce reciente + Fuerza"
                                dmi_lec = f"+DI ({di_plus_val:.1f}) cruzó sobre -DI ({di_minus_val:.1f}) con ADX {adx_val:.0f} (≥ 20)."
                            else:
                                dmi_sit = "🟡 Vigente + Fuerza"
                                dmi_lec = f"+DI ({di_plus_val:.1f}) sobre -DI ({di_minus_val:.1f}) con ADX {adx_val:.0f} (tendencia ya iniciada)."
                            checklist_ok += 1
                        elif di_plus_val > di_minus_val and adx_val < 20.0:
                            dmi_sit = "🟡 Sin fuerza (ADX < 20)"
                            dmi_lec = f"+DI sobre -DI, pero ADX {adx_val:.0f} no confirma tendencia fuerte."
                        else:
                            dmi_sit = "🔴 En contra"
                            dmi_lec = f"-DI ({di_minus_val:.1f}) domina sobre +DI ({di_plus_val:.1f}) | ADX {adx_val:.0f}."
                        checklist_entrada.append({
                            "Indicador": "DMI / ADX (14d)",
                            "Valor Actual": f"+DI {di_plus_val:.1f} / -DI {di_minus_val:.1f} (ADX {adx_val:.0f})",
                            "Situación": dmi_sit,
                            "Interpretación": dmi_lec
                        })
                except Exception:
                    pass

                # 10. Serie compacta (últimas 252 ruedas) para el gráfico interactivo individual
                df_chart_src = pd.DataFrame({
                    "Fecha": close_s.index,
                    "Precio": close_s.values,
                    "EMA9": ema9_s.values,
                    "EMA21": ema21_s.values,
                    "SMA50": sma50_s.values,
                    "SMA200": sma200_s.values,
                    "RSI": rsi_series.values
                }).tail(252)
                for _, r_c in df_chart_src.iterrows():
                    chart_records.append({
                        "Fecha": r_c["Fecha"].strftime("%Y-%m-%d") if hasattr(r_c["Fecha"], "strftime") else str(r_c["Fecha"])[:10],
                        "Precio": round(float(r_c["Precio"]), 2),
                        "EMA9": round(float(r_c["EMA9"]), 2) if pd.notna(r_c["EMA9"]) else None,
                        "EMA21": round(float(r_c["EMA21"]), 2) if pd.notna(r_c["EMA21"]) else None,
                        "SMA50": round(float(r_c["SMA50"]), 2) if pd.notna(r_c["SMA50"]) else None,
                        "SMA200": round(float(r_c["SMA200"]), 2) if pd.notna(r_c["SMA200"]) else None,
                        "RSI": round(float(r_c["RSI"]), 1) if pd.notna(r_c["RSI"]) else None,
                    })
        except Exception:
            pass
        
        # Construir textos auto-explicativos (Lectura rápida en 5 segundos)
        if dist_ema21 is not None and dist_sma50 is not None:
            if -5.0 <= dist_sma50 <= 3.0:
                txt_corto_med = f"Retroceso sano cerca de media ({dist_ema21:+.1f}% EMA21 / {dist_sma50:+.1f}% SMA50)"
            elif dist_sma50 < -5.0:
                txt_corto_med = f"Descuento fuerte bajo medias ({dist_ema21:+.1f}% EMA21 / {dist_sma50:+.1f}% SMA50)"
            elif dist_sma50 > 12.0:
                txt_corto_med = f"Extendido al alza ({dist_ema21:+.1f}% EMA21 / {dist_sma50:+.1f}% SMA50)"
            else:
                txt_corto_med = f"Sobre medias ({dist_ema21:+.1f}% EMA21 / {dist_sma50:+.1f}% SMA50)"
        else:
            txt_corto_med = "-"

        if dist_sma is not None:
            if 0.0 <= dist_sma <= 10.0:
                txt_largo_200 = f"Zona óptima sobre piso largo plazo ({dist_sma:+.1f}% vs SMA200)"
            elif dist_sma > 10.0:
                txt_largo_200 = f"Alcista sobre SMA200 ({dist_sma:+.1f}%)"
            elif -8.0 <= dist_sma < 0.0:
                txt_largo_200 = f"Testeando piso largo plazo ({dist_sma:+.1f}% vs SMA200)"
            else:
                txt_largo_200 = f"Debajo de tendencia largo plazo ({dist_sma:+.1f}% vs SMA200)"
        else:
            txt_largo_200 = "-"

        if dist_ath is not None:
            if dist_ath >= -2.0:
                txt_ath = f"En máximos históricos ({dist_ath:+.1f}% vs ATH)"
            elif dist_ath >= -15.0:
                txt_ath = f"Corrección leve desde máximo ({dist_ath:+.1f}% vs ATH)"
            else:
                txt_ath = f"Descuento amplio desde máximo ({dist_ath:+.1f}% vs ATH)"
        else:
            txt_ath = "-"

        if rsi_val is not None:
            if rsi_val < 30.0:
                txt_mom = f"Sobreventa RSI {rsi_val:.1f} · MACD {macd_estado}"
            elif rsi_val <= 45.0:
                txt_mom = f"Zona baja/oportunidad RSI {rsi_val:.1f} · MACD {macd_estado}"
            elif rsi_val <= 68.0:
                txt_mom = f"Neutral RSI {rsi_val:.1f} · MACD {macd_estado}"
            else:
                txt_mom = f"Sobrecompra RSI {rsi_val:.1f} · MACD {macd_estado}"
        else:
            txt_mom = "-"

        if rvol_val is not None:
            if rvol_val >= 1.35:
                txt_vol = f"Alto / interés institucional ({rvol_val:.2f}x del prom.)"
            elif rvol_val >= 0.75:
                txt_vol = f"Estable / normal ({rvol_val:.2f}x del prom.)"
            else:
                txt_vol = f"Bajo / sin presión vendedora ({rvol_val:.2f}x del prom.)"
        else:
            txt_vol = "-"

        if rr_ratio is not None and stop_atr_usd is not None:
            if rr_ratio >= 2.0:
                txt_rr = f"Favorable: ganas ${rr_ratio:.2f} por cada $1 de riesgo (Stop ${stop_atr_usd:,.2f})"
            elif rr_ratio >= 1.2:
                txt_rr = f"Aceptable: ganas ${rr_ratio:.2f} por cada $1 de riesgo (Stop ${stop_atr_usd:,.2f})"
            else:
                txt_rr = f"Ajustado: ganas ${rr_ratio:.2f} por cada $1 de riesgo (Stop ${stop_atr_usd:,.2f})"
        else:
            txt_rr = "-"

        datos_tecnicos.append({
            "Ticker": ticker,
            "Empresa": nombre_empresa,
            "Tendencia Semanal": tend_semanal,
            "Posición Corto/Mediano Plazo": txt_corto_med,
            "Posición Largo Plazo (SMA 200d)": txt_largo_200,
            "Distancia Máximo Histórico": txt_ath,

            "Estructura (18 meses)": patron_chartista,
            "Corrección Fibonacci (18m)": f"{fib_estado_str} (61.8% CEDEAR: ${fib_cedear_ars:,.0f})" if (fib_estado_str != "-" and fib_cedear_ars) else fib_estado_str,
            "Piso Clave USD (CEDEAR ARS)": f"${soporte_usd:,.2f} (${soporte_cedear_ars:,.0f})" if (soporte_usd and soporte_cedear_ars) else (f"${soporte_usd:,.2f}" if soporte_usd else "-"),
            "Próximo Techo USD (CEDEAR ARS)": f"${resistencia_usd:,.2f} (${resistencia_cedear_ars:,.0f})" if (resistencia_usd and resistencia_cedear_ars) else (f"${resistencia_usd:,.2f}" if resistencia_usd else "-"),
            "Relación Beneficio / Riesgo": txt_rr,
            "Puntaje de Entrada (0-100)": f"{entry_score} / 100 — {entry_label}",
            "Conclusión / Qué Hacer": dictamen_tec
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
            "dist_sma50": dist_sma50, "dist_ema21": dist_ema21, "dist_ath": dist_ath, "rs_spy_6m": rs_spy_6m,
            "tend_semanal": tend_semanal, "macd_estado": macd_estado, "dmi_estado": dmi_estado,
            "rvol_val": rvol_val, "patron_chartista": patron_chartista,
            "tipo_piso_str": tipo_piso_str, "tipo_techo_str": tipo_techo_str,
            "soporte_usd": soporte_usd, "resistencia_usd": resistencia_usd, "stop_atr_usd": stop_atr_usd,
            "soporte_cedear_ars": soporte_cedear_ars, "resistencia_cedear_ars": resistencia_cedear_ars,
            "fib_382_usd": fib_382_usd, "fib_500_usd": fib_500_usd, "fib_618_usd": fib_618_usd,
            "fib_ext_1272_usd": fib_ext_1272_usd, "fib_ext_1618_usd": fib_ext_1618_usd,
            "fib_estado_str": fib_estado_str,
            "rr_ratio": rr_ratio, "dictamen_tec": dictamen_tec,
            "entry_score": entry_score, "entry_label": entry_label,
            "entry_breakdown": locals().get("entry_breakdown", ""),
            "checklist_entrada": checklist_entrada,
            "checklist_ok": checklist_ok,
            "chart_records": chart_records,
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



SECTOR_TO_ETF = {
    "Technology": "XLK",
    "Information Technology": "XLK",
    "Financial Services": "XLF",
    "Financials": "XLF",
    "Energy": "XLE",
    "Healthcare": "XLV",
    "Health Care": "XLV",
    "Consumer Cyclical": "XLY",
    "Consumer Discretionary": "XLY",
    "Consumer Defensive": "XLP",
    "Consumer Staples": "XLP",
    "Industrials": "XLI",
    "Basic Materials": "XLB",
    "Materials": "XLB",
    "Communication Services": "XLC",
    "Utilities": "XLU",
    "Real Estate": "XLRE",
}

def _calcular_wma(series, window):
    """Media Móvil Ponderada (Weighted Moving Average)."""
    if series is None or len(series) < window:
        return pd.Series(index=series.index if series is not None else [], dtype=float)
    weights = np.arange(1, window + 1, dtype=float)
    w_sum = weights.sum()
    return series.rolling(window).apply(lambda x: np.dot(x, weights) / w_sum, raw=True)

def _calcular_max_drawdown(close_s):
    """Calcula el máximo drawdown porcentual y el rango aproximado de fechas."""
    if close_s is None or len(close_s) < 5:
        return None, None, None
    roll_max = close_s.cummax()
    dd = (close_s / roll_max) - 1.0
    min_dd = float(dd.min())
    trough_date = dd.idxmin()
    peak_date = close_s.loc[:trough_date].idxmax()
    t_str = trough_date.strftime("%Y-%m") if hasattr(trough_date, "strftime") else str(trough_date)[:7]
    p_str = peak_date.strftime("%Y-%m") if hasattr(peak_date, "strftime") else str(peak_date)[:7]
    return round(min_dd * 100.0, 1), p_str, t_str

def _calcular_fibo_ventana(df_h, dias_ventana, p_actual):
    """Calcula retrocesos y extensiones de Fibonacci para una ventana dada (en ruedas)."""
    sub = df_h.tail(dias_ventana) if dias_ventana else df_h
    if sub is None or len(sub) < 20:
        return None
    lows = sub['Low'] if 'Low' in sub.columns else sub['Close']
    highs = sub['High'] if 'High' in sub.columns else sub['Close']
    sw_low = float(lows.min())
    sw_high = float(highs.max())
    rango = sw_high - sw_low
    if rango <= 0 or sw_high <= 0:
        return None
    f382 = round(sw_high - 0.382 * rango, 2)
    f500 = round(sw_high - 0.500 * rango, 2)
    f618 = round(sw_high - 0.618 * rango, 2)
    ext1272 = round(sw_high + 0.272 * rango, 2)
    ext1618 = round(sw_high + 0.618 * rango, 2)
    if abs(p_actual - f618) / p_actual <= 0.03:
        estado = f"Zona Dorada 61.8% (${f618:,.2f})"
    elif abs(p_actual - f500) / p_actual <= 0.03:
        estado = f"Retroceso 50.0% (${f500:,.2f})"
    elif abs(p_actual - f382) / p_actual <= 0.03:
        estado = f"Retroceso 38.2% (${f382:,.2f})"
    else:
        estado = f"38.2%: ${f382:,.2f} | 50.0%: ${f500:,.2f} | 61.8%: ${f618:,.2f}"
    return {
        "low": round(sw_low, 2),
        "high": round(sw_high, 2),
        "f382": f382,
        "f500": f500,
        "f618": f618,
        "ext1272": ext1272,
        "ext1618": ext1618,
        "estado": estado,
    }

@st.cache_data(ttl=1800, show_spinner=False)
def analizar_ticker_tecnico_individual(ticker):
    """
    Descarga liviana (solo historial OHLCV diario) para la sección independiente de Análisis Técnico.
    Calcula EMAs (9/21), SMAs (50/200), Weinstein semanal, RSI (14d), MACD (12/26/9),
    DMI/ADX (14d), RVOL (20d), Fibonacci, Pisos/Techos, Stop ATR, Entry Score y Checklist de 4 Pilares.
    """
    if not ticker:
        return None
    ticker = str(ticker).upper().strip()
    sesion = _crear_sesion_yahoo()
    accion = yf.Ticker(ticker, session=sesion)

    try:
        hist = accion.history(period="max")
    except Exception:
        hist = pd.DataFrame()

    if hist is None or hist.empty or len(hist) < 14:
        return None

    df_h = hist[['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close']).copy()
    if len(df_h) < 14:
        return None

    close_s = df_h['Close']
    high_s = df_h['High'] if 'High' in df_h.columns else close_s
    low_s = df_h['Low'] if 'Low' in df_h.columns else close_s
    vol_s = df_h['Volume'] if 'Volume' in df_h.columns else pd.Series(dtype=float)

    p_actual = float(close_s.iloc[-1])
    ath = float(close_s.max())
    dist_ath = ((p_actual / ath) - 1.0) * 100.0 if ath > 0 else None

    ema9_s = close_s.ewm(span=9, adjust=False).mean()
    ema21_s = close_s.ewm(span=21, adjust=False).mean()
    ema50_s = close_s.ewm(span=50, adjust=False).mean()
    ema200_s = close_s.ewm(span=200, adjust=False).mean()

    ema9_val = float(ema9_s.iloc[-1]) if len(close_s) >= 9 and pd.notna(ema9_s.iloc[-1]) else None
    ema21_val = float(ema21_s.iloc[-1]) if len(close_s) >= 21 and pd.notna(ema21_s.iloc[-1]) else None
    ema21_prev5 = float(ema21_s.iloc[-6]) if len(close_s) >= 26 and pd.notna(ema21_s.iloc[-6]) else None
    sma50_val = float(ema50_s.iloc[-1]) if len(close_s) >= 50 and pd.notna(ema50_s.iloc[-1]) else None
    sma50_prev10 = float(ema50_s.iloc[-11]) if len(close_s) >= 60 and pd.notna(ema50_s.iloc[-11]) else None
    sma200_val = float(ema200_s.iloc[-1]) if len(close_s) >= 200 and pd.notna(ema200_s.iloc[-1]) else None

    dist_ema9 = ((p_actual / ema9_val) - 1.0) * 100.0 if (ema9_val and ema9_val > 0) else None
    dist_ema21 = ((p_actual / ema21_val) - 1.0) * 100.0 if (ema21_val and ema21_val > 0) else None
    dist_sma50 = ((p_actual / sma50_val) - 1.0) * 100.0 if (sma50_val and sma50_val > 0) else None
    dist_sma = ((p_actual / sma200_val) - 1.0) * 100.0 if (sma200_val and sma200_val > 0) else None

    tend_semanal = "Sin datos semanales"
    try:
        close_w = close_s.resample('W-FRI').last().dropna()
        if len(close_w) >= 34:
            sma30w_s = close_w.rolling(window=30).mean()
            sma30w_act = float(sma30w_s.iloc[-1])
            sma30w_prev = float(sma30w_s.iloc[-5])
            pendiente_w = (sma30w_act / sma30w_prev) - 1.0 if sma30w_prev > 0 else 0.0
            if p_actual > sma30w_act and pendiente_w > 0.003:
                tend_semanal = "Alcista ▲"
            elif p_actual < sma30w_act and pendiente_w < -0.003:
                tend_semanal = "Bajista ▼"
            else:
                tend_semanal = "Lateral ●"
    except Exception:
        pass

    delta = close_s.diff()
    gain = delta.where(delta > 0, 0.0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0.0)).ewm(alpha=1/14, adjust=False).mean()
    rs_series = gain / loss.replace(0, np.nan)
    rsi_series = (100.0 - (100.0 / (1.0 + rs_series))).fillna(100.0)
    rsi_val = float(rsi_series.iloc[-1])

    ema12 = close_s.ewm(span=12, adjust=False).mean()
    ema26 = close_s.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    macd_hist = float(macd_line.iloc[-1] - signal_line.iloc[-1])
    macd_estado = ("Alcista ▲" if macd_hist > 0 else "Alcista") if float(macd_line.iloc[-1]) > float(signal_line.iloc[-1]) else "Bajista ▼"

    tr_s = pd.concat([
        high_s - low_s,
        (high_s - close_s.shift(1)).abs(),
        (low_s - close_s.shift(1)).abs()
    ], axis=1).max(axis=1)
    atr14_s = tr_s.ewm(alpha=1/14, adjust=False).mean()
    atr14 = float(atr14_s.iloc[-1]) if len(tr_s) >= 14 else (p_actual * 0.03)

    adx_val, di_plus_val, di_minus_val = None, None, None
    plus_di_s, minus_di_s = None, None
    dmi_estado = "-"
    if len(df_h) >= 28:
        up_move = high_s.diff()
        down_move = -low_s.diff()
        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
        atr_safe = atr14_s.replace(0, np.nan)
        plus_di_s = 100.0 * (plus_dm.ewm(alpha=1/14, adjust=False).mean() / atr_safe)
        minus_di_s = 100.0 * (minus_dm.ewm(alpha=1/14, adjust=False).mean() / atr_safe)
        dx_s = 100.0 * ((plus_di_s - minus_di_s).abs() / (plus_di_s + minus_di_s).replace(0, np.nan))
        adx_s = dx_s.ewm(alpha=1/14, adjust=False).mean()
        if pd.notna(adx_s.iloc[-1]) and pd.notna(plus_di_s.iloc[-1]) and pd.notna(minus_di_s.iloc[-1]):
            adx_val = round(float(adx_s.iloc[-1]), 1)
            di_plus_val = round(float(plus_di_s.iloc[-1]), 1)
            di_minus_val = round(float(minus_di_s.iloc[-1]), 1)
            if adx_val >= 25.0:
                dmi_estado = f"Tendencia alcista con fuerza (ADX {adx_val:.0f})" if di_plus_val > di_minus_val else f"Tendencia bajista con fuerza (ADX {adx_val:.0f})"
            elif adx_val >= 20.0:
                dmi_estado = f"Tendencia alcista moderada / estable (ADX {adx_val:.0f})" if di_plus_val > di_minus_val else f"Tendencia bajista moderada (ADX {adx_val:.0f})"
            else:
                dmi_estado = f"Sin fuerza / lateralizando (ADX {adx_val:.0f})"

    rvol_val = None
    if not vol_s.empty and len(vol_s) >= 20:
        vol_prom20 = float(vol_s.tail(20).mean())
        if vol_prom20 > 0:
            rvol_val = round(float(vol_s.iloc[-1]) / vol_prom20, 2)

    ventana_chart = df_h.tail(378)
    lows_w = ventana_chart['Low'] if 'Low' in ventana_chart.columns else ventana_chart['Close']
    highs_w = ventana_chart['High'] if 'High' in ventana_chart.columns else ventana_chart['Close']

    pivotes_min = []
    roll_min_15 = lows_w.rolling(15, center=True).min()
    for idx_i in range(len(lows_w)):
        if pd.notna(roll_min_15.iloc[idx_i]) and lows_w.iloc[idx_i] == roll_min_15.iloc[idx_i]:
            val_m = float(lows_w.iloc[idx_i])
            if not pivotes_min or (idx_i - pivotes_min[-1][0]) >= 15:
                pivotes_min.append((idx_i, val_m))
            elif val_m < pivotes_min[-1][1]:
                pivotes_min[-1] = (idx_i, val_m)

    pivotes_max = []
    roll_max_15 = highs_w.rolling(15, center=True).max()
    for idx_i in range(len(highs_w)):
        if pd.notna(roll_max_15.iloc[idx_i]) and highs_w.iloc[idx_i] == roll_max_15.iloc[idx_i]:
            val_x = float(highs_w.iloc[idx_i])
            if not pivotes_max or (idx_i - pivotes_max[-1][0]) >= 15:
                pivotes_max.append((idx_i, val_x))
            elif val_x > pivotes_max[-1][1]:
                pivotes_max[-1] = (idx_i, val_x)

    piso_multiple_usd, techo_multiple_usd = None, None
    patrones_detectados = []
    if len(pivotes_min) >= 2:
        ultimos_mins = pivotes_min[-6:]
        mejor_c = []
        for _, base_v in ultimos_mins:
            cl = [v for _, v in ultimos_mins if abs(v - base_v) / base_v <= 0.025]
            if len(cl) >= len(mejor_c):
                mejor_c = cl
        if len(mejor_c) >= 3:
            piso_multiple_usd = round(float(np.mean(mejor_c)), 2)
            patrones_detectados.append(f"Triple Piso (${piso_multiple_usd:,.2f})")
        elif len(mejor_c) == 2:
            piso_multiple_usd = round(float(np.mean(mejor_c)), 2)
            patrones_detectados.append(f"Doble Piso (${piso_multiple_usd:,.2f})")

    if len(pivotes_max) >= 2:
        ultimos_maxs = pivotes_max[-6:]
        mejor_cx = []
        for _, base_x in ultimos_maxs:
            cl = [v for _, v in ultimos_maxs if abs(v - base_x) / base_x <= 0.025]
            if len(cl) >= len(mejor_cx):
                mejor_cx = cl
        if len(mejor_cx) >= 3:
            techo_multiple_usd = round(float(np.mean(mejor_cx)), 2)
            patrones_detectados.append(f"Triple Techo (${techo_multiple_usd:,.2f})")
        elif len(mejor_cx) == 2:
            techo_multiple_usd = round(float(np.mean(mejor_cx)), 2)
            patrones_detectados.append(f"Doble Techo (${techo_multiple_usd:,.2f})")

    soportes_cand = [v for _, v in pivotes_min if v < p_actual * 0.99]
    if piso_multiple_usd and piso_multiple_usd < p_actual * 1.02:
        soporte_usd = piso_multiple_usd
    elif soportes_cand:
        soporte_usd = round(max(soportes_cand[-3:]), 2)
    else:
        soporte_usd = round(float(lows_w.tail(252).quantile(0.12)), 2)
    if soporte_usd >= p_actual:
        soporte_usd = round(p_actual * 0.92, 2)

    techos_cand = [v for _, v in pivotes_max if v > p_actual * 1.01]
    if techo_multiple_usd and techo_multiple_usd > p_actual * 0.985:
        resistencia_usd = techo_multiple_usd
    elif techos_cand:
        resistencia_usd = round(min(techos_cand[-3:]), 2)
    else:
        resistencia_usd = round(ath, 2)
    if resistencia_usd <= p_actual:
        resistencia_usd = round(max(ath, p_actual * 1.10), 2)

    ema21_alc = ema21_val is not None and ema21_prev5 is not None and ema21_val > ema21_prev5
    sma50_alc = sma50_val is not None and sma50_prev10 is not None and sma50_val > sma50_prev10
    if ema21_alc and dist_ema21 is not None and -2.5 <= dist_ema21 <= 3.0:
        tipo_piso_str = f"Dinámico EMA21 (${ema21_val:,.2f})"
    elif sma50_alc and dist_sma50 is not None and -3.5 <= dist_sma50 <= 3.5:
        tipo_piso_str = f"Dinámico SMA50 (${sma50_val:,.2f})"
    elif piso_multiple_usd:
        tipo_piso_str = f"Estático Múltiple (${soporte_usd:,.2f})"
    else:
        tipo_piso_str = f"Estático Pivote (${soporte_usd:,.2f})"

    tipo_techo_str = f"En Máx. Histórico ATH (${ath:,.2f})" if (dist_ath is not None and dist_ath >= -1.5) else f"Estático (${resistencia_usd:,.2f})"

    fib_382_usd, fib_500_usd, fib_618_usd, fib_ext_1272_usd, fib_ext_1618_usd = None, None, None, None, None
    fib_estado_str = "-"
    swing_low_fib = float(lows_w.min())
    swing_high_fib = float(highs_w.max())
    rango_fib = swing_high_fib - swing_low_fib
    if rango_fib > 0 and swing_high_fib > 0:
        fib_382_usd = round(swing_high_fib - 0.382 * rango_fib, 2)
        fib_500_usd = round(swing_high_fib - 0.500 * rango_fib, 2)
        fib_618_usd = round(swing_high_fib - 0.618 * rango_fib, 2)
        fib_ext_1272_usd = round(swing_high_fib + 0.272 * rango_fib, 2)
        fib_ext_1618_usd = round(swing_high_fib + 0.618 * rango_fib, 2)
        if abs(p_actual - fib_618_usd) / p_actual <= 0.03:
            fib_estado_str = f"Zona Dorada 61.8% (${fib_618_usd:,.2f})"
        elif abs(p_actual - fib_500_usd) / p_actual <= 0.03:
            fib_estado_str = f"Retroceso 50.0% (${fib_500_usd:,.2f})"
        elif abs(p_actual - fib_382_usd) / p_actual <= 0.03:
            fib_estado_str = f"Retroceso 38.2% (${fib_382_usd:,.2f})"
        else:
            fib_estado_str = f"38.2%: ${fib_382_usd:,.2f} | 61.8%: ${fib_618_usd:,.2f}"

    patron_chartista = " | ".join(patrones_detectados[:2]) if patrones_detectados else f"ATH: ${ath:,.2f} ({dist_ath:+.1f}%)"
    stop_atr_usd = round(max(0.01, soporte_usd - (1.5 * atr14)), 2)
    riesgo_usd = max(0.01, p_actual - stop_atr_usd)
    objetivo_tec = fib_ext_1272_usd if (dist_ath is not None and dist_ath >= -1.5 and fib_ext_1272_usd and fib_ext_1272_usd > p_actual) else resistencia_usd
    rr_ratio = round(max(0.0, objetivo_tec - p_actual) / riesgo_usd, 2) if riesgo_usd > 0 else None

    rs_spy_6m = None
    try:
        hist_spy = yf.Ticker("SPY", session=sesion).history(period="1y")['Close']
        if len(hist_spy) >= 126 and len(close_s) >= 126:
            ret_6m_act = (float(close_s.iloc[-1]) / float(close_s.iloc[-126])) - 1.0
            ret_6m_spy = (float(hist_spy.iloc[-1]) / float(hist_spy.iloc[-126])) - 1.0
            rs_spy_6m = round((ret_6m_act - ret_6m_spy) * 100.0, 2)
    except Exception:
        pass

    pts_tend = 30.0 if (sma200_val and sma50_val and p_actual > sma200_val and sma50_val > sma200_val and (dist_ema21 is None or -3.5 <= dist_ema21 <= 3.5)) else (23.0 if (sma200_val and sma50_val and p_actual > sma200_val and sma50_val > sma200_val) else (18.0 if (sma200_val and p_actual > sma200_val) else 8.0))
    pts_mom = 21.0 if (32.0 <= rsi_val <= 48.0) else (19.0 if rsi_val < 32.0 else (15.0 if rsi_val <= 62.0 else (9.0 if rsi_val <= 70.0 else 3.0)))
    if "Alcista" in macd_estado:
        pts_mom = min(25.0, pts_mom + 4.0)
    pts_dmi = 20.0 if (di_plus_val and di_minus_val and adx_val and di_plus_val > di_minus_val and adx_val >= 25.0) else (15.0 if (di_plus_val and di_minus_val and adx_val and di_plus_val > di_minus_val and adx_val >= 18.0) else 8.0)
    pts_rs = 15.0 if (rs_spy_6m is not None and rs_spy_6m >= 10.0) else (11.0 if (rs_spy_6m is not None and rs_spy_6m >= 0.0) else 6.0)
    pts_rr = 10.0 if (rr_ratio is not None and rr_ratio >= 2.2) else (8.0 if (rr_ratio is not None and rr_ratio >= 1.5) else 5.0)
    entry_score = int(round(min(100.0, max(0.0, pts_tend + pts_mom + pts_dmi + pts_rs + pts_rr))))
    entry_breakdown = (
        f"Tendencia {int(round(pts_tend))}/30 · Momentum {int(round(pts_mom))}/25 · "
        f"Fuerza ADX {int(round(pts_dmi))}/20 · Rel. SPY {int(round(pts_rs))}/15 · Benef./Riesgo {int(round(pts_rr))}/10"
    )

    checklist_entrada = []
    checklist_ok = 0
    if rvol_val is not None:
        if rvol_val >= 1.2:
            vol_estado, vol_lectura = "🟢 Coincide", f"Volumen {rvol_val:.2f}x (≥ 1.2x media 20d): confirma interés comprador."
            checklist_ok += 1
        elif rvol_val >= 1.0:
            vol_estado, vol_lectura = "🟡 Neutral", f"Volumen {rvol_val:.2f}x (en línea con la media, falta confirmación)."
        else:
            vol_estado, vol_lectura = "🔴 No coincide", f"Volumen {rvol_val:.2f}x (bajo la media de 20 ruedas)."
        checklist_entrada.append({"Indicador": "Volumen (RVOL 20d)", "Valor Actual": f"{rvol_val:.2f}x", "Situación": vol_estado, "Interpretación": vol_lectura})

    try:
        macd_diff = (macd_line - signal_line).dropna()
        if len(macd_diff) >= 6:
            macd_act = float(macd_diff.iloc[-1])
            cruzo_reciente = any(float(macd_diff.iloc[i]) > 0 and float(macd_diff.iloc[i - 1]) <= 0 for i in range(-5, 0))
            if cruzo_reciente and macd_act > 0:
                macd_sit, macd_lec = "🟢 Cruce reciente", "Línea azul cruzó sobre la roja en las últimas 5 ruedas."
                checklist_ok += 1
            elif macd_act > 0:
                macd_sit, macd_lec = "🟡 Vigente", "Línea azul sobre la roja (cruce ocurrido hace más de 5 ruedas)."
            else:
                macd_sit, macd_lec = "🔴 En contra", "Línea azul por debajo de la roja (sin señal de entrada)."
            checklist_entrada.append({"Indicador": "MACD (12, 26, 9)", "Valor Actual": f"{float(macd_line.iloc[-1]):.2f} / {float(signal_line.iloc[-1]):.2f}", "Situación": macd_sit, "Interpretación": macd_lec})
    except Exception:
        pass

    if 44.0 <= rsi_val <= 55.0:
        rsi_sit, rsi_lec = "🟢 Coincide", f"RSI {rsi_val:.1f} dentro de la zona bisagra (44–55)."
        checklist_ok += 1
    elif rsi_val < 44.0:
        rsi_sit, rsi_lec = "🟡 Por debajo", f"RSI {rsi_val:.1f} (< 44): aún sin recuperar zona neutral."
    else:
        rsi_sit, rsi_lec = "🔴 Extendido", f"RSI {rsi_val:.1f} (> 55): fuera del rango de inicio 44–55."
    checklist_entrada.append({"Indicador": "RSI (14d)", "Valor Actual": f"{rsi_val:.1f}", "Situación": rsi_sit, "Interpretación": rsi_lec})

    if plus_di_s is not None and minus_di_s is not None and adx_val is not None and di_plus_val is not None and di_minus_val is not None:
        di_diff = (plus_di_s - minus_di_s).dropna()
        cruzo_dmi_rec = len(di_diff) >= 6 and any(float(di_diff.iloc[i]) > 0 and float(di_diff.iloc[i - 1]) <= 0 for i in range(-5, 0))
        if di_plus_val > di_minus_val and adx_val >= 20.0:
            if cruzo_dmi_rec:
                dmi_sit, dmi_lec = "🟢 Cruce reciente + Fuerza", f"+DI ({di_plus_val:.1f}) cruzó sobre -DI ({di_minus_val:.1f}) con ADX {adx_val:.0f} (≥ 20)."
            else:
                dmi_sit, dmi_lec = "🟡 Vigente + Fuerza", f"+DI ({di_plus_val:.1f}) sobre -DI ({di_minus_val:.1f}) con ADX {adx_val:.0f} (tendencia ya iniciada)."
            checklist_ok += 1
        elif di_plus_val > di_minus_val and adx_val < 20.0:
            dmi_sit, dmi_lec = "🟡 Sin fuerza (ADX < 20)", f"+DI sobre -DI, pero ADX {adx_val:.0f} no confirma tendencia fuerte."
        else:
            dmi_sit, dmi_lec = "🔴 En contra", f"-DI ({di_minus_val:.1f}) domina sobre +DI ({di_plus_val:.1f}) | ADX {adx_val:.0f}."
        checklist_entrada.append({"Indicador": "DMI / ADX (14d)", "Valor Actual": f"+DI {di_plus_val:.1f} / -DI {di_minus_val:.1f} (ADX {adx_val:.0f})", "Situación": dmi_sit, "Interpretación": dmi_lec})


    # Pilar 6: Fuerza Relativa (6M vs SPY)
    if rs_spy_6m is not None:
        if rs_spy_6m > 0.0:
            rs_sit, rs_lec = "🟢 Coincide", f"Supera al S&P 500 en los últimos 6 meses ({rs_spy_6m:+.1f}%): activo líder."
            checklist_ok += 1
        elif rs_spy_6m >= -5.0:
            rs_sit, rs_lec = "🟡 Neutral", f"En línea o levemente rezagado vs S&P 500 ({rs_spy_6m:+.1f}%)."
        else:
            rs_sit, rs_lec = "🔴 Débil", f"Rinde por debajo del S&P 500 en 6 meses ({rs_spy_6m:+.1f}%)."
        checklist_entrada.append({
            "Indicador": "Fuerza Relativa (6M vs SPY)",
            "Valor Actual": f"{rs_spy_6m:+.1f}%",
            "Situación": rs_sit,
            "Interpretación": rs_lec
        })

    # Pilar 7: OBV (On-Balance Volume vs media de 20 ruedas)
    try:
        if not vol_s.empty and len(close_s) >= 21 and len(vol_s) >= 21:
            obv_dir = np.sign(close_s.diff()).fillna(0.0)
            obv_s = (obv_dir * vol_s).cumsum()
            obv_sma20 = obv_s.rolling(20).mean()
            if pd.notna(obv_s.iloc[-1]) and pd.notna(obv_sma20.iloc[-1]):
                if float(obv_s.iloc[-1]) > float(obv_sma20.iloc[-1]):
                    obv_val_str = "Sobre SMA20"
                    obv_sit, obv_lec = "🟢 Coincide", "El volumen acumulado supera su media de 20 ruedas (confirmación de acumulación)."
                    checklist_ok += 1
                else:
                    obv_val_str = "Bajo SMA20"
                    obv_sit, obv_lec = "🔴 No coincide", "El volumen acumulado todavía no supera su media de 20 ruedas."
                checklist_entrada.append({
                    "Indicador": "OBV (Acumulación 20d)",
                    "Valor Actual": obv_val_str,
                    "Situación": obv_sit,
                    "Interpretación": obv_lec
                })
    except Exception:
        pass

    chart_records = []
    df_chart_src = pd.DataFrame({
        "Fecha": close_s.index,
        "Precio": close_s.values,
        "EMA9": ema9_s.values,
        "EMA21": ema21_s.values,
        "EMA50": ema50_s.values,
        "EMA200": ema200_s.values,
        "RSI": rsi_series.values
    }).tail(252)
    for _, r_c in df_chart_src.iterrows():
        chart_records.append({
            "Fecha": r_c["Fecha"].strftime("%Y-%m-%d") if hasattr(r_c["Fecha"], "strftime") else str(r_c["Fecha"])[:10],
            "Precio": round(float(r_c["Precio"]), 2),
            "EMA9": round(float(r_c["EMA9"]), 2) if pd.notna(r_c["EMA9"]) else None,
            "EMA21": round(float(r_c["EMA21"]), 2) if pd.notna(r_c["EMA21"]) else None,
            "EMA50": round(float(r_c["EMA50"]), 2) if pd.notna(r_c["EMA50"]) else None,
            "EMA200": round(float(r_c["EMA200"]), 2) if pd.notna(r_c["EMA200"]) else None,
            "RSI": round(float(r_c["RSI"]), 1) if pd.notna(r_c["RSI"]) else None,
        })

    # --- NUEVOS CÁLCULOS v20.21 (WMA 200, Max Drawdown, Fibonacci Multi-Ventana y Sector ETF) ---
    wma200_d_s = _calcular_wma(close_s, 200)
    wma200_d_val = round(float(wma200_d_s.iloc[-1]), 2) if (len(wma200_d_s) >= 200 and pd.notna(wma200_d_s.iloc[-1])) else None
    dist_wma200_d = round(((p_actual / wma200_d_val) - 1.0) * 100.0, 1) if (wma200_d_val and wma200_d_val > 0) else None

    wma200_w_val = None
    try:
        close_w_all = close_s.resample('W-FRI').last().dropna()
        if len(close_w_all) >= 200:
            wma200_w_s = _calcular_wma(close_w_all, 200)
            if pd.notna(wma200_w_s.iloc[-1]):
                wma200_w_val = round(float(wma200_w_s.iloc[-1]), 2)
    except Exception:
        pass

    dd_5y, dd_5y_peak, dd_5y_trough = _calcular_max_drawdown(close_s.tail(1260))
    dd_hist, dd_hist_peak, dd_hist_trough = _calcular_max_drawdown(close_s)

    fibo_ventanas = {
        "18 meses": _calcular_fibo_ventana(df_h, 378, p_actual),
        "3 años": _calcular_fibo_ventana(df_h, 756, p_actual),
        "5 años": _calcular_fibo_ventana(df_h, 1260, p_actual),
    }

    sector_nombre = None
    sector_etf = None
    rs_sector_6m = None
    sector_tendencia = None
    try:
        info_sec = accion.info or {}
        sector_nombre = info_sec.get("sector")
        sector_etf = SECTOR_TO_ETF.get(sector_nombre)
        if sector_etf:
            hist_sec = yf.Ticker(sector_etf, session=sesion).history(period="1y")['Close'].dropna()
            if len(hist_sec) >= 126 and len(close_s) >= 126:
                r6_act = (float(close_s.iloc[-1]) / float(close_s.iloc[-126])) - 1.0
                r6_sec = (float(hist_sec.iloc[-1]) / float(hist_sec.iloc[-126])) - 1.0
                rs_sector_6m = round((r6_act - r6_sec) * 100.0, 1)
            if len(hist_sec) >= 200:
                ema200_sec = float(hist_sec.ewm(span=200, adjust=False).mean().iloc[-1])
                sector_tendencia = "Alcista ▲" if float(hist_sec.iloc[-1]) > ema200_sec else "Bajista ▼"
    except Exception:
        pass

    return {
        "ticker": ticker,
        "precio_actual": round(p_actual, 2),
        "tend_semanal": tend_semanal,
        "dist_ath": round(dist_ath, 1) if dist_ath is not None else None,
        "ath_usd": round(ath, 2) if ath is not None else None,
        "dist_ema9": round(dist_ema9, 1) if dist_ema9 is not None else None,
        "ema9_usd": round(ema9_val, 2) if ema9_val is not None else None,
        "dist_ema21": round(dist_ema21, 1) if dist_ema21 is not None else None,
        "ema21_usd": round(ema21_val, 2) if ema21_val is not None else None,
        "dist_sma50": round(dist_sma50, 1) if dist_sma50 is not None else None,
        "sma50_usd": round(sma50_val, 2) if sma50_val is not None else None,
        "dist_sma": round(dist_sma, 1) if dist_sma is not None else None,
        "ema200_usd": round(sma200_val, 2) if sma200_val is not None else None,
        "wma200_d_usd": wma200_d_val,
        "dist_wma200_d": dist_wma200_d,
        "wma200_w_usd": wma200_w_val,
        "dd_5y": dd_5y,
        "dd_5y_peak": dd_5y_peak,
        "dd_5y_trough": dd_5y_trough,
        "dd_hist": dd_hist,
        "dd_hist_peak": dd_hist_peak,
        "dd_hist_trough": dd_hist_trough,
        "fibo_ventanas": fibo_ventanas,
        "sector_nombre": sector_nombre,
        "sector_etf": sector_etf,
        "rs_sector_6m": rs_sector_6m,
        "sector_tendencia": sector_tendencia,
        "patron_chartista": patron_chartista,
        "fib_estado_str": fib_estado_str,
        "tipo_piso_str": tipo_piso_str,
        "tipo_techo_str": tipo_techo_str,
        "soporte_usd": soporte_usd,
        "resistencia_usd": resistencia_usd,
        "stop_atr_usd": stop_atr_usd,
        "fib_382_usd": fib_382_usd,
        "fib_618_usd": fib_618_usd,
        "fib_ext_1272_usd": fib_ext_1272_usd,
        "rr_ratio": rr_ratio,
        "entry_score": entry_score,
        "entry_breakdown": entry_breakdown,
        "checklist_entrada": checklist_entrada,
        "checklist_ok": checklist_ok,
        "chart_records": chart_records,
    }


CEDEAR_LIQUIDOS = [
    # ETFs líderes y sectoriales
    "SPY", "QQQ", "GLD", "EWZ", "IBIT", "DIA", "IWM", "XLE", "XLF", "XLK", "XLV", "ARKK", "EEM", "FXI",
    # Big Tech, IA y Semiconductores
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "MELI", "PLTR", "AMD", "AVGO", "NFLX",
    "TSM", "INTC", "MU", "QCOM", "ASML", "ORCL", "CRM", "ADBE", "CSCO", "IBM", "GLOB", "SHOP", "UBER",
    # Cripto-acciones, Pagos y Fintech
    "COIN", "MSTR", "NU", "V", "MA", "PYPL", "XYZ",
    # Energía, Petróleo y Minería
    "VIST", "YPF", "PBR", "XOM", "CVX", "SLB", "OXY", "TEN", "GOLD", "PAAS", "HMY", "VALE", "RIO", "FCX",
    # Bancos y Financieras Internacionales
    "JPM", "BAC", "C", "WFC", "GS", "MS", "BRK-B", "SCHW", "ITUB", "BBD",
    # Consumo, Salud e Industria
    "KO", "PEP", "WMT", "COST", "MCD", "DIS", "PG", "NKE", "SBUX", "BABA", "NIO", "JD", "BIDU",
    "JNJ", "LLY", "UNH", "PFE", "ABBV", "MRK", "AZN", "CAT", "BA", "GE", "DE"
]

MAPA_TICKER_BYMA_LOCAL = {
    "BRK-B": "BRKB.BA",
    "XYZ": "SQ.BA",
}

def _a_simbolo_ba(tk_usd):
    tk_u = str(tk_usd).upper().strip()
    if tk_u.endswith(".BA"):
        return tk_u
    if tk_u in MAPA_TICKER_BYMA_LOCAL:
        return MAPA_TICKER_BYMA_LOCAL[tk_u]
    return f"{tk_u.replace('-', '')}.BA"

@st.cache_data(ttl=3600, show_spinner=False)
def _calcular_liquidez_20d_ba(tupla_tickers_usd):
    """
    Calcula la liquidez promedio diaria de las últimas 20 ruedas hábiles en BYMA (en millones de ARS)
    descargando en bloque los tickers .BA desde Yahoo Finance (Precio Close ARS * Volumen Nominal / 1e6).
    Funciona los 7 días de la semana (incluso fines de semana y feriados).
    """
    if not tupla_tickers_usd:
        return {}
    mapa_ba_to_usd = {}
    simbolos_ba = []
    for tk in tupla_tickers_usd:
        s_ba = _a_simbolo_ba(tk)
        mapa_ba_to_usd[s_ba] = tk
        simbolos_ba.append(s_ba)

    liq_20d_map = {}
    chunk_size = 45
    for i in range(0, len(simbolos_ba), chunk_size):
        lote = simbolos_ba[i:i + chunk_size]
        try:
            df_dl = yf.download(
                lote,
                period="2mo",
                interval="1d",
                group_by="ticker",
                progress=False,
                threads=True,
                auto_adjust=False
            )
            if df_dl is None or df_dl.empty:
                continue

            if isinstance(df_dl.columns, pd.MultiIndex):
                niveles_0 = set(df_dl.columns.get_level_values(0))
                for s_ba in lote:
                    if s_ba not in niveles_0:
                        continue
                    sub = df_dl[s_ba].dropna(subset=["Close", "Volume"]).tail(20)
                    if sub.empty:
                        continue
                    vol_efectivo = (pd.to_numeric(sub["Close"], errors="coerce") * pd.to_numeric(sub["Volume"], errors="coerce")).dropna()
                    vol_pos = vol_efectivo[vol_efectivo > 0]
                    if len(vol_pos) >= 3:
                        liq_20d_map[mapa_ba_to_usd[s_ba]] = round(float(vol_pos.mean()) / 1e6, 2)
            else:
                if len(lote) == 1 and "Close" in df_dl.columns and "Volume" in df_dl.columns:
                    sub = df_dl.dropna(subset=["Close", "Volume"]).tail(20)
                    vol_efectivo = (pd.to_numeric(sub["Close"], errors="coerce") * pd.to_numeric(sub["Volume"], errors="coerce")).dropna()
                    vol_pos = vol_efectivo[vol_efectivo > 0]
                    if len(vol_pos) >= 3:
                        liq_20d_map[mapa_ba_to_usd[lote[0]]] = round(float(vol_pos.mean()) / 1e6, 2)
        except Exception:
            continue

    return liq_20d_map

def _extraer_vol_hoy_ars_m(tk_usd, mapa_byma_live, ccl_mercado_live):
    """Extrae el volumen operado HOY en BYMA (en millones de ARS) sin requerir precio en USD."""
    if not mapa_byma_live:
        return None, None
    # 1) Intento vía helper oficial
    try:
        info_c = calcular_metricas_cedear_local(tk_usd, 100.0, mapa_byma_live, ccl_mercado_live)
        if info_c and info_c.get("volumen_ars_m") is not None:
            return round(float(info_c["volumen_ars_m"]), 2), info_c.get("precio_ars")
    except Exception:
        pass

    # 2) Intento directo sobre diccionario crudo de BYMA
    claves_posibles = [tk_usd, tk_usd.replace("-", ""), f"{tk_usd}D"]
    for k in claves_posibles:
        item = mapa_byma_live.get(k)
        if isinstance(item, dict):
            p_ars = item.get("precio_ars") or item.get("price") or item.get("ultimo") or item.get("close")
            for vk in ("volumen_ars_m", "vol_ars_m"):
                if item.get(vk) is not None:
                    return round(float(item[vk]), 2), p_ars
            for vk in ("volumen_ars", "turnover", "volume_ars", "monto", "efectivo"):
                if item.get(vk) is not None:
                    return round(float(item[vk]) / 1e6, 2), p_ars
    return None, None

@st.cache_data(ttl=900, show_spinner=False)
def obtener_ranking_liquidez_cedears():
    """
    Construye la tabla completa de todos los CEDEARs operados combinando:
    - Volumen Hoy en BYMA (en vivo cuando hay rueda abierta)
    - Liquidez Promedio 20 Ruedas en ARS (vía .BA en Yahoo Finance, disponible 24/7)
    Devuelve: (lista_operados_ordenada, rueda_abierta_bool)
    """
    try:
        universo, _ = obtener_universo_byma()
        catalogo_cedears = {
            u["ticker"]: u.get("nombre", u["ticker"])
            for u in universo
            if u.get("tipo") == "CEDEAR → USD" and not str(u.get("ticker", "")).endswith(".BA")
        }
    except Exception:
        catalogo_cedears = {}

    for tk in CEDEAR_LIQUIDOS:
        if tk not in catalogo_cedears and not tk.endswith(".BA"):
            catalogo_cedears[tk] = tk

    try:
        mapa_byma_live, ccl_mercado_live = obtener_cotizaciones_byma_cedears()
    except Exception:
        mapa_byma_live, ccl_mercado_live = {}, None

    vol_hoy_por_tk = {}
    precio_ars_por_tk = {}
    candidatos = set(CEDEAR_LIQUIDOS)

    # Revisar todo el catálogo BYMA para capturar cualquier CEDEAR operado hoy
    for tk in list(catalogo_cedears.keys()):
        v_hoy, p_ars = _extraer_vol_hoy_ars_m(tk, mapa_byma_live, ccl_mercado_live)
        if v_hoy is not None and v_hoy > 0:
            vol_hoy_por_tk[tk] = v_hoy
            if p_ars:
                precio_ars_por_tk[tk] = round(float(p_ars), 2)
            candidatos.add(tk)

    rueda_abierta = len(vol_hoy_por_tk) >= 10

    # Para calcular promedio 20 ruedas tomamos los líderes históricos + los top 130 operados hoy
    top_hoy_tks = [
        k for k, _ in sorted(vol_hoy_por_tk.items(), key=lambda item: item[1], reverse=True)[:130]
    ]
    pool_20d = tuple(sorted(set(CEDEAR_LIQUIDOS) | set(top_hoy_tks)))
    liq_20d_map = _calcular_liquidez_20d_ba(pool_20d)

    todos_tks = set(vol_hoy_por_tk.keys()) | set(liq_20d_map.keys())
    ranking = []
    for tk in todos_tks:
        v_20d = liq_20d_map.get(tk)
        v_hoy = vol_hoy_por_tk.get(tk)
        # Criterio maestro de ordenamiento y filtro: Promedio 20 ruedas (consistencia) con fallback a Hoy
        liq_ref = v_20d if (v_20d is not None and v_20d > 0) else (v_hoy or 0.0)
        if liq_ref <= 0 and (v_hoy is None or v_hoy <= 0):
            continue
        ranking.append({
            "Ticker": tk,
            "Empresa": catalogo_cedears.get(tk, tk),
            "Precio CEDEAR (ARS)": precio_ars_por_tk.get(tk),
            "Prom. 20 Ruedas (M ARS)": v_20d,
            "Hoy BYMA (M ARS)": v_hoy,
            "liq_ref_m": round(float(liq_ref), 2),
        })

    ranking.sort(
        key=lambda x: (
            x["Prom. 20 Ruedas (M ARS)"] if x["Prom. 20 Ruedas (M ARS)"] is not None else -1.0,
            x["Hoy BYMA (M ARS)"] if x["Hoy BYMA (M ARS)"] is not None else -1.0,
        ),
        reverse=True
    )
    for idx, item in enumerate(ranking, start=1):
        item["#"] = idx

    return ranking, rueda_abierta

@st.cache_data(ttl=1800, show_spinner=False)
def escanear_checklist_cedears(top_n=80, min_coincidencias=5, min_liquidez_ars_m=30.0):
    """
    Toma el Top N (por defecto Top 80) de CEDEARs más líquidos según el promedio de 20 ruedas
    (y operatoria en vivo en BYMA), ejecuta analizar_ticker_tecnico_individual() sobre cada uno
    y filtra los que cumplen >= min_coincidencias en verde y >= min_liquidez_ars_m (en Prom. 20d o Hoy).
    """
    ranking_liq, rueda_abierta = obtener_ranking_liquidez_cedears()
    seleccion_top = ranking_liq[:int(top_n)] if ranking_liq else [
        {"Ticker": tk, "Prom. 20 Ruedas (M ARS)": None, "Hoy BYMA (M ARS)": None, "liq_ref_m": 0.0}
        for tk in CEDEAR_LIQUIDOS[:int(top_n)]
    ]

    aprobados = []
    todos = []

    for item_liq in seleccion_top:
        tk = item_liq["Ticker"]
        try:
            res = analizar_ticker_tecnico_individual(tk)
            if not res:
                continue
            chk_rows = res.get("checklist_entrada", [])
            ok = int(res.get("checklist_ok", 0))
            total = len(chk_rows)
            if total == 0:
                continue

            p_usd = res.get("precio_actual")
            v_20d = item_liq.get("Prom. 20 Ruedas (M ARS)")
            v_hoy = item_liq.get("Hoy BYMA (M ARS)")
            liq_eval = max(v_20d or 0.0, v_hoy or 0.0)

            verdes = [r["Indicador"] for r in chk_rows if str(r.get("Situación", "")).startswith("🟢")]
            faltantes = [r["Indicador"] for r in chk_rows if not str(r.get("Situación", "")).startswith("🟢")]

            fila = {
                "Ticker": tk,
                "Precio (USD)": p_usd,
                "Prom. 20d (M ARS)": v_20d,
                "Hoy BYMA (M ARS)": v_hoy,
                "Cumple": f"{ok} / {total}",
                "ok_num": ok,
                "total_num": total,
                "Tendencia Semanal": res.get("tend_semanal", "-"),
                "Puntaje Entrada": res.get("entry_score", 0),
                "Faltante(s)": ", ".join(faltantes) if faltantes else "Ninguno (6/6)",
                "Aprobados (🟢)": ", ".join(verdes) if verdes else "-",
            }
            todos.append(fila)

            cumple_liq = (float(min_liquidez_ars_m) <= 0.0) or (liq_eval >= float(min_liquidez_ars_m))
            if ok >= int(min_coincidencias) and cumple_liq:
                aprobados.append(fila)
        except Exception:
            continue

    aprobados.sort(key=lambda x: (x["ok_num"], x["Puntaje Entrada"], x["Prom. 20d (M ARS)"] or 0.0), reverse=True)
    todos.sort(key=lambda x: (x["ok_num"], x["Puntaje Entrada"], x["Prom. 20d (M ARS)"] or 0.0), reverse=True)
    return aprobados, todos, rueda_abierta
