# Experimental protocol

## Inputs and collection

HJ's LEARN split provides state-to-structure frequencies; TEST provides cursor locations and historical references. Original collection outputs remain primary. Native mode 0 retrieves parser states at the cursor. Deduplicate states in encounter order, sum frequencies for identical raw structure strings, and sort by descending frequency with stable encounter-order ties. Do not use the reference rank to choose deployable guidance. Automatic and verified manual mappings turn grammar token labels into readable strings; raw structures remain preserved.

## Cohort and models

Nine languages, 100 frozen eligible cursors each, two models, 1,800 model-case pairs. The original selection is lexical/file-diverse, excludes the primary six-cursor pilot, and is not probability sampling. Both models use identical selected manifests. Exact IDs are in `research/cohort/manifests/`; the old `docs/main_study_cohort.csv` is an earlier 60-cursor study, not the final cohort. Study seed and exclusions are recorded in the manifests.

Historical model identifiers: `gpt-6-luna` (`--model luna`) and `grok-4.20-0309-non-reasoning` (`--model grok`). The alias `gpt` points to GPT-4o, not Luna. Temperature 0.5, maximum output tokens 512, prefix completion, fragment-v2 profile. Fixed prefix token limits using o200k_base are C 2048, C++ 1024, Haskell 2048, Java 1024, JavaScript 8192, PHP 512, Python 512, Ruby 256, Small Basic 128. These are language-specific budgets derived from population profiling, not reference lengths. The prefix is the source before the byte cursor; suffix and reference text are not provided as ordinary inputs.

## Generation conditions

| Condition | Input | Repetitions per cursor |
|---|---|---:|
| Without | Prefix and unguided instruction | 3 |
| Ideal | Prefix and reference-derived readable structural label | 3 |
| Retrieved rank r | Prefix and readable candidate at raw rank r | 1 per nonempty rank up to 20 |

Raw empty structures are skipped without renumbering; not every case has 20 usable candidates. Total 20,211 accepted tasks per model. Guided instructions include a requirement to stop after the specified structure, so this is a comparison of prompt protocols, not an isolated structural-information intervention. Ideal is an oracle and may contain literal grammar tokens but does not pass the full reference text or reference token count as an independent input. A model may return more or fewer tokens than the reference. Accepted token-limited outputs are retained; request attempts and accepted tasks differ.

## Measurement

Primary raw score: SacreBLEU 2.6.0, 13a tokenizer, `precisions[0]`, clipped unigram overlap divided by prediction token count (0 for empty predictions). For token multisets P and R, numerator is sum over tokens of min(count_P, count_R). This is not BLEU, and no brevity penalty or order sensitivity is implied by unigram precision. Diagnostic E2 truncates the prediction token sequence to the reference token length, without padding. E3 removes a complete outer Markdown wrapper; E4 combines normalization and capping. Ambiguous fences remain intact. Capping is an oracle transformation, not a generation stopping rule. Exact completion, correct prefix plus extra output, first-token match, longest common prefix, recall and F1 provide complementary diagnostics.

Aggregate repetitions at the cursor level before averaging across cursors. Report original balanced 900-cursor cohort separately from matched 891. Top-K oracle is a metric-specific maximum over separately generated available ranks up to K; no simultaneous prompting or real selector. Increasing K increases selection opportunities.

## Robustness workflow

Reproduce original native output, diagnose reference boundaries and extras, isolate corrected collector, preserve raw symbol names and IDs/spans as diagnostics, rebuild the corrected candidate database using the same frequency rule, and query the same frozen cursors. Exclude nine missing corrected references only from paired robustness analysis. No cursor relocation. Reuse a historical output only when the provider payload is identical, one-to-one and without looking at prediction quality. Generate only unmatched payloads. Compare S0 original full, S1 original matched, S2 reference-only, S3 corrected. See `PROBLEMS_AND_FINDINGS.md` and `RESEARCH_FINDINGS.md`.

## Integrity and inference

Historical manifests and checksum chains tie sources, prepared cases, responses and scores. The clean implementation reproduced all 40,422 task fingerprints and all saved scores. This demonstrates reproducibility of inputs and evaluation, not identical stochastic responses in a fresh provider run. Bootstrap intervals use 10,000 language-stratified source-file cluster resamples conditional on observed outputs. No model drift control runs were performed.
