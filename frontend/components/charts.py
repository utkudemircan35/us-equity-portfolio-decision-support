"""Thin-line Plotly charts on the application background."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from frontend import formatting as fmt
from frontend.components.metrics import pct
from frontend.components.style import (
    ACCENT, BACKGROUND, DIVIDER, MUTED, NEGATIVE, NEUTRAL, POSITIVE, SURFACE, TEXT,
)
from frontend.components.tables import strategy_label
from frontend.state import t

FONT = '"Source Sans", "Source Sans Pro", sans-serif'


def _figure(height: int, legend: bool = False) -> go.Figure:
    figure = go.Figure()
    axis = dict(
        gridcolor=DIVIDER, zeroline=False, linecolor=DIVIDER, tickfont=dict(color=MUTED, size=12),
        automargin=True,
    )
    figure.update_layout(
        height=height, margin=dict(l=8, r=16, t=32 if legend else 12, b=8),
        paper_bgcolor=BACKGROUND, plot_bgcolor=BACKGROUND,
        font=dict(family=FONT, color=TEXT, size=13), showlegend=legend,
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(color=MUTED)),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=DIVIDER, font=dict(color=TEXT, family=FONT)),
        xaxis=axis, yaxis=axis, bargap=0.35, dragmode=False,
    )
    return figure


def render(figure: go.Figure, key: str) -> None:
    st.plotly_chart(figure, key=key, theme=None, width="stretch", config={"displayModeBar": False})


def line(dates, values, key: str, name: str, kind: str = "usd", height: int = 320,
         fill: bool = False, color: str = TEXT, markers: list[dict] | None = None) -> None:
    """Draw one series over time with a crosshair."""

    show = {"usd": fmt.usd, "pct": pct, "price": fmt.price}[kind]
    figure = _figure(height, legend=bool(markers))
    figure.add_scatter(
        x=dates, y=values, mode="lines", name=name, line=dict(color=color, width=1.5),
        fill="tozeroy" if fill else None, fillcolor="rgba(248,113,113,0.12)" if fill else None,
        customdata=[show(v) for v in values], hovertemplate="%{customdata}<extra></extra>",
    )
    for marker in markers or []:
        figure.add_scatter(
            x=marker["x"], y=marker["y"], mode="markers", name=marker["name"],
            marker=dict(symbol=marker["symbol"], size=13, color=marker["color"], line=dict(color=BACKGROUND, width=2)),
            customdata=marker["text"], hovertemplate="%{customdata}<extra></extra>",
        )
    figure.update_layout(hovermode="x unified")
    figure.update_xaxes(showgrid=False, showspikes=True, spikemode="across", spikethickness=1,
                        spikedash="solid", spikecolor=NEUTRAL, hoverformat="%Y-%m-%d")
    figure.update_yaxes(**({"tickformat": ".0%"} if kind == "pct" else {"tickprefix": "$", "tickformat": ",.0f"}))
    render(figure, key)


def daily_bars(dates, values, key: str) -> None:
    figure = _figure(200)
    figure.add_bar(
        x=dates, y=values, marker=dict(color=[POSITIVE if v >= 0 else NEGATIVE for v in values], line_width=0),
        customdata=[pct(v, signed=True) for v in values], hovertemplate="%{x|%Y-%m-%d}<br>%{customdata}<extra></extra>",
    )
    figure.update_layout(bargap=0.1)
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(tickformat=".0%")
    render(figure, key)


def ranked_bars(labels, values, details, key: str) -> None:
    """Largest first, one hue, value written at the end of each bar."""

    labels = [str(label) for label in labels]
    figure = _figure(max(140, 34 * len(labels) + 24))
    figure.add_bar(
        x=list(values), y=labels, orientation="h", marker=dict(color=TEXT), width=0.45,
        text=[pct(v) for v in values], textposition="outside", textfont=dict(color=MUTED), cliponaxis=False,
        customdata=list(details), hovertemplate="%{y}<br>%{customdata}<extra></extra>",
    )
    top = max([float(v) for v in values] + [0.0])
    figure.update_xaxes(visible=False, range=[0, top * 1.28 or 1])
    figure.update_yaxes(autorange="reversed", showgrid=False, type="category")
    render(figure, key)


def paired_bars(labels, first, second, names: tuple[str, str], key: str) -> None:
    """Compare two percentages per ticker (weight and risk, or current and target)."""

    labels = [str(label) for label in labels]
    figure = _figure(max(220, 44 * len(labels) + 60), legend=True)
    for values, name, color in ((first, names[0], NEUTRAL), (second, names[1], ACCENT)):
        figure.add_bar(
            x=list(values), y=labels, orientation="h", name=name, marker=dict(color=color), width=0.32,
            text=[pct(v) for v in values], textposition="outside", textfont=dict(color=MUTED, size=12), cliponaxis=False,
            hovertemplate="%{y} · " + name + ": %{text}<extra></extra>",
        )
    combined = [float(v) for v in [*first, *second]] + [0.0]
    figure.update_layout(barmode="group", bargap=0.28, bargroupgap=0.12, legend_traceorder="normal")
    figure.update_xaxes(visible=False, range=[min(combined) * 1.25, max(combined) * 1.18 or 1])
    figure.update_yaxes(autorange="reversed", showgrid=False, type="category")
    render(figure, key)


def heatmap(matrix: pd.DataFrame, key: str) -> None:
    """Correlation from -1 (red) through neutral gray to +1 (blue)."""

    size = len(matrix)
    labels = [str(c) for c in matrix.columns]
    figure = _figure(max(320, 40 * size + 80))
    figure.add_heatmap(
        z=matrix.to_numpy(float), x=labels, y=labels, zmin=-1, zmax=1, xgap=2, ygap=2,
        colorscale=[[0, "#F87171"], [0.5, "#27272A"], [1, "#2F6FC4"]],
        text=[[fmt.ratio(v) for v in row] for row in matrix.to_numpy(float)],
        texttemplate="%{text}" if size <= 14 else None, textfont=dict(color=TEXT, size=12),
        colorbar=dict(thickness=8, outlinewidth=0, tickfont=dict(color=MUTED), tickvals=[-1, 0, 1]),
        hovertemplate="%{y} – %{x}: %{text}<extra></extra>",
    )
    figure.update_xaxes(showgrid=False, type="category", side="bottom")
    figure.update_yaxes(showgrid=False, type="category", autorange="reversed")
    render(figure, key)


def frontier(points: pd.DataFrame, strategies: pd.DataFrame, selected: int | None, key: str) -> None:
    """Plot risk against expected return, with the four strategies named beside their marks."""

    figure = _figure(440, legend=False)
    tip = [
        t("Nokta", "Point") + f" {int(p.frontier_point)}<br>" + t("Beklenen getiri", "Expected return")
        + f": {pct(p.expected_annual_return)}<br>" + t("Volatilite", "Volatility")
        + f": {pct(p.annualized_volatility)}<br>Sharpe: {fmt.ratio(p.sharpe_ratio)}"
        for p in points.itertuples()
    ]
    figure.add_scatter(
        x=points["annualized_volatility"], y=points["expected_annual_return"], mode="lines+markers",
        line=dict(color=NEUTRAL, width=1.5), marker=dict(size=5, color=NEUTRAL),
        customdata=tip, hovertemplate="%{customdata}<extra></extra>",
    )
    shapes = {
        "CURRENT_SLEEVE": ("circle", TEXT, "bottom right"), "EQUAL_WEIGHT": ("square", TEXT, "bottom right"),
        "MINIMUM_VARIANCE": ("triangle-down", TEXT, "bottom right"), "MAXIMUM_SHARPE": ("star", ACCENT, "top left"),
    }
    for row in strategies.itertuples():
        symbol, color, position = shapes.get(row.strategy, ("circle", TEXT, "top right"))
        label = strategy_label(row.strategy)
        figure.add_scatter(
            x=[row.annualized_volatility], y=[row.expected_annual_return], mode="markers+text",
            marker=dict(symbol=symbol, size=13, color=color, line=dict(color=BACKGROUND, width=2)),
            text=[label], textposition=position, textfont=dict(color=TEXT, size=12), cliponaxis=False,
            hovertemplate=(
                f"{label}<br>" + t("Beklenen getiri", "Expected return") + f": {pct(row.expected_annual_return)}<br>"
                + t("Volatilite", "Volatility") + f": {pct(row.annualized_volatility)}<br>"
                + f"Sharpe: {fmt.ratio(row.sharpe_ratio)}<extra></extra>"
            ),
        )
    chosen = points[points["frontier_point"] == selected]
    if not chosen.empty:
        figure.add_scatter(
            x=chosen["annualized_volatility"], y=chosen["expected_annual_return"], mode="markers",
            marker=dict(symbol="circle-open", size=18, color=ACCENT, line=dict(width=2)), hoverinfo="skip",
        )
    figure.update_layout(hovermode="closest")
    title_font = dict(color=MUTED, size=12)
    figure.update_xaxes(title=dict(text=t("Yıllık volatilite (risk)", "Annualized volatility (risk)"), font=title_font), tickformat=".1%")
    figure.update_yaxes(title=dict(text=t("Beklenen yıllık getiri", "Expected annual return"), font=title_font), tickformat=".1%")
    render(figure, key)
