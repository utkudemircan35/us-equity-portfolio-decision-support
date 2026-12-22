"""Optimization inputs shared by the Optimization and Rebalancing pages."""

from typing import Any

import streamlit as st

from frontend import data
from frontend.adapters import optimization_errors
from frontend.state import DEFAULT_OPTIMIZATION, seed, t


def risk_free_input(prefix: str, saved: float | None) -> float | None:
    """Return a manual annual rate as a decimal, or None for the backend default."""

    manual = st.toggle(
        t("Risksiz oranı elle gir", "Enter the risk-free rate manually"),
        key=seed(f"{prefix}_manual_rate", saved is not None),
        help=t(
            "Kapalıyken ABD 10 yıllık tahvil faizi (^TNX) Yahoo Finance'ten alınır.",
            "When off, the US 10-year Treasury yield (^TNX) comes from Yahoo Finance.",
        ),
    )
    if not manual:
        return None
    return st.number_input(
        t("Yıllık oran, ondalık (0.04 = %4)", "Annual rate, decimal (0.04 = 4%)"),
        min_value=0.0, max_value=0.99, step=0.0025, format="%.4f",
        key=seed(f"{prefix}_rate", saved if saved is not None else 0.04),
    )


def optimization_controls(prefix: str) -> dict[str, Any]:
    """Render the inputs, remember them for the other page and return them."""

    saved = st.session_state.get("optimization_parameters", DEFAULT_OPTIMIZATION)
    holdings = data.holdings(include_cash=False)
    options = holdings.loc[holdings["asset_type"].isin(["EQUITY", "ETF"]), "ticker"].tolist()
    chosen = [x for x in (saved["selected_tickers"] or options) if x in options]

    tickers = st.multiselect(
        t("Optimize edilecek hisseler", "Securities to optimize"),
        options, key=seed(f"{prefix}_tickers", chosen),
        help=t(
            "Seçilmeyen açık pozisyonlar mevcut ağırlığında sabit kalır.",
            "Open positions that are not selected keep their current weight.",
        ),
    )
    left, middle, right, last = st.columns(4)
    minimum = left.number_input(
        t("Minimum ağırlık (%)", "Minimum weight (%)"), 0.0, 100.0, step=1.0,
        key=seed(f"{prefix}_min", saved["min_weight"] * 100),
    )
    maximum = middle.number_input(
        t("Maksimum ağırlık (%)", "Maximum weight (%)"), 0.0, 100.0, step=1.0,
        key=seed(f"{prefix}_max", saved["max_weight"] * 100),
    )
    lookback = right.number_input(
        t("Geriye bakış (yıl)", "Lookback (years)"), 1, 20, key=seed(f"{prefix}_years", saved["lookback_years"]),
    )
    observations = last.number_input(
        t("Minimum gözlem (gün)", "Minimum observations (days)"), 2, 5000, step=21,
        key=seed(f"{prefix}_observations", saved["minimum_observations"]),
        help=t(
            "Fiyat geçmişi bundan kısa olan hisse sabit bırakılır.",
            "A security with a shorter price history stays fixed.",
        ),
    )
    left, middle, right = st.columns([1, 1, 2])
    points = left.number_input(
        t("Frontier nokta sayısı", "Frontier points"), 2, 200, step=5,
        key=seed(f"{prefix}_points", saved["frontier_points"]),
    )
    with middle:
        custom_cash = st.toggle(
            t("Nakit payını elle belirle", "Set the cash reserve"),
            key=seed(f"{prefix}_manual_cash", saved["cash_reserve"] is not None),
            help=t("Kapalıyken mevcut nakit ağırlığı korunur.", "When off, the current cash weight is kept."),
        )
        cash = None
        if custom_cash:
            cash = st.number_input(
                t("Hedef nakit (%)", "Target cash (%)"), 0.0, 99.0, step=1.0,
                key=seed(f"{prefix}_cash", (saved["cash_reserve"] or 0.0) * 100),
            ) / 100
    with right:
        rate = risk_free_input(prefix, saved["risk_free_rate"])

    parameters = {
        "selected_tickers": sorted(tickers),
        "lookback_years": int(lookback),
        "minimum_observations": int(observations),
        "min_weight": minimum / 100,
        "max_weight": maximum / 100,
        "cash_reserve": cash,
        "frontier_points": int(points),
        "risk_free_rate": rate,
    }
    st.session_state["optimization_parameters"] = parameters
    return parameters


def show_parameter_errors(parameters: dict[str, Any]) -> bool:
    """Explain invalid inputs. Return True when the run must not start."""

    messages = {
        "selected_tickers": t("En az iki hisse seçin.", "Select at least two securities."),
        "weights": t(
            "Minimum ağırlık, maksimum ağırlıktan büyük olamaz.",
            "The minimum weight cannot be greater than the maximum weight.",
        ),
    }
    errors = optimization_errors(parameters)
    for name in errors:
        st.warning(messages.get(name, t("Geçersiz değer: ", "Invalid value: ") + name))
    return bool(errors)
