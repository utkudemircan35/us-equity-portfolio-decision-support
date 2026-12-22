"""
Cached, read-only access to dashboard_service.

Every function takes the database signature, so a pipeline run from the terminal
also expires the cache.
"""

import streamlit as st

import dashboard_service as service
from frontend.bootstrap import database_signature


@st.cache_data(show_spinner=False)
def _overview(signature, limit):
    return service.get_overview_dashboard_data(recent_activity_limit=limit)


@st.cache_data(show_spinner=False)
def _holdings(signature, status, include_cash):
    return service.get_holdings_table(status=status, include_cash=include_cash)


@st.cache_data(show_spinner=False)
def _history(signature, start, end):
    return service.get_portfolio_history(start_date=start, end_date=end)


@st.cache_data(show_spinner=False)
def _tickers(signature):
    return service.get_available_security_tickers()


@st.cache_data(show_spinner=False)
def _security_history(signature, ticker, start, end):
    return service.get_security_history(ticker, start_date=start, end_date=end)


def overview(limit: int = 20):
    return _overview(database_signature(), limit)


def holdings(status: str = "OPEN", include_cash: bool = True):
    return _holdings(database_signature(), status, include_cash)


def portfolio_history(start: str | None = None, end: str | None = None):
    return _history(database_signature(), start, end)


def security_tickers():
    return _tickers(database_signature())


def security_history(ticker: str, start: str | None = None, end: str | None = None):
    return _security_history(database_signature(), ticker, start, end)
