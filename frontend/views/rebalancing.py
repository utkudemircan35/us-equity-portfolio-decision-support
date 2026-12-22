"""Rebalancing plan."""

import streamlit as st

import dashboard_service as service
from frontend import data, formatting as fmt
from frontend.components import charts, tables
from frontend.components.controls import optimization_controls, show_parameter_errors
from frontend.components.errors import analysis_error
from frontend.components.metrics import disclaimer, header, pct, risk_free_line, section, strip
from frontend.state import load_result, seed, store_result, t

STRATEGIES = ["maximum_sharpe", "minimum_variance", "equal_weight", "frontier"]


def render() -> None:
    header("Rebalancing", t("Mevcut dağılımdan hedefe geçiş planı", "Plan for moving from current to target weights"))
    disclaimer()
    if len(data.holdings(include_cash=False)) < 2:
        st.info(t("Bu sayfa için en az iki açık pozisyon gerekir.", "This page needs at least two open positions."))
        return

    left, middle, right = st.columns([2, 1, 1])
    strategy = left.selectbox(
        t("Strateji", "Strategy"), STRATEGIES, format_func=tables.strategy_label, key=seed("rebalancing_strategy", STRATEGIES[0]))
    commission = middle.number_input(
        t("İşlem başına komisyon ($)", "Commission per trade ($)"), min_value=0.0, step=0.5,
        key=seed("rebalancing_commission", 0.0))
    minimum = right.number_input(
        t("En küçük işlem ($)", "Smallest trade ($)"), min_value=0.0, step=5.0, key=seed("rebalancing_minimum", 5.0),
        help=t("Farkı bundan küçük olan hisse için işlem önerilmez.", "No trade is suggested for smaller differences."))
    fractional = st.toggle(
        t("Kesirli hisse kullan", "Allow fractional shares"), key=seed("rebalancing_fractional", True))
    with st.expander(t("Optimizasyon ayarları", "Optimization settings"), expanded=False):
        parameters = optimization_controls("rebalancing")
    invalid = show_parameter_errors(parameters)

    point = None
    if strategy == "frontier":
        source = load_result("optimization")
        if source is None or source["parameters"] != parameters or source["data"]["efficient_frontier"].empty:
            st.warning(t(
                "Frontier noktası seçmek için önce Optimization sayfasını aynı ayarlarla çalıştırın.",
                "To choose a frontier point, first run the Optimization page with the same settings.",
            ))
            invalid = True
        else:
            frontier = source["data"]["efficient_frontier"].set_index("frontier_point")
            available = [int(p) for p in frontier.index]
            if st.session_state.get("frontier_selected") not in available:
                st.session_state["frontier_selected"] = available[len(available) // 2]
            point = st.select_slider(t("Frontier noktası", "Frontier point"), available, key="frontier_selected")
            chosen = frontier.loc[point]
            st.caption(
                t("Beklenen getiri", "Expected return") + f" {pct(chosen['expected_annual_return'])}  ·  "
                + t("Volatilite", "Volatility") + f" {pct(chosen['annualized_volatility'])}  ·  "
                + f"Sharpe {fmt.ratio(chosen['sharpe_ratio'])}"
            )

    request = {
        **parameters, "strategy": strategy, "frontier_point": point, "commission_per_trade": commission,
        "minimum_trade_amount": minimum, "fractional_shares": fractional,
    }
    if st.button(t("Planı hesapla", "Calculate plan"), type="primary", disabled=invalid):
        try:
            with st.spinner(t("Hesaplanıyor", "Calculating")):
                store_result("rebalancing", request, service.get_rebalancing_dashboard_data(**request))
        except Exception as error:
            analysis_error(error)
            return

    stored = load_result("rebalancing")
    if stored is None:
        return
    if stored["parameters"] != request:
        st.caption(t(
            "Ayarlar değişti. Aşağıdaki plan önceki ayarlara ait; güncellemek için yeniden hesaplayın.",
            "The settings changed. The plan below uses the previous ones; calculate again to update it.",
        ))

    summary, plan = stored["data"]["summary"], stored["data"]["recommendations"]
    title = tables.strategy_label(summary["strategy"])
    if summary["frontier_point"] is not None:
        title += f" {summary['frontier_point']}"
    section(t("Plan özeti", "Plan summary"), title)
    count = t("{} hisse", "{} securities")
    strip([
        (t("Toplam alış", "Total buys"), fmt.usd(summary["gross_buy_value_usd"]), count.format(summary["buy_count"]), ""),
        (t("Toplam satış", "Total sells"), fmt.usd(summary["gross_sell_value_usd"]), count.format(summary["sell_count"]), ""),
        (t("İşlem sonrası nakit", "Cash after trades"), fmt.usd(summary["projected_cash_usd"]),
         t("Hedef", "Target") + f" {fmt.usd(summary['target_cash_usd'])}", ""),
        (t("Devir oranı", "Turnover"), pct(summary["target_turnover"]),
         t("Tahmini komisyon", "Estimated commission") + f" {fmt.usd(summary['estimated_commission_usd'])}", ""),
    ])
    if not summary["is_cash_feasible"]:
        st.error(t("Bu plan nakit bakiyesini eksiye düşürür. Nakit payını artırın veya komisyonu kontrol edin.",
                   "This plan makes the cash balance negative. Raise the cash reserve or check the commission."))

    section(t("Al/sat önerileri", "Trade suggestions"))
    order = {"BUY": 0, "SELL": 1, "HOLD": 2, "CASH_RESERVE": 3}
    tables.show(plan.sort_values("action", key=lambda s: s.map(order), kind="stable"), [
        ("action", t("Öneri", "Action"), "action"), ("ticker", t("Hisse", "Ticker"), "text"),
        ("company_name", t("Ad", "Name"), "text"), ("current_weight", t("Mevcut", "Current"), "pct"),
        ("target_weight", t("Hedef", "Target"), "pct"), ("post_trade_weight", t("İşlem sonrası", "After trade"), "pct"),
        ("recommended_share_change", t("Adet değişimi", "Share change"), "shares_signed"),
        ("price_usd", t("Fiyat", "Price"), "price"), ("gross_trade_value_usd", t("İşlem tutarı", "Trade value"), "usd"),
        ("estimated_commission_usd", t("Komisyon", "Commission"), "usd"),
        ("cash_impact_usd", t("Nakit etkisi", "Cash impact"), "usd_signed"),
        ("optimization_status", t("Durum", "Status"), "status"),
    ])
    section(t("Mevcut ve hedef ağırlık", "Current and target weight"))
    ranked = plan.sort_values("target_weight", ascending=False)
    charts.paired_bars(ranked["ticker"], ranked["current_weight"], ranked["target_weight"],
                       (t("Mevcut", "Current"), t("Hedef", "Target")), "rebalancing_weights")
    risk_free_line(stored["data"]["optimization"]["summary"])
    st.caption(t("Vergi, spread ve fiyat kayması hesaba katılmaz.", "Taxes, spread and slippage are not included."))
