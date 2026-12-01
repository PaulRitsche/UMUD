import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

# Import the helper directly: importing the webapp package starts the whole app.
sys.path.append(str(Path(__file__).parents[1] / "webapp"))

from helpers.umud_score import (  # noqa: E402
    VIDEO_BENCHMARK,
    ParticipantVisibleError,
    add_umud_score,
    build_umud_score_ranking,
    score,
)


class TestUmudScore(unittest.TestCase):

    def setUp(self):
        # Self-test data of the Kaggle implementation
        self.solution = pd.DataFrame(
            {
                "image_id": [1, 2, 3, 4],
                "pa_deg": [10.0, 20.0, 30.0, 25.0],
                "fl_mm": [50.0, 60.0, 55.0, 70.0],
                "mt_mm": [15.0, 16.0, 17.0, 18.0],
            }
        )
        self.submission = pd.DataFrame(
            {
                "image_id": [1, 2, 3, 4],
                "pa_deg": [11.0, 19.5, 29.0, 26.0],
                "fl_mm": [49.0, 62.0, 54.0, 69.0],
                "mt_mm": [15.2, 15.8, 16.5, 18.1],
            }
        )
        self.benchmark = self.solution.rename(
            columns={"pa_deg": "AVG_PA", "fl_mm": "AVG_FL", "mt_mm": "AVG_MT"}
        )

    def test_score_matches_hand_calculation(self):
        primary = (0.875 / 6 + 1.25 / 12 + 0.25 / 3) / 3
        secondary = (1.0 / 6 + 1.0 / 12 + 0.2 / 3) / 3
        tertiary = (
            np.sqrt(3.25 / 4) / 6 + np.sqrt(7 / 4) / 12 + np.sqrt(0.34 / 4) / 3
        ) / 3
        expected = primary + 1e-6 * secondary + 1e-9 * tertiary

        self.assertAlmostEqual(
            score(self.solution, self.submission), expected, places=14
        )

    def test_score_does_not_depend_on_row_order(self):
        self.assertAlmostEqual(
            score(self.solution, self.submission.iloc[::-1]),
            score(self.solution, self.submission),
            places=14,
        )

    def test_score_rejects_invalid_submissions(self):
        nan = self.submission.copy()
        nan.loc[0, "fl_mm"] = np.nan
        inf = self.submission.copy()
        inf.loc[0, "fl_mm"] = np.inf
        invalid = {
            "missing row": self.submission.iloc[:3],
            "missing column": self.submission.drop(columns="mt_mm"),
            "duplicate id": pd.concat([self.submission, self.submission.iloc[:1]]),
            "nan": nan,
            "inf": inf,
        }
        for name, submission in invalid.items():
            with self.subTest(name):
                with self.assertRaises(ParticipantVisibleError):
                    score(self.solution, submission)

    def test_incomplete_submission_is_listed_but_not_ranked(self):
        rows = [
            add_umud_score(
                pd.DataFrame({"Model": [name]}), submission, self.benchmark
            )
            for name, submission in [
                ("incomplete", self.submission.iloc[:3]),
                ("complete", self.submission),
            ]
        ]
        ranking = build_umud_score_ranking(pd.concat(rows, ignore_index=True))

        self.assertEqual(list(ranking["Model"]), ["complete", "incomplete"])
        self.assertEqual(ranking.loc[0, "Rank"], 1)
        self.assertEqual(
            ranking.loc[0, "UMUD Score"], score(self.solution, self.submission)
        )
        self.assertTrue(pd.isna(ranking.loc[1, "Rank"]))
        self.assertTrue(pd.isna(ranking.loc[1, "UMUD Score"]))
        self.assertEqual(list(ranking["Images Predicted"]), ["4/4", "3/4"])
        self.assertIn("missing 1 required", ranking.loc[1, "Note"])

    def test_video_score_uses_fl_and_pa_only(self):
        benchmark = self.solution.rename(
            columns={"image_id": "frame", "pa_deg": "mean_pa", "fl_mm": "mean_fl"}
        ).drop(columns="mt_mm")
        submission = self.submission.rename(columns={"image_id": "frame"}).drop(
            columns="mt_mm"
        )
        # Frames without a reference value are ignored
        extra = pd.DataFrame({"frame": [5], "pa_deg": [99.0], "fl_mm": [99.0]})
        submission = pd.concat([submission, extra], ignore_index=True)

        primary = (0.875 / 6 + 1.25 / 12) / 2
        secondary = (1.0 / 6 + 1.0 / 12) / 2
        tertiary = (np.sqrt(3.25 / 4) / 6 + np.sqrt(7 / 4) / 12) / 2
        expected = primary + 1e-6 * secondary + 1e-9 * tertiary

        summary = add_umud_score(
            pd.DataFrame({"Model": ["model"]}), submission, benchmark, VIDEO_BENCHMARK
        )
        ranking = build_umud_score_ranking(summary, VIDEO_BENCHMARK)

        self.assertNotIn("UMUD Score", ranking.columns)
        self.assertAlmostEqual(
            ranking.loc[0, "UMUD Score (FL + PA)"], expected, places=14
        )
        self.assertEqual(ranking.loc[0, "Frames Predicted"], "4/4")

    def test_ranking_without_models(self):
        columns = ["Model", "UMUD Score", "Images Predicted", "UMUD Score Note"]
        self.assertTrue(build_umud_score_ranking(pd.DataFrame(columns=columns)).empty)


if __name__ == "__main__":
    unittest.main()
