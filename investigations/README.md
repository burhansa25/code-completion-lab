# Research Investigations

This directory contains research-specific workflows used
to investigate the original structural-guidance benchmark.

These scripts are separate from the primary benchmark
entry points, `prepare.py` and `run.py`.

## Collection

- `cp05_collection_adapter.py`: original collection adapter,
  retained for historical checkpoint migration.
- `cp05_collection_adapter_v2.py`: final collection adapter.
- `cp05_recollect_v4.py`: final corrected collection runner.

## Retrieval

- `cp05d_compare.py`: comparison of original and corrected
  retrieval on the frozen experimental cohort.
- `cp05d_frozen_inputs.json`: frozen comparison inputs.

## Evaluation

- `cp06d_rescore.py`: offline corrected-reference rescoring.
- `cp06e_generate.py`: historical missing-generation workflow.

Run investigation scripts from the repository root.

Original script names and contents are intentionally
preserved because historical checkpoints depend on source
checksums and neighboring filenames.

These workflows are not required for ordinary benchmark
execution. Existing investigation results should not be
overwritten or regenerated unnecessarily.

The missing-generation workflow requires explicit paid
execution authorization. No additional generation is needed
to inspect the completed research.
