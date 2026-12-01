"""UMUD Score, the official metric of the UMUD challenge.

``score`` mirrors the Kaggle implementation
(https://www.kaggle.com/code/paulritsche/umud-score). Keep both in sync so that
benchmark and challenge results stay comparable. This module does not depend on
Streamlit; it is used by the webapp and by the submission review tool.

The video benchmark has no muscle thickness. It uses a variant of the score
that averages FL and PA only and is not comparable to the official score.
"""

from typing import Dict, NamedTuple, Sequence

import numpy as np
import pandas as pd

TARGET_COLS = ("pa_deg", "fl_mm", "mt_mm")

# Tolerances (based on literature MDCs) used for score normalization, very conservative.
TOLERANCES = {"pa_deg": 6.0, "fl_mm": 12.0, "mt_mm": 3.0}

WEIGHTS = {"pa_deg": 1.0, "fl_mm": 1.0, "mt_mm": 1.0}

# Tiny coefficients for deterministic tie-breaking by MedAE, then RMSE.
EPS_SECONDARY = 1e-6
EPS_TERTIARY = 1e-9


class BenchmarkSpec(NamedTuple):
    """Describe how the UMUD Score is applied to a benchmark."""

    row_id: str
    reference_cols: Dict[str, str]  # benchmark column -> score target column
    score_col: str
    count_col: str


# Official UMUD Score
IMAGE_BENCHMARK = BenchmarkSpec(
    row_id="image_id",
    reference_cols={"AVG_PA": "pa_deg", "AVG_FL": "fl_mm", "AVG_MT": "mt_mm"},
    score_col="UMUD Score",
    count_col="Images Predicted",
)

# Variant without muscle thickness
VIDEO_BENCHMARK = BenchmarkSpec(
    row_id="frame",
    reference_cols={"mean_pa": "pa_deg", "mean_fl": "fl_mm"},
    score_col="UMUD Score (FL + PA)",
    count_col="Frames Predicted",
)


class ParticipantVisibleError(Exception):
    """Raised when a submission cannot be scored."""


def score(
    solution: pd.DataFrame,
    submission: pd.DataFrame,
    row_id_column_name: str = "image_id",
    target_cols: Sequence[str] = TARGET_COLS,
) -> float:
    """
    Compute the UMUD Score. Lower values are better.

    The score is the weighted mean over the targets of MAE / tolerance. The
    equivalent means of normalized MedAE (x 1e-6) and normalized RMSE (x 1e-9)
    are added as tie-breakers. Every row contributes equally.

    Parameters
    ----------
    solution : pandas.DataFrame
        Reference values with the id column and all target columns.
    submission : pandas.DataFrame
        Unrounded predictions with the same columns as ``solution``.
    row_id_column_name : str
        Name of the column used to align both tables.
    target_cols : sequence of str
        Targets to score. Only the default (PA, FL and MT) is the official
        UMUD Score.

    Returns
    -------
    float
        The UMUD Score.

    Raises
    ------
    ParticipantVisibleError
        If columns or rows are missing, ids are duplicated, or predictions are
        non-numeric, NaN or infinite.
    """
    if row_id_column_name not in solution.columns:
        raise ParticipantVisibleError(
            f"Solution is missing id column '{row_id_column_name}'."
        )
    if row_id_column_name not in submission.columns:
        raise ParticipantVisibleError(
            f"Submission must include id column '{row_id_column_name}'."
        )

    for col in target_cols:
        if col not in solution.columns:
            raise ParticipantVisibleError(
                f"Solution is missing ground-truth column '{col}'."
            )
        if col not in submission.columns:
            raise ParticipantVisibleError(
                f"Submission is missing required prediction column '{col}'."
            )

    if solution[row_id_column_name].duplicated().any():
        raise ParticipantVisibleError(
            f"Duplicate ids found in solution column '{row_id_column_name}'."
        )
    if submission[row_id_column_name].duplicated().any():
        raise ParticipantVisibleError(
            f"Duplicate ids found in submission column '{row_id_column_name}'."
        )

    merged = solution.merge(
        submission,
        on=row_id_column_name,
        how="inner",
        suffixes=("_true", "_pred"),
    )

    if len(merged) != len(solution):
        missing = len(solution) - len(merged)
        raise ParticipantVisibleError(
            f"Submission is missing {missing} required row ids."
        )

    for col in target_cols:
        pred_col = f"{col}_pred"
        merged[pred_col] = pd.to_numeric(merged[pred_col], errors="coerce")
        if merged[pred_col].isna().any():
            raise ParticipantVisibleError(
                f"Column '{col}' must be numeric and contain no NaN values."
            )
        if np.isinf(merged[pred_col].to_numpy()).any():
            raise ParticipantVisibleError(f"Column '{col}' contains infinite values.")

    primary = 0.0
    secondary = 0.0
    tertiary = 0.0
    weight_sum = float(sum(WEIGHTS[c] for c in target_cols))

    for col in target_cols:
        y_true = merged[f"{col}_true"].to_numpy(dtype=float)
        y_pred = merged[f"{col}_pred"].to_numpy(dtype=float)
        error = y_pred - y_true

        tau = float(TOLERANCES[col])
        weight = float(WEIGHTS[col])

        if not np.isfinite(tau) or tau <= 0:
            raise ParticipantVisibleError(
                f"Tolerance for '{col}' must be a positive finite number."
            )

        primary += weight * (float(np.mean(np.abs(error))) / tau)
        secondary += weight * (float(np.median(np.abs(error))) / tau)
        tertiary += weight * (float(np.sqrt(np.mean(error**2))) / tau)

    primary /= weight_sum
    secondary /= weight_sum
    tertiary /= weight_sum

    return float(primary + EPS_SECONDARY * secondary + EPS_TERTIARY * tertiary)


