# LOTTO MAX Monitoring Lab

A **working, Codex-ready** Python project for acquiring real Lotto Max main draws, evaluating historical selection heuristics against random choice, saving selections *before* draws, and comparing them with actual results. No method here has demonstrated a reliable advantage over chance.

## What is included

- [Mathematical and statistical theory](research/mathematical_statistical_theory.md) summarizes the supplied research and its proposed monitoring roadmap.

- `data/draws.csv`: **1,291** main draws from 2009-09-25 through 2026-11-27 retrieved from the official BCLC/PlayNow archive. The ZIP agreed with all 468 bundled results and filled 823 earlier dates. WCLC also corroborated the latest result (05 09 10 20 25 34 45, bonus 32).
- `lotto_monitor/core.py`: strict validation, rule-era handling, BCLC CSV/ZIP parser, source tagging, mismatch detection.
- `lotto_monitor/models.py`: seven **experimental research strategies**: reproducible random, repeat previous draw, hot/cold 50, longest absent, pair frequency, hybrid.
- `lotto_monitor/evaluate.py`: strict chronological 400-draw walk-forward tests, expected number of matches under chance, standard deviation, exact one-sided hypergeometric-total tails with Holm correction, and live outcomes.
- `data/predictions.csv`: append-only pre-draw selections, frozen once saved, with version and training cutoff. The seven bundled selections are retained byte for byte, including their original 1–52 pool and model version.
- `dashboard.py`: an optional interactive Streamlit dashboard.
- `reports/index.html`: self-contained dashboard snapshot, viewable in any browser. No third-party libraries or web services needed to view it.
- `.github/workflows/monitor.yml`: automated Tuesday/Friday pre-draw sync and predictions; Wednesday/Saturday post-draw results and dashboard refreshes. Only active after you create and configure your own GitHub repo.
- `tests/`: unit and integrity tests.
- `AGENTS.md`: guardrails and Codex project instructions.

## Get started locally or in Codex

Prerequisite: **Python 3.11+**, plus internet access if you want to refresh the full archive.

```bash
# Extract this project, open the folder in Codex or your terminal, then:
python -m unittest discover -s tests -v
python -m lotto_monitor.cli status
python -m lotto_monitor.cli backtest --draws 300
python -m lotto_monitor.cli predict
python -m lotto_monitor.cli backtest --draws 300

# Optional interactive dashboard:
python -m pip install -r requirements.txt
streamlit run dashboard.py
```

For a full archive, run:

```bash
# Prefer official BCLC/PlayNow ZIP. Published results may lag a draw.
python -m lotto_monitor.cli sync

# If the ZIP cannot be retrieved, explicitly label a community snapshot as secondary.
# It may be stale and does NOT establish independent verification.
python -m lotto_monitor.cli sync --source secondary

# Or download the official ZIP/CSV manually and import:
python -m lotto_monitor.cli import /path/to/LOTTOMAX.zip --source official
python -m lotto_monitor.cli backtest --draws 400
```

Importing conflicts is intentionally blocked. If the incoming official draw differs from an existing secondary observation, `sync` will fail without making changes. Investigate the draw date against the official operator's published numbers before correcting your local CSV.

**Source URLs:**

- Official historical downloadable archive: https://www.playnow.com/resources/documents/downloadable-numbers/LOTTOMAX.zip
- Official results and conditions: https://www.wclc.com/games/lotto-max.htm
- Public secondary CSV (archival fallback only): https://raw.githubusercontent.com/canadaservcorp-tech/lotto/main/data/LOTTOMAX.csv

## Automated monitoring via GitHub Actions

