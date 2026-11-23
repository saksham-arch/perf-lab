from dataclasses import dataclass
from math import ceil, isfinite
from statistics import fmean, median
from typing import Iterable, Optional


@dataclass(frozen=True)
class Summary:
    count: int
    minimum: float
    median: float
    mean: float
    median_absolute_deviation: float
    relative_median_absolute_deviation: Optional[float]
    first_quartile: float
    third_quartile: float
    interquartile_range: float
    relative_interquartile_range: Optional[float]
    p95: float
    maximum: float


@dataclass(frozen=True)
class Comparison:
    baseline_count: int
    candidate_count: int
    sample_count_ratio: float
    baseline_median: float
    candidate_median: float
    absolute_change: float
    relative_change: float
    practical_threshold: float
    outcome: str
    baseline_p95: float
    candidate_p95: float
    p95_absolute_change: float
    p95_relative_change: float
    p95_outcome: str
    baseline_relative_median_absolute_deviation: Optional[float]
    candidate_relative_median_absolute_deviation: Optional[float]
    relative_median_absolute_deviation_difference: Optional[float]
    baseline_interquartile_range: float
    candidate_interquartile_range: float
    interquartile_range_difference: float
    baseline_relative_interquartile_range: Optional[float]
    candidate_relative_interquartile_range: Optional[float]
    relative_interquartile_range_difference: Optional[float]


def _samples(values: Iterable[float]) -> list[float]:
    result: list[float] = []
    for value in values:
        if isinstance(value, (bool, str, bytes)):
            raise ValueError("samples must be numeric measurements")
        try:
            result.append(float(value))
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("samples must be numeric measurements") from error
    if not result:
        raise ValueError("at least one sample is required")
    if any(not isfinite(value) or value < 0 for value in result):
        raise ValueError("samples must be finite and non-negative")
    return sorted(result)


def summarize(values: Iterable[float]) -> Summary:
    samples = _samples(values)
    p95_index = ceil(0.95 * len(samples)) - 1
    first_quartile = samples[ceil(0.25 * len(samples)) - 1]
    third_quartile = samples[ceil(0.75 * len(samples)) - 1]
    sample_median = median(samples)
    median_absolute_deviation = median(
        abs(sample - sample_median) for sample in samples
    )
    return Summary(
        count=len(samples),
        minimum=samples[0],
        median=sample_median,
        mean=fmean(samples),
        median_absolute_deviation=median_absolute_deviation,
        relative_median_absolute_deviation=(
            median_absolute_deviation / sample_median
            if sample_median > 0
            else None
        ),
        first_quartile=first_quartile,
        third_quartile=third_quartile,
        interquartile_range=third_quartile - first_quartile,
        relative_interquartile_range=(
            (third_quartile - first_quartile) / sample_median
            if sample_median > 0
            else None
        ),
        p95=samples[p95_index],
        maximum=samples[-1],
    )


def compare(baseline: Summary, candidate: Summary) -> float:
    """Return median change as a ratio; positive values indicate slowdown."""
    if baseline.median == 0:
        raise ValueError("baseline median must be greater than zero")
    return candidate.median / baseline.median - 1


def _classify_change(relative_change: float, practical_threshold: float) -> str:
    if relative_change > practical_threshold:
        return "slower"
    if relative_change < -practical_threshold:
        return "faster"
    return "no_material_change"


def compare_summaries(
    baseline: Summary,
    candidate: Summary,
    *,
    practical_threshold: float = 0.05,
) -> Comparison:
    """Classify median movement against a caller-chosen practical threshold."""
    if not isfinite(practical_threshold) or practical_threshold < 0:
        raise ValueError("practical_threshold must be finite and non-negative")
    relative_change = compare(baseline, candidate)
    p95_relative_change = candidate.p95 / baseline.p95 - 1
    dispersion_difference = (
        candidate.relative_median_absolute_deviation
        - baseline.relative_median_absolute_deviation
        if baseline.relative_median_absolute_deviation is not None
        and candidate.relative_median_absolute_deviation is not None
        else None
    )
    relative_iqr_difference = (
        candidate.relative_interquartile_range
        - baseline.relative_interquartile_range
        if baseline.relative_interquartile_range is not None
        and candidate.relative_interquartile_range is not None
        else None
    )
    return Comparison(
        baseline.count,
        candidate.count,
        candidate.count / baseline.count,
        baseline.median,
        candidate.median,
        candidate.median - baseline.median,
        relative_change,
        practical_threshold,
        _classify_change(relative_change, practical_threshold),
        baseline.p95,
        candidate.p95,
        candidate.p95 - baseline.p95,
        p95_relative_change,
        _classify_change(p95_relative_change, practical_threshold),
        baseline.relative_median_absolute_deviation,
        candidate.relative_median_absolute_deviation,
        dispersion_difference,
        baseline.interquartile_range,
        candidate.interquartile_range,
        candidate.interquartile_range - baseline.interquartile_range,
        baseline.relative_interquartile_range,
        candidate.relative_interquartile_range,
        relative_iqr_difference,
    )
