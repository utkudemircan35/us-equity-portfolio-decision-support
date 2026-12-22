"""Display-only formatting. Source values are never changed."""

from typing import Any

import pandas as pd

MISSING = "—"


def is_missing(value: Any) -> bool:
    return value is None or bool(pd.isna(value))


def usd(value: Any, signed: bool = False) -> str:
    if is_missing(value):
        return MISSING
    number = round(float(value), 2) + 0.0
    sign = "-" if number < 0 else "+" if signed and number > 0 else ""
    return f"{sign}${abs(number):,.2f}"


def percent(value: Any, signed: bool = False, turkish: bool = False) -> str:
    """0.887 -> 88.70% in English, %88.70 in Turkish."""

    if is_missing(value):
        return MISSING
    number = round(float(value) * 100, 2) + 0.0
    sign = "-" if number < 0 else "+" if signed and number > 0 else ""
    text = f"{abs(number):,.2f}"
    return f"{sign}%{text}" if turkish else f"{sign}{text}%"


def price(value: Any) -> str:
    if is_missing(value):
        return MISSING
    number = float(value)
    return f"${number:,.4f}" if 0 < abs(number) < 1 else f"${number:,.2f}"


def shares(value: Any, signed: bool = False) -> str:
    if is_missing(value):
        return MISSING
    number = round(float(value), 6) + 0.0
    text = f"{abs(number):,.6f}".rstrip("0").rstrip(".")
    sign = "-" if number < 0 else "+" if signed and number > 0 else ""
    return sign + text


def ratio(value: Any) -> str:
    return MISSING if is_missing(value) else f"{float(value):.2f}"


def integer(value: Any) -> str:
    return MISSING if is_missing(value) else f"{int(value):,}"


def date(value: Any) -> str:
    return MISSING if is_missing(value) else pd.Timestamp(value).strftime("%Y-%m-%d")


def text(value: Any) -> str:
    return MISSING if is_missing(value) or str(value) == "" else str(value)
