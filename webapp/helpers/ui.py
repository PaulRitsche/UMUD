"""
Shared UI building blocks for the UMUD webapp.

Keeps styling in one place so all tabs look consistent and remain readable
in both Streamlit's light and dark themes (colours use transparent teal
tints instead of fixed light backgrounds).
"""

import html

import streamlit as st

TEAL = "#008080"

_GLOBAL_CSS = """
<style>
/* Wider than Streamlit's "centered" layout, but capped for readability. */
.block-container { max-width: 1150px; padding-top: 2rem; }

/* Highlighted intro/info box used at the top of each tab. */
.umud-box {
    padding: 14px 20px;
    border: 2px solid #008080;
    border-radius: 10px;
    background: rgba(0, 128, 128, 0.10);
    margin-bottom: 0.5rem;
}
.umud-box h3, .umud-box h4 { text-align: center; margin-top: 0; }
.umud-box p { text-align: center; }

/* Small pill labels. */
.umud-badge {
    display: inline-block;
    padding: 1px 9px;
    margin: 2px 4px 2px 0;
    border-radius: 999px;
    font-size: 12.5px;
    line-height: 1.6;
    background: rgba(0, 128, 128, 0.12);
    border: 1px solid rgba(0, 128, 128, 0.35);
    white-space: nowrap;
}
.umud-badge.muted {
    background: rgba(128, 128, 128, 0.10);
    border-color: rgba(128, 128, 128, 0.35);
}

/* Newsfeed on the Home tab. */
.news-container {
    max-height: 320px;
    overflow-y: auto;
    border: 1px solid rgba(128, 128, 128, 0.30);
    border-radius: 8px;
    padding: 4px 16px;
}
.news-item {
    display: flex;
    gap: 14px;
    padding: 9px 0;
    border-bottom: 1px solid rgba(128, 128, 128, 0.20);
    font-size: 14px;
}
.news-item:last-child { border-bottom: none; }
.news-date {
    flex: 0 0 96px;
    font-weight: 600;
    color: #008080;
    font-variant-numeric: tabular-nums;
}
</style>
"""


def inject_global_css():
    """Inject the app-wide stylesheet (call once per run)."""
    st.markdown(_GLOBAL_CSS, unsafe_allow_html=True)


def badge(text, muted=False):
    """Return the HTML for a single pill label."""
    cls = "umud-badge muted" if muted else "umud-badge"
    return f'<span class="{cls}">{html.escape(str(text))}</span>'


def badges(items, muted=False):
    """Return the HTML for a row of pill labels."""
    return "".join(badge(i, muted=muted) for i in items if str(i).strip())


def is_url(value):
    """True if ``value`` looks like an http(s) link."""
    return isinstance(value, str) and value.strip().lower().startswith(("http://", "https://"))
