import numpy as np
import pandas as pd
import pytest

from models.technicals import (
    calcular_rsi_wilder,
    calcular_sma,
    calcular_ema,
    calcular_rvol_previo,
)


def test_rsi_serie_plana_es_50():
    s = pd.Series([100.0] * 40)
    rsi = calcular_rsi_wilder(s, period=14).dropna()
    assert not rsi.empty
    assert np.allclose(rsi.values, 50.0)


def test_rsi_solo_alza_es_100():
    s = pd.Series(np.arange(100.0, 140.0))
    rsi = calcular_rsi_wilder(s, period=14).dropna()
    assert not rsi.empty
    assert np.allclose(rsi.values, 100.0)


def test_rsi_ventana_corta_devuelve_nan():
    s = pd.Series([100.0, 101.0, 102.0])
    rsi = calcular_rsi_wilder(s, period=14)
    assert rsi.isna().all()


def test_ema_vs_sma_no_se_confunden():
    s = pd.Series([10, 11, 12, 13, 14, 25, 26, 27, 28, 29], dtype=float)
    sma = calcular_sma(s, 5).iloc[-1]
    ema = calcular_ema(s, 5).iloc[-1]
    assert sma != ema


def test_rvol_usa_shift_y_rechaza_ventana_invalida():
    vol = pd.Series([100.0] * 5 + [300.0])
    rvol = calcular_rvol_previo(vol, window=5)
    assert pd.isna(rvol.iloc[4])
    assert pytest.approx(rvol.iloc[5]) == 3.0

    with pytest.raises(ValueError):
        calcular_rvol_previo(vol, window=0)


def test_ventana_invalida_sma_ema():
    s = pd.Series([1.0, 2.0, 3.0])
    with pytest.raises(ValueError):
        calcular_sma(s, 0)
    with pytest.raises(ValueError):
        calcular_ema(s, -1)
