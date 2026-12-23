"""Flags trades whose price is far from that day's market close."""

import pandas as pd

import transaction_service
from frontend import data

# A stock rarely moves this far from its close within one day.
TOLERANCE = 0.20


def outliers(trades: pd.DataFrame, closes: pd.DataFrame, tolerance: float = TOLERANCE) -> pd.DataFrame:
    """Compare split-adjusted trade prices with closes (ticker, date, close_usd)."""

    trades = trades[~trades["is_gift"].astype(bool)].copy()
    trades["date"] = pd.to_datetime(trades["date"])
    merged = trades.merge(closes, on=["ticker", "date"], how="inner")
    merged = merged[merged["close_usd"] > 0]
    merged["difference"] = merged["price_usd"] / merged["close_usd"] - 1.0
    far = merged[merged["difference"].abs() > tolerance]
    return far.sort_values("difference", key=abs, ascending=False).reset_index(drop=True)


def check_portfolio() -> tuple[pd.DataFrame, int]:
    """Return (suspicious trades, number of trades)."""

    trades = transaction_service.list_trades()
    histories = [
        data.security_history(ticker)[["date", "close_usd"]].assign(ticker=ticker)
        for ticker in data.security_tickers()["ticker"]
    ]
    if trades.empty or not histories:
        return trades.head(0), len(trades)
    closes = pd.concat(histories, ignore_index=True)
    closes["date"] = pd.to_datetime(closes["date"])
    return outliers(trades, closes), len(trades)
