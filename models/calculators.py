import pandas as pd
import numpy as np

def _v(val):
    if val is None or pd.isna(val):
        return None
    try:
        return float(val)
    except Exception:
        return None

# ==============================================================================
# PERFILES SECTORIALES (Define reglas eliminatorias y métricas aplicables)
# ==============================================================================
PERFILES_SECTOR = {
    "ETFs": {
        "es_financiero": False,
        "es_etf": True,
        "roic_min": None,
        "op_margin_min": None,
        "cash_conv_min": None,
        "int_cov_min": None,
        "deuda_ebitda_max_def": None,
        "deuda_ebitda_max_agr": None,
        "curr_ratio_min": None,
        "roe_min": None,
        "roa_min": None,
        "dilucion_max": None,
    },
    "Financiero": {
        "es_financiero": True,
        "roic_min": None,
        "op_margin_min": None,
        "cash_conv_min": None,
        "int_cov_min": None,
        "deuda_ebitda_max_def": None,
        "deuda_ebitda_max_agr": None,
        "curr_ratio_min": None,
        "roe_min": 0.08,
        "roa_min": 0.007,
        "dilucion_max": 0.06,
    },
    "Utilities": {
        "es_financiero": False,
        "roic_min": 0.04,
        "op_margin_min": 0.08,
        "cash_conv_min": 0.55,
        "int_cov_min": 1.8,
        "deuda_ebitda_max_def": 5.5,
        "deuda_ebitda_max_agr": 6.5,
        "curr_ratio_min": None,
        "roe_min": None,
        "roa_min": None,
        "dilucion_max": 0.06,
    },
    "Real Estate": {
        "es_financiero": False,
        "roic_min": 0.035,
        "op_margin_min": 0.10,
        "cash_conv_min": 0.55,
        "int_cov_min": 1.8,
        "deuda_ebitda_max_def": 6.0,
        "deuda_ebitda_max_agr": 7.0,
        "curr_ratio_min": None,
        "roe_min": None,
        "roa_min": None,
        "dilucion_max": 0.08,
    },
    "Cons. Básico": {
        "es_financiero": False,
        "roic_min": 0.06,
        "op_margin_min": 0.02,
        "cash_conv_min": 0.55,
        "int_cov_min": 2.0,
        "deuda_ebitda_max_def": 3.0,
        "deuda_ebitda_max_agr": 4.0,
        "curr_ratio_min": 0.65,
        "roe_min": None,
        "roa_min": None,
        "dilucion_max": 0.06,
    },
    "Cons. Discrecional": {
        "es_financiero": False,
        "roic_min": 0.06,
        "op_margin_min": 0.025,
        "cash_conv_min": 0.55,
        "int_cov_min": 2.0,
        "deuda_ebitda_max_def": 2.8,
        "deuda_ebitda_max_agr": 3.8,
        "curr_ratio_min": 0.75,
        "roe_min": None,
        "roa_min": None,
        "dilucion_max": 0.06,
    },
    "Energía": {
        "es_financiero": False,
        "roic_min": 0.05,
        "op_margin_min": 0.05,
        "cash_conv_min": 0.55,
        "int_cov_min": 2.0,
        "deuda_ebitda_max_def": 3.0,
        "deuda_ebitda_max_agr": 4.0,
        "curr_ratio_min": 0.85,
        "roe_min": None,
        "roa_min": None,
        "dilucion_max": 0.06,
    },
    "Materiales": {
        "es_financiero": False,
        "roic_min": 0.05,
        "op_margin_min": 0.05,
        "cash_conv_min": 0.55,
        "int_cov_min": 2.0,
        "deuda_ebitda_max_def": 3.0,
        "deuda_ebitda_max_agr": 4.0,
        "curr_ratio_min": 0.85,
        "roe_min": None,
        "roa_min": None,
        "dilucion_max": 0.06,
    },
}

PERFIL_DEFAULT = {
    "es_financiero": False,
    "roic_min": 0.06,
    "op_margin_min": 0.03,
    "cash_conv_min": 0.55,
    "int_cov_min": 2.0,
    "deuda_ebitda_max_def": 2.5,
    "deuda_ebitda_max_agr": 3.5,
    "curr_ratio_min": 0.85,
    "roe_min": None,
    "roa_min": None,
    "dilucion_max": 0.06,
}

