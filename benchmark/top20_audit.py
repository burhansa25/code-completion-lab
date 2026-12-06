"""Offline, streaming audit of eligible HJ cases before multilingual Top-20 runs.
Checks byte/report/rank/mapping provenance; lexical extent flags are NOT proof of
complete grammar spans. No source, database, or existing result modifications.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from .cases import hash_bytes, ranked_pool, eligible
from .mapping import convert_structure
from .boundaries import _reference_in_report, IDENT_BYTE, text_kind


def verify(path, expected):
    data = Path(path).read_bytes()
    if hash_bytes(data) != expected:
        raise ValueError(f"Hash mismatch: {path}")
    return data


def audit_language(root, language, profile):
    summary = json.loads(verify(root / 'summary.json', profile['summary_sha256']))
    if summary['language'] != language or summary['failures'] or summary['files_prepared'] != summary['reports']:
        raise ValueError(f'Invalid batch: {root}')
    assets = {}
    mapped_cache = {}
    def asset(path, digest):
        if not path:
            if digest:
                raise ValueError('Hash without asset path')
            return {}
        key = (path, digest)
        if key not in assets:
            assets[key] = json.loads(verify(path, digest))
        return assets[key]
    counts, unresolved, review, flags, ranks = Counter(), Counter(), Counter(), Counter(), Counter()
    examples = {}
    seen = set()
    for i, entry in enumerate(summary['files'], 1):
        path = root / entry['cases']
        # One file at a time. Verify checksum before streaming JSONL.
        verify(path, entry['cases_sha256'])
        source_key = report_key = None
        file_count = 0
        with path.open(encoding='utf-8') as handle:
            for line in handle:
                if not line.strip():
                    continue
                case = json.loads(line)
                ident = case['case_id']
                def require(ok, message):
                    if not ok:
                        raise ValueError(f'{language}: {entry["source"]}: {ident}: {message}')
                require(case['language'] == language and case['source_relative'] == entry['source'], 'source/language mismatch')
                require(ident not in seen and eligible(case, 3), 'duplicate or ineligible case')
                seen.add(ident)
                sk = (case['source_path'], case['source_sha256'])
                rk = (case['reference_path'], case['reference_sha256'])
                if source_key is None:
                    source_key, report_key = sk, rk
                    source = verify(*sk)
                    report = json.loads(verify(*rk))
                require(sk == source_key and rk == report_key, 'inconsistent file provenance')
                prov = case.get('provenance') or {}
                encoding = prov.get('source_encoding', 'utf-8')
                require(encoding in {'utf-8', 'cp1252'}, 'unsupported encoding')
                cursor = int(case['cursor_byte'])
                ref = case['references'][0]
                text = ref['text']
                end = cursor + len(text.encode(encoding))
                require(0 <= cursor < end <= len(source), 'invalid span')
                require(source[:cursor].decode(encoding) == case['prefix'], 'prefix mismatch')
                require(ref['start_byte'] == cursor and ref['end_byte_from_text'] == end and source[cursor:end] == text.encode(encoding), 'reference mismatch')
                require(_reference_in_report(ref, report.get(str(cursor))), 'reference missing from HJ report')
                db = asset(prov['database_path'], prov['database_sha256'])
                k = min(20, int(case['candidate_count']))
                # All ranks rebuilt, including the 3-candidate case; parity checked.
                pool = ranked_pool(case, int(case['candidate_count']), database=db)
                norm = lambda s: s.replace(' ', '')
                target = norm(ref['structure'])
                rank = next((n for n, x in enumerate(pool, 1) if norm(x['structure']) == target), None)
                require(rank == ref.get('retrieval_rank'), 'reference rank mismatch')
                require(case.get('mapping_policy') == 'hj-manual-v1', 'unexpected mapping policy')
                auto = asset(case.get('token_mapping_path'), case.get('token_mapping_sha256'))
                manual = asset(case.get('manual_mapping_path'), case.get('manual_mapping_sha256'))
                pending = set()
                blank_ranks = []
                blank_ideal = False
                for position, item in enumerate([ref, *pool[:k]]):
                    cache_key = (case.get('token_mapping_sha256'), case.get('manual_mapping_sha256'), item['structure'])
                    if cache_key not in mapped_cache:
                        mapped_cache[cache_key] = convert_structure(item['structure'], auto, manual)
                    mapped, notices = mapped_cache[cache_key]
                    if not mapped.strip():
                        category = 'blank_ideal' if position == 0 else 'blank_retrieved'
                        counts[category + '_occurrences'] += 1
                        counts[category + ('_raw_empty' if not item['structure'].strip() else '_mapped_empty')] += 1
                        if position == 0:
                            blank_ideal = True
                        else:
                            blank_ranks.append(position)
                        examples.setdefault(category + ':' + str(position), {
                            'case_id': ident, 'source': entry['source'],
                            'rank': position or None, 'raw': item['structure'],
                            'mapped': mapped, 'frequency': item.get('frequency')})
                    for note in notices:
                        token = note['token']
                        if note['status'] == 'needs_review':
                            unresolved[token] += 1
                            pending.add(token)
                            examples.setdefault(token, {'case_id': ident, 'source': entry['source'], 'structure': item['structure']})
                        else:
                            review[token] += 1
                counts['blank_ideal_cases'] += blank_ideal
                counts['blank_retrieved_cases'] += bool(blank_ranks)
                counts['blank_top1_cases'] += 1 in blank_ranks
                counts['blank_top3_cases'] += any(r <= 3 for r in blank_ranks)
                counts['all_retrieved_blank_cases'] += len(blank_ranks) == k
                counts['eligible'] += 1
                counts['requests_per_model'] += 6 + k
                counts['skippable_raw_empty_candidates'] += sum(r > 3 and not pool[r-1]['structure'].strip() for r in blank_ranks)
                counts['requests_per_model_after_skip'] += 6 + k - sum(r > 3 and not pool[r-1]['structure'].strip() for r in blank_ranks)
                counts['encoding_' + encoding] += 1
                counts['unresolved_mapping_cases'] += bool(pending)
                counts['zero_prefix'] += cursor == 0
                counts['blank_reference'] += not text.strip()
                counts['reference_multiline'] += text_kind(text) == 'multiline_fragment'
                # Heuristics only: adjacent ASCII identifier bytes may occur in strings/comments.
                flags['possible_start_inside_word'] += bool(cursor and source[cursor-1] in IDENT_BYTE and source[cursor] in IDENT_BYTE)
                flags['possible_end_inside_word'] += bool(end < len(source) and source[end-1] in IDENT_BYTE and source[end] in IDENT_BYTE)
                for cutoff in (1, 3, 20):
                    ranks[str(cutoff)] += rank is not None and rank <= cutoff
                file_count += 1
        if file_count != entry['counts']['llm_positions']:
            raise ValueError(f'Case count mismatch: {path}')
        if i % 50 == 0 or i == len(summary['files']):
            print(f'{language}: {i}/{len(summary["files"])} files', flush=True)
    if counts['eligible'] != profile['eligible_cases']:
        raise ValueError(f'Population mismatch: {language}')
    for k in (1, 3, 20):
        if ranks[str(k)] != profile['retrieval_hit_rate'][str(k)]['hits']:
            raise ValueError(f'Profile retrieval mismatch: {language} Top-{k}')
    return {'counts': dict(counts), 'retrieval_hits': dict(ranks),
            'unresolved_tokens': dict(unresolved), 'automatic_review_tokens': dict(review),
            'examples': examples, 'lexical_extent_flags_not_certification': dict(flags)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--profile', type=Path, required=True)
    p.add_argument('--results-root', type=Path, default=Path('results'))
    p.add_argument('--language', default='all')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args(argv)
    if args.out.exists():
        p.error('Output already exists')
    profile = json.loads(args.profile.read_text(encoding='utf-8'))
    languages = profile['languages']
    if args.language != 'all' and args.language not in languages:
        p.error('Unknown language')
    result = {}
    for lang, meta in languages.items():
        if args.language not in ('all', lang):
            continue
        result[lang] = audit_language(args.results_root / meta['batch'], lang, meta)
        print(lang, json.dumps(result[lang]['counts']), flush=True)
        print('Unresolved:', result[lang]['unresolved_tokens'], flush=True)
        print('Lexical extent flags:', result[lang]['lexical_extent_flags_not_certification'], flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x', encoding='utf-8') as fp:
        json.dump({'schema':'top20-audit-v2', 'profile_sha256':hash_bytes(args.profile.read_bytes()),
                   'reference_extent':'unverified; lexical flags are diagnostics only', 'languages':result}, fp, indent=2)
        fp.write('\n')
    print('Saved:', args.out)
    if any(any(r['counts'].get(key, 0) for key in ('unresolved_mapping_cases', 'blank_ideal_cases', 'blank_top3_cases', 'blank_retrieved_mapped_empty', 'all_retrieved_blank_cases')) for r in result.values()):
        print('GUIDANCE REVIEW REQUIRED before paid experiment (blank or unresolved guidance)')
        return 2
    print('TOP20 RANK, SLICE AND MAPPING CHECK PASSED; grammar extent remains unverified')
    print('Raw empty candidates at ranks 4–20 are intentionally skipped; original ranks retained.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
