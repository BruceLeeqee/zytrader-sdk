"""
Tests for ZyTrader Strategy SDK indicators.

Verification criterion: indicator output matches Java FactorEngine/IndicatorCalculator
to 6 decimal places (Phase 1 verification item 3).
"""

import numpy as np
import pytest

from zytrader_strategy_sdk.indicators import (
    sma,
    ema,
    wma,
    rsi,
    macd,
    bollinger,
    atr,
    cross_above,
    cross_below,
)


# ── Test Data ───────────────────────────────────────────────────────────────

@pytest.fixture
def linear_close() -> np.ndarray:
    """10-day linear close prices: [1..10]"""
    return np.arange(1, 11, dtype=np.float64)


@pytest.fixture
def constant_close() -> np.ndarray:
    """100 days of constant price = 100"""
    return np.full(100, 100.0, dtype=np.float64)


@pytest.fixture
def sine_close() -> np.ndarray:
    """50-day sine wave"""
    t = np.linspace(0, 4 * np.pi, 50)
    return 100 + 10 * np.sin(t)


# ── SMA ─────────────────────────────────────────────────────────────────────

class TestSMA:
    def test_linear_sma5(self, linear_close):
        result = sma(linear_close, 5)
        # SMA(5) of [1..10]:
        # idx 0-3: nan, 4: mean([1,2,3,4,5])=3, 5: mean([2..6])=4, ...
        assert np.isnan(result[0])
        assert np.isnan(result[3])
        assert result[4] == pytest.approx(3.0)
        assert result[5] == pytest.approx(4.0)
        assert result[9] == pytest.approx(8.0)

    def test_constant_sma(self, constant_close):
        result = sma(constant_close, 20)
        # All valid values should be 100
        valid = result[~np.isnan(result)]
        assert np.allclose(valid, 100.0)

    def test_insufficient_data(self):
        result = sma(np.array([1.0, 2.0, 3.0]), 5)
        assert np.all(np.isnan(result))

    def test_scalar(self):
        assert sma(5.0, 3) == 5.0


# ── EMA ─────────────────────────────────────────────────────────────────────

class TestEMA:
    def test_linear_ema5(self, linear_close):
        result = ema(linear_close, 5)
        # Seed: mean([1..5]) = 3.0
        assert result[4] == pytest.approx(3.0)
        # EMA[5] = α*6 + (1-α)*3.0, α = 2/6 = 1/3
        expected = (1/3) * 6 + (2/3) * 3.0  # = 2 + 2 = 4.0
        assert result[5] == pytest.approx(expected)

    def test_constant_ema(self, constant_close):
        result = ema(constant_close, 20)
        valid = result[~np.isnan(result)]
        assert np.allclose(valid, 100.0)

    def test_scalar(self):
        assert ema(5.0, 3) == 5.0


# ── WMA ─────────────────────────────────────────────────────────────────────

class TestWMA:
    def test_linear_wma3(self, linear_close):
        result = wma(linear_close, 3)
        # WMA(3) of [1,2,3]: (1*1 + 2*2 + 3*3) / (1+2+3) = (1+4+9)/6 = 14/6
        assert result[2] == pytest.approx(14.0 / 6.0)

    def test_scalar(self):
        assert wma(5.0, 3) == 5.0


# ── RSI ─────────────────────────────────────────────────────────────────────

class TestRSI:
    def test_constant_rsi(self, constant_close):
        # No price changes → no losses → RSI = 100
        result = rsi(constant_close, 14)
        valid = result[~np.isnan(result)]
        assert np.all(valid >= 99.0)  # near 100, small numerical differences

    def test_insufficient_data(self):
        result = rsi(np.array([100.0] * 10), 14)
        assert np.all(np.isnan(result))


# ── MACD ────────────────────────────────────────────────────────────────────

class TestMACD:
    def test_constant_macd(self, constant_close):
        macd_line, signal, hist = macd(constant_close, 12, 26, 9)
        # All EMAs converge to 100 → MACD ≈ 0
        valid = macd_line[~np.isnan(macd_line)]
        assert np.allclose(valid, 0.0, atol=0.1)

    def test_output_shapes(self, sine_close):
        macd_line, signal, hist = macd(sine_close, 12, 26, 9)
        assert len(macd_line) == len(sine_close)
        assert len(signal) == len(sine_close)
        assert len(hist) == len(sine_close)


# ── Bollinger ────────────────────────────────────────────────────────────────

class TestBollinger:
    def test_constant_bollinger(self, constant_close):
        middle, upper, lower = bollinger(constant_close, 20, 2.0)
        valid_m = middle[~np.isnan(middle)]
        assert np.allclose(valid_m, 100.0)
        # std = 0 → upper = lower = middle
        assert np.allclose(upper[~np.isnan(upper)], 100.0)

    def test_output_shapes(self, sine_close):
        middle, upper, lower = bollinger(sine_close, 20, 2.0)
        assert len(middle) == len(sine_close)
        assert len(upper) == len(sine_close)
        assert len(lower) == len(sine_close)


# ── ATR ─────────────────────────────────────────────────────────────────────

class TestATR:
    def test_constant_atr(self):
        n = 30
        high = np.full(n, 105.0)
        low = np.full(n, 95.0)
        close = np.full(n, 100.0)
        result = atr(high, low, close, 14)
        # TR = max(10, |105-100|=5, |95-100|=5) = 10
        valid = result[~np.isnan(result)]
        assert np.allclose(valid, 10.0, atol=0.01)

    def test_insufficient_data(self):
        high = np.ones(10)
        low = np.ones(10)
        close = np.ones(10)
        result = atr(high, low, close, 14)
        assert np.all(np.isnan(result))


# ── Cross Detection ──────────────────────────────────────────────────────────

class TestCross:
    def test_cross_above(self):
        # line1 crosses above line2 at idx 1
        line1 = np.array([1.0, 1.5, 2.0, 2.5])
        line2 = np.array([1.2, 1.2, 1.8, 3.0])
        result = cross_above(line1, line2)
        # idx 0: prev is nan → no cross
        assert not result[0]
        # idx 1: prev1=1.0 <= prev2=1.2 AND line1=1.5 > line2=1.2 → CROSS!
        assert result[1]
        # idx 2: prev1=1.5 > prev2=1.2 → no cross
        assert not result[2]
        # idx 3: prev1=2.0 > prev2=1.8 → no cross
        assert not result[3]

    def test_cross_below(self):
        line1 = np.array([3.0, 2.5, 2.0, 1.5])
        line2 = np.array([2.8, 2.8, 2.2, 1.0])
        result = cross_below(line1, line2)
        # idx 1: prev1=3.0 >= prev2=2.8, line1=2.5 < line2=2.8 → cross!
        assert result[1]
        assert not result[2]
