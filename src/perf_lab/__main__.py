import argparse
from dataclasses import asdict
import json

from .stats import compare_summaries, summarize


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize timing samples")
    parser.add_argument("samples", nargs="+", type=float)
    parser.add_argument(
        "--candidate",
        nargs="+",
        type=float,
        help="candidate timing samples to compare",
    )
    parser.add_argument(
        "--practical-threshold",
        type=float,
        default=0.05,
        help="relative median and p95 change treated as material (default: 0.05)",
    )
    args = parser.parse_args()
    try:
        baseline = summarize(args.samples)
        if args.candidate is None:
            payload = asdict(baseline)
        else:
            candidate = summarize(args.candidate)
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
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()

