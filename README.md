# perf-lab

Small, dependency-free building blocks for analyzing repeatable performance
experiments. It summarizes timing samples with median, mean, nearest-rank
quartiles and p95, median absolute deviation (MAD), and relative dispersion,
and compares a candidate run with a baseline without claiming statistical
significance.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m perf_lab 0.101 0.099 0.105 0.100
PYTHONPATH=src python3 -m perf_lab 0.101 0.099 0.105 0.100 --candidate 0.098 0.097 0.101 0.099
PYTHONPATH=src python3 -m perf_lab --baseline-file before.txt --candidate-file after.txt
cat before.txt | PYTHONPATH=src python3 -m perf_lab --baseline-file -
PYTHONPATH=src python3 -m perf_lab --baseline-benchmark before.json --candidate-benchmark after.json
```

Sample files contain one numeric measurement per line; blank lines are ignored.
Invalid, negative, or non-finite file samples report their line number.
Provide either positional baseline values or `--baseline-file`. Use either
`--candidate` or `--candidate-file` for a comparison. Keep the same unit in both
files and retain the original samples when interpreting a comparison.
Use `-` for either text sample file to read standard input. A comparison
cannot read both runs from the same input stream.
`--baseline-benchmark` and `--candidate-benchmark` read the
`samples_ns_per_operation` arrays from `benchmark-harness` JSON output. These
values are nanoseconds per operation, including batch loop and timer overhead.
They allow runs with different batch sizes to be compared on the same unit,
but they do not make different workloads or machine conditions comparable.
When mixing benchmark JSON with text or positional samples, supply the latter
in nanoseconds per operation too.

All input values must use the same unit. Percentiles use the nearest-rank
definition, which keeps results deterministic for small benchmark samples.

The Python API accepts numeric measurements and rejects booleans and text
instead of treating them as timings.

Use `--candidate` to include both summaries and their comparison in JSON.
`--practical-threshold` sets the relative change treated as material (default
`0.05`) for the median and p95 outcome labels. A baseline with zero median
cannot be compared as a relative change. The command reports observed
differences; it does not infer causality or statistical significance.
Relative MAD divides MAD by the median so dispersion can be compared across
different timing scales. It is reported as `null` when the median is zero,
where that ratio is undefined.
The interquartile range (IQR) is the nearest-rank third quartile minus the first
quartile. Relative IQR divides that spread by the median and is `null` when the
median is zero. IQR describes the central half of the observed samples and can
hide important tail behavior, so inspect it alongside p95, extrema, and raw
measurements rather than treating it as a stability guarantee.

`compare_summaries` can label median movement as `faster`, `slower`, or
`no_material_change` using a caller-selected practical threshold. It also
reports the absolute and relative p95 movement so tail behavior is not hidden
by the median. Median and p95 movement receive separate outcomes using the same
practical threshold, so a stable median cannot hide a tail regression. Both
labels are descriptive effect-size rules, not statistical significance tests;
nearest-rank p95 remains sensitive to sample count and workload composition.
Comparisons retain both sample counts and report candidate-to-baseline
`sample_count_ratio`. Unequal counts are not automatically invalid, but the
imbalance is visible because it can change percentile resolution and confidence
in the observed summaries. They also retain both relative MAD values and their
candidate-minus-baseline difference. A positive dispersion difference means
the candidate samples varied more relative to their median; it is not a
significance test and is `null` when either median is zero.
Comparisons also include both interquartile ranges and their difference in the
input unit. This shows whether the central half of observed timings widened or
narrowed; it does not account for tail changes or establish significance.
The comparison also reports each run's IQR divided by its median and the
candidate-minus-baseline difference. This can distinguish a wider absolute
spread caused solely by a larger timing scale from greater relative variation.
The relative difference is `null` if either median is zero.
