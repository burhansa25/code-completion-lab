#!/usr/bin/env python3
"""Offline CP-06D: historical reference sensitivity, no API or input writes."""
import argparse,csv,json,zipfile,hashlib,re,math
from pathlib import Path
from collections import defaultdict,Counter
from statistics import mean
import sacrebleu
from sacrebleu.metrics import BLEU

def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def require(ok,msg):
    if not ok:raise ValueError(msg)
FENCE=re.compile(r'\A[ \t\r\n]*```[A-Za-z0-9_+.#-]*[ \t]*\r?\n(?P<body>.*?)\r?\n[ \t]*```[ \t\r\n]*\Z',re.S)
def score(text,ref,bleu):
    rt=bleu.tokenizer(ref).split(); pt=bleu.tokenizer(text).split(); kept=pt[:len(rt)]
    require(bool(rt),'Empty tokenized reference')
    return (bleu.sentence_score(text,[ref]).precisions[0],bleu.sentence_score(' '.join(kept),[ref]).precisions[0] if kept else 0.)
def metrics(text,ref,bleu):
    m=FENCE.fullmatch(text);clean=m['body'] if m and '```' not in m['body'] else text
    return dict(zip(('raw','capped','normalized_raw','normalized_capped'),score(text,ref,bleu)+score(clean,ref,bleu)))
def main():
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--root',type=Path,default=Path('results/v6-main-study'));p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    require(sacrebleu.__version__=='2.6.0','Use original SacreBLEU 2.6.0')
    require(not a.out.exists(),'Choose new output ZIP');bleu=BLEU(effective_order=True,tokenize='13a')
    with zipfile.ZipFile(a.plan) as z:
        require(z.testzip() is None,'Plan CRC failure'); refs=json.loads(z.read('references.json'));plan=json.loads(z.read('task_plan.json'))
    require(len(refs)==891 and len(plan)==39690,'Unexpected plan size')
    needed={r['original_task_id']:r for r in plan if r['status'] in ('same_condition','cross_rank')};require(len(needed)==38554,'Reuse must be one-to-one')
    seen=set();raw_rows=[];reused=[];groups=defaultdict(list)
    for path in sorted(a.root.rglob('responses.jsonl')):
        folder=path.parent; manifest=json.loads((folder/'manifest.json').read_text());meta=json.loads((folder/'scores_meta.json').read_text()); raw=path.read_bytes()
        for key,name in [('manifest_sha256','manifest.json'),('cases_sha256','cases.jsonl'),('responses_sha256','responses.jsonl')]:
            require(meta[key]==sha(raw if name=='responses.jsonl' else (folder/name).read_bytes()),f'Checksum mismatch {folder}/{name}')
        accepted={}
        for line in raw.splitlines():
            r=json.loads(line);status=r.get('status'); text=r.get('content')
            if status in ('incomplete','token_limited'):
                if r.get('finish_reason')!='length' or not isinstance(text,str) or not text.strip():continue
            elif status not in ('ok','empty_completion'):continue
            tid=r['task_id'];require(tid in manifest['task_ids'],'Unexpected task ID');require(tid not in accepted or accepted[tid]==r,'Duplicate accepted response');accepted[tid]=r
        require(set(accepted)==set(manifest['task_ids']),'Incomplete manifest')
        for tid,r in accepted.items():
            require(tid not in seen,'Duplicate task across manifests');seen.add(tid);cid=r['case_id'];model=manifest['settings']['model'];lang=manifest['settings']['language'];ref=r['references'][0]['text'];text=r['content']
            base={'language':lang,'model':model,'case_id':cid,'task_id':tid,'condition':r['condition'],'repetition':r['repetition']}
            vals=metrics(text,ref,bleu);groups['original_full',lang,model,cid].append((r['condition'],vals));row={**base,**{'original_'+k:v for k,v in vals.items()}}
            if cid in refs:
                require(ref==refs[cid]['original'],'Original reference differs from plan');new=metrics(text,refs[cid]['corrected'],bleu);row.update({'corrected_'+k:v for k,v in new.items()});groups['original_matched',lang,model,cid].append((r['condition'],vals));groups['reference_only',lang,model,cid].append((r['condition'],new))
            raw_rows.append(row)
            if tid in needed:
                t=needed[tid];require((lang,model,cid)==(t['language'],t['model'],t['case_id']),'Reuse identity mismatch');require(sha(canonical(r['payload']).encode())==t['payload_sha256'],'Actual payload mismatch');require(cid in refs,'Missing corrected ref');reused.append({**base,'corrected_condition':t['condition'],'corrected_repetition':t['repetition'],'reuse_type':t['status'],'prediction_raw':text,**new})
    require(len(seen)==40422 and len(reused)==len(needed),'Wrong accepted/reused count')
    bycase=[]; table=defaultdict(list)
    for (variant,lang,model,cid),items in sorted(groups.items()):
        for metric in ('raw','capped','normalized_raw','normalized_capped'):
            w=[v[metric] for c,v in items if c=='without_guidance'];i=[v[metric] for c,v in items if c=='ideal_guidance'];g={int(c.rsplit('_',1)[1]):v[metric] for c,v in items if c.startswith('guided_rank_')};require(len(w)==len(i)==3 and 1 in g,'Incomplete case')
            values={'without':mean(w),'ideal':mean(i),'top1':g[1]}
            for k in (3,10,20):values[f'oracle_top{k}']=max(v for rank,v in g.items() if rank<=k)
            bycase.append(dict(variant=variant,language=lang,model=model,case_id=cid,metric=metric,**values))
            for cond,val in values.items():table[variant,lang,model,metric,cond].append(val)
    summary=[dict(variant=v,language=l,model=m,metric=mt,condition=c,n_cases=len(x),score_pct=mean(x)) for (v,l,m,mt,c),x in sorted(table.items())]
    import io
    def csv_bytes(rows):
        s=io.StringIO(newline='');fields=list(dict.fromkeys(k for r in rows for k in r));w=csv.DictWriter(s,fieldnames=fields);w.writeheader();w.writerows(rows);return s.getvalue()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.out,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for n,rows in [('historical_by_task.csv',raw_rows),('reused_corrected_by_task.csv',reused),('by_case.csv',bycase),('summary.csv',summary)]:z.writestr(n,csv_bytes(rows))
        z.writestr('meta.json',json.dumps({'historical_tasks':len(seen),'reused_tasks':len(reused),'matched_cases':len(refs),'plan_sha256':sha(a.plan.read_bytes()),'sacrebleu':sacrebleu.__version__,'note':'Oracle caps and best-of-K use reference at evaluation only. Corrected ranking performance incomplete pending new outputs.'},indent=2))
    print('PASS:',len(seen),'historical tasks;',len(reused),'verified reusable tasks');print('Saved:',a.out)
if __name__=='__main__':main()
