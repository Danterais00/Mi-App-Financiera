from pathlib import Path
import json
from data.universo_byma import (
    RATIOS_CEDEAR,
    CATALOGO_BASE,
    normalizar_ticker_byma,
    calcular_metricas_cedear_local,
)

def test_ratios_incluyen_amzn_y_xyz():
    assert "AMZN" in RATIOS_CEDEAR
    assert "XYZ" in RATIOS_CEDEAR
    assert any(x["ticker"] == "XYZ" for x in CATALOGO_BASE)

def test_normalizar_ticker_casos_especiales():
    assert normalizar_ticker_byma("BRKB") == "BRK-B"
    assert normalizar_ticker_byma("GGAL.BA") == "GGAL.BA"

def test_ccl_implicito_y_ceros():
    mapa = {"AAPL": {"precio_ars": 1000.0, "volumen_ars": 50_000_000.0, "pct_change": 1.0}}
    res = calcular_metricas_cedear_local("AAPL", 200.0, mapa_byma=mapa, ccl_ref=1100.0)
    assert res is not None
    assert round(res["ccl_implicito"], 2) == 100.0
    assert calcular_metricas_cedear_local("AAPL", 0.0, mapa_byma=mapa, ccl_ref=1100.0) is None

def test_datos_criticos_json_estructura():
    root = Path(__file__).resolve().parent.parent
    data = json.loads((root / "datos_criticos.json").read_text(encoding="utf-8"))
    for k in ("timestamp", "cotizaciones_merval", "macro_arg_critica", "valuaciones_usa", "valuaciones_arg"):
        assert k in data
