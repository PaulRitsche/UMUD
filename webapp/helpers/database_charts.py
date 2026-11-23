"""
Interactive charts for the Database tab.

All charts are built with Altair (bundled with Streamlit) and operate on the
dataframe returned by the AgGrid table, so they follow the user's filters.
The raw database records are normalised first, because ``clean_dataframe``
turns list and boolean columns into strings (e.g. ``"['Soleus']"``, ``"None"``).
"""

import ast

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

# Chart options shown in the Database tab (order = display order).
CHART_OPTIONS = [
    "Summary",
    "Muscle Coverage",
    "Muscle × Attribute Heatmap",
    "Dataset Publishing Year",
    "Dataset Size vs. Participants",
    "Participant Demographics",
    "Devices & Licences",
]
DEFAULT_CHARTS = ["Summary", "Muscle Coverage", "Muscle × Attribute Heatmap"]

LIST_COLUMNS = [
    "MUSCLE",
    "MUSCLE_REGION",
    "DEVICE",
    "TRANSDUCER",
    "DATA_PLANE",
    "IMAGE_TYPE",
    "FILE_TYPE",
]
NUMERIC_COLUMNS = [
    "IMAGE_NUMBER",
    "VIDEO_NUMBER",
    "SAMPLE_SIZE",
    "PARTICIPANT_AGE",
    "PARTICIPANT_HEIGHT",
    "PARTICIPANT_BODYMASS",
    "SCANNING_FREQUENCY",
    "SAMPLING_RATE",
    "DATASET_YEAR",
]
MISSING = "Not reported"

# Validated categorical palette (fixed order) and single-hue sequential ramp.
SERIES = ["#00756C", "#00fad9", "#3f4446"]
PRIMARY = SERIES[0]
SEQUENTIAL = ["#dbe8f8", "#00756C", "#002C28"]
DATA_TYPE_ORDER = ["Image", "Video", "Volume"]

# Columns that can be crossed with muscles in the heatmap.
HEATMAP_ATTRIBUTES = {
    "Data plane": "DATA_PLANE",
    "Image type": "IMAGE_TYPE",
    "Data type": "DATA_TYPE",
    "Labels available": "LABELS",
    "Muscle region": "MUSCLE_REGION",
    "Device": "DEVICE",
}

_EMPTY_TOKENS = {"", "none", "nan", "null", "[]"}


# --------------------------------------------------------------------------- #
# Data preparation
# --------------------------------------------------------------------------- #
def _parse_list(value):
    """Return ``value`` as a clean list of strings."""
    if isinstance(value, (list, tuple, np.ndarray)):
        items = list(value)
    elif value is None or (isinstance(value, float) and np.isnan(value)):
        return []
    else:
        text = str(value).strip()
        if text.lower() in _EMPTY_TOKENS:
            return []
        if text.startswith("["):
            try:
                items = list(ast.literal_eval(text))
            except (ValueError, SyntaxError):
                items = [t.strip(" '\"") for t in text.strip("[]").split(",")]
        else:
            items = [text]
    return [str(i).strip() for i in items if str(i).strip().lower() not in _EMPTY_TOKENS]


