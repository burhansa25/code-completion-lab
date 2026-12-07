# Structural Guidance for LLM Code Completion

**Final research findings — 7 December 2026**

## Executive summary

This study evaluates whether frequency-ranked structural candidates collected by Hyeonjin's Tree-sitter pipeline improve LLM code completion in a Monir-inspired evaluation framework. The original candidate collection and ranking are the primary research object; a corrected collection is used separately to assess robustness, not to replace the original experiment.

The original experiment covers nine languages, 900 fixed cursor positions, two models and 40,422 accepted generations. Ideal structural guidance improves mean raw unigram precision by **12.59 percentage points for GPT Luna and 5.92 points for Grok**. However, it also substantially shortens generated outputs. After removing complete Markdown wrappers and restricting the scored prediction to the reference token length, the corresponding differences are **−1.71 and −3.64 points**. The corrected robustness study preserves this pattern. Thus, the raw gains are real under the original scoring protocol, but they are not sufficient evidence of improved next-fragment correctness attributable to structural information alone.

The investigation identifies genuine reference-extraction and collection issues, but the matched corrected experiment does not eliminate the main finding. All historical experimental inputs and scores have been reproduced offline after repository refactoring.

## 1. Research design and question

The experiment asks (1) how structural guidance affects completion scores, (2) how the effect changes when reference-derived ideal structures or retrieved candidates are supplied, and (3) why the observed scores behave as they do, including whether collection and reference issues explain them. These are working research questions for this adaptation, not verbatim claims of the original authors.

HJ's LEARN corpus supplies frequencies of structures associated with parser states. At a TEST cursor, the native executable returns parser states; the benchmark deduplicates those states in encounter order, aggregates frequencies of equal raw structure strings, and ranks by descending frequency (stable encounter-order ties). Reviewed grammar-token mappings supply readable guidance. No new retrieval algorithm or learned ranker is introduced.

| Design element | Configuration |
|---|---|
| Prepared TEST population | 2,314 files; 365,510 eligible positions |
| Main cohort | 100 cursors per language; 900 total, fixed for both models |
| Languages | C, C++, Haskell, Java, JavaScript, PHP, Python, Ruby, Small Basic |
| Models | `gpt-6-luna`, `grok-4.20-0309-non-reasoning` |
| Without / Ideal | Three generations each per cursor |
| Retrieved guidance | One generation per available nonempty raw rank up to 20 |
| Total accepted tasks | 20,211 per model; 40,422 combined |
| Prompt protocol | fragment-v2, prefix only, fixed language-specific context budgets |
| Generation settings | Temperature 0.5; maximum 512 output tokens |

Without receives the prefix and unguided instruction. Ideal receives the prefix and the reference-derived readable structural label; it is an oracle condition, not available to a real completion system. Retrieved guidance uses one ranked structure per request. The guided instruction also asks the model to stop after the specified structure: this is a comparison of complete prompt protocols, not a clean isolation of structural information. The cohort is lexical/file-diverse rather than a probability sample. See [Experimental protocol](docs/EXPERIMENTAL_PROTOCOL.md).

## 2. Main results: the original HJ pipeline

All values below are percentages, averaged at cursor level. Without and Ideal first average their three repetitions. Top-K* is the retrospective, metric-specific maximum of separately generated outputs among available ranks up to K, not a deployable selector or a prompt containing K candidates.

### Original cohort (900 cursors per model)

| Model | Metric | Without | Ideal | Top-1 | Top-3* | Top-10* | Top-20* |
|---|---|---:|---:|---:|---:|---:|---:|
| luna | raw | 20.61 | 33.20 | 29.35 | 37.16 | 43.96 | 45.94 |
| luna | capped | 75.64 | 73.93 | 70.36 | 77.95 | 82.64 | 84.29 |
| luna | normalized_raw | 20.61 | 33.20 | 29.35 | 37.16 | 43.96 | 45.94 |
| luna | normalized_capped | 75.64 | 73.93 | 70.36 | 77.95 | 82.64 | 84.29 |
| grok | raw | 19.53 | 25.45 | 21.42 | 26.99 | 33.66 | 35.69 |
| grok | capped | 50.16 | 53.98 | 44.72 | 55.50 | 63.60 | 65.08 |
| grok | normalized_raw | 20.45 | 25.87 | 21.79 | 27.72 | 34.59 | 36.69 |
| grok | normalized_capped | 60.44 | 56.80 | 47.12 | 59.03 | 67.67 | 69.25 |

