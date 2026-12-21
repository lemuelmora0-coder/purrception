"""Page configuration and the Purrception centralized design-token system (Light + Dark mode)
with a categorized collapsible sidebar that collapses into a usable Mini Icon Rail.

LIGHT MODE tokens:
  Background:      #F5F2E9
  Surface:         #FFFFFF
  Sidebar:         #172B45
  Primary text:    #19334D
  Secondary text:  #667586
  Primary accent:  #E9B947
  Borders:         #DCDDD5
  Danger:          #B83232

DARK MODE tokens:
  Background:      #101C2A
  Surface:         #1A2B3D
  Elevated:        #22354A
  Sidebar:         #0B1420
  Primary text:    #F5F2E9
  Secondary text:  #AAB7C4
  Primary accent:  #E9B947
  Borders:         #34465A
  Danger:          #F07878
"""
import html
import os

import streamlit as st

_DIR = os.path.dirname(os.path.abspath(__file__))
_FAVICON = os.path.join(_DIR, os.pardir, "static", "favicon.png")

# Categorized sidebar navigation: (section_label, [(page_name, material_icon), ...])
NAV_SECTIONS = [
    ("MONITORING", [
        ("Overview", ":material/space_dashboard:"),
        ("Release-Readiness", ":material/verified_user:"),
        ("Activity Analytics", ":material/bar_chart:"),
        ("Activity History", ":material/history:"),
    ]),
    ("MANAGEMENT", [
        ("Cat Profiles", ":material/pets:"),
        ("Devices & Pairing", ":material/router:"),
        ("Model Management", ":material/model_training:"),
    ]),
    ("SYSTEM", [
        ("Alerts & Notifications", ":material/notifications:"),
        ("NSQ 2027", ":material/groups:"),
        ("Settings", ":material/settings:"),
        ("Account", ":material/account_circle:"),
    ]),
]

NAV_ITEMS = [name for _, items in NAV_SECTIONS for name, _ in items]


def _sync_theme_from_query():
    """Initialize and persist theme selection via URL query param (?theme=light|dark)."""
    if "pr_theme" not in st.session_state:
        qp = str(st.query_params.get("theme", "")).strip().lower()
        st.session_state["pr_theme"] = "Dark" if qp == "dark" else "Light"


def set_theme(mode: str):
    """Set active theme ('Light' or 'Dark'), persist in query params, and rerun."""
    norm = "Dark" if str(mode).strip().lower() == "dark" else "Light"
    st.session_state["pr_theme"] = norm
    st.query_params["theme"] = norm.lower()
    st.rerun()


def is_dark():
    """Return True when Purrception is in Dark Mode, False in Light Mode (default)."""
    _sync_theme_from_query()
    return st.session_state.get("pr_theme", "Light") == "Dark"


def _theme_vars(dark: bool) -> str:
    if dark:
        return """
:root {
  color-scheme: dark;
  --pr-bg: #101C2A;
  --pr-surface: #1A2B3D;
  --pr-surface-2: #22354A;
  --pr-sidebar: #0B1420;
  --pr-sidebar-border: #1E2E42;
  --pr-ink: #F5F2E9;
  --pr-ink-hi: #F8FAFC;
  --pr-muted: #AAB7C4;
  --pr-line: #34465A;
  --pr-navy: #172B45;
  --pr-steel: #6B9CC4;
  --pr-marigold: #E9B947;
  --pr-yellow: #F3D98B;
  --pr-btn-pri-bg: #E9B947;
  --pr-btn-pri-hover: #F3D98B;
  --pr-btn-pri-ink: #101C2A;
  --pr-seg-act-bg: #E9B947;
  --pr-seg-act-ink: #101C2A;
  --pr-ok: #34D399;
  --pr-ok-bg: rgba(52, 211, 153, .16);
  --pr-warn: #E9B947;
  --pr-warn-bg: rgba(233, 185, 71, .18);
  --pr-off: #F07878;
  --pr-off-bg: rgba(240, 120, 120, .18);
  --pr-track: #2A3F57;
  --pr-shadow: 0 4px 16px rgba(4, 10, 18, .42);
}
"""
    return """
:root {
  color-scheme: light;
  --pr-bg: #F5F2E9;
  --pr-surface: #FFFFFF;
  --pr-surface-2: #EFECE1;
  --pr-sidebar: #172B45;
  --pr-sidebar-border: rgba(245, 242, 233, .12);
  --pr-ink: #19334D;
  --pr-ink-hi: #19334D;
  --pr-muted: #667586;
  --pr-line: #DCDDD5;
  --pr-navy: #172B45;
  --pr-steel: #254B70;
  --pr-marigold: #E9B947;
  --pr-yellow: #F3D98B;
  --pr-btn-pri-bg: #172B45;
  --pr-btn-pri-hover: #254B70;
  --pr-btn-pri-ink: #FFFFFF;
  --pr-seg-act-bg: #172B45;
  --pr-seg-act-ink: #FFFFFF;
  --pr-ok: #15803D;
  --pr-ok-bg: rgba(21, 128, 61, .12);
  --pr-warn: #9A6700;
  --pr-warn-bg: rgba(233, 185, 71, .24);
  --pr-off: #B83232;
  --pr-off-bg: rgba(184, 50, 50, .12);
  --pr-track: #DCDDD5;
  --pr-shadow: 0 1px 4px rgba(25, 51, 77, .05), 0 6px 20px rgba(25, 51, 77, .04);
}
"""


