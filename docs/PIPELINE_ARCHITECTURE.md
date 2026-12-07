# Pipeline architecture and responsibilities

## 1. Scope and separation

The system integrates Hyeonjin's native grammar-structure retrieval with an LLM completion benchmark inspired by Monir's evaluation. HJ owns the original parser-state collection and candidate frequency ranking. Our Python layer adapts those outputs, controls experimental inputs, invokes providers and evaluates saved continuations. The corrected collection branch is a robustness investigation, not the default candidate-generation method.

```mermaid
flowchart TD
  L[LEARN source corpus] --> N[HJ native collection mode 3]
  N --> D[State to structure frequency DB]
  T[TEST source corpus] --> R[HJ native TEST mode 1 and reference conversion]
  R --> A[HJ adapter and preparation]
  T --> A
  D --> A
  G[Grammar and token mappings] --> A
  A --> B[Verified prepared batch]
  B --> C[Sampled or frozen cohort]
  C --> P[Context and prompt construction]
  P --> W[Without / Ideal / retrieved ranks]
  W --> Q[Combined budget preflight]
  Q --> E[Immutable tasks and provider API]
  E --> S[Saved responses and scoring]
  S --> O[Aggregation and diagnostics]
```

## 2. External native preparation

HJ's `run_pipeline.sh` orchestrates `rebuild_all.sh`, `to_data_batch_collect_test.py`, `to_json_per_file_test.py`, and `evaluate_coverage.py`. Rebuild invokes custom Tree-sitter CLI generation/build, native C/C++ compilation, `to_data_batch_collect_learn.py` and `to_json_aggregate.py`. Candidate DB entries associate parser states with structures and observed frequencies. The TEST reference reports identify continuation candidates at source byte offsets. A reference is the target used to evaluate completion, not an instruction to give the LLM its answer.

The Python layer calls the native executable in mode 0 with language, grammar, source and byte offset. It reads predicted states, looks up candidate entries, sums frequencies over distinct states, and keeps stable ranking for ties based on encounter order. Readability mapping changes displayed grammar tokens, not the underlying ranking. Ideal guidance is the mapped reference structure. The original debug candidate text is not automatically proof of a valid structural span; the corrected native investigation specifically studies this distinction.

## 3. Active file responsibilities

| File | Responsibility and key interfaces |
|---|---|
| `prepare.py` | Public offline portal; `build_plan`, `main`; language/all selection, paths, reviewed mappings and C++ encoding handling |
| `run.py` | Public execution portal; dataset routing, frozen defaults, combined budget, preflight and authorization |
| `benchmark/preparation.py` | `default_asset_paths`, `prepare`; pairs reports and sources, calls HJ adapter, verifies offsets/hashes, maps structures and writes per-file batch |
| `benchmark/hj_adapter.py` | `retrieve`, `references_at`, `main`; native invocation, state lookup, reference extraction and raw prepared records |
| `benchmark/languages.py` | Nine-language registry, extension handling and prompt labels |
| `benchmark/mapping.py` | Automatic and verified manual token conversion and mapping provenance |
| `benchmark/token_mapping.py` | Preserved historical token conversion implementation, used by cases/mapping |
| `benchmark/boundaries.py` | Lexical contexts, reference span and prepared-data diagnostics |
| `benchmark/pilot.py` | `pilot_candidates`, `stratified_pilot`, `stratified_study`; source checks and deterministic lexical/file-diverse selection |
| `benchmark/cohort.py` | Exact frozen selection, historical checksum and identity checks |
| `benchmark/cases.py` | `eligible`, `ranked_pool`, `fixed_prefix`, `context_parts`, `build_prompt`, `prepare_case`; source validation, context, candidate pool and conditions |
| `benchmark/prompts.py` | Preserved legacy prompt templates; primary fragment prompts are in cases.py |
| `benchmark/cli.py` | `build_parser`, `discover_sources`, `main`; batch verification, cohort selection, run identity, preflight, preparation and reporting |
| `benchmark/engine.py` | `build_tasks`, `fingerprint_task`, `read_success`, `run_one_group`; immutable manifests, accepted responses, resumable generation and scoring |
| `benchmark/providers.py` | `resolve_model`, `payload_for`, `call_api`; provider configuration, request construction and HTTP calls |
| `benchmark/scoring.py` | `score_records`, `write_csv`; task-level evaluation with SacreBLEU and supplementary metrics |
| `benchmark/reporting.py` | `aggregate_case`, `compute`, retrieval rows and plots; per-case, aggregate and coverage reports |
| `benchmark/length_audit.py` | Raw vs reference-length capped oracle diagnostics and automatic Top-20 reporting |
| `benchmark/audit.py` | Saved response inspection and secondary normalization |
| `benchmark/mapping_audit.py` | Grammar-token inventory and mapping review |
| `benchmark/prefix_audit.py` | Context-token budget inspection |
| `benchmark/top20_audit.py` | Candidate availability and Top-20 diagnostic audit |
| `benchmark/stats.py` | Paired effects and source-file cluster bootstrap |
| `benchmark/investigate.py` | Historical case/task-level behavior investigation |
| `benchmark/investigation_viewer.py` | HTML viewer for investigation evidence |
| `benchmark/robustness.py` | Reference and formatting sensitivity analyses |
| `benchmark/__main__.py` | Offline utilities: results, audit, stats, boundaries, mapping-audit, prefix-audit, length-audit |
| `benchmark/__init__.py` | Package marker |

