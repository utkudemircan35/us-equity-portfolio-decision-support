"""The example template, its column guide and checks on an uploaded workbook."""

from io import BytesIO
import re
from zipfile import BadZipFile

import pandas as pd

from frontend.bootstrap import PROJECT_ROOT  # also makes the backend importable

import excel_importer

TEMPLATE_PATH = PROJECT_ROOT / "portfolio_template.xlsx"
SHEETS = ("trades", "cash_movements", "dividends")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

# (sheet, column, Turkish, English). The template's "guide" sheet has the same rows.
GUIDE = [
    ("trades, cash_movements, dividends", "date",
     "İşlem, nakit hareketi veya temettü ödeme tarihi. Yıl-ay-gün yazın: `2024-06-12`.",
     "Trade, cash movement or dividend payment date. Write year-month-day: `2024-06-12`."),
    ("trades, cash_movements, dividends", "time",
     "Saat, örneğin `16:00:00`. Bilinmiyorsa hücre boş kalabilir; sütun başlığını silmeyin.",
     "Time, for example `16:00:00`. The cell may be empty; keep the column heading."),
    ("trades, dividends", "ticker", "Yahoo Finance'teki hisse veya ETF kodu: `AAPL`.",
     "Stock or ETF code used by Yahoo Finance: `AAPL`."),
    ("trades", "side", "Alış için `Buy`, satış için `Sell`.", "`Buy` or `Sell`."),
    ("trades", "shares", "İşlem adedi. Satışta da pozitif yazılır: `0.5`.",
     "Number of shares. Positive for sales too: `0.5`."),
    ("trades", "price_usd", "Hisse başına işlem fiyatı, USD. Bölünmeye göre düzeltmeyin.",
     "Trade price per share in USD. Do not adjust it for splits."),
    ("trades", "commission_usd", "İşlemin toplam komisyonu, USD. Yoksa `0`.",
     "Total commission for the trade in USD. Enter `0` if none."),
    ("trades", "is_gift",
     "İsteğe bağlı. Hediye hissede `TRUE`, normal işlemde `FALSE` veya boş. Hediye satırı `Buy`, komisyonu `0` olmalı.",
     "Optional. `TRUE` for gift shares, otherwise `FALSE` or empty. A gift must be `Buy` with commission `0`."),
    ("cash_movements", "type", "`DEPOSIT` para yatırma, `WITHDRAWAL` para çekme, `INTEREST` faiz/nema.",
     "`DEPOSIT`, `WITHDRAWAL` or `INTEREST`."),
    ("cash_movements", "amount_usd", "Pozitif USD tutarı. 125 USD çekim için `WITHDRAWAL` ve `125`.",
     "Positive USD amount. For a 125 USD withdrawal, enter `WITHDRAWAL` and `125`."),
    ("dividends", "net_dividend_usd", "Stopaj sonrası hesaba geçen net temettü, USD.",
     "Net dividend received after withholding tax, in USD."),
]


def read(source) -> dict[str, pd.DataFrame]:
    """Read the source sheets; a malformed file is left to the importer's own errors."""

    try:
        sheets = pd.read_excel(source, sheet_name=None, engine="openpyxl")
    except (ValueError, KeyError, BadZipFile):
        return {}
    return {name: excel_importer.normalize_column_names(sheets[name]) for name in SHEETS if name in sheets}


def unclear_dates(sheets: dict[str, pd.DataFrame]) -> list[str]:
    """
    Find dates typed as text in another order.

    The importer reads the text "12.06.2024" as 6 December without an error. Real
    Excel dates and year-month-day text are safe.
    """

    return [
        f"{name} {index + 2}: {value}"
        for name, frame in sheets.items() if "date" in frame
        for index, value in frame["date"].items()
        if isinstance(value, str) and not ISO_DATE.match(value.strip())
    ]


def _row_keys(frame: pd.DataFrame) -> pd.Series:
    dates = pd.to_datetime(frame["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    columns = [c for c in ("ticker", "side", "type", "shares", "price_usd", "amount_usd", "net_dividend_usd") if c in frame]
    return dates + "|" + frame[columns].astype({c: float for c in columns if frame[c].dtype.kind in "if"}).astype(str).agg("|".join, axis=1)


def leftover_examples(sheets: dict[str, pd.DataFrame]) -> list[str]:
    """Name example rows that still stand where the template has them."""

    found = []
    for name, example in read(TEMPLATE_PATH).items():
        frame = sheets.get(name)
        if frame is None or frame.empty or not set(example.columns) - {"is_gift"} <= set(frame.columns):
            continue
        rows = [i + 2 for i, (own, sample) in enumerate(zip(_row_keys(frame), _row_keys(example))) if own == sample]
        if rows:
            found.append(f"{name}: " + ", ".join(map(str, rows)))
    return found


def tickers(content: bytes) -> list[str]:
    trades = read(BytesIO(content)).get("trades")
    if trades is None or "ticker" not in trades:
        return []
    return sorted(trades["ticker"].dropna().astype(str).str.strip().str.upper().unique())
