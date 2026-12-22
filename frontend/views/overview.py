"""Portfolio Overview."""

import streamlit as st

from frontend import data, formatting as fmt
from frontend.adapters import period_start
from frontend.components import charts, tables
from frontend.components.metrics import header, pct, section, strip, tone
from frontend.state import seed, t


def activity_columns():
    return [
        ("date", t("Tarih", "Date"), "date"), ("event_type", t("İşlem", "Event"), "text"),
        ("ticker", t("Hisse", "Ticker"), "text"), ("quantity", t("Adet", "Quantity"), "shares"),
        ("price_usd", t("Fiyat", "Price"), "price"), ("commission_usd", t("Komisyon", "Commission"), "usd"),
        ("cash_flow_usd", t("Nakit etkisi", "Cash flow"), "usd_signed"),
    ]


def render() -> None:
    dashboard = data.overview()
    summary = dashboard["overview"]
    header(
        "Overview",
        t("Değerleme tarihi", "Valuation date") + f" {fmt.date(summary['valuation_date'])}  ·  "
        + t("{} açık, {} kapalı pozisyon", "{} open, {} closed positions").format(
            summary["open_position_count"], summary["closed_position_count"]),
    )
    strip([
        (t("Portföy değeri", "Portfolio value"), fmt.usd(summary["portfolio_value_usd"]),
         t("Son gün", "Last day") + f" {pct(summary['daily_return'], signed=True)}", ""),
        (t("Kümülatif TWR", "Cumulative TWR"), pct(summary["cumulative_twr"], signed=True),
         t("Para giriş çıkışından arındırılmış getiri", "Return without the effect of deposits"),
         tone(summary["cumulative_twr"])),
        (t("Toplam kâr/zarar", "Total P&L"), fmt.usd(summary["total_pnl_usd"], signed=True),
         t("Gerçekleşen", "Realized") + f" {fmt.usd(summary['realized_pnl_usd'], signed=True)}  ·  "
         + t("Açık", "Unrealized") + f" {fmt.usd(summary['unrealized_pnl_usd'], signed=True)}",
         tone(summary["total_pnl_usd"])),
        (t("Nakit", "Cash"), fmt.usd(summary["cash_balance_usd"]),
         f"{pct(summary['cash_weight'])}  ·  " + t("Menkul kıymet", "Securities")
         + f" {fmt.usd(summary['securities_value_usd'])}", ""),
    ])

    left, right = st.columns([5, 3], gap="large")
    with left:
        section(t("Portföy performansı", "Portfolio performance"))
        first, second = st.columns([1, 1])
        labels = {"value": t("Değer", "Value"), "twr": "TWR"}
        measure = first.segmented_control(
            t("Ölçü", "Measure"), list(labels), format_func=labels.get, key=seed("overview_measure", "value"),
            label_visibility="collapsed", required=True,
        )
        periods = {"1M": t("1A", "1M"), "3M": t("3A", "3M"), "6M": t("6A", "6M"), "YTD": "YTD",
                   "1Y": t("1Y", "1Y"), "ALL": t("Tümü", "All")}
        period = second.segmented_control(
            t("Dönem", "Period"), list(periods), format_func=periods.get, key=seed("overview_period", "ALL"),
            label_visibility="collapsed", required=True,
        )
        history = data.portfolio_history(start=period_start(summary["valuation_date"], period))
        if measure == "value":
            charts.line(history["date"], history["closing_value_usd"], "overview_value", labels["value"])
            st.caption(t(
                "Değer, para yatırma ve çekmeleri de içerir. Getiri için TWR'ye bakın.",
                "Value includes deposits and withdrawals. For return, look at TWR.",
            ))
        else:
            charts.line(history["date"], history["cumulative_twr"], "overview_twr", "TWR", kind="pct")
            st.caption(t(
                "TWR portföyün ilk gününden beri kümülatiftir; dönem seçmek yalnızca görünen aralığı değiştirir.",
                "TWR is cumulative from the first portfolio day; the period only changes the visible range.",
            ))
    with right:
        section(t("Dağılım", "Allocation"))
        groups = {
            "ticker_allocation": t("Hisse", "Ticker"), "sector_allocation": t("Sektör", "Sector"),
            "asset_type_allocation": t("Varlık türü", "Asset type"),
        }
        group = st.segmented_control(
            t("Gruplama", "Group by"), list(groups), format_func=groups.get, key=seed("overview_group", "ticker_allocation"),
            label_visibility="collapsed", required=True,
        )
        allocation = dashboard[group]
        charts.ranked_bars(
            allocation["category"], allocation["weight"], [fmt.usd(v) for v in allocation["market_value_usd"]],
            "overview_allocation",
        )

    section(t("Pozisyonlar", "Holdings"))
    statuses = {"OPEN": t("Açık", "Open"), "CLOSED": t("Kapalı", "Closed"), "ALL": t("Tümü", "All")}
    status = st.segmented_control(
        t("Durum", "Status"), list(statuses), format_func=statuses.get, key=seed("overview_status", "OPEN"),
        label_visibility="collapsed", required=True,
    )
    tables.show(
        data.holdings(status=status),
        [
            ("ticker", t("Hisse", "Ticker"), "text"), ("company_name", t("Ad", "Name"), "text"),
            ("sector", t("Sektör", "Sector"), "text"), ("shares", t("Adet", "Shares"), "shares"),
            ("average_cost_usd", t("Ort. maliyet", "Avg. cost"), "price"), ("price_usd", t("Fiyat", "Price"), "price"),
            ("market_value_usd", t("Değer", "Value"), "usd"), ("weight", t("Ağırlık", "Weight"), "pct"),
            ("unrealized_pnl_usd", t("Açık K/Z", "Unrealized"), "usd_signed"),
            ("realized_pnl_usd", t("Gerçekleşen K/Z", "Realized"), "usd_signed"),
            ("total_pnl_usd", t("Toplam K/Z", "Total P&L"), "usd_signed"),
        ],
    )
    section(t("Son hareketler", "Recent activity"), t("Son 20 kayıt", "Last 20 records"))
    tables.show(dashboard["recent_activity"], activity_columns())
