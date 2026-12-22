"""Input checks and reshaping between backend results and widgets."""

from typing import Any

import pandas as pd


def drawdown_series(history: pd.DataFrame) -> pd.Series:
    """
    Re-express the stored cumulative TWR as distance from its running peak.

    The backend returns maximum drawdown as one number and no daily series, so the
    chart needs this reshaping. A test checks that its minimum equals the backend's
    portfolio_maximum_drawdown.
    """

    if history.empty:
        return pd.Series(dtype=float)
    wealth = 1.0 + history.set_index("date")["cumulative_twr"].astype(float)
    return wealth / wealth.cummax() - 1.0


def period_start(last_date: pd.Timestamp, period: str) -> str | None:
    """Translate a period button into a start date for the backend filter."""

    last_date = pd.Timestamp(last_date)
    offsets = {
        "1M": pd.DateOffset(months=1),
        "3M": pd.DateOffset(months=3),
        "6M": pd.DateOffset(months=6),
        "1Y": pd.DateOffset(years=1),
    }
    if period == "YTD":
        return f"{last_date.year}-01-01"
    if period in offsets:
        return (last_date - offsets[period]).strftime("%Y-%m-%d")
    return None


def optimization_errors(parameters: dict[str, Any]) -> list[str]:
    """Return the names of parameters that are clearly out of range."""

    errors = []
    if parameters["selected_tickers"] is not None and len(parameters["selected_tickers"]) < 2:
        errors.append("selected_tickers")
    if parameters["lookback_years"] <= 0:
        errors.append("lookback_years")
    if parameters["minimum_observations"] <= 1:
        errors.append("minimum_observations")
    if not 0 <= parameters["min_weight"] <= parameters["max_weight"] <= 1:
        errors.append("weights")
    if parameters["cash_reserve"] is not None and not 0 <= parameters["cash_reserve"] < 1:
        errors.append("cash_reserve")
    if parameters["frontier_points"] < 2:
        errors.append("frontier_points")
    if parameters["risk_free_rate"] is not None and not 0 <= parameters["risk_free_rate"] < 1:
        errors.append("risk_free_rate")
    return errors


def valid_date_range(start: Any, end: Any) -> bool:
    return pd.Timestamp(start) <= pd.Timestamp(end)
