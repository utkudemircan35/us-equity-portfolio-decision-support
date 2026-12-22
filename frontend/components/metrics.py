"""Page header, metric strip and small status text."""

from html import escape

import streamlit as st

from frontend import formatting as fmt
from frontend.state import language, t


def pct(value, signed: bool = False) -> str:
    return fmt.percent(value, signed=signed, turkish=language() == "tr")


def tone(value) -> str:
    if fmt.is_missing(value) or round(float(value), 6) == 0:
        return ""
    return "pos" if float(value) > 0 else "neg"


def header(title: str, detail: str = "") -> None:
    extra = f'<span class="page-detail">{escape(detail)}</span>' if detail else ""
    st.markdown(f'<div class="page-head"><h1>{escape(title)}</h1>{extra}</div>', unsafe_allow_html=True)


def section(title: str, detail: str = "") -> None:
    extra = f"<p>{escape(detail)}</p>" if detail else ""
    st.markdown(f'<div class="section"><h2>{escape(title)}</h2>{extra}</div>', unsafe_allow_html=True)


def strip(items: list[tuple[str, str, str, str]]) -> None:
    """Render (label, value, detail, tone) cells in one divided row."""

    cells = "".join(
        f'<div class="cell"><div class="label">{escape(label)}</div>'
        f'<div class="value {css}">{escape(value)}</div>'
        f'<div class="detail">{escape(detail)}</div></div>'
        for label, value, detail, css in items
    )
    st.markdown(f'<div class="strip">{cells}</div>', unsafe_allow_html=True)


def risk_free_line(summary: dict) -> None:
    source = summary["risk_free_rate_source"]
    if source == "User override":
        source = t("elle girildi", "entered manually")
    observed = summary["risk_free_rate_observation_date"]
    parts = [
        t("Risksiz oran (yıllık)", "Risk-free rate (annual)") + f": {pct(summary['risk_free_rate'])}",
        t("Kaynak", "Source") + f": {source}",
        t("Gözlem tarihi", "Observation date") + f": {fmt.date(observed)}",
    ]
    st.caption("  ·  ".join(parts))


def disclaimer() -> None:
    st.markdown(
        '<div class="notice">'
        + escape(
            t(
                "Yatırım tavsiyesi değildir. Tutarlar geçmiş veriye dayalı varsayımsal bir hesaptır; "
                "geçmiş getiri geleceği garanti etmez ve bu uygulama emir göndermez.",
                "This is not investment advice. The amounts are a hypothetical calculation from past data; "
                "past returns do not guarantee future ones, and this app does not send orders.",
            )
        )
        + "</div>",
        unsafe_allow_html=True,
    )
