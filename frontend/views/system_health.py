"""System health."""

import platform
from importlib.metadata import version

import streamlit as st

import dashboard_service as service
import transaction_service
from frontend import price_check, splits
from frontend.bootstrap import is_demo
from frontend.components import tables
from frontend.components.metrics import header, section, strip
from frontend.state import t


def render() -> None:
    health = service.get_portfolio_health()
    summary = health["summary"]
    header("System Health", t("Son kontrol", "Last check") + f" {summary['checked_at'][:19].replace('T', ' ')} UTC")
    good = health["is_valid"]
    strip([
        (t("Durum", "Status"), summary["status"], t("Tüm kontroller", "All checks"), "pos" if good else "neg"),
        (t("Geçen", "Passed"), str(summary["passed_checks"]), f"/ {summary['total_checks']}", ""),
        (t("Uyarı", "Warnings"), str(summary["warning_checks"]), "", ""),
        (t("Başarısız", "Failed"), str(summary["failed_checks"]), "", "" if good else "neg"),
    ])
    if st.button(t("Yeniden kontrol et", "Check again"), icon=":material/refresh:"):
        st.cache_data.clear()
        st.rerun()
    section(t("Doğrulama kontrolleri", "Validation checks"))
    icons = {"PASS": "✓ PASS", "WARN": "! WARN", "WARNING": "! WARN", "FAIL": "✕ FAIL"}
    checks = health["checks"][["status", "check_name", "message"]].copy()
    checks["status"] = checks["status"].map(lambda s: icons.get(s, s))
    checks.columns = [t("Durum", "Status"), t("Kontrol", "Check"), t("Mesaj", "Message")]
    st.dataframe(checks, hide_index=True, width="stretch", height=36 + 35 * len(checks))
    section(
        t("Hisse bölünmeleri", "Stock splits"),
        t("Yukarıdaki kontroller eksik bir bölünmeyi yakalamaz. Bu denetim, kayıtlı çarpanları Yahoo Finance ile karşılaştırır.",
          "The checks above do not catch a missing split. This compares the stored factors with Yahoo Finance."),
    )
    if st.button(t("Bölünmeleri denetle", "Check splits")):
        trades = transaction_service.list_trades()
        with st.spinner(t("Denetleniyor", "Checking")):
            history, failed = splits.download(sorted(trades["ticker"].unique()))
        wrong = splits.mismatched_tickers(trades, history)
        if wrong:
            st.error(t("Bölünme çarpanı yanlış: {}. Excel dosyasını yeniden yükleyin.",
                       "Wrong split factor: {}. Import the Excel file again.").format(", ".join(wrong)))
        if failed:
            st.warning(t("Denetlenemedi: {}.", "Could not be checked: {}.").format(", ".join(failed)))
        if not wrong and not failed:
            st.success(t("{} hissenin bölünme çarpanı doğru.", "Split factors are correct for {} securities.").format(
                len(history)))
    section(
        t("İşlem fiyatları", "Trade prices"),
        t("İşlem fiyatı o günün kapanışından %20'den fazla sapıyorsa fiyat, tarih veya hisse bölünmesi hatalı olabilir.",
          "If a trade price is more than 20% away from that day's close, the price, date or a split may be wrong."),
    )
    suspicious, total = price_check.check_portfolio()
    if suspicious.empty:
        st.caption(t("{} işlemde sapma yok.", "No difference found in {} trades.").format(total))
    else:
        st.warning(t("{} işlemin {} tanesi kontrol edilmeli.", "{1} of {0} trades need checking.").format(
            total, len(suspicious)))
        tables.show(suspicious, [
            ("trade_id", "ID", "int"), ("date", t("Tarih", "Date"), "date"), ("ticker", t("Hisse", "Ticker"), "text"),
            ("side", t("Yön", "Side"), "text"), ("price_usd", t("İşlem fiyatı", "Trade price"), "price"),
            ("close_usd", t("Kapanış", "Close"), "price"), ("difference", t("Fark", "Difference"), "pct_signed"),
        ])
        st.caption(t("Fiyatlar hisse bölünmesine göre düzeltilmiştir.", "Prices are adjusted for splits."))
    section(t("Çalıştırma", "Running the project"))
    st.code(
        "python -m pip install -r requirements.txt\npython -m pytest -v\n"
        "streamlit run frontend/app.py\nstreamlit run frontend/app.py -- --demo",
        language="bash",
    )
    packages = "  ·  ".join(f"{name} {version(name)}" for name in ("streamlit", "pandas", "plotly", "yfinance"))
    st.caption(f"Python {platform.python_version()}  ·  {packages}" + ("  ·  demo" if is_demo() else ""))
