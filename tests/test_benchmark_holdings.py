"""A benchmark ticker that is also a portfolio holding must use its market prices."""

import pandas as pd
import pytest

import database
import portfolio_daily_calculator
import portfolio_refresh_service
import transaction_service
from test_backend_integration import (
    install_fake_asset_refresh,
    install_fake_market_refresh,
    seed_portfolio_transactions,
)


@pytest.fixture
def seeded_portfolio(isolated_database, no_split_history, monkeypatch):
    install_fake_asset_refresh(monkeypatch)
    install_fake_market_refresh(monkeypatch)
    seed_portfolio_transactions()


def refresh():
    return portfolio_refresh_service.run_portfolio_refresh(progress_callback=None)


def add_spy(date, side, price):
    transaction_service.add_trade(
        date=date, ticker="SPY", side=side, raw_shares=1.0, raw_price_usd=price,
        commission_usd=0.0, refresh_calculated_data=False,
    )


def spy_close(date):
    return database.fetch_all(
        "SELECT close_usd FROM market_prices WHERE ticker = 'SPY' AND date = ?", (date,)
    )[0]["close_usd"]


def closing_value(date):
    return database.fetch_all(
        "SELECT closing_value_usd FROM portfolio_daily WHERE date = ?", (date,)
    )[0]["closing_value_usd"]


def test_open_spy_position_is_valued(seeded_portfolio):
    refresh()
    last_date = database.fetch_all("SELECT MAX(date) AS date FROM portfolio_daily")[0]["date"]
    before = closing_value(last_date)

    add_spy("2024-01-10", "Buy", 400.0)
    refresh()

    assert closing_value(last_date) == pytest.approx(before - 400.0 + spy_close(last_date))


def test_closed_spy_position_uses_market_prices_while_held(seeded_portfolio):
    refresh()
    before = closing_value("2024-02-15")

    add_spy("2024-01-10", "Buy", 400.0)
    add_spy("2024-03-01", "Sell", 300.0)
    refresh()

    assert closing_value("2024-02-15") == pytest.approx(before - 400.0 + spy_close("2024-02-15"))


def test_benchmark_that_is_not_held_stays_out_of_the_portfolio(seeded_portfolio):
    refresh()
    prices = portfolio_daily_calculator.load_market_prices()
    assert set(prices["ticker"]) == {"AAPL", "MSFT"}
    assert isinstance(prices["date"].iloc[0], pd.Timestamp)
