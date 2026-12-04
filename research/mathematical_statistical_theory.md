# Mathematical and statistical theory for the LOTTO MAX Monitoring Lab

This research note summarizes the [12-page source PDF](mathematical_statistical_theory_source.pdf). The implementation roadmap below records proposals from the source for later review.

## Exact probability and the fair-draw baseline

The source identifies three historical pools of 49, 50, and 52 eligible numbers. The 52-number format began with the April 14, 2026 draw. Analyze each draw with its own pool size, $N$. A main draw contains seven distinct numbers. Store the bonus separately and exclude supplemental draws from main-number statistics.

A probability measure assigns total mass 1 and is countably additive. For $P(B)>0$, conditional probability is $P(A\mid B)=P(A\cap B)/P(B)$. Independence gives $P(A\cap B)=P(A)P(B)$. The fair-draw null is uniform over the $\binom{N}{7}$ unordered seven-number sets, with draws independent over time.

A fixed line has jackpot probability $1/\binom{N}{7}$. With $N=52$, this is 1 in 133,784,560 for one line and 1 in 33,446,140 for four distinct lines. If $K$ is the number of main-number matches for a fixed eligible line,

$$
P(K=k)=\frac{\binom{7}{k}\binom{N-7}{7-k}}{\binom{N}{7}},
\qquad E[K]=\frac{49}{N}.
$$

| Main-number matches | Probability at $N=52$ |
| ---: | ---: |
| 0 | 0.339199232 |
| 1 | 0.426173394 |
| 2 | 0.191778027 |
| 3 | 0.038979274 |
| 4 | 0.003712312 |
| 5 | 0.000155399 |
| 6 | 0.00000235453 |
| 7 | 0.00000000747470 |

An eligible number has inclusion probability $p=7/N$ and indicator variance $p(1-p)$. Its total appearances in $n$ independent fair draws with a fixed pool follow a binomial distribution with mean $np$. Within a draw, number inclusions are dependent because the sample is taken without replacement. Multinomial models apply to mutually exclusive categories. The law of large numbers and central limit theorem explain long-run stabilization and approximate uncertainty, with the standard error of an inclusion rate scaling as $1/\sqrt{n}$.

## Inference and randomness diagnostics

- **Frequency and dependence.** Use exact binomial tests for prespecified numbers in a fixed era. For global frequency statistics, pairs, triples, parity, sums, gaps, and overlaps, simulate complete draws from the correct pools. Calibrate chi-square-style statistics against that null when within-draw dependence or small counts make an asymptotic reference questionable.
- **Chronological dependence.** Check run lengths, overlap, persistence, autocorrelation, or transitions. Within exchangeable eras, shuffle complete draws to test how unusual the observed temporal statistic is. Incorporate known rule changes directly.
- **Multiple testing.** Register the full hypothesis family. Use Holm or Bonferroni for family-wise error, and use Benjamini-Hochberg when exploratory false-discovery control and its assumptions fit. A simulated maximum across every examined pair can account for the search directly.
- **Bayesian and information-theoretic diagnostics.** A Bayesian bias model can quantify uncertainty with posterior predictive checks. Use simulation-based calibration to check inference under its generative assumptions. Entropy, mutual information, and KL divergence are more practical on reduced features than across the entire 133.8 million combination space.
- **Advanced models.** Markov and time-series tools can diagnose dependence or structural change. Martingales illustrate conditional expectation and why absence alone does not make a number due. Machine learning and forecasting require evidence of generalization. A randomness test can detect departures from its null, while predictive claims require prospective evidence.

## Power and practical significance

With the 52-number pool, the single-number null inclusion rate is about 13.46%. The source gives these approximate draw counts for 80% power at a two-sided 5% level for one prespecified number.

| Bias | Approximate draws |
| --- | ---: |
| +2 percentage points | 2,300 |
| +1 percentage point | 9,100 |
| +0.5 percentage point | 36,500 |
| +5% relative | 20,200 |

The source estimates roughly 20,000 draws for a one-percentage-point bias when allowing for testing 52 numbers using Bonferroni. These are planning approximations under stable, independent draws. A detectable difference in inclusion probability does not by itself establish an economically meaningful edge.

## Proposed monitoring roadmap

See the [project's ranked methodology priorities](methodology_priorities.md) for the adopted implementation order.

1. Implement exact combination counts, hypergeometric match probabilities, binomial counts, and expectations and variances by official rule era.
2. Keep a clean official data layer with one main result per draw date, a pool size, seven main numbers, and a separate bonus.
3. Simulate independent fair histories with sampling without replacement and era-specific eligibility.
4. Build diagnostics for frequencies, co-occurrences, gaps, overlaps, sums, and serial dependence. Use exact or randomization-based references when appropriate.
5. Record all hypotheses examined and apply the planned multiplicity correction.
6. Validate chronologically. Train and select features on earlier observations, lock the forecast before its draw, and score after the official result. Reserve fresh evaluation data after tuning.
7. Score marginal inclusion probabilities against $7/N$ with Brier score, log loss, and calibration plots. The mean Brier score for one draw is $\frac{1}{N}\sum_{i=1}^N(y_i-\hat{p}_i)^2$.
8. Keep a prospective registry with timestamps, target dates, training cutoffs, chosen numbers, model versions, random baselines, predicted probabilities where available, and source-code commits.
9. Declare evaluation horizons in advance or use a formal sequential design that controls false positives.
10. Require a credible prospective improvement over the declared fair baseline, appropriate multiplicity control, calibration, and replication on a separate prospective period before making a predictive claim.

The source discusses Python's combinatorics tools, SciPy, statsmodels, scikit-learn, NumPy, and pandas as possible tools. See the source PDF for its full references, derivations, and examples.
