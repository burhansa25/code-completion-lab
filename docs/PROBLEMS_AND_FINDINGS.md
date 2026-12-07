# Problems, investigations and findings

This document distinguishes a reproduced observation, an inferred mechanism, and a correction. The original benchmark is retained throughout. Checkpoint identifiers are historical evidence labels rather than new features.

## 1. Integration and preparation

The original HJ pipeline has external corpus, native grammar libraries, Node-dependent grammar generation and local path assumptions. Duplicate folder names and hardcoded paths caused setup failures. We separated external native collection from Python benchmark preparation and used explicit asset paths and checksums. The unified portal does not recollect the candidate database. Early C/Small Basic smoke tests established wiring, not final results. Nine-language manual mapping review avoids guessing unresolved grammar-token labels. C++ CP1252 files require a reviewed encoding manifest and source hash validation; decoding errors are not fixed by modifying source bytes. The final historical prepared batches report zero preparation failures across 2,314 source files.

## 2. CP-01/02: evaluation integrity and length

The primary metric is SacreBLEU's first precision component, not full BLEU. CP-02 independently checked tokenization and capped precision for 40,422 tasks. The raw score rewards shorter output when the overlapping reference tokens stay the same. For example, an illustrative one-token reference `int` and prediction `int main ( )` give 25% raw precision, while `int` gives 100%; both start with the correct token. Conversely `main int` can receive nonzero precision despite starting incorrectly. These examples explain the mechanism, not actual experimental samples. The oracle cap compares the first reference-length tokens without padding. It cannot be used as a realistic prediction stopping rule.

## 3. CP-03: output behavior

All 18 language/model groups have shorter mean Ideal output than Without. There are 123 model-case reversals (raw improves, capped declines). The evidence supports a length-related explanation, but guidance also changes the instruction to stop, so its informational contribution cannot be isolated. The behavior audit distinguishes exact completion, correct prefix with extra tokens, correct incomplete output, incorrect and empty output. First-token and longest-common-prefix diagnostics supplement unordered overlap. CP-03 does not establish a bug in Monir's original evaluation. Reference lengths are often very short; this makes the denominator effect particularly relevant.

| Model | Without mean tokens | Ideal mean tokens |
| --- | --- | --- |
| luna | 55.67 | 29.23 |
| grok | 40.61 | 25.47 |

## 4. CP-04: wrapper and reference diagnostics

Grok returned complete Markdown wrappers and ambiguous fence sequences. Complete outer wrappers were removed only in the secondary normalization analysis; ambiguous cases remained intact. The original outputs and raw scores were not rewritten. The wrapper audit counts are {('grok', 'ambiguous_fence'): 64, ('grok', 'removed_outer_wrapper'): 1500, ('grok', 'unchanged'): 18647, ('luna', 'unchanged'): 20211}. The combined cap and normalization reverses the raw Ideal−Without advantage for both models. Source/report/mapping consistency checks in CP-04 pass for all 900 cases, but that audit explicitly does not validate parser semantics. Ten punctuation mismatch flags triggered native inspection; they are diagnostic flags, not ten proven parser defects. Exclusion sensitivity does not materially change the overall result.

### Flagged cases from the reference audit

| Language | Source | Byte offset | State | Raw structure | Reference (escaped) |
| --- | --- | --- | --- | --- | --- |
| cpp | Absolute-Cpp-Solutions-master/Chapter 3/Self-Test Exercises/4.cpp | 73 | 8096 | { } | "{\r" |
| php | php-8-objects-patterns-practice-main/src/ch04/batch06_8/Runner.php | 232 | 81 | } | "s" |
| ruby | ruby5-code/code/trouble/profileeg1.rb | 418 | 5038 | ) | "\"" |
| ruby | ruby5-code/code/tut_classes/stock_stats/csv_reader.rb | 390 | 5096 | ) | "\"" |
| ruby | twgr-master/ch15/string.rb | 257 | 5096 | ) | "\"" |
| ruby | ruby5-code/code/sorbet/aaagmnr/spec/aaagmnr/options_spec.rb | 784 | 5038 | ) | "\"" |
| ruby | twgr-master/ch12/dir_ops.rb | 208 | 5096 | ) | "\"" |
| ruby | ruby5-code/code/tut_modules/pin_head.rb | 400 | 5096 | ) | "\"" |
| ruby | ruby5-code/code/gems/anagram.rb | 454 | 5096 | ) | "\"" |
| ruby | ruby5-code/code/unittesting/bdd/3/ts_spec.rb | 976 | 5096 | ) | "\"" |

## 5. CP-04D/E: native causes and isolated corrections

Original native collector commit: `ffb73f2a09685acb9e31802d63b2fe9e002b7f02`. Ten original native output files were reproduced byte-for-byte using V0. The original converter documents candidate_text as debugging/display data. Treating this representation as the benchmark reference requires independent boundary validation.