_MINI_RAIL_CSS = """
section[data-testid="stSidebar"] {
  width: 78px !important;
  min-width: 78px !important;
  max-width: 78px !important;
}
section[data-testid="stSidebar"] > div:first-child {
  width: 78px !important;
  padding-left: .45rem !important;
  padding-right: .45rem !important;
}
section[data-testid="stSidebar"] .stButton > button,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"],
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {
  justify-content: center !important;
  padding: .45rem .25rem !important;
}
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {
  background: #254B70 !important;
  border-left: 3px solid #E9B947 !important;
  color: #FFFFFF !important;
}
"""

_EXPANDED_RAIL_CSS = """
section[data-testid="stSidebar"] {
  width: 262px !important;
  min-width: 262px !important;
  max-width: 262px !important;
}
"""


_BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

@keyframes prFadeUp {
  from { opacity: 0; transform: translateY(4px); }
  to   { opacity: 1; transform: translateY(0); }
}
@keyframes prPulseOk {
  0%   { box-shadow: 0 0 0 0 rgba(52, 211, 153, .45); }
  70%  { box-shadow: 0 0 0 6px rgba(52, 211, 153, 0); }
  100% { box-shadow: 0 0 0 0 rgba(52, 211, 153, 0); }
}

/* ---- Global Typography & Surface ---- */
html, body, .stApp, .stMarkdown p, label, button, input, select, textarea {
  font-family: 'Plus Jakarta Sans', system-ui, -apple-system, sans-serif !important;
}

.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
  background-color: var(--pr-bg) !important;
  color: var(--pr-ink) !important;
}

header[data-testid="stHeader"] {
  background: transparent !important;
  pointer-events: none !important;
}
header[data-testid="stHeader"] button,
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stExpandSidebarButton"] button,
[data-testid="collapsedControl"] button {
  pointer-events: auto !important;
  background: var(--pr-surface) !important;
  color: var(--pr-ink-hi) !important;
  border: 1px solid var(--pr-line) !important;
  border-radius: 8px !important;
}
[data-testid="stSidebarCollapseButton"] button svg,
[data-testid="stExpandSidebarButton"] button svg,
[data-testid="collapsedControl"] button svg {
  fill: var(--pr-ink-hi) !important;
  color: var(--pr-ink-hi) !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] {
  display: none !important;
}

/* Wider, denser command-center canvas */
.block-container {
  max-width: 1420px !important;
  padding: 1.4rem 1.8rem 2.6rem !important;
  animation: prFadeUp .22s ease both;
}

h1, h2, h3, h4 {
  color: var(--pr-ink-hi) !important;
  font-weight: 800 !important;
  letter-spacing: -.02em !important;
}
.stMarkdown p, .stMarkdown li, .stMarkdown strong {
  color: var(--pr-ink) !important;
}
label, [data-testid="stWidgetLabel"] p {
  color: var(--pr-ink-hi) !important;
  font-weight: 600 !important;
}
[data-testid="stCaptionContainer"] p {
  color: var(--pr-muted) !important;
  font-size: .83rem !important;
}
hr { border-color: var(--pr-line) !important; margin: 1.1rem 0 !important; }

