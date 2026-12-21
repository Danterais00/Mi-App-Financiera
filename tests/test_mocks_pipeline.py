import json


def test_mock_respuesta_vacia_yma_fallback():
    payload = {"timestamp": "2026-12-21T00:00:00Z", "cotizaciones_merval": {}}
    raw = json.dumps(payload)
    parsed = json.loads(raw)
    assert isinstance(parsed.get("cotizaciones_merval"), dict)
    assert parsed["cotizaciones_merval"] == {}


def test_consistencia_claves_minimas_mock():
    registro = {"ticker": "GGAL.BA", "precio": 5000.0, "moneda": "ARS"}
    assert set(registro.keys()) >= {"ticker", "precio"}
    assert registro["precio"] > 0
