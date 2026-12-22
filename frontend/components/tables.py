"""Tables that format on screen and keep raw values for sorting and export."""

import pandas as pd
import streamlit as st

from frontend import formatting as fmt
from frontend.components.metrics import pct
from frontend.components.style import NEGATIVE, POSITIVE
from frontend.state import t


def strategy_label(value: str) -> str:
    labels = {
        "CURRENT_SLEEVE": t("Mevcut dağılım", "Current sleeve"),
        "EQUAL_WEIGHT": t("Eşit ağırlık", "Equal weight"),
        "MINIMUM_VARIANCE": t("Minimum varyans", "Minimum variance"),
        "MAXIMUM_SHARPE": t("Maksimum Sharpe", "Maximum Sharpe"),
        "FRONTIER": t("Frontier noktası", "Frontier point"),
    }
    return labels.get(str(value).upper(), str(value))


def status_label(value: str) -> str:
    labels = {
        "OPTIMIZED": t("Optimize edildi", "Optimized"),
        "FIXED": t("Sabit", "Fixed"),
        "FIXED_LIMITED_HISTORY": t("Sabit: geçmiş yetersiz", "Fixed: short history"),
        "FIXED_NOT_SELECTED": t("Sabit: seçilmedi", "Fixed: not selected"),
        "CASH": t("Nakit", "Cash"),
        "OPEN": t("Açık", "Open"),
        "CLOSED": t("Kapalı", "Closed"),
        "BENCHMARK": t("Karşılaştırma", "Benchmark"),
    }
    return labels.get(str(value), str(value))


FORMATTERS = {
    "usd": fmt.usd,
    "usd_signed": lambda v: fmt.usd(v, signed=True),
    "pct": pct,
    "pct_signed": lambda v: pct(v, signed=True),
    "price": fmt.price,
    "shares": fmt.shares,
    "shares_signed": lambda v: fmt.shares(v, signed=True),
    "ratio": fmt.ratio,
    "int": fmt.integer,
    "date": fmt.date,
    "text": fmt.text,
    "action": fmt.text,
    "strategy": strategy_label,
    "status": lambda v: fmt.MISSING if fmt.is_missing(v) else status_label(v),
}


def _sign_color(value) -> str:
    if fmt.is_missing(value) or round(float(value), 2 if abs(float(value)) >= 1 else 6) == 0:
        return ""
    return f"color: {POSITIVE if float(value) > 0 else NEGATIVE}"


def show(frame: pd.DataFrame, columns: list[tuple[str, str, str]], empty: str = "", **options):
    """Show (column, label, kind) in the given order; kinds are FORMATTERS keys."""

    columns = [column for column in columns if column[0] in frame.columns]

    if frame.empty or not columns:
        st.caption(empty or t("Gösterilecek kayıt yok.", "Nothing to show."))
        return None

    names = {key: label for key, label, _ in columns}
    view = frame[list(names)].rename(columns=names).reset_index(drop=True)
    kinds = {label: kind for _, label, kind in columns}
    styled = view.style.format({label: FORMATTERS[kind] for label, kind in kinds.items()})
    signed = [label for label, kind in kinds.items() if kind in ("usd_signed", "pct_signed")]
    if signed:
        styled = styled.map(_sign_color, subset=signed)
    left = {"text", "action", "date", "strategy", "status"}
    config = {
        label: st.column_config.Column(alignment="left" if kind in left else "right", width=130 if kind in ("action", "status") else None)
        for label, kind in kinds.items()
    }
    height = options.pop("height", min(36 + 35 * len(view), 460))
    return st.dataframe(styled, hide_index=True, width="stretch", height=height, column_config=config,
                        placeholder=fmt.MISSING, **options)
