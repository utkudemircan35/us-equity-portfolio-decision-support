"""Design tokens and the CSS that Streamlit's theme settings cannot express."""

import streamlit as st

BACKGROUND = "#070707"
SURFACE = "#0F0F10"
DIVIDER = "#202020"
TEXT = "#F4F4F5"
MUTED = "#A1A1AA"
POSITIVE = "#22C55E"
NEGATIVE = "#F87171"
ACCENT = "#60A5FA"
NEUTRAL = "#71717A"

CSS = f"""
<style>
.block-container {{ max-width: 1360px; padding: 2rem 2rem 4rem; }}
header[data-testid="stHeader"] {{ background: transparent; }}

.page-head {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 16px;
  border-bottom: 1px solid {DIVIDER}; padding-bottom: 16px; margin-bottom: 8px; }}
.page-head h1 {{ font-size: 24px; font-weight: 600; letter-spacing: -0.01em; padding: 0; margin: 0; }}
.page-detail {{ color: {MUTED}; font-size: 14px; }}
.section {{ margin-top: 24px; padding-bottom: 8px; }}
.section h2 {{ font-size: 16px; font-weight: 600; padding: 0; margin: 0; }}
.section p {{ color: {MUTED}; font-size: 14px; margin: 4px 0 0; max-width: 80ch; }}

.strip {{ margin-bottom: 8px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border: 1px solid {DIVIDER}; }}
.strip .cell {{ padding: 16px; border-left: 1px solid {DIVIDER}; }}
.strip .cell:first-child {{ border-left: 0; }}
.strip .label, .strip .detail {{ color: {MUTED}; font-size: 13px; }}
.strip .value {{ font-size: 26px; font-weight: 500; line-height: 1.4; font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere; }}
.pos {{ color: {POSITIVE}; }} .neg {{ color: {NEGATIVE}; }}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primaryFormSubmit"] {{ background: {TEXT}; color: {BACKGROUND};
  border-color: {TEXT}; }}
.stButton button[kind="primary"]:hover, .stFormSubmitButton button[kind="primaryFormSubmit"]:hover {{ background: #D4D4D8;
  color: {BACKGROUND}; }}
.stButton button[kind="primary"]:disabled {{ background: {SURFACE}; color: {MUTED}; border-color: {DIVIDER}; }}
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[kind$="Active"] {{
  color: {TEXT} !important; border-color: {TEXT} !important; background: #27272A; }}
[data-testid="stSliderThumbValue"] {{ color: {TEXT} !important; }}
.notice {{ margin-bottom: 8px; border: 1px solid {DIVIDER}; border-left: 2px solid {TEXT}; padding: 12px 16px; font-size: 14px; }}
.demo {{ background: {TEXT}; color: {BACKGROUND}; font-size: 13px; font-weight: 600; padding: 6px 12px;
  margin-bottom: 16px; }}

@media (min-width: 769px) {{
  section[data-testid="stSidebar"] {{ width: 104px !important; min-width: 104px !important; max-width: 104px !important; }}
  section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {{ display: none; }}
  [data-testid="stSidebarResizeHandle"] {{ display: none; }}
}}
section[data-testid="stSidebar"] {{ background: {BACKGROUND}; border-right: 1px solid {DIVIDER}; }}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{ padding: 0; }}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{ padding: 16px 4px; }}
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: 4px; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a {{ flex-direction: column; align-items: center;
  justify-content: center; gap: 4px; min-height: 52px; padding: 6px 0; margin: 0; border-left: 2px solid transparent; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a p {{ font-size: 11px; line-height: 1.2; text-align: center;
  white-space: normal; overflow-wrap: normal; word-break: normal; color: {MUTED}; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] {{ border-left-color: {TEXT};
  background: {SURFACE}; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] p {{ color: {TEXT}; }}
section[data-testid="stSidebar"] hr {{ margin: 8px 0; }}
section[data-testid="stSidebar"] [data-testid="stButtonGroup"] {{ justify-content: center; }}
section[data-testid="stSidebar"] [data-testid="stButtonGroup"] button {{ padding: 2px 6px; min-width: 32px; }}
a:focus-visible, button:focus-visible {{ outline: 2px solid {ACCENT} !important; outline-offset: 2px; }}

@media (max-width: 900px) {{
  .strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .strip .cell:nth-child(odd) {{ border-left: 0; }}
  .strip .cell:nth-child(n+3) {{ border-top: 1px solid {DIVIDER}; }}
  .strip .value {{ font-size: 20px; }}
  .block-container {{ padding: 3.5rem 1rem 3rem; }}
}}
</style>
"""


def inject() -> None:
    st.html(CSS)
