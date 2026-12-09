# Empirical findings

## 1. Reading the results

All scores below are percentages; differences are percentage points (pp). Tables are transcribed programmatically from CP-06F `aggregate_summary.csv`. Means are over cursor-level scores; Without and Ideal average three generations, whereas retrieved ranks have one generation each. Oracle best-of-K takes the best evaluated output among available ranks up to K for each metric and cursor, not a jointly prompted candidate list. E1 = raw unigram precision; E2 = oracle reference-length capped; E3 = normalized raw; E4 = normalized capped. These are precision scores, not full BLEU or execution accuracy.

## 2. Main and matched robustness results

### original_full

| Model | Metric | Without | Ideal | Top-1 | Top-3* | Top-10* | Top-20* |
| --- | --- | --- | --- | --- | --- | --- | --- |
| luna | raw | 20.61 | 33.20 | 29.35 | 37.16 | 43.96 | 45.94 |
| luna | capped | 75.64 | 73.93 | 70.36 | 77.95 | 82.64 | 84.29 |
| luna | normalized_raw | 20.61 | 33.20 | 29.35 | 37.16 | 43.96 | 45.94 |
| luna | normalized_capped | 75.64 | 73.93 | 70.36 | 77.95 | 82.64 | 84.29 |
| grok | raw | 19.53 | 25.45 | 21.42 | 26.99 | 33.66 | 35.69 |
| grok | capped | 50.16 | 53.98 | 44.72 | 55.50 | 63.60 | 65.08 |
| grok | normalized_raw | 20.45 | 25.87 | 21.79 | 27.72 | 34.59 | 36.69 |
| grok | normalized_capped | 60.44 | 56.80 | 47.12 | 59.03 | 67.67 | 69.25 |

### original_matched

| Model | Metric | Without | Ideal | Top-1 | Top-3* | Top-10* | Top-20* |
| --- | --- | --- | --- | --- | --- | --- | --- |
| luna | raw | 20.71 | 33.44 | 29.51 | 37.36 | 44.21 | 46.22 |
| luna | capped | 76.16 | 74.44 | 70.85 | 78.45 | 83.18 | 84.84 |
| luna | normalized_raw | 20.71 | 33.44 | 29.51 | 37.36 | 44.21 | 46.22 |
| luna | normalized_capped | 76.16 | 74.44 | 70.85 | 78.45 | 83.18 | 84.84 |
| grok | raw | 19.67 | 25.64 | 21.58 | 27.18 | 33.91 | 35.93 |
| grok | capped | 50.45 | 54.35 | 45.00 | 55.87 | 64.05 | 65.48 |
| grok | normalized_raw | 20.59 | 26.07 | 21.95 | 27.92 | 34.82 | 36.94 |
| grok | normalized_capped | 60.83 | 57.20 | 47.43 | 59.42 | 68.12 | 69.69 |

### reference_only

| Model | Metric | Without | Ideal | Top-1 | Top-3* | Top-10* | Top-20* |
| --- | --- | --- | --- | --- | --- | --- | --- |
| luna | raw | 24.61 | 37.42 | 33.41 | 41.21 | 47.76 | 49.76 |
| luna | capped | 77.73 | 76.04 | 72.81 | 80.18 | 84.73 | 86.32 |
| luna | normalized_raw | 24.61 | 37.42 | 33.41 | 41.21 | 47.76 | 49.76 |
| luna | normalized_capped | 77.73 | 76.04 | 72.81 | 80.18 | 84.73 | 86.32 |
| grok | raw | 23.87 | 29.99 | 25.46 | 31.36 | 37.67 | 39.60 |
| grok | capped | 52.16 | 56.13 | 47.18 | 57.99 | 65.84 | 67.22 |
| grok | normalized_raw | 24.94 | 30.44 | 25.90 | 32.11 | 38.52 | 40.55 |
| grok | normalized_capped | 62.29 | 58.93 | 49.45 | 61.37 | 69.83 | 71.36 |

### corrected