/* ---- Sidebar (Expanded & Mini Icon Rail) ---- */
section[data-testid="stSidebar"] {
  background-color: var(--pr-sidebar) !important;
  border-right: 1px solid var(--pr-sidebar-border) !important;
  transition: width .18s ease, min-width .18s ease, max-width .18s ease !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
  height: .5rem !important;
  min-height: .5rem !important;
  padding: 0 !important;
  margin: 0 !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
  padding-top: .35rem !important;
  padding-bottom: .75rem !important;
}
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
  color: #CBD5E1 !important;
}
section[data-testid="stSidebar"] .stButton > button {
  background: transparent !important;
  border: 1px solid transparent !important;
  color: #CBD5E1 !important;
  text-align: left !important;
  justify-content: flex-start !important;
  padding: .48rem .75rem !important;
  border-radius: 9px !important;
  font-weight: 600 !important;
  font-size: .84rem !important;
  min-height: 36px !important;
  transition: background-color .14s ease, color .14s ease, border-color .14s ease !important;
}
section[data-testid="stSidebar"] .stButton > button p,
section[data-testid="stSidebar"] .stButton > button span {
  color: inherit !important;
}
section[data-testid="stSidebar"] .stButton > button:hover {
  background: rgba(107, 156, 196, .18) !important;
  color: #FFFFFF !important;
  border-color: rgba(245, 242, 233, .12) !important;
}
section[data-testid="stSidebar"] .stButton > button:focus-visible {
  outline: 2px solid #E9B947 !important;
  outline-offset: 1px !important;
}
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
  background: #254B70 !important;
  border: 1px solid rgba(233, 185, 71, .30) !important;
  border-left: 3px solid #E9B947 !important;
  color: #FFFFFF !important;
  font-weight: 800 !important;
}
/* Sidebar Theme Toggle Pill Pair */
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton > button {
  text-align: center !important;
  justify-content: center !important;
  padding: .42rem .45rem !important;
  min-height: 34px !important;
  font-size: .78rem !important;
  background: rgba(255, 255, 255, .07) !important;
  border: 1px solid rgba(245, 242, 233, .16) !important;
  color: #E2E8F0 !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton > button:hover {
  background: rgba(255, 255, 255, .15) !important;
  color: #FFFFFF !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton > button[kind="primary"] {
  background: #E9B947 !important;
  border: 1px solid #E9B947 !important;
  border-left: 1px solid #E9B947 !important;
  color: #101C2A !important;
  font-weight: 800 !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton > button[kind="primary"] p,
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton > button[kind="primary"] span {
  color: #101C2A !important;
}

.pr-sb-brand {
  display: flex; align-items: center; gap: .65rem;
  padding: .1rem .1rem .7rem;
  margin-bottom: .55rem;
  border-bottom: 1px solid rgba(245, 242, 233, .12);
}
.pr-sb-brand-mini {
  display: flex; justify-content: center;
  padding: .1rem 0 .65rem;
  margin-bottom: .5rem;
  border-bottom: 1px solid rgba(245, 242, 233, .12);
}
.pr-sb-mark {
  width: 36px; height: 36px; border-radius: 10px;
  display: grid; place-items: center;
  background: #172B45;
  border: 1.5px solid rgba(233, 185, 71, .45);
  box-shadow: 0 2px 8px rgba(0, 0, 0, .25);
  flex: none;
  overflow: hidden;
}
.pr-sb-name {
  font-size: .96rem; font-weight: 800; letter-spacing: .09em;
  text-transform: uppercase; color: #FFFFFF !important; line-height: 1.1;
}
.pr-sb-sub { font-size: .72rem; color: #AAB7C4 !important; }
.pr-sb-cat {
  display: block;
  font-size: .66rem; font-weight: 800; letter-spacing: .11em;
  text-transform: uppercase; color: #8FA3B8 !important;
  padding: .25rem 0 .5rem .35rem !important;
  margin: .35rem 0 .15rem 0 !important;
  line-height: 1.4 !important;
}
.pr-sb-div {
  height: 1px; background: rgba(245, 242, 233, .10);
  margin: .55rem .25rem;
}
.pr-sb-cta {
  display: flex; align-items: center; justify-content: center; gap: .4rem;
  width: 100%; text-align: center;
  padding: .56rem .75rem; margin: 0 0 .55rem;
  border-radius: 9px; background: #E9B947;
  color: #101C2A !important; font-weight: 800; font-size: .8rem;
  text-decoration: none !important; transition: background-color .15s ease;
}
.pr-sb-cta:hover { background: #F3D98B; color: #101C2A !important; }

/* ---- Top Utility Header Bar ---- */
.pr-page-title {
  font-size: 1.32rem; font-weight: 800; color: var(--pr-ink-hi);
  letter-spacing: -.02em; line-height: 1.15;
}
.pr-page-sub { font-size: .8rem; color: var(--pr-muted); font-weight: 500; }
.pr-acc-head {
  display: flex; align-items: center; gap: .7rem;
  padding-bottom: .7rem; margin-bottom: .7rem;
  border-bottom: 1px solid var(--pr-line);
}
.pr-acc-avatar {
  width: 36px; height: 36px; border-radius: 10px; flex: none;
  display: grid; place-items: center;
  background: var(--pr-navy); color: var(--pr-marigold);
  font-size: .86rem; font-weight: 800; letter-spacing: .04em;
}
.pr-acc-email { font-size: .82rem; font-weight: 700; color: var(--pr-ink-hi); word-break: break-all; }
.pr-acc-role  { font-size: .72rem; color: var(--pr-muted); margin-top: 1px; }

/* ---- Consistent Buttons, Popover Triggers & Popover Bodies ---- */
.stButton > button,
.stDownloadButton > button,
[data-testid="stPopover"] > button,
button[data-testid="stPopoverButton"] {
  border-radius: 11px !important;
  font-weight: 700 !important;
  font-size: .82rem !important;
  min-height: 40px !important;
  padding: .46rem .95rem !important;
  border: 1px solid var(--pr-line) !important;
  background: var(--pr-surface) !important;
  color: var(--pr-ink-hi) !important;
  box-shadow: 0 1px 2px rgba(16, 28, 42, .05) !important;
  transition: background-color .14s ease, border-color .14s ease, color .14s ease, box-shadow .14s ease, transform .12s ease !important;
}
.stButton > button p,
[data-testid="stPopover"] > button p,
button[data-testid="stPopoverButton"] p,
[data-testid="stPopover"] > button span,
button[data-testid="stPopoverButton"] span {
  color: inherit !important;
}
[data-testid="stPopover"] > button svg,
button[data-testid="stPopoverButton"] svg {
  fill: var(--pr-ink-hi) !important;
  color: var(--pr-ink-hi) !important;
}
.stButton > button:hover,
[data-testid="stPopover"] > button:hover,
button[data-testid="stPopoverButton"]:hover {
  background: var(--pr-surface-2) !important;
  border-color: var(--pr-steel) !important;
  color: var(--pr-ink-hi) !important;
}
.stButton > button:focus-visible,
.stDownloadButton > button:focus-visible,
[data-testid="stPopover"] > button:focus-visible,
button[data-testid="stPopoverButton"]:focus-visible {
  outline: 2px solid var(--pr-marigold) !important;
  outline-offset: 2px !important;
}
.stButton > button:disabled,
.stDownloadButton > button:disabled {
  opacity: .5 !important;
  cursor: not-allowed !important;
}
.stDownloadButton > button,
.stButton > button[kind="primary"],
.stButton > button[data-testid="stBaseButton-primary"] {
  background: var(--pr-btn-pri-bg) !important;
  border-color: var(--pr-btn-pri-bg) !important;
  color: var(--pr-btn-pri-ink) !important;
}
.stDownloadButton > button p,
.stButton > button[kind="primary"] p,
.stButton > button[data-testid="stBaseButton-primary"] p {
  color: var(--pr-btn-pri-ink) !important;
}
.stDownloadButton > button:hover,
.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="stBaseButton-primary"]:hover {
  background: var(--pr-btn-pri-hover) !important;
  border-color: var(--pr-btn-pri-hover) !important;
  color: var(--pr-btn-pri-ink) !important;
}

/* ---- Sidebar Button Overrides (MUST come after global button styles!) ---- */
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
  gap: .46rem !important;
}
section[data-testid="stSidebar"] .stMarkdown,
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
  margin-bottom: 0 !important;
  padding-bottom: 0 !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {
  margin-top: .35rem !important;
}
section[data-testid="stSidebar"] .stButton > button,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {
  background: transparent !important;
  background-color: transparent !important;
  border: 1px solid transparent !important;
  color: #CBD5E1 !important;
  text-align: left !important;
  justify-content: flex-start !important;
  padding: .42rem .7rem !important;
  border-radius: 9px !important;
  font-weight: 600 !important;
  font-size: .83rem !important;
  min-height: 34px !important;
}
section[data-testid="stSidebar"] .stButton > button p,
section[data-testid="stSidebar"] .stButton > button span {
  color: inherit !important;
}
section[data-testid="stSidebar"] .stButton > button:hover,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover {
  background: rgba(107, 156, 196, .20) !important;
  background-color: rgba(107, 156, 196, .20) !important;
  color: #FFFFFF !important;
  border-color: rgba(245, 242, 233, .14) !important;
}
section[data-testid="stSidebar"] .stButton > button[kind="primary"],
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {
  background: #254B70 !important;
  background-color: #254B70 !important;
  border: 1px solid rgba(233, 185, 71, .34) !important;
  border-left: 3px solid #E9B947 !important;
  color: #FFFFFF !important;
  font-weight: 800 !important;
}
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] p,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] span {
  color: #FFFFFF !important;
}
/* Sidebar Theme Toggle Pill Pair */
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton > button,
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] button[data-testid="stBaseButton-secondary"] {
  text-align: center !important;
  justify-content: center !important;
  padding: .38rem .4rem !important;
  min-height: 34px !important;
  font-size: .78rem !important;
  background: rgba(255, 255, 255, .08) !important;
  background-color: rgba(255, 255, 255, .08) !important;
  border: 1px solid rgba(245, 242, 233, .18) !important;
  color: #E2E8F0 !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton > button:hover {
  background: rgba(255, 255, 255, .16) !important;
  color: #FFFFFF !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] button[data-testid="stBaseButton-primary"],
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] .stButton > button[kind="primary"] {
  background: #E9B947 !important;
  background-color: #E9B947 !important;
  border: 1px solid #E9B947 !important;
  border-left: 1px solid #E9B947 !important;
  color: #101C2A !important;
  font-weight: 800 !important;
}
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] button[data-testid="stBaseButton-primary"] p,
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] button[data-testid="stBaseButton-primary"] span {
  color: #101C2A !important;
}

