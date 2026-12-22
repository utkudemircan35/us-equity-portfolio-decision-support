"""Portfolio optimization."""

import pandas as pd
import streamlit as st

import dashboard_service as service
from frontend import data
from frontend.components import charts, tables
from frontend.components.controls import optimization_controls, show_parameter_errors
from frontend.components.errors import analysis_error
from frontend.components.metrics import header, pct, risk_free_line, section
from frontend.state import load_result, store_result, t


def render() -> None:
    header("Optimization", t("Modern Portföy Teorisi ile hedef ağırlıklar", "Target weights from Modern Portfolio Theory"))
    if len(data.holdings(include_cash=False)) < 2:
        st.info(t("Optimizasyon için en az iki açık pozisyon gerekir.", "Optimization needs at least two open positions."))
        return

    parameters = optimization_controls("optimization")
    invalid = show_parameter_errors(parameters)
    if st.button(t("Çalıştır", "Run"), type="primary", disabled=invalid):
        try:
            with st.spinner(t("Hesaplanıyor", "Calculating")):
                store_result("optimization", parameters, service.get_optimization_dashboard_data(**parameters))
        except Exception as error:
            analysis_error(error)
            return

    stored = load_result("optimization")
    if stored is None:
        st.info(t("Hisseleri ve kısıtları seçip çalıştırın.", "Choose securities and limits, then run."))
        return
    if stored["parameters"] != parameters:
        st.caption(t(
            "Ayarlar değişti. Aşağıdaki sonuç önceki ayarlara ait; güncellemek için yeniden çalıştırın.",
            "The settings changed. The result below uses the previous ones; run again to update it.",
        ))

    result = stored["data"]
    summary = result["summary"]
    section(
        t("Strateji karşılaştırması", "Strategy comparison"),
        t(
            "Değerler yalnızca optimize edilen bölüme aittir (portföyün {}). Nakit ve sabit kalan hisseler dahil "
            "olmadığı için Risk sayfasındaki portföy değerleriyle birebir karşılaştırılamaz.",
            "The figures cover only the optimized part ({} of the portfolio). Cash and fixed securities are left "
            "out, so they cannot be compared directly with the portfolio figures on the Risk page.",
        ).format(pct(summary["eligible_capital_weight"])),
    )
    tables.show(result["strategy_metrics"], [
        ("strategy", t("Strateji", "Strategy"), "strategy"),
        ("expected_annual_return", t("Beklenen yıllık getiri", "Expected annual return"), "pct_signed"),
        ("annualized_volatility", t("Yıllık volatilite", "Annualized volatility"), "pct"),
        ("sharpe_ratio", t("Sharpe oranı", "Sharpe ratio"), "ratio"),
    ])
    st.caption(
        t("Dönem", "Period") + f": {summary['analysis_start_date']} – {summary['analysis_end_date']}  ·  "
        + t("{} ortak gözlem", "{} common observations").format(summary["common_observations"])
    )
    risk_free_line(summary)
    if summary["limited_history_tickers"]:
        st.caption(t("Geçmişi yetersiz olduğu için sabit bırakılan", "Kept fixed because of short price history")
                   + ": " + ", ".join(summary["limited_history_tickers"]))

    points = result["efficient_frontier"]
    section(
        "Efficient frontier",
        t("Eğrideki her nokta, o getiri düzeyi için bulunan en düşük riskli dağılımdır.",
          "Each point on the curve is the lowest-risk allocation found for that level of return."),
    )
    if points.empty:
        st.caption(t("Bu kısıtlarla frontier noktası bulunamadı.", "No frontier point was found with these limits."))
    else:
        available = points["frontier_point"].astype(int).tolist()
        if st.session_state.get("frontier_selected") not in available:
            st.session_state["frontier_selected"] = available[len(available) // 2]
        chart, detail = st.columns([5, 3], gap="large")
        with detail:
            selected = st.select_slider(t("Frontier noktası", "Frontier point"), available, key="frontier_selected")
            weights = result["efficient_frontier_weights"]
            row = weights[weights["frontier_point"] == selected].iloc[0].drop("frontier_point").astype(float)
            row = row[row > 0.00005].sort_values(ascending=False)
            charts.ranked_bars(row.index, row.values, [pct(v) for v in row.values], "frontier_weights")
            st.caption(t("Seçili noktanın toplam portföydeki ağırlıkları", "Total-portfolio weights at the selected point"))
        with chart:
            charts.frontier(points, result["strategy_metrics"], selected, "frontier")

    section(t("Hedef dağılım", "Target allocation"), t("Toplam portföy içindeki ağırlıklar", "Weights in the total portfolio"))
    allocation: pd.DataFrame = result["allocation"]
    tables.show(allocation.sort_values("current_weight", ascending=False), [
        ("ticker", t("Hisse", "Ticker"), "text"), ("company_name", t("Ad", "Name"), "text"),
        ("optimization_status", t("Durum", "Status"), "status"),
        ("history_observations", t("Gözlem", "Observations"), "int"),
        ("current_weight", t("Mevcut", "Current"), "pct"), ("equal_weight", t("Eşit ağırlık", "Equal weight"), "pct"),
        ("minimum_variance_weight", t("Min. varyans", "Min. variance"), "pct"),
        ("maximum_sharpe_weight", t("Maks. Sharpe", "Max. Sharpe"), "pct"),
    ])
    st.caption(t(
        "Beklenen getiri, seçilen dönemin ortalamasıdır; dönem değişince optimum ağırlıklar da belirgin biçimde değişebilir.",
        "Expected return is the average of the chosen period; a different period can change the optimal weights noticeably.",
    ))