`length_audit` and other reusable audits remain in `benchmark/` because they are called by the main runner or public diagnostic CLI. `legacy/prepare_c_batch.py::make_infill` remains an independent regression baseline. Legacy runners are archived and not supported entry points.

## 4. Execution contracts

```text
run.py
  -> resolve language(s), dataset and stage
  -> prepare.py if a general batch is absent and stage permits it
  -> benchmark.cli.main(..., plan_only=True) for all languages
       -> discover_sources (prepared-file checksums)
       -> cohort selection (frozen or sampled)
       -> prepare_case (source/mapping validation, prompt construction)
       -> planned task count and run ID
  -> check aggregate budget and explicit paid authorization
  -> benchmark.cli.main(..., expected_plan=plan)
       -> save or verify cases and cohort
       -> run_one_group (only generation stages)
       -> report_group and length diagnostics
```

The default portal is offline dry-run unless a stage or paid authorization is explicitly supplied. General batches use `results/prepared/`; historical batches are selected by fixed names; custom batches require a single language. Missing historical or incomplete existing batches stop. Preflight occurs across languages before paid generation starts. Revalidated plans protect against changed inputs. The budget is planned tasks, not retries. New runs use `results/runs/`; historical and investigation output roots are protected from clean runner writes. This is a sequential workflow, not a distributed job scheduler.

## 5. Case and task data flow

| Data layer | Typical fields / files | Meaning |
|---|---|---|
| Native corpus/report | Source bytes, byte offsets, structures, state IDs | External evidence |
| Native DB | State-keyed structures and frequencies | Retrieval source |
| Raw preparation | `prepared.jsonl` | Per-cursor raw adapter outputs, including excluded rows |
| Eligible batch | `cases.jsonl`, `summary.json` | Mapped cases plus checksums and counts |
| Frozen selection | `research/cohort/manifests/`, `batch_identity.json` | Exact selected identities and historical provenance |
| Experimental preparation | Per-group `cases.jsonl`, `preparation_meta.json`, run `cohort.json` | Fixed context, candidate pool, conditions and prompt hashes |
| Generation | `manifest.json`, `responses.jsonl` | Task IDs, payload identity and saved responses |
| Evaluation | `scores.csv`, `scores_meta.json`, run `analysis/` | Scores and aggregated reports |
| Research evidence | `research/cohort/enriched/` | Original and corrected per-cursor data, not a replacement for the execution batch |

A cursor is a byte offset into a specific source file. Prefix validation uses the recorded encoding (UTF-8 or verified CP1252). Candidate collection states and retrieval states are related but distinct metadata. A task is one model, case, condition and repetition. There are up to 26 tasks per cursor/model in the final protocol (3 Without + 3 Ideal + up to 20 retrieved). A raw empty candidate can reduce the actual count. Top-3/10/20* is an aggregation of existing task scores, not a single prompt or additional generation. Run identity hashes configuration and selected case identities; changing source hashes can create a new run ID without changing request payloads.

## 6. Investigation and archive layout

| File | Role |
|---|---|
| `investigations/collection/cp05_collection_adapter.py` | Original adapter retained for checkpoint migration |
| `investigations/collection/cp05_collection_adapter_v2.py` | Final name-based adapter, raw symbol IDs/spans retained diagnostically |
| `investigations/collection/cp05_recollect_v4.py` | Final isolated corrected collection runner |
| `investigations/retrieval/cp05d_compare.py` | Original/corrected retrieval and reference comparison at frozen cursors |
| `investigations/retrieval/cp05d_frozen_inputs.json` | Exact comparison input artifact |
| `investigations/evaluation/cp06d_rescore.py` | Offline corrected rescoring of existing responses |
| `investigations/evaluation/cp06e_generate.py` | Explicitly authorized missing-generation workflow, dry-run default |
| `legacy/collection/` | Superseded recollection runners |
| `legacy/` | Earlier preparation and benchmark entry points, not supported for new runs |
| `docs/archive/` | Historical guides and investigation notes; may contain old commands |

The corrected collector's versioned names are intentional: checkpoint migration depends on neighboring filenames and hashes. Do not rename them or rewrite original checkpoints. Run investigation scripts from the repository root; `cp05d_compare.py` is not a conventional help-only CLI and should not be invoked merely to inspect options. The original and corrected native executables are external, not rebuilt by `prepare.py`.

## 7. Validation and known boundaries

The verified refactor preserved all 1,800 historical model-case records and 40,422 reconstructed task fingerprints. Independent scoring on the research WSL matched all 40,422 saved rows across 1,654 groups. The native integration smoke test covered a single C source (19 eligible cases; timestamp-only difference). Regression tests and help checks do not prove every external configuration or historical checkpoint can be rebuilt on a new machine. See [Reproducibility](../REPRODUCIBILITY.md) for exact verification evidence.
