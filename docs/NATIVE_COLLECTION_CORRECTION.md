# Native collection correction: a plain-language and technical guide

[Documentation menu](../README.md#documentation-menu--understand-the-research) · [Problems and findings](PROBLEMS_AND_FINDINGS.md) · [Timeline](RESEARCH_TIMELINE.md)

## 1. What was wrong, and what was not wrong?

Imagine a reader annotating a book. The parser describes grammatical structure; the collector records that description and the corresponding source coordinates; a converter turns the records into a reference report. A correct grammatical description can still be associated with an incomplete quote or the wrong page number. We investigated the collector and the conversion boundary rather than replacing Tree-sitter's parser or language grammars.

The original HJ implementation collects state-to-structure counts from LEARN (mode 3) and references from TEST (mode 1). Mode 0 retrieves states at a cursor. The original TEST converter describes `candidate_text` as debugging/display information. Our use of this text as ground truth requires independent validation of the complete boundary. A source-slice match at the recorded offset is not sufficient: a truncated prefix of the right reference can still match the source. CP-04 flagged ten suspicious punctuation cases, not ten proven parser defects.

## 2. Actual C++ case: a valid structural description, incomplete recorded reference

Source: `Absolute-Cpp-Solutions-master/Chapter 3/Self-Test Exercises/4.cpp`; case `39cd5be12b8536c24f01dc98`; cursor 73, state 8096.

The native regression source bytes show the following code (line endings displayed as ordinary newlines):

```cpp
int main(){
    /* What is the function of the int argument to the void function exit?
    */
    //Ans: If it's exit(1), then it says that the program executed with error
    //      If it's exit(0), then it says that the program executed successfully.
}
```

The candidate is `{ }`. Comments are not executable statements; a grammar-level description can omit them. However, the literal source between the two braces includes comments and newlines. The original report recorded only the opening brace plus CR (`{\r`); a CSV transport represented that newline as LF (`{\n`). Both are incomplete for the two-component structure. The original raw lexeme format writes source text into a line-based record. Newlines in the text can break its boundaries, and text length is not a reliable substitute for byte spans. The source itself is not corrupt.

| Component | Byte span (end exclusive) | Text |
|---|---|---|
| Opening brace | [73, 74) | `{` |
| Closing brace | [322, 323) | `}` |
| Contiguous corrected reference | [73, 323) | 250 bytes, including 248 intervening bytes |

A source coordinate is a byte position, not a line number. The V4 regression record has symbol IDs 67 and 68 and records both component spans. Reconstructing `source_bytes[73:323]` returns the exact contiguous source text. It is not the same as concatenating the two components (`{}`). We retain gaps and comments for contiguous completion scoring, and preserve component spans for investigation. A model generating `{}` may still be structurally sensible; requiring original comments is a reference-policy limitation, not proof of semantic error. The corrected reference is an explicitly defined alternative, not the only valid completion. Original scoring is retained.

## 3. Actual PHP case: wrong source coordinate

Source: `php-8-objects-patterns-practice-main/src/ch04/batch06_8/Runner.php`; case `404a19e5f6e2eb7387b3edb7`; frozen cursor 232; state 81.

The exact relevant source ends as follows:

```php
        print $u->calculateTax(100) . "\n";
/* /suspended_listing 04.41 */
    }
}
```

The old collector reported structure `}` at byte 232, which is actually `s` in the comment. The corrected record is the closing brace at byte 263 with span [263,264), raw symbol ID 24. This 31-byte displacement arises because a temporary offset counter failed to advance while skipping extra subtrees. Skipping comments in a grammar description is valid; forgetting their byte lengths in the source-coordinate counter is not. The repair advances the counter when skipping an extra. Unlike C++, this is a wrong start location, not merely an incomplete end. The frozen cursor is never moved to 263: this case has no corrected reference at byte 232 and is excluded only from the matched robustness cohort.

## 4. Actual Ruby cases: a lossy displayed name

Eight flags had `)` as raw candidate and `"` as reference. The internal `_string_end` symbol ID 140 and anonymous right-parenthesis ID 10 can share the public name `)`. The grammar/scanner context determines the actual terminator. An ID is like a unique identity number when two names coincide. V4 records raw numeric IDs, which distinguish these identities without changing the raw name-based ranking. The eight regression target records all show ID 140. Do not replace every `)` with `"`; string termination can depend on context, and an ordinary closing parenthesis is different. The diagnostic IDs are not new retrieval keys. The finding does not establish a wrong parse tree.

## 5. Exact native changes and validation

Historical native commit `ffb73f2a09685acb9e31802d63b2fe9e002b7f02`. V0 reproduces all ten original `.data` files byte-for-byte. The following V1–V3 excerpts are supported by `CP-04E-V4-Source-Inspection.zip/current_native_changes.diff` (`lib/src/parser.c`).

V1: advance the temporary source counter for skipped extras:

```c
if (ts_subtree_extra(children[j])) {
    temp_ctx.byte_offset += ts_subtree_total_bytes(children[j]);
    continue;
}
```

V2: add `!is_extra` to the leaf emission condition, not a global change to grammar parsing:

```c
if (is_leaf && !is_extra && is_valid_sym && !current_is_error &&
    running_state > 0 && running_state < ctx->lang->state_count &&
    ts_language_next_state(ctx->lang, running_state, child_sym) != 0) {
```

V3: change TEST lexeme serialization from `@offset: <raw text>` to explicit byte spans:

```c
fprintf(ctx->file, "  @span %u %u\n", start_byte, length_byte);
```

The downstream adapter validates bounds rather than silently clipping. V4 adds `@ids` metadata to the output for both TEST and LEARN, with raw symbol IDs in order. The saved V4 mode 1/3 outputs and regression summaries verify the IDs and preserved V3 projection. Important archive boundary: the saved source-inspection diff contains the V1–V3 edits, but not the V4 `@ids` addition. It is **not** a complete independently rebuildable V4 patch. Preserve the isolated corrected source worktree/builds and original V4 regression/build evidence; export the exact complete native patch/source separately if needed. DOC-12 does not invent a missing patch or rebuild the collector.

| Version | Purpose | Recorded evidence |
|---|---|---|
| V0 | Baseline | 10/10 original native outputs reproduced |
| V1 | Offset accounting | 3/10 fixtures changed compared with original |
| V2 | Extra emission guard | 4/10 fixtures changed compared with original |
| V3 | Explicit spans | Multiline/gapped source boundaries available |
| V4 | Raw identity | 10/10 V3 projections identical; LEARN/TEST identity parity; all eight Ruby flags ID 140 |

V0 SHA256 `c2428b5e98dce8f839b1924de3629df0f1e671606208823e8413094c9c87ce9b`; V4 SHA256 `44658065c15c72ec685197790e17fdf55d65c9003ba239720094fb53eaf69ed7`. Multilingual regression CP-04F: 36 fixtures, 35 paired successful files, one matched Small Basic skip, 180/180 mode-0 state queries identical. CP-05D subsequently matched retrieval states for all 900 frozen cases. This is strong scoped evidence, not proof that all parser behavior is identical.

## 6. Recollection, not a new ranking algorithm

CP-05A validates the corrected collection adapter; CP-05B recollects LEARN and TEST in a separate workspace. The raw structure names remain the aggregation keys and the frequency rule is unchanged. Python adapter handling was also refined for multiline headers and distinct Ruby paths; matched PHP native crashes and Small Basic skips were recorded instead of fabricated successes. PHP invalid-pointer crash cause was not fully established. Historical Ruby flattened filenames can collide (`lib/rack/protection.rb` vs `lib/rack_protection.rb`); the historical winner is unknown. Fifteen JavaScript historically nonempty paths were empty in the corrected collection. Thus database differences reflect collection and coverage, not a clean one-patch causal estimate.

| DB quantity | Original | Corrected |
|---|---:|---:|
| States | 9,238 | 9,147 |
| Distinct state–structure pairs | 57,942 | 54,710 |
| Occurrences | 38,664,036 | 37,384,666 |

3,232 pairs removed, no new raw pairs; 1,114 retained frequencies changed. CP-05D identical deduplicated states at all 900 cursors; ordered lists changed for 9 Top-1, 93 Top-3, 275 Top-10 and 414 Top-20 cases. Coverage of the same historical raw reference structures: Top-1 299→302, Top-3 555→572, Top-10 803→810, Top-20 857→853, all 885→877. Correction does not uniformly improve retrieval; its objective is integrity.

## 7. Exactly why 900, 891, 871 and 811 are different

The original experiment always retains 900 cursor identities (100 per language). At the same frozen offsets, 891 corrected references exist, and nine do not. Do not relocate those nine. For the 891 available references there are two independent classifications: actual reference text (811 unchanged, 80 changed), and readable structure mapping (871 unchanged, 20 mapped). The 20 mapped cases remain part of the 891. The 871 does not mean 871 correct predictions, 871 unchanged texts, or a smaller experiment.

The following cross-tab was computed from all 900 final enriched JSON records in `DOC-09-Dashboard-and-Glossary.zip`, not inferred from marginal counts:

| Text status | Mapping unchanged | Mapping applied | No mapping (missing reference) | Total |
|---|---:|---:|---:|---:|
| unchanged_text | 802 | 9 | 0 | 811 |
| changed_text | 69 | 11 | 0 | 80 |
| missing_at_frozen_cursor | 0 | 0 | 9 | 9 |
| Total | 871 | 20 | 9 | 900 |

Earlier CSV-based text comparison counted 92 changed references; 12 of those were newline representation artifacts. Compare original prepared JSON text and source bytes, not text normalized by CSV reading. Final comparison: 811 unchanged, 80 changed, 9 missing. The nine missing cases are listed below from CP-05D; the exact cause of each is not asserted to be identical to the PHP example.

| Language | Source path | Frozen byte | Case ID |
|---|---|---:|---|
| cpp | `tour-of-cpp-main/07-concepts-and-generic-programming/printf.cc` | 104 | `9764457e349eccccb7a99276` |
| cpp | `tour-of-cpp-main/10-input-and-output/anytoany.cc` | 595 | `4f74c7adcc180f70d4bd81e1` |
| haskell | `LPFP/MagneticField.hs` | 3262 | `125090fde5cc5bcf3c4c8405` |
| haskell | `learn-haskell-by-example-main/chapter12+13/pbmagick/src/Graphics/PNM/Parsing.hs` | 2376 | `e3aca794944044620901540a` |
| java | `Intro-to-Java-Programming-master/Exercise_09/Exercise_09_07/Exercise_09_07.java` | 2744 | `d9fa3d102182437695cd51c8` |
| java | `Intro-to-Java-Programming-master/Exercise_06/Exercise_06_28/Exercise_06_28.java` | 424 | `d90f6c72e34d47e73a8f4c43` |
| java | `Intro-to-Java-Programming-master/Exercise_18/Exercise_18_03/Exercise_18_03.java` | 1191 | `7058bef34ea0f813612679d5` |
| php | `php-8-objects-patterns-practice-main/src/ch04/batch06_8/Runner.php` | 232 | `404a19e5f6e2eb7387b3edb7` |
| python | `pcc/chapter_12/piloting_the_ship/settings.py` | 287 | `f9f85ebcfea373e13afc45bd` |

Matched language counts: C 100, C++ 98, Haskell 98, Java 97, JS 100, PHP 99, Python 99, Ruby 100, Small Basic 100. Both models use the same matched 891 cases.

## 8. How the correction enters scoring

S0 original full (900) → S1 original matched (891) isolates restriction; S1 → S2 reference-only re-scores the same historical predictions against corrected references; S2 → S3 uses the corrected ranking/reference and updated prompt payloads. Of 39,690 corrected tasks, 38,554 reused historical outputs (31,300 same condition, 7,254 cross-rank); 1,136 new tasks, 568/model, were needed. Reuse was deterministic, one-to-one, identical payload, before considering quality. Rank itself is not an API payload field. Model drift across collection times remains a limitation; no control reruns. No original raw response or score is overwritten.

## 9. Where the evidence lives

- `investigations/collection/cp05_collection_adapter_v2.py`, `cp05_recollect_v4.py`: corrected collection and adapters; preserve older adapter for migration.
- `investigations/retrieval/cp05d_compare.py`, `cp05d_frozen_inputs.json`: fixed-cursor original/corrected state and ranking comparison.
- `investigations/evaluation/cp06d_rescore.py`, `cp06e_generate.py`: rescoring and new generations.
- `research/results/database_comparison.csv`, `CP-05D_summary.json`, `CP-06BC_summary.json`, `CP-06F_aggregate_summary.csv`: compact evidence.
- Private `CP-04D-Native-Baseline.zip`, `CP-04D-Native-Source-Audit.zip`, `CP-04E-Native-V1.zip` through V4, `CP-04E-V4-Source-Inspection.zip`, `CP-04F-Multilingual-Smoke.zip`, `CP-05C-Database-Comparison-Inputs.zip`, `CP-05D-Frozen-Cohort.zip`: detailed source/collection/regression evidence. Check the [artifact index](ARTIFACT_INDEX.md) for archived hashes.
- External `~/PL/tree-sitter-corrected/`, `~/PL/native-collector-builds/v0` through `v4`, `~/PL/benchmarks_collection_corrected/`: the isolated local research workspace. Do not overwrite original HJ assets. Full rebuild depends on exact native source, compatible grammar and corpus; not all of these are distributed with this repository.

See [scoring](SCORING_AND_TRUNCATION.md) for reference-dependent metrics and [limitations](LIMITATIONS.md) for validity caveats.