| Model | Metric | Without | Ideal | Top-1 | Top-3* | Top-10* | Top-20* |
| --- | --- | --- | --- | --- | --- | --- | --- |
| luna | raw | 24.61 | 37.42 | 33.26 | 41.47 | 47.89 | 49.70 |
| luna | capped | 77.73 | 76.04 | 72.50 | 80.00 | 84.77 | 86.43 |
| luna | normalized_raw | 24.61 | 37.42 | 33.26 | 41.47 | 47.89 | 49.70 |
| luna | normalized_capped | 77.73 | 76.04 | 72.50 | 80.00 | 84.77 | 86.43 |
| grok | raw | 23.87 | 29.99 | 25.28 | 31.68 | 37.76 | 39.56 |
| grok | capped | 52.16 | 56.13 | 46.96 | 58.02 | 65.69 | 67.19 |
| grok | normalized_raw | 24.94 | 30.44 | 25.67 | 32.40 | 38.60 | 40.52 |
| grok | normalized_capped | 62.29 | 58.93 | 49.18 | 61.44 | 69.80 | 71.35 |

The four variants form a comparison ladder: original_full (S0, 900), original_matched (S1, 891), reference_only (S2, same historical predictions with corrected references), corrected (S3, corrected rankings and references, with payload-matched reuse and new generations). S1−S0 measures sample restriction; S2−S1 changes reference scoring; S3−S2 changes retrieval guidance and resulting outputs. The last comparison is not a perfectly controlled causal estimate because new generations were collected later without control reruns.

## 3. Ideal guidance effect

| Variant | Model | E1 raw | E2 capped | E3 normalized raw | E4 normalized capped |
| --- | --- | --- | --- | --- | --- |
| original_full | luna | 12.59 | -1.71 | 12.59 | -1.71 |
| original_full | grok | 5.92 | 3.83 | 5.43 | -3.64 |
| corrected | luna | 12.81 | -1.69 | 12.81 | -1.69 |
| corrected | grok | 6.12 | 3.97 | 5.50 | -3.36 |

Raw gains remain positive, but normalized capped gains are negative in both studies. This does not establish that guidance is useless: the cap is an oracle diagnostic and precision ignores order. Nor does raw improvement prove better semantic completion.

## 4. Output behavior

| Model | Without mean tokens | Ideal mean tokens |
| --- | --- | --- |
| luna | 55.67 | 29.23 |
| grok | 40.61 | 25.47 |

Ideal outputs are shorter on average in all 18 language/model groups. CP-03 identifies 123 model-case pairs with a raw improvement but a capped decline. For short reference fragments, extra continuation tokens substantially enlarge the precision denominator. Guided instructions also contain a stopping constraint; shorter outputs cannot be attributed solely to candidate information. Complete Markdown fences are removed only in normalization diagnostics; ambiguous fences are preserved. CP-04 wrapper counts: {('grok', 'ambiguous_fence'): 64, ('grok', 'removed_outer_wrapper'): 1500, ('grok', 'unchanged'): 18647, ('luna', 'unchanged'): 20211}.

### Language-level length and precision results (CP-03)

| Language | Model | Raw Ideal−Without (pp) | Capped Ideal−Without (pp) | Mean output tokens Without | Mean output tokens Ideal |
| --- | --- | --- | --- | --- | --- |
| c | luna | 16.59 | -8.47 | 110.89 | 56.11 |
| c | grok | 7.63 | 9.03 | 57.66 | 40.44 |
| cpp | luna | 9.86 | -3.87 | 104.66 | 53.68 |
| cpp | grok | 4.19 | 6.86 | 71.19 | 43.10 |
| haskell | luna | 6.59 | -2.62 | 49.70 | 31.54 |
| haskell | grok | 2.98 | -3.00 | 31.24 | 28.32 |
| java | luna | 14.64 | -1.90 | 116.84 | 49.02 |
| java | grok | 8.31 | 4.93 | 84.35 | 31.97 |
| javascript | luna | 11.39 | 4.51 | 38.31 | 24.67 |
| javascript | grok | 6.38 | 4.04 | 34.50 | 19.69 |
| php | luna | 9.72 | 1.16 | 21.31 | 14.12 |
| php | grok | 7.63 | 8.82 | 26.52 | 20.40 |
| python | luna | 12.89 | -3.60 | 30.22 | 12.42 |
| python | grok | 3.14 | 2.99 | 30.48 | 21.31 |
| ruby | luna | 13.84 | -1.71 | 16.98 | 15.06 |
| ruby | grok | 2.07 | -7.72 | 17.20 | 15.49 |
| smallbasic | luna | 17.81 | 1.08 | 12.10 | 6.44 |
| smallbasic | grok | 10.98 | 8.50 | 12.32 | 8.47 |

