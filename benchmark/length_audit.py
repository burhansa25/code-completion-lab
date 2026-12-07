"""READ-ONLY oracle diagnostic: cap generated tokens at reference token length.

This uses the reference length in evaluation; NEVER treat capped results as
deployable performance, replace the published raw results, or select a model.
"""
import argparse
import csv
import json
import math
from collections import defaultdict
from statistics import mean
from pathlib import Path
from .engine import read_manifest, read_success, build_tasks
from .cases import read_jsonl, sha_obj
from .scoring import sha_file, write_csv

RAW = "sacrebleu_unigram_precision"
CAP = "oracle_length_capped_unigram_precision"
POLICY = "sacrebleu_13a_token_cap_retokenized_v1"
METRICS = {RAW: "SacreBLEU 1-gram precision (%)",
           CAP: "Oracle reference-length-capped 1-gram precision (%)"}

def measure(rec, bleu):
    references = rec.get("references") or []
    if len(references) != 1 or not isinstance(references[0].get("text"), str):
        raise ValueError("Length evaluation requires exactly one reference")
    reference = references[0]["text"]
    response = rec["content"]
    reference_tokens = bleu.tokenizer(reference).split()
    tokens = bleu.tokenizer(response).split()
    kept = tokens[:len(reference_tokens)]
    capped = " ".join(kept)
    return {"case_id": rec["case_id"], "task_id": rec["task_id"],
            "condition": rec["condition"], "generation_status": rec["status"],
            "reference_tokens": len(reference_tokens), "prediction_tokens": len(tokens),
            "excess_tokens": max(0, len(tokens)-len(reference_tokens)),
            "raw_unigram_precision": bleu.sentence_score(response, [reference]).precisions[0],
            CAP: bleu.sentence_score(capped, [reference]).precisions[0] if kept else 0.0,
            "raw_prefix_exact": int(tokens[:len(reference_tokens)] == reference_tokens),
            "warning": "ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE"}



def inspect(run_dir, export=None):
    from sacrebleu.metrics import BLEU
    bleu = BLEU(effective_order=True, tokenize='13a')
    records = []
    for response_file in sorted(Path(run_dir).glob('files/*/responses.jsonl')):
        manifest = read_manifest(response_file.parent)
        if manifest is None:
            raise ValueError(f'Missing manifest: {response_file.parent}')
        for rec in read_success(response_file.parent, manifest).values():
            references = rec.get('references') or []
            if len(references) != 1 or 'text' not in references[0]:
                continue
            records.append(measure(rec, bleu))
    if not records:
        raise ValueError('No complete response records under ' + str(run_dir))
    if export:
        target = Path(export)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('x', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator='\n')
            w.writeheader(); w.writerows(records)
        print('Saved:', target)
    categories=defaultdict(list)
    for record in records:
        categories[record['condition']].append(record)
    for condition, items in sorted(categories.items()):
        n=len(items)
        raw=sum(i['raw_unigram_precision'] for i in items)/n
        cap=sum(i['oracle_length_capped_unigram_precision'] for i in items)/n
        print(f'{condition}: N={n}; raw={raw:.2f}%; ORACLE-capped={cap:.2f}%; '
              f'over-length={sum(i["excess_tokens"]>0 for i in items)}/{n}; '
              f'token-limited={sum(i["generation_status"] == "token_limited" for i in items)}/{n}')
    print('NOTE: reference length used ONLY after generation. These figures are diagnostic, not official.')
    return records


