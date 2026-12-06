"""Offline inspection of HJ candidate grammar tokens across nine languages."""
from collections import Counter
import csv
import json
from pathlib import Path
import re

from .languages import LANGUAGES
from .mapping import INTERNAL, convert_token, load_mapping, file_hash


def audit_languages(resources_dir, languages, export=None, review_dir=None):
    resources = Path(resources_dir).expanduser()
    summary = []
    for language in languages:
        root = resources / language
        db_file = root / 'candidates.json'
        if not db_file.is_file():
            raise FileNotFoundError('HJ candidate DB missing: ' + str(db_file))
        db = json.loads(db_file.read_text(encoding='utf-8'))
        auto_file = root / 'token_mapping.json'
        automatic = load_mapping(auto_file)
        tokens = Counter()
        for candidates in db.values():
            for item in candidates:
                tokens.update(INTERNAL.findall(item['key']))
        review = {}
        for token, n in sorted(tokens.items()):
            mapped, status = convert_token(token, automatic, {})
            summary.append({'language': language, 'raw_token': token, 'suggestion': mapped,
                            'status': status or 'literal_or_reviewed', 'frequency': n,
                            'database_sha256': file_hash(db_file),
                            'token_mapping_sha256': file_hash(auto_file) if auto_file.is_file() else ''})
            if status:
                review[token] = {'label': mapped if status == 'automatic_review' else '',
                                 'status': 'needs_review', 'reason': status}
        if review_dir is not None:
            dst = Path(review_dir)/f'{language}.json'
            dst.parent.mkdir(parents=True, exist_ok=True)
            with dst.open('x', encoding='utf-8') as f:
                json.dump(review, f, indent=2, ensure_ascii=False)
                f.write('\n')
        print(f'{language}: {len(tokens)} internal token names; {len(review)} review entries')
    if export:
        dest = Path(export)
        dest.parent.mkdir(parents=True, exist_ok=True)
        fields = ['language','raw_token','suggestion','status','frequency','database_sha256','token_mapping_sha256']
        with dest.open('x', encoding='utf-8', newline='') as f:
            writer=csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
            writer.writeheader(); writer.writerows(summary)
        print('Saved:', dest)
    return summary
