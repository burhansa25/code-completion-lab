"""CP-04 sensitivity analysis; never changes frozen generation or CP-03 files."""
import argparse
import csv
import json
import re
import shutil
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from .investigate import PLAN, MODELS, RUN_IDS, require
from .scoring import sha_file, write_csv
from .cases import read_jsonl, mapped_structure

# Only a single complete outer Markdown wrapper; preserve body exactly.
FENCE = re.compile(r'\A[ \t\r\n]*```[A-Za-z0-9_+.#-]*[ \t]*\r?\n(?P<body>.*?)\r?\n[ \t]*```[ \t\r\n]*\Z', re.S)

def strip_wrapper(text):
    m = FENCE.fullmatch(text)
    if m and '```' not in m['body']:
        return m['body'], 'removed_outer_wrapper'
    return text, 'ambiguous_fence' if '```' in text else 'unchanged'

def evaluate(text, ref, bleu):
    rt = bleu.tokenizer(ref).split(); pt = bleu.tokenizer(text).split()
    require(bool(rt), 'Empty reference')
    kept = pt[:len(rt)]
    hits = sum((Counter(rt)&Counter(kept)).values())
    p = 100*hits/len(kept) if kept else 0.0
    r = 100*hits/len(rt)
    raw = bleu.sentence_score(text,[ref]).precisions[0]
    cap = bleu.sentence_score(' '.join(kept),[ref]).precisions[0] if kept else 0.0
    require(abs(cap-p)<1e-8, 'Normalized retokenization score mismatch')
    return dict(raw_precision=raw,capped_precision=cap,capped_recall=r,
                capped_f1=2*p*r/(p+r) if p+r else 0.0,
                exact_prefix=100*int(kept==rt),first_token=100*int(bool(pt) and pt[0]==rt[0]),
                prediction_tokens=len(pt))

def read_verified(path, expected):
    require(sha_file(path)==expected, f'Checksum mismatch: {path}')
    return json.loads(path.read_text(encoding='utf-8'))

def reference_flag(ref, structure):
    s=''.join(structure.split()); t=''.join(ref.split())
    return bool(s and not any(c.isalnum() or c=='_' for c in s) and s!=t)

def audit_case(c):
    ref=c['references'][0]; raw=ref['structure']; text=ref['text']; pos=int(c['cursor_byte'])
    ideal=next(x['structure'] for x in c['conditions'] if x['condition']=='ideal_guidance')
    r=dict(language=c['language'],case_id=c['case_id'],source_relative=c['source_relative'],cursor_byte=pos,
           reference_text=text,raw_structure=raw,ideal_structure=ideal,collection_state_id=ref.get('collection_state_id'),
           punctuation_mismatch_flag=int(reference_flag(text,ideal)),source_status='unavailable',report_status='unavailable',mapping_status='unavailable',
           source_before='',source_after='',report_entries='',parser_validation='not_performed')
    source=Path(c['source_path']); report=Path(c['reference_path'])
    if source.is_file():
        if sha_file(source)!=c['source_sha256']: r['source_status']='checksum_mismatch'
        else:
            b=source.read_bytes(); enc=c.get('provenance',{}).get('source_encoding','utf-8'); e=pos+len(text.encode(enc))
            r['source_status']='slice_match' if b[pos:e]==text.encode(enc) and b[:pos].decode(enc)==c['prefix'] else 'slice_or_prefix_mismatch'
            r['source_before']=b[max(0,pos-300):pos].decode(enc,errors='replace'); r['source_after']=b[pos:e+300].decode(enc,errors='replace')
    if report.is_file():
        if sha_file(report)!=c['reference_sha256']: r['report_status']='checksum_mismatch'
        else:
            entries=json.loads(report.read_text(encoding='utf-8')).get(str(pos),[])
            r['report_entries']=json.dumps(entries,ensure_ascii=False)
            r['report_status']='exact_upstream_pair' if any(x.get('candidate_text')==text and x.get('candidate')==raw and x.get('state_id')==ref.get('collection_state_id') for x in entries) else 'upstream_pair_missing'
    try: r['mapping_status']='reproduced' if mapped_structure(c,raw)==ideal else 'mapping_mismatch'
    except (OSError,ValueError,KeyError) as exc: r['mapping_status']='unavailable_or_error: '+str(exc)
    return r

