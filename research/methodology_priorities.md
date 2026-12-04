# Methodology priorities

Apply these priorities in rank order when planning research, approving implementation, and reviewing results.

| Rank | Methodology | Scope | Priority |
| --- | --- | --- | --- |
| 01 | Mathematical probability engine | Combinatorics, hypergeometric distributions, and theoretical baselines | High |
| 02 | Statistical validation engine | Hypothesis testing, confidence intervals, and multiple-testing corrections | High |
| 03 | Backtesting and prospective validation | Walk-forward testing, leakage prevention, and random baseline comparisons | High |
| 04 | Randomness and bias detection | Entropy, independence, change-point detection, and frequency deviations | High |
| 05 | Monte Carlo simulation | Empirical probability distributions and model evaluation | High |
| 06 | Bayesian modelling | Probability estimation and uncertainty quantification | Medium |
| 07 | Machine learning and ensembles | Experimental predictive signal discovery | Low |
| 08 | Markov chains and time-series forecasting | Conditional on evidence of temporal dependence | Low |

Use the exact fair-draw baseline wherever available. Use seeded Monte Carlo to calibrate archive diagnostics or evaluate statistics whose null is impractical to compute analytically. Investigate detected changes within their rule era and require prospective validation for predictive claims.

Bayesian work follows the high-priority engines and requires a specified prior, likelihood, and model checks. Machine learning and ensembles remain experimental. Begin Markov or time-series forecasting only when temporal dependence survives prespecified, multiplicity-adjusted tests and follow-up on independent data.

See the [step 2 audit](step_2_audit.md) for current coverage and implementation decisions.