def _parse_text(value):
    """Return a cleaned scalar string, or ``MISSING``."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return MISSING
    text = str(value).strip()
    return MISSING if text.lower() in _EMPTY_TOKENS else text


def _parse_labels(value):
    text = _parse_text(value).lower()
    if text == "true":
        return "Labelled"
    if text == "false":
        return "Unlabelled"
    return MISSING


def prepare_dataframe(df):
    """
    Normalise raw database records for charting.

    Parameters
    ----------
    df : pandas.DataFrame
        Records as returned by the AgGrid table (possibly stringified).

    Returns
    -------
    pandas.DataFrame
        One row per dataset with list columns as lists, numeric columns as
        floats and a few derived columns (``LABELS``, ``N_MUSCLES``,
        ``N_FILES``).
    """
    data = pd.DataFrame(df).copy().reset_index(drop=True)

    for col in LIST_COLUMNS:
        data[col] = data[col].apply(_parse_list) if col in data else [[]] * len(data)

    for col in NUMERIC_COLUMNS:
        if col in data:
            data[col] = pd.to_numeric(
                data[col].apply(lambda v: np.nan if _parse_text(v) == MISSING else v),
                errors="coerce",
            )
        else:
            data[col] = np.nan

    for col in ["DATASET_NAME", "DATA_TYPE", "PARTICIPANT_SEX", "LICENSE"]:
        data[col] = data[col].apply(_parse_text) if col in data else MISSING

    data["LABELS"] = (
        data["DATA_LABELS"].apply(_parse_labels) if "DATA_LABELS" in data else MISSING
    )
    data["N_MUSCLES"] = data["MUSCLE"].apply(len)
    data["N_FILES"] = data[["IMAGE_NUMBER", "VIDEO_NUMBER"]].sum(axis=1, min_count=1)
    return data


def _explode(data, col):
    """Explode a list column, keeping datasets without values as ``MISSING``."""
    out = data.copy()
    out[col] = out[col].apply(lambda v: v if isinstance(v, list) and v else [MISSING])
    return out.explode(col)


def _as_list_col(data, col):
    """Return ``data`` with ``col`` as a list column (wraps scalar columns)."""
    if col in LIST_COLUMNS:
        return data
    out = data.copy()
    out[col] = out[col].apply(lambda v: [v])
    return out


def _dataset_names(series):
    names = sorted(set(series))
    return ", ".join(names)


def _fmt_int(value):
    return "–" if pd.isna(value) else f"{int(value):,}"


def _rows_height(n_rows, row=28, extra=80):
    """Chart height for ``n_rows`` discrete rows plus room for the x axis."""
    return int(n_rows * row + extra)


def _show(chart):
    # ``width="stretch"`` replaces ``use_container_width`` in newer Streamlit
    # versions; fall back for the pinned deployment version.
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        st.altair_chart(chart, use_container_width=True)


# --------------------------------------------------------------------------- #
# Individual charts
# --------------------------------------------------------------------------- #
def chart_summary(data):
    """Headline numbers for the current selection."""
    n_labelled = (data["LABELS"] == "Labelled").sum()
    muscles = {m for ms in data["MUSCLE"] for m in ms}

    row1 = st.columns(3)
    row1[0].metric("Datasets", f"{len(data):,}")
    row1[1].metric("Images", _fmt_int(data["IMAGE_NUMBER"].sum(min_count=1)))
    row1[2].metric("Videos", _fmt_int(data["VIDEO_NUMBER"].sum(min_count=1)))
    row2 = st.columns(3)
    row2[0].metric(
        "Participants",
        _fmt_int(data["SAMPLE_SIZE"].sum(min_count=1)),
        help="Sum of the reported sample sizes of all selected datasets.",
    )
    row2[1].metric("Distinct muscles", f"{len(muscles):,}")
    row2[2].metric(
        "Labelled datasets",
        f"{n_labelled / len(data):.0%}" if len(data) else "–",
        help="Share of datasets that provide labels/annotations.",
    )


def chart_muscle_coverage(data):
    """Horizontal bars: datasets / images / videos per muscle."""
    measure = st.radio(
        "Count by",
        ["Datasets", "Images", "Videos"],
        horizontal=True,
        key="db_chart_muscle_measure",
    )
    exploded = _explode(data, "MUSCLE")
    grouped = exploded.groupby("MUSCLE").agg(
        Datasets=("DATASET_NAME", "nunique"),
        Images=("IMAGE_NUMBER", lambda s: s.sum(min_count=1)),
        Videos=("VIDEO_NUMBER", lambda s: s.sum(min_count=1)),
        Names=("DATASET_NAME", _dataset_names),
    )
    grouped = grouped.fillna(0).reset_index()
    grouped = grouped[grouped[measure] > 0]
    if grouped.empty:
        st.info(f"No {measure.lower()} reported for the selected datasets.")
        return

    chart = (
        alt.Chart(grouped)
        .mark_bar(color=PRIMARY, cornerRadiusEnd=4)
        .encode(
            x=alt.X(f"{measure}:Q", title=f"Number of {measure.lower()}", axis=alt.Axis(tickMinStep=1)),
            y=alt.Y("MUSCLE:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
            tooltip=[
                alt.Tooltip("MUSCLE:N", title="Muscle"),
                alt.Tooltip("Datasets:Q"),
                alt.Tooltip("Images:Q", format=","),
                alt.Tooltip("Videos:Q", format=","),
                alt.Tooltip("Names:N", title="Datasets"),
            ],
        )
        .properties(height=_rows_height(len(grouped)))
    )
    _show(chart)
    if measure != "Datasets":
        st.caption(
            f"{measure} of a dataset are attributed to every muscle it contains, "
            "so the bars can add up to more than the database total."
        )


def chart_muscle_heatmap(data):
    """Muscle × attribute matrix of dataset counts."""
    label = st.selectbox(
        "Cross muscles with",
        list(HEATMAP_ATTRIBUTES),
        key="db_chart_heatmap_attribute",
    )
    col = HEATMAP_ATTRIBUTES[label]
    exploded = _explode(_explode(_as_list_col(data, col), col), "MUSCLE")
    grouped = (
        exploded.groupby(["MUSCLE", col])
        .agg(Datasets=("DATASET_NAME", "nunique"), Names=("DATASET_NAME", _dataset_names))
        .reset_index()
    )
    if grouped.empty:
        st.info("No data for the selected datasets.")
        return

    muscle_order = (
        grouped.groupby("MUSCLE")["Datasets"].sum().sort_values(ascending=False).index.tolist()
    )
    base = alt.Chart(grouped).encode(
        x=alt.X(f"{col}:N", title=label, axis=alt.Axis(labelAngle=-30, labelLimit=180)),
        y=alt.Y("MUSCLE:N", sort=muscle_order, title=None, axis=alt.Axis(labelLimit=220)),
    )
    max_count = int(grouped["Datasets"].max())
    cells = base.mark_rect(cornerRadius=3, stroke="white", strokeWidth=2).encode(
        color=alt.Color(
            "Datasets:Q",
            scale=alt.Scale(range=SEQUENTIAL, domain=[0, max_count]),
            legend=alt.Legend(title="Datasets", tickMinStep=1),
        ),
        tooltip=[
            alt.Tooltip("MUSCLE:N", title="Muscle"),
            alt.Tooltip(f"{col}:N", title=label),
            alt.Tooltip("Datasets:Q"),
            alt.Tooltip("Names:N", title="Dataset names"),
        ],
    )
    text = base.mark_text(fontSize=11).encode(
        text="Datasets:Q",
        color=alt.condition(
            alt.datum.Datasets > max_count / 2, alt.value("white"), alt.value("#0b0b0b")
        ),
    )
    _show((cells + text).properties(height=_rows_height(len(muscle_order), row=30, extra=120)))
    st.caption(
        "Each cell counts the datasets that contain the muscle and the attribute. "
        "Empty cells mean no such data exists in the current selection."
    )


def chart_database_publishing_year(data):
    """Cumulative datasets or images per dataset year."""
    measure = st.radio(
        "Show cumulative",
        ["Datasets", "Images"],
        horizontal=True,
        key="db_chart_publishing_year_measure",
    )
    years = data.dropna(subset=["DATASET_YEAR"])
    if years.empty:
        st.info("No dataset years reported for the selected datasets.")
        return

    per_year = (
        years.groupby("DATASET_YEAR")
        .agg(
            New=("DATASET_NAME", "nunique"),
            NewImages=("IMAGE_NUMBER", lambda s: s.sum(min_count=1)),
            Names=("DATASET_NAME", _dataset_names),
        )
        .fillna(0)
        .sort_index()
    )
    per_year["Datasets"] = per_year["New"].cumsum()
    per_year["Images"] = per_year["NewImages"].cumsum()
    per_year = per_year.reset_index()

    base = alt.Chart(per_year).encode(
        x=alt.X("DATASET_YEAR:Q", title="Dataset year", axis=alt.Axis(format="d", tickMinStep=1)),
        y=alt.Y(f"{measure}:Q", title=f"Cumulative {measure.lower()}"),
    )
    line = base.mark_line(color=PRIMARY, strokeWidth=2)
    points = base.mark_circle(color=PRIMARY, size=90, opacity=1).encode(
        tooltip=[
            alt.Tooltip("DATASET_YEAR:Q", title="Year", format="d"),
            alt.Tooltip(f"{measure}:Q", title=f"Cumulative {measure.lower()}", format=","),
            alt.Tooltip("New:Q", title="New datasets"),
            alt.Tooltip("NewImages:Q", title="New images", format=","),
            alt.Tooltip("Names:N", title="Added"),
        ]
    )
    _show((line + points).properties(height=280))


def chart_size_vs_participants(data):
    """Scatter of number of files against sample size."""
    points = data.dropna(subset=["SAMPLE_SIZE", "N_FILES"])
    points = points[(points["SAMPLE_SIZE"] > 0) & (points["N_FILES"] > 0)]
    if points.empty:
        st.info("No datasets with both a sample size and a file count.")
        return

    types = [t for t in DATA_TYPE_ORDER if t in set(points["DATA_TYPE"])]
    types += sorted(set(points["DATA_TYPE"]) - set(types))
    chart = (
        alt.Chart(points)
        .mark_circle(opacity=0.85, stroke="white", strokeWidth=2)
        .encode(
            x=alt.X("SAMPLE_SIZE:Q", title="Participants (log scale)", scale=alt.Scale(type="log")),
            y=alt.Y("N_FILES:Q", title="Images + videos (log scale)", scale=alt.Scale(type="log")),
            color=alt.Color(
                "DATA_TYPE:N",
                title="Data type",
                scale=alt.Scale(domain=types, range=(SERIES * 3)[: len(types)]),
                legend=alt.Legend(orient="bottom"),
            ),
            size=alt.Size(
                "N_MUSCLES:Q",
                title="Muscles",
                scale=alt.Scale(range=[80, 600], zero=False),
                legend=alt.Legend(orient="bottom", tickMinStep=1),
            ),
            tooltip=[
                alt.Tooltip("DATASET_NAME:N", title="Dataset"),
                alt.Tooltip("DATA_TYPE:N", title="Data type"),
                alt.Tooltip("SAMPLE_SIZE:Q", title="Participants", format=","),
                alt.Tooltip("IMAGE_NUMBER:Q", title="Images", format=","),
                alt.Tooltip("VIDEO_NUMBER:Q", title="Videos", format=","),
                alt.Tooltip("N_MUSCLES:Q", title="Muscles"),
            ],
        )
        .properties(height=360)
    )
    _show(chart)
    skipped = len(data) - len(points)
    if skipped:
        st.caption(
            f"{skipped} dataset(s) without a reported sample size or file count "
            "(e.g. 3D volumes) are not shown."
        )


def chart_demographics(data):
    """Participant age per dataset and sex composition."""
    st.markdown("**Participant age per dataset**")
    ages = data.dropna(subset=["PARTICIPANT_AGE"])
    if ages.empty:
        st.info("No participant ages reported for the selected datasets.")
    else:
        chart = (
            alt.Chart(ages)
            .mark_circle(color=PRIMARY, opacity=1, stroke="white", strokeWidth=2)
            .encode(
                x=alt.X("PARTICIPANT_AGE:Q", title="Age (years)", scale=alt.Scale(zero=False, padding=10)),
                y=alt.Y("DATASET_NAME:N", sort="x", title=None, axis=alt.Axis(labelLimit=260)),
                size=alt.Size(
                    "SAMPLE_SIZE:Q",
                    title="Participants",
                    scale=alt.Scale(range=[60, 500], zero=False),
                    legend=alt.Legend(orient="bottom"),
                ),
                tooltip=[
                    alt.Tooltip("DATASET_NAME:N", title="Dataset"),
                    alt.Tooltip("PARTICIPANT_AGE:Q", title="Age (years)"),
                    alt.Tooltip("SAMPLE_SIZE:Q", title="Participants", format=","),
                    alt.Tooltip("PARTICIPANT_SEX:N", title="Sex"),
                ],
            )
            .properties(height=_rows_height(len(ages)))
        )
        _show(chart)
        missing = len(data) - len(ages)
        st.caption(
            "Age is the representative (usually mean) age reported for a dataset."
            + (f" {missing} dataset(s) do not report age." if missing else "")
        )

    st.markdown("**Participant sex**")
    sex = (
        data.groupby("PARTICIPANT_SEX")
        .agg(Datasets=("DATASET_NAME", "nunique"), Names=("DATASET_NAME", _dataset_names))
        .reset_index()
    )
    _show(_category_bars(sex, "PARTICIPANT_SEX", "Sex"))


def _category_bars(grouped, col, title):
    return (
        alt.Chart(grouped)
        .mark_bar(color=PRIMARY, cornerRadiusEnd=4)
        .encode(
            x=alt.X("Datasets:Q", title="Number of datasets", axis=alt.Axis(tickMinStep=1)),
            y=alt.Y(f"{col}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
            tooltip=[
                alt.Tooltip(f"{col}:N", title=title),
                alt.Tooltip("Datasets:Q"),
                alt.Tooltip("Names:N", title="Dataset names"),
            ],
        )
        .properties(height=_rows_height(len(grouped)))
    )


def chart_devices_licences(data):
    """Datasets per ultrasound device and per licence."""
    st.markdown("**Ultrasound devices**")
    devices = (
        _explode(data, "DEVICE")
        .groupby("DEVICE")
        .agg(Datasets=("DATASET_NAME", "nunique"), Names=("DATASET_NAME", _dataset_names))
        .reset_index()
    )
    _show(_category_bars(devices, "DEVICE", "Device"))

    st.markdown("**Licences**")
    licences = (
        data.groupby("LICENSE")
        .agg(Datasets=("DATASET_NAME", "nunique"), Names=("DATASET_NAME", _dataset_names))
        .reset_index()
    )
    _show(_category_bars(licences, "LICENSE", "Licence"))
    st.caption("Always check the licence of a dataset before reusing it.")


CHARTS = {
    "Summary": chart_summary,
    "Muscle Coverage": chart_muscle_coverage,
    "Muscle × Attribute Heatmap": chart_muscle_heatmap,
    "Dataset Publishing Year": chart_database_publishing_year,
    "Dataset Size vs. Participants": chart_size_vs_participants,
    "Participant Demographics": chart_demographics,
    "Devices & Licences": chart_devices_licences,
}


def display_charts(df, selected_plots):
    """
    Display the selected Database tab charts.

    Parameters
    ----------
    df : pandas.DataFrame
        Dataset records (typically the filtered AgGrid table).
    selected_plots : list of str
        Chart names from ``CHART_OPTIONS``.
    """
    if df is None or len(df) == 0:
        st.info("No datasets match the current filters.")
        return

    data = prepare_dataframe(df)
    for name in [c for c in CHART_OPTIONS if c in selected_plots]:
        st.markdown(f"###### {name}")
        CHARTS[name](data)