def add_umud_score(
    summary_df: pd.DataFrame,
    submission_df: pd.DataFrame,
    benchmark_df: pd.DataFrame,
    spec: BenchmarkSpec = IMAGE_BENCHMARK,
) -> pd.DataFrame:
    """
    Add the UMUD Score of one submission to its one-row summary.

    A submission that cannot be scored gets NaN and the reason, instead of a
    score on a subset of rows that would not be comparable to other models.

    Parameters
    ----------
    summary_df : pandas.DataFrame
        One-row summary of the submission.
    submission_df : pandas.DataFrame
        Unrounded predictions of the submission.
    benchmark_df : pandas.DataFrame
        Benchmark with expert reference values.
    spec : BenchmarkSpec
        Benchmark the submission belongs to.

    Returns
    -------
    pandas.DataFrame
        Copy of ``summary_df`` with the score and count columns of ``spec``
        and ``UMUD Score Note``.
    """
    target_cols = list(spec.reference_cols.values())
    columns = [spec.row_id, *target_cols]
    solution_df = benchmark_df.rename(columns=spec.reference_cols)[columns]

    # Benchmark rows with a prediction for all targets.
    complete_df = submission_df.reindex(columns=columns).dropna()
    n_predicted = solution_df[spec.row_id].isin(complete_df[spec.row_id]).sum()

    try:
        umud_score = score(solution_df, submission_df, spec.row_id, target_cols)
        note = ""
    except ParticipantVisibleError as error:
        umud_score, note = np.nan, f"Not scored: {error}"

    return summary_df.assign(
        **{
            spec.score_col: umud_score,
            spec.count_col: f"{n_predicted}/{len(solution_df)}",
            "UMUD Score Note": note,
        }
    )


def build_umud_score_ranking(
    summary_df: pd.DataFrame,
    spec: BenchmarkSpec = IMAGE_BENCHMARK,
) -> pd.DataFrame:
    """
    Rank models by UMUD Score. Models without a score are listed last, unranked.

    Parameters
    ----------
    summary_df : pandas.DataFrame
        Global summary with unrounded scores, as rounding would remove the
        tie-breakers.
    spec : BenchmarkSpec
        Benchmark the summary belongs to.

    Returns
    -------
    pandas.DataFrame
        Ranking table for display.
    """
    ranking_df = (
        summary_df[["Model", spec.score_col, spec.count_col, "UMUD Score Note"]]
        .rename(columns={"UMUD Score Note": "Note"})
        .astype({spec.score_col: float})
        .sort_values(spec.score_col, na_position="last")
        .reset_index(drop=True)
    )
    rank = ranking_df[spec.score_col].rank(method="min").astype("Int64")
    ranking_df.insert(0, "Rank", rank)

    return ranking_df
