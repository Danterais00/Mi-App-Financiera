from data.universo_byma import parsear_archivo_cartera
from data.news import _normalizar_div_yield_merval

class _DummyUpload:
    def __init__(self, name, content: bytes):
        self.name = name
        self._content = content
    def read(self):
        return self._content

def test_normalizar_div_yield_casos_borde():
    assert _normalizar_div_yield_merval(None) == 0.0
    assert _normalizar_div_yield_merval(-1.0) == 0.0
    assert _normalizar_div_yield_merval(32.0) == 0.32
    assert _normalizar_div_yield_merval(798.0) == 7.98

def test_parsear_csv_basico():
    up = _DummyUpload("cartera.csv", b"Ticker\nAAPL\nMSFT\nGGAL.BA\n")
    res = parsear_archivo_cartera(up)
    assert res == ["AAPL", "MSFT", "GGAL.BA"]

def test_parsear_archivo_vacio():
    up = _DummyUpload("vacio.csv", b"")
    assert parsear_archivo_cartera(up) == []