def _obtener_perfil_sector(sector):
    if not sector:
        return PERFIL_DEFAULT
    return PERFILES_SECTOR.get(sector, PERFIL_DEFAULT)

def calcular_dcf_3_escenarios(fila, wacc_base=0.095):
    """
    Calcula Valor Intrínseco por acción en 3 escenarios (Pesimista, Base, Optimista)
    a partir de FCF por acción y tasas de crecimiento histórico/estimado.
    """
    precio = _v(fila.get("Precio"))
    fcf_yield = _v(fila.get("FCF Yield (%)"))
    if not precio or precio <= 0 or fcf_yield is None or fcf_yield <= 0:
        return None

    fcf_per_share = precio * fcf_yield
    rev_cagr = _v(fila.get("Revenue CAGR (%)"))
    fcf_cagr = _v(fila.get("FCF CAGR (%)"))

    candidatos_g = [g for g in [fcf_cagr, rev_cagr] if g is not None]
    g_raw = np.mean(candidatos_g) if candidatos_g else 0.06
    g_base = float(np.clip(g_raw, 0.02, 0.15))

    escenarios = {
        "pesimista": {"g": max(0.01, g_base * 0.65), "wacc": wacc_base + 0.015, "g_term": 0.020},
        "base":      {"g": g_base,                   "wacc": wacc_base,         "g_term": 0.025},
        "optimista": {"g": min(0.18, g_base * 1.25), "wacc": max(0.075, wacc_base - 0.010), "g_term": 0.030},
    }

    resultados = {}
    for nombre, p in escenarios.items():
        wacc = p["wacc"]
        g = p["g"]
        g_t = p["g_term"]
        if wacc <= g_t:
            wacc = g_t + 0.02
        vp_flujos = 0.0
        flujo = fcf_per_share
        for t in range(1, 6):
            flujo *= (1.0 + g)
            vp_flujos += flujo / ((1.0 + wacc) ** t)
        valor_terminal = (flujo * (1.0 + g_t)) / (wacc - g_t)
        vp_terminal = valor_terminal / ((1.0 + wacc) ** 5)
        resultados[nombre] = round(vp_flujos + vp_terminal, 2)

    # DCF Inverso: búsqueda binaria del crecimiento anual 'g' a 5 años que iguala el precio actual
    g_low, g_high = -0.10, 0.45
    for _ in range(30):
        g_mid = (g_low + g_high) / 2.0
        vp_f = 0.0
        fl = fcf_per_share
        for t in range(1, 6):
            fl *= (1.0 + g_mid)
            vp_f += fl / ((1.0 + wacc_base) ** t)
        vt = (fl * (1.0 + 0.025)) / max(0.015, wacc_base - 0.025)
        vp_t = vt / ((1.0 + wacc_base) ** 5)
        if (vp_f + vp_t) < precio:
            g_low = g_mid
        else:
            g_high = g_mid

    margen_seguridad = ((resultados["base"] / precio) - 1.0) * 100.0
    resultados["margen_seguridad"] = round(margen_seguridad, 1)
    resultados["g_implicito"] = round(((g_low + g_high) / 2.0) * 100.0, 1)
    resultados["precio"] = round(precio, 2)
    return resultados

def _formatear_snapshot_indicadores(d, sector="General"):
    """Construye un resumen compacto de los indicadores reales capturados para auditar cualquier empresa."""
    partes = [f"Sector: {sector}"]
    roic = _v(d.get("ROIC (%)"))
    roe = _v(d.get("ROE (%)"))
    roa = _v(d.get("ROA (%)"))
    op_m = _v(d.get("Operating Margin (%)"))
    net_m = _v(d.get("Margen Neto (%)"))
    cc = _v(d.get("Cash Conversion"))
    fcf_y = _v(d.get("FCF Yield (%)"))
    dil = _v(d.get("Dilución Acciones (%)"))
    ic = _v(d.get("Interest Coverage"))
    nd_eb = _v(d.get("Net Debt / EBITDA"))
    cr = _v(d.get("Current Ratio"))
    rev_c = _v(d.get("Revenue CAGR (%)"))

    if roic is not None: partes.append(f"ROIC: {roic*100:.1f}%")
    if roe is not None: partes.append(f"ROE: {roe*100:.1f}%")
    if roa is not None: partes.append(f"ROA: {roa*100:.2f}%")
    if op_m is not None: partes.append(f"Mg.Op: {op_m*100:.1f}%")
    if net_m is not None: partes.append(f"Mg.Neto: {net_m*100:.1f}%")
    if cc is not None: partes.append(f"CashConv: {cc:.2f}x")
    if fcf_y is not None: partes.append(f"FCF Yield: {fcf_y*100:.1f}%")
    if dil is not None: partes.append(f"Dilución: {dil*100:+.1f}%")
    if ic is not None: partes.append(f"Int.Cov: {ic:.1f}x")
    if nd_eb is not None: partes.append(f"Deuda/EBITDA: {nd_eb:.2f}x")
    if cr is not None: partes.append(f"Curr.Ratio: {cr:.2f}x")
    if rev_c is not None: partes.append(f"Rev CAGR: {rev_c*100:+.1f}%")

    return " · ".join(partes)

