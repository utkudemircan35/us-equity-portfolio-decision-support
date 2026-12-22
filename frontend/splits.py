"""
Checks that stock splits were really applied.

The Excel importer treats a failed split download as "no splits", which gives wrong
share counts while every validation check still passes. These helpers use the strict
download and factor functions of transaction_service, so no formula is repeated here.
"""

from io import BytesIO
from zipfile import BadZipFile

import pandas as pd

import excel_importer
import transaction_service


class SplitMismatch(RuntimeError):
    """Stored split factors differ from the downloaded split history."""


def workbook_tickers(content: bytes) -> list[str]:
    """Return the tickers in the trades sheet; a malformed file is left to the importer."""

    try:
        trades = excel_importer.normalize_column_names(pd.read_excel(BytesIO(content), sheet_name="trades", engine="openpyxl"))
        return sorted(trades["ticker"].dropna().astype(str).str.strip().str.upper().unique())
    except (ValueError, KeyError, BadZipFile):
        return []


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
