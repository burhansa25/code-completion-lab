# Final WSL verification evidence

This document transcribes the reported terminal results from the completed R6 checks and DOC-05 installation. It supplements, rather than modifies, the earlier JSON parity report.

## Step 149 — Independent scoring

```text
FINAL SCORING PARITY
{
  "tasks": 40422,
  "identical_scores": 40422,
  "verified_groups": 1654
}
Differences: {}
PASS: All saved scores independently reproduced.
```

The executed script verified file hashes against `scores_meta.json`, loaded accepted historical tasks using `read_success`, recomputed `score_records` with `require_bleu=True`, joined rows by case ID, condition and repetition, and compared all recalculated fields against saved CSV rows. Numerical tolerance: relative 1e-12, absolute 1e-10. No historical files were rewritten.

## Step 150 — Native preparation

```text
Source: ansi_c/the-c-programming-language-2nd-edition-solutions/chapter_1/exercise_1_01/hello_world.c
Historical eligible cases: 19
Reconstructed eligible cases: 19
Matching cursor identities: 19
Field differences: {'created_utc': 19}
```

Both batch case-file checksums were checked against their respective summaries. The only field difference was the new preparation timestamp. This verifies one C source file, not full-corpus native recollection.

## Step 151 — Enriched dataset

```text
Total cursor records: 900
Language counts: {'c': 100, 'cpp': 100, 'haskell': 100, 'java': 100, 'javascript': 100, 'php': 100, 'python': 100, 'ruby': 100, 'smallbasic': 100}
Reference statuses: {'unchanged_text': 811, 'changed_text': 80, 'missing_at_frozen_cursor': 9}
Original ranked candidates: 43783
Corrected ranked candidates: 41866
PASS: Enriched cohort validated.
```

The terminal excerpts are user-reported execution evidence, not a new independent execution in the documentation environment.
