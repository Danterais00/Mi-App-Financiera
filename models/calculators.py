import pandas as pd
import numpy as np

def _v(val):
    if val is None or pd.isna(val):
        return None
    try:
        return float(val)
    except:
        return None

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

    margen_seguridad = ((resultados["base"] / precio) - 1.0) * 100.0
    resultados["margen_seguridad"] = round(margen_seguridad, 1)
    resultados["precio"] = round(precio, 2)
    return resultados

def _formatear_snapshot_indicadores(d):
    """Construye un resumen compacto de los indicadores reales capturados para auditar cualquier empresa."""
    partes = []
    roic = _v(d.get("ROIC (%)"))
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
    if op_m is not None: partes.append(f"Mg.Op: {op_m*100:.1f}%")
    if net_m is not None: partes.append(f"Mg.Neto: {net_m*100:.1f}%")
    if cc is not None: partes.append(f"CashConv: {cc:.2f}x")
    if fcf_y is not None: partes.append(f"FCF Yield: {fcf_y*100:.1f}%")
    if dil is not None: partes.append(f"Dilución: {dil*100:+.1f}%")
    if ic is not None: partes.append(f"Int.Cov: {ic:.1f}x")
    if nd_eb is not None: partes.append(f"Deuda/EBITDA: {nd_eb:.2f}x")
    if cr is not None: partes.append(f"Curr.Ratio: {cr:.2f}x")
    if rev_c is not None: partes.append(f"Rev CAGR: {rev_c*100:+.1f}%")

    return " · ".join(partes) if partes else "Sin datos contables suficientes"

