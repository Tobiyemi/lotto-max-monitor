# Codex instructions — LOTTO MAX Monitoring Lab

This repository is an educational, reproducible monitoring system for LOTTO MAX main-draw historical data, not a method to predict a genuinely random lottery.

## Scientific methodology

All LOTTO MAX probability analysis, statistical modelling, prediction development and performance evaluation must follow the mathematical and statistical research documented in `research/mathematical_statistical_theory.md`.

All candidate prediction models must be evaluated against a uniform random baseline using chronological out-of-sample validation. No predictive advantage may be claimed without statistically significant and independently reproducible evidence.

Preserve historical predictions, experimental results, model configurations and evaluation records. Never modify historical predictions after draw results become available.

Prioritize scientific integrity over achieving favourable prediction results.

## Non-negotiable engineering rules

1. NEVER describe a number-selection model as providing improved winning odds unless a predeclared, independently replicated study supports that precise claim. Distinguish retrospective score differences from predictive value.
2. NEVER train or select on the target draw's result. The target date must be later than the last draw in the training history. Keep `test_prevent_lookahead` passing.
3. NEVER regenerate or overwrite saved pre-draw selections when results become known. `data/predictions.csv` is an immutable audit trail per date/model/version.
4. NEVER import MAXMILLIONS, MAXPLUS, or sequence > 0 into the 7-number main-draw history.
5. Respect the rule changes: 1–49 before 2019-05-14, 1–50 through 2026-04-10, 1–52 from 2026-04-14. Do not count a number's pre-introduction absence as a cold streak.
6. Reject duplicate dates and contradictory winning numbers. Preserve provenance and display stale data prominently.
7. Do not run betting transactions, collect ticket purchases, or present unproven strategies as recommendations.
8. Before changing the data ingestion implementation, test parsing against both `PRODUCT/DRAW DATE/SEQUENCE NUMBER` historical CSVs and normalized `date,n1...n7,bonus` files.
9. No real credentials in repo. GitHub secrets only for optional SMTP. Do not install untrusted browser extensions or circumvent rate limits.
10. Keep CLI and Streamlit UI working. Use only Python 3.11+ stdlib for the core so scheduled CI runs without third-party installs.

## Working commands

```bash
python -m unittest discover -s tests -v
python -m lotto_monitor.cli status
python -m lotto_monitor.cli backtest --draws 400
python -m lotto_monitor.cli predict
python -m lotto_monitor.cli sync
streamlit run dashboard.py
```

## Requested next Codex improvements

- Implement a second operator source for independent draw-result verification, marking discrepancies for manual review before acceptance. Do not silently replace an existing draw.
- Add an automated missing-draw and source-publication-lag audit, with explicit WCLC/PlayNow source links.
- Add predeclared forward-only model tracking and more rigorous independent randomization tests with family-wise correction.
- Add a mobile-friendly dashboard view of saved predictions vs. actual results, and performance snapshots at 30, 100, and 400 draws.
- Add a repository setup script and optional issue/email notifications without forcing a subscription service.
