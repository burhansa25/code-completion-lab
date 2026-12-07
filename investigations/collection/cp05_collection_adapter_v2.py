#!/usr/bin/env python3
"""CP-05A: name-based HJ-compatible adapters; offline smoke, no corpus writes/API.
Numeric symbol IDs and complete raw names are diagnostic metadata only.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import zipfile

LANGS = ('c','cpp','haskell','java','javascript','php','python','ruby','smallbasic')

def sha(b): return hashlib.sha256(b).hexdigest()

def source_encoding(src, lang):
    try: src.decode('utf-8'); return 'utf-8'
    except UnicodeDecodeError:
        if lang != 'cpp': raise
        src.decode('cp1252'); return 'cp1252'

def record_blocks(data, split):
    # Header names can contain literal newlines, including blank lines.
    # The @ids marker ends the header; only AFTER it can a blank line
    # delimit the record. Strictly require the native record terminator.
    lines = data.decode('utf-8').split('\n')
    if not lines or lines[-1] != '': raise ValueError('Missing final newline')
    lines.pop()
    i = 0
    payload_pattern = r'  @span (\d+) (\d+)' if split == 'TEST' else r'  @(\d+)'
    while i < len(lines):
        start = i
        if not re.fullmatch(r'(\d+)(?: (.*))?', lines[i]):
            raise ValueError(f'Bad header: {lines[i]!r}')
        i += 1
        while i < len(lines) and not re.fullmatch(r'  @ids(?: \d+)+', lines[i]):
            if re.fullmatch(r'\d+(?: .*)?', lines[i]) or lines[i].startswith(('  @ids', '  @span ')) or re.fullmatch(r'  @\d+', lines[i]):
                raise ValueError(f'Missing identity before line {i+1}: {lines[i]!r}')
            i += 1
        if i == len(lines): raise ValueError('Missing identity marker')
        i += 1
        while i < len(lines) and re.fullmatch(payload_pattern, lines[i]): i += 1
        if i == len(lines) or lines[i] != '': raise ValueError(f'Missing record terminator at line {i+1}')
        yield lines[start:i]
        i += 1

def records(data, src, lang, split):
    encoding = source_encoding(src, lang) if split == 'TEST' else None
    for lines in record_blocks(data, split):
        block = '\n'.join(lines)
        header = re.fullmatch(r'(\d+)(?: (.*))?', lines[0])
        if not header: raise ValueError(f'Bad header: {lines[0]!r}')
        id_positions = [i for i,l in enumerate(lines) if re.fullmatch(r'  @ids(?: \d+)+',l)]
        if len(id_positions)!=1: raise ValueError(f'Invalid identity record: {block[:180]!r}')
        k=id_positions[0]
        if k<1: raise ValueError('Missing header')
        # HJ aggregation uses only first physical header line, strips whitespace.
        # HJ TEST converter also uses first line, but does not strip trailing whitespace.
        # For ordinary records these keys are equal; preserve actual legacy rules.
        legacy_header=lines[0].split(maxsplit=1)
        pattern=legacy_header[1] if len(legacy_header)>1 else ''
        raw_name='\n'.join([header.group(2) or '',*lines[1:k]])
        ids=[int(x) for x in lines[k].split()[1:]]
        offsets=[]; spans=[]
        for l in lines[k+1:]:
            m=re.fullmatch(r'  @span (\d+) (\d+)' if split=='TEST' else r'  @(\d+)',l)
            if not m: raise ValueError(f'Unexpected record line: {l!r}')
            a=int(m[1]); offsets.append(a)
            if a>len(src):raise ValueError(f'Out-of-bounds offset {a}')
            if split=='TEST':
                n=int(m[2]); b=a+n
                if n<=0 or b>len(src) or (spans and a<spans[-1]['end_byte']):raise ValueError(f'Invalid span: {a}:{b}')
                src[a:b].decode(encoding)
                spans.append({'start_byte':a,'end_byte':b})
        if len(offsets)>len(ids): raise ValueError('More offsets than symbols')
        row={'state_id':int(header[1]),'candidate':pattern,'raw_symbol_names':raw_name,'symbol_ids':ids,'offsets':offsets,'spans':spans,'header_continuation_lines':k-1}
        if split=='TEST' and spans:
            a,b=spans[0]['start_byte'],spans[-1]['end_byte']
            row.update(start_byte=a,end_byte=b,candidate_text=src[a:b].decode(encoding),source_encoding=encoding)
            assert row['candidate_text'].encode(encoding)==src[a:b]
        yield row

def aggregate(conn, rows):
    conn.executemany('INSERT INTO stats(state,pattern,count) VALUES (?,?,1) ON CONFLICT(state,pattern) DO UPDATE SET count=count+1', ((r['state_id'],r['candidate'].strip()) for r in rows))

def database(conn):
    result=defaultdict(list)
    # Same ordering query as HJ. Equal-count ties follow SQLite order.
    for state,pattern,count in conn.execute('SELECT state,pattern,count FROM stats ORDER BY state ASC,count DESC'):
        result[str(state)].append({'key':pattern,'value':count})
    return dict(result)

def write_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=2)

def smoke(read,out):
    manifest=json.loads(read('summary.json')); out.mkdir(parents=True,exist_ok=False)
    files=[]; langs={}
    for lang in LANGS:
        conn=sqlite3.connect(':memory:'); conn.execute('CREATE TABLE stats (state INTEGER,pattern TEXT,count INTEGER,PRIMARY KEY(state,pattern))')
        legacy=Counter(); totals=Counter(); identity_variants=defaultdict(set)
        for r in manifest['files']:
            if r['language']!=lang or r['status']!='pass':continue
            split=r['split']; ident=sha(r['source'].encode())[:12]; base=f'{lang}/{split}/{ident}/'; src=read(base+'source.bin'); data=read(base+'v4/Test.data')
            assert sha(src)==r['source_sha256'] and sha(data)==r['v4_sha256']
            rows=list(records(data,src,lang,split)); assert len(rows)==r['identity_records']==r['v4_records']
            stats={'language':lang,'split':split,'source':r['source'],'records':len(rows),'multiline_symbol_headers':sum(bool(x['header_continuation_lines']) for x in rows),'zero_span_records':sum(not x['spans'] for x in rows) if split=='TEST' else None}
            if split=='LEARN':
                aggregate(conn,rows)
                # Independent original line-based LEARN aggregation, ignoring metadata lines.
                for l in data.decode('utf-8').split('\n'):
                    if l and l[0].isdigit():
                        p=l.split(maxsplit=1); legacy[(int(p[0]),p[1].strip() if len(p)>1 else '')]+=1
                for x in rows:identity_variants[(x['state_id'],x['candidate'].strip())].add(tuple(x['symbol_ids']))
                totals['learn_records']+=len(rows)
            else:
                report=defaultdict(list)
                for x in rows:
                    if x['spans']:
                        report[str(x['start_byte'])].append({k:v for k,v in x.items() if k not in ('offsets','header_continuation_lines')})
                stats['reference_records']=sum(map(len,report.values())); stats['cursor_positions']=len(report)
                assert stats['reference_records']+stats['zero_span_records']==len(rows)
                write_json(out/lang/'reports'/(ident+'.json'),report)
                totals['test_records']+=len(rows); totals['reference_records']+=stats['reference_records'];totals['zero_span_records']+=stats['zero_span_records']
            totals['multiline_symbol_headers']+=stats['multiline_symbol_headers']; files.append(stats)
        db=database(conn); observed=Counter({(int(s),x['key']):x['value'] for s,items in db.items() for x in items}); assert observed==legacy,(lang,'aggregation parity')
        assert sum(observed.values())==totals['learn_records'];write_json(out/lang/'candidates.json',db)
        langs[lang]={**totals,'states':len(db),'state_candidate_pairs':len(observed),'ambiguous_identity_pairs':sum(len(v)>1 for v in identity_variants.values()),'legacy_name_aggregation_parity':True};conn.close()
        print(lang,dict(langs[lang]),flush=True)
    report={'status':'completed','scope':'smoke only; not production database','files':files,'languages':langs,'successful_fixtures':len(files)}
    write_json(out/'summary.json',report);print('Saved:',out/'summary.json',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--smoke-root',type=Path,default=Path('results/investigations/CP-04F-multilingual-smoke'));p.add_argument('--smoke-zip',type=Path);p.add_argument('--out',type=Path,default=Path('results/investigations/CP-05A-adapter-smoke'));a=p.parse_args()
    if a.smoke_zip:
        with zipfile.ZipFile(a.smoke_zip) as z:smoke(z.read,a.out)
    else:smoke(lambda name:(a.smoke_root/name).read_bytes(),a.out)
if __name__=='__main__':main()
