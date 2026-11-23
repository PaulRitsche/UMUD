"""
Reusable page sections for the UMUD webapp (algorithm cards, newsfeed,
team cards and the roadmap diagram).
"""

import html
from datetime import datetime

import streamlit as st
import streamlit.components.v1 as components

from helpers.ui import badges

# --------------------------------------------------------------------------- #
# Image Analysis: algorithm cards
# --------------------------------------------------------------------------- #
ALGORITHM_TASKS = ["All", "Cross-sectional area", "Muscle architecture", "Tracking"]


def render_algorithm_cards(algorithms):
    """
    Show the analysis algorithms as a filterable two-column card grid.

    Parameters
    ----------
    algorithms : list of dict
        Each with ``name``, ``link``, ``description``, ``language``,
        ``measures`` (list), ``input`` (list) and ``tasks`` (list).
    """
    task = st.radio(
        "Show algorithms for",
        ALGORITHM_TASKS,
        horizontal=True,
        key="algorithm_task_filter",
    )
    shown = [a for a in algorithms if task == "All" or task in a["tasks"]]

    for i, algo in enumerate(shown):
        if i % 2 == 0:
            cols = st.columns(2)  # new row keeps neighbouring cards aligned
        with cols[i % 2]:
            with st.container(border=True):
                st.markdown(f"#### {algo['name']}")
                st.markdown(
                    badges([algo["language"]] + algo["input"]),
                    unsafe_allow_html=True,
                )
                st.markdown(f"**Measures:** {', '.join(algo['measures'])}")
                with st.expander("About"):
                    st.markdown(algo["description"])
                st.link_button(
                    f"Open {algo['name']}", algo["link"], use_container_width=True
                )


# --------------------------------------------------------------------------- #
# Home: newsfeed
# --------------------------------------------------------------------------- #
def _format_news_date(text):
    """Newsfeed dates are written as YYYY-DD-MM; show them as '23 Nov 2026'."""
    for fmt in ("%Y-%d-%m", "%Y-%m-%d"):
        try:
            return datetime.strptime(text.strip(), fmt).strftime("%d %b %Y")
        except ValueError:
            continue
    return text.strip()


def render_newsfeed(news_items):
    """Render newsfeed lines (``"<date>: <text>"``) as a dated, scrollable list."""
    rows = []
    for item in news_items:
        if not item.strip():
            continue
        date, sep, text = item.partition(":")
        if not sep:
            date, text = "", item
        rows.append(
            '<div class="news-item">'
            f'<span class="news-date">{html.escape(_format_news_date(date))}</span>'
            f"<span>{html.escape(text.strip())}</span>"
            "</div>"
        )
    if not rows:
        rows = ['<div class="news-item">No news items available.</div>']
    st.markdown(
        '<div class="news-container">' + "".join(rows) + "</div>",
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------- #
# About Us: team cards
# --------------------------------------------------------------------------- #
def render_team_cards(members):
    """
    Show team members in a two-column grid.

    Parameters
    ----------
    members : list of dict
        Each with ``name``, ``image`` (path), ``text`` and ``link``.
    """
    for i, member in enumerate(members):
        if i % 2 == 0:
            cols = st.columns(2)
        with cols[i % 2]:
            with st.container(border=True):
                c_img, c_text = st.columns([1, 3])
                with c_img:
                    st.image(member["image"], width=110)
                with c_text:
                    st.markdown(f"#### {member['name']}")
                    st.markdown(member["text"])
                    st.markdown(f"[Read more about {member['name'].split()[0]}]({member['link']})")


# --------------------------------------------------------------------------- #
# About Us: roadmap
# --------------------------------------------------------------------------- #
ROADMAP_MERMAID = """
flowchart TD
    start(["<b>UMUD Repository Creation</b>"]):::root
    p1["<b>Phase 1</b>: Dataset Search ✅"]:::done
    meta["Metadata Standardization &amp; Webapp ✅"]:::done
    bench["Add Benchmark Datasets &amp; Models ✅"]:::done
    p2["<b>Phase 2</b>: Beta Testing &amp; Feedback ✅"]:::done
    v01(["<b>v0.1.0 Public Launch</b> 🚀"]):::launch
    community["Community Contributions 🤝"]:::ongoing
    submit["Users Submit Data"]:::step
    review["Data Validation &amp; Review"]:::step
    integrate["Approved Data Integrated"]:::step
    p3["<b>Phase 3</b>: Continuous Expansion 📦"]:::ongoing
    challenge["Host a Community Challenge 🏆 ✅"]:::done
    viz["Advanced Visualization &amp; Querying 📊"]:::ongoing
    expand["Expand Benchmarks &amp; Algorithms 📚"]:::ongoing
    v1(["<b>Launch v1.0.0</b> 🚀"]):::launch

    start --> p1
    p1 --> meta & bench
    meta & bench --> p2
    p2 --> v01
    v01 --> community & p3
    community --> submit --> review --> integrate --> community
    p3 --> challenge --> viz --> expand
    community --> v1
    expand --> v1

    classDef root fill:#008080,stroke:#004d4d,stroke-width:2px,color:#ffffff
    classDef done fill:#dff5f5,stroke:#008080,color:#1f2a2a
    classDef ongoing fill:#ffffff,stroke:#008080,stroke-width:3px,color:#1f2a2a
    classDef step fill:#ffffff,stroke:#008080,color:#1f2a2a
    classDef launch fill:#ffffff,stroke:#f4a6a6,stroke-width:3px,color:#1f2a2a
"""

_MERMAID_HTML = """
<pre class="mermaid" style="display:flex;justify-content:center;background:transparent;margin:0">{diagram}</pre>
<script type="module">
  import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.esm.min.mjs";
  mermaid.initialize({{
    startOnLoad: true,
    securityLevel: "loose",
    theme: "base",
    themeVariables: {{
      fontFamily: "Source Sans Pro, sans-serif",
      fontSize: "15px",
      lineColor: "#8a9696"
    }},
    flowchart: {{ htmlLabels: true, curve: "basis" }}
  }});
</script>
"""


def render_mermaid(diagram, height):
    """Render a Mermaid diagram (loaded from the jsDelivr CDN)."""
    components.html(_MERMAID_HTML.format(diagram=html.escape(diagram)), height=height, scrolling=False)


def render_roadmap():
    """Render the UMUD roadmap as a Mermaid flowchart with a legend."""
    render_mermaid(ROADMAP_MERMAID, height=820)
    st.caption(
        "✅ completed · thick teal border: ongoing · red-outlined: release milestones"
    )
