import argparse
from dataclasses import asdict
import json
from math import isfinite
from pathlib import Path
import sys

from .stats import compare_summaries, summarize


def _read_samples(path: Path) -> list[float]:
    samples = []
    source = sys.stdin if path == Path("-") else path.open(encoding="utf-8")
    try:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                value = float(line.strip())
            except ValueError as error:
                raise ValueError(
                    f"{path}: line {line_number} is not a numeric sample"
                ) from error
            if not isfinite(value) or value < 0:
                raise ValueError(
                    f"{path}: line {line_number} must be finite and non-negative"
                )
            samples.append(value)
    finally:
        if source is not sys.stdin:
            source.close()
    return samples


def _read_benchmark_samples(path: Path) -> list[float]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(
        payload.get("samples_ns_per_operation"), list
    ):
        raise ValueError(
            f"{path}: expected benchmark-harness samples_ns_per_operation"
        )
    return payload["samples_ns_per_operation"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize timing samples")
    parser.add_argument("samples", nargs="*", type=float)
    parser.add_argument("--baseline-file", type=Path, help="one baseline sample per line")
    parser.add_argument(
        "--baseline-benchmark", type=Path, help="benchmark-harness JSON baseline"
    )
    candidate_source = parser.add_mutually_exclusive_group()
    candidate_source.add_argument(
        "--candidate",
        nargs="+",
        type=float,
        help="candidate timing samples to compare",
    )
    candidate_source.add_argument(
        "--candidate-file", type=Path, help="one candidate sample per line"
    )
    candidate_source.add_argument(
        "--candidate-benchmark", type=Path, help="benchmark-harness JSON candidate"
    )
    parser.add_argument(
        "--practical-threshold",
        type=float,
        default=0.05,
        help="relative median and p95 change treated as material (default: 0.05)",
    )
    args = parser.parse_args()
    baseline_sources = sum(
        (bool(args.samples), bool(args.baseline_file), bool(args.baseline_benchmark))
    )
    if baseline_sources != 1:
        parser.error(
            "provide one baseline source: samples, --baseline-file, or --baseline-benchmark"
        )
    if args.baseline_file == Path("-") and args.candidate_file == Path("-"):
        parser.error("baseline and candidate cannot both read from stdin")
    try:
        if args.baseline_benchmark:
            baseline_samples = _read_benchmark_samples(args.baseline_benchmark)
        elif args.baseline_file:
            baseline_samples = _read_samples(args.baseline_file)
        else:
            baseline_samples = args.samples
        baseline = summarize(baseline_samples)
        if (
            args.candidate is None
            and args.candidate_file is None
            and args.candidate_benchmark is None
        ):
            payload = asdict(baseline)
        else:
            if args.candidate_benchmark:
                candidate_samples = _read_benchmark_samples(args.candidate_benchmark)
            elif args.candidate_file:
                candidate_samples = _read_samples(args.candidate_file)
            else:
                candidate_samples = args.candidate
            candidate = summarize(candidate_samples)
            payload = {
                "baseline": asdict(baseline),
                "candidate": asdict(candidate),
                "comparison": asdict(
                    compare_summaries(
                        baseline,
                        candidate,
                        practical_threshold=args.practical_threshold,
                    )
                ),
            }
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()

