# Code Completion Lab

A multilingual benchmark of grammar-structure guidance for pretrained large language models. The project connects Hyeonjin's Tree-sitter candidate collection to a Monir-inspired code-completion evaluation. It does not train LLMs or introduce a new candidate-ranking algorithm. The original HJ pipeline is the primary study; corrected collection and evaluation constitute a separate robustness investigation.

**Start here:** [Final results](FINAL_RESULTS.md) · [Release and artifact policy](RELEASE.md) · [Reproducibility](REPRODUCIBILITY.md) · [Pipeline architecture](docs/PIPELINE_ARCHITECTURE.md) · [Frozen cohort](research/cohort/README.md) · [Enriched dataset](research/cohort/enriched/README.md) · [Investigations](investigations/README.md).

## Documentation menu — understand the research

Use the operational sections below to run the benchmark. Use these guides to understand, explain or audit the research without rerunning it.

| Guide | What it answers |
|---|---|
| [Research attribution and end-to-end design](docs/RESEARCH_ATTRIBUTION.md) | What comes from HJ, what is adapted from Monir, what we implemented, and what is not a replication. |
| [Retrieval and token mapping](docs/RETRIEVAL_AND_TOKEN_MAPPING.md) | Parser states, frequency ranking, grammar-based mapping, actual examples and validation. |
| [Scoring, truncation and oracles](docs/SCORING_AND_TRUNCATION.md) | Actual functions, SacreBLEU, E1–E4, aggregation, limitations and offline commands. |
| [Native collection correction](docs/NATIVE_COLLECTION_CORRECTION.md) | Plain-language C++/PHP/Ruby examples, V0–V4 changes, database impact and 900→891→871/20 accounting. |
| [Actual experimental case studies](docs/EXPERIMENTAL_CASE_STUDIES.md) | Saved responses where Without wins, Ideal wins, and a deep retrieved rank wins. |
| [Research checkpoint timeline](docs/RESEARCH_TIMELINE.md) | Before CP-01, all major CP checkpoints, and the final refactor/release. |
| [Final results](FINAL_RESULTS.md) · [Detailed findings](docs/RESEARCH_FINDINGS.md) | Aggregate results, robustness and interpretation. |
| [Protocol](docs/EXPERIMENTAL_PROTOCOL.md) · [Dataset](docs/EXPERIMENTAL_DATASET.md) · [Limitations](docs/LIMITATIONS.md) | Formal methodology and validity boundaries. |
| [Architecture](docs/PIPELINE_ARCHITECTURE.md) · [Reproducibility](REPRODUCIBILITY.md) · [Artifact index](docs/ARTIFACT_INDEX.md) | Implementation, historical configurations, evidence locations and hashes. |
| [Decision log](docs/DECISION_LOG.md) · [Problems and findings](docs/PROBLEMS_AND_FINDINGS.md) | Historical rationale and investigation evidence. |

The guides supplement rather than replace the original protocol and results. Examples are selected for explanation, not representative samples. Full historical data, source corpus, exact automatic mappings and native archives remain private/external; the repository is not a self-contained reproduction bundle.

## Contents

