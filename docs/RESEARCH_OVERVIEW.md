# Research overview

## Motivation and scope

The project evaluates whether structural candidates collected from Hyeonjin's modified Tree-sitter pipeline help a language model complete a source-code fragment at a known cursor. It adapts the comparison of unguided and guided generation from the Monir workflow. The contribution is a controlled benchmark and an investigation of its measurement behavior, not a new parser, retrieval ranking algorithm, or claim of reproducing every aspect of Monir's study.

## Research questions

The following are working descriptions of the experimental questions, rather than quotations of the original authors' research questions.

1. How much of the historical reference structure is present in the retrieved candidate ranking?
2. How do unguided, ideal-structure-guided and retrieved-structure-guided generations compare under the same cursor and context budget?
3. To what extent do output length, wrappers, reference extraction and candidate collection explain or qualify the measured difference?

## Study design

The main study uses nine languages, 900 frozen cursor positions, two configured models (gpt-6-luna and grok-4.20-0309-non-reasoning), and 40,422 accepted generation tasks. Candidate collection and frequency ranking are inherited from HJ. The ideal structure is reference-derived and is deliberately an oracle, not a deployable input. Retrieved candidates are supplied separately, one structure per generation. The baseline receives no structure. See [protocol](EXPERIMENTAL_PROTOCOL.md) and [dataset](EXPERIMENTAL_DATASET.md).

## Research boundary

The original HJ outputs remain the primary experiment. A separate corrected collection and evaluation tests robustness to discovered extraction and serialization issues. The corrected analysis preserves frozen cursor identity and uses 891 matched cases; it never silently substitutes another cursor. The original results remain unchanged.

## Main conclusion

Raw unigram precision improves under ideal guidance in the original and corrected experiments. The gain is sensitive to output length and Markdown formatting. Reference and database corrections change some scores and ranks but do not eliminate this pattern. Thus the results demonstrate a measured benefit under the raw metric, not an unconditional improvement in next-fragment correctness or deployment performance. See [findings](RESEARCH_FINDINGS.md) and [limitations](LIMITATIONS.md).

## Evidence and reproducibility

The refactor reproduced 1,800 model-case records and 40,422 task fingerprints; the WSL verification reproduced all saved scores. Native preparation was verified on one C file. These are software and measurement integrity checks, not independent model replication. See [reproducibility](../REPRODUCIBILITY.md) and [artifact index](ARTIFACT_INDEX.md).