The primary E1 result is positive for Ideal and Top-1 on both models. Oracle Top-20 has the highest raw mean, but extra candidates create more opportunities for retrospective selection. This is a diagnostic upper opportunity, not expected online performance. The historical raw reference structure is retrieved at Top-1 for 299/900 cursors, Top-3 for 555/900, Top-20 for 857/900 and anywhere for 885/900. Coverage is not prediction accuracy.

## 3. Why does guidance improve raw precision?

### 3.1. The scoring mechanism and output length

The primary score is SacreBLEU 2.6.0 `precisions[0]` with tokenizer 13a, not full BLEU. It divides clipped unigram overlap by the number of prediction tokens. For prediction P and reference R, the numerator is the sum over token types of min(count_P, count_R). Extra tokens can lower precision even when the predicted prefix is correct; token order is not assessed. For an illustrative one-token reference `int`, `int main ( )` scores 25%, while `int` scores 100%. Both start correctly. This is not an actual sample.

Reference fragments are short: 445/900 contain one token and 723/900 at most five. Ideal output is shorter on average in every one of the 18 model/language groups.

| Model | Without mean tokens | Ideal mean tokens | Reduction |
|---|---:|---:|---:|
| Luna | 55.67 | 29.23 | 47.49% |
| Grok | 40.61 | 25.47 | 37.28% |

Four evaluation views distinguish raw scoring (E1), oracle reference-length capping (E2), complete Markdown wrapper removal (E3), and both (E4). Capping truncates prediction tokens without padding; it uses hidden reference length and is not a deployable stopping mechanism. All original responses remain unchanged.

| Model | E1 Ideal−Without | E2 | E3 | E4 |
|---|---:|---:|---:|---:|
| Luna | +12.59 | −1.71 | +12.59 | −1.71 |
| Grok | +5.92 | +3.83 | +5.43 | −3.64 |

There are 123 model-case pairs with raw improvement and capped decline (CP-03). Grok produced 1,500 complete outer wrappers removed by the diagnostic and 64 ambiguous fence sequences retained. For Grok, capping alone leaves a positive difference, but combining it with wrapper normalization reverses the difference. These observations support length and formatting sensitivity, rather than proving that all gains arise from those mechanisms. The stopping instruction is a confound.

### 3.2. Actual prediction behavior

The token-level behavior audit distinguishes exact completion, correct reference prefix followed by extra output, correct but incomplete prefix, incorrect output, and empty output. Counts below use 2,700 generations per model/condition, not 2,700 independent cursors.

| Model / condition | Exact | Correct prefix + extra | Incomplete | Incorrect | Empty |
|---|---:|---:|---:|---:|---:|
| Luna Without | 138 | 1,552 | 0 | 1,009 | 1 |
| Luna Ideal | 316 | 1,279 | 3 | 1,102 | 0 |
| Grok Without | 95 | 895 | 0 | 1,710 | 0 |
| Grok Ideal | 129 | 900 | 0 | 1,671 | 0 |

Exact completion becomes more frequent with Ideal, even though Luna also produces more incorrect outputs. This prevents a blanket conclusion that guidance is useless. It is the distribution of behaviors, not just the mean precision, that changes.

### 3.3. Traceable actual reversal example

C, Luna, `chapter_8/exercise_8_05/fsize.c`, byte 2659, case `4e385412da16d9db4aa54857`. Reference text is `"%c"`; ideal structure is `" string_content "`. Without repetition 2 begins with the exact reference and continues with the rest of a printf expression (175 tokens, raw 2.29%, capped 100%). Ideal repetition 3 starts with `(st_mode & S_IWUSR)` instead and later includes matching reference tokens (172 tokens, raw 2.33%, capped 0%). Across the three repetitions, Without raw precision averages approximately 1.50% and capped 66.67%; Ideal raw averages 2.31% and capped 0%. The raw gain here coexists with a worse initial continuation. Full unedited responses and task identities are in CP-03 `output_by_task.csv`. This is an illustrative observed reversal selected from the diagnostic, not a representative random draw.

## 4. Did the original candidate collection cause the result?

### 4.1. What was actually wrong?

CP-04 found ten punctuation mismatch flags (eight Ruby, one PHP, one C++). Flags are not ten proven parser errors. Excluding these cases did not materially alter the overall conclusion. Native inspection then reproduced the original collector and isolated multiple issues:

