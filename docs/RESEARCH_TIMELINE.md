# Research checkpoint timeline

[Documentation menu](../README.md#documentation-menu--understand-the-research) · [Attribution](RESEARCH_ATTRIBUTION.md) · [Artifact index](ARTIFACT_INDEX.md)

This is a chronological reconstruction from the saved research documentation and CP artifacts, not a claim that every exploratory step had a formal checkpoint number. CP labels identify the research evidence; DOC labels identify subsequent packaging. The purpose is to explain why each stage was necessary and what changed.

## Before CP-01: establishing the experiment

| Stage | Work and reason | Output / decision |
|---|---|---|
| Upstream comparison | Inspect HJ collection and Monir-inspired LLM evaluation. Learn parser states and structural candidates. | Integrate rather than replace HJ; no new retrieval algorithm. |
| Setup and native corpus | Resolve WSL, paths, Node/grammar builds, native executable, LEARN and TEST assets. | Separate external HJ workspace from Python repo. |
| Early runner integration | C and Small Basic smoke tests; V1/V2 runner and scoring; investigate prompt differences. | Common generation/scoring and separate model aliases. |
| Token mapping | Identify internal token names; inspect generated grammar definitions; review ambiguous patterns and PHP regenerated mappings. | Verified manual mappings and reproducible readable guidance. |
| Context/prompt development | Move from language-specific legacy contexts to fixed prefix budget; compact fragment instructions; explicit guided stopping instruction. | Frozen fragment-v2 prefix protocol; recognize instruction confound. |
| Multilingual preparation | Register nine languages; validate source/report paths and encodings (C++ cp1252 manifest). | 2,314 source files; 406,725 cursor positions; 365,510 eligible, zero final preparation failures. |
| Population and cohort | Profile prefix lengths, choose language-specific fixed budgets and freeze 100 eligible cursors/language, excluding the primary pilot. | 900 shared cursors, not random population inference. |
| Adaptive Top-20 | Preserve frequency order; skip raw empty structures without renumbering; three Without/Ideal repetitions and one per usable rank. | 20,211 planned accepted tasks/model; exact task identities. |

## Main CP stages

| Checkpoint | Question | Work | Evidence / outcome |
|---|---|---|---|
| CP-01 | Does guidance improve measured precision? | Run original HJ benchmark, nine languages/two models. | 40,422 accepted generations; historical raw results retained. |
| CP-02 | Is the metric/truncation implemented correctly? | Verify tokenization, cap and direct clipped precision parity. | All 40,422 checked; no scoring implementation discrepancy identified. |
| CP-03 | Why is raw Ideal better but capped sometimes worse? | Behavior, length, first token, exact prefix, retrieval coverage and case-level diagnostics. | 18/18 shorter mean Ideal outputs; 123 raw-up/capped-down reversals. |
| CP-04 | Do format and reference boundaries explain sensitivity? | E3/E4 Markdown normalization; source/reference checks; punctuation flags and exclusion sensitivity. | 1,500 removed wrappers, 64 ambiguous preserved; ten flags, not ten proven parser bugs. |
| CP-04D | Can original native collection be reproduced? | Inspect native code/converter; reproduce ten original files. | V0 byte-identical output, investigate offset, serialization and symbol identity. |
| CP-04E | Can defects be isolated without replacing HJ? | V1 offset, V2 extra guard, V3 explicit spans, V4 symbol IDs. | V4 V3-projection parity and identity evidence. |
| CP-04F | Are changes safe on multilingual fixtures? | Compare parse/collection and mode-0 states. | 35 paired files, one matched skip, 180/180 state queries. |
| CP-05A | Can corrected collection be converted consistently? | Adapter smoke and name-based aggregation checks. | Nine-language parity checks; multiline/ambiguous symbols recorded. |
| CP-05B | Can full corrected collection be produced? | Pilot then full LEARN/TEST; preserve exact paths, migrate checkpoints, record matched native failures. | 58,562 planned file operations, complete nine-language collection, coverage differences documented. |
| CP-05C | How did the DB change? | Compare original/corrected pair counts, frequencies and ranking. | 57,942→54,710 pairs; same ranking rule. |
| CP-05D | What changed at fixed cursor positions? | Same 900 queries and state checks; compare rankings and references. | 900 matching state queries, 414 Top-20 lists changed, nine missing references. |
| CP-06A | Can historical inputs/payloads be reconstructed? | Export exact manifests, prepared prompts, original DB/rank/hash evidence. | 40,422 fingerprints; 1,800 model-case records. |
| CP-06B | Can mapped structures be recreated exactly? | Preserve automatic/manual maps for all nine languages. | 18 exact mapping hashes. |
| CP-06BC | Which corrected calls are actually necessary? | Compare provider payloads deterministically before observing quality; audit reference text. | 39,690 tasks: 38,554 reused, 1,136 new; 811 unchanged texts, 80 changed, nine missing. |
| CP-06D | What changes when only references change? | Offline rescoring E1–E4; separate S0/S1/S2 and reused S3 tasks. | Reference-only effect isolated from sample restriction. |
| CP-06E | Complete changed-payload outputs. | Generate only unmatched requests. | 1,136 accepted additional generations (568/model). |
| CP-06F | Does the main conclusion survive corrections? | Complete S3, aggregate four variants/four policies and cluster bootstrap. | 41,558 unique generations across studies; raw advantage persists, E4 average Ideal advantage negative. |

## After CP-06F: freeze, clean implementation, documentation

| Stage | Work | Evidence |
|---|---|---|
| Historical freeze | Preserve original research branch/commit and artifacts. | `research-frozen` → `5f0360f`. |
| R1–R5 refactor | Rename package, unify offline preparation and execution, preserve frozen selection, move legacy/investigation files. | Clean implementation `500d68c`; no algorithm change. |
| R6 / DOC-04 parity | Compare exact prepared records and payloads, independently reproduce saved scores in WSL. | 1,800 records, 40,422 fingerprints and scores, 1,654 groups, 166 tests + six subtests; one C smoke source 19 matching cases. |
| DOC-05 | Enriched cohort with source position, references, ranking, prompt, task provenance and corrected scores. | 900 records, 811/80/9 reference statuses. |
| DOC-06 | Technical architecture and reproducibility documentation. | Operational guide and module responsibilities. |
| DOC-07 | Research protocol, decisions, limitations, problems and compact evidence. | Eight research guides and 13 compact evidence files. |
| DOC-08 | Consolidated research findings and conclusions. | `FINAL_RESULTS.md`. |
| DOC-09 | Figures, dashboard, viewer and glossary; exact corrected-reference mapping. | 871 unchanged + 20 mapped = 891 available; private viewer shards retained. |
| DOC-10 | Release manifest and verification. | 61 verified local files; original final tag `research-final-v1.0`. |
| DOC-11 | Expand README; fix root-only `results/` ignore pattern and preserve CSV bytes. | 13 evidence files tracked; CRLF whitespace check configured only for the check; commit `22b6d8e`. |
| Version verification | Preserve earlier accidentally tagged post-merge snapshot; publish tag v1.0.2 without moving existing tags. | Researcher verified local HEAD, origin/main and peeled `research-final-v1.0.2` identical. |
| DOC-12 | Supplemental documentation and real per-cursor examples; document unresolved native patch provenance boundary. | This package; no API calls, code changes, new experimental results or tag movement. |

## Research conclusion

Raw unigram precision increases under ideal structural guidance in both original and corrected experiments; normalized capped precision does not show the same mean improvement. Short references and output length/format affect the metric. Top-20 oracle demonstrates available alternatives rather than a deployable selector; it has a larger generation budget. Native correction improves integrity of reference/collection representation without introducing a new ranking method; corrected coverage is not uniformly higher. The contribution is integration, systematic evaluation, diagnosis and robustness analysis, not a new parser or a full replication of another author's research. Read [findings](RESEARCH_FINDINGS.md) and [limitations](LIMITATIONS.md) before making causal claims.
