"""Entry point: streamlit run frontend/app.py"""

from pathlib import Path
import sys

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from frontend import bootstrap  # noqa: E402  (must run before backend imports)

import streamlit as st  # noqa: E402


def activate_demo() -> None:
    from frontend import demo

    demo.activate()
    if bootstrap.database_state()[0] != "ready":
        with st.spinner("Demo verisi hazırlanıyor / Preparing demo data"):
            demo.build()


def health_banner() -> None:
    """Do not let results look healthy when validation fails."""

    import dashboard_service
    from frontend.components.errors import show_error
    from frontend.state import t

    health = dashboard_service.get_portfolio_health()
    if not health["is_valid"]:
        failed = health["checks"].query("status == 'FAIL'")
        show_error(
            t("Portföy doğrulaması başarısız. Bu ekrandaki sonuçlara güvenmeyin; System Health sayfasına bakın.",
              "Portfolio validation failed. Do not rely on the results here; see System Health."),
            "\n".join(failed["check_name"] + ": " + failed["message"]),
        )


def main() -> None:
    st.set_page_config(page_title="US Equity Portfolio", page_icon=":material/monitoring:", layout="wide")

    from frontend.components import style

    style.inject()
    if bootstrap.is_demo():
        activate_demo()

    from frontend.components.errors import show_error
    from frontend.state import show_flash, t
    from frontend.views import (
        import_data, optimization, overview, rebalancing, risk, security_analysis, system_health, transactions,
    )

    state, detail = bootstrap.database_state()
    with st.sidebar:
        navigation = st.container()
        st.divider()
        st.segmented_control("Dil / Language", ["TR", "EN"], default="TR", key="language",
                             label_visibility="collapsed", required=True)

    if state != "ready":
        current = st.navigation(
            [st.Page(lambda: import_data.render(onboarding=True), title=t("Veri yükleme", "Import"), url_path="import",
                     icon=":material/upload_file:", default=True)], position="hidden")
        if state == "invalid":
            show_error(t("Mevcut veritabanı okunamadı. Excel dosyasını yeniden yükleyin.",
                         "The existing database could not be read. Import the Excel file again."), detail)
        current.run()
        return

    main_pages = [
        st.Page(overview.render, title="Overview", icon=":material/space_dashboard:", url_path="overview", default=True),
        st.Page(risk.render, title="Risk", icon=":material/show_chart:", url_path="risk"),
        st.Page(optimization.render, title="Optimization", icon=":material/tune:", url_path="optimization"),
        st.Page(rebalancing.render, title="Rebalancing", icon=":material/balance:", url_path="rebalancing"),
    ]
    other_pages = [
        st.Page(security_analysis.render, title="Security", icon=":material/candlestick_chart:", url_path="security"),
        st.Page(transactions.render, title="Transactions", icon=":material/receipt_long:", url_path="transactions"),
        st.Page(import_data.render, title="Import", icon=":material/upload_file:", url_path="import"),
        st.Page(system_health.render, title="Health", icon=":material/check_circle:", url_path="health"),
    ]
    current = st.navigation(main_pages + other_pages, position="hidden")
    with navigation:
        for page in main_pages:
            st.page_link(page)
        st.divider()
        for page in other_pages:
            st.page_link(page)

    if st.session_state.pop("go_to_overview", False):
        st.switch_page(main_pages[0])

    if bootstrap.is_demo():
        st.markdown('<div class="demo">' + t(
            "DEMO VERİSİ: hisseler, fiyatlar ve sonuçlar uydurmadır. Rapora veya sunuma sonuç olarak koymayın.",
            "DEMO DATA: securities, prices and results are invented. Do not use them as results in the report or slides.",
        ) + "</div>", unsafe_allow_html=True)
    if current.title == "Overview":
        show_flash()
    health_banner()
    current.run()


main()
