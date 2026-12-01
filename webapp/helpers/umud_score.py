"""UMUD Score, the official metric of the UMUD challenge.

``score`` mirrors the Kaggle implementation
(https://www.kaggle.com/code/paulritsche/umud-score). Keep both in sync so that
benchmark and challenge results stay comparable. This module does not depend on
Streamlit; it is used by the webapp and by the submission review tool.
"""

import numpy as np
import pandas as pd

TARGET_COLS = ("pa_deg", "fl_mm", "mt_mm")

# Tolerances (based on literature MDCs) used for score normalization.
TOLERANCES = {"pa_deg": 6.0, "fl_mm": 12.0, "mt_mm": 3.0}

WEIGHTS = {"pa_deg": 1.0, "fl_mm": 1.0, "mt_mm": 1.0}

# Tiny coefficients for deterministic tie-breaking by MedAE, then RMSE.
EPS_SECONDARY = 1e-6
EPS_TERTIARY = 1e-9

# Benchmark reference columns -> UMUD Score target columns.
REFERENCE_COLS = {"AVG_PA": "pa_deg", "AVG_FL": "fl_mm", "AVG_MT": "mt_mm"}


class ParticipantVisibleError(Exception):
    """Raised when a submission cannot be scored."""


def score(
    solution: pd.DataFrame,
    submission: pd.DataFrame,
    row_id_column_name: str = "image_id",
) -> float:
    """
    Compute the UMUD Score. Lower values are better.

    The score is the weighted mean over PA, FL and MT of MAE / tolerance. The
    equivalent means of normalized MedAE (x 1e-6) and normalized RMSE (x 1e-9)
    are added as tie-breakers. Every image contributes equally.

    Parameters
    ----------
    solution : pandas.DataFrame
        Reference values with the id column, ``pa_deg``, ``fl_mm``, ``mt_mm``.
    submission : pandas.DataFrame
        Unrounded predictions with the same columns as ``solution``.
    row_id_column_name : str
        Name of the column used to align both tables.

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

    for col in TARGET_COLS:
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

    for col in TARGET_COLS:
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
    weight_sum = float(sum(WEIGHTS[c] for c in TARGET_COLS))

    for col in TARGET_COLS:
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
) -> pd.DataFrame:
    """
    Add the UMUD Score of one image submission to its one-row summary.

    A submission that cannot be scored gets NaN and the reason, instead of a
    score on a subset of images that would not be comparable to other models.

    Parameters
    ----------
    summary_df : pandas.DataFrame
        One-row summary of the submission.
    submission_df : pandas.DataFrame
        Unrounded predictions of the submission.
    benchmark_df : pandas.DataFrame
        Image benchmark with expert reference values.

    Returns
    -------
    pandas.DataFrame
        Copy of ``summary_df`` with the columns ``UMUD Score``,
        ``Images Predicted`` and ``UMUD Score Note``.
    """
    solution_df = benchmark_df.rename(columns=REFERENCE_COLS)[
        ["image_id", *TARGET_COLS]
    ]

    # Images with a prediction for all three targets.
    complete_df = submission_df.reindex(columns=["image_id", *TARGET_COLS]).dropna()
    n_predicted = solution_df["image_id"].isin(complete_df["image_id"]).sum()

    try:
        umud_score, note = score(solution_df, submission_df), ""
    except ParticipantVisibleError as error:
        umud_score, note = np.nan, f"Not scored: {error}"

    return summary_df.assign(
        **{
            "UMUD Score": umud_score,
            "Images Predicted": f"{n_predicted}/{len(solution_df)}",
            "UMUD Score Note": note,
        }
    )


def build_umud_score_ranking(summary_df: pd.DataFrame) -> pd.DataFrame:
    """
    Rank models by UMUD Score. Models without a score are listed last, unranked.

    Parameters
    ----------
    summary_df : pandas.DataFrame
        Global image summary with unrounded ``UMUD Score`` values, as rounding
        would remove the tie-breakers.

    Returns
    -------
    pandas.DataFrame
        Ranking table for display.
    """
    ranking_df = (
        summary_df[["Model", "UMUD Score", "Images Predicted", "UMUD Score Note"]]
        .rename(columns={"UMUD Score Note": "Note"})
        .astype({"UMUD Score": float})
        .sort_values("UMUD Score", na_position="last")
        .reset_index(drop=True)
    )
    rank = ranking_df["UMUD Score"].rank(method="min").astype("Int64")
    ranking_df.insert(0, "Rank", rank)

    return ranking_df
