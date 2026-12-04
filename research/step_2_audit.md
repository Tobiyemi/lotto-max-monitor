# Step 2 system audit and research integration

The baseline audit covered the project tree, the draw and prediction files, CLI and Streamlit entry points, the GitHub workflow, the ingestion and model modules, tests, and the previous reports. The deployment bundle retains the [pre-change report](../reports/archive/2026-11-27/index.html). A complete local checkpoint was captured before code changes.

## Existing system audit

| Area | Before step 2 | Finding and disposition |
| --- | --- | --- |
| Draw archive | 1,292 PlayNow-sourced main draws, September 25, 2009 through December 1, 2026. No internal schedule gaps. | Parsing, era validation, bonus separation, duplicate detection, conflict rejection and provenance already existed. Retained. |
| Prediction ledger | Seven pre-draw records for December 1, 2026. | Preserve the stored version, selections and timestamps. Existing records are scored separately from the prospective protocol. |
| Selection engines | Seven fixed strategies with date-specific eligibility and a no-lookahead guard. | Retained the published model version and deterministic random seed. No candidate met a threshold for promotion. |
| Backtesting | 400-draw rolling test and approximate adjusted normal tails. The previous published snapshot ended November 27. | Exact finite-sample null tails, observed and expected histograms, effect sizes, pointwise intervals and era comparisons now supplement existing reports. |
| Monitoring | Official ingestion, saved picks, stale-data indicators, local buttons and scheduled refresh. | CLI now publishes cumulative scores and diagnostics. Streamlit exposes the current archive diagnostics on demand and the live score table. |
| Validation gaps | The archive had already been inspected. Existing candidates publish sets of numbers only. | Treat all historical comparisons as exploratory. Reserve prospective blocks for confirmation. Calibration requires probability forecasts. |

## Research-to-implementation mapping

| Method | Decision and rationale |
| --- | --- |
| Combinations, conditional probability, hypergeometric distribution, expectation, variance | Implemented in the fair-draw null. Conditional on a correctly locked eligible line, the overlap law is hypergeometric even when the line depends on prior draws. The conditional law depends on pool size only, so convolution gives the null distribution of total hits across chronological draws. Ordered permutations are unnecessary for unordered lines. |
| Bernoulli, binomial, multinomial | The per-number inclusion probability is seven divided by the active pool. Binomial variance informs the normal power calculation for a prespecified number within a stable era. Treating the 52 inclusion indicators as independent, or using a multinomial for individual inclusions, would misrepresent the draw. |
| Frequentist inference, Pearson goodness of fit and Monte Carlo | Implemented seeded draw-level reference simulations with add-one upper tails. Each sample uses seven distinct numbers. The family includes all diagnostics across eras. Holm controls family-wise error without requiring independent tests. |
| Exact, permutation, and confidence procedures | The exact convolved overlap test is preferred for match totals. Monte Carlo tests preserve the sampling mechanism for archive statistics. A separate exchangeability permutation test would answer a conditional question about ordering and is deferred. The match-effect interval is a conservative pointwise 95% Hoeffding interval for the average conditional excess, with scores bounded from zero to seven. |
| Entropy, serial diagnostics, runs, structural change | Reports marginal appearance entropy descriptively. Simulations cover consecutive-draw overlap, sum runs, a fixed half split for sums, and maximum same-direction frequency deviations across halves. Known rule changes define eras. Exploratory mutual information and a search for unknown change points are deferred because selecting subsets or breakpoints requires additional multiplicity control and enough data. |
| Bayes, Markov chains, time series, stochastic models, machine learning and ensembles | Independent uniform draws form the working stochastic model. Complex candidates are rejected for promotion on the available evidence. Any later candidate needs a prespecified physical or statistical rationale, a fixed configuration, and new prospective data. |
| Proper scoring and calibration | Inconclusive for point selections, which supply no marginal inclusion probabilities. A future probabilistic model must save all eligible probabilities before each draw and report Brier score, log loss and calibration against seven divided by the pool. |

## Fixed models and evaluation

| Model | Rule and assumptions |
| --- | --- |
| Random | Sample seven uniformly without replacement. A SHA-256 seed over model version, identifier and target date makes the procedural control reproducible. The analytical fair-draw null is also reported. |
| Repeat | Reuse the previous line. This measures persistence as an exploratory comparison. |
| Hot / cold | Rank smoothed inclusion rates over 50 draws, using only eligible opportunities. These are descriptive frequency hypotheses. |
| Overdue | Rank elapsed eligible draws since appearance. This tests a gap heuristic against chance. |
| Pair | Use the preceding 150 draws and rank co-occurrence counts relative to fair exposure. |
| Hybrid | Combine the 50-draw frequency ranking and 150-draw pair score with fixed existing weights. |

Each historical forecast uses earlier draws only. The latest 400 draws and the full-history run are overlapping retrospective views. The full-history run uses the first 100 observations as warm-up and reports mean matches by era. Adjusted p-values are per report across the fixed model family. No claim is based on finding a favorable window across the two reports.

The [model comparison](../reports/model_comparison.md) links the observed results and reports. Diagnostics and model tests answer different questions. A significant archive diagnostic would warrant follow-up on a specific departure from the null.

## Prospective protocol

Use the [ranked methodology priorities](methodology_priorities.md) to sequence further development.

1. Beginning December 8, 2026, track version 2026.12-v3 with all seven fixed models over consecutive 100-draw schedule blocks. For inference, require a valid pre-cutoff entry for every method and day in the block and an official result for every scheduled draw. List missing dates. A missed entry invalidates that block for inference. No interim tests or retrospective repairs.
2. At the close of a complete block, use exact upper and lower tails against the date-specific fair null. Adjust both tails across all models with Holm. For block index $j$, spend $0.05/[j(j+1)]$. A corrected lower-tail result crossing the block threshold signals below-fair performance for review. Accumulate descriptive scores between looks, including comparisons against the same-version seeded random selection for the same draw.
3. Keep candidates in research status until a prospectively significant result is independently replicated on a separate prespecified sample. Review effect size, stability and, for probability outputs, calibration. A documented methodology and a reproducible score are prerequisites for promotion.
4. Before any independent claim, strengthen evidence of pre-draw capture using a single authoritative repository, immutable timestamps or externally auditable commits, and independent operator reconciliation. The current local ledger protects application-level writes and is not external proof of timing.

## Reproduction and limitations

Run `python -m unittest discover -s tests -v`, `python -m lotto_monitor.cli backtest --draws 400`, and `python -m lotto_monitor.cli --report-dir reports/full-history backtest --draws 2000` from the project root. The last command scores all available history beyond 100 warm-up draws on this archive. It also writes auxiliary diagnostics and dashboard files in that separate report directory. Scheduled refreshes keep the rolling report current. The full-history report in the bundle is a dated snapshot.

Archive inference uses 999 simulations per era with seed 20261204. Small eras, low power, incomplete results and missing draws limit interpretation. Occurrence intervals count stored draws within an era, and are exact schedule intervals for the audited gap-free archive. Historical results were available during method design, so neither the rolling sample nor the full-history sample is treated as independent validation. The current implementation uses Python's standard library in the CLI and CI. Streamlit remains a separate dashboard dependency.
