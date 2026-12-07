# Code Completion Lab

A multilingual benchmark of grammar-structure guidance for pretrained large language models. The project connects Hyeonjin's Tree-sitter candidate collection to a Monir-inspired code-completion evaluation. It does not train LLMs or introduce a new candidate-ranking algorithm. The original HJ pipeline is the primary study; corrected collection and evaluation constitute a separate robustness investigation.

**Start here:** [Reproducibility](REPRODUCIBILITY.md) · [Pipeline architecture](docs/PIPELINE_ARCHITECTURE.md) · [Frozen cohort](research/cohort/README.md) · [Enriched dataset](research/cohort/enriched/README.md) · [Investigations](investigations/README.md).

## Part I — Preparation

### 1. Install the benchmark

Use Ubuntu or WSL with Python 3.10+ (the runner uses `Path.is_relative_to`). From a checkout of this repository:

```bash
cd ~/code-completion-lab
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pip check
python -m pytest -q
```

The validated clean branch is `refactor/clean-benchmark`, implementation commit `500d68c880c29a1a4966ca3199bb7ca33dc7eb27`. The historical tag is `research-frozen` (`5f0360f`). Obtain the clean branch from its maintainer if it has not been pushed. Do not assume a remote `main` contains the refactor.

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
| `--scope study --study-size 100` | Held-out sampled cohort; excludes six pilot cases |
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

## Repository map

`prepare.py` and `run.py` are the public entry points; `benchmark/` is the shared engine and reusable diagnostics; `investigations/` contains corrected workflows; `legacy/` is an archive, not a supported runner; `mappings/` holds reviewed token mappings; `research/` stores frozen cohorts and evidence; `docs/` contains documentation; `results/` holds local outputs. See [pipeline architecture](docs/PIPELINE_ARCHITECTURE.md) for file-level responsibilities.

## Troubleshooting

Missing report or corpus: check matching paths and flattened filenames. Native `grammar.js`/Node failure: install a compatible Node runtime and grammar dependencies. Mapping review failure: resolve through verified mapping evidence, not guessed token labels. Checksum mismatch: restore exact source/assets or use a new dataset/run; never disable validation. Budget failure: inspect task count before authorizing. Incomplete output: retain logs and use a new directory for a new preparation. Disk space: avoid duplicating complete corpora and prepared batches; WSL virtual free space is not necessarily physical Windows disk capacity.

## Research boundary

Original HJ candidate retrieval remains primary. Corrected native collection and evaluation are separated under `investigations/`. The historical parser, candidate DB, ranking and saved outputs were not changed by the clean runner refactor. See the reproducibility guide for evidence and limits.