- Text serialization: raw lexeme dumps can contain newline characters; line-based conversion can lose multiline text or confuse byte and character lengths. The C++ flagged structure `{ }` has separated spans, so a contiguous reference includes intervening source. Concatenating noncontiguous lexemes is not equivalent to contiguous completion.
- Offset accounting: skipping extra subtrees without advancing the temporary byte offset can point at earlier text. In the PHP Runner.php example, the historical cursor is 232 while the corrected closing-brace position is 263. Preserve the historical cursor; do not replace it with the nearby corrected cursor.
- Ruby symbol identity: `_string_end` (ID 140) and anonymous right parenthesis (ID 10) may share the public name `)`; scanner context and aliases determine the actual string terminator. A quote reference with raw structure `)` is not by itself evidence of an incorrect parse tree. Numeric IDs preserve diagnostic identity but do not become new ranking keys.

| Version | Isolated modification | Purpose |
|---|---|---|
| V0 | Original collector | Reproduce baseline |
| V1 | Advance offset when skipping extras | Correct source coordinates |
| V2 | Guard against emitting extra nodes | Avoid unintended extra structure emission |
| V3 | Explicit byte spans | Preserve multiline and noncontiguous boundary evidence |
| V4 | Append raw numeric symbol IDs | Distinguish lossy public-name representations |

V4 preserves the V3 projection on the ten fixtures. The 36-file multilingual smoke comparison has 35 paired successful files and one matched Small Basic skip; mode-0 state comparison passed 180/180 queries. This is evidence for fixture-level parity, not proof of parser equivalence for every program. No further native change is necessary for the reported experiment.

## 6. CP-05: full corrected collection and adapter issues

The corrected collector runs in an isolated workspace. LEARN aggregation still uses HJ name-based structure frequencies, not numeric IDs or a novel ranking rule. Python adapter fixes handle multiline headers using explicit metadata markers; checkpoint migration is hash-guarded. PHP native failures are matched between original and corrected collectors where observed (invalid pointer / abort); root cause is not fully established. Ruby flattened report filenames can collide: `lib/rack/protection.rb` and `lib/rack_protection.rb` within the same Sinatra corpus. Corrected collection preserves distinct paths; the historical winner cannot be inferred solely from filename. JavaScript has 15 historically nonempty paths that are empty under corrected collection. These are coverage differences, not evidence of a new ranking algorithm.

| Language | LEARN planned | TEST planned | LEARN ok | TEST ok |
| --- | --- | --- | --- | --- |
| c | 716 | 106 | 716 | 106 |
| cpp | 1494 | 187 | 1493 | 187 |
| haskell | 3146 | 155 | 3146 | 155 |
| java | 5806 | 205 | 5805 | 205 |
| javascript | 21978 | 130 | 21755 | 130 |
| php | 3556 | 552 | 3481 | 523 |
| python | 5940 | 486 | 5519 | 473 |
| ruby | 7306 | 509 | 7285 | 508 |
| smallbasic | 6263 | 27 | 4156 | 27 |

Original and corrected state/structure counts differ; see recomputed DB table in RESEARCH_FINDINGS. Same 900 frozen cursors yield matching deduplicated retrieval states in CP-05D. Ordered top-20 lists change in 414 cases, top-1 in 9. The final corrected reference comparison is 811 unchanged, 80 changed and 9 missing. Earlier CSV comparison overstated text changes because newline serialization alters CR representations; compare original prepared JSON text instead.

## 7. CP-06: corrected evaluation

The original and corrected payloads were matched one-to-one before observing response quality. Of 39,690 corrected tasks, 38,554 reuse original predictions and 1,136 require new generation. Corrected evaluation contains both reference changes and ranking changes; S0/S1/S2/S3 separates these as far as available evidence permits. New API calls were collected later, without matched control reruns; model drift remains a limitation. The raw gain persists and normalized capped gain remains negative on average. Correcting extraction/database issues therefore does not explain away the primary length/format sensitivity.

## 8. Repository refactoring and reproducibility

Historical implementation frozen at `5f0360f`. Clean preparation and runner preserve original artifacts and isolate new results. Frozen cohort loading checks identities and batch hashes rather than resampling. The earlier 60-row cohort CSV is archived in meaning, not treated as the final cohort. All-language execution preflights combined planned requests; budget is task count, not a strict HTTP retry limit. Historical GPT alias is `luna`, not `gpt`. Investigation scripts preserve byte contents and historical filenames because migration depends on source hashes. Final WSL verification: 166 tests plus six subtests, 1,800 identical model-case records, 40,422 matching reconstructed tasks, 40,422 independently reproduced scores in 1,654 groups. One C native smoke source produced 19 matching cases with only `created_utc` changed. These checks establish refactor parity, not a new independent LLM experiment.

## Evidence boundaries

The original authors' complete research claims were not independently reproduced. Native corrections are sensitivity checks on our adapted benchmark. No compilation/semantic validation of all LLM completions or independent reruns across provider snapshots were performed. Consult LIMITATIONS before generalizing.