def evaluar_embudo_3_niveles(df_fun, lista_tickers, modo_estrategia, mapa_sectores=None):
    """
    Embudo Fundamental de 3 Niveles con Perfiles Sectoriales y Penalización Proporcional por Cobertura:
      - Nivel 1 (Calidad, Caja y Solvencia): Eliminatorio adaptado al sector.
      - Nivel 2 (Tracción y Valoración): Flexible por múltiplos y DCF.
      - Nivel 3 (Asignación de Capital y Contexto): Sin puntos gratuitos.
      - Cobertura Explícita (Opción B): Cada nivel multiplica su rendimiento relativo por
        (indicadores_disponibles / indicadores_aplicables_al_sector) para que la falta de datos
        nunca otorgue ventaja frente a empresas transparentes.
    """
    es_agresivo = "Agresivo" in modo_estrategia
    mapa = {d["Ticker"]: d for d in df_fun}
    mapa_sectores = mapa_sectores or {}
    aprobados = []
    descartados = []

    for t in lista_tickers:
        d = mapa.get(t)
        if not d:
            continue

        sector = mapa_sectores.get(t) or d.get("Sector") or "General"
        perfil = _obtener_perfil_sector(sector)
        if perfil.get("es_etf") or sector == "ETFs":
            descartados.append({
                "Ticker": t,
                "Empresa": d.get("Empresa", t),
                "Sector": sector,
                "Nivel": "Excluido (ETF)",
                "Motivo": "ℹ️ Instrumento ETF — no aplica embudo contable empresarial (evaluar por Análisis Técnico)."
            })
            continue
        es_fin = perfil["es_financiero"]

        # =========================================================
        # NIVEL 1: CALIDAD, CAJA Y SOLVENCIA (SEGÚN PERFIL SECTORIAL)
        # =========================================================
        razones_n1 = []
        roic = _v(d.get("ROIC (%)"))
        tend_roic = str(d.get("Tendencia ROIC", "-"))
        roe = _v(d.get("ROE (%)"))
        roa = _v(d.get("ROA (%)"))
        op_m = _v(d.get("Operating Margin (%)"))
        net_m = _v(d.get("Margen Neto (%)"))
        cash_conv = _v(d.get("Cash Conversion"))
        fcf_yield = _v(d.get("FCF Yield (%)"))
        dilucion = _v(d.get("Dilución Acciones (%)"))
        int_cov = _v(d.get("Interest Coverage"))
        nd_ebitda = _v(d.get("Net Debt / EBITDA"))
        curr_r = _v(d.get("Current Ratio"))

        # Filtros eliminatorios diferenciados por sector
        if net_m is not None and net_m < 0:
            razones_n1.append(f"Pérdidas netas ({net_m*100:.1f}%)")

        if es_fin:
            if perfil["roe_min"] is not None and roe is not None and roe < perfil["roe_min"]:
                razones_n1.append(f"ROE bancario bajo ({roe*100:.1f}% < {perfil['roe_min']*100:.0f}%)")
            if perfil["roa_min"] is not None and roa is not None and roa < perfil["roa_min"]:
                razones_n1.append(f"ROA bajo ({roa*100:.2f}% < {perfil['roa_min']*100:.1f}%)")
        else:
            if perfil["roic_min"] is not None and roic is not None and roic < perfil["roic_min"]:
                razones_n1.append(f"ROIC bajo para {sector} ({roic*100:.1f}% < {perfil['roic_min']*100:.1f}%)")
            if perfil["op_margin_min"] is not None and op_m is not None and op_m < perfil["op_margin_min"]:
                razones_n1.append(f"Margen operativo débil ({op_m*100:.1f}% < {perfil['op_margin_min']*100:.1f}%)")
            if fcf_yield is not None and fcf_yield < -0.02:
                razones_n1.append(f"Quema de caja libre (FCF Yield {fcf_yield*100:.1f}%)")
            if perfil["cash_conv_min"] is not None and cash_conv is not None and cash_conv < perfil["cash_conv_min"]:
                razones_n1.append(f"Baja conversión a caja ({cash_conv:.2f}x < {perfil['cash_conv_min']:.2f}x)")
            if perfil["int_cov_min"] is not None and int_cov is not None and int_cov < perfil["int_cov_min"]:
                razones_n1.append(f"Cobertura de intereses crítica ({int_cov:.2f}x < {perfil['int_cov_min']:.1f}x)")

            lim_deuda = perfil["deuda_ebitda_max_agr"] if es_agresivo else perfil["deuda_ebitda_max_def"]
            if lim_deuda is not None and nd_ebitda is not None and nd_ebitda > lim_deuda:
                razones_n1.append(f"Deuda neta elevada para {sector} ({nd_ebitda:.2f}x > {lim_deuda:.1f}x)")
            if perfil["curr_ratio_min"] is not None and curr_r is not None and curr_r < perfil["curr_ratio_min"]:
                razones_n1.append(f"Liquidez corriente ajustada ({curr_r:.2f}x < {perfil['curr_ratio_min']:.2f}x)")

        if perfil["dilucion_max"] is not None and dilucion is not None and dilucion > perfil["dilucion_max"]:
            razones_n1.append(f"Dilución excesiva (+{dilucion*100:.1f}% > {perfil['dilucion_max']*100:.0f}%)")

        if razones_n1:
            snapshot = _formatear_snapshot_indicadores(d, sector=sector)
            motivo_completo = f"❌ {' | '.join(razones_n1[:3])}  ||  📊 [{snapshot}]"
            descartados.append({
                "Ticker": t,
                "Empresa": d.get("Empresa", t),
                "Sector": sector,
                "Nivel": "Nivel 1 (Calidad/Caja/Solvencia)",
                "Motivo": motivo_completo
            })
            continue

        # =========================================================
        # PUNTUACIÓN CON COBERTURA EXPLÍCITA (SIN PREMIO POR DATOS FALTANTES)
        # =========================================================
        disp_total, apl_total = 0, 0

        # --- Puntaje Nivel 1 (máx 40 pts) ---
        n1_ganados, n1_disp_max, n1_techo_sector = 0.0, 0.0, 0.0

        if es_fin:
            # Perfil Financiero: ROE (16), ROA (12), Margen Neto (12) = 40 pts
            n1_techo_sector = 40.0
            apl_total += 3
            if roe is not None:
                disp_total += 1
                n1_disp_max += 16.0
                n1_ganados += min(16.0, max(0.0, (roe / 0.18) * 14.0))
            if roa is not None:
                disp_total += 1
                n1_disp_max += 12.0
                n1_ganados += min(12.0, max(0.0, (roa / 0.015) * 10.0))
            if net_m is not None:
                disp_total += 1
                n1_disp_max += 12.0
                n1_ganados += min(12.0, max(0.0, (net_m / 0.28) * 10.0))
        else:
            # Perfil No Financiero: ROIC (12), Tendencia ROIC (3), Mg Op (7), Cash Conv (6), Int Cov (6), Deuda/EBITDA (6) = 40 pts
            n1_techo_sector = 40.0
            apl_total += 6
            roic_spread = _v(d.get("ROIC - WACC Spread"))
            if roic is not None:
                disp_total += 1
                n1_disp_max += 12.0
                ref_roic = 0.12 if sector in ("Utilities", "Real Estate") else 0.20
                pts_r = min(10.0, max(0.0, (roic / ref_roic) * 9.0))
                # Bonus hasta +2 pts por creación neta de valor económico (ROIC > WACC)
                if roic_spread is not None and roic_spread > 0:
                    pts_r += min(2.0, roic_spread * 20.0)
                n1_ganados += min(12.0, pts_r)
            if tend_roic != "-":
                disp_total += 1
                n1_disp_max += 3.0
                if "Expansión" in tend_roic: n1_ganados += 3.0
                elif "Estable" in tend_roic: n1_ganados += 1.5
            if op_m is not None:
                disp_total += 1
                n1_disp_max += 7.0
                if op_m > 0.02:
                    n1_ganados += min(7.0, (op_m / 0.25) * 7.0)
            if cash_conv is not None:
                disp_total += 1
                n1_disp_max += 6.0
                if cash_conv >= 0.90: n1_ganados += 6.0
                elif cash_conv >= 0.75: n1_ganados += 4.0
                elif cash_conv >= 0.55: n1_ganados += 2.0
            if int_cov is not None:
                disp_total += 1
                n1_disp_max += 6.0
                if int_cov >= 5.0: n1_ganados += 6.0
                elif int_cov >= 3.0: n1_ganados += 3.5
                else: n1_ganados += 1.5
            if nd_ebitda is not None:
                disp_total += 1
                n1_disp_max += 6.0
                lim_bajo = 3.5 if sector in ("Utilities", "Real Estate") else 1.5
                lim_medio = 5.0 if sector in ("Utilities", "Real Estate") else 2.5
                if nd_ebitda <= lim_bajo: n1_ganados += 6.0
                elif nd_ebitda <= lim_medio: n1_ganados += 3.5
                else: n1_ganados += 1.5

        cob_n1 = (n1_disp_max / n1_techo_sector) if n1_techo_sector > 0 else 0.0
        score_n1 = ((n1_ganados / n1_disp_max) * 40.0 * cob_n1) if n1_disp_max > 0 else 0.0

        # --- Puntaje Nivel 2: Tracción y Valoración (máx 40 pts) ---
        rev_cagr = _v(d.get("Revenue CAGR (%)"))
        eps_cagr = _v(d.get("EPS CAGR (%)"))
        fcf_cagr = _v(d.get("FCF CAGR (%)"))
        fwd_pe = _v(d.get("Forward P/E"))
        per_val = _v(d.get("PER"))
        ev_ebitda = _v(d.get("EV/EBITDA"))
        peg = _v(d.get("PEG Ratio"))

        beta = _v(d.get("Beta"))
        wacc_est = 0.043 + (beta if beta and 0.4 <= beta <= 2.2 else 1.0) * 0.052
        dcf = None if es_fin else calcular_dcf_3_escenarios(d, wacc_base=wacc_est)

        n2_ganados, n2_disp_max = 0.0, 0.0
        if es_fin:
            # En financieras: Rev CAGR (10), EPS CAGR (10), Forward P/E (10), PER (5), PEG (5) = 40 pts
            n2_techo_sector = 40.0
            apl_total += 5
            if rev_cagr is not None:
                disp_total += 1
                n2_disp_max += 10.0
                if rev_cagr > 0.02: n2_ganados += min(10.0, rev_cagr * 65.0)
            if eps_cagr is not None:
                disp_total += 1
                n2_disp_max += 10.0
                if eps_cagr > 0.03: n2_ganados += min(10.0, eps_cagr * 60.0)
            if fwd_pe is not None and fwd_pe > 0:
                disp_total += 1
                n2_disp_max += 10.0
                if fwd_pe <= 12.0: n2_ganados += 10.0
                elif fwd_pe <= 16.0: n2_ganados += 6.0
                elif fwd_pe <= 20.0: n2_ganados += 3.0
            if per_val is not None and per_val > 0:
                disp_total += 1
                n2_disp_max += 5.0
                if per_val <= 13.0: n2_ganados += 5.0
                elif per_val <= 18.0: n2_ganados += 3.0
            if peg is not None and peg > 0:
                disp_total += 1
                n2_disp_max += 5.0
                if peg <= 1.2: n2_ganados += 5.0
                elif peg <= 2.0: n2_ganados += 2.5
        else:
            # No financieras: Rev CAGR (8), EPS CAGR (7), FCF CAGR (5), FCF Yield (6), EV/EBITDA (4), Fwd PE (4), PEG (4), DCF (6) = 44 pts
            n2_techo_sector = 44.0
            apl_total += 8
            if rev_cagr is not None:
                disp_total += 1
                n2_disp_max += 8.0
                if rev_cagr > 0.02: n2_ganados += min(8.0, rev_cagr * 55.0)
            if eps_cagr is not None:
                disp_total += 1
                n2_disp_max += 7.0
                if eps_cagr > 0.03: n2_ganados += min(7.0, eps_cagr * 45.0)
            if fcf_cagr is not None:
                disp_total += 1
                n2_disp_max += 5.0
                if fcf_cagr > 0.03: n2_ganados += min(5.0, fcf_cagr * 40.0)
            if fcf_yield is not None:
                disp_total += 1
                n2_disp_max += 6.0
                if fcf_yield > 0.01: n2_ganados += min(6.0, fcf_yield * 110.0)
            if ev_ebitda is not None and ev_ebitda > 0:
                disp_total += 1
                n2_disp_max += 4.0
                if ev_ebitda < 14: n2_ganados += 4.0
                elif ev_ebitda < 20: n2_ganados += 2.0
            if fwd_pe is not None and fwd_pe > 0:
                disp_total += 1
                n2_disp_max += 4.0
                lim_pe = 24 if es_agresivo else 18
                if fwd_pe < lim_pe: n2_ganados += 4.0
                elif fwd_pe < lim_pe * 1.4: n2_ganados += 2.0
            if peg is not None and peg > 0:
                disp_total += 1
                n2_disp_max += 4.0
                if peg <= 1.2: n2_ganados += 4.0
                elif peg <= 2.0: n2_ganados += 2.0
            if dcf is not None:
                disp_total += 1
                n2_disp_max += 6.0
                ms = dcf["margen_seguridad"]
                if ms >= 15.0: n2_ganados += 6.0
                elif ms >= 0.0: n2_ganados += 4.0
                elif ms >= -20.0: n2_ganados += 2.0

        cob_n2 = (n2_disp_max / n2_techo_sector) if n2_techo_sector > 0 else 0.0
        score_n2 = ((n2_ganados / n2_disp_max) * 40.0 * cob_n2) if n2_disp_max > 0 else 0.0

        # --- Puntaje Nivel 3: Asignación de Capital y Contexto (máx 20 pts, SIN puntos gratis) ---
        n3_ganados, n3_disp_max = 0.0, 0.0
        payout = _v(d.get("Payout Ratio (%)"))
        sh_yield = _v(d.get("Shareholder Yield (%)"))
        if sh_yield is None:
            sh_yield = _v(d.get("Div Yield (%)"))
        short_i = _v(d.get("Short Interest (%)"))
        upside = _v(d.get("Upside (%)"))

        n3_techo_sector = 18.0
        apl_total += 5

        if dilucion is not None:
            disp_total += 1
            n3_disp_max += 4.0
            if dilucion < -0.005: n3_ganados += 4.0
            elif dilucion <= 0.015: n3_ganados += 2.5
        if payout is not None:
            disp_total += 1
            n3_disp_max += 3.0
            if 0 <= payout <= 0.65: n3_ganados += 3.0
            elif payout <= 0.85: n3_ganados += 1.5
        if sh_yield is not None:
            disp_total += 1
            n3_disp_max += 4.0
            umbral_alto = 0.020 if es_agresivo else 0.030
            umbral_med = 0.008 if es_agresivo else 0.015
            if sh_yield >= umbral_alto: n3_ganados += 4.0
            elif sh_yield >= umbral_med: n3_ganados += 2.0
        if upside is not None:
            disp_total += 1
            n3_disp_max += 4.0
            if upside >= 0.15: n3_ganados += 4.0
            elif upside > 0.0: n3_ganados += 2.0
        if short_i is not None:
            disp_total += 1
            n3_disp_max += 3.0
            if short_i < 0.05: n3_ganados += 3.0
            elif short_i < 0.10: n3_ganados += 1.5

        cob_n3 = (n3_disp_max / n3_techo_sector) if n3_techo_sector > 0 else 0.0
        score_n3 = ((n3_ganados / n3_disp_max) * 20.0 * cob_n3) if n3_disp_max > 0 else 0.0

        cobertura_pct = round((disp_total / apl_total) * 100.0, 0) if apl_total > 0 else 0.0
        score_total = round(min(100.0, max(0.0, score_n1 + score_n2 + score_n3)), 1)

        aprobados.append({
            "Ticker": t,
            "Empresa": d.get("Empresa", t),
            "Sector": sector,
            "CoberturaPct": int(cobertura_pct),
            "ScoreTotal": score_total,
            "ScoreN1": round(score_n1, 1),
            "ScoreN2": round(score_n2, 1),
            "ScoreN3": round(score_n3, 1),
            "DCF": dcf,
            "Datos": d
        })

    ordenados = sorted(aprobados, key=lambda x: (x["ScoreTotal"], x["CoberturaPct"], x["ScoreN1"]), reverse=True)
    top5 = []
    conteo_sectores = {}
    rezagados_sector = []

    for cand in ordenados:
        sec = cand.get("Sector") or "General"
        if conteo_sectores.get(sec, 0) < 2:
            top5.append(cand)
            conteo_sectores[sec] = conteo_sectores.get(sec, 0) + 1
            if len(top5) == 5:
                break
        else:
            rezagados_sector.append(cand)

    # Si hay menos de 5 empresas en total y quedaron candidatas excedentes de un mismo sector, completar hasta 5
    if len(top5) < 5 and rezagados_sector:
        for cand in rezagados_sector:
            top5.append(cand)
            if len(top5) == 5:
                break

    return top5, descartados