/* Popover floating surface */
[data-testid="stPopoverBody"],
div[data-baseweb="popover"] > div {
  background: var(--pr-surface) !important;
  color: var(--pr-ink) !important;
  border: 1px solid var(--pr-line) !important;
  border-radius: 14px !important;
  box-shadow: var(--pr-shadow) !important;
}

/* ---- Segmented Controls ---- */
button[data-testid="stBaseButton-segmented_control"] {
  background: var(--pr-surface) !important;
  border: 1px solid var(--pr-line) !important;
  color: var(--pr-ink) !important;
  font-weight: 600 !important;
}
button[data-testid="stBaseButton-segmented_control"] * { color: var(--pr-ink) !important; }
button[data-testid="stBaseButton-segmented_control"]:hover {
  background: var(--pr-surface-2) !important;
  border-color: var(--pr-steel) !important;
}
button[data-testid="stBaseButton-segmented_controlActive"] {
  background: var(--pr-seg-act-bg) !important;
  border: 1px solid var(--pr-seg-act-bg) !important;
  color: var(--pr-seg-act-ink) !important;
  font-weight: 800 !important;
}
button[data-testid="stBaseButton-segmented_controlActive"] * { color: var(--pr-seg-act-ink) !important; }

/* ---- Inputs, Selects, Dropdowns, Date Pickers, Menus, Dialogs ---- */
[data-baseweb="select"] > div,
[data-baseweb="input"],
[data-baseweb="base-input"],
.stTextInput input,
.stTextArea textarea,
.stDateInput input {
  background-color: var(--pr-surface) !important;
  color: var(--pr-ink-hi) !important;
  border-color: var(--pr-line) !important;
  border-radius: 10px !important;
}
[data-baseweb="select"] span,
[data-baseweb="select"] input,
[data-baseweb="select"] svg {
  color: var(--pr-ink-hi) !important;
  fill: var(--pr-ink-hi) !important;
}
ul[role="listbox"],
[data-baseweb="menu"] {
  background-color: var(--pr-surface) !important;
  color: var(--pr-ink) !important;
  border: 1px solid var(--pr-line) !important;
}
li[role="option"] { background-color: var(--pr-surface) !important; color: var(--pr-ink) !important; }
li[role="option"]:hover,
li[role="option"][aria-selected="true"] {
  background-color: var(--pr-surface-2) !important;
  color: var(--pr-ink-hi) !important;
}
[data-baseweb="calendar"],
[data-baseweb="calendar"] * {
  background-color: var(--pr-surface) !important;
  color: var(--pr-ink) !important;
}
[data-baseweb="calendar"] button:hover { background-color: var(--pr-surface-2) !important; }
[role="dialog"] {
  background-color: var(--pr-surface) !important;
  color: var(--pr-ink) !important;
  border: 1px solid var(--pr-line) !important;
}

