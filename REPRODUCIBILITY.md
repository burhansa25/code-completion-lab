# Reproducibility and integrity

## 1. What is reproduced?

The original experiment uses nine languages, 2,314 paired source files, 365,510 eligible cursor positions and 900 frozen cursors (100 per language), evaluated with two models. The clean implementation reconstructs the original prepared experimental inputs and provider payloads, and independently recalculates the saved scores. It does not claim to reproduce stochastic API responses by calling the models again.

| Revision | Role |
|---|---|
| `5f0360f`, tag `research-frozen` | Archived historical software |
| `1672377` | Package migration |
| `4bb6428` | Preparation, mapping and reporting relocation |
| `6a9695a` | Unified offline preparation |
| `b2d9890` | Exact frozen cohort integration |
| `8fb9d69` | Unified runner and combined request budget |
| `500d68c880c29a1a4966ca3199bb7ca33dc7eb27` | Verified clean implementation after R5 |

The native original source commit was `ffb73f2a09685acb9e31802d63b2fe9e002b7f02`. The original collector and corrected V4 collector are distinct binaries; do not substitute one for the other. Historical run IDs and source hashes remain immutable.

## 2. Required artifacts

Retain exact TEST source files, original grammar libraries, native executable, original candidate DB and automatic/manual mappings, prepared batches, frozen cohort manifests, historical responses, task manifests, scores and metadata. Prepared case records contain source paths and hashes; relocating source data to another machine requires restoring the expected paths or a separately validated migration, not rewriting original manifests. A Git checkout alone cannot recreate missing external assets. The archived tag supplies source layout, not the entire historical corpus or response logs.

| Language | Historical batch under `results/` | Prefix token cap | Tasks/model |
|---|---|---:|---:|
| C | c-full-multilang-v3 | 2048 | 2443 |
| C++ | cpp-full-multilang-v5 | 1024 | 2380 |
| Haskell | haskell-full-multilang-v4 | 2048 | 2369 |
| Java | java-full-multilang-v4 | 1024 | 2074 |
| JavaScript | javascript-full-multilang-v4 | 8192 | 2437 |
| PHP | php-full-multilang-v4 | 512 | 2054 |
| Python | python-full-multilang-v4 | 512 | 2292 |
| Ruby | ruby-full-multilang-v5 | 256 | 2341 |
| Small Basic | sb-full-multilang-v3 | 128 | 1821 |
| Total | | | 20211 |

The fixed prefix caps are language-specific historical budgets derived from the population profile. The tokenizer is `o200k_base`. Preserve tokenizer version/data. The frozen cohort resides in `research/cohort/` with 18 original manifests and `batch_identity.json`; `docs/main_study_cohort.csv` is an earlier 60-cursor study and must not be used as the final selection. The enriched dataset is descriptive evidence, not an automatic replacement for prepared input batches.

## 3. Experimental contract

- Prefix-only, `fragment-v2`, up to 20 candidates, fixed prefix context; temperature 0.5, output cap 512 tokens.
- Without guidance: 3 repetitions; Ideal: 3 repetitions; each retrieved rank: 1 generation. Raw empty structures at permitted ranks are skipped without renumbering; no missing rank is fabricated.
- Ideal uses the reference grammar structure, not reference text. It is an oracle diagnostic. Guided prompts include a structure-specific stopping instruction, so structural information is not isolated from stopping behavior.
- The study selection uses 100 cases per language, seed 2027, excluding a six-cursor pilot (seed 2026). The clean frozen loader selects exact identities, validates source and prepared-file hashes, and retains order. This is a balanced lexical/file-diverse sample, not a probability sample.
- Configured model IDs: `gpt-6-luna` (alias `luna`, reasoning effort none) and `grok-4.20-0309-non-reasoning` (alias `grok`). `gpt` means GPT-4o, not Luna. The recorded payload contains a user message; provider-specific token-limit fields differ.
- Primary score: SacreBLEU 2.6.0 13a unigram precision (`precisions[0]`, not full BLEU). Retrospective Top-K* chooses the best scored result among separately generated ranks. Reference-length capping and Markdown normalization are secondary diagnostics, not deployable evaluation protocols.

## 4. Historical run identifiers

Under `results/v6-main-study/<language>/<model>/study/<run_id>/`:

