"""Turns backend progress events into a progress bar and a visible step list."""

from typing import Any

import streamlit as st

from frontend.state import t

ICONS = {"started": "○", "completed": "✓", "failed": "✕"}


class ProgressLog:
    """Collects events; keeps one line per stage with its latest status."""

    def __init__(self) -> None:
        self.stages: dict[int, tuple[str, str, str]] = {}
        self.fraction = 0.0
        self.total = 0

    def add(self, event: Any) -> None:
        self.stages[event.stage_index] = (event.status, event.stage_name, event.message)
        self.fraction = min(max(float(event.progress), 0.0), 1.0)
        self.total = event.total_stages

    @property
    def failed(self) -> bool:
        return any(status == "failed" for status, _, _ in self.stages.values())

    def lines(self) -> list[str]:
        return [
            f"{ICONS.get(status, '·')} {index}/{self.total}  "
            + (f"{name}…" if status == "started" else message if status == "completed" else f"{name}: {message}")
            for index, (status, name, message) in sorted(self.stages.items())
        ]


class ProgressView:
    """Streamlit callback for the pipeline (8 stages) and CRUD refresh (6 stages)."""

    def __init__(self) -> None:
        self.log = ProgressLog()
        st.caption(t("İşlem bitene kadar bu sayfada kalın.", "Stay on this page until it finishes."))
        self._bar = st.progress(0.0)
        self._steps = st.empty()

    def __call__(self, event: Any) -> None:
        self.log.add(event)
        self._bar.progress(self.log.fraction)
        self._steps.code("\n".join(self.log.lines()), language=None, wrap_lines=True)