/* ---- Bordered Chart Containers ---- */
[data-testid="stVerticalBlockBorderWrapper"] {
  background-color: var(--pr-surface) !important;
  border: 1px solid var(--pr-line) !important;
  border-radius: 14px !important;
  box-shadow: var(--pr-shadow) !important;
  padding: 1.1rem 1.25rem !important;
}

/* ---- Expanders ---- */
div[data-testid="stExpander"] {
  background: var(--pr-surface) !important;
  border: 1px solid var(--pr-line) !important;
  border-radius: 14px !important;
  overflow: hidden !important;
}
div[data-testid="stExpander"] details,
div[data-testid="stExpander"] summary,
div[data-testid="stExpander"] summary:hover {
  background: var(--pr-surface) !important;
  color: var(--pr-ink-hi) !important;
}
div[data-testid="stExpander"] summary p,
div[data-testid="stExpander"] summary span,
div[data-testid="stExpander"] summary svg {
  color: var(--pr-ink-hi) !important;
  fill: var(--pr-ink-hi) !important;
}
div[data-testid="stExpanderDetails"] {
  background: var(--pr-surface) !important;
  color: var(--pr-ink) !important;
  border-top: 1px solid var(--pr-line) !important;
}

/* ---- Alerts & Tables ---- */
[data-testid="stAlert"],
[data-testid="stAlert"] > div,
[data-testid="stAlertContainer"],
div[role="alert"] {
  background-color: var(--pr-surface-2) !important;
  color: var(--pr-ink-hi) !important;
  border: 1px solid var(--pr-line) !important;
  border-radius: 12px !important;
}
[data-testid="stAlert"] p,
[data-testid="stAlertContainer"] p,
div[role="alert"] p,
div[role="alert"] span {
  color: var(--pr-ink-hi) !important;
}
table { width: 100%; border-collapse: collapse; color: var(--pr-ink) !important; background: var(--pr-surface) !important; }
th, td { border-bottom: 1px solid var(--pr-line) !important; color: var(--pr-ink) !important; padding: .5rem .7rem !important; }
th { color: var(--pr-muted) !important; font-weight: 700 !important; text-transform: uppercase; font-size: .72rem; }

/* ---- Altair / Vega Tooltips ---- */
#vg-tooltip-element.vg-tooltip {
  background: var(--pr-surface) !important;
  color: var(--pr-ink-hi) !important;
  border: 1px solid var(--pr-line) !important;
  border-radius: 10px !important;
  box-shadow: var(--pr-shadow) !important;
  font-family: 'Plus Jakarta Sans', system-ui, sans-serif !important;
}
#vg-tooltip-element.vg-tooltip td.key { color: var(--pr-muted) !important; }
#vg-tooltip-element.vg-tooltip td.value { color: var(--pr-ink-hi) !important; font-weight: 700 !important; }

/* ---- Status Pills ---- */
.pr-status {
  display: inline-flex; align-items: center; gap: .38rem;
  padding: .24rem .68rem; border-radius: 999px;
  font-size: .72rem; font-weight: 700; white-space: nowrap;
}
.pr-status-ok   { background: var(--pr-ok-bg);   color: var(--pr-ok); }
.pr-status-warn { background: var(--pr-warn-bg); color: var(--pr-warn); }
.pr-status-off  { background: var(--pr-off-bg);  color: var(--pr-off); }
.pr-status-mut  { background: var(--pr-surface-2); color: var(--pr-muted); }
.pr-dot-live { width: 7px; height: 7px; border-radius: 50%; background: var(--pr-ok); animation: prPulseOk 2.2s infinite; }
.pr-dot-off  { width: 7px; height: 7px; border-radius: 50%; background: var(--pr-off); }

/* ---- Section Headers (tighter vertical rhythm) ---- */
.pr-sec-header { margin: .85rem 0 .65rem; }
.pr-sec-code { font-size: .68rem; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; color: var(--pr-muted); }
.pr-sec-heading { font-size: 1.18rem; font-weight: 800; color: var(--pr-ink-hi); letter-spacing: -.02em; margin: .08rem 0; }
.pr-sec-desc { font-size: .82rem; color: var(--pr-muted); }

/* ---- Unified Card Surfaces ---- */
.pr-card {
  background: var(--pr-surface);
  border: 1px solid var(--pr-line);
  border-radius: 14px;
  padding: 1.1rem 1.3rem;
  box-shadow: var(--pr-shadow);
  margin-bottom: .8rem;
}
.pr-chart-title { font-size: .98rem; font-weight: 800; color: var(--pr-ink-hi); margin-bottom: .12rem; }
.pr-chart-desc  { font-size: .8rem; color: var(--pr-muted); margin-bottom: .65rem; }

/* ---- Overview Command-Center Hero Card ---- */
.pr-hero-panel {
  background: var(--pr-surface);
  border: 1px solid var(--pr-line);
  border-radius: 14px;
  padding: 1.25rem 1.4rem;
  box-shadow: var(--pr-shadow);
  margin-bottom: .8rem;
}
.pr-monitor-head {
  display: flex; align-items: center; justify-content: space-between;
  gap: .8rem; flex-wrap: wrap;
}
.pr-monitor-name { font-size: 1.05rem; font-weight: 800; color: var(--pr-ink-hi); }
.pr-monitor-sub  { font-size: .78rem; color: var(--pr-muted); }
.pr-kicker {
  font-size: .68rem; font-weight: 800; letter-spacing: .1em;
  text-transform: uppercase; color: var(--pr-muted);
}
.pr-monitor-behav {
  font-size: 2.35rem; font-weight: 800; letter-spacing: -.03em;
  color: var(--pr-ink-hi); line-height: 1.08; margin: .25rem 0 .2rem;
}
.pr-telem-strip {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: .75rem;
  margin-top: 1rem; padding-top: .9rem;
  border-top: 1px solid var(--pr-line);
}
@media (max-width: 720px) { .pr-telem-strip { grid-template-columns: repeat(2, 1fr); } }
.pr-telem-val { font-size: 1.05rem; font-weight: 800; color: var(--pr-ink-hi); font-variant-numeric: tabular-nums; }
.pr-telem-lbl { font-size: .74rem; color: var(--pr-muted); margin-top: 1px; }

