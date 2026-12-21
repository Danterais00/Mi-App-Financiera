from __future__ import annotations
import numpy as np
import pandas as pd


def calcular_rsi_wilder(close: pd.Series, period: int = 14) -> pd.Series:
    """RSI de Wilder con manejo explicito de series planas y ventanas cortas."""
    s = pd.to_numeric(close, errors="coerce").astype(float)
    if s.empty or period <= 0:
        return pd.Series(dtype=float, index=s.index)

    delta = s.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta.clip(upper=0.0))

    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()

    rsi = pd.Series(np.nan, index=s.index, dtype=float)
    valid = avg_gain.notna() & avg_loss.notna()
    both_zero = valid & (avg_gain == 0.0) & (avg_loss == 0.0)
    loss_zero = valid & (avg_loss == 0.0) & (avg_gain > 0.0)
    normal = valid & (avg_loss > 0.0)

    rsi.loc[both_zero] = 50.0
    rsi.loc[loss_zero] = 100.0
    rs = avg_gain.loc[normal] / avg_loss.loc[normal]
    rsi.loc[normal] = 100.0 - (100.0 / (1.0 + rs))
    return rsi.clip(0.0, 100.0)


def calcular_sma(series: pd.Series, window: int) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce").astype(float)
    if window <= 0:
        raise ValueError("window debe ser mayor que 0")
    return s.rolling(window=window, min_periods=window).mean()


def calcular_ema(series: pd.Series, span: int) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce").astype(float)
    if span <= 0:
        raise ValueError("span debe ser mayor que 0")
    return s.ewm(span=span, adjust=False, min_periods=span).mean()


def calcular_rvol_previo(volume: pd.Series, window: int = 20) -> pd.Series:
    """RVOL usando el promedio previo desplazado (shift(1)) para evitar fuga de datos."""
    v = pd.to_numeric(volume, errors="coerce").astype(float)
    if window <= 0:
        raise ValueError("window debe ser mayor que 0")
    baseline = v.shift(1).rolling(window=window, min_periods=window).mean()
    out = pd.Series(np.nan, index=v.index, dtype=float)
    mask = baseline > 0
    out.loc[mask] = v.loc[mask] / baseline.loc[mask]
    return out
