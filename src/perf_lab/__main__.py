import argparse
from dataclasses import asdict
import json
from pathlib import Path

from .stats import compare_summaries, summarize


def _read_samples(path: Path) -> list[float]:
    samples = []
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                samples.append(float(line.strip()))
            except ValueError as error:
                raise ValueError(
                    f"{path}: line {line_number} is not a numeric sample"
                ) from error
    return samples


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize timing samples")
    parser.add_argument("samples", nargs="*", type=float)
    parser.add_argument("--baseline-file", type=Path, help="one baseline sample per line")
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
    parser.add_argument(
        "--practical-threshold",
        type=float,
        default=0.05,
        help="relative median and p95 change treated as material (default: 0.05)",
    )
    args = parser.parse_args()
    if bool(args.samples) == bool(args.baseline_file):
        parser.error("provide baseline samples or --baseline-file, but not both")
    try:
        baseline_samples = (
            _read_samples(args.baseline_file) if args.baseline_file else args.samples
        )
        baseline = summarize(baseline_samples)
        if args.candidate is None and args.candidate_file is None:
            payload = asdict(baseline)
        else:
            candidate_samples = (
                _read_samples(args.candidate_file)
                if args.candidate_file else args.candidate
            )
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