.pr-conf-row {
  display: flex; align-items: center; justify-content: space-between;
  font-size: .78rem; font-weight: 600; color: var(--pr-muted);
  margin: .65rem 0 .35rem;
}
.pr-conf-pct { color: var(--pr-ink-hi); font-weight: 800; font-variant-numeric: tabular-nums; }
.pr-bar-track { width: 100%; height: 7px; border-radius: 999px; background: var(--pr-track); overflow: hidden; }
.pr-bar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--pr-steel), var(--pr-marigold)); transition: width .4s ease; }
.pr-bar-fill-off { background: var(--pr-muted); opacity: .55; }

/* ---- Recent Activity Compact List (colored dot + right-aligned timestamp) ---- */
.pr-recent-panel {
  background: var(--pr-surface);
  border: 1px solid var(--pr-line);
  border-radius: 14px;
  padding: 1.15rem 1.3rem;
  box-shadow: var(--pr-shadow);
  margin-bottom: .8rem;
}
.pr-rec-row {
  display: flex; align-items: center; justify-content: space-between; gap: .75rem;
  padding: .52rem 0;
  border-bottom: 1px solid var(--pr-line);
}
.pr-rec-row:last-child { border-bottom: none; padding-bottom: 0; }
.pr-rec-left { display: flex; align-items: center; gap: .6rem; }
.pr-rec-dot { width: 8px; height: 8px; border-radius: 50%; flex: none; }
.pr-rec-name { font-size: .9rem; font-weight: 700; color: var(--pr-ink-hi); }
.pr-rec-dur  { font-size: .76rem; color: var(--pr-muted); margin-left: .35rem; }
.pr-rec-time { font-size: .8rem; font-weight: 600; color: var(--pr-muted); font-variant-numeric: tabular-nums; white-space: nowrap; }

/* ---- Metric Grids ---- */
.pr-metric-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
  gap: .75rem; margin-bottom: .8rem;
}
.pr-metric-grid-2 {
  display: grid; grid-template-columns: repeat(2, 1fr);
  gap: .75rem; margin-bottom: .8rem;
}
@media (max-width: 640px) { .pr-metric-grid-2 { grid-template-columns: 1fr; } }
.pr-metric {
  background: var(--pr-surface);
  border: 1px solid var(--pr-line);
  border-radius: 14px;
  padding: 1rem 1.15rem;
  box-shadow: var(--pr-shadow);
}
.pr-metric-lbl { font-size: .68rem; font-weight: 800; text-transform: uppercase; letter-spacing: .09em; color: var(--pr-muted); }
.pr-metric-val { font-size: 1.6rem; font-weight: 800; color: var(--pr-ink-hi); letter-spacing: -.025em; line-height: 1.15; margin: .28rem 0 .15rem; font-variant-numeric: tabular-nums; }
.pr-metric-sub { font-size: .77rem; color: var(--pr-muted); }

/* ---- Behavioral Assessment Centerpiece ---- */
.pr-rri-hero {
  background: var(--pr-surface);
  border: 1px solid var(--pr-line);
  border-radius: 14px;
  padding: 1.25rem 1.45rem;
  box-shadow: var(--pr-shadow);
  margin-bottom: .85rem;
}
.pr-rri-top { display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem; flex-wrap: wrap; margin-bottom: .75rem; }
.pr-rri-score { font-size: 2.75rem; font-weight: 800; letter-spacing: -.04em; color: var(--pr-ink-hi); line-height: 1; font-variant-numeric: tabular-nums; }
.pr-rri-denom { font-size: 1.05rem; font-weight: 600; color: var(--pr-muted); margin-left: .2rem; }
.pr-rri-note {
  margin-top: .8rem; padding: .7rem .95rem; border-radius: 10px;
  background: var(--pr-surface-2); font-size: .82rem; line-height: 1.5; color: var(--pr-ink);
}

/* ---- Expandable Chronological Episode Log ---- */
.pr-day-block {
  background: var(--pr-surface);
  border: 1px solid var(--pr-line);
  border-radius: 14px;
  padding: 1rem 1.2rem;
  box-shadow: var(--pr-shadow);
  margin-bottom: .7rem;
}
.pr-day-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: .55rem; }
.pr-day-title { font-size: .95rem; font-weight: 800; color: var(--pr-ink-hi); }
.pr-day-tag   { font-size: .74rem; font-weight: 600; color: var(--pr-muted); }
.pr-tl-num    { width: 22px; height: 22px; border-radius: 6px; display: grid; place-items: center; flex: none; background: var(--pr-surface-2); color: var(--pr-muted); font-size: .72rem; font-weight: 700; }
.pr-tl-main   { font-size: .88rem; font-weight: 700; color: var(--pr-ink-hi); }
.pr-tl-meta   { font-size: .76rem; color: var(--pr-muted); margin-top: 1px; }

