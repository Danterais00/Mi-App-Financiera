from models.calculators import (
    calcular_dcf_3_escenarios,
    evaluar_embudo_3_niveles,
    calcular_puntajes,
)

def test_dcf_rechaza_fcf_negativo_o_cero():
    assert calcular_dcf_3_escenarios({"Precio": 100.0, "FCF Yield (%)": 0.0}) is None
    assert calcular_dcf_3_escenarios({"Precio": 100.0, "FCF Yield (%)": -0.05}) is None
    assert calcular_dcf_3_escenarios({"Precio": 0.0, "FCF Yield (%)": 0.05}) is None

def test_dcf_escenarios_ordenados():
    res = calcular_dcf_3_escenarios({
        "Precio": 100.0,
        "FCF Yield (%)": 0.05,
        "Revenue CAGR (%)": 0.08,
        "FCF CAGR (%)": 0.08,
    }, wacc_base=0.095)
    assert res is not None
    assert res["pesimista"] <= res["base"] <= res["optimista"]

def test_embudo_excluye_etfs_del_top5():
    df_fun = [
        {"Ticker": "SPY", "Empresa": "SPDR S&P 500", "Precio": 700.0, "Margen Neto (%)": None},
        {"Ticker": "AAPL", "Empresa": "Apple", "Precio": 200.0, "Margen Neto (%)": 0.25, "ROIC (%)": 0.30, "Operating Margin (%)": 0.30, "Cash Conversion": 1.0, "Interest Coverage": 20.0, "Net Debt / EBITDA": 0.5, "Current Ratio": 1.2, "Dilución Acciones (%)": -0.01},
    ]
    top5, descartados = evaluar_embudo_3_niveles(df_fun, ["SPY", "AAPL"], "Fortaleza (Defensivo)", {"SPY": "ETFs", "AAPL": "Tecnología"})
    assert all(x["Ticker"] != "SPY" for x in top5)
    assert any(d["Ticker"] == "SPY" and d["Nivel"] == "Excluido (ETF)" for d in descartados)

def test_puntajes_columnas_y_filas():
    df_fun = [{"Ticker": "AAPL", "Empresa": "Apple", "Precio": 200.0, "Margen Neto (%)": 0.25}]
    df_total, df_comp, top5, descartados = calcular_puntajes(df_fun, ["AAPL"], "Crecimiento (Agresivo)")
    assert not df_total.empty
    assert "REFERENCIA" in df_comp.columns