## 5. Retrieval and corrected collection

The historical raw reference structure was present at Top-1 for 299/900, Top-3 for 555/900, Top-20 for 857/900, and anywhere for 885/900. These are retrieval coverage, not generation correctness. The corrected ranking changes are as follows (ordered structure lists, CP-05D):

| Language | Top-1 changed | Top-3 changed | Top-10 changed | Top-20 changed | Missing reference |
| --- | --- | --- | --- | --- | --- |
| c | 0 | 2 | 29 | 46 | 0 |
| cpp | 0 | 8 | 18 | 27 | 2 |
| haskell | 3 | 45 | 78 | 96 | 2 |
| java | 1 | 4 | 19 | 35 | 3 |
| javascript | 0 | 8 | 37 | 57 | 0 |
| php | 5 | 9 | 30 | 43 | 1 |
| python | 0 | 0 | 7 | 35 | 1 |
| ruby | 0 | 17 | 38 | 50 | 0 |
| smallbasic | 0 | 0 | 19 | 25 | 0 |

The same raw historical structure remains the coverage target when comparing historical and corrected DB rankings; corrected reference availability is a different measure. Higher oracle best-of-K scores reflect retrospective selection and increased opportunities, not an implemented selector.

### Database counts (recomputed from CP-05C)

| Language | Original pairs | Corrected pairs | Removed pairs | Added pairs | Original frequency sum | Corrected frequency sum |
| --- | --- | --- | --- | --- | --- | --- |
| c | 5517 | 5106 | 411 | 0 | 1454625 | 1425456 |
| cpp | 10473 | 9935 | 538 | 0 | 2829256 | 2787140 |
| haskell | 8701 | 7514 | 1187 | 0 | 5497601 | 4644800 |
| java | 3277 | 3125 | 152 | 0 | 4179638 | 4134301 |
| javascript | 10538 | 10153 | 385 | 0 | 5218649 | 5178412 |
| php | 4611 | 4505 | 106 | 0 | 3271487 | 3222023 |
| python | 7210 | 6929 | 281 | 0 | 5491399 | 5453270 |
| ruby | 6782 | 6681 | 101 | 0 | 4108821 | 4032581 |
| smallbasic | 833 | 762 | 71 | 0 | 6612560 | 6506683 |

## 6. Conditional uncertainty

CP-06F uses 10,000 language-stratified source-file cluster bootstrap resamples. Intervals below concern corrected Ideal−Without; they are conditional on the observed generations, not model drift or repeated sampling from providers.

| Model | Metric | Contrast | Mean pp | 95% lower | 95% upper |
| --- | --- | --- | --- | --- | --- |
| luna | raw | ideal_minus_without | 12.81 | 11.12 | 14.50 |
| luna | capped | ideal_minus_without | -1.69 | -3.41 | 0.04 |
| luna | normalized_raw | ideal_minus_without | 12.81 | 11.14 | 14.56 |
| luna | normalized_capped | ideal_minus_without | -1.69 | -3.42 | 0.04 |
| grok | raw | ideal_minus_without | 6.12 | 4.94 | 7.34 |
| grok | capped | ideal_minus_without | 3.97 | 1.67 | 6.32 |
| grok | normalized_raw | ideal_minus_without | 5.50 | 4.33 | 6.69 |
| grok | normalized_capped | ideal_minus_without | -3.36 | -5.64 | -1.13 |

The corrected normalized-capped interval crosses zero for Luna and is negative for Grok. Interpret these as conditional descriptive uncertainty, not proof of a causal effect of structural information. Full intervals for S3−S2 retrieval contrasts are available in `bootstrap_ci.csv`.

## 7. Evidence chain

CP-03 supplies behavior, length, and integrity diagnostics; CP-04 provides normalization and reference audits; CP-05C/D provide DB and fixed-cursor comparison; CP-06BC/D/E/F provide payload reuse, new generation and matched results. Original and corrected raw gains should be reported alongside E4, not selectively. The main research summary emphasizes the experimental findings and their methodological implications.
