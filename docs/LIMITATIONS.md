# Limitations and threats to validity

## Construct validity

Unigram precision measures clipped token overlap divided by output length, not syntactic validity, semantic equivalence, compilability, usefulness or ordered continuation accuracy. Shorter predictions can improve precision without improving first-token correctness. The reference is a fragment derived from HJ collection, not necessarily a complete expression or statement. Alternative correct completions may be scored poorly. Reference-length capping uses ground truth and is diagnostic only; it does not demonstrate a practical stopping method. Normalization only removes complete outer Markdown wrappers, not all formatting or explanation artifacts.

## Internal validity

Guided and unguided prompts differ in structural information and stopping instructions. Their effects cannot be separated by the existing design. Ideal guidance uses a reference-derived structure and is an oracle. Retrieved Top-K oracle selects a best output retrospectively using the reference; it is not a deployable selector and has more opportunities than Top-1. Repetition counts differ across conditions. The corrected collection bundles several changes and has some source coverage differences; individual effects cannot be attributed exclusively to one patch. Nine missing corrected references are excluded only in the matched robustness analysis. Reused payloads are identical by construction, but unmatched generations were produced later, without contemporaneous control reruns; model drift and stochastic variation may affect contrasts.

## External validity

The nine-language cohort is balanced and lexical/file-diverse, not a probability sample of the full 365,510 eligible positions or software development tasks. Language-specific token budgets, grammar versions, corpus style and model endpoints limit generalization. Historical sources may overlap with model training data; contamination was not assessed. A single observed continuation is not the only correct one. The work does not establish results for other models, retrieval algorithms or production IDE workflows. Public model availability and exact future behavior are not guaranteed.

## Measurement and statistical uncertainty

SacreBLEU 13a was designed for text tokenization, not language-specific syntax. It can split code tokens in ways different from Tree-sitter or model tokenizers. Mean per-cursor precision is not corpus BLEU or pooled token precision. Bootstrap confidence intervals use 10,000 language-stratified source-file cluster resamples and are conditional on observed generations. They do not account for provider drift, unobserved sampling variability, all multiple comparisons or corpus selection bias. Negative normalized capped effects should not be generalized into a claim that structural guidance never helps.

## Collection and implementation

Ruby public symbol names can be lossy; numeric IDs and spans aid diagnosis without changing ranking keys. PHP native abort root cause is unresolved. Ruby flattened filename collision leaves historical provenance uncertainty. Full corrected collection does not certify all parser semantics. Native smoke parity of 19 cases concerns one C file; it is not a fresh full-corpus installation test. All 40,422 historical tasks and scores were reproduced offline, not regenerated from providers. External corpus/grammar availability and redistribution permissions need verification on a new machine. Earlier historical paths and version names are preserved for provenance rather than silently rewritten.

## What can be concluded

Under the documented protocol, ideal guidance improves raw unigram precision; this effect is sensitive to output length and formatting and persists as a measurement issue after corrected collection. The study supports careful interpretation and further controlled research, not universal efficacy, a proven defect in another author's method, or a deployable oracle selector.
