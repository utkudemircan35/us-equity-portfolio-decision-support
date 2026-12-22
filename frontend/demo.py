"""
Synthetic demo portfolio.

Every ticker, company and price here is invented (the ".D" suffix marks them).
Only the data providers are replaced. The demo workbook runs through the same
eight-stage backend pipeline as a real one, into a separate database file.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from zlib import crc32

import numpy as np
import pandas as pd

from frontend.bootstrap import PROJECT_ROOT

DEMO_DATABASE_PATH = PROJECT_ROOT / ".demo" / "demo_portfolio.sqlite3"
PRICE_START = pd.Timestamp("2022-01-03")
DEMO_RISK_FREE_RATE = 0.04

# ticker: (name, type, sector, industry, start price, drift, beta, own volatility, listed)
SECURITIES = {
    "ALFA.D": ("Alfa Demo Software", "EQUITY", "Technology", "Software", 82, 0.17, 1.25, 0.20, None),
    "BETA.D": ("Beta Demo Chips", "EQUITY", "Technology", "Semiconductors", 46, 0.24, 1.60, 0.30, None),
    "GAMA.D": ("Gama Demo Bank", "EQUITY", "Financial Services", "Banks", 58, 0.09, 1.00, 0.16, None),
    "DLTA.D": ("Delta Demo Pharma", "EQUITY", "Healthcare", "Drug Manufacturers", 121, 0.07, 0.55, 0.17, None),
    "EPSL.D": ("Epsilon Demo Energy", "EQUITY", "Energy", "Oil & Gas", 39, 0.05, 0.70, 0.26, None),
    "ZETA.D": ("Zeta Demo Foods", "EQUITY", "Consumer Defensive", "Packaged Foods", 64, 0.06, 0.45, 0.12, None),
    "INDX.D": ("Demo Broad Index ETF", "ETF", None, None, 210, 0.10, 1.00, 0.02, None),
    "BOND.D": ("Demo Bond ETF", "ETF", None, None, 98, 0.03, 0.08, 0.05, None),
    "NOVA.D": ("Nova Demo Robotics", "EQUITY", "Industrials", "Machinery", 27, 0.20, 1.50, 0.38, "2026-05-04"),
    "OMGA.D": ("Omega Demo Retail", "EQUITY", "Consumer Cyclical", "Retail", 73, -0.08, 1.10, 0.27, None),
    "BNCH.D": ("Demo Benchmark", "ETF", None, None, 400, 0.10, 1.00, 0.005, None),
}


def demo_prices(ticker: str) -> pd.DataFrame:
    """Return the same invented price path for a ticker on every call."""

    name, _, _, _, start_price, drift, beta, own_vol, listed = SECURITIES[ticker]
    dates = pd.bdate_range(PRICE_START, pd.Timestamp.today().normalize() - pd.Timedelta(days=1))
    market = np.random.default_rng(467).standard_normal(len(dates)) * 0.15 / np.sqrt(252)
    own = np.random.default_rng(crc32(name.encode())).standard_normal(len(dates))
    returns = drift / 252 + beta * market + own * own_vol / np.sqrt(252)
    close = pd.Series(start_price * np.cumprod(1 + returns), index=dates).round(2)

    if listed is not None:
        close = close[close.index >= pd.Timestamp(listed)]

    date_text = close.index.strftime("%Y-%m-%d")
    return pd.DataFrame(
        {
            "key": ticker + "|" + date_text,
            "ticker": ticker,
            "date": date_text,
            "close_usd": close.to_numpy(float),
            "adjusted_close_usd": close.to_numpy(float),
        }
    )


def _download_prices(ticker, start_date, end_date) -> pd.DataFrame:
    if ticker not in SECURITIES:
        raise ValueError(f"{ticker} is not part of the synthetic demo data.")

    prices = demo_prices(ticker)
    inside = (prices["date"] >= start_date.isoformat()) & (prices["date"] < end_date.isoformat())
    return prices[inside].reset_index(drop=True)


def _download_metadata(ticker):
    if ticker not in SECURITIES:
        return {}, "Not part of the synthetic demo data."

    name, kind, sector, industry, *_ = SECURITIES[ticker]
    return {"longName": name, "quoteType": kind, "sector": sector, "industry": industry}, None


def demo_workbook() -> dict[str, pd.DataFrame]:
    """Build the three source sheets, buying and selling at the demo closes."""

    closes = {t: demo_prices(t).set_index("date")["close_usd"] for t in SECURITIES}

    def on_or_after(ticker: str, day: str) -> tuple[str, float]:
        series = closes[ticker]
        actual = series.index[series.index >= day][0]
        return actual, float(series[actual])

    plan = [
        ("2023-01-10", "INDX.D", 3000), ("2023-01-10", "ALFA.D", 2200),
        ("2023-01-11", "GAMA.D", 1500), ("2023-02-06", "BETA.D", 1800),
        ("2023-03-13", "DLTA.D", 1400), ("2023-04-10", "OMGA.D", 1600),
        ("2023-06-12", "ZETA.D", 1200), ("2023-08-07", "EPSL.D", 1100),
        ("2023-10-09", "BOND.D", 1500), ("2024-01-15", "INDX.D", 1500),
        ("2024-04-08", "BETA.D", 1200), ("2024-07-15", "ALFA.D", 1300),
        ("2024-11-11", "OMGA.D", "ALL"), ("2024-11-12", "GAMA.D", 1400),
        ("2025-03-10", "DLTA.D", 1000), ("2025-06-09", "BOND.D", 1200),
        ("2025-09-15", "BETA.D", -1500), ("2025-09-16", "INDX.D", 1800),
        ("2026-02-09", "ZETA.D", 900), ("2026-06-15", "NOVA.D", 900),
        ("2026-10-05", "ALFA.D", 700),
    ]
    held: dict[str, float] = {}
    trades = []

    for day, ticker, amount in plan:
        actual, price = on_or_after(ticker, day)
        if amount == "ALL":
            side, shares = "Sell", held[ticker]
        else:
            side = "Buy" if amount > 0 else "Sell"
            shares = round(abs(amount) / price, 4)
        held[ticker] = held.get(ticker, 0.0) + (shares if side == "Buy" else -shares)
        trades.append((actual, "16:30:00", ticker, side, shares, price, 1.5, False))

    cash = [("2023-01-09", "10:00:00", "DEPOSIT", 12000.0)]
    cash += [
        (day.strftime("%Y-%m-%d"), "10:00:00", "DEPOSIT", 400.0)
        for day in pd.bdate_range("2023-03-01", "2026-11-30", freq="BMS")
    ]
    cash += [
        ("2025-01-06", "11:00:00", "WITHDRAWAL", 1000.0),
        ("2024-12-31", "18:00:00", "INTEREST", 38.4),
        ("2025-12-31", "18:00:00", "INTEREST", 61.25),
    ]
    dividends = [
        (f"{year}-{month}-15", "18:00:00", ticker, amount)
        for year in (2024, 2025, 2026)
        for month, ticker, amount in (
            ("03", "INDX.D", 14.2), ("06", "GAMA.D", 18.9), ("09", "ZETA.D", 9.75), ("10", "BOND.D", 21.3),
        )
    ]
    return {
        "trades": pd.DataFrame(
            trades,
            columns=["date", "time", "ticker", "side", "shares", "price_usd", "commission_usd", "is_gift"],
        ),
        "cash_movements": pd.DataFrame(cash, columns=["date", "time", "type", "amount_usd"]),
        "dividends": pd.DataFrame(dividends, columns=["date", "time", "ticker", "net_dividend_usd"]),
    }


def activate(database_path: Path = DEMO_DATABASE_PATH) -> None:
    """Point the backend at the demo database and at the invented data providers."""

    import asset_metadata
    import database
    import database_setup
    import excel_importer
    import market_data
    import portfolio_pipeline
    import portfolio_refresh_service
    import risk_calculator
    import transaction_service

    database_path.parent.mkdir(parents=True, exist_ok=True)

    for module in (database, database_setup, portfolio_pipeline, portfolio_refresh_service):
        module.DATABASE_PATH = database_path

    market_data.DEFAULT_BENCHMARKS = ("BNCH.D",)
    market_data.download_ticker_prices = _download_prices
    asset_metadata.download_yahoo_metadata = _download_metadata
    excel_importer.download_split_history = lambda tickers: {t: [] for t in tickers}
    transaction_service.download_split_history_strict = lambda ticker: []
    risk_calculator.get_us_10_year_treasury_rate = lambda: {
        "rate": DEMO_RISK_FREE_RATE,
        "percentage": DEMO_RISK_FREE_RATE * 100,
        "source": "Synthetic demo rate",
        "observation_date": pd.Timestamp.today().strftime("%Y-%m-%d"),
    }


def build() -> None:
    """Run the demo workbook through the real eight-stage pipeline."""

    from portfolio_pipeline import run_portfolio_pipeline

    with TemporaryDirectory() as folder:
        workbook = Path(folder) / "demo.xlsx"
        with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
            for sheet, frame in demo_workbook().items():
                frame.to_excel(writer, sheet_name=sheet, index=False)
        run_portfolio_pipeline(excel_path=workbook, replace_existing=True, progress_callback=None)
