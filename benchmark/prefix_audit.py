"""Offline source-prefix length distribution before freezing a shared token budget."""
import argparse
import csv
from pathlib import Path
from .cases import read_jsonl


def audit(batch_dir, language, export=None):
    import tiktoken
    tokenizer=tiktoken.get_encoding('o200k_base')
    batch=Path(batch_dir)
    paths=sorted(batch.glob('files/*/prepared.jsonl'))
    if not paths:
        raise FileNotFoundError('No prepared.jsonl found under ' + str(batch))
    counts=[]
    details=[]
    for path in paths:
        for case in read_jsonl(path):
            if case.get('language') != language or case.get('status') != 'prepared':
                continue
            n=len(tokenizer.encode(case['prefix']))
            counts.append(n)
            details.append({'language':language,'case_id':case['case_id'],
                            'source_relative':case['source_relative'], 'prefix_tokens':n,
                            'clipped_1024':int(n>1024),'clipped_2048':int(n>2048),
                            'clipped_4096':int(n>4096)})
    if not counts:
        raise ValueError('No prepared cases for language')
    def percentile(p):
        return sorted(counts)[int((len(counts)-1)*p)]
    print(f'{language}: {len(counts)} prepared cursors; median={percentile(.5)} '
          f'p90={percentile(.9)} p95={percentile(.95)}; '
          f'clipped@2048={sum(n>2048 for n in counts)}/{len(counts)}')
    if export:
        out=Path(export)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('x', encoding='utf-8', newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(details[0]),lineterminator='\n')
            writer.writeheader(); writer.writerows(details)
        print('Saved:',out)
    return details


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--language', required=True)
    p.add_argument('--batch-dir', type=Path, required=True)
    p.add_argument('--export', type=Path)
    a=p.parse_args(argv)
    audit(a.batch_dir,a.language,a.export)
    return 0

if __name__=='__main__':
    raise SystemExit(main())
