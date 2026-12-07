# CP-03 — Offline output investigation (v7)

## Preserved checkpoints

- CP-01: 9 languages, 2 models, 100 frozen cursors per language (900 unique positions, 1,800 model-case pairs), 40,422 planned tasks. All 18 runs produced complete raw and capped reports. The actual run IDs are fixed in `benchmark_v2/investigate.py`.
- CP-02: user-executed audit compared historical capped precision against direct clipped unigram overlap for all 40,422 accepted outputs: zero tokenization changes, zero score differences (tolerance 1e-8). Three C Luna examples with -100 pp capped difference were selected as extreme failures, not representative samples: `syscalls.c` (0 vs 1), `date_conversion_pointers.c` (30 vs 12/31), `itoa.c` (char vs int). These are reference-matching failures, not proof of a universal causal mechanism.
- CP-03: this toolkit. No original outputs, model settings, source files, generation hashes, or scores are changed. No API request is made.

## Execute in the existing v6f WSL repository

```bash
cd "$HOME/code-completion-lab"
source .venv/bin/activate
python -m unittest discover -s tests -v
python -u -m benchmark_v2.investigate --root results/v6-main-study --out results/investigations/CP-03
```

Check available disk first (`df -h /mnt/d /`). The report duplicates code/predictions for offline inspection and can be large. RAM use is bounded by one run at a time rather than all 40,422 tasks. Existing output directories are never overwritten. To repeat, use a new destination such as `CP-03-r2`. If an input integrity check fails, report the traceback; do not change frozen files to bypass it. Normal failures remove only the new temporary staging directory. A hard crash can leave a `.cp03-*` staging directory outside the study tree.

```bash
explorer.exe "$(wslpath -w "$PWD/results/investigations/CP-03")"
```

Open `investigation_report.html` in a browser. Keep `viewer_data/` beside the HTML; no server or internet is needed. Select language/model, case, two conditions, and repetition. The report shows original reference, full actual prompts, guidance, original response, capped 13a token view, removed tokens, and scores. No source text is inserted as HTML markup. The local data shards contain source code and model responses; review before sharing.

## Files

- `integrity_audit.json`: frozen run IDs, checksums, accepted counts, rejected attempt counts; cohort, task fingerprint and cross-model case parity checks. No claim of independent source-code validity or API billing audit.
- `truncation_audit.csv`: repeat of retokenization/direct precision comparison.
- `cp03_summary.csv`: per-run paired means and reversal counts; `raw_up_capped_down_count` is the number of cursors where mean Ideal raw > mean Without raw but mean Ideal capped < mean Without capped.
- `output_by_task.csv`: all accepted output records, original and capped text, removed tokens, structures, reference metadata, lengths, scores and behavior flags. Full prompts are available in viewer shards rather than duplicating them in this CSV.
- `output_by_case.csv`: 1,800 model-case rows; three-repetition means for Without and Ideal, single Top-1, per-cursor oracle Top-3/20 maxima and winning ranks separately for raw/capped precision (ties select lower rank).
- `behavior_summary.csv`: per condition/rank output-level behavior counts and rates, not oracle maxima. Denominator is number of generation outputs.
- `structure_analysis.csv`: per language/model/reference raw structure paired means. Small groups may be unstable.
- `retrieval_analysis.csv`: groups by exact raw Top-1 structure string equality (`0`/`1`), not parser-confirmed correctness. The task table also records readable structure equality.
- `reference_rank_analysis.csv`: groups by correct reference raw retrieval rank (`1`, `2-3`, `4-20`, `21+`, `not_retrieved`).
- `reference_length_analysis.csv`: groups by reference token length (`1`, `2-5`, `6-10`, `11+`).
- `representative_cases.json`: up to three positive, negative, and reversal extremes and five deterministic random cases per run; groups can overlap. Random sample is from selected cohort, not population probability sample.
- `investigation_report.html` and `viewer_data/`: all cases and all repetitions/ranks in local browser.
- `investigation_meta.json`: SHA256 of derived outputs and investigator source.

## Definitions

All token metrics use SacreBLEU 13a, not API tokens or Tree-sitter lexical tokens. Raw and historical capped precision are verified against the v6f report; any discrepancy fails the audit. Direct capped precision uses clipped token multiset overlap; recall divides clipped overlap by reference token count; F1 combines direct capped precision and recall. Empty predictions have zero precision/recall/F1. An empty tokenized reference is rejected explicitly rather than silently excluded. LCP percentage divides longest matching initial token sequence by reference token count. Exact prefix and first-token match are 0 or 100 per response. Length ratio is prediction/reference token count; `over_length`, `under_length` and `token_limited` are 0/100 flags. `markdown_fence_flag` detects literal triple backticks only.

Mutually exclusive behavior categories:

1. `exact_completion`: full token sequence equals reference.
2. `correct_prefix_extra`: complete reference token prefix plus extra tokens.
3. `correct_incomplete`: nonempty prediction is a strict prefix of reference.
4. `incorrect_prediction`: nonempty prediction diverges before reference is fully matched, even if some unordered tokens match.
5. `empty_output`: no 13a tokens.

These measure reference matching, not syntactic or functional correctness. No automatic claim of grammar compliance, natural-language hallucination, or semantic error is made. Actual grammar compliance requires parser/context-aware follow-up. Guidance prompts also contain additional instruction to instantiate one fragment and stop; the experiment does not isolate grammar information from that instruction. Reference-length truncation is oracle evaluation, not deployable stopping. Reference granularity/completeness remains a limitation. The toolkit adds descriptive diagnostics, not formal bootstrap confidence intervals or statistical significance tests.
