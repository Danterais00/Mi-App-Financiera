import requests
import pandas as pd
import streamlit as st
import io

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*'
}

# Catálogo completo de Acciones Locales Merval (.BA) y CEDEARs vigentes en BYMA/Comafi
# clasificados por Sector GICS para que los filtros sectoriales muestren el universo completo.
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
    # CEDEARS - SECTOR SALUD (COBERTURA COMPLETA BYMA / COMAFI)
    # =========================================================================
    {"ticker": "ABBV", "nombre": "AbbVie Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "ABT", "nombre": "Abbott Laboratories (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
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
    {"ticker": "NVS", "nombre": "Novartis AG (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "NVO", "nombre": "Novo Nordisk A/S (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "PFE", "nombre": "Pfizer Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "REGN", "nombre": "Regeneron Pharmaceuticals (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "SNY", "nombre": "Sanofi (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
    {"ticker": "SYK", "nombre": "Stryker Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Salud"},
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
    {"ticker": "AMAT", "nombre": "Applied Materials (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "AMD", "nombre": "Advanced Micro Devices (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ANET", "nombre": "Arista Networks (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ARM", "nombre": "Arm Holdings plc (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ASML", "nombre": "ASML Holding (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "AVGO", "nombre": "Broadcom Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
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
    {"ticker": "NVDA", "nombre": "NVIDIA Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "NXPI", "nombre": "NXP Semiconductors (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ORCL", "nombre": "Oracle Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "PANW", "nombre": "Palo Alto Networks (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "PLTR", "nombre": "Palantir Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "QCOM", "nombre": "Qualcomm Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SAP", "nombre": "SAP SE (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SHOP", "nombre": "Shopify Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SNOW", "nombre": "Snowflake Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "SONY", "nombre": "Sony Group Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TEAM", "nombre": "Atlassian Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TSM", "nombre": "Taiwan Semiconductor (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TWLO", "nombre": "Twilio Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "TXN", "nombre": "Texas Instruments (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "UBER", "nombre": "Uber Technologies (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "WDAY", "nombre": "Workday Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},
    {"ticker": "ZM", "nombre": "Zoom Video Communications (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Tecnología"},

    # =========================================================================
    # CEDEARS - SECTOR COMUNICACIONES & MEDIOS
    # =========================================================================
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
    {"ticker": "AMZN", "nombre": "Amazon.com Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "BABA", "nombre": "Alibaba Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "BKNG", "nombre": "Booking Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
    {"ticker": "BYDDY", "nombre": "BYD Company (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},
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
    {"ticker": "YUM", "nombre": "Yum! Brands (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Discrecional"},

    # =========================================================================
    # CEDEARS - SECTOR CONSUMO BÁSICO
    # =========================================================================
    {"ticker": "ABEV", "nombre": "Ambev S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
    {"ticker": "ADM", "nombre": "Archer-Daniels-Midland (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Cons. Básico"},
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
    {"ticker": "AIG", "nombre": "American International Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "AXP", "nombre": "American Express (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BAC", "nombre": "Bank of America (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BBAR", "nombre": "BBVA Argentina ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "BBD", "nombre": "Banco Bradesco (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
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
    {"ticker": "ICE", "nombre": "Intercontinental Exchange (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "ITUB", "nombre": "Itaú Unibanco (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "JPM", "nombre": "JPMorgan Chase (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MA", "nombre": "Mastercard Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MET", "nombre": "MetLife Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MMC", "nombre": "Marsh & McLennan (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "MS", "nombre": "Morgan Stanley (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "NU", "nombre": "Nu Holdings / Nubank (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "PGR", "nombre": "Progressive Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "PYPL", "nombre": "PayPal Holdings (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SAN", "nombre": "Banco Santander S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SCHW", "nombre": "Charles Schwab Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SPGI", "nombre": "S&P Global Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
    {"ticker": "SQ", "nombre": "Block Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Financiero"},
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
    {"ticker": "BHP", "nombre": "BHP Group Ltd. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "CLF", "nombre": "Cleveland-Cliffs (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "DD", "nombre": "DuPont de Nemours (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "DOW", "nombre": "Dow Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "FCX", "nombre": "Freeport-McMoRan (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "GFI", "nombre": "Gold Fields Ltd. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "GGB", "nombre": "Gerdau S.A. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
    {"ticker": "GOLD", "nombre": "Barrick Gold (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Materiales"},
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
    # CEDEARS - SECTOR UTILITIES & REAL ESTATE
    # =========================================================================
    {"ticker": "AEP", "nombre": "American Electric Power (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "CEPU", "nombre": "Central Puerto ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "D", "nombre": "Dominion Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "DUK", "nombre": "Duke Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "EDN", "nombre": "Edenor ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "EBR", "nombre": "Eletrobras (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "NEE", "nombre": "NextEra Energy (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "NGG", "nombre": "National Grid (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "SBS", "nombre": "Sabesp (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "SO", "nombre": "Southern Company (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Utilities"},
    {"ticker": "AMT", "nombre": "American Tower Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "CCI", "nombre": "Crown Castle Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "CRESY", "nombre": "Cresud ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "EQIX", "nombre": "Equinix Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "IRS", "nombre": "IRSA ADR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "O", "nombre": "Realty Income Corp. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "PLD", "nombre": "Prologis Inc. (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "PSA", "nombre": "Public Storage (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},
    {"ticker": "SPG", "nombre": "Simon Property Group (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "Real Estate"},

    # =========================================================================
    # CEDEARS - ETFs EN BYMA
    # =========================================================================
    {"ticker": "ARKK", "nombre": "ARK Innovation ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "DIA", "nombre": "SPDR Dow Jones ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "EEM", "nombre": "iShares Emerging Markets (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "EWZ", "nombre": "iShares MSCI Brazil (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "FXI", "nombre": "iShares China Large-Cap (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "GDX", "nombre": "VanEck Gold Miners ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "GLD", "nombre": "SPDR Gold Shares (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IBIT", "nombre": "iShares Bitcoin Trust ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IJH", "nombre": "iShares Core S&P Mid-Cap (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "IWM", "nombre": "iShares Russell 2000 (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "QQQ", "nombre": "Invesco QQQ Nasdaq 100 (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "SLV", "nombre": "iShares Silver Trust (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "SMH", "nombre": "VanEck Semiconductor ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "SPY", "nombre": "SPDR S&P 500 ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "URA", "nombre": "Global X Uranium ETF (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLE", "nombre": "Energy Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLF", "nombre": "Financial Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLI", "nombre": "Industrial Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLK", "nombre": "Technology Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLP", "nombre": "Consumer Staples Select SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLU", "nombre": "Utilities Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLV", "nombre": "Health Care Select Sector SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
    {"ticker": "XLY", "nombre": "Consumer Discretionary SPDR (CEDEAR)", "tipo": "CEDEAR → USD", "sector": "ETFs"},
]

def normalizar_ticker_byma(raw_ticker, conocidos_locales=None):
    """
    Convierte cualquier símbolo ingresado o importado de un broker argentino:
    - Acción local argentina (ej. GGAL o GGAL.BA) -> GGAL.BA.
    - CEDEAR (ej. AAPL, ISRG, VRTX) -> subyacente USD (AAPL, ISRG, VRTX).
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

    if not t.endswith(".BA") and sin_ba in {"YPF", "GGAL", "BMA", "PAM", "TGS", "CEPU", "EDN", "LOMA", "CRESY", "IRS", "BBAR", "SUPV", "TEO"}:
        return sin_ba

    if con_ba in locales_set:
        return con_ba

    return sin_ba

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_universo_byma():
    """
    Combina el catálogo completo sectorizado con los tickers operados en vivo en BYMA
    (data912.com/live/arg_cedears y arg_stocks).
    """
    mapa = {item["ticker"]: dict(item) for item in CATALOGO_BASE}
    locales_set = {item["ticker"] for item in CATALOGO_BASE if item["tipo"] == "Local ARS"}
    fuente_live = False

    try:
        r_ced = requests.get("https://data912.com/live/arg_cedears", headers=HEADERS, timeout=5)
        if r_ced.status_code == 200:
            data_c = r_ced.json()
            if isinstance(data_c, list) and len(data_c) > 0:
                fuente_live = True
                for row in data_c:
                    sym = str(row.get("symbol", "")).strip().upper()
                    if not sym or len(sym) > 6 or sym.endswith("D") or sym.endswith("C"):
                        continue
                    t_norm = normalizar_ticker_byma(sym, locales_set)
                    if t_norm and t_norm not in mapa and not t_norm.endswith(".BA"):
                        mapa[t_norm] = {
                            "ticker": t_norm,
                            "nombre": f"{t_norm} (CEDEAR BYMA)",
                            "tipo": "CEDEAR → USD",
                            "sector": "Otros CEDEARs BYMA"
                        }
    except Exception:
        pass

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
        key=lambda x: (0 if x["sector"] not in ("Otros CEDEARs BYMA", "Panel General BYMA") else 1, x["ticker"])
    )
    return lista_ordenada, fuente_live

def parsear_archivo_cartera(uploaded_file, locales_set=None):
    """Lee archivos CSV, TXT o Excel (.xlsx/.xls) exportados de brokers o tablas oficiales."""
    if uploaded_file is None:
        return []
    nombre = uploaded_file.name.lower()
    raw_bytes = uploaded_file.read()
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