def prefix_overlap(prompt, text):
    # Conservative indicator only, not proof of inappropriate repetition.
    marker='\nPREFIX START\n'; end='\nPREFIX END\n'
    if marker not in prompt or end not in prompt: return -1
    prefix=prompt.split(marker,1)[1].rsplit(end,1)[0].rstrip()
    pred=text.lstrip(); longest=0
    for n in range(20,min(len(prefix),len(pred),512)+1):
        if prefix[-n:]==pred[:n]: longest=n
    return longest

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cp03',type=Path,default=Path('results/investigations/CP-03'))
    p.add_argument('--root',type=Path,default=Path('results/v6-main-study'))
    p.add_argument('--out',type=Path,default=Path('results/investigations/CP-04'))
    a=p.parse_args(argv); cp=a.cp03.resolve(); root=a.root.resolve(); out=a.out.resolve()
    require(not out.exists() and all(out!=x and out not in x.parents and x not in out.parents for x in (cp,root)), 'Choose new output outside input trees')
    import sacrebleu
    from sacrebleu.metrics import BLEU
    meta=json.loads((cp/'investigation_meta.json').read_text()); audit=read_verified(cp/'integrity_audit.json',meta['outputs']['integrity_audit.json'])
    require(sacrebleu.__version__==audit['sacrebleu_version'],'Use original SacreBLEU version')
    path=cp/'output_by_task.csv'; require(sha_file(path)==meta['outputs'][path.name],'CP-03 task CSV checksum mismatch')
    bleu=BLEU(effective_order=True,tokenize='13a'); cases={}; prompts={}; refs=[]
    for run in audit['runs']:
        lang,model,rid=run['language'],run['model'],run['run_id']; require(rid==RUN_IDS[lang][MODELS.index(model)],'Wrong run')
        for folder,h in run['inputs'].items():
            f=root/lang/model/'study'/rid/'files'/folder/'cases.jsonl'; require(sha_file(f)==h['cases_sha256'],'Frozen case checksum mismatch')
            for c in read_jsonl(f):
                key=(lang,c['case_id']); ref=c['references'][0]; sig=(c['source_relative'],int(c['cursor_byte']),ref['text'],ref['structure'])
                if key not in cases: cases[key]=sig; refs.append(audit_case(c))
                else: require(cases[key]==sig,'Cross-model reference mismatch')
                for cond in c['conditions']: prompts[lang,model,c['case_id'],cond['condition']]=(cond['prompt'],cond['structure'] or '',int(cond['repetitions']))
    require(len(cases)==900,'Wrong unique case count')
    out.parent.mkdir(parents=True,exist_ok=True); temp=Path(tempfile.mkdtemp(prefix='.cp04-',dir=out.parent))
    try:
        grouped=defaultdict(list); counts=Counter(); seen=set(); reps=set(); flags=Counter()
        with path.open(encoding='utf-8',newline='') as f,(temp/'normalized_by_task.csv').open('w',encoding='utf-8',newline='') as g:
            writer=None
            for r in csv.DictReader(f):
                lang,model,cid,cond=r['language'],r['model'],r['case_id'],r['condition']; key=(lang,model,cid,cond); rep=int(r['repetition']); tid=r['task_id']
                require(tid not in seen and (*key,rep) not in reps,'Duplicate task/repetition'); seen.add(tid); reps.add((*key,rep))
                require(r['run_id']==RUN_IDS[lang][MODELS.index(model)] and cases[lang,cid]==(r['source_relative'],int(r['cursor_byte']),r['reference_text'],r['reference_structure']),'Case provenance mismatch')
                prompt,structure,n=prompts[key]; require(1<=rep<=n and structure==r['provided_structure'],'Guidance mismatch')
                raw=r['prediction_raw']; ref=r['reference_text']; clean,status=strip_wrapper(raw)
                original=evaluate(raw,ref,bleu); normalized=evaluate(clean,ref,bleu)
                for metric in ('raw_precision','capped_precision'): require(abs(original[metric]-float(r[metric]))<1e-8,'Historical score mismatch')
                counts[lang,model]+=1; flags[lang,model,cond,status]+=1
                row=dict(language=lang,model=model,case_id=cid,task_id=tid,condition=cond,repetition=rep,source_relative=r['source_relative'],reference_text=ref,provided_structure=structure,wrapper_status=status,prefix_overlap_chars=prefix_overlap(prompt,clean),prediction_raw=raw,prediction_normalized=clean,**{'original_'+k:v for k,v in original.items()},**{'normalized_'+k:v for k,v in normalized.items()})
                if writer is None: writer=csv.DictWriter(g,fieldnames=list(row)); writer.writeheader()
                writer.writerow(row); grouped[lang,model,cid].append(row)
        require(len(seen)==40422 and len(grouped)==1800 and len(reps)==sum(n for _,_,n in prompts.values()),'Incomplete cohort')
        require(all(counts[l,m]==n for l,n in PLAN.items() for m in MODELS),'Wrong run counts')
        case_rows=[]
        for (l,m,cid),items in sorted(grouped.items()):
            refrow=dict(language=l,model=m,case_id=cid,source_relative=items[0]['source_relative']); arms={'without':[r for r in items if r['condition']=='without_guidance'],'ideal':[r for r in items if r['condition']=='ideal_guidance'],'top1':[r for r in items if r['condition']=='guided_rank_1']}; require([len(x) for x in arms.values()]==[3,3,1],'Wrong repetitions')
            for mode in ('original','normalized'):
                for metric in ('raw_precision','capped_precision','capped_recall','capped_f1','exact_prefix','first_token','prediction_tokens'):
                    field=mode+'_'+metric
                    for arm,rs in arms.items(): refrow[arm+'_'+field]=mean(r[field] for r in rs)
                    if metric in ('raw_precision','capped_precision'):
                        for k in (3,20):
                            winner=max((r for r in items if r['condition'].startswith('guided_rank_') and int(r['condition'].split('_')[-1])<=k),key=lambda r:(r[field],-int(r['condition'].split('_')[-1])))
                            refrow[f'top{k}_oracle_{field}']=winner[field]; refrow[f'top{k}_oracle_{field}_rank']=int(winner['condition'].split('_')[-1])
            case_rows.append(refrow)
        summaries=[]
        for l in PLAN:
            for m in MODELS:
                rs=[r for r in case_rows if (r['language'],r['model'])==(l,m)]; require(len(rs)==100,'Wrong cases')
                s=dict(language=l,model=m,n_cases=len(rs)); s.update({k:mean(r[k] for r in rs) for k in rs[0] if k not in ('language','model','case_id','source_relative') and not k.endswith('_rank')}); summaries.append(s)
                print(f'{l:12} {m:5} cap original delta {s["ideal_original_capped_precision"]-s["without_original_capped_precision"]:+.2f}; normalized {s["ideal_normalized_capped_precision"]-s["without_normalized_capped_precision"]:+.2f}',flush=True)
        for name,rows in [('normalized_by_case.csv',case_rows),('normalized_summary.csv',summaries),('reference_audit.csv',refs),('wrapper_summary.csv',[dict(language=l,model=m,condition=c,status=s,n_outputs=n) for (l,m,c,s),n in sorted(flags.items())])]: write_csv(temp/name,rows)
        (temp/'meta.json').write_text(json.dumps(dict(schema='cp04-v71',sacrebleu_version=sacrebleu.__version__,n_tasks=len(seen),n_cases=len(cases),cp03_csv_sha256=sha_file(path),parser_validation='not performed',outputs={f.name:sha_file(f) for f in temp.iterdir()}),indent=2))
        require(not out.exists(),'Output exists'); temp.rename(out)
    except BaseException:
        shutil.rmtree(temp); raise
    print('Saved:',out,'(no API requests)')

if __name__=='__main__': main()
