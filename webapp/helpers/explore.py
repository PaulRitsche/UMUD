"""
"Explore Data" tab: search, filter and inspect the UMUD dataset metadata.

Replaces the former "Datasets" (query form) and "Database" (table + charts)
tabs with one page: filters on top, then the matching datasets as cards,
as a table and as charts. All views use the same filtered selection.
"""

import pandas as pd
import streamlit as st

from helpers.data_tools import clean_dataframe, filter_dataframe, get_download_button
from helpers.database_charts import (
    CHART_OPTIONS,
    DEFAULT_CHARTS,
    MISSING,
    display_charts,
    prepare_dataframe,
)
from helpers.loading_functions import load_database_records, load_dua
from helpers.ui import badges, is_url

# Multiselect filters: (label, column, shown in the main row?)
LIST_FILTERS = [
    ("Muscle", "MUSCLE", True),
    ("Data type", "DATA_TYPE", True),
    ("Data plane", "DATA_PLANE", True),
    ("Image type", "IMAGE_TYPE", True),
    ("Muscle region", "MUSCLE_REGION", False),
    ("Device", "DEVICE", False),
    ("File type", "FILE_TYPE", False),
    ("Licence", "LICENSE", False),
]
SORT_OPTIONS = {
    "Newest first": ("DATASET_YEAR", False),
    "Name (A–Z)": ("DATASET_NAME", True),
    "Most images": ("IMAGE_NUMBER", False),
    "Most participants": ("SAMPLE_SIZE", False),
}
_KEY = "explore_"


# --------------------------------------------------------------------------- #
# Filtering
# --------------------------------------------------------------------------- #
def _values(cell):
    """Return a dataset's value(s) for a column as a list."""
    if isinstance(cell, list):
        return cell
    return [] if cell in (None, MISSING) or pd.isna(cell) else [cell]


def _options(data, col):
    return sorted({v for cell in data[col] for v in _values(cell)}, key=str.lower)


def _reset_filters():
    for key in list(st.session_state.keys()):
        if key.startswith(_KEY + "f_"):
            del st.session_state[key]


def _filter_controls(data):
    """Render the filter widgets and return a boolean mask over ``data``."""
    mask = pd.Series(True, index=data.index)

    search = st.text_input(
        "Search",
        placeholder="Search dataset names, descriptions and authors …",
        key=_KEY + "f_search",
        label_visibility="collapsed",
    )
    if search.strip():
        text = pd.Series("", index=data.index)
        for col in ["DATASET_NAME", "SHORT_DESCRIPTION", "AUTHORS", "MUSCLE"]:
            if col in data:
                text = text + " " + data[col].astype(str)
        text = text.str.lower()
        for term in search.lower().split():
            mask &= text.str.contains(term, regex=False)

    def multiselect(label, col):
        return st.multiselect(label, _options(data, col), key=_KEY + f"f_{col}")

    selections = {}
    main = [f for f in LIST_FILTERS if f[2]]
    for column, (label, col, _) in zip(st.columns(len(main)), main):
        with column:
            selections[col] = multiselect(label, col)

    years = data["DATASET_YEAR"].dropna()
    c_year, c_labels, c_reset = st.columns([3, 2, 1])
    with c_year:
        year_range = None
        if not years.empty and years.min() < years.max():
            year_range = st.slider(
                "Dataset year",
                int(years.min()),
                int(years.max()),
                (int(years.min()), int(years.max())),
                key=_KEY + "f_year",
            )
    with c_labels:
        st.write("")
        labelled_only = st.toggle("Labelled datasets only", key=_KEY + "f_labels")
    with c_reset:
        st.write("")
        st.button("Reset", on_click=_reset_filters, use_container_width=True)

    with st.expander("More filters"):
        more = [f for f in LIST_FILTERS if not f[2]]
        cols = st.columns(2)
        for i, (label, col, _) in enumerate(more):
            with cols[i % 2]:
                selections[col] = multiselect(label, col)

    for col, chosen in selections.items():
        if chosen:
            wanted = set(chosen)
            mask &= data[col].apply(lambda cell: bool(wanted & set(_values(cell))))
    if year_range:
        lo, hi = year_range
        mask &= data["DATASET_YEAR"].between(lo, hi)
    if labelled_only:
        mask &= data["LABELS"] == "Labelled"
    return mask


# --------------------------------------------------------------------------- #
# Result views
# --------------------------------------------------------------------------- #
def _fmt_count(value, noun):
    if pd.isna(value) or value <= 0:
        return None
    value = int(value)
    return f"{value:,} {noun}{'' if value == 1 else 's'}"