- [Part I — Preparation](#part-i--preparation): installation, external workspace, native collection, offline dataset preparation.
- [Part II — Original benchmark runner](#part-ii--original-benchmark-runner): preview, paid execution, configuration, historical study and results.
- [Execution cookbook](#execution-cookbook): staged runs, resuming, custom batches and advanced previews.
- [Complete command reference](#complete-command-reference): portal and engine options.
- [Repository map](#repository-map): workspace layout, entry points and outputs.
- [Research evidence and distribution](#research-evidence-and-distribution): dashboard, private artifacts and release verification.
- [Troubleshooting](#troubleshooting) and [Research boundary](#research-boundary).

## Supported languages and quick start

C (`c`), C++ (`cpp`), Haskell (`haskell`), Java (`java`), JavaScript (`javascript`), PHP (`php`), Python (`python`), Ruby (`ruby`), Microsoft Small Basic (`smallbasic`). The `all` selector processes these sequentially. A registered language still requires its own compatible external assets.

If all C external assets already exist, the shortest workflow after installing dependencies is:

```bash
python prepare.py --language c --dry-run
python prepare.py --language c
python run.py --language c --model grok --dry-run
```

The first two commands do not call a model API. The third previews LLM tasks, not native parser collection. After checking the plan and configuring credentials, use the paid command in Section 6. If the default prepared batch already exists and is complete, skip the second command. No need to manually execute each internal Python module.

## Part I — Preparation

### 1. Install the benchmark

Use Ubuntu or WSL with Python 3.10+ (the runner uses `Path.is_relative_to`). From a checkout of this repository:

```bash
git clone https://github.com/burhansa25/code-completion-lab.git ~/code-completion-lab
cd ~/code-completion-lab
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pip check
python -m pytest -q
```

The clean implementation was merged into GitHub `main` at `866af44` and verified against `research-final-v1.0` (`d7dfd1c`). The underlying implementation checkpoint is `500d68c880c29a1a4966ca3199bb7ca33dc7eb27`; the original research snapshot is `research-frozen` (`5f0360f`). The subsequent documentation/evidence revision is `research-final-v1.0.2` (`22b6d8ee3b5798bcaabc67305cb333f19ffb953d`), confirmed pushed by the researcher. This supplemental guide revision does not move that tag. Access to the remote may require authorization. Skip cloning if using an existing checkout. A fresh clone does not contain the excluded local research assets.

Runtime dependencies are SacreBLEU 2.6.0, Matplotlib >=3.8,<4 and Tiktoken >=0.8,<1. The research WSL reported Tiktoken 0.14.0. The first fixed-context run may require access to tokenizer data; cache it before an air-gapped run. Native HJ tools require Git, unzip, GCC/G++, Cargo/Rust, Python, Node.js/npm and a compatible Linux build environment. These are separate from the Python virtual environment.

### 2. Obtain external HJ assets

The benchmark repository alone is insufficient to execute native preparation. Obtain the following from the original project or the lab's preserved artifact bundle:

| Asset | Origin / purpose |
|---|---|
| Modified Tree-sitter | [SwlabTreeSitter Candidate_Collection](https://github.com/SwlabTreeSitter/tree-sitter/tree/Candidate_Collection); historical native source commit `ffb73f2a09685acb9e31802d63b2fe9e002b7f02` |
| Extension resources | [code-completion-extension](https://github.com/chaendaya/code-completion-extension); per-language candidate DB and mapping |
| Grammars | Compatible language-specific checkouts listed by HJ; [Small Basic grammar](https://github.com/chaendaya/tree-sitter-smallbasic) |
| Corpus | [HJ benchmark data bundle](https://drive.google.com/drive/folders/1MzcVv3Rjh2RO0kUzF2toZnFP_2yh1ry1?usp=sharing) or preserved lab copy |
| LEARN collections | Source programs for collecting state/structure frequencies, not LLM training |
| TEST corpus and reports | Source programs and matching per-file reference metadata |
| Native executable and shared libraries | `TreeSitterCutFile` or `TreeSitterCutFile.exe` (Linux ELF), compiled grammar `.so` |

These links originate from the saved HJ setup documentation; access and current remote availability have not been independently verified. Prefer the exact preserved assets for reproducing the historical study. Cloning source repositories does not automatically supply the corpus, generated reports, candidate DB or compiled libraries. Do not substitute latest grammars for historical grammars.

### 3. Arrange the external workspace

A compatible layout (symlinks are acceptable):

```text
~/PL/
├── tree-sitter/                         # Candidate_Collection checkout or symlink
├── tree-sitter-c/c.so
├── tree-sitter-cpp/cpp.so
├── tree-sitter-<language>/<language>.so
├── tree-sitter-php/php/parser.so
├── code-completion-extension/resources/<language>/
│   ├── candidates.json
│   └── token_mapping.json
├── benchmarks_collection/               # HJ collection outputs
└── codecompletion_benchmarks/
    ├── <language>/LEARN/
    ├── <language>/TEST/
    └── smallbasic/
        ├── tree-sitter/                   # native exe and reports/<language>/
        ├── tree-sitter-smallbasic/       # optional preferred SB_Sample and smallbasic.so
        └── code-completion-extension/   # alternate resources location
```

`benchmark/preparation.py::default_asset_paths` resolves these locations. It prefers top-level extension resources, but falls back to the nested extension. Reports and executable are looked up under the nested `smallbasic/tree-sitter` by default. For Small Basic, `SB_Sample` is preferred over `TEST` when it exists. Ensure the selected source directory actually matches the reports. If both native executable names exist, the extensionless name takes precedence; verify its SHA256 rather than assuming it is the right binary.

### 4. Build the original HJ assets (only if unavailable)

If the preserved corpus, reports, grammars, executable and DB are already available, skip this section. Native rebuilding can overwrite existing generated assets, so work in a separate external workspace with compatible clones, not the frozen historical directories. Example checkout commands for a new workspace (do not run over existing directories):

```bash
mkdir -p ~/PL
cd ~/PL
git clone --branch Candidate_Collection https://github.com/SwlabTreeSitter/tree-sitter.git
git clone https://github.com/chaendaya/code-completion-extension.git
git clone https://github.com/chaendaya/tree-sitter-smallbasic.git
mkdir -p benchmarks_collection codecompletion_benchmarks
```

Populate LEARN/TEST and all required grammar checkouts using the HJ data and grammar instructions before running the collector. A single `grammar.js` file is not necessarily sufficient: external scanners and package dependencies may also be required. Record each checkout revision and check configuration paths (`CONFIG_PATH`, language configuration, corpus root, resource root) before collection. Resolve duplicate `tree-sitter/tree-sitter` paths by correcting the root/path composition, not by modifying parser algorithms. Node is required by grammar generation; Cargo builds the custom Tree-sitter CLI; GCC/G++ build the native executable. The HJ setup uses Ubuntu 22.04; exact toolchain versions must be taken from the original environment when strict reproduction is required.

The inspected HJ scripts use the following workflow (example C, run in the external native checkout):

```bash
cd ~/PL/tree-sitter
bash run_pipeline.sh c --learn-only
bash run_pipeline.sh c --skip-learn-collect
```

The first command invokes `rebuild_all.sh c` (build CLI, generate/build grammar and token mapping, build native collector, collect LEARN, aggregate DB, rebuild extension addon). The second performs TEST collection, answer JSON conversion and native retrieval coverage evaluation. A full `bash run_pipeline.sh c` combines these stages. Do not invoke `rebuild_all.sh` again unnecessarily: it removes generated grammar artifacts before rebuilding. The standalone `rebuild_ts_and_exe.sh` builds the executable but does not replace language-specific collection. Native modes: 3 for LEARN collection, 1 for TEST collection, 0 for retrieval at a cursor. Preserve all outputs and record checksums. The addon is not called by our Python benchmark.

### 5. Prepare the Python benchmark dataset (offline)

Return to the benchmark checkout with `.venv` active. This step consumes existing HJ output; it does not rebuild the candidate DB.

```bash
cd ~/code-completion-lab
source .venv/bin/activate
python prepare.py --language c --dry-run
python prepare.py --language c
# Alternatively, for all languages whose assets are complete:
python prepare.py --language all
```

Choose either the single-language or all-language preparation, not both into the same default directories. Default outputs are `results/prepared/<language>/`; preparation refuses existing destinations. The all-language command processes languages sequentially and stops on failure. A dry-run prints commands, not proof that every native asset exists.

For a one-file smoke test or nonstandard asset layout:

```bash
python prepare.py --language c \
  --file ansi_c/the-c-programming-language-2nd-edition-solutions/chapter_1/exercise_1_01/hello_world.c \
  --out results/preparation-smoke/c
python -m benchmark.preparation --help
```

For custom locations, supply `--source-dir`, `--report-dir`, `--grammar`, `--executable`, `--database`, `--mapping`, and optionally `--manual-mapping`. Per-language overrides are single-language only. `--hj-base` selects an alternate workspace. The portal automatically uses `mappings/manual/<language>.json` if present. Preserve the original automatic mapping alongside the DB. Standard C++ preparation requires `results/audits/cpp_encoding_review_v5.json`; for a custom corpus/root, supply an appropriate verified `--encoding-manifest` explicitly if CP1252 sources are present. That manifest maps relative paths to encoding and source SHA256. It is an external research artifact, not automatically regenerated by this repository. Never reuse it for changed source bytes.

Each batch contains `summary.json`, per-file `prepared.jsonl` (raw rows), `cases.jsonl` (eligible mapped rows), and `prepare.log`. Report filenames are flattened relative paths; ambiguous matches stop successful completion. A partial summary means the batch is incomplete. Do not edit hashes or rename partial summaries to bypass checks.

## Part II — Original benchmark runner

### 6. Preview and run

```bash
python run.py --help
python run.py --engine-help
python run.py --language c --model grok --dry-run
python run.py --language c --model grok --stage prepare
```

The first execution without an explicit stage or `--yes` is dry-run by default. `--stage prepare` writes experimental inputs without API requests. Missing general batches may be prepared automatically; in a dry-run their task counts are deferred. Existing incomplete or missing historical/custom batches stop execution. The default scope is smoke (one eligible cursor per language), not the full population.

For actual paid generation, set only the required provider key in your shell (do not commit keys):

```bash
read -rsp 'xAI API key: ' XAI_API_KEY; echo
export XAI_API_KEY
python run.py --language c --model grok --yes
unset XAI_API_KEY
```

Use `OPENAI_API_KEY` for Luna/GPT-4o or `GROQ_API_KEY` for GPT-OSS. The implementation reads environment variables directly; it does not automatically load `.env`. Model identifiers below are the recorded configuration, not a promise of present API availability.

| Alias | Model ID | Historical main study? |
|---|---|---|
| grok | grok-4.20-0309-non-reasoning | Yes |
| luna | gpt-6-luna | Yes |
| gpt / gpt4o | gpt-4o | No |
| gptoss | openai/gpt-oss-120b | No |

All-language smoke preview: `python run.py --language all --model grok --dry-run`. Paid all-language execution requires `--yes` and enough combined budget; the default 200 planned tasks may be insufficient even for nine smoke cursors. First inspect the plan, then explicitly set `--max-api-requests` to the approved number. Budget counts tasks, not HTTP retries or dollars.

### 7. Control experiment scope

| Option | Behavior |
|---|---|
| `--scope smoke` | One cursor per language (default) |
| `--scope pilot --pilot-size 6` | Stratified exploratory cohort |
| `--scope study --study-size 100` | Explicit 100-cursor held-out sampled cohort; default sampled size is 30; excludes six pilot cases |
| `--scope full` | All eligible cases; Top-10/20 requires `--allow-topk-full` |
| `--top-k 3/10/20` | Candidate pool cutoff, default 20; adaptive up-to-20 only with fragment-v2 |
| `--context fixed/full/last10` | Fixed token cap (default), entire prefix, or last 10 lines for C |
| `--profile fragment-v2` | Default prefix completion protocol |
| `--batch-dir PATH` | Explicit custom prepared batch for one language |
| `--stage run` | Generate from existing exact prepared run configuration; requires `--yes` |
| `--stage report` | Recompute reports from existing completed run; no generation |

For reporting, use the same model, dataset, cohort, scope, prompt settings and implementation as preparation/generation. Run identity includes source hashes; changing software may produce a different run ID. Do not expect a clean `--stage report` to discover an old historical run ID automatically.

### 8. Historical research (offline preview)

```bash
python run.py --language all --cohort frozen --model grok --dry-run
python run.py --language all --cohort frozen --model luna --dry-run
```

Each should plan 20,211 tasks across 900 frozen cursors when all exact historical assets are present. These commands do not regenerate the 40,422 saved responses. See [REPRODUCIBILITY.md](REPRODUCIBILITY.md) for historical batch names, required integrity checks and offline verification. Historical prepared batches and original source paths must be accessible; the enriched cohort export alone is not a substitute for them.

### 9. Read results

```bash
python -m benchmark results --root results/runs --scope all
python -m benchmark results --root results/v6-main-study --scope study
python -m benchmark audit --root results/v6-main-study --language c --model grok --scope study --limit-cases 3 --show-predictions
```

The utilities retain legacy default root `results/v2`; specify the root explicitly. New public runner outputs are under `results/runs/<language>/<model>/<scope>/<run_id>/`. Historical results remain under `results/v6-main-study/`. Each generation group has an immutable task manifest, response log and scores; run-level analysis contains aggregated tables, retrieval coverage and optional figures. `length-audit` is a reference-length oracle diagnostic, not the primary metric. Top-K* is retrospective best-of-K over separate generations, not a deployable selection algorithm.

## Execution cookbook

### A. Preview different experiments

All commands below are offline previews. They require a valid batch (or a general-batch preparation plan); they do not create new result files or call model APIs.

```bash
python run.py --language c --model grok --dry-run
python run.py --language smallbasic --model luna --dry-run
python run.py --language all --model grok --dry-run
python run.py --language c --model gpt --top-k 3 --dry-run
python run.py --language c --model grok --top-k 10 --dry-run
python run.py --language c --model grok --context full --dry-run
python run.py --language c --model grok --context last10 --dry-run
python run.py --language c --model grok --scope pilot --pilot-size 6 --dry-run
python run.py --language c --model grok --scope study --study-size 30 --dry-run
python run.py --language c --model grok --scope full --top-k 3 --dry-run
```

Top-10/20 full-corpus runs require `--allow-topk-full` even for a preview. Full execution may be extremely expensive; do not infer task counts from older experiments. `--context last10` restricts C to its last ten prefix lines, but means full prefix for other languages. Fixed budgets use `o200k_base` code-prefix tokens, not a cap on the complete request. `gpt` means GPT-4o, not the historical Luna model.

### B. Prepare, run, resume and report

The following is one configuration used throughout. Review the dry-run and choose an approved task budget before any paid step. A smoke run normally fits the default 200-task limit, but the actual plan is authoritative.

```bash
python run.py --language c --model grok --scope smoke --stage prepare --dry-run
python run.py --language c --model grok --scope smoke --stage prepare
python run.py --language c --model grok --scope smoke --stage run --dry-run
# PAID: only after configuring the provider key and reviewing the plan
python run.py --language c --model grok --scope smoke --stage run --yes
# OFFLINE: after generation finishes
python run.py --language c --model grok --scope smoke --stage report
```

Alternatively, `python run.py --language c --model grok --yes` combines preparation, generation and reporting. These are alternative workflows, not additional experiments you must run. If interrupted, rerun the exact same generation command with the same input bytes, code, model and configuration. The immutable manifest is verified before accepted task IDs are skipped; the remaining tasks are attempted, with unsuccessful records retained. The budget preflight counts the full planned tasks, not just pending tasks. Do not delete response logs to resume. If the run ID changes, inspect configuration and source hashes before proceeding. The old `--resume-v6d` flag is not supported by this portal.

### C. Single-file and custom batch workflow

Use a new output directory. This example uses the C file from the verified integration smoke test; it must exist in the matching TEST corpus.

```bash
python prepare.py --language c --file ansi_c/the-c-programming-language-2nd-edition-solutions/chapter_1/exercise_1_01/hello_world.c --out results/example-c-file --dry-run
python prepare.py --language c --file ansi_c/the-c-programming-language-2nd-edition-solutions/chapter_1/exercise_1_01/hello_world.c --out results/example-c-file
python run.py --language c --batch-dir results/example-c-file --model grok --dry-run
```

A custom batch cannot be combined with `--dataset`, `--cohort frozen`, `--language all` or `--hj-base` on the runner. For a new external workspace, use `python prepare.py --language c --hj-base /path/to/PL --out results/example-custom --dry-run` and then remove `--dry-run` after checking the asset paths. Use explicit overrides if the default lookup does not match. For all languages `--out` is a parent directory; per-language asset overrides are rejected. `--only-reviewed-encoding` is an advanced preparation filter, not the standard full-population protocol.

### D. Historical reproduction versus a new experiment

Use the historical tag for exact legacy run identity and stored output verification; use the clean runner's frozen mode to reconstruct the original experimental inputs without overwriting them. The clean run IDs may differ because implementation hashes are included. Do not use the historical output root for new runs. See [REPRODUCIBILITY.md](REPRODUCIBILITY.md) for the exact batch names, model-specific run IDs and recorded parity procedure. A new paid run is not a reproduction of the exact historical stochastic outputs.

## Complete command reference

The portal sets different defaults from the lower-level engine. Use `python run.py --help` for routing options, `python run.py --engine-help` for forwarded options and `python -m benchmark.preparation --help` for native asset overrides. The tables below describe the public portal, not direct legacy entry points.

| Routing option | Default / contract |
|---|---|
| `--language` | One registered language or `all`; required in noninteractive mode |
| `--dataset` | `general`, or `historical` for frozen cohort |
| `--cohort` | `sampled`; `frozen` forces historical dataset and original settings |
| `--stage` | implicit offline preview unless `--yes`; explicit `prepare`, `run`, `report`, `all` |
| `--dry-run` | no preparation or generation writes; validates available inputs |
| `--yes` | explicit paid authorization; does not override task budget |
| `--max-api-requests` | 200 combined planned tasks; positive integer |
| `--batch-dir` | custom existing prepared batch, single language |
| `--hj-base` | alternate external root for general automatic preparation |
| `--engine-help` | display engine options |

| Forwarded engine option | Portal default / meaning |
|---|---|
| `--model` | `grok`; alternatives `luna`, `gpt4o`, `gpt`, `gptoss` |
| `--scope` | `smoke`; `pilot`, `study`, `full`; frozen forces study |
| `--pilot-size`, `--pilot-seed` | 6 (1–32), 2026; pilot only |
| `--study-size`, `--study-seed` | 30 (1–120), 2027; study only; frozen forces 100 |
| `--context` | `fixed`; `full`, `last10` |
| `--context-token-budget` | language-specific cap in table below; positive |
| `--completion` | `prefix`; experimental `infill` requires full context and explicit opt-in, not supported for Small Basic |
| `--profile` | `fragment-v2`; alternatives `fragment-v1`, `lab`, `monir-style` are separate protocols |
| `--top-k` | 20; choices 3, 10, 20 |
| `--ideal-repetitions` | 3; choices 1 or 3 |
| `--cursor` | explicit cursor byte offset; intended for targeted inspection |
| `--include-byte0` | off; include byte-zero candidates where supported |
| `--temperature` | 0.5; range 0–2 |
| `--max-tokens` | 512; positive generation cap |
| `--delay` | 0; nonnegative seconds between pending requests |
| `--output-root` | `results/runs`; protected historical and research roots rejected |
| `--allow-topk-full` | off; explicitly allow full scope with Top-10/20 |
| `--allow-unverified-fim` | off; experimental opt-in, reference-end completeness unverified |
| `--no-plots` | off; suppress report plots |

Legacy flags `--c-batch-dir`, `--sb-input`, `--resume-v6d` are rejected by the public portal. Frozen mode also enforces original prefix completion, fragment-v2, fixed budgets, Top-20, temperature 0.5, 512 max tokens and three ideal repetitions; it is not a tuning interface.

| Language | Fixed prefix cap | Historical batch under `results/` |
|---|---:|---|
| c | 2048 | c-full-multilang-v3 |
| cpp | 1024 | cpp-full-multilang-v5 |
| haskell | 2048 | haskell-full-multilang-v4 |
| java | 1024 | java-full-multilang-v4 |
| javascript | 8192 | javascript-full-multilang-v4 |
| php | 512 | php-full-multilang-v4 |
| python | 512 | python-full-multilang-v4 |
| ruby | 256 | ruby-full-multilang-v5 |
| smallbasic | 128 | sb-full-multilang-v3 |

## Repository map

```text
~/
├── PL/                         # External HJ workspace (see Section 3)
└── code-completion-lab/         # This repository
    ├── README.md
    ├── FINAL_RESULTS.md
    ├── REPRODUCIBILITY.md
    ├── RELEASE.md
    ├── requirements.txt
    ├── prepare.py              # Offline dataset portal
    ├── run.py                  # Benchmark portal
    ├── verify_release.py       # Full local artifact verification
    ├── benchmark/              # Active Python package
    │   ├── preparation.py, hj_adapter.py, languages.py
    │   ├── mapping.py, token_mapping.py, boundaries.py
    │   ├── cases.py, cohort.py, pilot.py, prompts.py
    │   ├── cli.py, engine.py, providers.py
    │   ├── scoring.py, reporting.py, stats.py
    │   ├── audit.py, length_audit.py, mapping_audit.py
    │   ├── prefix_audit.py, top20_audit.py
    │   ├── investigate.py, investigation_viewer.py, robustness.py
    │   └── __init__.py, __main__.py
    ├── mappings/manual/        # Reviewed token overrides
    ├── investigations/         # Corrected robustness workflows
    │   ├── collection/
    │   ├── retrieval/
    │   └── evaluation/
    ├── legacy/                 # Archived runners, not public entry points
    ├── tests/                  # Regression tests
    ├── docs/                   # Technical and academic documentation
    ├── research/
    │   ├── cohort/             # Frozen manifests; enriched/ is private
    │   ├── reports/            # Integrity and parity manifests
    │   ├── results/            # Compact research evidence
    │   ├── figures/            # PNG and SVG figures
    │   └── viewer/             # HTML, dashboard data; private language shards
    └── results/                # Local generated data, not a Git dependency
        ├── prepared/<language>/
        ├── runs/<language>/<model>/<scope>/<run_id>/
        ├── v6-main-study/       # Historical saved runs
        ├── investigations/     # Corrected study outputs
        └── audits/             # Reviewed input audits
```

`prepare.py` and `run.py` are the public entry points; `benchmark/` is the shared engine and reusable diagnostics; `investigations/` contains corrected workflows; `legacy/` is an archive, not a supported runner; `mappings/` holds reviewed token mappings; `research/` stores frozen cohorts and evidence; `docs/` contains documentation; `results/` holds local outputs. See [pipeline architecture](docs/PIPELINE_ARCHITECTURE.md) for file-level responsibilities.

### Output directory contract

```text
results/prepared/c/
├── summary.json
└── [per-source directories]/
    ├── prepared.jsonl
    ├── cases.jsonl
    └── prepare.log

results/runs/c/grok/smoke/<run_id>/
├── files/<source-group>/
│   ├── cases.jsonl
│   ├── preparation_meta.json
│   ├── manifest.json
│   ├── responses.jsonl
│   ├── scores.csv
│   └── scores_meta.json
└── analysis/
    ├── rq2_by_case.csv
    ├── rq2_table.csv
    └── retrieval_coverage.csv  # when available
```

Pilot/study runs additionally save `cohort.json`. A dry-run does not create these files. `prepared.jsonl` holds raw adapter rows (including excluded cases); `cases.jsonl` in the prepared batch holds eligible mapped input records; the run-level case file holds actual experimental prompts and conditions. The manifest records task identities and configuration; the response log contains accepted and failed attempts; score metadata records hashes. The analysis table aggregates case scores, not parser-state probabilities. Use `--no-plots` if figures are not needed.

### Offline analysis commands

```bash
python -m benchmark --help
python -m benchmark results --root results/runs --scope all --paths
python -m benchmark audit --root results/runs --language c --model grok --scope smoke --limit-cases 3 --show-predictions --show-prompts
python -m benchmark stats --root results/v6-main-study --scope study --language c --model grok --metric unigram --condition ideal
python -m benchmark prefix-audit --language c --batch-dir results/prepared/c
python -m benchmark mapping-audit --language c --hj-base ~/PL
```

Use matching saved run roots and scopes. `--run-id` on `audit` selects a specific run. `boundaries` inspects reference provenance; `length-audit --run-dir PATH` performs reference-length oracle diagnostics. Run each subcommand with `--help` for exports and filters. No provider key is needed for these offline utilities. The primary metric is SacreBLEU 13a unigram precision (not full BLEU); Top-K* is best-of-K with retrospective score selection. E2/E4 use reference-length information unavailable at deployment. See the protocol and findings for correct interpretation.

## Research evidence and distribution

Open `research/viewer/index.html` in a browser (WSL: `explorer.exe "$(wslpath -w "$PWD/research/viewer/index.html")"`). The dashboard uses compact aggregate data and figures; case inspection needs the nine language JS shards from the private artifact bundle. Keep the relative directory layout. Restore DOC-05 through DOC-09 in revision order (base viewer, redesign, dashboard update), then apply the latest documentation update. Do not overwrite newer documentation with an older archive.

The Git repository is not a complete experimental data backup. Preserve external HJ assets, historical prepared batches and saved responses, corrected outputs, enriched cohort and viewer shards separately. Review licenses and data rights before sharing. See [RELEASE.md](RELEASE.md) and [artifact index](docs/ARTIFACT_INDEX.md). `python verify_release.py` checks the full local package, including private assets, so it is expected to fail on a bare clone until those assets are restored. `python -m pytest -q` checks software regressions separately. Neither command regenerates model outputs.

| Document | Use it for |
|---|---|
| [FINAL_RESULTS.md](FINAL_RESULTS.md) | Summary of key research findings and conclusions |
| [Research overview](docs/RESEARCH_OVERVIEW.md) | Motivation and scope |
| [Experimental protocol](docs/EXPERIMENTAL_PROTOCOL.md) | Design, conditions and metrics |
| [Experimental dataset](docs/EXPERIMENTAL_DATASET.md) | Cohort and provenance |
| [Research findings](docs/RESEARCH_FINDINGS.md) | Complete quantitative interpretation |
| [Problems and findings](docs/PROBLEMS_AND_FINDINGS.md) | Native and evaluation investigations |
| [Decision log](docs/DECISION_LOG.md) | Methodological decisions |
| [Limitations](docs/LIMITATIONS.md) | Validity and uncertainty |
| [Pipeline architecture](docs/PIPELINE_ARCHITECTURE.md) | All module responsibilities |
| [Reproducibility](REPRODUCIBILITY.md) | Historical assets and parity |

## Troubleshooting

Missing report or corpus: check matching paths and flattened filenames. Native `grammar.js`/Node failure: install a compatible Node runtime and grammar dependencies. Mapping review failure: resolve through verified mapping evidence, not guessed token labels. Checksum mismatch: restore exact source/assets or use a new dataset/run; never disable validation. Budget failure: inspect task count before authorizing. Incomplete output: retain logs and use a new directory for a new preparation. Disk space: avoid duplicating complete corpora and prepared batches; WSL virtual free space is not necessarily physical Windows disk capacity.

## Research boundary

Original HJ candidate retrieval remains primary. Corrected native collection and evaluation are separated under `investigations/`. The historical parser, candidate DB, ranking and saved outputs were not changed by the clean runner refactor. See the reproducibility guide for evidence and limits.
