"""System health."""

import platform
from importlib.metadata import version

import streamlit as st

import dashboard_service as service
from frontend.bootstrap import is_demo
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
    section(t("Çalıştırma", "Running the project"))
    st.code(
        "python -m pip install -r requirements.txt\npython -m pytest -v\n"
        "streamlit run frontend/app.py\nstreamlit run frontend/app.py -- --demo",
        language="bash",
    )
    packages = "  ·  ".join(f"{name} {version(name)}" for name in ("streamlit", "pandas", "plotly", "yfinance"))
    st.caption(f"Python {platform.python_version()}  ·  {packages}" + ("  ·  demo" if is_demo() else ""))
