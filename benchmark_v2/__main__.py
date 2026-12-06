"""Read-only results entrypoint: python -m benchmark_v2 results.

No provider imports, network connections, writes, or API calls.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from .languages import LANGUAGES

CONDITIONS = ("WithoutGuide", "WithIdealGuide", "WithinTop3Guide", "WithTop1Guide", "WithinTop20Guide")
METRICS = {
    "unigram": ("sacrebleu_unigram_precision", "SacreBLEU 1-gram precision (%)"),
    "sequence": ("sequence_matcher_raw", "SequenceMatcher (%)"),
    "bleu": ("sacrebleu_sentence_13a", "Sentence BLEU 13a (%)"),
    "truncated": ("oracle_length_capped_unigram_precision", "Oracle reference-length-capped 1-gram precision (%)"),
}
AGGREGATIONS = ("micro_cursor", "macro_file", "paired_micro")


def load_report(path, aggregation):
    """Return score rows indexed by (metric, condition), ignoring other aggregations."""
    data = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        required = {"metric", "condition", "aggregation", "score_pct", "n_cases", "n_files"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Missing columns: " + ", ".join(sorted(required - set(reader.fieldnames or []))))
        for row in reader:
            if row["aggregation"] != aggregation:
                continue
            key = (row["metric"], row["condition"])
            if key in data:
                raise ValueError(f"Duplicate metric/condition: {key}")
            value = float(row["score_pct"]) if row["score_pct"] else None
            if value is not None and not math.isfinite(value):
                raise ValueError(f"Non-finite score: {key}")
            data[key] = (value, row["n_cases"], row["n_files"])
    return data


def merge_length_report(report, aggregation, rows):
    """Load only verified derived capped rows; retain official raw score rows."""
    table = report.with_name("rq2_length_table.csv")
    meta_path = report.with_name("rq2_length_meta.json")
    if not table.exists() and not meta_path.exists():
        return
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if (meta.get("schema") != "rq2-length-report-v1"
                or meta.get("policy") != "sacrebleu_13a_token_cap_retokenized_v1"
                or meta["outputs"][table.name] != hashlib.sha256(table.read_bytes()).hexdigest()):
            raise ValueError("Length report policy/checksum mismatch")
        cohort = report.parent.parent / "cohort.json"
        if meta.get("cohort_sha256") is not None and hashlib.sha256(cohort.read_bytes()).hexdigest() != meta["cohort_sha256"]:
            raise ValueError("Length report cohort changed")
        derived = load_report(table, aggregation)
        raw_metric = METRICS["unigram"][0]
        cap_metric = METRICS["truncated"][0]
        raw_rows = {key: value for key,value in rows.items() if key[0] == raw_metric}
        if not raw_rows or raw_rows != {key: value for key,value in derived.items() if key[0] == raw_metric}:
            raise ValueError("Length report raw scores do not match official report")
        caps = {key: value for key,value in derived.items() if key[0] == cap_metric}
        if set(caps) != {(cap_metric,key[1]) for key in raw_rows} or any(
                value[0] is None or value[1:] != raw_rows[(raw_metric,key[1])][1:]
                for key,value in caps.items()):
            raise ValueError("Missing or unmatched capped conditions")
        rows.update(caps)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"WARNING: skipping length report {table}: {exc}")


def discover(root, aggregation, scope, all_runs):
    """Pick the most recently modified report for each language/model/scope/profile."""
    candidates = {}
    for report in root.glob("*/*/*/*/analysis/rq2_table.csv"):
        run = report.parent.parent
        run_scope, model, language = run.parent.name, run.parent.parent.name, run.parent.parent.parent.name
        if scope != "all" and run_scope != scope:
            continue
        try:
            rows = load_report(report, aggregation)
            merge_length_report(report, aggregation, rows)
        except (ValueError, OSError) as exc:
            print(f"WARNING: skipping invalid report {report}: {exc}")
            continue
        if not rows:
            continue
        # Keep prompt profiles distinct: they are different experiments.
        with report.open(encoding="utf-8-sig", newline="") as fh:
            meta = next(csv.DictReader(fh), {})
        profile = meta.get("prompt_profile", "unknown")
        key = (run_scope, language, model, profile)
        candidates.setdefault(key, []).append((report.stat().st_mtime, run.name, report, rows))
    selected = []
    omitted = 0
    for key, matches in sorted(candidates.items()):
        matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
        chosen = matches if all_runs else matches[:1]
        omitted += len(matches) - len(chosen)
        for _, run_id, path, rows in chosen:
            selected.append((key, run_id, path, rows))
    return selected, omitted


def format_pct(entry):
    if entry is None or entry[0] is None:
        return "—"
    return f"{entry[0]:.2f}"


def print_results(root, metric, aggregation, scope, all_runs, paths=False):
    reports, omitted = discover(root, aggregation, scope, all_runs)
    if not reports:
        print(f"No RQ2 reports found under {root.resolve()}. Finish --stage report first.")
        return 1
    wanted = list(METRICS) if metric == "all" else (["unigram", "truncated"] if metric == "length" else [metric])
    for metric_name in wanted:
        metric_key, label = METRICS[metric_name]
        if metric_name == "truncated" and not any(any(k[0] == metric_key for k in rows) for _, _, _, rows in reports):
            if metric != "all":
                print("No verified capped reports. Run benchmark_v2.length_audit --run-dir ... --report first.")
                return 1
            continue
        print(f"\n{label}  |  aggregation={aggregation}")
        print(f"{'Language':<12} {'Model':<9} {'Scope':<6} {'N':>5} "
              f"{'Without':>9} {'Ideal':>9} {'Top3*':>9} {'Top1':>9} {'Top20*':>9}  Run ID")
        print("-" * 95)
        for (run_scope, language, model, profile), run_id, path, rows in reports:
            scores = [rows.get((metric_key, condition)) for condition in CONDITIONS]
            if not any(item is not None for item in scores):
                continue
            counts = {item[1] for item in scores if item is not None}
            n_cases = next(iter(counts)) if len(counts) == 1 else "varies"
            print(f"{language:<12} {model:<9} {run_scope:<6} {n_cases:>5} "
                  + " ".join(f"{format_pct(item):>9}" for item in scores)
                  + f"  {run_id}")
            if paths:
                print(f"  profile={profile} | {path}")
    print("\n* Top3/Top20 = oracle best-of-k guided predictions (uses reference scores; up to 20).")
    if omitted:
        print(f"Showing latest report per language/model/scope/prompt profile; {omitted} older run(s) hidden. Use --all-runs.")
    if all(key[0] == "smoke" for key, *_ in reports):
        print("NOTE: Smoke-test results are exploratory, not full-benchmark conclusions.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m benchmark_v2", description="RQ2 benchmark utilities")
    sub = p.add_subparsers(dest="command", required=True)
    res = sub.add_parser("results", help="Show saved RQ2 scores without running any API")
    res.add_argument("--root", type=Path, default=Path("results/v2"))
    res.add_argument("--metric", choices=[*METRICS, "length", "all"], default="all")
    res.add_argument("--aggregation", choices=AGGREGATIONS, default="micro_cursor")
    res.add_argument("--scope", choices=["smoke", "pilot", "study", "full", "all"], default="all")
    res.add_argument("--all-runs", action="store_true", help="Include superseded runs")
    res.add_argument("--paths", action="store_true", help="Print source CSV paths and prompt profiles")
    audit = sub.add_parser("audit", help="Inspect saved predictions and normalize Markdown for secondary analysis")
    audit.add_argument("--root", type=Path, default=Path("results/v2"))
    audit.add_argument("--language", choices=[*LANGUAGES, "all"], required=True)
    audit.add_argument("--model", required=True, help="Provider alias: grok, luna, gpt or gpt4o")
    audit.add_argument("--scope", choices=["smoke", "pilot", "study", "full"], default="smoke")
    audit.add_argument("--run-id", help="Select an exact existing run ID")
    audit.add_argument("--limit-cases", type=int, default=3)
    audit.add_argument("--show-predictions", action="store_true")
    audit.add_argument("--show-prompts", action="store_true")
    stats = sub.add_parser("stats", help="Read-only paired Top-1 effect with file-cluster bootstrap CI")
    stats.add_argument("--root", type=Path, default=Path("results/v2"))
    stats.add_argument("--scope", choices=["pilot", "study", "full"], default="study")
    stats.add_argument("--metric", choices=["unigram", "sequence", "bleu", "all"], default="all")
    stats.add_argument("--language", choices=[*LANGUAGES, "all"], default="all")
    stats.add_argument("--model", choices=["grok", "luna", "gpt", "gpt4o", "all"], default="all")
    stats.add_argument("--condition", choices=["top1", "ideal"], default="top1")
    stats.add_argument("--bootstrap", type=int, default=5000)
    stats.add_argument("--seed", type=int, default=2027)
    stats.add_argument("--all-runs", action="store_true")
    stats.add_argument("--export", type=Path, help="Optional new CSV path (never overwrites)")
    boundaries = sub.add_parser("boundaries", help="Audit HJ reference provenance and span boundaries without LLM calls")
    boundaries.add_argument("--language", choices=[*LANGUAGES, "all"], required=True)
    boundaries.add_argument("--input", type=Path, action="append", default=[],
                            help="Prepared JSONL file or directory; repeatable")
    boundaries.add_argument("--root", type=Path, default=Path("results"),
                            help="Base results path used for automatic discovery")
    boundaries.add_argument("--limit", type=int, default=8,
                            help="How many example rows to print (0 hides details)")
    boundaries.add_argument("--export", type=Path, help="Optional new CSV path (never overwrites)")
    mapping = sub.add_parser("mapping-audit", help="Read-only HJ grammar-token inventory")
    mapping.add_argument("--language", choices=[*LANGUAGES, "all"], default="all")
    mapping.add_argument("--hj-base", type=Path, default=Path.home()/"PL")
    mapping.add_argument("--resources-dir", type=Path)
    mapping.add_argument("--export", type=Path)
    mapping.add_argument("--review-dir", type=Path)
    prefix = sub.add_parser("prefix-audit", help="Audit token budget across prepared input cases")
    prefix.add_argument("--language", choices=list(LANGUAGES), required=True)
    prefix.add_argument("--batch-dir", type=Path, required=True)
    prefix.add_argument("--export", type=Path)
    length = sub.add_parser("length-audit", help="Reference-length cap ORACLE diagnostic; not a primary metric")
    length.add_argument("--run-dir", type=Path, required=True)
    length.add_argument("--export", type=Path)
    length.add_argument("--report", action="store_true", help="Write paired raw/capped reports from complete Top-20 runs")
    args = p.parse_args(argv)
    if args.command == "mapping-audit":
        from .mapping_audit import audit_languages
        resources = args.resources_dir or args.hj_base/"code-completion-extension"/"resources"
        langs = list(LANGUAGES) if args.language == "all" else [args.language]
        audit_languages(resources, langs, args.export, args.review_dir)
        return 0
    if args.command == "prefix-audit":
        from .prefix_audit import audit
        audit(args.batch_dir, args.language, args.export)
        return 0
    if args.command == "length-audit":
        from .length_audit import main as length_main
        flags = ["--run-dir", str(args.run_dir)]
        if args.export:
            flags.extend(["--export", str(args.export)])
        if args.report:
            flags.append("--report")
        return length_main(flags)
    if args.command == "results":
        return print_results(args.root, args.metric, args.aggregation, args.scope, args.all_runs, args.paths)
    if args.command == "stats":
        from .stats import collect_stats, print_stats, export_stats
        try:
            rows = collect_stats(args.root, scope=args.scope, metric=args.metric,
                                 bootstrap=args.bootstrap, seed=args.seed,
                                 language=args.language, model=args.model,
                                 all_runs=args.all_runs, condition=args.condition)
            print_stats(rows)
            if args.export:
                export_stats(rows, args.export)
                print(f"Saved: {args.export}")
            return 0
        except (OSError, ValueError, KeyError) as exc:
            p.error(str(exc))
    if args.command == "audit":
        from .audit import audit_run
        languages = ["c", "smallbasic"] if args.language == "all" else [args.language]
        models = ["grok", "gpt"] if args.model == "all" else [args.model]
        if args.run_id and len(languages) * len(models) != 1:
            p.error("--run-id requires a single language and model")
        status = 0
        for language in languages:
            for model in models:
                try:
                    status = max(status, audit_run(args.root, language, model, args.scope, args.run_id,
                                                   limit_cases=args.limit_cases,
                                                   show_predictions=args.show_predictions,
                                                   show_prompts=args.show_prompts))
                except (OSError, ValueError, KeyError) as exc:
                    if len(languages) * len(models) == 1:
                        p.error(str(exc))
                    print(f"WARNING: audit unavailable for {language}/{model}: {exc}")
                    status = 1
        return status
    if args.command == "boundaries":
        from .boundaries import audit_prepared
        languages = ["c", "smallbasic"] if args.language == "all" else [args.language]
        if len(languages) > 1 and (args.input or args.export):
            p.error("For --language all, omit --input and --export; run each language separately to override paths/export")
        status = 0
        for language in languages:
            try:
                status = max(status, audit_prepared(language, args.input, root=args.root,
                                                    limit=args.limit, export=args.export))
            except (OSError, ValueError, KeyError) as exc:
                if len(languages) == 1:
                    p.error(str(exc))
                print(f"WARNING: boundaries unavailable for {language}: {exc}")
                status = 1
        return status
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