def _dataset_card(row):
    with st.container(border=True):
        c_text, c_links = st.columns([5, 1])
        with c_text:
            year = "" if pd.isna(row["DATASET_YEAR"]) else f" · {int(row['DATASET_YEAR'])}"
            st.markdown(f"#### {row['DATASET_NAME']}<small>{year}</small>", unsafe_allow_html=True)
            tags = [
                row["DATA_TYPE"] if row["DATA_TYPE"] != MISSING else None,
                _fmt_count(row["IMAGE_NUMBER"], "image"),
                _fmt_count(row["VIDEO_NUMBER"], "video"),
                _fmt_count(row["SAMPLE_SIZE"], "participant"),
                {"Labelled": "Labelled", "Unlabelled": "No labels"}.get(row["LABELS"]),
            ]
            details = row["DATA_PLANE"] + row["IMAGE_TYPE"]
            st.markdown(
                badges([t for t in tags if t]) + badges(details, muted=True),
                unsafe_allow_html=True,
            )
            if row["MUSCLE"]:
                st.markdown(f"**Muscles:** {', '.join(row['MUSCLE'])}")
        with c_links:
            if is_url(row.get("DATASET_LINK")):
                st.link_button("Data", row["DATASET_LINK"], use_container_width=True)
            if is_url(row.get("PUBLICATION_LINK")):
                st.link_button("Paper", row["PUBLICATION_LINK"], use_container_width=True)

        with st.expander("Description and details"):
            st.markdown(str(row.get("SHORT_DESCRIPTION") or "No description available."))
            facts = []
            if row["DEVICE"]:
                facts.append(f"**Devices:** {', '.join(row['DEVICE'])}")
            if row["MUSCLE_REGION"]:
                facts.append(f"**Muscle region:** {', '.join(row['MUSCLE_REGION'])}")
            labels = row.get("DATA_LABELS_DESCRIPTION")
            if isinstance(labels, str) and labels.strip() and labels != "None":
                facts.append(f"**Labels:** {labels}")
            authors = row.get("AUTHORS")
            if isinstance(authors, list) and authors:
                facts.append(f"**Authors:** {', '.join(authors)}")
            if row["LICENSE"] != MISSING:
                facts.append(f"**Licence:** {row['LICENSE']}")
            doi = row.get("DOI")
            if isinstance(doi, str) and doi.strip() and doi != "None":
                facts.append(f"**DOI:** [{doi}](https://doi.org/{doi})")
            st.markdown("  \n".join(facts))


def _cards_view(data):
    sort_label = st.selectbox("Sort by", list(SORT_OPTIONS), key=_KEY + "sort")
    col, ascending = SORT_OPTIONS[sort_label]
    ordered = data.sort_values(col, ascending=ascending, na_position="last")
    for _, row in ordered.iterrows():
        _dataset_card(row)


def _table_view(raw):
    st.caption(
        "Sort, filter and group columns directly in the table. "
        "Select rows with the checkboxes to download only those."
    )
    shown = filter_dataframe(clean_dataframe(raw.copy()))
    get_download_button(pd.DataFrame(shown), filename="umud_datasets.csv")


def _charts_view(raw):
    selected = st.multiselect(
        "Charts to display",
        CHART_OPTIONS,
        default=DEFAULT_CHARTS,
        key=_KEY + "charts",
        help="All charts use the datasets matching the filters above. Hover over the marks for details.",
    )
    display_charts(raw, selected)


# --------------------------------------------------------------------------- #
# Page
# --------------------------------------------------------------------------- #
def render_explore_tab():
    """Render the complete Explore Data tab."""
    with st.expander("**📜 Data Usage Agreement**"):
        st.markdown(load_dua())
    accepted = st.checkbox(
        "I have read and accept the Data Usage Agreement.",
        key=_KEY + "dua_accepted",
    )
    if not accepted:
        st.info("Accept the Data Usage Agreement to search and explore the datasets.")
        return

    try:
        records = load_database_records()
    except Exception as exc:  # connection or credentials problem
        st.error(f"The database could not be reached. Please try again later. ({exc})")
        return
    if not records:
        st.warning("No data available in the database.")
        return

    raw = pd.DataFrame(records)
    data = prepare_dataframe(raw)

    st.markdown("##### Filter datasets")
    mask = _filter_controls(data)
    matched, raw_matched = data[mask], raw[mask.values]

    st.markdown(f"**{len(matched)}** of {len(data)} datasets match your filters.")
    if matched.empty:
        st.warning("No datasets match the selected filters. Remove a filter or press **Reset**.")
        return

    tab_cards, tab_table, tab_charts = st.tabs(["🗂️ Datasets", "📋 Table", "📊 Charts"])
    with tab_cards:
        _cards_view(matched)
    with tab_table:
        _table_view(raw_matched)
    with tab_charts:
        _charts_view(raw_matched)
