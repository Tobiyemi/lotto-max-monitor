# LOTTO MAX model comparison

Archive through 2026-12-01. The walk-forward tests scored 400 recent draws and 1,192 draws after the first 100 observations in the full archive.

| Strategy | Recent matches | Recent Holm p | Full-history matches | Full-history Holm p | Status |
| --- | ---: | ---: | ---: | ---: | --- |
| Repeat previous draw | 407 | 1.000 | 1219 | 0.465 | No demonstrated predictive advantage |
| Longest absent eligible numbers | 395 | 1.000 | 1182 | 1.000 | No demonstrated predictive advantage |
| Reproducible random baseline | 394 | 1.000 | 1199 | 1.000 | Validated fair control |
| Least frequent in 50 draws | 382 | 1.000 | 1134 | 1.000 | No demonstrated predictive advantage |
| Historical co-occurring pairs | 369 | 1.000 | 1167 | 1.000 | No demonstrated predictive advantage |
| Most frequent in 50 draws | 363 | 1.000 | 1141 | 1.000 | No demonstrated predictive advantage |
| Frequency + pairs (experimental) | 349 | 1.000 | 1129 | 1.000 | No demonstrated predictive advantage |

The fair model expected 389.47 matches per strategy in the rolling window and 1,173.69 across full history.
Across 1,292 stored draws, 0 of 36 diagnostic tests met Holm-adjusted 0.05. The smallest adjusted p-value was 0.504.
No candidate demonstrated a statistically reliable predictive advantage. All model comparisons above are retrospective. The seeded random baseline remains the primary control.

See [rolling results](summary.json) and [full-history results](full-history/summary.json) for exact tests, match distributions, effect sizes, confidence intervals, and per-era stability. The [diagnostic data](diagnostics.json) contain descriptive counts and adjusted null tests. [Live monitoring](live_monitoring.json) tracks the prospective protocol separately.
