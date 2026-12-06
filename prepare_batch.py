#!/usr/bin/env python3
"""Prepare per-source-file HJ batches for all nine languages (offline only).

Requires pre-existing HJ native parser, grammar, candidate DB, source/test
corpus and reference reports. Does not build the HJ candidate DB. Existing
output directories are never overwritten; no LLM API is used.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from benchmark_v2.cases import eligible
from benchmark_v2.languages import LANGUAGES, extensions_for
from benchmark_v2.mapping import convert_structure, load_mapping, mapping_provenance

REPO = Path(__file__).resolve().parent


def default_asset_paths(args):
    """Try conventional ~/PL layouts, while keeping every path overridable."""
    base = args.hj_base.expanduser().resolve()
    if base.name == 'smallbasic' and base.parent.name == 'codecompletion_benchmarks':
        pl = base.parent.parent
    else:
        pl = base
    small = pl/'codecompletion_benchmarks'/'smallbasic'
    language = args.language

    def choose(explicit, candidates, description):
        if explicit is not None:
            return explicit
        for candidate in candidates:
            if candidate.exists():
                return candidate
        raise FileNotFoundError(f'{description} not found automatically. Supply the corresponding --path argument. Searched: {candidates}')

    return {
        'source_dir': choose(args.source_dir,
            ([small/'tree-sitter-smallbasic'/'SB_Sample'] if language == 'smallbasic' else []) +
            [pl/'codecompletion_benchmarks'/language/'TEST'], '--source-dir'),
        'report_dir': choose(args.report_dir,
            [small/'tree-sitter'/'reports'/language], '--report-dir'),
        'grammar': choose(args.grammar,
            ([small/'tree-sitter-smallbasic'/'smallbasic.so'] if language == 'smallbasic' else []) +
            ([pl/'tree-sitter-php'/'php'/'parser.so'] if language == 'php' else []) +
            [pl/('tree-sitter-'+language)/(language+'.so')], '--grammar'),
        'executable': choose(args.executable,
            [small/'tree-sitter'/'TreeSitterCutFile',
             small/'tree-sitter'/'TreeSitterCutFile.exe'], '--executable'),
        'database': choose(args.database,
            [pl/'code-completion-extension'/'resources'/language/'candidates.json',
             small/'code-completion-extension'/'resources'/language/'candidates.json'], '--database'),
    }


def digest(data):
    return hashlib.sha256(data).hexdigest()


def report_key(relative):
    return relative.replace('/', '_').replace('..', '') + '.json'


def read_rows(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def write_new(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as handle:
        handle.write(text)


def prepare(args):
    base = args.hj_base.expanduser().resolve()
    resolved = default_asset_paths(args)
    sources = resolved['source_dir'].expanduser().resolve()
    reports = resolved['report_dir'].expanduser().resolve()
    grammar = resolved['grammar'].expanduser().resolve()
    exe = resolved['executable'].expanduser().resolve()
    database = resolved['database'].expanduser().resolve()
    output = args.out.expanduser().resolve()
    mapping_path = args.mapping.expanduser().resolve() if args.mapping else database.with_name('token_mapping.json')
    manual_path = args.manual_mapping.expanduser().resolve() if args.manual_mapping else None
    if output.exists():
        raise FileExistsError('Output already exists; choose a new --out directory: ' + str(output))
    for path in (grammar, exe, database):
        if not path.is_file():
            raise FileNotFoundError(path)
    for path in (sources, reports):
        if not path.is_dir():
            raise NotADirectoryError(path)
    if manual_path and not manual_path.is_file():
        raise FileNotFoundError(manual_path)
    suffixes = extensions_for(args.language)
    source_index = defaultdict(list)
    for item in sorted(p for p in sources.rglob('*')
                       if p.is_file() and p.suffix.lower() in suffixes):
        relative = item.relative_to(sources).as_posix()
        source_index[report_key(relative)].append(relative)
    available_reports = sorted(p for p in reports.glob('*.json')
                               if p.is_file() and Path(p.stem).suffix.lower() in suffixes)
    if args.file:
        target = report_key(args.file)
        available_reports = [p for p in available_reports if p.name == target]
        if not available_reports:
            raise FileNotFoundError('Reference report for --file missing: ' + target)
    encoding_manifest = {}
    if args.encoding_manifest:
        encoding_manifest = json.loads(args.encoding_manifest.read_text(encoding='utf-8'))
        if not isinstance(encoding_manifest, dict) or not encoding_manifest:
            raise ValueError('Encoding manifest must be a nonempty object')
        for relative, item in encoding_manifest.items():
            if source_index.get(report_key(relative)) != [relative]:
                raise ValueError('Unknown or ambiguous encoding source: ' + relative)
            raw = (sources / relative).read_bytes()
            if item['encoding'] != 'cp1252' or digest(raw) != item['sha256']:
                raise ValueError('Encoding manifest mismatch: ' + relative)
            raw.decode('cp1252')
        if args.only_reviewed_encoding:
            targets = {report_key(relative) for relative in encoding_manifest}
            available_reports = [p for p in available_reports if p.name in targets]
            if not args.file and {p.name for p in available_reports} != targets:
                raise ValueError('Reviewed encoding source missing reference report')
    elif args.only_reviewed_encoding:
        raise ValueError('--only-reviewed-encoding requires --encoding-manifest')
    if not available_reports:
        raise ValueError('No HJ reference reports found; generate/locate them first')
    automatic = load_mapping(mapping_path)
    manual = load_mapping(manual_path)
    mapping_meta = mapping_provenance(mapping_path if mapping_path.is_file() else None, manual_path)
    totals = Counter()
    failures, files = [], []
    for index, report in enumerate(available_reports, 1):
        choices = source_index.get(report.name, [])
        if len(choices) != 1:
            failures.append({'report': report.name, 'reason': f'ambiguous/missing source: {len(choices)}'})
            print(f'[{index}/{len(available_reports)}] {report.name}: source match count {len(choices)}', flush=True)
            continue
        relative = choices[0]
        folder = output / 'files' / digest(relative.encode())[:12]
        folder.mkdir(parents=True, exist_ok=False)
        prepared = folder / 'prepared.jsonl'
        log = folder / 'prepare.log'
        command = [sys.executable, str(REPO/'prepare_hj_benchmark.py'),
                   '--base', str(base), '--language', args.language,
                   '--source-dir', str(sources), '--grammar', str(grammar),
                   '--executable', str(exe), '--database', str(database),
                   '--reference-dir', str(reports), '--file', relative,
                   '--mode', '0', '--output', str(prepared)]
        if relative in encoding_manifest:
            command.extend(['--source-encoding', encoding_manifest[relative]['encoding']])
        with log.open('w', encoding='utf-8') as handle:
            status = subprocess.run(command, cwd=REPO, stdout=handle, stderr=subprocess.STDOUT).returncode
        if status not in (0, 2) or not prepared.exists():
            failures.append({'report': report.name, 'reason': str(log)})
            continue
        source_bytes = (sources / relative).read_bytes()
        raw_report = json.loads(report.read_text(encoding='utf-8'))
        rows = read_rows(prepared)
        expected = {int(k) for k in raw_report}
        if {row['cursor_byte'] for row in rows} != expected or len(rows) != len(expected):
            raise ValueError(f'Prepared cursor offsets do not match report: {relative}')
        if any(row['source_sha256'] != digest(source_bytes) or
               row['reference_sha256'] != digest(report.read_bytes()) for row in rows):
            raise ValueError(f'Hash provenance mismatch: {relative}')
        counts = Counter()
        cases = []
        for row in rows:
            if not eligible(row, 3):
                counts['excluded_' + row['status']] += 1
                continue
            row['mapping_policy'] = 'hj-manual-v1'
            row.update(mapping_meta)
            # Ranking and source structures are frozen. Readability metadata is new.
            warnings = []
            for item in row['top_candidates']:
                readable, note = convert_structure(item['structure'], automatic, manual)
                item['readable_structure'] = readable
                warnings.extend(note)
            for ref in row['references']:
                readable, note = convert_structure(ref['structure'], automatic, manual)
                ref['readable_structure'] = readable
                warnings.extend(note)
            row['mapping_notices'] = warnings
            if any(n['status'] == 'needs_review' for n in warnings):
                counts['excluded_unresolved_mapping'] += 1
                continue
            if warnings:
                counts['automatic_mapping_review'] += 1
            cases.append(row)
        cases_text = ''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in cases)
        cases_path = folder / 'cases.jsonl'
        write_new(cases_path, cases_text)
        counts['llm_positions'] = len(cases)
        totals.update(counts)
        files.append({'source': relative, 'report': report.name,
                      'positions': len(rows), 'counts': dict(counts),
                      'cases': cases_path.relative_to(output).as_posix(),
                      'cases_sha256': digest(cases_text.encode('utf-8'))})
        print(f'[{index}/{len(available_reports)}] {relative}: {len(cases)}/{len(rows)} eligible', flush=True)
    summary = {'schema': 'hj-per-file-batch-v1', 'language': args.language,
               'reports': len(available_reports), 'files_prepared': len(files),
               'failures': failures, 'totals': dict(totals),
               'mapping': mapping_meta, 'files': files}
    name = 'summary.partial.json' if failures else 'summary.json'
    write_new(output/name, json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(f'Saved: {output/name} | eligible={totals["llm_positions"]} | failures={len(failures)}')
    return 2 if failures else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--language', required=True, choices=list(LANGUAGES))
    p.add_argument('--hj-base', type=Path, default=Path.home()/'PL')
    p.add_argument('--source-dir', type=Path, help='Override auto-discovery in ~/PL')
    p.add_argument('--report-dir', type=Path, help='Override auto-discovery in ~/PL')
    p.add_argument('--grammar', type=Path, help='Override auto-discovery in ~/PL')
    p.add_argument('--executable', type=Path, help='Override auto-discovery in ~/PL')
    p.add_argument('--database', type=Path, help='Override auto-discovery in ~/PL')
    p.add_argument('--mapping', type=Path, help='HJ token_mapping.json (default: sibling of candidates.json)')
    p.add_argument('--manual-mapping', type=Path, help='Manually reviewed JSON overrides')
    p.add_argument('--file', help='One relative source path (default: all paired reports)')
    p.add_argument('--encoding-manifest', type=Path, help='Reviewed relative source paths, encodings and SHA256 hashes')
    p.add_argument('--only-reviewed-encoding', action='store_true', help='Prepare only sources in encoding manifest')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args(argv)
    try:
        return prepare(args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    sys.exit(main())