| Language | Luna | Grok |
|---|---|---|
| c | d59d4d3dd9f198df | d156fd7935db0414 |
| cpp | c4f1effe895c0893 | 370e9608d6e9782c |
| haskell | 8e1d77842ec5e5dc | 1e20124217c648f5 |
| java | 1b5d5c026570a5cf | 0ad0136fef129648 |
| javascript | 2ccc85f50497db48 | 36e48e39c86758a3 |
| php | 6f3176fb455e9cca | 06b339b912b26766 |
| python | 89104071ef196ead | 05e72528f41eb9bb |
| ruby | 0379950caf37b4a6 | 4436a3c9c0bbe0ed |
| smallbasic | 5a1e73047bd5e459 | c5c397fcd8f5d2b6 |

## 5. Offline reconstruction

From the clean checkout with exact assets restored:

```bash
python -m pytest -q
python run.py --language all --cohort frozen --model grok --dry-run
python run.py --language all --cohort frozen --model luna --dry-run
python run.py --language all --cohort frozen --model grok --stage prepare --output-root results/parity-verification
python run.py --language all --cohort frozen --model luna --stage prepare --output-root results/parity-verification
```

No paid authorization is necessary. Both dry-runs plan 20,211 tasks; the budget warning is expected. The explicit prepare stage writes inputs only. Compare cases by `(language, model, case_id)`, and reconstruct task payloads using `benchmark.engine.build_tasks` and `benchmark.providers.resolve_model` with historical temperature and output cap. Compare task IDs and payload fingerprints against original manifests. Source-hash metadata, frozen selection metadata and run IDs are expected to differ; do not change them to match historical IDs.

## 6. Actual acceptance evidence

| Check | Observed outcome | Evidence |
|---|---|---|
| Regression suite | 166 passed + 6 subtests | WSL terminal, R4C/R5 |
| Relocated files | 16/16 SHA256 preserved | WSL R5 relocation log |
| Cohort | 900/900 exact identities; 18 model manifests | DOC-03 |
| Prepared experimental records | 1800/1800 identical | DOC-04 parity report |
| Task reconstruction | 40422/40422 matching payload/task fingerprints | DOC-04 parity report |
| Exported prepared artifacts | 3326 verified checksums | DOC-04 parity report |
| Saved prediction join | 40422/40422 | DOC-04 parity report |
| Independent score reproduction | 40422/40422; 1654 groups; no differences | WSL Step 149 |
| Native integration | C hello_world.c: 19/21 eligible; 19/19 matching identities, only created_utc differs | WSL Steps 148/150 |
| Enriched cohort | 900 records, 43783 original and 41866 corrected ranked candidates | DOC-05 + WSL Step 151 |

The original JSON parity report notes a limitation: local analysis used saved token views because SacreBLEU was unavailable there. The later WSL score check resolved that specific limitation independently, using `read_success` and `score_records(require_bleu=True)` against checked historical response logs and scores. Numerical comparison used `rel_tol=1e-12`, `abs_tol=1e-10`, with string fields compared exactly. The report is preserved unchanged in `research/reports/DOC-04-Parity-Report.json`; [final WSL evidence](research/reports/R6_FINAL_CHECKS.md) supplements it. These checks do not establish that all native corpus files were recollected through the clean portal; the native smoke test covers one C file.

## 7. Corrected robustness study

The corrected collector investigation is separate from the original benchmark. CP-05C compares DBs; CP-05D compares retrieval and reference extraction at the exact original cursors; CP-06A/B/BC document provenance, mappings and payload reuse; CP-06D/E/F document rescoring, missing generations and final matched analysis. Of 900 original cursors, 811 have unchanged reference text, 80 changed text and 9 have no corrected reference at that cursor. The matched robustness analysis uses 891 cases, without shifting cursors. Original results remain on 900. Do not overwrite the original database or mix corrected references with the primary score table. The investigation scripts retain original names and contents to preserve checkpoint SHA256 contracts. A fresh corrected collection requires the external corrected native build and checkpoint configuration; the Python benchmark checkout does not supply those binaries.

## 8. Reproduction limits and storage

Model IDs, credentials and API behavior may change. Exact reconstruction of request payloads does not guarantee identical regenerated responses. Budget counts planned tasks, not total HTTP attempts. Historical manifests and saved responses should be kept read-only; use separate output roots. Enriched case data may include third-party source prefixes; review corpus redistribution rights before publishing it, and keep credentials out of artifacts. Maintain original archive checksums. Preserve the original `research-frozen` tag and the verified clean commit; avoid renaming historical results merely to match clean naming.
