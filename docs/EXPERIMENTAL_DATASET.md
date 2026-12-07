# Experimental dataset and data dictionary

## Population and cohort

The original TEST preparation contains 2,314 source files and 406,725 cursor positions, of which 365,510 are eligible for LLM benchmarking. The final frozen cohort contains exactly 100 per language, independently of the relative size of each language's population. Both models use the same 900 positions. The cohort is not a random representative sample of the full corpus. The following population counts were verified in the WSL prepared-batch summary inspection.

| Language | Files | Eligible cursors | Frozen cursors | Tasks per model |
| --- | --- | --- | --- | --- |
| c | 106 | 43668 | 100 | 2443 |
| cpp | 187 | 51505 | 100 | 2380 |
| haskell | 155 | 50124 | 100 | 2369 |
| java | 205 | 49248 | 100 | 2074 |
| javascript | 130 | 47962 | 100 | 2437 |
| php | 523 | 44480 | 100 | 2054 |
| python | 473 | 42669 | 100 | 2292 |
| ruby | 508 | 34801 | 100 | 2341 |
| smallbasic | 27 | 1053 | 100 | 1821 |

Source files, reference reports, executable, grammar, candidate database and mapping identities are recorded by checksum. C++ preparation includes explicitly reviewed CP1252 inputs; the original source bytes are not rewritten. The exact frozen population is available in `research/cohort/`. The historical 60-row CSV under `docs/` is not the final sample.

## Enriched dataset

`research/cohort/enriched/cases.jsonl` contains one nested record per cursor. `cases.csv` is a flat index and `top20_candidates.csv` is a long-format table; complete rankings remain in JSONL. See the enriched README for the actual schema and conventions. The files contain 43,783 original and 41,866 corrected ranked candidate entries across all cursors; these are not unique DB state/structure pairs. The cursor byte is zero-based, line and byte/character column are one-based and LF-delimited. Character column counts Unicode code points, not display width. Byte spans are end-exclusive. Source prefix re-encoding matches all 900 offsets.

| Field group | Meaning |
|---|---|
| identity | Language, selection order, source-relative path, case ID and cursor offset |
| original prepared record | Exact original prefix, references, parser states, candidate pool, actual prompts and provenance |
| full rankings | Original/corrected raw structures, readable mappings, frequency and rank; unresolved mapping notices retained |
| corrected reference | Text, structure, numeric symbol identities and byte spans at the same cursor |
| corrected_reference_status | unchanged_text, changed_text, or missing_at_frozen_cursor |
| corrected task plan | Payload hashes, reuse identity and available corrected scores; full payload omitted as redundant |

## Reference status and missingness

811 references have unchanged text, 80 have changed text and 9 have no corrected reference at the frozen cursor. The original record is never overwritten by a corrected record. Missing corrected fields are not zeros. Nearby offsets are diagnostic only. Ranking of the historical raw structure and ranking of the corrected structure are distinct variables. Candidate retrieval coverage must specify which structure is its target.

## Task counts and reuse

Original: 900 cursors × two models = 1,800 model-case pairs, 40,422 accepted tasks. Corrected: 891 × two = 1,782 model-case pairs, 39,690 tasks. The corrected plan contains 31,300 same-condition reuses, 7,254 cross-rank reuses and 1,136 new tasks; total unique generations across both studies 41,558. Cross-rank reuse is permitted because rank itself is not included in the provider payload. One-to-one payload matching is required; no response-quality selection occurs.

| Language | Same condition reuse | Cross-rank reuse | New tasks | Excluded model-case pairs |
| --- | --- | --- | --- | --- |
| c | 4008 | 708 | 136 | 0 |
| cpp | 4102 | 420 | 128 | 4 |
| haskell | 2192 | 2006 | 332 | 4 |
| java | 3440 | 444 | 78 | 6 |
| javascript | 3730 | 966 | 164 | 0 |
| php | 3324 | 662 | 48 | 2 |
| python | 4126 | 290 | 114 | 2 |
| ruby | 3270 | 1310 | 100 | 0 |
| smallbasic | 3108 | 448 | 36 | 0 |

## Storage and access

The cohort identity index and enriched dataset are distinct from raw responses. Historical response texts and corrected generation outputs remain in their original archives and result directories. Do not infer historical file availability from a path alone. Local absolute paths are provenance, not portable paths. Import CSV code text as text rather than executing spreadsheet expressions. Preserve upstream source licensing and check redistribution permissions before public release. See `ARTIFACT_INDEX.md` for exact archive names and checksums.