def calcular_puntajes(df_fun, lista_tickers, modo_estrategia, mapa_sectores=None):
    df_raw = pd.DataFrame(df_fun)
    if df_raw.empty:
        return pd.DataFrame(), pd.DataFrame(), [], []

    df_total = df_raw.set_index("Ticker").T
    es_agresivo = "Agresivo" in modo_estrategia

    # Umbrales de referencia unificados con las reglas reales del embudo
    filas_comp = [
        ("Empresa", "-"),
        ("ROIC (%)", "> 6% (Ideal > 12%)"),
        ("ROIC - WACC Spread", "> 0% (Creación Valor)"),
        ("Tendencia ROIC", "Expansión / Estable"),
        ("Gross Margin (%)", "> 35%" if es_agresivo else "> 25%"),
        ("Operating Margin (%)", "> 3% (Ideal > 15%)"),
        ("Margen Neto (%)", "> 0% (Ideal > 10%)"),
        ("FCF Margin (%)", "> 10% (Calidad)"),
        ("ROE (%)", "> 8% (Bancos) / > 15%"),
        ("ROA (%)", "> 0.7% (Bancos) / > 6%"),
        ("Cash Conversion", ">= 0.55x (Ideal >= 0.90x)"),
        ("FCF Yield (%)", "> -2% (Ideal > 2%)" if es_agresivo else "> -2% (Ideal > 4%)"),
        ("SBC / Ventas (%)", "< 5.0% (Calidad Caja)"),
        ("Dilución Acciones (%)", "< 6.0% (Ideal < 1.5%)"),
        ("Interest Coverage", "> 2.00x (Ideal > 5.00x)"),
        ("Net Debt / EBITDA", "< 3.50x (Util < 6.5x)" if es_agresivo else "< 2.50x (Util < 5.5x)"),
        ("Debt/Equity", "< 1.50x" if es_agresivo else "< 1.00x"),
        ("Current Ratio", "> 0.85x (Ideal > 1.20x)" if es_agresivo else "> 0.85x (Ideal > 1.50x)"),
        ("Quick Ratio", "> 1.00x"),
        ("Revenue CAGR (%)", "> 2% (Ideal > 8%)"),
        ("EPS CAGR (%)", "> 3% (Ideal > 10%)"),
        ("FCF CAGR (%)", "> 3% (Ideal > 8%)"),
        ("PER", "-"),
        ("Div Yield (%)", "-" if es_agresivo else "> 1.2% (Ideal > 2.5%)"),
        ("Shareholder Yield (%)", "> 2.0%" if es_agresivo else "> 3.0%"),
        ("Payout Ratio (%)", "< 85% (Ideal < 65%)"),
        ("Short Interest (%)", "< 10% (Ideal < 5%)")
    ]

    datos_comp = {}
    for metrica, ref in filas_comp:
        if metrica in df_total.index:
            fila_dict = {"REFERENCIA": ref}
            for col in df_total.columns:
                fila_dict[col] = df_total.loc[metrica, col]
            datos_comp[metrica] = fila_dict

    df_comp = pd.DataFrame.from_dict(datos_comp, orient="index")
    top5, descartados = evaluar_embudo_3_niveles(df_fun, lista_tickers, modo_estrategia, mapa_sectores=mapa_sectores)

    return df_total, df_comp, top5, descartados