| Issue | Evidence and correction |
|---|---|
| Extra-node byte offset | Skipping extras without advancing the temporary byte offset could locate a reference at the wrong cursor. PHP Runner.php historical offset 232 is inside a comment; the corrected closing-brace offset is 263. The original frozen cursor is not relocated. |
| Text serialization | Line-based conversion of multiline native text can lose boundaries. Explicit byte spans preserve source coordinates; noncontiguous fragments are not blindly concatenated. |
| Extra-node emission | Guarding extra-node emission changes collected records, without introducing a new ranking algorithm. |
| Ruby symbol identity | Raw IDs 140 and 10 can share the public name `)` even though string terminators are context-dependent. The raw name alone does not establish a parse error. IDs are diagnostic, not ranking keys. |

The isolated V0–V4 work preserved the original baseline, corrected offsets and emission, added spans and raw IDs. V4 preserves the V3 projection on ten fixtures; 35 paired successful files and one matched skip in a 36-file multilingual smoke test, with 180/180 mode-0 state queries matching, support fixture-level parity. This is not a universal proof of parser equivalence.

### 4.2. What changed in the database and rankings?

Original state–structure pairs: 57,942; corrected: 54,710 (3,232 removed, no new pairs). Total frequencies decrease from 38,664,036 to 37,384,666. The same name-based frequency ranking remains in use. Corrected collection also has coverage differences, including matched PHP native failures, JavaScript empty-report changes and a Ruby flattened-path collision. These limit attribution to a single native modification.

At the same 900 frozen cursors, deduplicated retrieval states match. Ordered candidate lists change at Top-1 in 9 cases, Top-3 in 93, Top-10 in 275, and Top-20 in 414. Historical raw reference coverage changes from 299 to 302 at Top-1, 555 to 572 at Top-3, 803 to 810 at Top-10 and 857 to 853 at Top-20. Corrected references: 811 unchanged texts, 80 changed, 9 missing at the original cursor. No cursor is moved to a nearby reference.

The reference correction and ranking correction are distinct interventions. Database size or coverage change alone is not evidence of better completion. The robustness experiment explicitly separates them.

## 5. Corrected robustness results

The corrected results use 891 matched cursors per model; the nine missing references remain in the original main study.

| Model | Metric | Without | Ideal | Top-1 | Top-3* | Top-10* | Top-20* |
|---|---|---:|---:|---:|---:|---:|---:|
| luna | raw | 24.61 | 37.42 | 33.26 | 41.47 | 47.89 | 49.70 |
| luna | capped | 77.73 | 76.04 | 72.50 | 80.00 | 84.77 | 86.43 |
| luna | normalized_raw | 24.61 | 37.42 | 33.26 | 41.47 | 47.89 | 49.70 |
| luna | normalized_capped | 77.73 | 76.04 | 72.50 | 80.00 | 84.77 | 86.43 |
| grok | raw | 23.87 | 29.99 | 25.28 | 31.68 | 37.76 | 39.56 |
| grok | capped | 52.16 | 56.13 | 46.96 | 58.02 | 65.69 | 67.19 |
| grok | normalized_raw | 24.94 | 30.44 | 25.67 | 32.40 | 38.60 | 40.52 |
| grok | normalized_capped | 62.29 | 58.93 | 49.18 | 61.44 | 69.80 | 71.35 |

### Separating the sources of score changes

| Model | Condition | Sample restriction S1−S0 | Reference-only S2−S1 | Ranking/output S3−S2 |
|---|---|---:|---:|---:|
| luna | without | +0.11 | +3.90 | +0.00 |
| luna | ideal | +0.24 | +3.98 | +0.00 |
| luna | top1 | +0.16 | +3.90 | -0.15 |
| luna | oracle_top3 | +0.20 | +3.85 | +0.26 |
| luna | oracle_top10 | +0.26 | +3.55 | +0.12 |
| luna | oracle_top20 | +0.28 | +3.54 | -0.06 |
| grok | without | +0.14 | +4.20 | +0.00 |
| grok | ideal | +0.19 | +4.34 | +0.00 |
| grok | top1 | +0.15 | +3.88 | -0.18 |
| grok | oracle_top3 | +0.19 | +4.18 | +0.31 |
| grok | oracle_top10 | +0.25 | +3.76 | +0.08 |
| grok | oracle_top20 | +0.24 | +3.67 | -0.04 |

