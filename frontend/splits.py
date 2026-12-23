"""
Checks that stock splits were really applied.

The Excel importer treats a failed split download as "no splits", which gives wrong
share counts while every validation check still passes. These helpers use the strict
download and factor functions of transaction_service, so no formula is repeated here.
"""

import pandas as pd

import transaction_service


class SplitMismatch(RuntimeError):
    """Stored split factors differ from the downloaded split history."""


def download(tickers: list[str]) -> tuple[dict[str, list], dict[str, str]]:
    """Return (split history, reason for each ticker that could not be checked)."""

    history, failed = {}, {}
    for ticker in tickers:
        try:
            history[ticker] = transaction_service.download_split_history_strict(ticker)
        except Exception as error:
            failed[ticker] = str(error)
    return history, failed


def mismatched_tickers(trades: pd.DataFrame, history: dict[str, list]) -> list[str]:
    """Compare stored factors with the history, for the tickers present in it."""

    wrong = {
        row.ticker
        for row in trades.itertuples()
        if row.ticker in history
        and abs(row.split_factor - transaction_service.calculate_split_factor(row.date, history[row.ticker])) > 1e-9
    }
    return sorted(wrong)


def require_match(history: dict[str, list]) -> None:
    wrong = mismatched_tickers(transaction_service.list_trades(), history)
    if wrong:
        raise SplitMismatch("Stock splits were not applied correctly for: " + ", ".join(wrong))
