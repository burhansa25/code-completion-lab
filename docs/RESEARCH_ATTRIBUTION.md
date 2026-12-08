# Research attribution and end-to-end design

[Documentation menu](../README.md#documentation-menu--understand-the-research) · [Protocol](EXPERIMENTAL_PROTOCOL.md) · [Timeline](RESEARCH_TIMELINE.md)

## 1. Research boundary

This is an integration and systematic investigation of Hyeonjin's (HJ) Tree-sitter candidate collection with a Monir-inspired LLM code-completion evaluation. It is not an exact replication of either author's complete research, a new grammar/parser, a trained LLM, or a new candidate-ranking algorithm. The original HJ collection remains the primary historical experiment; the corrected native collection is separate robustness evidence. The attribution below describes the roles in our saved implementation and protocol, not a new line-by-line audit of Monir's upstream repository.

| Component | Origin | Our treatment |
|---|---|---|
| Modified Tree-sitter, language grammars, native parser states | HJ / Tree-sitter ecosystem | Use the preserved native executable, grammar libraries and corpus. |
| LEARN structural collection and state-to-candidate frequencies | HJ | Preserve original database and raw keys; independently recollect only for robustness. |
| TEST collection and reference report | HJ | Adapt report into benchmark cases; verify source offsets, then investigate boundaries. |
| Candidate retrieval | HJ | Python adapter reproduces state deduplication, summed frequencies and stable rank ties; no LLM score changes ranking. |
| Internal token mapping | HJ extension `src/mapLoader.ts` and generated token mappings | Adapt the mapping step, add conservative automatic conversion and grammar-reviewed manual overrides. |
| Guided vs unguided LLM comparison, ideal structure condition | Monir-inspired | Adapt to HJ candidate structures and our source/cursor protocol. |
| BLEU unigram evaluation | Monir-inspired | Use SacreBLEU 2.6.0 with 13a tokenizer and first precision component; not a claim of exact tokenizer/prompt/aggregation parity with upstream. |
| Unified execution and data preparation | Our implementation | `prepare.py`, `run.py`, `benchmark/`, task manifests, checksums, resume, provider abstraction. |
| Context budgets, frozen cohort and multilingual Top-20 protocol | Our experimental design | Nine languages, shared cursor identities, adaptive usable ranks and repeated baselines. |
| Output length and format investigation | Our analysis | E1–E4, prefix diagnostics, recall/F1, behavior categories and robustness checks. |
| Native collection correction | Our isolated changes to HJ source | Offset/extra handling, explicit spans and symbol identity; same grammar and frequency rule. |
| Corrected comparison and reuse | Our analysis | S0–S3, payload-matched reuse, new calls only for changed payloads, cluster bootstrap. |
| Documentation, figures, viewer and parity testing | Our engineering | Preserve original evidence, distinguish raw and corrected results, and provide repeatable evaluation. |

Upstream references: [HJ modified Tree-sitter](https://github.com/SwlabTreeSitter/tree-sitter/tree/Candidate_Collection), [HJ extension](https://github.com/chaendaya/code-completion-extension), [Monir code completion](https://github.com/monircse061/ChatGPT-Code-Completion-Work). Historical native commit `ffb73f2a09685acb9e31802d63b2fe9e002b7f02`. Current remote contents and exact Monir implementation have not been independently re-audited in DOC-12; do not claim complete replication or infer a defect in Monir from our measurements.

## 2. End-to-end model

```mermaid
flowchart TD
  A[HJ LEARN source] --> B[Native collection mode 3]
  B --> C[State-to-structure frequency DB]
  D[HJ TEST source] --> E[Native collection mode 1]
  E --> F[Reference and frozen cursor]
  F --> G[Native mode 0 retrieval]
  C --> G
  G --> H[Rank by summed frequency]
  H --> I[Readable token mapping]
  F --> J[Ideal structure mapping]
  F --> K[Without structure]
  I --> L[Separate LLM prompts]
  J --> L
  K --> L
  L --> M[Saved responses]
  M --> N[SacreBLEU raw scoring]
  F --> N
  M --> O[Length and format sensitivity]
  F --> O
  N --> P[Per-cursor and aggregate results]
  O --> P
```

LEARN does not train the LLM. TEST reference text and its length are withheld as independent generation inputs; the Ideal structure can contain literal grammar terminals, which are oracle information. The prefix can legitimately contain identical text from earlier code. The retrieved conditions use DB-derived structures, not ground-truth scoring. There is no parser-constrained decoding or syntax-enforced stopping mechanism in the API generation. A guided prompt includes a more specific stopping instruction, so the treatment changes both structural information and stopping instruction.

## 3. What was actually validated?

Original experiment: 900 frozen cursors, 1,800 model-case pairs, 40,422 accepted tasks. Corrected study: 891 cursors, 39,690 tasks, 38,554 reused and 1,136 new generations. Refactoring: 1,800 prepared model-case records and 40,422 task fingerprints matched; independent WSL scoring matched 40,422 historical scores in 1,654 source groups; 166 tests plus six subtests passed. One native C smoke file produced 19 matching eligible cases, differing only in timestamp. None of these checks means independent stochastic replication, semantic correctness or an exhaustive native parser proof.

See [retrieval and mapping](RETRIEVAL_AND_TOKEN_MAPPING.md), [scoring](SCORING_AND_TRUNCATION.md), [native investigation](NATIVE_COLLECTION_CORRECTION.md) and [actual cases](EXPERIMENTAL_CASE_STUDIES.md).