def evaluar_embudo_3_niveles(df_fun, lista_tickers, modo_estrategia):
    """
    Opción 2 (Filtro Híbrido) con Re-escalado Proporcional por Datos Disponibles:
      - Nivel 1 (Calidad, Caja y Solvencia): Eliminatorio estricto. Puntaje re-escalado a 40 pts
        según los indicadores realmente disponibles (no penaliza con 0 la ausencia de dato).
      - Nivel 2 (Tracción y Valoración DCF): Flexible (no expulsa empresas de calidad por precio).
        Puntaje re-escalado a 40 pts según los indicadores disponibles.
      - Nivel 3 (Asignación de Capital y Contexto): Re-escalado a 20 pts.
    """
    es_agresivo = "Agresivo" in modo_estrategia
    mapa = {d["Ticker"]: d for d in df_fun}
    aprobados = []
    descartados = []

    for t in lista_tickers:
        d = mapa.get(t)
        if not d:
            continue

        # =========================================================
        # NIVEL 1: CALIDAD, CAJA Y SOLVENCIA (ELIMINATORIO ESTRICTO)
        # =========================================================
        razones_n1 = []
        roic = _v(d.get("ROIC (%)"))
        tend_roic = str(d.get("Tendencia ROIC", "-"))
        op_m = _v(d.get("Operating Margin (%)"))
        net_m = _v(d.get("Margen Neto (%)"))
        cash_conv = _v(d.get("Cash Conversion"))
        fcf_yield = _v(d.get("FCF Yield (%)"))
        dilucion = _v(d.get("Dilución Acciones (%)"))
        int_cov = _v(d.get("Interest Coverage"))
        nd_ebitda = _v(d.get("Net Debt / EBITDA"))
        curr_r = _v(d.get("Current Ratio"))

        # 1.1 Rentabilidad y Creación de Valor
        if roic is not None and roic < 0.06:
            razones_n1.append(f"ROIC bajo ({roic*100:.1f}% < 6%)")
        if op_m is not None and op_m < 0.03:
            razones_n1.append(f"Margen operativo débil ({op_m*100:.1f}%)")
        if net_m is not None and net_m < 0:
            razones_n1.append(f"Pérdidas netas ({net_m*100:.1f}%)")

        # 1.2 Generación y Calidad de Caja
        if fcf_yield is not None and fcf_yield < -0.02:
            razones_n1.append(f"Quema de caja libre (FCF Yield {fcf_yield*100:.1f}%)")
        if cash_conv is not None and cash_conv < 0.55:
            razones_n1.append(f"Baja conversión a caja ({cash_conv:.2f}x < 0.55x)")
        if dilucion is not None and dilucion > 0.06:
            razones_n1.append(f"Dilución excesiva (+{dilucion*100:.1f}%)")

        # 1.3 Supervivencia Financiera
        if int_cov is not None and int_cov < 2.0:
            razones_n1.append(f"Cobertura de intereses crítica ({int_cov:.2f}x < 2.0x)")
        limite_deuda = 3.5 if es_agresivo else 2.5
        if nd_ebitda is not None and nd_ebitda > limite_deuda:
            razones_n1.append(f"Deuda neta elevada ({nd_ebitda:.2f}x > {limite_deuda}x)")
        if curr_r is not None and curr_r < 0.85:
            razones_n1.append(f"Liquidez corriente ajustada ({curr_r:.2f}x < 0.85x)")

        if razones_n1:
            snapshot = _formatear_snapshot_indicadores(d)
            motivo_completo = f"❌ {' | '.join(razones_n1[:3])}  ||  📊 Indicadores: [{snapshot}]"
            descartados.append({
                "Ticker": t,
                "Empresa": d.get("Empresa", t),
                "Nivel": "Nivel 1 (Calidad/Caja/Solvencia)",
                "Motivo": motivo_completo
            })
            continue

        # Puntaje Nivel 1 Re-escalado (sobre indicadores disponibles -> 0 a 40 pts)
        n1_ganados, n1_posibles = 0.0, 0.0

        if roic is not None:
            n1_posibles += 12.0
            n1_ganados += min(12.0, max(0.0, (roic / 0.20) * 10.0))
        if tend_roic != "-":
            n1_posibles += 3.0
            if "Expansión" in tend_roic: n1_ganados += 3.0
            elif "Estable" in tend_roic: n1_ganados += 1.5
        if op_m is not None:
            n1_posibles += 7.0
            if op_m > 0.05:
                n1_ganados += min(7.0, (op_m / 0.25) * 7.0)
        if cash_conv is not None:
            n1_posibles += 6.0
            if cash_conv >= 0.90: n1_ganados += 6.0
            elif cash_conv >= 0.75: n1_ganados += 4.0
            elif cash_conv >= 0.55: n1_ganados += 2.0
        if int_cov is not None:
            n1_posibles += 6.0
            if int_cov >= 5.0: n1_ganados += 6.0
            elif int_cov >= 3.0: n1_ganados += 3.5
            else: n1_ganados += 1.5
        if nd_ebitda is not None:
            n1_posibles += 6.0
            if nd_ebitda <= 1.5: n1_ganados += 6.0
            elif nd_ebitda <= 2.5: n1_ganados += 3.5
            else: n1_ganados += 1.5

        score_n1 = (n1_ganados / n1_posibles) * 40.0 if n1_posibles > 0 else 20.0

        # =========================================================
        # NIVEL 2: TRACCIÓN Y VALORACIÓN HÍBRIDA RE-ESCALADA (0 a 40 pts)
        # =========================================================
        rev_cagr = _v(d.get("Revenue CAGR (%)"))
        eps_cagr = _v(d.get("EPS CAGR (%)"))
        fcf_cagr = _v(d.get("FCF CAGR (%)"))
        fwd_pe = _v(d.get("Forward P/E"))
        ev_ebitda = _v(d.get("EV/EBITDA"))
        peg = _v(d.get("PEG Ratio"))

        beta = _v(d.get("Beta"))
        wacc_est = 0.043 + (beta if beta and 0.4 <= beta <= 2.2 else 1.0) * 0.052
        dcf = calcular_dcf_3_escenarios(d, wacc_base=wacc_est)

        n2_ganados, n2_posibles = 0.0, 0.0

        if rev_cagr is not None:
            n2_posibles += 8.0
            if rev_cagr > 0.02:
                n2_ganados += min(8.0, rev_cagr * 55.0)
        if eps_cagr is not None:
            n2_posibles += 7.0
            if eps_cagr > 0.03:
                n2_ganados += min(7.0, eps_cagr * 45.0)
        if fcf_cagr is not None:
            n2_posibles += 5.0
            if fcf_cagr > 0.03:
                n2_ganados += min(5.0, fcf_cagr * 40.0)
        if fcf_yield is not None:
            n2_posibles += 6.0
            if fcf_yield > 0.01:
                n2_ganados += min(6.0, fcf_yield * 110.0)
        if ev_ebitda is not None and ev_ebitda > 0:
            n2_posibles += 4.0
            if ev_ebitda < 14: n2_ganados += 4.0
            elif ev_ebitda < 20: n2_ganados += 2.0
        if fwd_pe is not None and fwd_pe > 0:
            n2_posibles += 4.0
            lim_pe = 24 if es_agresivo else 18
            if fwd_pe < lim_pe: n2_ganados += 4.0
            elif fwd_pe < lim_pe * 1.4: n2_ganados += 2.0
        if peg is not None and peg > 0:
            n2_posibles += 4.0
            if peg <= 1.2: n2_ganados += 4.0
            elif peg <= 2.0: n2_ganados += 2.0
        if dcf is not None:
            n2_posibles += 6.0
            ms = dcf["margen_seguridad"]
            if ms >= 15.0: n2_ganados += 6.0
            elif ms >= 0.0: n2_ganados += 4.0
            elif ms >= -20.0: n2_ganados += 2.0

        score_n2 = (n2_ganados / n2_posibles) * 40.0 if n2_posibles > 0 else 20.0

        # =========================================================
        # NIVEL 3: ASIGNACIÓN DE CAPITAL Y CONTEXTO RE-ESCALADO (0 a 20 pts)
        # =========================================================
        n3_ganados, n3_posibles = 4.0, 6.0  # Base institucional por solidez
        payout = _v(d.get("Payout Ratio (%)"))
        div_y = _v(d.get("Div Yield (%)"))
        short_i = _v(d.get("Short Interest (%)"))
        upside = _v(d.get("Upside (%)"))

        if dilucion is not None:
            n3_posibles += 4.0
            if dilucion < -0.005: n3_ganados += 4.0
            elif dilucion <= 0.015: n3_ganados += 2.5
        if payout is not None:
            n3_posibles += 3.0
            if 0 <= payout <= 0.65: n3_ganados += 3.0
            elif payout <= 0.85: n3_ganados += 1.5
        if not es_agresivo and div_y is not None:
            n3_posibles += 4.0
            if div_y >= 0.025: n3_ganados += 4.0
            elif div_y >= 0.012: n3_ganados += 2.0
        if upside is not None:
            n3_posibles += 4.0
            if upside >= 0.15: n3_ganados += 4.0
            elif upside > 0.0: n3_ganados += 2.0
        if short_i is not None:
            n3_posibles += 3.0
            if short_i < 0.05: n3_ganados += 3.0
            elif short_i < 0.10: n3_ganados += 1.5

        score_n3 = (n3_ganados / n3_posibles) * 20.0 if n3_posibles > 0 else 10.0

        score_total = round(min(100.0, max(0.0, score_n1 + score_n2 + score_n3)), 1)

        aprobados.append({
            "Ticker": t,
            "Empresa": d.get("Empresa", t),
            "ScoreTotal": score_total,
            "ScoreN1": round(score_n1, 1),
            "ScoreN2": round(score_n2, 1),
            "ScoreN3": round(score_n3, 1),
            "DCF": dcf,
            "Datos": d
        })

    top5 = sorted(aprobados, key=lambda x: (x["ScoreTotal"], x["ScoreN1"], x["ScoreN2"]), reverse=True)[:5]
    return top5, descartados

