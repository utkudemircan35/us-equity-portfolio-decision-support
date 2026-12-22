"""Risk analysis."""

import pandas as pd
import streamlit as st

import dashboard_service as service
from frontend import data, formatting as fmt
from frontend.adapters import drawdown_series, valid_date_range
from frontend.components import charts, tables
from frontend.components.controls import risk_free_input
from frontend.components.errors import analysis_error
from frontend.components.metrics import header, pct, risk_free_line, section, strip, tone
from frontend.components.style import NEGATIVE
from frontend.state import load_result, seed, store_result, t


def render() -> None:
    history = data.portfolio_history()
    first, last = history["date"].min().date(), history["date"].max().date()
    stored = load_result("risk")
    saved = stored["parameters"] if stored else {"start_date": str(first), "end_date": str(last), "risk_free_rate": None}
    header("Risk", t("Geçmiş günlük getirilerden hesaplanır", "Calculated from past daily returns"))

    left, middle, right = st.columns([1, 1, 2])
    for key in ("risk_from", "risk_to"):
        if key in st.session_state and not first <= st.session_state[key] <= last:
            del st.session_state[key]
    start = left.date_input(
        t("Başlangıç", "From"), min_value=first, max_value=last,
        key=seed("risk_from", pd.Timestamp(saved["start_date"]).date()))
    end = middle.date_input(
        t("Bitiş", "To"), min_value=first, max_value=last, key=seed("risk_to", pd.Timestamp(saved["end_date"]).date()))
    with right:
        rate = risk_free_input("risk", saved["risk_free_rate"])
    parameters = {"start_date": str(start), "end_date": str(end), "risk_free_rate": rate}

    if st.button(t("Risk analizini çalıştır", "Run risk analysis"), type="primary"):
        if not valid_date_range(start, end):
            st.warning(t("Başlangıç tarihi bitişten sonra olamaz.", "The start date cannot be after the end date."))
            return
        try:
            with st.spinner(t("Hesaplanıyor", "Calculating")):
                store_result("risk", parameters, service.get_risk_dashboard_data(**parameters))
        except Exception as error:
            analysis_error(error)
            return
        stored = load_result("risk")

    if stored is None:
        st.info(t("Dönemi seçip analizi çalıştırın.", "Choose a period and run the analysis."))
        return
    if stored["parameters"] != parameters:
        st.caption(t(
            "Ayarlar değişti. Aşağıdaki sonuç önceki ayarlara ait; güncellemek için yeniden çalıştırın.",
            "The settings changed. The result below uses the previous ones; run again to update it.",
        ))

    result = stored["data"]
    summary = result["summary"]
    section(
        t("Portföy riski", "Portfolio risk"),
        f"{summary['analysis_start_date']} – {summary['analysis_end_date']}  ·  "
        + t("{} günlük gözlem", "{} daily observations").format(summary["portfolio_observations"]),
    )
    strip([
        (t("Yıllık volatilite", "Annualized volatility"), pct(summary["annualized_portfolio_volatility"]),
         t("Getirinin dalgalanması", "How much returns vary"), ""),
        (t("Maksimum düşüş", "Maximum drawdown"), pct(summary["portfolio_maximum_drawdown"], signed=True),
         t("Zirveden en derin kayıp", "Deepest loss from a peak"), tone(summary["portfolio_maximum_drawdown"])),
        (t("Sharpe oranı", "Sharpe ratio"), fmt.ratio(summary["portfolio_sharpe_ratio"]),
         t("Birim riske düşen fazla getiri", "Excess return per unit of risk"), ""),
        (t("Sortino oranı", "Sortino ratio"), fmt.ratio(summary["portfolio_sortino_ratio"]),
         t("Yalnızca aşağı yönlü riske göre", "Counts downside risk only"), ""),
    ])
    strip([
        (t("Dönem TWR", "Period TWR"), pct(summary["cumulative_portfolio_twr"], signed=True),
         t("Seçilen dönemde", "In the selected period"), tone(summary["cumulative_portfolio_twr"])),
        (t("Yıllık getiri", "Annualized return"), pct(summary["annualized_portfolio_return"], signed=True),
         t("Günlük aritmetik ortalama × 252", "Arithmetic daily mean × 252"), tone(summary["annualized_portfolio_return"])),
        (t("Günlük VaR, %95", "Daily VaR, 95%"), pct(summary["portfolio_historical_var_95_daily"]),
         t("Günlerin %95'inde kayıp bunu aşmadı", "Loss stayed below this on 95% of days"), ""),
        (t("Günlük CVaR, %95", "Daily CVaR, 95%"), pct(summary["portfolio_historical_cvar_95_daily"]),
         t("En kötü %5 günün ortalama kaybı", "Average loss on the worst 5% of days"), ""),
    ])
    risk_free_line(summary)
    st.caption(t(
        "VaR ve CVaR geçmiş günlerden çıkan tahminlerdir; gelecekteki kaybın üst sınırı değildir.",
        "VaR and CVaR are estimates from past days; they do not cap future losses.",
    ))

    section(t("Zirveden düşüş", "Drawdown"))
    drawdown = drawdown_series(
        data.portfolio_history(summary["analysis_start_date"], summary["analysis_end_date"]))
    charts.line(drawdown.index, drawdown.values, "risk_drawdown", t("Düşüş", "Drawdown"), kind="pct", height=240,
                fill=True, color=NEGATIVE)

    left, right = st.columns(2, gap="large")
    with left:
        section(
            t("Risk katkısı", "Risk contribution"),
            t("Risk payı ağırlığından büyük olan hisse, portföyü ağırlığından fazla dalgalandırır. Nakit hariçtir.",
              "A security whose risk share exceeds its weight moves the portfolio more than its size suggests. Cash is excluded."),
        )
        contribution = result["risk_contribution"]
        if contribution.empty:
            st.caption(t("Risk katkısı için en az 30 ortak gözlem gerekir.",
                         "Risk contribution needs at least 30 common observations."))
        else:
            charts.paired_bars(contribution["ticker"], contribution["weight"], contribution["risk_contribution_percent"],
                               (t("Ağırlık", "Weight"), t("Risk payı", "Share of risk")), "risk_contribution")
    with right:
        section(
            t("Korelasyon", "Correlation"),
            t("1'e yakın çiftler birlikte hareket eder ve az çeşitlendirme sağlar.",
              "Pairs near 1 move together and diversify little."),
        )
        if result["correlation_matrix"].empty:
            st.caption(t("Korelasyon için yeterli gözlem yok.", "Not enough observations for correlation."))
        else:
            charts.heatmap(result["correlation_matrix"], "risk_correlation")

    section(t("Hisse bazında risk", "Risk by security"),
            t("Seçilen dönemdeki tüm fiyat geçmişi kullanılır; alış tarihinizden öncesi de dahil olabilir.",
              "Uses all prices in the selected period, which may start before you bought the security."))
    tables.show(result["security_metrics"], [
        ("ticker", t("Hisse", "Ticker"), "text"), ("observations", t("Gözlem", "Observations"), "int"),
        ("annualized_return", t("Yıllık getiri", "Annual return"), "pct_signed"),
        ("annualized_volatility", t("Volatilite", "Volatility"), "pct"), ("sharpe_ratio", "Sharpe", "ratio"),
        ("sortino_ratio", "Sortino", "ratio"), ("maximum_drawdown", t("Maks. düşüş", "Max. drawdown"), "pct_signed"),
        ("historical_var_95_daily", t("Günlük VaR", "Daily VaR"), "pct"),
        ("historical_cvar_95_daily", t("Günlük CVaR", "Daily CVaR"), "pct"),
    ])
    with st.expander(t("Yıllık kovaryans matrisi", "Annualized covariance matrix")):
        st.dataframe(result["covariance_matrix"].style.format("{:.4f}", na_rep=fmt.MISSING), width="stretch")
