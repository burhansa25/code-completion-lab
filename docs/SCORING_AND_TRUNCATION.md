# Scoring, truncation and oracles

[Documentation menu](../README.md#documentation-menu--understand-the-research) · [Actual cases](EXPERIMENTAL_CASE_STUDIES.md) · [Protocol](EXPERIMENTAL_PROTOCOL.md)

## 1. Three unrelated token systems and limits

| Mechanism | Code | Purpose |
|---|---|---|
| Source prefix limit | `cases.py::fixed_prefix`, `last_n_lines`, `context_parts` | Tiktoken `o200k_base`; retain the last N prefix tokens for fixed mode, preserving valid UTF-8 suffix. Cursor does not move. |
| API generation limit | `providers.py::payload_for`, `engine.py::response_status` | Historical maximum 512 provider tokens, `max_tokens` for xAI and `max_completion_tokens` for OpenAI-style provider. |
| Evaluation cap | `length_audit.py::measure`, `investigate.py::measure`, `robustness.py::evaluate`, `cp06d_rescore.py::score` | SacreBLEU 13a token list sliced to reference length. |

Tree-sitter grammar symbols are not Tiktoken IDs or SacreBLEU tokens. Historical fixed prefix budgets: C 2048, C++ 1024, Haskell 2048, Java 1024, JS 8192, PHP 512, Python 512, Ruby 256, Small Basic 128. They are source-prefix budgets, not entire prompt lengths. API token-limited nonempty outputs are accepted with status `token_limited`; a stopped empty output is accepted as `empty_completion`. The reference length is not sent as a stopping limit.

## 2. Primary metric (E1)

`benchmark/scoring.py::score_records()` receives accepted response records, obtains `references = [x["text"] for x in r["references"]]` and `pred = r["content"]`, and computes:

```python
bleu = BLEU(effective_order=True, tokenize="13a")
metric = bleu.sentence_score(pred, references)
row["sacrebleu_sentence_13a"] = metric.score
row["sacrebleu_unigram_precision"] = metric.precisions[0]
```

SacreBLEU version 2.6.0 is pinned. The primary metric is `precisions[0]`, not full sentence BLEU. For one reference, let count_P(t) and count_R(t) be token multiplicities. Precision = 100 × sum(min(count_P(t),count_R(t))) / number of prediction tokens. Empty prediction receives zero precision. The scorer also saves raw/stripped exact match and `difflib.SequenceMatcher` ratio. Full BLEU uses higher n-grams and brevity penalty; unigram precision does not. `effective_order` is not a truncation switch. The 13a tokenizer is text-based, not a language-specific lexer.

### Illustrative calculations (already tokenized)

| Reference | Prediction | Raw precision | Recall | Explanation |
|---|---|---:|---:|---|
| `int x = 5 ;` | `int` | 100% | 20% | Too short but all predicted tokens overlap. |
| `int x = 5 ;` | `5` | 100% | 20% | Wrong beginning can still score 100%. |
| `x + y` | `y + x` | 100% | 100% | Order is ignored. |
| `int` | `int main ( )` | 25% | 100% | Extra tokens enlarge denominator. |
| `int` | `return int ;` | 33.33% | 100% | Reference token occurs later, not at cursor start. |

The count is clipped, so repeated occurrences beyond the reference frequency do not earn extra matches. Recall, F1, exact prefix, first token, longest common prefix and behavior categories help distinguish these failures. Even those do not guarantee compilability or semantic equivalence.

## 3. Reference-length cap (E2)

Actual core of `benchmark/length_audit.py::measure()`:

```python
reference_tokens = bleu.tokenizer(reference).split()
tokens = bleu.tokenizer(response).split()
kept = tokens[:len(reference_tokens)]
capped = " ".join(kept)
# then re-score the capped text with SacreBLEU
cap = bleu.sentence_score(capped, [reference]).precisions[0] if kept else 0.0
```

The last assignment is written here with a local variable for clarity; the original returns the value under `CAP`. Python slicing truncates; SacreBLEU tokenizes and scores. If the model is shorter than the reference it is not padded. In the example `return int ;` vs `int`, the cap retains `return` and the score falls from 33.33% to zero. If the model starts correctly and adds tokens, capping can increase precision. This is an oracle diagnostic: reference length is only known to the evaluator. It does not fix short predictions, unordered overlap or the model's original output. Raw response files and primary scores are preserved. CP-02 checked the direct clipped-token computation against the re-tokenized SacreBLEU result for all 40,422 tasks.

## 4. Normalization and four policies

`benchmark/robustness.py::strip_wrapper()` uses a full match against a complete outer Markdown code fence. It removes only the wrapper (including optional opening language label) if the enclosed body does not contain another triple backtick. Ambiguous/incomplete/nested fences remain. It does not fix syntax, rename variables, remove comments, add code, normalize indentation or reorder tokens. All four policies use SacreBLEU 13a tokenization; normalized here means additional wrapper removal.

| Policy | Prediction transformation | Scope |
|---|---|---|
| E1 `raw` | None | Primary historical metric |
| E2 `capped` | Keep first reference-length 13a tokens, re-score | Length sensitivity |
| E3 `normalized_raw` | Complete outer fence removal | Format sensitivity |
| E4 `normalized_capped` | Remove complete wrapper, then cap and re-score | Combined sensitivity |

CP-04 found 1,500 removed wrappers and 64 ambiguous sequences, all from Grok; Luna had none flagged. `robustness.py::evaluate()` also computes direct clipped precision/recall/F1 and checks consistency with SacreBLEU. `investigations/evaluation/cp06d_rescore.py::metrics()` applies all four policies with the chosen original or corrected reference. CP-06F new tasks used an independent 13a/clipped-unigram calculation verified against all 38,554 reused tasks across four metrics (see private CP-06F README); it is not a claim that every new task directly invoked the SacreBLEU Python package.

## 5. Three uses of oracle information

- **Ideal guidance**: reference-derived structure, before generation, tests whether providing ideal structural information is useful. It does not guarantee a high score. `cases.py::prepare_case()` and `build_prompt()`.
- **Oracle length**: the evaluator knows reference length, after generation, to investigate excessive continuation. `length_audit.py::measure()` and robustness scripts.
- **Oracle best-of-K**: after scoring separately generated retrieved-rank outputs, take the maximum score among ranks up to K. `reporting.py::aggregate_case()`; Top-10 also in CP-06 analysis. There is no deployed best-output selector.

Rank before generation is the summed HJ count, not SacreBLEU. Each usable rank gets one request; Without and Ideal each get three. Maximum 26 accepted tasks per cursor/model; some ranks are unavailable or raw-empty, without rank renumbering. Oracle best-of-20 cannot be lower than best-of-10 for nested complete pools scored on the same cohort, but it has more opportunities and uses ground truth. We did not perform an equal-budget best-of-20 unguided baseline; do not attribute the entire oracle gain to grammar guidance.

## 6. Aggregation and implementation ownership

`engine.py` validates completion and calls `score_records`, writing `scores.csv`. `reporting.py::aggregate_case()` averages Without's three scores and Ideal's required repetitions, uses rank 1 for Top-1, and maximizes the complete set of planned ranks for oracle Top-K. Missing planned scores are not silently converted to a complete report. `compute()` aggregates cursor-level metrics (`micro_cursor`), averages within each source and then across sources (`macro_file`), or restricts to complete paired cursors (`paired_micro`). No corpus-level BLEU is computed as the main measure. `length_audit.py::report()` generates separate length reports; `investigate.py::measure()` adds detailed behavior metrics. `benchmark/__main__.py` exposes offline commands. The standard runner's reporting and the CP-03/04/06 investigation scripts are distinct.

## 7. Actual effect and interpretation

In the original study, Ideal minus Without (percentage points): Luna E1 +12.59, E2 −1.71, E3 +12.59, E4 −1.71; Grok E1 +5.92, E2 +3.83, E3 +5.43, E4 −3.64. Ideal outputs shorter in all 18 language-model groups; mean lengths Luna 55.67→29.23 and Grok 40.61→25.47 evaluation tokens. 445/900 references are one token, 723/900 at most five. 123 model-case pairs exhibit raw gain and capped decline. This supports measurement sensitivity, not proof of a causal effect of structure or a defect in Monir. Guided prompts include an additional stopping instruction. See the [findings](RESEARCH_FINDINGS.md) and [case studies](EXPERIMENTAL_CASE_STUDIES.md).

## 8. Commands and files

```bash
python -m benchmark results --root results/v6-main-study --scope study --metric unigram
python -m benchmark results --root results/v6-main-study --scope study --metric length
python -m benchmark length-audit --run-dir results/v6-main-study/c/grok/study/d156fd7935db0414
python -m benchmark length-audit --help
nl -ba benchmark/scoring.py
nl -ba benchmark/length_audit.py
```

Offline only; requires saved logs/reports for the exact run. `run.py --stage report` reconstructs report for the matching run configuration rather than starting an API generation. Full native/model reproduction requires private assets. Compact results live in `research/results/`; historical raw data in `results/v6-main-study/`; investigation outputs in `results/investigations/`.