def calcular_puntajes(df_fun, lista_tickers, modo_estrategia):
    df_raw = pd.DataFrame(df_fun)
    if df_raw.empty:
        return pd.DataFrame(), pd.DataFrame(), [], []

    df_total = df_raw.set_index("Ticker").T
    es_agresivo = "Agresivo" in modo_estrategia

    filas_comp = [
        ("Empresa", "-"),
        ("ROIC (%)", "> 12%"),
        ("Tendencia ROIC", "Expansión"),
        ("Gross Margin (%)", "> 40%" if es_agresivo else "> 30%"),
        ("Operating Margin (%)", "> 15%"),
        ("Margen Neto (%)", "> 10%"),
        ("ROE (%)", "> 15%"),
        ("ROA (%)", "> 6%"),
        ("Cash Conversion", ">= 1.00x"),
        ("FCF Yield (%)", "> 2%" if es_agresivo else "> 4%"),
        ("Dilución Acciones (%)", "< 2.0%"),
        ("Interest Coverage", "> 5.00x"),
        ("Net Debt / EBITDA", "< 2.50x" if es_agresivo else "< 1.50x"),
        ("Debt/Equity", "< 1.50x" if es_agresivo else "< 1.00x"),
        ("Current Ratio", "> 1.20x" if es_agresivo else "> 1.50x"),
        ("Quick Ratio", "> 1.00x"),
        ("Revenue CAGR (%)", "> 8%"),
        ("EPS CAGR (%)", "> 10%"),
        ("FCF CAGR (%)", "> 8%"),
        ("PER", "-"),
        ("Div Yield (%)", "-" if es_agresivo else "> 2.5%"),
        ("Payout Ratio (%)", "< 70%"),
        ("Short Interest (%)", "< 10%")
    ]

    datos_comp = {}
    for metrica, ref in filas_comp:
        if metrica in df_total.index:
            fila_dict = {"REFERENCIA": ref}
            for col in df_total.columns:
                fila_dict[col] = df_total.loc[metrica, col]
            datos_comp[metrica] = fila_dict

    df_comp = pd.DataFrame.from_dict(datos_comp, orient="index")
    top5, descartados = evaluar_embudo_3_niveles(df_fun, lista_tickers, modo_estrategia)

    return df_total, df_comp, top5, descartados
