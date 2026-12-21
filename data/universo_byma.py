import re
import html
import requests
import pandas as pd
import yfinance as yf
import streamlit as st
import io
from concurrent.futures import ThreadPoolExecutor
from data.security_helpers import escapar_texto_ui, validar_tamano_archivo

try:
    from curl_cffi import requests as curl_requests
    HAS_CURL_CFFI = True
except ImportError:
    HAS_CURL_CFFI = False

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*'
}

MAPA_SECTOR_GICS = {
    "Technology": "Tecnología",
    "Information Technology": "Tecnología",
    "Healthcare": "Salud",
    "Health Care": "Salud",
    "Financial": "Financiero",
    "Financial Services": "Financiero",
    "Financials": "Financiero",
    "Energy": "Energía",
    "Consumer Cyclical": "Cons. Discrecional",
    "Consumer Discretionary": "Cons. Discrecional",
    "Consumer Defensive": "Cons. Básico",
    "Consumer Staples": "Cons. Básico",
    "Industrials": "Industriales",
    "Basic Materials": "Materiales",
    "Materials": "Materiales",
    "Utilities": "Utilities",
    "Real Estate": "Real Estate",
    "Communication Services": "Comunicaciones",
}

# Catálogo base ampliado (Respaldo instantáneo 0 ms con >310 CEDEARs y 42 acciones locales preclasificados)
CATALOGO_BASE = [
    # =========================================================================
    # ACCIONES LOCALES ARGENTINA (MERVAL LÍDER Y PANEL GENERAL)
    # =========================================================================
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
    {"ticker": "CRES.BA", "nombre": "Cresud", "tipo": "Local ARS", "sector": "Real Estate"},
    {"ticker": "IRSA.BA", "nombre": "IRSA Inversiones", "tipo": "Local ARS", "sector": "Real Estate"},
    {"ticker": "TECO2.BA", "nombre": "Telecom Argentina", "tipo": "Local ARS", "sector": "Comunicaciones"},
    {"ticker": "CVH.BA", "nombre": "Cablevisión Holding", "tipo": "Local ARS", "sector": "Comunicaciones"},
    {"ticker": "MIRG.BA", "nombre": "Mirgor", "tipo": "Local ARS", "sector": "Cons. Discrecional"},
    {"ticker": "BHIP.BA", "nombre": "Banco Hipotecario", "tipo": "Local ARS", "sector": "Financiero"},
    {"ticker": "CAPX.BA", "nombre": "Capex", "tipo": "Local ARS", "sector": "Energía"},
    {"ticker": "CGPA2.BA", "nombre": "Camuzzi Gas Pampeana", "tipo": "Local ARS", "sector": "Utilities"},
    {"ticker": "DGCU2.BA", "nombre": "Distribuidora de Gas Cuyana", "tipo": "Local ARS", "sector": "Utilities"},
    {"ticker": "GBAN.BA", "nombre": "Gas Natural Ban", "tipo": "Local ARS", "sector": "Utilities"},
    {"ticker": "METR.BA", "nombre": "Metrogas", "tipo": "Local ARS", "sector": "Utilities"},
    {"ticker": "HAVA.BA", "nombre": "Havanna Holding", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "AGRO.BA", "nombre": "Agrometal", "tipo": "Local ARS", "sector": "Industriales"},
    {"ticker": "AUSO.BA", "nombre": "Autopistas del Sol", "tipo": "Local ARS", "sector": "Industriales"},
    {"ticker": "OEST.BA", "nombre": "Grupo Concesionario del Oeste", "tipo": "Local ARS", "sector": "Industriales"},
    {"ticker": "MORI.BA", "nombre": "Morixe Hermanos", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "SAMI.BA", "nombre": "San Miguel", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "MOLI.BA", "nombre": "Molinos Río de la Plata", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "SEMI.BA", "nombre": "Molinos Juan Semino", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "LEDE.BA", "nombre": "Ledesma", "tipo": "Local ARS", "sector": "Cons. Básico"},
    {"ticker": "GCLA.BA", "nombre": "Grupo Clarín", "tipo": "Local ARS", "sector": "Comunicaciones"},
    {"ticker": "BOLT.BA", "nombre": "Boldt", "tipo": "Local ARS", "sector": "Comunicaciones"},
    {"ticker": "FERR.BA", "nombre": "Ferrum", "tipo": "Local ARS", "sector": "Materiales"},
    {"ticker": "LONG.BA", "nombre": "Longvie", "tipo": "Local ARS", "sector": "Cons. Discrecional"},
    {"ticker": "RICH.BA", "nombre": "Laboratorios Richmond", "tipo": "Local ARS", "sector": "Salud"},

    # =========================================================================
    # CEDEARS - SECTOR SALUD
    # =========================================================================
    {"ticker": "ABBV", "nombre": "AbbVie Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "ABT", "nombre": "Abbott Laboratories (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "ALC", "nombre": "Alcon Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "AMGN", "nombre": "Amgen Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "AZN", "nombre": "AstraZeneca plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "BAX", "nombre": "Baxter International (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "BDX", "nombre": "Becton Dickinson (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "BIIB", "nombre": "Biogen Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "BMY", "nombre": "Bristol-Myers Squibb (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "BSX", "nombre": "Boston Scientific (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "CAH", "nombre": "Cardinal Health (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "CI", "nombre": "The Cigna Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "CVS", "nombre": "CVS Health Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "DHR", "nombre": "Danaher Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "ELV", "nombre": "Elevance Health (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "EW", "nombre": "Edwards Lifesciences (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "GILD", "nombre": "Gilead Sciences (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "GSK", "nombre": "GSK plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "HCA", "nombre": "HCA Healthcare (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "HUM", "nombre": "Humana Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "IDXX", "nombre": "IDEXX Laboratories (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "ILMN", "nombre": "Illumina Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "ISRG", "nombre": "Intuitive Surgical (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "JNJ", "nombre": "Johnson & Johnson (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "LLY", "nombre": "Eli Lilly and Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "MCK", "nombre": "McKesson Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "MDT", "nombre": "Medtronic plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "MRK", "nombre": "Merck & Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "MRNA", "nombre": "Moderna Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "NTRA", "nombre": "Natera Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "NVS", "nombre": "Novartis AG (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "NVO", "nombre": "Novo Nordisk A/S (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "PFE", "nombre": "Pfizer Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "REGN", "nombre": "Regeneron Pharmaceuticals (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "SNY", "nombre": "Sanofi (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "SYK", "nombre": "Stryker Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "TEM", "nombre": "Tempus AI Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "TEVA", "nombre": "Teva Pharmaceutical (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "TMO", "nombre": "Thermo Fisher Scientific (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "UNH", "nombre": "UnitedHealth Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "VRTX", "nombre": "Vertex Pharmaceuticals (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "ZTS", "nombre": "Zoetis Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},

    # =========================================================================
    # CEDEARS - SECTOR TECNOLOGÍA & SEMICONDUCTORES
    # =========================================================================
    {"ticker": "AAPL", "nombre": "Apple Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ACN", "nombre": "Accenture plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ADBE", "nombre": "Adobe Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ADI", "nombre": "Analog Devices (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ADP", "nombre": "Automatic Data Processing (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "AI", "nombre": "C3.ai Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ALAB", "nombre": "Astera Labs Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "AMAT", "nombre": "Applied Materials (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "AMD", "nombre": "Advanced Micro Devices (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ANET", "nombre": "Arista Networks (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ARM", "nombre": "Arm Holdings plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ASML", "nombre": "ASML Holding (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ASTS", "nombre": "AST SpaceMobile Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "AVGO", "nombre": "Broadcom Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "BB", "nombre": "BlackBerry Limited (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "BMNR", "nombre": "Bitmine Immersion Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "CLS", "nombre": "Celestica Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "CRM", "nombre": "Salesforce Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "CRWD", "nombre": "CrowdStrike Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "CSCO", "nombre": "Cisco Systems (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "DDOG", "nombre": "Datadog Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "DELL", "nombre": "Dell Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "DOCU", "nombre": "DocuSign Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "FI", "nombre": "Fiserv Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "FIS", "nombre": "Fidelity National Info (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "FTNT", "nombre": "Fortinet Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "GLOB", "nombre": "Globant S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "GLW", "nombre": "Corning Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "HPQ", "nombre": "HP Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "IBM", "nombre": "IBM Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "INFY", "nombre": "Infosys Ltd. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "INTC", "nombre": "Intel Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "INTU", "nombre": "Intuit Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "KLAC", "nombre": "KLA Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "LRCX", "nombre": "Lam Research (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "MRVL", "nombre": "Marvell Technology (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "MSFT", "nombre": "Microsoft Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "MU", "nombre": "Micron Technology (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "NOW", "nombre": "ServiceNow Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "NTAP", "nombre": "NetApp Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "NVDA", "nombre": "NVIDIA Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "NXPI", "nombre": "NXP Semiconductors (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ORCL", "nombre": "Oracle Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "PANW", "nombre": "Palo Alto Networks (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "PATH", "nombre": "UiPath Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "PLTR", "nombre": "Palantir Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "QCOM", "nombre": "Qualcomm Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "RGTI", "nombre": "Rigetti Computing Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SAP", "nombre": "SAP SE (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SHOP", "nombre": "Shopify Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SKHY", "nombre": "SK Hynix Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SNOW", "nombre": "Snowflake Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SONY", "nombre": "Sony Group Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "STX", "nombre": "Seagate Technology (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TEAM", "nombre": "Atlassian Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TSM", "nombre": "Taiwan Semiconductor (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TWLO", "nombre": "Twilio Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TXN", "nombre": "Texas Instruments (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "UBER", "nombre": "Uber Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "WDAY", "nombre": "Workday Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "WDC", "nombre": "Western Digital (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ZM", "nombre": "Zoom Video Communications (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},

    # =========================================================================
    # CEDEARS - SECTOR COMUNICACIONES & MEDIOS
    # =========================================================================
    {"ticker": "AMX", "nombre": "América Móvil (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "BIDU", "nombre": "Baidu Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "DIS", "nombre": "Walt Disney Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "EA", "nombre": "Electronic Arts (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "GOOGL", "nombre": "Alphabet / Google (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "META", "nombre": "Meta Platforms (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "NFLX", "nombre": "Netflix Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "NTES", "nombre": "NetEase Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "RBLX", "nombre": "Roblox Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "ROKU", "nombre": "Roku Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "SNAP", "nombre": "Snap Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "SPOT", "nombre": "Spotify Technology (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "T", "nombre": "AT&T Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "TMUS", "nombre": "T-Mobile US (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "VZ", "nombre": "Verizon Communications (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},
    {"ticker": "WBD", "nombre": "Warner Bros. Discovery (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Comunicaciones"},

    # =========================================================================
    # CEDEARS - SECTOR CONSUMO DISCRECIONAL
    # =========================================================================
    {"ticker": "ABNB", "nombre": "Airbnb Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "ADS", "nombre": "Adidas AG (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "AMZN", "nombre": "Amazon.com Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "ANF", "nombre": "Abercrombie & Fitch (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "ARCO", "nombre": "Arcos Dorados Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "BABA", "nombre": "Alibaba Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "BKNG", "nombre": "Booking Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "BYDDY", "nombre": "BYD Company (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "DECK", "nombre": "Deckers Outdoor Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "EBAY", "nombre": "eBay Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "ETSY", "nombre": "Etsy Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "F", "nombre": "Ford Motor Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "GM", "nombre": "General Motors (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "HD", "nombre": "Home Depot Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "HMC", "nombre": "Honda Motor Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "JD", "nombre": "JD.com Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "LOW", "nombre": "Lowe's Companies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "LULU", "nombre": "Lululemon Athletica (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "LVS", "nombre": "Las Vegas Sands (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "MAR", "nombre": "Marriott International (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "MCD", "nombre": "McDonald's Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "MELI", "nombre": "MercadoLibre Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "NIO", "nombre": "NIO Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "NKE", "nombre": "NIKE Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "PDD", "nombre": "PDD Holdings / Temu (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "RIVN", "nombre": "Rivian Automotive (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "ROST", "nombre": "Ross Stores (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "SBUX", "nombre": "Starbucks Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "TJX", "nombre": "TJX Companies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "TM", "nombre": "Toyota Motor Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "TRIP", "nombre": "TripAdvisor Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "TSLA", "nombre": "Tesla Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "XPEV", "nombre": "XPeng Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "YUM", "nombre": "Yum! Brands (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},

    # =========================================================================
    # CEDEARS - SECTOR CONSUMO BÁSICO
    # =========================================================================
    {"ticker": "ABEV", "nombre": "Ambev S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "ADM", "nombre": "Archer-Daniels-Midland (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "AGRO", "nombre": "Adecoagro S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "AKO-B", "nombre": "Embotelladora Andina (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "BG", "nombre": "Bunge Global (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "BUD", "nombre": "Anheuser-Busch InBev (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "CL", "nombre": "Colgate-Palmolive (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "COST", "nombre": "Costco Wholesale (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "DEO", "nombre": "Diageo plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "EL", "nombre": "Estée Lauder (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "FMX", "nombre": "FEMSA (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "GIS", "nombre": "General Mills (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "HSY", "nombre": "The Hershey Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "KHC", "nombre": "Kraft Heinz Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "KMB", "nombre": "Kimberly-Clark (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "KO", "nombre": "Coca-Cola Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "KR", "nombre": "Kroger Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "MDLZ", "nombre": "Mondelez International (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "MO", "nombre": "Altria Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "PEP", "nombre": "PepsiCo Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "PG", "nombre": "Procter & Gamble (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "PM", "nombre": "Philip Morris International (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "SYY", "nombre": "Sysco Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "TGT", "nombre": "Target Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "UL", "nombre": "Unilever plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "WBA", "nombre": "Walgreens Boots Alliance (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "WMT", "nombre": "Walmart Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},

    # =========================================================================
    # CEDEARS - SECTOR ENERGÍA, PETRÓLEO & GAS
    # =========================================================================
    {"ticker": "APA", "nombre": "APA Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "BKR", "nombre": "Baker Hughes (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "BP", "nombre": "BP p.l.c. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "COP", "nombre": "ConocoPhillips (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "CVX", "nombre": "Chevron Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "DVN", "nombre": "Devon Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "E", "nombre": "Eni S.p.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "EC", "nombre": "Ecopetrol S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "EOG", "nombre": "EOG Resources (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "EQNR", "nombre": "Equinor ASA (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "ET", "nombre": "Energy Transfer LP (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "FSLR", "nombre": "First Solar Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "HAL", "nombre": "Halliburton Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "KMI", "nombre": "Kinder Morgan (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "MPC", "nombre": "Marathon Petroleum (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "OXY", "nombre": "Occidental Petroleum (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "PAM", "nombre": "Pampa Energía ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "PBR", "nombre": "Petrobras (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "PSX", "nombre": "Phillips 66 (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "SHEL", "nombre": "Shell plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "SLB", "nombre": "SLB / Schlumberger (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "SU", "nombre": "Suncor Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "TEN", "nombre": "Tenaris S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "TGS", "nombre": "TGS ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "TTE", "nombre": "TotalEnergies SE (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "VIST", "nombre": "Vista Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "VLO", "nombre": "Valero Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "WMB", "nombre": "Williams Companies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "XOM", "nombre": "Exxon Mobil (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},
    {"ticker": "YPF", "nombre": "YPF ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Energía"},

    # =========================================================================
    # CEDEARS - SECTOR FINANCIERO & BANCOS
    # =========================================================================
    {"ticker": "AEG", "nombre": "Aegon Ltd. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "AIG", "nombre": "American International Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "AXP", "nombre": "American Express (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BAC", "nombre": "Bank of America (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BBAR", "nombre": "BBVA Argentina ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BBD", "nombre": "Banco Bradesco (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BBVA", "nombre": "Banco Bilbao Vizcaya Argentaria (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BCS", "nombre": "Barclays plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BK", "nombre": "Bank of New York Mellon (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BLK", "nombre": "BlackRock Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BMA", "nombre": "Banco Macro ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BRK-B", "nombre": "Berkshire Hathaway B (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BSBR", "nombre": "Banco Santander Brasil (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BX", "nombre": "Blackstone Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "C", "nombre": "Citigroup Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "CB", "nombre": "Chubb Limited (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "CME", "nombre": "CME Group Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "COF", "nombre": "Capital One Financial (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "COIN", "nombre": "Coinbase Global (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "GGAL", "nombre": "Grupo Galicia ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "GS", "nombre": "Goldman Sachs (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "HOOD", "nombre": "Robinhood Markets (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "HSBC", "nombre": "HSBC Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "IBKR", "nombre": "Interactive Brokers (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "ICE", "nombre": "Intercontinental Exchange (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "ITUB", "nombre": "Itaú Unibanco (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "JPM", "nombre": "JPMorgan Chase (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MA", "nombre": "Mastercard Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MET", "nombre": "MetLife Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MMC", "nombre": "Marsh & McLennan (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MS", "nombre": "Morgan Stanley (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "NMR", "nombre": "Nomura Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "NU", "nombre": "Nu Holdings / Nubank (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "PGR", "nombre": "Progressive Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "PYPL", "nombre": "PayPal Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SAN", "nombre": "Banco Santander S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SCHW", "nombre": "Charles Schwab Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SPGI", "nombre": "S&P Global Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SQ", "nombre": "Block Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "XYZ", "nombre": "Block Inc. / XYZ (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SUPV", "nombre": "Grupo Supervielle ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "TRV", "nombre": "Travelers Companies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "USB", "nombre": "U.S. Bancorp (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "V", "nombre": "Visa Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "WFC", "nombre": "Wells Fargo & Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "XP", "nombre": "XP Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},

    # =========================================================================
    # CEDEARS - SECTOR INDUSTRIALES
    # =========================================================================
    {"ticker": "AAL", "nombre": "American Airlines (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "ASR", "nombre": "Grupo Aeroportuario del Sureste (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "AVY", "nombre": "Avery Dennison Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "BA", "nombre": "Boeing Co. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "CAAP", "nombre": "Corporación América Airports (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "CAT", "nombre": "Caterpillar Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "CSX", "nombre": "CSX Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "DAL", "nombre": "Delta Air Lines (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "DE", "nombre": "Deere & Company (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "EMR", "nombre": "Emerson Electric (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "ERJ", "nombre": "Embraer S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "ETN", "nombre": "Eaton Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "FDX", "nombre": "FedEx Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "GD", "nombre": "General Dynamics (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "GE", "nombre": "GE Aerospace (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "GEV", "nombre": "GE Vernova Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "HON", "nombre": "Honeywell International (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "ITW", "nombre": "Illinois Tool Works (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "JCI", "nombre": "Johnson Controls (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "LMT", "nombre": "Lockheed Martin (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "MMM", "nombre": "3M Company (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "NOC", "nombre": "Northrop Grumman (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "NSC", "nombre": "Norfolk Southern (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "PH", "nombre": "Parker-Hannifin (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "RTX", "nombre": "RTX Corp. / Raytheon (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "UNP", "nombre": "Union Pacific Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "UPS", "nombre": "United Parcel Service (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "WM", "nombre": "Waste Management (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},

    # =========================================================================
    # CEDEARS - SECTOR MATERIALES & MINERÍA
    # =========================================================================
    {"ticker": "AA", "nombre": "Alcoa Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "AEM", "nombre": "Agnico Eagle Mines (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "APD", "nombre": "Air Products and Chemicals (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "AU", "nombre": "AngloGold Ashanti (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "B", "nombre": "Barrick Mining Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "BAK", "nombre": "Braskem S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "BHP", "nombre": "BHP Group Ltd. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "CLF", "nombre": "Cleveland-Cliffs (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "DD", "nombre": "DuPont de Nemours (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "DOW", "nombre": "Dow Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "FCX", "nombre": "Freeport-McMoRan (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "GFI", "nombre": "Gold Fields Ltd. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "GGB", "nombre": "Gerdau S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "GOLD", "nombre": "Barrick Gold Legacy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "HMY", "nombre": "Harmony Gold Mining (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "IFF", "nombre": "International Flavors & Fragrances (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "KGC", "nombre": "Kinross Gold (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "LAC", "nombre": "Lithium Americas (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "LIN", "nombre": "Linde plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "LOMA", "nombre": "Loma Negra ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "NEM", "nombre": "Newmont Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "NUE", "nombre": "Nucor Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "PAAS", "nombre": "Pan American Silver (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "PKX", "nombre": "POSCO Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "RIO", "nombre": "Rio Tinto (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "SCCO", "nombre": "Southern Copper (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "SHW", "nombre": "Sherwin-Williams (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "SID", "nombre": "Companhia Siderúrgica Nacional (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "SQM", "nombre": "Sociedad Química y Minera (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "SUZ", "nombre": "Suzano S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "TX", "nombre": "Ternium S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "VALE", "nombre": "Vale S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "X", "nombre": "United States Steel (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},

    # =========================================================================
    # CEDEARS - SECTOR UTILITIES & REAL ESTATE (INCLUYE VST, CEG, ELPC, CIG, EXC, PCG, PPL, TLN)
    # =========================================================================
    {"ticker": "AEP", "nombre": "American Electric Power (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "CEG", "nombre": "Constellation Energy Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "CEPU", "nombre": "Central Puerto ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "CIG", "nombre": "Companhia Energética de Minas Gerais / CEMIG (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "D", "nombre": "Dominion Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "DUK", "nombre": "Duke Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "EDN", "nombre": "Edenor ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "EBR", "nombre": "Eletrobras (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "ELPC", "nombre": "Companhia Paranaense de Energia / COPEL (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "EXC", "nombre": "Exelon Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "NEE", "nombre": "NextEra Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "NGG", "nombre": "National Grid (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "PCG", "nombre": "PG&E Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "PPL", "nombre": "PPL Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "SBS", "nombre": "Sabesp (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "SO", "nombre": "Southern Company (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "TLN", "nombre": "Talen Energy Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "VST", "nombre": "Vistra Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "AMT", "nombre": "American Tower Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "CCI", "nombre": "Crown Castle Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "CRESY", "nombre": "Cresud ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "EQIX", "nombre": "Equinix Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "IRS", "nombre": "IRSA ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "O", "nombre": "Realty Income Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "PLD", "nombre": "Prologis Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "PSA", "nombre": "Public Storage (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "SPG", "nombre": "Simon Property Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "WELL", "nombre": "Welltower Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},

    # =========================================================================
    # CEDEARS - ETFs EN BYMA
    # =========================================================================
    {"ticker": "ARKK", "nombre": "ARK Innovation ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "BBAX", "nombre": "JPMorgan BetaBuilders Developed Asia ex-Japan (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "BBCA", "nombre": "JPMorgan BetaBuilders Canada ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "CORN", "nombre": "Teucrium Corn Fund (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "CQQQ", "nombre": "Invesco China Technology ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "DIA", "nombre": "SPDR Dow Jones ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "EEM", "nombre": "iShares Emerging Markets (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "EWJ", "nombre": "iShares MSCI Japan ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "EWZ", "nombre": "iShares MSCI Brazil (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "FXI", "nombre": "iShares China Large-Cap (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "GDX", "nombre": "VanEck Gold Miners ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "GLD", "nombre": "SPDR Gold Shares (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "GSG", "nombre": "iShares S&P GSCI Commodity-Indexed Trust (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IBIT", "nombre": "iShares Bitcoin Trust ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IGPT", "nombre": "Invesco AI and Next Gen Software ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IJH", "nombre": "iShares Core S&P Mid-Cap (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "INDA", "nombre": "iShares MSCI India ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IWM", "nombre": "iShares Russell 2000 (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "PSQ", "nombre": "ProShares Short QQQ ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "QQQ", "nombre": "Invesco QQQ Nasdaq 100 (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "SLV", "nombre": "iShares Silver Trust (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "SMH", "nombre": "VanEck Semiconductor ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "SOYB", "nombre": "Teucrium Soybean Fund (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "SPY", "nombre": "SPDR S&P 500 ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "URA", "nombre": "Global X Uranium ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "VIG", "nombre": "Vanguard Dividend Appreciation ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLE", "nombre": "Energy Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLF", "nombre": "Financial Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLI", "nombre": "Industrial Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLK", "nombre": "Technology Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLP", "nombre": "Consumer Staples Select SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLU", "nombre": "Utilities Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLV", "nombre": "Health Care Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLY", "nombre": "Consumer Discretionary SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XSMO", "nombre": "Invesco S&P SmallCap 600 Momentum ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "ACWI", "nombre": "iShares MSCI ACWI ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "CAR", "nombre": "Avis Budget Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "CIBR", "nombre": "First Trust NASDAQ Cybersecurity ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "COPX", "nombre": "Global X Copper Miners ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "CRWV", "nombre": "CoreWeave Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ECL", "nombre": "Ecolab Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "EFA", "nombre": "iShares MSCI EAFE ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "EMBJ", "nombre": "Embraer S.A. ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "ESGU", "nombre": "iShares ESG Aware MSCI USA ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "EWY", "nombre": "iShares MSCI South Korea ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "GRMN", "nombre": "Garmin Ltd. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "HUT", "nombre": "Hut 8 Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "HWM", "nombre": "Howmet Aerospace (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "ICLN", "nombre": "iShares Global Clean Energy ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IEMG", "nombre": "iShares Core MSCI Emerging Markets ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IEUR", "nombre": "iShares Core MSCI Europe ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IREN", "nombre": "IREN Limited (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "IVE", "nombre": "iShares S&P 500 Value ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IVV", "nombre": "iShares Core S&P 500 ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "JMIA", "nombre": "Jumia Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "KEEL", "nombre": "Keel Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "LAR", "nombre": "Lithium Argentina AG (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "MP", "nombre": "MP Materials Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "MRSH", "nombre": "Marsh & McLennan (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MSTR", "nombre": "Strategy / MicroStrategy Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "MUFG", "nombre": "Mitsubishi UFJ Financial Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "NOK", "nombre": "Nokia Oyj (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "OKLO", "nombre": "Oklo Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "ORLY", "nombre": "O'Reilly Automotive (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "PCAR", "nombre": "PACCAR Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "RKLB", "nombre": "Rocket Lab USA Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Industriales"},
    {"ticker": "SATL", "nombre": "Satellogic Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "URBN", "nombre": "Urban Outfitters (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
]

# Símbolos cuya letra D o C al final es parte legítima de su ticker base y NO una especie MEP/Cable
TICKERS_BASE_TERMINADOS_EN_D_C = {
    "AMD", "BBD", "BIDU", "BUD", "C", "CAT", "COST", "CRWD", "DD", "D", "DIS",
    "DOCU", "ED", "ELPC", "FDX", "GD", "GILD", "GLD", "HD", "HOOD", "HPQ",
    "IBKR", "INTC", "JD", "KHC", "LLY", "LMT", "MCD", "MDT", "MMC", "NEE",
    "NOC", "NTAP", "NVO", "OXY", "PDD", "PG", "PLD", "QCOM", "RIG", "SBUX",
    "SID", "SLB", "SNAP", "SPOT", "STX", "T", "TGT", "TMO", "TRIP", "TSLA",
    "UNH", "V", "VZ", "WBD", "WDC", "WM", "WMT", "X", "YPF", "ZM", "ZTS"
}

def _es_especie_duplicada_usd(sym, mapa_conocidos):
    """
    Filtra especies duplicadas en dólares (MEP termina en D, Cable termina en C),
    sufijos .D/.C y tickers locales de B3 Brasil terminados en dígito (BBAS3, ITUB3, etc.).
    """
    if not sym or len(sym) < 1:
        return True
    if any(ch.isdigit() for ch in sym) or sym.endswith(".D") or sym.endswith(".C"):
        return True
    if sym in mapa_conocidos or sym in TICKERS_BASE_TERMINADOS_EN_D_C:
        return False
    if len(sym) >= 2 and sym[-1] in ("D", "C"):
        raiz = sym[:-1]
        if raiz in mapa_conocidos or raiz in TICKERS_BASE_TERMINADOS_EN_D_C:
            return True
    return False

def _crear_sesion_ligera():
    if HAS_CURL_CFFI:
        try:
            return curl_requests.Session(impersonate="chrome")
        except Exception:
            pass
    s = requests.Session()
    s.headers.update(HEADERS)
    return s

def _autoclasificar_ticker_nuevo(ticker):
    """
    Consulta Nombre Oficial y Sector GICS real en Finviz (con fallback a Yahoo Finance).
    Devuelve clasificado=True solo si obtuvo datos reales, evitando envenenar el caché ante fallos.
    """
    t_fv = ticker.replace(".", "-")
    sesion = _crear_sesion_ligera()

    # 1. Intentar Finviz
    try:
        resp = sesion.get(f"https://finviz.com/quote.ashx?t={t_fv}", timeout=7)
        if resp.status_code == 200 and "snapshot-table2" in resp.text:
            page = resp.text
            nombre_emp = None
            m_name = re.search(r'class="quote-header_ticker-wrapper_company[^"]*"[^>]*>(.*?)</a>', page, flags=re.DOTALL)
            if not m_name:
                m_name = re.search(r'<h2[^>]*class="[^"]*company[^"]*"[^>]*>(.*?)</h2>', page, flags=re.DOTALL)
            if m_name:
                nombre_emp = html.unescape(re.sub(r'<[^>]+>', '', m_name.group(1))).strip()

            sector_gics = None
            m_sec = re.search(r'f=sec_[^"]*"[^>]*>(.*?)</a>', page, flags=re.DOTALL)
            if m_sec:
                raw_sec = html.unescape(re.sub(r'<[^>]+>', '', m_sec.group(1))).strip()
                if "Exchange Traded Fund" in raw_sec or "ETF" in (nombre_emp or ""):
                    sector_gics = "ETFs"
                else:
                    sector_gics = MAPA_SECTOR_GICS.get(raw_sec)

            if sector_gics:
                return {
                    "ticker": ticker,
                    "nombre": f"{nombre_emp or ticker} (CEDEAR)",
                    "tipo": "CEDEAR → USD",
                    "sector": sector_gics,
                    "_ok": True
                }
    except Exception:
        pass

    # 2. Fallback silencioso sin fast_info (evita DeprecationWarning de yfinance)
    try:
        hist_chk = yf.Ticker(ticker, session=sesion).history(period="5d")
        if hist_chk is not None and not hist_chk.empty:
            return {
                "ticker": ticker,
                "nombre": f"{ticker} (CEDEAR BYMA)",
                "tipo": "CEDEAR → USD",
                "sector": "Otros CEDEARs BYMA",
                "_ok": False
            }
    except Exception:
        pass

    return {
        "ticker": ticker,
        "nombre": f"{ticker} (CEDEAR BYMA)",
        "tipo": "CEDEAR → USD",
        "sector": "Otros CEDEARs BYMA",
        "_ok": False
    }

@st.cache_data(ttl=604800, show_spinner=False)
def _obtener_cache_clasificados_exitosos(tickers_validados):
    """Almacena en caché por 7 días únicamente los tickers cuya clasificación sectorial fue exitosa."""
    return dict(tickers_validados)

def _autoclasificar_lote_resiliente(tickers_desconocidos):
    """
    Clasifica en paralelo tickers nuevos sin envenenar la caché si alguno falla temporalmente.
    """
    if not tickers_desconocidos:
        return {}
    if "cedears_autoclasificados_ok" not in st.session_state:
        st.session_state.cedears_autoclasificados_ok = {}

    cache_sesion = st.session_state.cedears_autoclasificados_ok
    pendientes = [t for t in tickers_desconocidos if t not in cache_sesion]
    resultados = {t: cache_sesion[t] for t in tickers_desconocidos if t in cache_sesion}

    if pendientes:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futuros = {pool.submit(_autoclasificar_ticker_nuevo, t): t for t in pendientes}
            for fut, t in futuros.items():
                try:
                    item = fut.result(timeout=12)
                except Exception:
                    item = {
                        "ticker": t,
                        "nombre": f"{t} (CEDEAR BYMA)",
                        "tipo": "CEDEAR → USD",
                        "sector": "Otros CEDEARs BYMA",
                        "_ok": False
                    }
                es_ok = item.pop("_ok", False)
                resultados[t] = item
                if es_ok:
                    cache_sesion[t] = item

    return resultados

def _descubrir_tickers_comafi():
    """
    Fuente oficial secundaria: Consulta la tabla pública de programas CEDEAR de Banco Comafi
    para detectar programas habilitados incluso si aún no tuvieron operaciones intradiarias.
    """
    detectados = []
    try:
        sesion = _crear_sesion_ligera()
        r = sesion.get("https://www.comafi.com.ar/custodiaglobal/programas.aspx", timeout=7)
        if r.status_code == 200 and len(r.text) > 1000:
            # Extraer posibles símbolos bursátiles en celdas <td> de la tabla oficial
            celdas = re.findall(r'<td[^>]*>\s*([A-Z]{1,6}(?:\.[A-Z])?)\s*</td>', r.text)
            for sym in celdas:
                sym_clean = sym.strip().upper()
                if sym_clean and sym_clean not in ("CEDEAR", "RATIO", "ISIN", "CUSIP", "NYSE", "NASDAQ", "OTC", "BOVESPA", "LSE", "XETRA"):
                    if sym_clean not in detectados:
                        detectados.append(sym_clean)
    except Exception:
        pass
    return detectados

def normalizar_ticker_byma(raw_ticker, conocidos_locales=None):
    """
    Convierte cualquier símbolo ingresado o importado de un broker argentino:
    - Acción local argentina (ej. GGAL o GGAL.BA) -> GGAL.BA.
    - CEDEAR (ej. AAPL, ISRG, VRTX, ELPC, VST) -> subyacente USD (AAPL, ISRG, VRTX, ELPC, VST).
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
    if t in ("AKOB", "AKO.B"):
        return "AKO-B"

    locales_set = conocidos_locales or {
        item["ticker"] for item in CATALOGO_BASE if item["tipo"] == "Local ARS"
    }
    sin_ba = t[:-3] if t.endswith(".BA") else t
    con_ba = f"{sin_ba}.BA"

    if not t.endswith(".BA") and sin_ba in {"YPF", "GGAL", "BMA", "PAM", "TGS", "CEPU", "EDN", "LOMA", "CRESY", "IRS", "BBAR", "SUPV", "TEO"}:
        return sin_ba

    if con_ba in locales_set:
        return con_ba

    return sin_ba

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_universo_byma():
    """
    Arquitectura sustentable de 3 capas:
    1) Base instantánea preclasificada (CATALOGO_BASE con >310 activos).
    2) Doble descubrimiento en vivo: BYMA (data912.com) + Padrón de programas Banco Comafi, filtrando duplicados D/C.
    3) Autoclasificación resiliente de Nombre Oficial y Sector GICS sin envenenar el caché ante fallos.
    """
    mapa = {item["ticker"]: dict(item) for item in CATALOGO_BASE}
    locales_set = {item["ticker"] for item in CATALOGO_BASE if item["tipo"] == "Local ARS"}
    fuente_live = False
    cedears_nuevos = []

    # Fuente 1 en vivo: data912.com/live/arg_cedears
    try:
        r_ced = requests.get("https://data912.com/live/arg_cedears", headers=HEADERS, timeout=6)
        if r_ced.status_code == 200:
            data_c = r_ced.json()
            if isinstance(data_c, list) and len(data_c) > 0:
                fuente_live = True
                for row in data_c:
                    sym = str(row.get("symbol", "")).strip().upper()
                    if not sym or len(sym) > 7:
                        continue
                    if _es_especie_duplicada_usd(sym, mapa):
                        continue
                    t_norm = normalizar_ticker_byma(sym, locales_set)
                    if t_norm and t_norm not in mapa and not t_norm.endswith(".BA"):
                        if t_norm not in cedears_nuevos:
                            cedears_nuevos.append(t_norm)
    except Exception:
        pass

    # Fuente 2 oficial: Padrón Banco Comafi (detecta programas nuevos incluso sin volumen intradiario)
    for sym_comafi in _descubrir_tickers_comafi():
        if _es_especie_duplicada_usd(sym_comafi, mapa):
            continue
        t_norm = normalizar_ticker_byma(sym_comafi, locales_set)
        if t_norm and t_norm not in mapa and not t_norm.endswith(".BA"):
            if t_norm not in cedears_nuevos:
                cedears_nuevos.append(t_norm)

    if cedears_nuevos:
        clasificados = _autoclasificar_lote_resiliente(cedears_nuevos)
        for t_nuevo, meta_nuevo in clasificados.items():
            mapa[t_nuevo] = meta_nuevo

    # Acciones Locales en vivo
    try:
        r_stk = requests.get("https://data912.com/live/arg_stocks", headers=HEADERS, timeout=6)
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
        key=lambda x: (0 if x["sector"] not in ("Otros CEDEARs BYMA", "Panel General BYMA") else 1, x["ticker"])
    )
    return lista_ordenada, fuente_live

def parsear_archivo_cartera(uploaded_file, locales_set=None):
    """Lee archivos CSV, TXT o Excel (.xlsx/.xls) exportados de brokers o tablas oficiales."""
    if uploaded_file is None:
        return []
    tam_archivo = getattr(uploaded_file, "size", None)
    if tam_archivo is not None and not validar_tamano_archivo(tam_archivo):
        return []
    nombre = str(getattr(uploaded_file, "name", "")).lower()
    raw_bytes = uploaded_file.read()
    if not validar_tamano_archivo(len(raw_bytes)):
        return []
    tickers_detectados = []

    try:
        if nombre.endswith(".csv") or nombre.endswith(".txt"):
            texto = raw_bytes.decode("utf-8", errors="ignore")
            sep = ";" if texto.count(";") > texto.count(",") else ","
            try:
                df = pd.read_csv(io.StringIO(texto), sep=sep)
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


# Ratios oficiales de conversión CEDEAR -> Acción Subyacente (cuántos CEDEARs equivalen a 1 acción en EE.UU.)
RATIOS_CEDEAR = {
    "AAPL": 20, "ABBV": 10, "ABNB": 15, "ABT": 4, "ACN": 75, "ADBE": 44, "ADI": 15,
    "ADP": 6, "ADS": 22, "AEG": 1, "AEM": 6, "AEP": 4, "AGRO": 1, "AI": 5, "AIG": 5,
    "AKO-B": 1, "ALAB": 10, "ALC": 5, "ALUA.BA": 1, "AMAT": 5, "AMD": 10, "AMGN": 30,
    "AMT": 18, "AMZN": 144, "AMX": 1, "ANET": 4, "ANF": 10, "APA": 3, "APD": 24, "ARCO": 1,
    "ARKK": 10, "ARM": 27, "ASML": 146, "ASR": 20, "ASTS": 5, "AU": 2, "AVGO": 39,
    "AVY": 18, "AXP": 15, "AZN": 2, "B": 2, "BA": 24, "BABA": 9, "BAC": 4, "BAK": 2,
    "BAX": 3, "BB": 3, "BBAX": 4, "BBCA": 4, "BBD": 1, "BBVA": 1, "BCS": 1, "BDX": 24,
    "BG": 9, "BHP": 2, "BIDU": 11, "BIIB": 13, "BK": 2, "BKR": 3, "BLK": 100,
    "BMNR": 5, "BMY": 3, "BP": 5, "BRK-B": 22, "BSBR": 1, "BSX": 4, "BUD": 4,
    "BX": 12, "BYDDY": 3, "C": 3, "CAAP": 1, "CAH": 3, "CAR": 10, "CAT": 20,
    "CB": 24, "CCI": 16, "CEG": 20, "CEPU": 1, "CI": 25, "CIBR": 5, "CIG": 1,
    "CL": 3, "CLF": 2, "CLS": 10, "CME": 15, "COF": 10, "COIN": 27, "COP": 5,
    "COPX": 4, "CORN": 2, "COST": 48, "CQQQ": 5, "CRESY": 1, "CRM": 18, "CRWD": 30,
    "CRWV": 10, "CSCO": 5, "CSX": 2, "CVS": 4, "CVX": 16, "D": 4, "DAL": 2,
    "DD": 5, "DDOG": 11, "DE": 40, "DECK": 12, "DELL": 10, "DEO": 12, "DHR": 18,
    "DIA": 20, "DIS": 12, "DOCU": 8, "DOW": 6, "DUK": 6, "DVN": 3, "E": 4,
    "EA": 14, "EBR": 1, "EBAY": 2, "EC": 1, "ECL": 18, "EDN": 1, "EEM": 5,
    "EFA": 6, "EL": 12, "ELPC": 1, "ELV": 40, "EMBJ": 4, "EMR": 8, "EOG": 10,
    "EQIX": 60, "EQNR": 6, "ERJ": 4, "ESGU": 8, "ET": 1, "ETN": 24, "ETSY": 16,
    "EW": 6, "EWJ": 5, "EWY": 6, "EWZ": 2, "EXC": 3, "F": 1, "FCX": 3,
    "FDX": 20, "FI": 12, "FIS": 6, "FMX": 6, "FSLR": 18, "FTNT": 5, "FXI": 5,
    "GD": 22, "GDX": 10, "GE": 8, "GEV": 25, "GFI": 1, "GGB": 1, "GILD": 4,
    "GIS": 4, "GLD": 50, "GLOB": 18, "GLW": 4, "GM": 6, "GOLD": 2, "GOOGL": 58,
    "GRMN": 12, "GS": 13, "GSG": 2, "GSK": 4, "HAL": 2, "HCA": 24, "HD": 32,
    "HMC": 1, "HMY": 1, "HON": 8, "HOOD": 5, "HPQ": 1, "HSBC": 2, "HSY": 16,
    "HUM": 36, "HUT": 5, "HWM": 8, "IBIT": 10, "IBKR": 12, "IBM": 15, "ICE": 10,
    "ICLN": 2, "IDXX": 40, "IEMG": 5, "IEUR": 5, "IFF": 12, "IGPT": 4, "IJH": 5,
    "ILMN": 12, "INDA": 4, "INFY": 1, "INTC": 5, "INTU": 44, "IREN": 5, "IRS": 1,
    "ISRG": 90, "ITUB": 1, "ITW": 18, "IVE": 12, "IVV": 40, "IWM": 10, "JCI": 5,
    "JD": 4, "JMIA": 1, "JNJ": 15, "JPM": 15, "KEEL": 4, "KGC": 1, "KHC": 4,
    "KLAC": 60, "KMB": 6, "KMI": 1, "KO": 5, "KR": 3, "LAC": 1, "LAR": 1,
    "LIN": 36, "LLY": 56, "LMT": 20, "LOMA": 1, "LOW": 20, "LRCX": 15, "LULU": 25,
    "LVS": 2, "MA": 33, "MAR": 16, "MCD": 24, "MCK": 36, "MDLZ": 4, "MDT": 4,
    "MELI": 120, "MET": 6, "META": 24, "MMC": 16, "MMM": 10, "MO": 4, "MP": 4,
    "MPC": 10, "MRK": 5, "MRNA": 19, "MRSH": 16, "MRVL": 14, "MS": 6, "MSFT": 30,
    "MSTR": 20, "MU": 5, "MUFG": 1, "NEE": 4, "NEM": 3, "NFLX": 48, "NGG": 4,
    "NIO": 4, "NKE": 12, "NMR": 1, "NOC": 36, "NOK": 1, "NOW": 172, "NTAP": 8,
    "NTES": 14, "NTRA": 10, "NU": 2, "NUE": 12, "NVDA": 24, "NVO": 8, "NVS": 4,
    "NXPI": 16, "O": 4, "OKLO": 10, "ORCL": 6, "ORLY": 80, "OXY": 4, "PAAS": 3,
    "PAM": 1, "PANW": 26, "PATH": 4, "PBR": 1, "PCAR": 8, "PCG": 2, "PDD": 25,
    "PEP": 18, "PFE": 4, "PG": 15, "PGR": 14, "PH": 36, "PKX": 3, "PLD": 9,
    "PLTR": 3, "PM": 18, "PPL": 2, "PSA": 24, "PSQ": 4, "PSX": 6, "PYPL": 8,
    "QCOM": 11, "QQQ": 20, "RBLX": 4, "REGN": 60, "RGTI": 5, "RIO": 4, "RIVN": 4,
    "RKLB": 5, "ROKU": 13, "ROST": 10, "RTX": 5, "SAN": 1, "SAP": 6, "SATL": 1,
    "SBS": 2, "SBUX": 12, "SCCO": 4, "SCHW": 6, "SHEL": 4, "SHOP": 107, "SHW": 24,
    "SID": 1, "SKHY": 10, "SLB": 3, "SLV": 6, "SMH": 16, "SNAP": 1, "SNOW": 30,
    "SNY": 3, "SO": 4, "SONY": 8, "SOYB": 2, "SPG": 10, "SPGI": 36, "SPOT": 28,
    "SPY": 20, "SQ": 20, "XYZ": 20, "SQM": 4, "STX": 6, "SU": 2, "SUPV": 1, "SYK": 24,
    "SYY": 6, "T": 3, "TEAM": 20, "TEM": 6, "TEN": 1, "TEVA": 1, "TGS": 1,
    "TGT": 12, "TJX": 8, "TLN": 15, "TM": 15, "TMO": 44, "TMUS": 12, "TRIP": 2,
    "TRV": 14, "TSLA": 15, "TSM": 9, "TTE": 4, "TWLO": 36, "TX": 4, "TXN": 9,
    "UBER": 4, "UL": 3, "UNH": 33, "UNP": 16, "UPS": 8, "URA": 4, "URBN": 4,
    "USB": 5, "V": 18, "VALE": 2, "VIG": 10, "VIST": 3, "VLO": 10, "VRTX": 36,
    "VST": 10, "VZ": 4, "WBA": 3, "WBD": 4, "WDAY": 16, "WDC": 6, "WELL": 10,
    "WFC": 5, "WM": 12, "WMB": 2, "WMT": 18, "X": 3, "XLE": 2, "XLF": 2,
    "XLI": 4, "XLK": 6, "XLP": 2, "XLU": 2, "XLV": 4, "XLY": 4, "XOM": 10,
    "XP": 4, "XPEV": 4, "XSMO": 4, "YPF": 1, "YUM": 10, "ZM": 47, "ZTS": 14
}

@st.cache_data(ttl=300, show_spinner=False)
def obtener_cotizaciones_byma_cedears():
    """
    Descarga en vivo precios en ARS y volumen operado en BYMA para todos los CEDEARs
    desde data912.com/live/arg_cedears y obtiene el dólar CCL de referencia.
    """
    mapa_byma = {}
    ccl_ref = None
    try:
        rd = requests.get("https://dolarapi.com/v1/dolares", timeout=5)
        if rd.status_code == 200:
            for item in rd.json():
                if str(item.get("casa", "")).lower() == "contadoconliqui":
                    ccl_ref = float(item.get("venta") or item.get("compra") or 0)
                    break
    except Exception:
        pass

    try:
        rc = requests.get("https://data912.com/live/arg_cedears", headers=HEADERS, timeout=6)
        if rc.status_code == 200:
            for row in rc.json():
                sym = str(row.get("symbol", "")).strip().upper()
                if not sym:
                    continue
                p_ars = float(row.get("c") or 0)
                vol_ars = float(row.get("v") or 0)
                if p_ars > 0:
                    mapa_byma[sym] = {
                        "precio_ars": p_ars,
                        "volumen_ars": vol_ars,
                        "pct_change": float(row.get("pct_change") or 0)
                    }
    except Exception:
        pass

    return mapa_byma, ccl_ref

def calcular_metricas_cedear_local(ticker, precio_usd, mapa_byma=None, ccl_ref=None):
    """
    Calcula precio local del CEDEAR en ARS, ratio oficial, CCL implícito,
    prima/descuento respecto del CCL de mercado y liquidez diaria en BYMA.
    """
    if not ticker or ticker.endswith(".BA") or not precio_usd or precio_usd <= 0:
        return None
    if mapa_byma is None or ccl_ref is None:
        mapa_byma, ccl_ref = obtener_cotizaciones_byma_cedears()

    t_clean = ticker.replace("-", ".")
    dato_local = mapa_byma.get(ticker) or mapa_byma.get(t_clean)
    ratio = RATIOS_CEDEAR.get(ticker) or RATIOS_CEDEAR.get(t_clean)

    if not dato_local or not ratio:
        return None

    p_ars = dato_local["precio_ars"]
    vol_ars = dato_local["volumen_ars"]
    ccl_implicito = (p_ars * ratio) / precio_usd
    prima_pct = ((ccl_implicito / ccl_ref) - 1.0) * 100.0 if (ccl_ref and ccl_ref > 0) else None

    return {
        "precio_ars": round(p_ars, 2),
        "ratio": ratio,
        "ccl_implicito": round(ccl_implicito, 2),
        "ccl_mercado": round(ccl_ref, 2) if ccl_ref else None,
        "prima_pct": round(prima_pct, 2) if prima_pct is not None else None,
        "volumen_ars_m": round(vol_ars / 1_000_000.0, 2),
    }