details.pr-ep-exp { border-bottom: 1px solid var(--pr-line); padding: .35rem 0; }
details.pr-ep-exp:last-child { border-bottom: none; }
details.pr-ep-exp > summary {
  list-style: none; cursor: pointer;
  display: flex; align-items: center; justify-content: space-between; gap: .75rem;
  padding: .3rem .25rem; border-radius: 8px;
  color: var(--pr-ink-hi);
  transition: background-color .14s ease;
}
details.pr-ep-exp > summary::-webkit-details-marker { display: none; }
details.pr-ep-exp > summary:hover { background: var(--pr-surface-2); }
.pr-ep-sum-l { display: flex; align-items: center; gap: .65rem; }
.pr-ep-sum-r { font-size: .76rem; font-weight: 700; color: var(--pr-muted); white-space: nowrap; }
.pr-ep-detail {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr)); gap: .55rem;
  margin: .4rem 0 .3rem 1.9rem;
  padding: .65rem .85rem;
  border-radius: 10px;
  background: var(--pr-surface-2);
  border: 1px solid var(--pr-line);
  font-size: .79rem;
}
.pr-ep-k { font-size: .66rem; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; color: var(--pr-muted); }
.pr-ep-v { font-weight: 700; color: var(--pr-ink-hi); margin-top: 2px; }

/* ---- Inline Alerts & Action Link Buttons ---- */
.pr-alert { padding: .75rem .95rem; border-radius: 10px; font-size: .83rem; font-weight: 500; margin: .4rem 0; background: var(--pr-surface-2); color: var(--pr-ink-hi); border: 1px solid var(--pr-line); }
.pr-alert-warn { background: var(--pr-warn-bg); color: var(--pr-ink-hi); border-color: rgba(233, 185, 71, .4); }
.pr-alert-off  { background: var(--pr-off-bg); color: var(--pr-ink-hi); border-color: rgba(240, 120, 120, .4); }

.pr-link-btn {
  display: inline-flex; align-items: center; justify-content: center;
  padding: .48rem .95rem; border-radius: 10px;
  border: 1px solid var(--pr-line);
  background: var(--pr-surface-2);
  color: var(--pr-ink-hi) !important;
  text-decoration: none !important;
  font-weight: 700; font-size: .82rem;
  transition: background-color .14s ease, border-color .14s ease;
}
.pr-link-btn:hover { border-color: var(--pr-steel); background: var(--pr-surface); }
.pr-link-btn-pri {
  display: inline-flex; align-items: center; justify-content: center;
  padding: .48rem .95rem; border-radius: 10px;
  border: 1px solid var(--pr-btn-pri-bg);
  background: var(--pr-btn-pri-bg);
  color: var(--pr-btn-pri-ink) !important;
  text-decoration: none !important;
  font-weight: 800; font-size: .82rem;
  transition: background-color .14s ease, border-color .14s ease;
}
.pr-link-btn-pri:hover { background: var(--pr-btn-pri-hover); border-color: var(--pr-btn-pri-hover); }
.pr-link-block { display: block; width: 100%; text-align: center; margin-bottom: .4rem; }

