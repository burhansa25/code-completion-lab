#!/usr/bin/env python3
"""Offline fixed-cursor retrieval audit. Does not modify corpus, DB or LLM results."""
import collections, hashlib, json, re, subprocess, tempfile, zipfile
from pathlib import Path

PL=Path.home()/'PL'
ROOT=PL/'benchmarks_collection_corrected/full'
INPUT=Path(__file__).with_name('cp05d_frozen_inputs.json')
OUT=Path('/mnt/c/Users/arras/Downloads/CP-05D-Frozen-Cohort.zip')
V0='c2428b5e98dce8f839b1924de3629df0f1e671606208823e8413094c9c87ce9b'
V4='44658065c15c72ec685197790e17fdf55d65c9003ba239720094fb53eaf69ed7'
def sha(b): return hashlib.sha256(b).hexdigest()
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def check(p,expected):
    b=p.read_bytes()
    if sha(b)!=expected: raise RuntimeError(f'Checksum mismatch: {p}')
    return b

def query(exe,lang,grammar,src,offset):
    with tempfile.TemporaryDirectory(prefix='cp05d-') as tmp:
        p=subprocess.run([str(exe),lang,str(grammar),str(src),str(offset),'0'],cwd=tmp,capture_output=True,timeout=120)
    m=re.findall(rb'@@PREDICT:[ \t]*([0-9 \t]*)',p.stdout)
    return {'returncode':p.returncode,'stderr':p.stderr.decode(errors='replace')[-2000:], 'states':list(dict.fromkeys(map(int,m[-1].split()))) if m else []}

def rank(db,states):
    c=collections.Counter()
    for s in states:
        for item in db.get(str(s),[]): c[item['key']]+=item['value']
    return [{'structure':k,'frequency':v} for k,v in c.most_common()]

def ref_rank(ranked,target):
    # Match historical raw structural coverage rule (ignore ASCII spaces).
    return next((i for i,x in enumerate(ranked,1) if x['structure'].replace(' ','')==target.replace(' ','')),None)

def main():
    if OUT.exists(): raise FileExistsError(OUT)
    inp=load(INPUT); cases=inp['cases']; assert len(cases)==900 and len({c['case_id'] for c in cases})==900
    exes={v:PL/'native-collector-builds'/v/'TreeSitterCutFile.exe' for v in ('v0','v4')}
    check(exes['v0'],V0);check(exes['v4'],V4)
    env={}; results=[]
    for lang,hashes in inp['databases'].items():
        folder=ROOT/lang; plan=load(folder/'plan.json'); assert plan['exe_sha256']==V4
        dbs={k:json.loads(check(p,hashes[k])) for k,p in [('original',PL/'code-completion-extension/resources'/lang/'candidates.json'),('corrected',folder/'candidates.json')]}
        libs=list((PL/f'tree-sitter-{lang}'/plan['config'].get('grammar_subdir','')).glob('*.so')); assert len(libs)==1; grammar=libs[0];check(grammar,plan['grammar_sha256']); env[lang]=(dbs,grammar)
    for i,c in enumerate(cases,1):
        lang=c['language']; rel=c['source_relative']; offset=int(c['cursor_byte']); folder=ROOT/lang
        src=PL/'codecompletion_benchmarks'/lang/'TEST'/rel; raw=check(src,c['source_sha256']); assert 0<=offset<=len(raw)
        base=folder/'TEST'/sha(rel.encode())[:24]; meta=load(base/'meta.json'); assert meta['source']==rel and meta['source_sha256']==c['source_sha256'] and meta['status']=='ok'
        report=json.loads(check(base/'report.json',meta['report_sha256'])); dbs,grammar=env[lang]
        row=dict(c); row['cursor_byte']=offset
        row['corrected_references_at_cursor']=report.get(str(offset),[])
        # Nearby offsets are diagnostic only; never silently relocate a frozen case.
        near=sorted((int(k) for k in report if int(k)!=offset),key=lambda k:(abs(k-offset),k))[:4]
        row['nearby_reference_offsets']=near
        try:
            row['retrieval']={v:query(exe,lang,grammar,src,offset) for v,exe in exes.items()}
            q=row['retrieval']; valid=all(q[v]['returncode']==0 and q[v]['states'] for v in q)
            row['status']='pass' if valid and q['v0']['states']==q['v4']['states'] else 'state_mismatch_or_empty_or_error'
            for k,v in [('original','v0'),('corrected','v4')]:
                ranked=rank(dbs[k],q[v]['states']) if q[v]['returncode']==0 else []
                row[k]={'candidate_count':len(ranked),'top20':ranked[:20],'historical_raw_reference_rank':ref_rank(ranked,c['raw_structure'])}
                if k=='corrected':
                    row[k]['reference_ranks_at_cursor']=[ref_rank(ranked,r['candidate']) for r in row['corrected_references_at_cursor']]
        except (OSError,subprocess.TimeoutExpired) as exc:
            row['status']='query_error';row['error']=repr(exc)
        results.append(row)
        if i%100==0:print(i,'/900',lang,dict(collections.Counter(r['status'] for r in results)),flush=True)
    summary={}
    for lang in env:
        rr=[r for r in results if r['language']==lang]; passed=[r for r in rr if r['status']=='pass']
        summary[lang]={'cases':len(rr),'statuses':dict(collections.Counter(r['status'] for r in rr)),'no_corrected_reference_at_cursor':sum(not r['corrected_references_at_cursor'] for r in rr),'topk_changed':{str(k):sum([x['structure'] for x in r['original']['top20'][:k]]!=[x['structure'] for x in r['corrected']['top20'][:k]] for r in passed) for k in (1,3,10,20)}}
    with zipfile.ZipFile(OUT,'x',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('summary.json',json.dumps(summary,ensure_ascii=False,indent=2));z.writestr('cases.json',json.dumps(results,ensure_ascii=False,indent=2));z.writestr('input_sha256.txt',sha(INPUT.read_bytes()))
    print(json.dumps(summary,indent=2));print('Saved:',OUT)
if __name__=='__main__':main()