def report(run_dir):
    """Strict offline sidecar reporting; never overwrite original scores/reports.

    Reuse the exact historical length-audit cap and the same per-cursor RQ2
    aggregation, including the original Top-20 ranks and intentional skips.
    """
    import sacrebleu
    from sacrebleu.metrics import BLEU
    from benchmark import reporting as rq

    root = Path(run_dir)
    bleu = BLEU(effective_order=True, tokenize='13a')
    cases, scores, records, inputs = {}, {}, [], {}
    config = None
    cohort_path = root / 'cohort.json'
    groups = sorted((root / 'files').glob('*/cases.jsonl'))
    if not groups:
        raise ValueError(f'No prepared groups: {root}')
    for path in groups:
        directory = path.parent
        manifest = read_manifest(directory)
        if manifest is None:
            raise ValueError(f'Missing manifest: {directory}')
        prep = json.loads((directory / 'preparation_meta.json').read_text(encoding='utf-8'))
        meta = json.loads((directory / 'scores_meta.json').read_text(encoding='utf-8'))
        actual = {key: sha_file(directory / name) for key, name in (
            ('cases_sha256', 'cases.jsonl'), ('manifest_sha256', 'manifest.json'),
            ('responses_sha256', 'responses.jsonl'), ('scores_sha256', 'scores.csv'))}
        if any(meta.get(k) != v for k,v in actual.items()) or any(
            x.get('cases_sha256') != actual['cases_sha256'] for x in (manifest, prep)):
            raise ValueError(f'Frozen input/score checksum mismatch: {directory}')
        settings = manifest['settings']
        if settings != {k:v for k,v in prep['config'].items() if k != 'source'}:
            raise ValueError(f'Preparation settings mismatch: {directory}')
        if config is not None and config != settings:
            raise ValueError('Mixed experiment settings in one run')
        config = settings
        group_cases = read_jsonl(path)
        for case in group_cases:
            if case['case_id'] in cases or case.get('requested_top_k') != 20:
                raise ValueError('Duplicate case or non-Top-20 case in length report')
            if case['source_relative'] != prep['config']['source']:
                raise ValueError('Frozen case source mismatch')
            cases[case['case_id']] = case
        tasks = build_tasks(group_cases, manifest['model'], temperature=settings['temperature'],
                            max_tokens=settings['max_tokens'])
        if [t['task_id'] for t in tasks] != manifest['task_ids']:
            raise ValueError(f'Frozen task fingerprint mismatch: {directory}')
        accepted = read_success(directory, manifest)
        if set(accepted) != set(manifest['task_ids']):
            raise ValueError(f'Incomplete tasks: {directory}')
        raw_scores = rq.read_scores([directory / 'scores.csv'])
        if len(raw_scores) != len(tasks):
            raise ValueError(f'Raw score task count mismatch: {directory}')
        for task in tasks:
            rec = accepted[task['task_id']]
            if any(rec.get(k) != v for k,v in task.items()):
                raise ValueError(f'Response/task mismatch: {task["task_id"]}')
            key = (rec['case_id'], rec['payload']['model'], rec['condition'], str(rec['repetition']))
            old = raw_scores[key]
            if key in scores or old['prediction'] != rec['content']:
                raise ValueError(f'Duplicate task or raw prediction mismatch: {key}')
            item = measure(rec, bleu)
            if not math.isclose(float(old[RAW]), item['raw_unigram_precision'], rel_tol=0, abs_tol=1e-9):
                raise ValueError(f'Raw precision differs from original scoring: {key}')
            scores[key] = {**old, CAP: item[CAP]}
            records.append({**item, 'language': cases[key[0]]['language'], 'model': key[1],
                            'source_relative': rec['source_relative'], 'repetition': rec['repetition']})
        inputs[directory.name] = {**actual, 'preparation_meta_sha256': sha_file(directory / 'preparation_meta.json'),
                                  'scores_meta_sha256': sha_file(directory / 'scores_meta.json')}
    if config['scope'] in {'study', 'pilot'}:
        cohort = json.loads(cohort_path.read_text(encoding='utf-8'))
        selected = cohort['selected']
        ids = [row['case_id'] for row in selected]
        if (len(ids) != len(set(ids)) or set(ids) != set(cases)
                or cohort['selection_sha256'] != sha_obj(selected)
                or len(ids) != config[config['scope'] + '_size']):
            raise ValueError('Frozen cohort identity/count/hash mismatch')
        for row in selected:
            case = cases[row['case_id']]
            if (row['source'],row['cursor_byte']) != (case['source_relative'],case['cursor_byte']):
                raise ValueError('Frozen cohort source/cursor mismatch')
    if len(records) != sum(c['planned_api_requests'] for c in cases.values()):
        raise ValueError('Unexpected total task count')
    by_case, table = rq.compute(cases, scores, min_ideal_reps=config['ideal_repetitions'], metrics=METRICS)
    if len(by_case) != 2 * len(cases) or any(row['status'] != 'complete' for row in by_case):
        raise ValueError('Incomplete paired raw/capped score conditions')
    # Diagnostic denominators are outputs, not cursors. Keep all retrieved ranks
    # together as well as individual ranks; do not call this oracle Top-K scoring.
    categories = defaultdict(list)
    for rec in records:
        categories[rec['condition']].append(rec)
        if rec['condition'].startswith('guided_rank_'):
            categories['all_retrieved_outputs'].append(rec)
    diagnostics = []
    for condition, items in sorted(categories.items()):
        n = len(items)
        diagnostics.append({'condition': condition, 'n_outputs': n,
            'n_cases': len({r['case_id'] for r in items}),
            'mean_reference_tokens': mean(r['reference_tokens'] for r in items),
            'mean_prediction_tokens': mean(r['prediction_tokens'] for r in items),
            'mean_excess_tokens': mean(r['excess_tokens'] for r in items),
            'over_length_count': sum(r['excess_tokens'] > 0 for r in items),
            'over_length_pct': 100*sum(r['excess_tokens'] > 0 for r in items)/n,
            'token_limited_count': sum(r['generation_status']=='token_limited' for r in items),
            'token_limited_pct': 100*sum(r['generation_status']=='token_limited' for r in items)/n,
            'prefix_exact_pct': 100*sum(r['raw_prefix_exact'] for r in items)/n})
    out = root / 'analysis'
    outputs = {'rq2_length_by_task.csv': records, 'rq2_length_by_case.csv': by_case,
               'rq2_length_table.csv': table, 'rq2_length_diagnostics.csv': diagnostics}
    # Derived files only. Each is written atomically, metadata last; raw files
    # and old RQ2 reports are untouched. Do not run on an active generation.
    for name, rows in outputs.items():
        write_csv(out / name, rows)
    metadata = {'schema': 'rq2-length-report-v1', 'policy': POLICY,
                'sacrebleu_version': sacrebleu.__version__, 'n_cases': len(cases), 'n_tasks': len(records),
                'source_hashes': {name: sha_file(Path(__file__).resolve().parents[1] / name) for name in
                    ('benchmark/length_audit.py','benchmark/reporting.py')},
                'cohort_sha256': sha_file(cohort_path) if cohort_path.exists() else None,
                'inputs': inputs, 'outputs': {name: sha_file(out/name) for name in outputs}}
    target = out / 'rq2_length_meta.json'
    tmp = target.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(metadata, indent=2)+'\n', encoding='utf-8')
    tmp.replace(target)
    print(f'Length report complete: {len(cases)} cases, {len(records)} outputs; no API requests')
    for row in table:
        if row['aggregation'] == 'paired_micro':
            print(f"{row['metric']} | {row['condition']} | {row['score_pct']:.2f}% | N={row['n_cases']}")
    print('Saved:', out / 'rq2_length_table.csv')
    print('NOTE: capped evaluation uses reference length only AFTER generation; not deployable performance.')
    return by_case, table


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run-dir', type=Path, required=True)
    p.add_argument('--export', type=Path)
    p.add_argument('--report', action='store_true', help='Write complete paired raw/capped RQ2 sidecar reports (offline)')
    a=p.parse_args(argv)
    if a.report:
        if a.export:
            p.error('--report and --export are separate modes')
        report(a.run_dir)
    else:
        inspect(a.run_dir,a.export)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
