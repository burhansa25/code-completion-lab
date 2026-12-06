# Nine-language portal: installation and validation (v3 experimental)

This is a NEW protocol, NOT a retroactive change to frozen C/Small Basic
`fragment-v1` results or the `v1.0.0` tag. Do not report untested HJ
languages as end-to-end validated. The HJ extension's published candidate
resources cover **C, C++, Haskell, Java, JavaScript, PHP, Python, Ruby, and
Small Basic**. TypeScript is not included in the nine-language registry.

## Prerequisites / WSL

From the Code Completion Lab root, inside an activated `.venv`:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -q
python run.py --help
python prepare_batch.py --help
```

External resources live in a separate HJ workspace (often `$HOME/PL`). **Before
preparation**, each language needs a compatible local Tree-sitter HJ parser,
grammar, HJ candidate database, source files and source-matched TEST reports.
`prepare_batch.py` does not generate these resources or train an LLM.

## Generic HJ preparation: per-source-file outputs

Substitute all paths for your machine. **This command is offline**:

```bash
python prepare_batch.py \
  --language python \
  --hj-base "$HOME/PL/codecompletion_benchmarks/smallbasic" \
  --source-dir "$HOME/PL/codecompletion_benchmarks/python/TEST" \
  --report-dir "$HOME/PL/codecompletion_benchmarks/smallbasic/tree-sitter/reports/python" \
  --grammar "$HOME/PL/tree-sitter-python/python.so" \
  --executable "$HOME/PL/codecompletion_benchmarks/smallbasic/tree-sitter/TreeSitterCutFile" \
  --database "$HOME/PL/code-completion-extension/resources/python/candidates.json" \
  --out results/hj-batch/python
```

These paths are **examples**, not a promise that every listed file exists.
Use `--file relative/path.py` to limit to one report. A `summary.json`
references one `cases.jsonl` per source under `files/`, plus raw
`prepared.jsonl`, `prepare.log`, checksums, and exclusion counts. It fails
closed on incomplete report pairing or missing HJ assets. This portal is
conceptually equivalent to the older C batch *organization*, with a generic
language registry. The existing `prepare_c_batch.py` still exists for
historical reproductions.

## Manual mapping review before generation

Read-only inventory; never edits the HJ database:

```bash
python -m benchmark_v2 mapping-audit \
  --language all \
  --resources-dir "$HOME/PL/code-completion-extension/resources" \
  --export results/audits/hj_tokens.csv \
  --review-dir results/audits/review_templates
```

The templates have `status: needs_review`. A person must inspect raw grammar
patterns and set `status: verified`, with an explicit label, **only** when the
mapping is unambiguous. Pass an approved JSON using
`prepare_batch.py --manual-mapping /path/to/reviewed_python.json`. Both HJ
and manual mapping file hashes are preserved in prepared cases; no candidate
rank/frequency/reference is overwritten. Unknown generated tokens are
excluded, rather than guessed and sent to models.

## Fixed token budget (new protocol)

The new `run.py` defaults to `--context fixed --context-token-budget 2048`,
measured using `o200k_base`. This is a common *measurement* tokenizer, not a
claim that each provider counts tokens identically. 2048 is an initial
configuration, **not an empirically finalized budget**. Assess different
budgets before paid multi-language evaluation:

```bash
python -m benchmark_v2 prefix-audit \
  --language python --batch-dir results/hj-batch/python \
  --export results/audits/python_prefix_lengths.csv
```

The audit computes prefix length and clipping rates at 1024/2048/4096.
Changing this policy changes the protocol and run ID. Legacy `run_c.py` and
`run_smallbasic.py` keep the previous defaults.

## Prepare and run one smoke cursor

Prepare (NO API; `run.py --language python` alone also does a safe dry-run):

```bash
python run.py --language python --batch-dir results/hj-batch/python \
  --scope smoke --stage prepare --model gpt \
  --context fixed --context-token-budget 2048
```

Generate **paid** completions ONLY after reviewing the prepared case and
`--max-api-requests` budget:

```bash
python run.py --language python --batch-dir results/hj-batch/python \
  --scope smoke --stage run --model gpt --yes
```

The new portal requires `--yes` for **all** paid generation stages. A
requested number of 200 API calls is a hard safety ceiling, NOT a batch size
or an instruction to run the first 200 of an enormous Full Scope run.

```bash
python -m benchmark_v2 results --scope smoke
python -m benchmark_v2 audit --language python --model gpt --scope smoke
```

## Reference-length-capped evaluation: ORACLE diagnostic, never primary

Once generated responses exist:

```bash
python -m benchmark_v2 length-audit \
  --run-dir results/v2/python/gpt4o/smoke/ACTUAL_RUN_ID \
  --export results/audits/python_length_oracle.csv
```

This read-only report computes raw unigram precision, capped unigram
precision (trimmed to the tokenized **reference length**), prefix match,
reference/prediction token counts, and extra generated tokens. Because it
knows the answer's length **after** generation, it is **not a deployable
system metric** and must never replace the original SacreBLEU 1-gram
precision, BLEU, or SequenceMatcher scores. Trimming also does not guarantee
correctness and can reduce scores.

## Validation and scientific guardrails

* The nine-language registry is a configuration surface, **not** proof that
  nine languages' native parsers, reports, token mappings and API results work.
* Raw HJ DB, source, report, grammar, parser are external reproducibility
  dependencies. Use exact versions/hashes and document missing reports.
* The new prompt profile is `fragment-v2`, not frozen `fragment-v1`.
* Do NOT run full-corpus paid generation until the first third-language
  end-to-end offline HJ preparation, mapping approval and budget audit pass.
* The prior v1.0.0 main-study raw results and published CSVs are immutable.