1. Create a **private** GitHub repository and upload these project files (`git init`, `git add .`, `git commit`, add GitHub remote and push). A private repo is appropriate if you want your saved picks and monitoring to remain private.
2. In GitHub Actions settings, allow workflows to read and write repository contents (the workflow commits updated CSV and reports). Scheduled workflows execute on the default branch, in UTC, and may be delayed. Pre-draw runs are Tuesday/Friday at 18:17 and 20:17 UTC. The second run preserves any selections already recorded. Post-draw checks are Wednesday/Saturday at 13:47 and 15:17 UTC. The run fails if the expected draw is absent from the official archive. The second check retries publication independently. Scheduled picks close at 20:00 on the fixed UTC−6 clock. The first results check starts 13 minutes before the 08:00 UTC−6 target, with a later retry if PlayNow is delayed.
3. Open **Actions → Lotto Max monitoring (research only) → Run workflow** to test in pre mode. Check logs: initial official ZIP download must succeed, imported main draws must pass validation, and final committed data should show the latest draw date.
4. Optional workflow email: add GitHub secrets `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `NOTIFY_EMAIL`; the `--email` option silently skips actual sending if they aren't configured. For Gmail SMTP, use an appropriate provider-supported app password; do not commit credentials.
5. For interactive dashboards, deploy `dashboard.py` using a compatible Streamlit deployment or run locally. The static `reports/index.html` can be viewed directly or published with GitHub Pages **if you explicitly choose to make it public**.

Manual run without network (for developing the models against the included starter dataset):

```bash
python -m lotto_monitor.cli pre --offline
python -m lotto_monitor.cli post --offline
```

### Dashboard controls

Run `streamlit run dashboard.py` on a server with a persistent, writable project directory. **Run** is available Tuesday and Friday before 8:00 PM (fixed UTC−6). It shows that day's saved selections. If selections are missing, it checks PlayNow before creating them. **Check Results** fetches the most recent overnight draw and shows main numbers, bonus and matches when available. Wednesday and Saturday at 8:00 AM (fixed UTC−6) is the availability target. PlayNow may publish later, in which case the dashboard shows a pending status.

Both buttons update the running server's local CSVs. Use one persistent deployment for the live ledger and coordinate any GitHub Actions copy before making it a shared source of truth. The static HTML report is a read-only snapshot.

The PlayNow ZIP was fetched and parsed successfully during deployment preparation. Run the workflow manually after setup to verify that the GitHub-hosted runner can reach the source and push updates to the default branch.

## Statistical research reports

The [ranked methodology priorities](research/methodology_priorities.md) govern research and development.

- [Step 2 audit, methodology decisions and roadmap](research/step_2_audit.md)
- [Model comparison](reports/model_comparison.md), [rolling exact inference](reports/summary.json), and [full-history snapshot](reports/full-history/summary.json)
- [Era diagnostics](reports/diagnostics.json) and [cumulative and prospective monitoring](reports/live_monitoring.json)
- [Implementation changelog](CHANGELOG.md)

The report refresh runs seeded archive diagnostics when the archive changes. In the interactive dashboard, open **Data quality** and select **Show full-archive statistical diagnostics** to analyze the current local archive. Daily and cumulative scores remain descriptive between prospective review points.

## Scientific limits

- The models evaluate matches, not profits or expected value. Bonus numbers are saved but excluded from the main-number match score; no prize-tier revenue is calculated.
- Current Lotto Max draws seven main numbers from 1–52, plus a distinct bonus. Every fixed seven-number line has jackpot probability 1 / C(52,7) = **1 in 133,784,560**, regardless of selection method. A $6 standard play contains four selections, with jackpot odds 1 in **33,446,140** if distinct.
- New selections use seven distinct numbers from 1–52. The backtests use each target date’s official 49-, 50-, or 52-number pool for both selections and the random baseline. Expected matches under a fair draw are 49 divided by that pool size.
- With 400 chronologically held-out draws, even a few extra hits can occur by chance. Multiple model testing inflates the chance of a lucky backtest; the exact null tails with multiplicity correction describe performance under the specified fair-draw model.
- Randomness is a null hypothesis to challenge, not a pattern to assume one can defeat.

