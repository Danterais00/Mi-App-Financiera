import requests
import pandas as pd
import streamlit as st
import io

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*'
}

# Catálogo curado de CEDEARs líderes (mapeados a subyacente USD) y Acciones Locales Merval (.BA)
CATALOGO_BASE = [
    # --- ACCIONES LOCALES ARGENTINA (MERVAL LÍDER Y GENERAL) ---
    {"ticker": "GGAL.BA", "nombre": "Grupo Financiero Galicia", "tipo": "Local ARS", "sector": "Financiero"},
    {"ticker": "YPFD.BA", "nombre": "YPF S.A.", "tipo": "Local ARS", "sector": "Energía"},
    {"ticker": "PAMP.BA", "nombre": "Pampa Energía", "tipo": "Local ARS", "sector": "Energía"},
    {"ticker": "BMA.BA", "nombre": "Banco Macro", "tipo": "Local ARS", "sector": "Financiero"},
    {"ticker": "BBAR.BA", "nombre": "BBVA Argentina", "tipo": "Local ARS", "sector": "Financiero"},
    {"ticker": "SUPV.BA", "nombre": "Grupo Supervielle", "tipo": "Local ARS", "sector": "Financiero"},
    {"ticker": "TGSU2.BA", "nombre": "Transportadora de Gas del Sur", "tipo": "Local ARS", "sector": "Energía"},
    {"ticker": "TGNO4.BA", "nombre": "Transportadora de Gas del Norte", "tipo": "Local ARS", "sector": "Energía"},
    {"ticker": "CEPU.BA", "nombre": "Central Puerto", "tipo": "Local ARS", "sector": "Utilities"},
    {"ticker": "EDN.BA", "nombre": "Edenor", "tipo": "Local ARS", "sector": "Utilities"},
    {"ticker": "TRAN.BA", "nombre": "Transener", "tipo": "Local ARS", "sector": "Utilities"},
    {"ticker": "ALUA.BA", "nombre": "Aluar Aluminio Argentino", "tipo": "Local ARS", "sector": "Materiales"},
    {"ticker": "TXAR.BA", "nombre": "Ternium Argentina", "tipo": "Local ARS", "sector": "Materiales"},
    {"ticker": "LOMA.BA", "nombre": "Loma Negra", "tipo": "Local ARS", "sector": "Materiales"},
    {"ticker": "BYMA.BA", "nombre": "Bolsas y Mercados Argentinos", "tipo": "Local ARS", "sector": "Financiero"},
    {"ticker": "VALO.BA", "nombre": "Banco de Valores", "tipo": "Local ARS", "sector": "Financiero"},
    {"ticker": "COME.BA", "nombre": "Sociedad Comercial del Plata", "tipo": "Local ARS", "sector": "Industriales"},
    {"ticker": "CRES.BA", "nombre": "Cresud", "tipo": "Local ARS", "sector": "Agro / Real Estate"},
    {"ticker": "IRSA.BA", "nombre": "IRSA Inversiones", "tipo": "Local ARS", "sector": "Real Estate"},
    {"ticker": "TECO2.BA", "nombre": "Telecom Argentina", "tipo": "Local ARS", "sector": "Comunicaciones"},
    {"ticker": "CVH.BA", "nombre": "Cablevisión Holding", "tipo": "Local ARS", "sector": "Comunicaciones"},
    {"ticker": "MIRG.BA", "nombre": "Mirgor", "tipo": "Local ARS", "sector": "Cons. Discrecional"},
    {"ticker": "BHIP.BA", "nombre": "Banco Hipotecario", "tipo": "Local ARS", "sector": "Financiero"},
    {"ticker": "CAPX.BA", "nombre": "Capex", "tipo": "Local ARS", "sector": "Energía"},
    {"ticker": "CGPA2.BA", "nombre": "Camuzzi Gas Pampeana", "tipo": "Local ARS", "sector": "Utilities"},
    {"ticker": "HAVA.BA", "nombre": "Havanna Holding", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "AGRO.BA", "nombre": "Agrometal", "tipo": "Local ARS", "sector": "Industriales"},
    {"ticker": "AUSO.BA", "nombre": "Autopistas del Sol", "tipo": "Local ARS", "sector": "Industriales"},
    {"ticker": "OEST.BA", "nombre": "Grupo Concesionario del Oeste", "tipo": "Local ARS", "sector": "Industriales"},
    {"ticker": "MORI.BA", "nombre": "Morixe Hermanos", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "SAMI.BA", "nombre": "San Miguel", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "GCLA.BA", "nombre": "Grupo Clarín", "tipo": "Local ARS", "sector": "Comunicaciones"},

    # --- CEDEARS (ANALIZADOS SOBRE SUBYACENTE USD) ---
    # Tecnología & Semiconductores
    {"ticker": "AAPL", "nombre": "Apple Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "MSFT", "nombre": "Microsoft Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "NVDA", "nombre": "NVIDIA Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "GOOGL", "nombre": "Alphabet / Google (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "AMZN", "nombre": "Amazon.com Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "META", "nombre": "Meta Platforms (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "TSLA", "nombre": "Tesla Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "MELI", "nombre": "MercadoLibre Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "AMD", "nombre": "Advanced Micro Devices (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "AVGO", "nombre": "Broadcom Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "QCOM", "nombre": "Qualcomm Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "INTC", "nombre": "Intel Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TSM", "nombre": "Taiwan Semiconductor (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ASML", "nombre": "ASML Holding (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ORCL", "nombre": "Oracle Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "CRM", "nombre": "Salesforce Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ADBE", "nombre": "Adobe Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "IBM", "nombre": "IBM Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "CSCO", "nombre": "Cisco Systems (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "NFLX", "nombre": "Netflix Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "DIS", "nombre": "Walt Disney Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "SPOT", "nombre": "Spotify Technology (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "UBER", "nombre": "Uber Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "GLOB", "nombre": "Globant S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "PLTR", "nombre": "Palantir Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SNOW", "nombre": "Snowflake Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SHOP", "nombre": "Shopify Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "PYPL", "nombre": "PayPal Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SQ", "nombre": "Block Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "COIN", "nombre": "Coinbase Global (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BABA", "nombre": "Alibaba Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "JD", "nombre": "JD.com Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "BIDU", "nombre": "Baidu Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},

    # Energía, Petróleo & Gas
    {"ticker": "VIST", "nombre": "Vista Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "YPF", "nombre": "YPF ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "PBR", "nombre": "Petrobras (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "XOM", "nombre": "Exxon Mobil (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "CVX", "nombre": "Chevron Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "BP", "nombre": "BP p.l.c. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "SHEL", "nombre": "Shell plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "SLB", "nombre": "SLB / Schlumberger (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "HAL", "nombre": "Halliburton Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "OXY", "nombre": "Occidental Petroleum (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "ET", "nombre": "Energy Transfer LP (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "TEN", "nombre": "Tenaris S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "PAM", "nombre": "Pampa Energía ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "TGS", "nombre": "TGS ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},

    # Financiero & Bancos
    {"ticker": "JPM", "nombre": "JPMorgan Chase (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BAC", "nombre": "Bank of America (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "WFC", "nombre": "Wells Fargo & Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "C", "nombre": "Citigroup Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "GS", "nombre": "Goldman Sachs (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MS", "nombre": "Morgan Stanley (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BRK-B", "nombre": "Berkshire Hathaway B (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "V", "nombre": "Visa Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MA", "nombre": "Mastercard Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "AXP", "nombre": "American Express (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "NU", "nombre": "Nu Holdings / Nubank (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "ITUB", "nombre": "Itaú Unibanco (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BBD", "nombre": "Banco Bradesco (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "GGAL", "nombre": "Grupo Galicia ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BMA", "nombre": "Banco Macro ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},

    # Consumo, Salud, Industriales & Materiales
    {"ticker": "KO", "nombre": "Coca-Cola Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "PEP", "nombre": "PepsiCo Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "PG", "nombre": "Procter & Gamble (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "WMT", "nombre": "Walmart Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "COST", "nombre": "Costco Wholesale (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "MCD", "nombre": "McDonald's Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "SBUX", "nombre": "Starbucks Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "NKE", "nombre": "NIKE Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "HD", "nombre": "Home Depot Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "JNJ", "nombre": "Johnson & Johnson (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "LLY", "nombre": "Eli Lilly and Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "UNH", "nombre": "UnitedHealth Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "PFE", "nombre": "Pfizer Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "ABBV", "nombre": "AbbVie Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "MRK", "nombre": "Merck & Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "CAT", "nombre": "Caterpillar Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "BA", "nombre": "Boeing Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "GE", "nombre": "GE Aerospace (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "DE", "nombre": "Deere & Company (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "MMM", "nombre": "3M Company (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "VALE", "nombre": "Vale S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "RIO", "nombre": "Rio Tinto (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "GOLD", "nombre": "Barrick Gold (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "FCX", "nombre": "Freeport-McMoRan (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "NEM", "nombre": "Newmont Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "TX", "nombre": "Ternium S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},

    # ETFs con CEDEAR en BYMA
    {"ticker": "SPY", "nombre": "SPDR S&P 500 ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Índice"},
    {"ticker": "QQQ", "nombre": "Invesco QQQ Nasdaq 100 (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Índice"},
    {"ticker": "DIA", "nombre": "SPDR Dow Jones ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Índice"},
    {"ticker": "IWM", "nombre": "iShares Russell 2000 (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Índice"},
    {"ticker": "EWZ", "nombre": "iShares MSCI Brazil (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Regional"},
    {"ticker": "EEM", "nombre": "iShares Emerging Markets (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Regional"},
    {"ticker": "XLE", "nombre": "Energy Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Sectorial"},
    {"ticker": "XLF", "nombre": "Financial Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Sectorial"},
    {"ticker": "XLK", "nombre": "Technology Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Sectorial"},
    {"ticker": "ARKK", "nombre": "ARK Innovation ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Temático"},
    {"ticker": "GLD", "nombre": "SPDR Gold Shares (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Commodities"},
    {"ticker": "SLV", "nombre": "iShares Silver Trust (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETF Commodities"},
]

WATCHLISTS_TEMATICAS = {
    "⚡ Energía & Oil (CEDEAR + Local)": ["VIST", "YPF", "PBR", "XOM", "CVX", "BP", "ET", "TEN", "TGSU2.BA"],
    "💻 Big Tech & IA (CEDEARs)": ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "MELI", "AMD", "AVGO"],
    "🏦 Bancos & Finanzas (ARG + USA)": ["GGAL.BA", "BMA.BA", "BBAR.BA", "SUPV.BA", "JPM", "NU", "V", "MA"],
    "🇦🇷 Panel Líder Merval": ["GGAL.BA", "YPFD.BA", "PAMP.BA", "BMA.BA", "TGSU2.BA", "CEPU.BA", "ALUA.BA", "TXAR.BA"],
    "🛡️ Defensivos & Dividendos": ["KO", "PG", "JNJ", "WMT", "PEP", "XOM", "BRK-B", "VZ"],
    "🌎 ETFs CEDEAR": ["SPY", "QQQ", "DIA", "IWM", "EWZ", "XLE", "XLF", "GLD"],
}

def normalizar_ticker_byma(raw_ticker, conocidos_locales=None):
    """
    Convierte cualquier símbolo ingresado o importado de un broker argentino:
    - Si es una acción local argentina (ej. GGAL o GGAL.BA), devuelve GGAL.BA.
    - Si es un CEDEAR (ej. AAPL o AAPL.BA), devuelve su subyacente USD (AAPL) para
      garantizar el 100% de métricas fundamentales de Yahoo Chrome + Finviz + SEC EDGAR.
    """
    if not raw_ticker:
        return None
    t = str(raw_ticker).strip().upper().replace("$", "")
    if not t or len(t) > 12:
        return None
    if t in ("BRKB", "BRK.B"):
        return "BRK-B"
    if t in ("BRKA", "BRK.A"):
        return "BRK-A"

    locales_set = conocidos_locales or {
        item["ticker"] for item in CATALOGO_BASE if item["tipo"] == "Local ARS"
    }
    sin_ba = t[:-3] if t.endswith(".BA") else t
    con_ba = f"{sin_ba}.BA"

    # Excepción: si el usuario escribió explícitamente el ADR en USD (ej. YPF, GGAL, BMA, PAM, TGS) sin .BA
    if not t.endswith(".BA") and sin_ba in {"YPF", "GGAL", "BMA", "PAM", "TGS", "CEPU", "EDN", "LOMA", "CRESY", "IRS", "BBAR", "SUPV", "TEO"}:
        return sin_ba

    if con_ba in locales_set:
        return con_ba

    # CEDEARs: devolver ticker subyacente USD sin .BA
    return sin_ba

@st.cache_data(ttl=3600)
def obtener_universo_byma():
    """
    Combina el catálogo base curado con los tickers operados en vivo en BYMA
    (data912.com/live/arg_cedears y arg_stocks) sin API key y sin fallas fuera de rueda.
    """
    mapa = {item["ticker"]: dict(item) for item in CATALOGO_BASE}
    locales_set = {item["ticker"] for item in CATALOGO_BASE if item["tipo"] == "Local ARS"}
    fuente_live = False

    # 1. Enriquecer con CEDEARs operados en vivo en BYMA (data912.com)
    try:
        r_ced = requests.get("https://data912.com/live/arg_cedears", headers=HEADERS, timeout=5)
        if r_ced.status_code == 200:
            data_c = r_ced.json()
            if isinstance(data_c, list) and len(data_c) > 0:
                fuente_live = True
                for row in data_c:
                    sym = str(row.get("symbol", "")).strip().upper()
                    # Filtrar especies en dólares (D/C) y quedarnos con especie base
                    if not sym or len(sym) > 6 or sym.endswith("D") or sym.endswith("C"):
                        continue
                    t_norm = normalizar_ticker_byma(sym, locales_set)
                    if t_norm and t_norm not in mapa and not t_norm.endswith(".BA"):
                        mapa[t_norm] = {
                            "ticker": t_norm,
                            "nombre": f"{t_norm} (CEDEAR BYMA en vivo)",
                            "tipo": "CEDEAR → USD",
                            "sector": "Mercado BYMA"
                        }
    except Exception:
        pass

    # 2. Enriquecer con Acciones Locales operadas en vivo en BYMA (data912.com)
    try:
        r_stk = requests.get("https://data912.com/live/arg_stocks", headers=HEADERS, timeout=5)
        if r_stk.status_code == 200:
            data_s = r_stk.json()
            if isinstance(data_s, list) and len(data_s) > 0:
                fuente_live = True
                for row in data_s:
                    sym = str(row.get("symbol", "")).strip().upper()
                    if not sym or len(sym) > 7 or sym.endswith("D") or sym.endswith("C"):
                        continue
                    t_ba = f"{sym}.BA" if not sym.endswith(".BA") else sym
                    if t_ba not in mapa:
                        mapa[t_ba] = {
                            "ticker": t_ba,
                            "nombre": f"{sym} (Acción Local BYMA)",
                            "tipo": "Local ARS",
                            "sector": "Panel General BYMA"
                        }
    except Exception:
        pass

    lista_ordenada = sorted(
        mapa.values(),
        key=lambda x: (0 if "Mercado BYMA" not in x["sector"] and "Panel General BYMA" not in x["sector"] else 1, x["ticker"])
    )
    return lista_ordenada, fuente_live

def parsear_archivo_cartera(uploaded_file, locales_set=None):
    """
    Lee archivos CSV, TXT o Excel (.xlsx/.xls) exportados de brokers argentinos
    o tablas oficiales de CEDEARs y devuelve una lista limpia de tickers normalizados.
    """
    if uploaded_file is None:
        return []
    nombre = uploaded_file.name.lower()
    raw_bytes = uploaded_file.read()
    tickers_detectados = []

    try:
        if nombre.endswith(".csv") or nombre.endswith(".txt"):
            texto = raw_bytes.decode("utf-8", errors="ignore")
            # Intentar leer como tabla CSV primero
            sep = ";" if texto.count(";") > texto.count(",") else ","
            try:
                df = pd.read_csv(io.StringIO(texto), sep=sep)
                col_objetivo = None
                for c in df.columns:
                    cl = str(c).strip().lower()
                    if any(k in cl for k in ["ticker", "simbolo", "símbolo", "especie", "activo", "symbol", "codigo", "código"]):
                        col_objetivo = c
                        break
                if col_objetivo is not None:
                    valores = df[col_objetivo].dropna().tolist()
                else:
                    valores = df.iloc[:, 0].dropna().tolist()
                for v in valores:
                    tn = normalizar_ticker_byma(v, locales_set)
                    if tn and tn not in tickers_detectados:
                        tickers_detectados.append(tn)
            except Exception:
                # Fallback: separar por comas, saltos de línea o espacios
                for token in texto.replace(";", ",").replace("\n", ",").split(","):
                    tn = normalizar_ticker_byma(token, locales_set)
                    if tn and tn not in tickers_detectados:
                        tickers_detectados.append(tn)

        elif nombre.endswith(".xlsx") or nombre.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(raw_bytes))
            col_objetivo = None
            for c in df.columns:
                cl = str(c).strip().lower()
                if any(k in cl for k in ["ticker", "simbolo", "símbolo", "especie", "activo", "symbol", "codigo", "código"]):
                    col_objetivo = c
                    break
            valores = df[col_objetivo].dropna().tolist() if col_objetivo is not None else df.iloc[:, 0].dropna().tolist()
            for v in valores:
                tn = normalizar_ticker_byma(v, locales_set)
                if tn and tn not in tickers_detectados:
                    tickers_detectados.append(tn)
    except Exception:
        return []

    return tickers_detectados[:30]
