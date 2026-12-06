#!/usr/bin/env python3
"""CP-05B isolated, resumable V4 collection. Python stdlib + CP-05A adapter."""
import argparse, collections, fcntl, gzip, hashlib, json, os, shutil, sqlite3, subprocess, tempfile, time
from pathlib import Path
from cp05_collection_adapter_v2 import records, aggregate, database, LANGS

GIB=1024**3
EXPECTED='44658065c15c72ec685197790e17fdf55d65c9003ba239720094fb53eaf69ed7'
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(p): return sha(p.read_bytes())
def atomic(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    q=p.with_name(p.name+'.tmp')
    with q.open('wb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    os.replace(q,p)
def js(p,x): atomic(p,json.dumps(x,ensure_ascii=False,separators=(',',':')).encode())
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def guard():
    for p in (Path('/mnt/d'), Path.home()):
        if shutil.disk_usage(p).free < 8*GIB: raise RuntimeError(f'Free space below 8 GiB on {p}; paused safely')
def source_list(root,cfg,common,split):
    ignore=set(common.get('ignore_dirs',[]))|set(cfg.get('extra_ignore_dirs',[])); excluded=set(cfg.get('exclude_projects',[])) if split=='LEARN' else set()
    assert root.is_dir(),root
    out=[]
    for current,dirs,files in os.walk(root):
        dirs[:]=sorted(d for d in dirs if d not in ignore and not(Path(current)==root and d in excluded))
        out.extend(Path(current,f).relative_to(root).as_posix() for f in files if Path(f).suffix.lower() in cfg['extensions'])
    return sorted(out)
def select(items,n):
    if not n or len(items)<=n:return items
    return [items[i*(len(items)-1)//max(1,n-1)] for i in range(n)]
class NativeCrash(RuntimeError):
    def __init__(self, code, stderr):
        self.code, self.stderr = code, stderr
        super().__init__(f"native exit {code}: {stderr}")

def collect(exe,lang,grammar,source,split,timeout):
    with tempfile.TemporaryDirectory(prefix='cp05b-') as tmp:
        p=subprocess.run([str(exe),lang,str(grammar),str(source),'3' if split=='LEARN' else '1'],cwd=tmp,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=timeout)
        err=p.stderr.decode('utf-8',errors='replace')[-4000:]
        if p.returncode: raise NativeCrash(p.returncode, err)
        if '[skip]' in err.lower(): return 'native_skip',b'',err
        q=Path(tmp)/'Test.data'
        if not q.is_file() or not q.stat().st_size:return 'empty_output',b'',err
        return 'ok',q.read_bytes(),err

def run_language(a,pl,exe,cfg,lang,out):
    c=cfg[lang]; g=pl/f'tree-sitter-{lang}'/c.get('grammar_subdir',''); libs=sorted(g.glob('*.so')); assert len(libs)==1,libs
    grammar=libs[0]; folder=out/lang; folder.mkdir(parents=True,exist_ok=True)
    roots={s:pl/'codecompletion_benchmarks'/lang/s for s in ('LEARN','TEST')}
    all_sources={s:source_list(r,c,cfg.get('_common',{}),s) for s,r in roots.items()}
    chosen={s:select(v,a.pilot) for s,v in all_sources.items()}
    plan={'schema':1,'language':lang,'pilot_per_split':a.pilot,'exe_sha256':digest(exe),'grammar_sha256':digest(grammar),'config':c,'common':cfg.get('_common',{}),'adapter_sha256':digest(Path(__file__).with_name('cp05_collection_adapter_v2.py')),'runner_sha256':digest(Path(__file__)),'counts':{s:len(v) for s,v in all_sources.items()},'sources':chosen}
    pp=folder/'plan.json'
    if pp.exists():
        previous=read(pp)
        if previous!=plan:
            legacy=dict(plan,runner_sha256='a64e4bf0d12007768f8a271fcd4301905324b88951286f0b2c209fc770ab2d84',adapter_sha256='e95cc413c96d41f47889bbe4bcba39a441c4313f5271d6ab5dc17eabdcb2679e')
            v3_plan=dict(plan,runner_sha256='bba7ce9be0edd8eb22e96b7be8b87928d18ed4211104bcbb52504bc3c5ee3e99')
            if previous==v3_plan:
                backup=folder/'plan.pre-collision-audit.json'
                if backup.exists() and read(backup)!=previous: raise RuntimeError(f'Unexpected migration backup: {backup}')
                if not backup.exists():js(backup,previous)
                js(pp,plan)
                print(lang,'COLLISION_POLICY_MIGRATION_OK',flush=True)
            elif previous!=legacy: raise RuntimeError(f'Plan changed: {pp}; use separate output root')
            else:
                # Validate all existing successful checkpoints against new reader,
                # including exact old row semantics, before migrating the plan.
                from cp05_collection_adapter import records as old_records
                if digest(Path(__file__).with_name('cp05_collection_adapter.py')) != legacy['adapter_sha256']:
                    raise RuntimeError('Original adapter checksum changed')
                for split,items in chosen.items():
                    for rel in items:
                        base=folder/split/sha(rel.encode())[:24]; mp=base/'meta.json'
                        if not mp.exists(): continue
                        m=read(mp); src=(roots[split]/rel).read_bytes()
                        if m['source']!=rel or sha(src)!=m['source_sha256']: raise RuntimeError(f'Source changed: {rel}')
                        if m['status']!='ok': continue
                        payload=base/'collection.data.gz'
                        if digest(payload)!=m['gzip_sha256']: raise RuntimeError(f'Corrupt checkpoint: {base}')
                        data=gzip.decompress(payload.read_bytes())
                        if sha(data)!=m['data_sha256']: raise RuntimeError(f'Corrupt raw checkpoint: {base}')
                        old=list(old_records(data,src,lang,split)); new=list(records(data,src,lang,split))
                        if old!=new or len(new)!=m['records']: raise RuntimeError(f'Adapter migration mismatch: {base}')
                        if split=='TEST' and digest(base/'report.json')!=m['report_sha256']: raise RuntimeError(f'Corrupt report: {base}')
                backup=folder/'plan.pre-boundary-fix.json'
                if backup.exists() and read(backup)!=previous: raise RuntimeError(f'Unexpected migration backup: {backup}')
                if not backup.exists():js(backup,previous)
                print(lang,'ADAPTER_MIGRATION_OK',flush=True)
                js(pp,plan)
    else:js(pp,plan)
    totals=collections.Counter(); start=time.monotonic()
    for split,items in chosen.items():
        for i,rel in enumerate(items,1):
            src=roots[split]/rel; raw=src.read_bytes(); sh=sha(raw); key=sha(rel.encode())[:24]; base=folder/split/key; meta=base/'meta.json'; payload=base/'collection.data.gz'
            if meta.exists():
                m=read(meta)
                if m['source_sha256']!=sh or m['source']!=rel:raise RuntimeError(f'Source changed: {src}')
                if m['status']=='matched_native_failure' and (not (base/'native-failure.json').exists() or read(base/'native-failure.json')!=m.get('native_failure')):raise RuntimeError(f'Corrupt failure checkpoint: {base}')
                if m['status']=='ok' and (not payload.exists() or digest(payload)!=m['gzip_sha256']):raise RuntimeError(f'Corrupt checkpoint: {base}')
            else:
                guard()
                evidence=None
                try:
                    status,data,err=collect(exe,lang,grammar,src,split,a.timeout)
                except NativeCrash as v4:
                    v0=pl/'native-collector-builds/v0/TreeSitterCutFile.exe'
                    assert digest(v0)=='c2428b5e98dce8f839b1924de3629df0f1e671606208823e8413094c9c87ce9b','Unexpected V0 executable'
                    guard()
                    evidence={'v4':{'returncode':v4.code,'stderr':v4.stderr},'v0_sha256':digest(v0),'v4_sha256':digest(exe),'grammar_sha256':digest(grammar),'source_sha256':sh}
                    try:
                        old_status,old_data,old_err=collect(v0,lang,grammar,src,split,a.timeout)
                        evidence['v0']={'status':old_status,'stderr':old_err}
                    except NativeCrash as original:
                        evidence['v0']={'returncode':original.code,'stderr':original.stderr}
                    js(base/'native-failure.json',evidence)
                    if evidence['v0'].get('returncode')!=v4.code or evidence['v0'].get('stderr')!=v4.stderr or not v4.stderr.strip():
                        raise RuntimeError(f'Unmatched V4 native failure: {src}; see {base}/native-failure.json') from v4
                    status,data,err='matched_native_failure',b'',v4.stderr
                    print(lang,split,'MATCHED_NATIVE_FAILURE',rel,flush=True)
                m={'source':rel,'source_sha256':sh,'status':status,'stderr':err,'source_bytes':len(raw)}
                if evidence is not None:m['native_failure']=evidence
                if status=='ok':
                    try:
                        rows=list(records(data,raw,lang,split)); assert rows
                    except Exception as exc:
                        atomic(base/'adapter-failure.data.gz',gzip.compress(data,compresslevel=6,mtime=0))
                        js(base/'adapter-failure.json',{'source':rel,'split':split,'source_sha256':sh,'data_sha256':sha(data),'error':repr(exc)})
                        raise RuntimeError(f'Adapter failure: {src}; evidence in {base}') from exc
                    m.update(records=len(rows),data_sha256=sha(data),raw_bytes=len(data))
                    zipped=gzip.compress(data,compresslevel=6,mtime=0); atomic(payload,zipped); m.update(gzip_sha256=sha(zipped),gzip_bytes=len(zipped))
                    if split=='TEST':
                        report=collections.defaultdict(list)
                        for r in rows:
                            if r['spans']:report[str(r['start_byte'])].append({k:v for k,v in r.items() if k not in ('offsets','header_continuation_lines')})
                        rp=base/'report.json'; js(rp,report); m.update(report_sha256=digest(rp),reference_records=sum(map(len,report.values())),zero_span_records=sum(not r['spans'] for r in rows))
                js(meta,m)
            if split=='TEST' and m['status']=='ok' and digest(base/'report.json')!=m['report_sha256']:raise RuntimeError(f'Corrupt report: {base}')
            totals[f'{split}_{m["status"]}']+=1
            for k in ('records','raw_bytes','gzip_bytes','reference_records','zero_span_records'):totals[f'{split}_{k}']+=m.get(k,0)
            if i%100==0 or i==len(items):print(lang,split,f'{i}/{len(items)}',dict(totals),flush=True)
    guard()
    # Rebuild counts from committed raw evidence, not from an accumulating database.
    # Preserve every successful source in the corrected full-corpus variant.
    # Historical collision winners are not inferred from current traversal order.
    flatten=lambda x:x.replace('/','_').replace('..','')+'.data'
    collisions={}
    for split,items in chosen.items():
        groups=collections.defaultdict(list)
        for rel in items:groups[flatten(rel)].append(rel)
        collisions[split]=[]
        for name,members in sorted(groups.items()):
            if len(members)<2:continue
            original=pl/'benchmarks_collection'/lang/(split+'_data')/name
            entry={'flattened_name':name,'historical_file_exists':original.is_file(),
                   'historical_file_sha256':digest(original) if original.is_file() else None,
                   'members':[]}
            for rel in sorted(members):
                m=read(folder/split/sha(rel.encode())[:24]/'meta.json')
                entry['members'].append({k:m.get(k) for k in ('source','source_sha256','status','records','data_sha256')})
            collisions[split].append(entry)
    js(folder/'filename-collision-audit.json',{'policy':'retain_all_successful_distinct_source_paths','historical_winner':'not_inferred','groups':collisions})
    print(lang,'FILENAME_COLLISION_GROUPS', {s:len(g) for s,g in collisions.items()},flush=True)
    conn=sqlite3.connect(':memory:'); conn.execute('CREATE TABLE stats(state INTEGER,pattern TEXT,count INTEGER,PRIMARY KEY(state,pattern))')
    for rel in sorted(chosen['LEARN'],key=lambda rel:(flatten(rel),rel)):
        base=folder/'LEARN'/sha(rel.encode())[:24]; m=read(base/'meta.json')
        if m['status']!='ok':continue
        data=gzip.decompress((base/'collection.data.gz').read_bytes()); assert sha(data)==m['data_sha256']
        src=(roots['LEARN']/rel).read_bytes(); assert sha(src)==m['source_sha256']
        aggregate(conn,records(data,src,lang,'LEARN'))
    db=database(conn); conn.close(); assert sum(x['value'] for v in db.values() for x in v)==totals['LEARN_records']
    if not db:raise RuntimeError(f'Empty database: {lang}')
    js(folder/'candidates.json',db)
    summary={'status':'complete','scope':'pilot' if a.pilot else 'full','language':lang,'totals':dict(totals),'counts':plan['counts'],'states':len(db),'candidate_pairs':sum(map(len,db.values())),'database_sha256':digest(folder/'candidates.json'),'filename_collision_groups':{s:len(g) for s,g in collisions.items()},'collision_policy':'retain_all_successful_distinct_source_paths','elapsed_seconds_this_invocation':round(time.monotonic()-start,2)}
    js(folder/'summary.json',summary);print(json.dumps(summary,indent=2),flush=True)
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--language',choices=(*LANGS,'all'),required=True);p.add_argument('--pilot',type=int,default=0,help='files per split; 0 = full');p.add_argument('--plan',action='store_true');p.add_argument('--timeout',type=int,default=300);a=p.parse_args()
    if a.pilot<0 or a.timeout<=0:p.error('invalid limit')
    pl=Path.home()/'PL'; exe=pl/'native-collector-builds/v4/TreeSitterCutFile.exe'; assert digest(exe)==EXPECTED,'Unexpected executable'
    cfg=read(pl/'tree-sitter/lang_config.json'); langs=LANGS if a.language=='all' else (a.language,)
    if a.plan:
        for lang in langs:
            print(lang,{s:len(source_list(pl/'codecompletion_benchmarks'/lang/s,cfg[lang],cfg.get('_common',{}),s)) for s in ('LEARN','TEST')})
        print('D free GiB:',round(shutil.disk_usage('/mnt/d').free/GIB,2));return
    guard(); out=pl/'benchmarks_collection_corrected'/ (f'pilot-{a.pilot}' if a.pilot else 'full');out.mkdir(parents=True,exist_ok=True)
    with (out/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for lang in langs:run_language(a,pl,exe,cfg,lang,out)
    print('Saved:',out,flush=True)
if __name__=='__main__':main()