/* ---- NSQ 2027 Team Showcase Cards ---- */
.pr-nsq-hero {
  background: #172B45;
  border: 1px solid rgba(233, 185, 71, .35);
  border-radius: 16px;
  padding: 1.65rem 1.85rem;
  box-shadow: var(--pr-shadow);
  margin-bottom: 1.2rem;
}
.pr-nsq-eyebrow {
  font-size: .72rem; font-weight: 800; letter-spacing: .14em;
  text-transform: uppercase; color: #E9B947;
}
.pr-nsq-title {
  font-size: 1.75rem; font-weight: 800; color: #FFFFFF;
  letter-spacing: -.02em; margin: .3rem 0 .4rem;
}
.pr-nsq-sub { font-size: .92rem; color: #CBD5E1; line-height: 1.5; max-width: 780px; }
.pr-nsq-school { font-size: .82rem; font-weight: 700; color: #E9B947; margin-top: .75rem; }
.pr-team-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 1rem; margin-top: .6rem;
}
.pr-team-card {
  background: var(--pr-surface);
  border: 1px solid var(--pr-line);
  border-radius: 16px;
  padding: 1.5rem 1.25rem;
  box-shadow: var(--pr-shadow);
  text-align: center;
}
.pr-team-avatar {
  width: 118px; height: 118px; border-radius: 50%;
  overflow: hidden;
  border: 3px solid #E9B947;
  background: #F4F6F8;
  margin: 0 auto .85rem;
}
.pr-team-photo {
  width: 100%; height: 100%;
  object-fit: cover;
  object-position: center 16%;
  display: block;
}
.pr-team-name { font-size: 1.05rem; font-weight: 800; color: var(--pr-ink-hi); }
.pr-team-role { font-size: .8rem; font-weight: 600; color: var(--pr-muted); margin-top: .2rem; }
"""

_PAW_SVG = (
    '<svg viewBox="0 0 64 64" width="32" height="32" aria-hidden="true">'
    '<rect width="64" height="64" rx="14" fill="#172B45"/>'
    '<ellipse cx="32" cy="42" rx="13.5" ry="10" fill="#E9B947"/>'
    '<ellipse cx="25" cy="45" rx="7.5" ry="6.5" fill="#E9B947"/>'
    '<ellipse cx="39" cy="45" rx="7.5" ry="6.5" fill="#E9B947"/>'
    '<ellipse cx="18" cy="29" rx="5" ry="6.8" transform="rotate(-20 18 29)" fill="#E9B947"/>'
    '<ellipse cx="27" cy="20" rx="5.2" ry="7.2" transform="rotate(-7 27 20)" fill="#E9B947"/>'
    '<ellipse cx="37" cy="20" rx="5.2" ry="7.2" transform="rotate(7 37 20)" fill="#E9B947"/>'
    '<ellipse cx="46" cy="29" rx="5" ry="6.8" transform="rotate(20 46 29)" fill="#E9B947"/>'
    '</svg>'
)


def configure_page():
    """Set the page title, icon, wide layout, and expanded sidebar. Must be FIRST Streamlit call."""
    st.set_page_config(
        page_title="Purrception · Leopard Cat Release-Readiness",
        page_icon=_FAVICON if os.path.exists(_FAVICON) else None,
        layout="wide",
        initial_sidebar_state="expanded",
    )


def inject_theme_css():
    """Inject active Light/Dark CSS tokens, component styles, and expanded/mini sidebar width."""
    mini = bool(st.session_state.get("pr_sb_mini", False))
    rail_css = _MINI_RAIL_CSS if mini else _EXPANDED_RAIL_CSS
    st.markdown(f"<style>{_theme_vars(is_dark())}{_BASE_CSS}{rail_css}</style>", unsafe_allow_html=True)


def render_sidebar_nav(active_cat=None, alert_count=0):
    """Render categorized Midnight Navy sidebar that collapses cleanly into a Mini Icon Rail."""
    _sync_theme_from_query()
    st.session_state.setdefault("pr_nav", "Overview")
    st.session_state.setdefault("pr_sb_mini", False)
    dark = is_dark()
    mini = bool(st.session_state["pr_sb_mini"])

    with st.sidebar:
        if mini:
            st.markdown(
                f'<div class="pr-sb-brand-mini" title="PURRCEPTION"><div class="pr-sb-mark">{_PAW_SVG}</div></div>',
                unsafe_allow_html=True,
            )
            if st.button("", icon=":material/chevron_right:", key="sb_toggle_rail", help="Expand sidebar", use_container_width=True):
                st.session_state["pr_sb_mini"] = False
                st.rerun()
            st.markdown(
                '<a class="pr-sb-cta" href="app/static/dev.html" target="_self" title="Record & Train">+</a>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="pr-sb-brand">'
                f'<div class="pr-sb-mark">{_PAW_SVG}</div>'
                '<div>'
                '<div class="pr-sb-name">PURRCEPTION</div>'
                '<div class="pr-sb-sub">Leopard Cat Release-Readiness</div>'
                '</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            if st.button("Collapse sidebar", icon=":material/chevron_left:", key="sb_toggle_rail", help="Switch to mini icon rail", use_container_width=True):
                st.session_state["pr_sb_mini"] = True
                st.rerun()
            st.markdown(
                '<a class="pr-sb-cta" href="app/static/dev.html" target="_self">+ Record &amp; Train</a>',
                unsafe_allow_html=True,
            )

        # Categorized Navigation with Material Icons + Tooltips
        for sec_idx, (cat_name, items) in enumerate(NAV_SECTIONS):
            if mini:
                if sec_idx > 0:
                    st.markdown('<div class="pr-sb-div"></div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="pr-sb-cat">{cat_name}</div>', unsafe_allow_html=True)

            for item_name, icon_code in items:
                is_active = (st.session_state["pr_nav"] == item_name)
                if mini:
                    btn_label = ""
                    tip = f"{item_name} ({alert_count})" if (item_name == "Alerts & Notifications" and alert_count) else item_name
                else:
                    btn_label = f"{item_name} ({alert_count})" if (item_name == "Alerts & Notifications" and alert_count) else item_name
                    tip = item_name
                if st.button(
                    btn_label,
                    icon=icon_code,
                    key=f"sb_nav_{item_name}",
                    type="primary" if is_active else "secondary",
                    help=tip,
                    use_container_width=True,
                ):
                    st.session_state["pr_nav"] = item_name
                    st.rerun()

        # Single Global Theme Controller
        if mini:
            st.markdown('<div class="pr-sb-div"></div>', unsafe_allow_html=True)
            next_mode = "Light" if dark else "Dark"
            theme_icon = ":material/light_mode:" if dark else ":material/dark_mode:"
            if st.button("", icon=theme_icon, key="sb_theme_mini", help=f"Switch to {next_mode} Mode", use_container_width=True):
                set_theme(next_mode)
        else:
            st.markdown('<div class="pr-sb-cat">APPEARANCE</div>', unsafe_allow_html=True)
            tc1, tc2 = st.columns(2, gap="small")
            with tc1:
                if st.button(
                    "Light",
                    icon=":material/light_mode:",
                    key="sb_theme_light",
                    type="primary" if not dark else "secondary",
                    use_container_width=True,
                ):
                    if dark:
                        set_theme("Light")
            with tc2:
                if st.button(
                    "Dark",
                    icon=":material/dark_mode:",
                    key="sb_theme_dark",
                    type="primary" if dark else "secondary",
                    use_container_width=True,
                ):
                    if not dark:
                        set_theme("Dark")

    return st.session_state["pr_nav"]


def render_theme_switcher(key="pr_theme_ctrl"):
    """Backward-compatible wrapper."""
    _sync_theme_from_query()
    choice = st.segmented_control(
        "Theme",
        ["Light", "Dark"],
        default=st.session_state["pr_theme"],
        selection_mode="single",
        label_visibility="collapsed",
        key=key,
    )
    if choice and choice != st.session_state["pr_theme"]:
        set_theme(choice)


def render_nav_header(cat_name=None, status_label="Dashboard Ready", is_online=True, show_nav=True):
    """Backward-compatible wrapper."""
    inject_theme_css()
    if show_nav:
        return render_sidebar_nav(active_cat=cat_name)
    return "Overview"


def brand_header(status_label="Dashboard Ready", is_online=True):
    return render_nav_header(status_label=status_label, is_online=is_online, show_nav=False)
