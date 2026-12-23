"""Session-state helpers shared by every page."""

from typing import Any

import streamlit as st

from frontend.bootstrap import database_signature

DEFAULT_OPTIMIZATION = {
    "selected_tickers": None,
    "lookback_years": 3,
    "minimum_observations": 252,
    "min_weight": 0.0,
    "max_weight": 0.20,
    "cash_reserve": None,
    "frontier_points": 40,
    "risk_free_rate": None,
}


def language() -> str:
    return "en" if st.session_state.get("language") == "EN" else "tr"


def t(turkish: str, english: str) -> str:
    """Return the label in the language selected in the sidebar."""

    return english if language() == "en" else turkish


def seed(key: str, value: Any) -> str:
    """Give a widget its initial value once and return its key."""

    if key not in st.session_state:
        st.session_state[key] = value
    return key


def store_result(name: str, parameters: dict[str, Any], data: Any) -> None:
    """Keep an analysis result together with the inputs that produced it."""

    st.session_state[f"result_{name}"] = {
        "signature": database_signature(),
        "parameters": dict(parameters),
        "data": data,
    }


def load_result(name: str) -> dict[str, Any] | None:
    """Return a stored result unless the database has changed since it was made."""

    result = st.session_state.get(f"result_{name}")

    if result is None or result["signature"] != database_signature():
        return None
    return result


def flash(message: str, warning: str = "") -> None:
    st.session_state["flash"] = (message, warning)


def show_flash() -> None:
    message, warning = st.session_state.pop("flash", ("", ""))
    if message:
        st.success(message, icon=":material/check:")
    if warning:
        st.warning(warning, icon=":material/warning:")