All changes are percentage points. S0 = original 900; S1 = original predictions and references on the matched 891; S2 = same predictions scored against corrected references; S3 = corrected references and candidate rankings. Of 39,690 corrected tasks, 38,554 reuse payload-identical historical generations (31,300 same-condition and 7,254 cross-rank), and 1,136 use new generations. Reuse is one-to-one, based on payload equality without inspecting prediction quality. The absolute raw score changes mainly arise from reference scoring, whereas changing ranked guidance and resulting outputs has a much smaller aggregate effect. S3−S2 is not a controlled causal estimate because newly collected outputs may reflect stochastic variation or provider drift.

### Uncertainty and robustness of the main result

| Model | Corrected contrast | Mean pp | 95% CI |
|---|---|---:|---|
| Luna | Ideal−Without E1 | +12.81 | [11.12, 14.50] |
| Grok | Ideal−Without E1 | +6.12 | [4.94, 7.34] |
| Luna | Ideal−Without E4 | −1.69 | [−3.42, 0.04] |
| Grok | Ideal−Without E4 | −3.36 | [−5.64, −1.13] |

Intervals are from 10,000 language-stratified source-file cluster bootstrap resamples, conditional on observed outputs. Luna's E4 interval includes zero; Grok's does not. Neither interval isolates the causal effect of structural information. The original pattern survives correction: positive raw gains but no positive average E4 gain. The corrected collector does not explain away length and formatting sensitivity.

## 6. What can we conclude?

- **Structural guidance improves the original raw metric** under the tested prompt protocols. Ideal guidance also increases exact-completion counts; the results do not establish universal failure of guidance.
- **Raw precision is not sufficient to judge next-fragment quality.** Short references, extra output, unordered overlap, wrapper formatting, and the guided stopping instruction affect the result. E4 is a diagnostic, not a replacement primary metric or deployable completion method.
- **The original HJ collection has consequential data-quality issues**, but correcting them does not remove the main pattern. The corrected ranking uses the same frequency rule and the original study remains primary.
- **Higher Top-K oracle scores demonstrate opportunity**, not a validated selection algorithm. Ideal guidance is also reference-derived and not deployable as tested.

The evidence concerns this adaptation, these models, and this selected cohort. It does not prove a bug in Monir's original evaluation or establish semantic correctness of completions. There is no exhaustive compile/execute validation, factorial stopping-instruction control, probability sample, or repeated provider-snapshot control. A future factorial experiment with identical stopping instructions across guidance conditions, order-sensitive metrics and a reference-independent selector would address these open questions; it is not required to report the completed study.

## 7. Evidence integrity and reproducibility

The historical implementation is frozen at `5f0360f` (`research-frozen`). Refactored experimental inputs were audited at commit `500d68c880c29a1a4966ca3199bb7ca33dc7eb27`. All 900 cursor identities, 1,800 model-case records and 40,422 task fingerprints were matched. All 40,422 saved scores were independently recalculated in 1,654 manifest groups, with zero discrepancies at the stated numeric tolerance. All 166 tests and six subtests passed. A native C preparation smoke test reproduced all 19 eligible cases with only creation timestamps changed. This verifies input and evaluation parity, not fresh stochastic API response equivalence or universal native correctness.

| Evidence | Location / artifact |
|---|---|
| Original behavior and length diagnostics | CP-03-Analysis.zip; CP-03-Actual-Outputs.zip |
| Formatting and reference diagnostics | CP-04-Analysis.zip and native investigation archives |
| Database and frozen ranking comparison | CP-05C-Database-Comparison-Inputs.zip; CP-05D-Frozen-Cohort.zip |
| Corrected payload and evaluation | CP-06BC-Payload-Audit.zip; CP-06F-Final-Analysis.zip |
| Compact quantitative tables | [research/results](research/results/README.md) |
| Complete case-level data | [research/cohort/enriched](research/cohort/enriched/README.md) |
| Detailed root causes | [Problems and findings](docs/PROBLEMS_AND_FINDINGS.md) |
| Reproducibility evidence | [REPRODUCIBILITY.md](REPRODUCIBILITY.md); [R6 final checks](research/reports/R6_FINAL_CHECKS.md) |
| Archive locations and hashes | [Artifact index](docs/ARTIFACT_INDEX.md) |

**Bottom line for discussion:** the most defensible interpretation is a metric- and protocol-dependent benefit of structural guidance, not a demonstrated general improvement in token prediction attributable solely to structural candidates. Native collection corrections improve the integrity of the robustness analysis, but the principal finding remains unchanged.
