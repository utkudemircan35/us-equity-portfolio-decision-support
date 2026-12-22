"""Security Analysis."""

import pandas as pd
import streamlit as st

import dashboard_service as service
from frontend import data, formatting as fmt
from frontend.adapters import valid_date_range
from frontend.components import charts, tables
from frontend.components.controls import risk_free_input
from frontend.components.errors import analysis_error
from frontend.components.metrics import header, pct, section, strip, tone
from frontend.components.style import ACCENT, NEGATIVE, POSITIVE
from frontend.state import load_result, store_result, t


def event_markers(history: pd.DataFrame) -> list[dict]:
    groups = [
        (history[history["trade_flow_usd"] > 0], "trade_flow_usd", t("Alış", "Buy"), "triangle-up", POSITIVE),
        (history[history["trade_flow_usd"] < 0], "trade_flow_usd", t("Satış", "Sell"), "triangle-down", NEGATIVE),
        (history[history["dividend_usd"] > 0], "dividend_usd", t("Temettü", "Dividend"), "diamond", ACCENT),
    ]
    return [
        {"x": rows["date"], "y": rows["close_usd"], "name": name, "symbol": symbol, "color": color,
         "text": [f"{name}: {fmt.usd(abs(v))}" for v in rows[column]]}
        for rows, column, name, symbol, color in groups if not rows.empty
    ]


def render() -> None:
    tickers = data.security_tickers()
    if tickers.empty:
        header("Security Analysis")
        st.info(t("Günlük geçmişi olan hisse yok.", "No security has daily history yet."))
        return

    info = tickers.set_index("ticker")
    header("Security Analysis", t("Kapanmış pozisyonlar da seçilebilir", "Closed positions can be selected too"))
    left, middle, right = st.columns([2, 1, 1])
    names = {
        k: f"{k} · {r.company_name}" + ("" if r.status == "OPEN" else f" ({tables.status_label(r.status)})")
        for k, r in info.iterrows()
    }
    if st.session_state.get("security_ticker") not in names:
        st.session_state["security_ticker"] = next(iter(names))
    ticker = left.selectbox(t("Hisse", "Security"), list(names), format_func=names.get, key="security_ticker")
    row = info.loc[ticker]
    first, last = row["start_date"].date(), row["end_date"].date()
    start = middle.date_input(t("Başlangıç", "From"), first, first, last, key=f"security_from_{ticker}")
    end = right.date_input(t("Bitiş", "To"), last, first, last, key=f"security_to_{ticker}")

    if not valid_date_range(start, end):
        st.warning(t("Başlangıç tarihi bitişten sonra olamaz.", "The start date cannot be after the end date."))
        return
    try:
        history = data.security_history(ticker, str(start), str(end))
    except ValueError as error:
        analysis_error(error)
        return

    latest = history.iloc[-1]
    strip([
        (t("Kapanış fiyatı", "Close"), fmt.price(latest["close_usd"]), fmt.date(latest["date"]), ""),
        (t("Pozisyon değeri", "Position value"), fmt.usd(latest["closing_value_usd"]),
         f"{fmt.shares(latest['closing_shares'])} " + t("adet", "shares"), ""),
        (t("Kümülatif TWR", "Cumulative TWR"), pct(latest["cumulative_twr"], signed=True),
         t("İlk alıştan beri", "Since the first purchase"), tone(latest["cumulative_twr"])),
        (t("Durum", "Status"), tables.status_label(row["status"]), f"{row['sector']}  ·  {row['industry']}", ""),
    ])
    section(t("Fiyat ve işlemler", "Price and trades"))
    charts.line(history["date"], history["close_usd"], "security_price", t("Kapanış", "Close"), kind="price",
                markers=event_markers(history))
    left, right = st.columns(2, gap="large")
    with left:
        section(t("Pozisyon değeri", "Position value"))
        charts.line(history["date"], history["closing_value_usd"], "security_value", t("Değer", "Value"), height=240)
    with right:
        section(t("Kümülatif TWR", "Cumulative TWR"))
        charts.line(history["date"], history["cumulative_twr"], "security_twr", "TWR", kind="pct", height=240)
    section(t("Günlük getiri", "Daily return"))
    charts.daily_bars(history["date"], history["daily_return"], "security_daily")

    section(
        t("Performans karşılaştırması", "Performance comparison"),
        t(
            "TWR sizin elde tutma döneminizi ölçer. Yıllık getiri, volatilite ve Sharpe ise fiyat serisinden, "
            "bileşik getiriyle hesaplanır; Risk sayfası aritmetik ortalama kullandığı için aynı hissenin "
            "Sharpe değeri orada farklıdır.",
            "TWR measures your holding period. Annual return, volatility and Sharpe use the price series with "
            "compounded return; the Risk page uses the arithmetic mean, so the same security shows a different "
            "Sharpe ratio there.",
        ),
    )
    stored = load_result("performance")
    rate = risk_free_input("security", stored["parameters"]["risk_free_rate"] if stored else None)
    if st.button(t("Performans tablosunu hesapla", "Calculate performance table"), type="primary"):
        try:
            with st.spinner(t("Hesaplanıyor", "Calculating")):
                store_result("performance", {"risk_free_rate": rate}, service.get_security_performance(rate))
        except Exception as error:
            analysis_error(error)
            return
        stored = load_result("performance")
    if stored is None:
        return
    details = stored["data"]["risk_free_rate"]
    st.caption(
        t("Risksiz oran (yıllık)", "Risk-free rate (annual)") + f": {pct(details['rate'])}  ·  {details['source']}  ·  "
        + fmt.date(details["observation_date"])
    )
    tables.show(stored["data"]["performance"], [
        ("ticker", t("Hisse", "Ticker"), "text"), ("status", t("Durum", "Status"), "status"),
        ("start_date", t("Başlangıç", "From"), "date"), ("end_date", t("Bitiş", "To"), "date"),
        ("trade_count", t("İşlem", "Trades"), "int"), ("security_twr", "TWR", "pct_signed"),
        ("annualized_return", t("Yıllık getiri", "Annual return"), "pct_signed"),
        ("annualized_volatility", t("Volatilite", "Volatility"), "pct"), ("sharpe_ratio", "Sharpe", "ratio"),
        ("maximum_drawdown", t("Maks. düşüş", "Max. drawdown"), "pct_signed"),
        ("total_dividends_usd", t("Temettü", "Dividends"), "usd"),
        ("realized_pnl_usd", t("Gerçekleşen K/Z", "Realized"), "usd_signed"),
        ("unrealized_pnl_usd", t("Açık K/Z", "Unrealized"), "usd_signed"),
    ])
