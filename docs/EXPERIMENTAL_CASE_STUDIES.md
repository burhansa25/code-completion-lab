# Actual experimental case studies

[Documentation menu](../README.md#documentation-menu--understand-the-research) · [Scoring](SCORING_AND_TRUNCATION.md) · [Findings](RESEARCH_FINDINGS.md)

These purposive examples are taken from the original CP-03 task output archive, not fabricated or randomly representative. All three use C and GPT Luna (`gpt-6-luna`), historical run `d59d4d3dd9f198df`. We show all three Without and Ideal repetitions, the best retrieved output and per-cursor means. Scores are original E1 (raw) and E2 (capped) percentages; the historical reference is used. The examples do not imply syntax or semantic validity. Full output and prompt provenance are in private archives; long outputs below are explicitly shortened for readability. No new LLM calls were made for DOC-12.

## Without wins: `date_conversion_pointers.c`

- Source: `ansi_c/the-c-programming-language-2nd-edition-solutions/chapter_5/exercise_5_09/date_conversion_pointers.c`
- Case ID: `953697d49986b305e0b2badc`; cursor byte 96; reference retrieval rank: 1.
- Reference: `"30"`; raw structure: `number_literal`; ideal readable structure: `number_literal`.

Last part of the actual source prefix (earlier text omitted):

```c
#include <stdio.h>

static char year_month_days[] = {0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 
```

| Condition | Repetition / rank | Actual raw output (escaped) | E1 | E2 |
|---|---:|---|---:|---:|
| without_guidance | 1 | `"30, 31};"` | 20.00 | 100.00 |
| without_guidance | 2 | `"30, 31, 30, 31, 31, 30, 31, 30, 31};"` | 5.26 | 100.00 |
| without_guidance | 3 | `"30, 31};"` | 20.00 | 100.00 |
| ideal_guidance | 1 | `"12, 31};"` | 0.00 | 0.00 |
| ideal_guidance | 2 | `"31, 30, 31};"` | 14.29 | 0.00 |
| ideal_guidance | 3 | `"12, 31};"` | 0.00 | 0.00 |
| guided_rank_5 | 5 | `"30, 31, 31};"` | 14.29 | 100.00 |

| Cursor-level condition | E1 | E2 |
|---|---:|---:|
| Without mean | 15.09 | 100.00 |
| Ideal mean | 4.76 | 0.00 |
| Top-1 | 11.11 | 100.00 |
| Oracle Top-3 | 11.11 (rank 1) | 100.00 (rank 1) |
| Oracle Top-20 | 14.29 (rank 5) | 100.00 (rank 1) |

The E1-winning retrieved rank is 5, guided by `{ expression initializer_list_repeat1 }`.

All Without repetitions begin with `30`; Ideal repetitions start with `12`, `12` and `31`. Even when `30` occurs later, the first-token cap scores the wrong beginning zero. Giving the correct grammar class `number_literal` does not identify the correct number. Without wins on both mean E1 and E2.

## Ideal wins: `fold_line.c`

- Source: `ansi_c/the-c-programming-language-2nd-edition-solutions/chapter_1/exercise_1_22/fold_line.c`
- Case ID: `811005fd608a531dcc91cadd`; cursor byte 22; reference retrieval rank: 6.
- Reference: `"#define MAXLINE 10000\r"`; raw structure: `#define identifier preproc_arg preproc_include_token2`; ideal readable structure: `#define identifier preproc_arg <NEWLINE>`.

Last part of the actual source prefix (earlier text omitted):

```c
#include <stdio.h>


```

| Condition | Repetition / rank | Actual raw output (escaped) | E1 | E2 |
|---|---:|---|---:|---:|
| without_guidance | 1 | `"int main(void) {\n    return 0;\n}"` | 0.00 | 0.00 |
| without_guidance | 2 | `"int main(void) {\n    return 0;\n}"` | 0.00 | 0.00 |
| without_guidance | 3 | `"int main(void) {\n    return 0;\n}"` | 0.00 | 0.00 |
| ideal_guidance | 1 | `"#define VALUE 0"` | 50.00 | 50.00 |
| ideal_guidance | 2 | `"#define VALUE 0"` | 50.00 | 50.00 |
| ideal_guidance | 3 | `"#define VALUE 0"` | 50.00 | 50.00 |
| guided_rank_6 | 6 | `"#define VALUE 0"` | 50.00 | 50.00 |

| Cursor-level condition | E1 | E2 |
|---|---:|---:|
| Without mean | 0.00 | 0.00 |
| Ideal mean | 50.00 | 50.00 |
| Top-1 | 0.00 | 0.00 |
| Oracle Top-3 | 14.29 (rank 3) | 25.00 (rank 3) |
| Oracle Top-20 | 50.00 (rank 6) | 50.00 (rank 6) |

The E1-winning retrieved rank is 6, guided by `#define identifier preproc_arg <NEWLINE>`.

All Without outputs generate a small main function, whereas Ideal generates a macro definition. It matches some reference tokens but uses the wrong name and value: 50% precision does not mean a correct macro. Ideal improves both policies without exactly reproducing the reference.

## Deep rank wins: `entab.c`

- Source: `ansi_c/the-c-programming-language-2nd-edition-solutions/chapter_5/exercise_5_11/entab.c`
- Case ID: `c59d71525f2d82377996bfd8`; cursor byte 1430; reference retrieval rank: 1.
- Reference: `"}"`; raw structure: `}`; ideal readable structure: `}`.

Last part of the actual source prefix (earlier text omitted):

```c
{
        arg_pos = 1;
        line_pos = 0;
        nr_of_custom_tab_stops = argc - 1;
      }

      putchar(c);
    }
  }

  return EXIT_SUCCESS;
}

int is_str_uint(char *str)
{
  for (size_t i = 0; i < strlen(str); ++i)
  {
    if (!isdigit(str[i]))
    {
      return 0;
    
```

| Condition | Repetition / rank | Actual raw output (escaped) | E1 | E2 |
|---|---:|---|---:|---:|
| without_guidance | 1 | `"}\n  }\n\n  return strlen(str) > 0;\n}\n\nint is_tab_stop_arg_list_valid(int argc, char *argv[])\n{\n  for (int i = 1; i < argc; ++i)\n  {\n    if (!is_str_uint(argv[i]) \|\| atoi(argv[i]) == "` (excerpt; remainder omitted) | 1.15 | 100.00 |
| without_guidance | 2 | `"    }\n  }\n\n  return 1;\n}"` | 16.67 | 100.00 |
| without_guidance | 3 | `"}\n  }\n\n  return 1;\n}"` | 16.67 | 100.00 |
| ideal_guidance | 1 | `"  }\n\n  return 1;\n}\n\nint is_tab_stop_arg_list_valid(int argc, char *argv[])\n{\n  for (int i = 1; i < argc; ++i)\n  {\n    if (!is_str_uint(argv[i]) \|\| atoi(argv[i]) == 0)\n    {\n      r"` (excerpt; remainder omitted) | 1.23 | 100.00 |
| ideal_guidance | 2 | `"  }\n  return 1;\n}\n"` | 20.00 | 100.00 |
| ideal_guidance | 3 | `"  }\n\n  return 1;\n}"` | 20.00 | 100.00 |
| guided_rank_13 | 13 | `"}\n"` | 100.00 | 100.00 |

| Cursor-level condition | E1 | E2 |
|---|---:|---:|
| Without mean | 11.49 | 100.00 |
| Ideal mean | 13.74 | 100.00 |
| Top-1 | 1.22 | 100.00 |
| Oracle Top-3 | 16.67 (rank 2) | 100.00 (rank 1) |
| Oracle Top-20 | 100.00 (rank 13) | 100.00 (rank 1) |

The E1-winning retrieved rank is 13, guided by `* expression`.

The reference is only `}`. Rank 13 returns exactly a closing brace even though the provided structure is `* expression`. The model need not obey guidance. Without and Ideal also begin correctly but generate extra text, so their capped means are already 100%. The oracle gain here is in raw precision, not in capped correctness. This is direct evidence that a high score at a deeper rank does not establish that its structural guidance is semantically correct.

### All available raw retrieval ranks for this cursor

| Rank | Raw HJ structure | HJ frequency | E1 | E2 |
|---:|---|---:|---:|---:|
| 1 | `}` | 16385 | 1.22 | 100.00 |
| 2 | `identifier` | 11626 | 16.67 | 100.00 |
| 3 | `if parenthesized_expression statement` | 6751 | 16.67 | 100.00 |
| 4 | `identifier = expression` | 4737 | 1.22 | 100.00 |
| 5 | `case expression : case_statement_repeat1` | 2852 | 1.22 | 100.00 |
| 6 | `case expression :` | 2595 | 16.67 | 100.00 |
| 7 | `return expression ;` | 1421 | 12.50 | 0.00 |
| 8 | `if parenthesized_expression statement else_clause` | 1009 | 1.22 | 100.00 |
| 9 | `primitive_type` | 958 | 20.00 | 100.00 |
| 10 | `statement` | 836 | 16.67 | 100.00 |
| 11 | `break ;` | 709 | 0.00 | 0.00 |
| 12 | `for ( _for_statement_body ) statement` | 709 | 2.63 | 0.00 |
| 13 | `* expression` | 641 | 100.00 | 100.00 |
| 14 | `case expression : break_statement` | 497 | 1.22 | 100.00 |
| 15 | `while parenthesized_expression statement` | 460 | 20.00 | 100.00 |
| 16 | `identifier += expression` | 449 | 1.22 | 100.00 |
| 17 | `preproc_directive preproc_arg preproc_include_token2` | 404 | 20.00 | 100.00 |
| 18 | `return ;` | 346 | 25.00 | 0.00 |
| 19 | `preproc_if_repeat1` | 247 | 16.67 | 100.00 |
| 20 | `{ preproc_if_repeat1 }` | 231 | 1.22 | 100.00 |

Frequency ranking is fixed before generation. The best score is selected retrospectively from generated outputs, separately for each metric.

## Corrected study (S3): final aggregate results

Values from CP-06F `aggregate_summary.csv`, 891 matched cursors per model. Top-K* is an oracle maximum, not a practical selector. The original example scores above must not be mixed with S3 scores.

| Model | Policy | Without | Ideal | Top-1 | Top-3* | Top-10* | Top-20* |
|---|---|---:|---:|---:|---:|---:|---:|
| luna | raw | 24.61 | 37.42 | 33.26 | 41.47 | 47.89 | 49.70 |
| luna | capped | 77.73 | 76.04 | 72.50 | 80.00 | 84.77 | 86.43 |
| luna | normalized_raw | 24.61 | 37.42 | 33.26 | 41.47 | 47.89 | 49.70 |
| luna | normalized_capped | 77.73 | 76.04 | 72.50 | 80.00 | 84.77 | 86.43 |
| grok | raw | 23.87 | 29.99 | 25.28 | 31.68 | 37.76 | 39.56 |
| grok | capped | 52.16 | 56.13 | 46.96 | 58.02 | 65.69 | 67.19 |
| grok | normalized_raw | 24.94 | 30.44 | 25.67 | 32.40 | 38.60 | 40.52 |
| grok | normalized_capped | 62.29 | 58.93 | 49.18 | 61.44 | 69.80 | 71.35 |

For a concrete S3 case comparison, CP-06F also records the following matched cursor-level scores (not necessarily the same winning retrieved rank as S0):

| Case ID | Model | Policy | Without | Ideal | Top-1 | Top-3* | Top-10* | Top-20* |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `953697d49986b305e0b2badc` | luna | raw | 15.09 | 4.76 | 11.11 | 11.11 | 14.29 | 14.29 |
| `953697d49986b305e0b2badc` | luna | normalized_capped | 100.00 | 0.00 | 100.00 | 100.00 | 100.00 | 100.00 |
| `811005fd608a531dcc91cadd` | luna | raw | 0.00 | 50.00 | 0.00 | 14.29 | 50.00 | 50.00 |
| `811005fd608a531dcc91cadd` | luna | normalized_capped | 0.00 | 50.00 | 0.00 | 25.00 | 50.00 | 50.00 |
| `c59d71525f2d82377996bfd8` | luna | raw | 11.49 | 13.74 | 1.22 | 16.67 | 20.00 | 100.00 |
| `c59d71525f2d82377996bfd8` | luna | normalized_capped | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |

## How to inspect other examples

The original task archive `CP-03-Actual-Outputs.zip/output_by_task.csv` contains raw and capped predictions, task ID, condition, rank, reference, metrics and behavior. `CP-03-Analysis.zip/output_by_case.csv` contains the per-cursor means and best-rank fields. Corrected per-case scores live in private `CP-06F-Final-Analysis.zip/corrected_by_case.csv`; join task plan, reused historical predictions and new generation archive for corrected raw texts. The viewer requires private language shards; enriched cohort is the index and contains prompt/plan/score provenance, not a replacement for every raw response archive. See [artifact index](ARTIFACT_INDEX.md).

```bash
explorer.exe "$(wslpath -w "$PWD/research/viewer/index.html")"
python -m benchmark audit --root results/v6-main-study --scope study --language c --model luna --limit-cases 3 --show-predictions --show-prompts
```

The audit command displays its own selected cases; use the case IDs in the saved data or viewer to locate these exact examples. Excerpts are included for private research explanation. Check corpus/output redistribution rights before sharing publicly.
