import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from perf_lab import compare, compare_summaries, summarize
from perf_lab.__main__ import main


class SummaryTests(unittest.TestCase):
    def test_cli_identifies_non_finite_sample_line(self) -> None:
        errors = StringIO()
        with patch("sys.argv", ["perf-lab", "--baseline-file", "-"]), patch(
            "sys.stdin", StringIO("10\nnan\n")
        ), redirect_stderr(errors), self.assertRaises(SystemExit):
            main()
        self.assertIn("line 2 must be finite and non-negative", errors.getvalue())

    def test_cli_reads_baseline_samples_from_stdin(self) -> None:
        output = StringIO()
        with patch("sys.argv", ["perf-lab", "--baseline-file", "-"]), patch(
            "sys.stdin", StringIO("10\n12\n")
        ), redirect_stdout(output):
            main()
        self.assertEqual(json.loads(output.getvalue())["median"], 11)

    def test_cli_rejects_two_stdin_sample_sources(self) -> None:
        errors = StringIO()
        with patch(
            "sys.argv", ["perf-lab", "--baseline-file", "-", "--candidate-file", "-"]
        ), redirect_stderr(errors), self.assertRaises(SystemExit):
            main()
        self.assertIn("cannot both read from stdin", errors.getvalue())

    def test_cli_compares_benchmark_harness_json(self) -> None:
        with TemporaryDirectory() as directory:
            baseline = Path(directory) / "before.json"
            candidate = Path(directory) / "after.json"
            baseline.write_text(
                json.dumps(
                    {"operations_per_sample": 2, "samples_ns_per_operation": [10, 12]}
                ),
                encoding="utf-8",
            )
            candidate.write_text(
                json.dumps(
                    {"operations_per_sample": 4, "samples_ns_per_operation": [9, 11]}
                ),
                encoding="utf-8",
            )
            output = StringIO()
            with patch(
                "sys.argv",
                [
                    "perf-lab", "--baseline-benchmark", str(baseline),
                    "--candidate-benchmark", str(candidate),
                ],
            ), redirect_stdout(output):
                main()

        payload = json.loads(output.getvalue())
        self.assertEqual(payload["baseline"]["median"], 11)
        self.assertEqual(payload["candidate"]["median"], 10)
        self.assertEqual(payload["comparison"]["outcome"], "faster")

    def test_cli_rejects_benchmark_json_without_normalized_samples(self) -> None:
        with TemporaryDirectory() as directory:
            baseline = Path(directory) / "before.json"
            baseline.write_text('{"samples_ns":[10,12]}', encoding="utf-8")
            errors = StringIO()
            with patch(
                "sys.argv", ["perf-lab", "--baseline-benchmark", str(baseline)]
            ), redirect_stderr(errors), self.assertRaises(SystemExit) as exit_context:
                main()

        self.assertEqual(exit_context.exception.code, 2)
        self.assertIn(
            "expected benchmark-harness samples_ns_per_operation",
            errors.getvalue(),
        )

    def test_cli_reads_baseline_and_candidate_files(self) -> None:
        with TemporaryDirectory() as directory:
            baseline = Path(directory) / "before.txt"
            candidate = Path(directory) / "after.txt"
            baseline.write_text("10\n\n12\n", encoding="utf-8")
            candidate.write_text("9\n11\n", encoding="utf-8")
            output = StringIO()
            with patch(
                "sys.argv",
                [
                    "perf-lab", "--baseline-file", str(baseline),
                    "--candidate-file", str(candidate),
                ],
            ), redirect_stdout(output):
                main()

        payload = json.loads(output.getvalue())
        self.assertEqual(payload["baseline"]["count"], 2)
        self.assertEqual(payload["candidate"]["median"], 10)
        self.assertEqual(payload["comparison"]["outcome"], "faster")

    def test_cli_identifies_invalid_file_sample_line(self) -> None:
        with TemporaryDirectory() as directory:
            baseline = Path(directory) / "before.txt"
            baseline.write_text("10\ninvalid\n", encoding="utf-8")
            errors = StringIO()
            with patch(
                "sys.argv", ["perf-lab", "--baseline-file", str(baseline)]
            ), redirect_stderr(errors), self.assertRaises(SystemExit) as exit_context:
                main()

        self.assertEqual(exit_context.exception.code, 2)
        self.assertIn("line 2 is not a numeric sample", errors.getvalue())

    def test_cli_rejects_duplicate_baseline_sources(self) -> None:
        errors = StringIO()
        with patch(
            "sys.argv", ["perf-lab", "1", "--baseline-file", "before.txt"]
        ), redirect_stderr(errors), self.assertRaises(SystemExit) as exit_context:
            main()
        self.assertEqual(exit_context.exception.code, 2)
        self.assertIn("provide one baseline source", errors.getvalue())

    def test_cli_compares_candidate_samples(self) -> None:
        output = StringIO()
        with patch(
            "sys.argv",
            [
                "perf-lab", "10", "10", "--candidate", "12", "12",
                "--practical-threshold", "0.1",
            ],
        ):
            with redirect_stdout(output):
                main()
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["baseline"]["median"], 10)
        self.assertEqual(payload["candidate"]["median"], 12)
        self.assertEqual(payload["comparison"]["outcome"], "slower")
        self.assertEqual(payload["comparison"]["practical_threshold"], 0.1)

    def test_cli_preserves_single_run_output(self) -> None:
        output = StringIO()
        with patch("sys.argv", ["perf-lab", "1", "2"]):
            with redirect_stdout(output):
                main()
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["median"], 1.5)
        self.assertNotIn("comparison", payload)

    def test_cli_reports_uncomparable_zero_baseline(self) -> None:
        errors = StringIO()
        with patch("sys.argv", ["perf-lab", "0", "0", "--candidate", "1", "1"]):
            with redirect_stderr(errors), self.assertRaises(SystemExit) as exit_context:
                main()
        self.assertEqual(exit_context.exception.code, 2)
        self.assertIn("baseline median must be greater than zero", errors.getvalue())

    def test_summarizes_samples(self) -> None:
        result = summarize([4, 1, 3, 2])
        self.assertEqual(result.count, 4)
        self.assertEqual(result.minimum, 1)
        self.assertEqual(result.median, 2.5)
        self.assertEqual(result.mean, 2.5)
        self.assertEqual(result.median_absolute_deviation, 1.0)
        self.assertEqual(result.relative_median_absolute_deviation, 0.4)
        self.assertEqual(result.first_quartile, 1)
        self.assertEqual(result.third_quartile, 3)
        self.assertEqual(result.interquartile_range, 2)
        self.assertEqual(result.relative_interquartile_range, 0.8)
        self.assertEqual(result.p95, 4)
        self.assertEqual(result.maximum, 4)

    def test_rejects_invalid_samples(self) -> None:
        for samples in ([], [-1], [float("inf")], [True], ["1"], [None]):
            with self.subTest(samples=samples), self.assertRaises(ValueError):
                summarize(samples)

    def test_accepts_numeric_samples_without_coercing_text(self) -> None:
        self.assertEqual(summarize([1, 2.5]).median, 1.75)

    def test_compares_medians(self) -> None:
        baseline = summarize([10, 10, 10])
        candidate = summarize([11, 11, 11])
        self.assertAlmostEqual(compare(baseline, candidate), 0.1)

    def test_median_absolute_deviation_resists_outlier(self) -> None:
        result = summarize([10, 10, 11, 11, 1000])
        self.assertEqual(result.median_absolute_deviation, 1)

    def test_relative_dispersion_is_undefined_for_zero_median(self) -> None:
        result = summarize([0, 0, 1])
        self.assertIsNone(result.relative_median_absolute_deviation)
        self.assertIsNone(result.relative_interquartile_range)

    def test_interquartile_range_resists_extreme_sample(self) -> None:
        result = summarize([10, 10, 11, 12, 1000])

        self.assertEqual(result.first_quartile, 10)
        self.assertEqual(result.third_quartile, 12)
        self.assertEqual(result.interquartile_range, 2)

    def test_classifies_practical_median_change(self) -> None:
        baseline = summarize([100, 100, 100, 120])
        slower = compare_summaries(
            baseline, summarize([110, 110, 110, 150]), practical_threshold=0.05
        )
        similar = compare_summaries(
            baseline, summarize([103, 103, 103, 120]), practical_threshold=0.05
        )
        self.assertEqual(slower.baseline_count, 4)
        self.assertEqual(slower.candidate_count, 4)
        self.assertEqual(slower.sample_count_ratio, 1.0)
        self.assertEqual(slower.outcome, "slower")
        self.assertAlmostEqual(slower.relative_change, 0.1)
        self.assertEqual(slower.baseline_p95, 120)
        self.assertEqual(slower.candidate_p95, 150)
        self.assertEqual(slower.p95_absolute_change, 30)
        self.assertAlmostEqual(slower.p95_relative_change, 0.25)
        self.assertEqual(slower.p95_outcome, "slower")
        self.assertEqual(
            slower.baseline_relative_median_absolute_deviation,
            0,
        )
        self.assertEqual(
            slower.candidate_relative_median_absolute_deviation,
            0,
        )
        self.assertEqual(
            slower.relative_median_absolute_deviation_difference,
            0,
        )
        self.assertEqual(similar.outcome, "no_material_change")

    def test_classifies_tail_change_separately_from_median(self) -> None:
        baseline = summarize([100, 100, 100, 120])
        comparison = compare_summaries(
            baseline,
            summarize([102, 102, 102, 150]),
            practical_threshold=0.05,
        )
        self.assertEqual(comparison.outcome, "no_material_change")
        self.assertEqual(comparison.p95_outcome, "slower")

    def test_comparison_reports_sample_count_imbalance(self) -> None:
        comparison = compare_summaries(
            summarize([10, 10]),
            summarize([11, 11, 11]),
        )

        self.assertEqual(comparison.baseline_count, 2)
        self.assertEqual(comparison.candidate_count, 3)
        self.assertEqual(comparison.sample_count_ratio, 1.5)

    def test_comparison_reports_relative_dispersion_difference(self) -> None:
        comparison = compare_summaries(
            summarize([10, 10, 10]),
            summarize([10, 12, 14]),
        )

        self.assertEqual(
            comparison.relative_median_absolute_deviation_difference,
            1 / 6,
        )

    def test_comparison_reports_change_in_central_spread(self) -> None:
        comparison = compare_summaries(
            summarize([10, 10, 11, 12, 1000]),
            summarize([10, 10, 11, 20, 1000]),
        )

        self.assertEqual(comparison.baseline_interquartile_range, 2)
        self.assertEqual(comparison.candidate_interquartile_range, 10)
        self.assertEqual(comparison.interquartile_range_difference, 8)
        self.assertAlmostEqual(
            comparison.relative_interquartile_range_difference, 8 / 11
        )

    def test_relative_iqr_difference_accounts_for_timing_scale(self) -> None:
        comparison = compare_summaries(
            summarize([10, 10, 12, 14]),
            summarize([20, 20, 24, 28]),
        )
        self.assertEqual(comparison.interquartile_range_difference, 2)
        self.assertEqual(comparison.relative_interquartile_range_difference, 0)

    def test_dispersion_difference_is_missing_when_ratio_is_undefined(self) -> None:
        comparison = compare_summaries(
            summarize([1, 1, 1]),
            summarize([0, 0, 0]),
        )

        self.assertIsNone(
            comparison.relative_median_absolute_deviation_difference
        )

    def test_validates_practical_threshold(self) -> None:
        summary = summarize([1])
        with self.assertRaises(ValueError):
            compare_summaries(summary, summary, practical_threshold=-0.1)


if __name__ == "__main__":
    unittest.main()
