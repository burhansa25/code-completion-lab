#!/usr/bin/env python3
"""Read-only validation of final documentation and local/private research assets."""
import hashlib, json
from pathlib import Path
from collections import Counter
root = Path(__file__).resolve().parent
manifest = json.loads((root / 'research/reports/DOC-10-release-manifest.json').read_text(encoding='utf-8'))
for name, expected in manifest['files'].items():
    raw = (root / name).read_bytes()
    if len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
        raise SystemExit('Integrity failure: ' + name)
print('Verified release files:', len(manifest['files']))
counts = Counter(); status = Counter(); mapping = Counter(); seen = set()
with (root / 'research/cohort/enriched/cases.jsonl').open(encoding='utf-8') as f:
    for line in f:
        r = json.loads(line); i = r['identity']; key = (i['language'], i['case_id'])
        assert key not in seen; seen.add(key); counts[i['language']] += 1
        status[r['corrected_reference_status']] += 1
        for ref in r['corrected_references']:
            assert ref['readable_structure'] and ref['mapping_status'] in ('unchanged','mapped')
            mapping[ref['mapping_status']] += 1
assert len(counts) == 9 and set(counts.values()) == {100}
assert status == {'unchanged_text':811,'changed_text':80,'missing_at_frozen_cursor':9}
assert mapping == {'unchanged':871,'mapped':20}
print('Cohort:', dict(counts)); print('Reference mapping:', dict(mapping))
print('PASS: Final release artifacts verified. No API calls.')
