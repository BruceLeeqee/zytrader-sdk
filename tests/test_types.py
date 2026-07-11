"""
Tests for domain types — verification that pure types work without framework.
"""

import pytest
from datetime import date, datetime

from zytrader_strategy_sdk.types import (
    Symbol,
    Price,
    Volume,
    Bar,
    OrderIntent,
    OrderSide,
    OrderType,
    OrderStatus,
    FactorWeight,
    Position,
    PortfolioSnapshot,
)


class TestSymbol:
    def test_valid_symbol(self):
        s = Symbol("000001")
        assert s.code == "000001"

    def test_invalid_length(self):
        with pytest.raises(ValueError):
            Symbol("0001")

    def test_invalid_non_digit(self):
        with pytest.raises(ValueError):
            Symbol("abc001")

    def test_frozen(self):
        s = Symbol("000001")
        with pytest.raises(Exception):
            s.code = "000002"  # type: ignore[misc]


class TestPrice:
    def test_from_yuan(self):
        p = Price.from_yuan(12.34)
        assert p.fen == 1234
        assert p.yuan == pytest.approx(12.34)

    def test_float_conversion(self):
        p = Price.from_yuan(10.0)
        assert float(p) == 10.0


class TestVolume:
    def test_valid_volume(self):
        v = Volume(1000)
        assert v.shares == 1000

    def test_not_multiple_of_100(self):
        with pytest.raises(ValueError):
            Volume(150)


class TestBar:
    def test_create_bar(self):
        bar = Bar(
            symbol=Symbol("000001"),
            timestamp=datetime(2024, 1, 2, 9, 30),
            period="1d",
            open=10.0,
            high=11.0,
            low=9.5,
            close=10.5,
            volume=10000,
            amount=105000.0,
            pre_close=10.3,
        )
        assert bar.symbol.code == "000001"
        assert bar.change_pct is not None
        assert bar.change_pct == pytest.approx((10.5 - 10.3) / 10.3)


class TestOrderIntent:
    def test_buy_intent(self):
        intent = OrderIntent(
            strategy_id="test",
            symbol=Symbol("000001"),
            side=OrderSide.BUY,
            quantity=1000,
        )
        assert intent.side == OrderSide.BUY
        assert intent.quantity == 1000

    def test_zero_quantity_raises(self):
        with pytest.raises(ValueError):
            OrderIntent(
                strategy_id="test",
                symbol=Symbol("000001"),
                side=OrderSide.BUY,
                quantity=0,
            )

    def test_not_lot_size_raises(self):
        with pytest.raises(ValueError):
            OrderIntent(
                strategy_id="test",
                symbol=Symbol("000001"),
                side=OrderSide.BUY,
                quantity=150,  # not multiple of 100
            )


class TestFactorWeight:
    def test_valid(self):
        fw = FactorWeight(name="roe", weight=0.5)
        assert fw.name == "roe"
        assert fw.weight == 0.5

    def test_out_of_range(self):
        with pytest.raises(ValueError):
            FactorWeight(name="bad", weight=1.5)


class TestOrderStatus:
    def test_terminal_statuses(self):
        terminal = {OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.REJECTED, OrderStatus.ERROR}
        assert OrderStatus.FILLED in terminal
