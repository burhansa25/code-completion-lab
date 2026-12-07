#!/usr/bin/env python3
"""Unified offline preparation portal for structural guidance benchmarks."""

import argparse
import shlex
import sys
from pathlib import Path

from benchmark.languages import LANGUAGES
from benchmark.preparation import main as prepare_main


REPO = Path(__file__).resolve().parent
DEFAULT_OUTPUT = REPO / "results" / "prepared"
CPP_ENCODING_MANIFEST = (
    REPO / "results" / "audits" / "cpp_encoding_review_v5.json"
)

CUSTOM_ASSET_FLAGS = (
    "--source-dir",
    "--report-dir",
    "--grammar",
    "--executable",
    "--database",
    "--mapping",
    "--manual-mapping",
    "--encoding-manifest",
    "--only-reviewed-encoding",
    "--file",
)


def has_flag(args, flag):
    return any(
        arg == flag or arg.startswith(flag + "=")
        for arg in args
    )


def build_plan(language, output, extra):
    args = list(extra)

    manual = REPO / "mappings" / "manual" / f"{language}.json"

    if not has_flag(args, "--manual-mapping") and manual.is_file():
        args.extend(["--manual-mapping", str(manual)])

    custom_corpus = any(
        has_flag(args, flag)
        for flag in (
            "--hj-base",
            "--source-dir",
            "--report-dir",
        )
    )

    if (
        language == "cpp"
        and not custom_corpus
        and not has_flag(args, "--encoding-manifest")
    ):
        if not CPP_ENCODING_MANIFEST.is_file():
            raise ValueError(
                "Standard C++ preparation requires the reviewed "
                f"encoding manifest: {CPP_ENCODING_MANIFEST}. "
                "Supply --encoding-manifest explicitly."
            )

        args.extend([
            "--encoding-manifest",
            str(CPP_ENCODING_MANIFEST),
        ])

    return [
        "--language", language,
        "--out", str(output),
        *args,
    ]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)

    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "For advanced single-language options, run "
            "python -m benchmark.preparation --help."
        ),
    )

    parser.add_argument(
        "--language",
        required=True,
        choices=[*LANGUAGES, "all"],
    )

    parser.add_argument(
        "--out",
        type=Path,
        help=(
            "Output directory for one language; parent directory "
            "for --language all."
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the preparation plan without creating files.",
    )

    known, extra = parser.parse_known_args(argv)

    if known.language == "all":
        invalid = [
            flag for flag in CUSTOM_ASSET_FLAGS
            if has_flag(extra, flag)
        ]

        if invalid:
            parser.error(
                "Language-specific overrides require a single "
                "language: " + ", ".join(invalid)
            )

        languages = list(LANGUAGES)
    else:
        languages = [known.language]

    plans = []

    try:
        for language in languages:
            if known.out is None:
                output = DEFAULT_OUTPUT / language
            elif known.language == "all":
                output = known.out / language
            else:
                output = known.out

            output = output.expanduser().resolve()

            args = build_plan(language, output, extra)
            plans.append((language, output, args))

    except ValueError as exc:
        parser.error(str(exc))

    print("========== PREPARATION PLAN ==========")

    for language, output, args in plans:
        print(f"\nLanguage: {language}")
        print(f"Output:   {output}")
        print(
            "Command:  "
            + shlex.join([
                sys.executable,
                "-m",
                "benchmark.preparation",
                *args,
            ])
        )

        if output.exists():
            print("WARNING: Output already exists; will not overwrite.")

    if known.dry_run:
        print("\nDry-run complete. No preparation executed.")
        return 0

    # Check every destination before starting a multi-language batch.
    conflicts = [
        str(output)
        for _, output, _ in plans
        if output.exists()
    ]

    if conflicts:
        parser.error(
            "Existing output directories will not be overwritten:\n"
            + "\n".join(conflicts)
        )

    for index, (language, output, args) in enumerate(plans, 1):
        print(
            f"\n========== [{index}/{len(plans)}] "
            f"{language.upper()} =========="
        )

        status = prepare_main(args)

        if status:
            print(
                f"Preparation failed for {language}: "
                f"exit status {status}",
                file=sys.stderr,
            )
            return status

    print("\nAll requested preparation jobs completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
