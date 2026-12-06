"""CP-03: offline investigation of the frozen CP-01 main study. No API calls."""
import argparse
import csv
import json
import math
import random
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path
import shutil
import tempfile

from .cases import read_jsonl, sha_obj
from .engine import accepted_record, build_tasks, read_manifest, read_success
from .scoring import sha_file, write_csv
from .length_audit import CAP, POLICY

PLAN = dict(c=2443, cpp=2380, haskell=2369, java=2074, javascript=2437,
            php=2054, python=2292, ruby=2341, smallbasic=1821)
MODELS = ('luna', 'grok')
RUN_IDS = {
 'c': ('d59d4d3dd9f198df','d156fd7935db0414'),
 'cpp': ('c4f1effe895c0893','370e9608d6e9782c'),
 'haskell': ('8e1d77842ec5e5dc','1e20124217c648f5'),
 'java': ('1b5d5c026570a5cf','0ad0136fef129648'),
 'javascript': ('2ccc85f50497db48','36e48e39c86758a3'),
 'php': ('6f3176fb455e9cca','06b339b912b26766'),
 'python': ('89104071ef196ead','05e72528f41eb9bb'),
 'ruby': ('0379950caf37b4a6','4436a3c9c0bbe0ed'),
 'smallbasic': ('5a1e73047bd5e459','c5c397fcd8f5d2b6')}
METRICS = ('raw_precision','capped_precision','capped_recall','capped_f1',
           'first_token_match','exact_prefix_match','lcp_pct','prediction_tokens',
           'over_length','token_limited')
BEHAVIORS = ('exact_completion','correct_prefix_extra','correct_incomplete',
             'incorrect_prediction','empty_output')
ARMS = ('without_guidance','ideal_guidance','guided_rank_1')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def csv_rows(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def close(a,b):
    return math.isclose(float(a),float(b),rel_tol=0,abs_tol=1e-8)


def measure(record, case, bleu):
    ref = record['references'][0]['text']
    pred = record['content']
    rt = bleu.tokenizer(ref).split()
    pt = bleu.tokenizer(pred).split()
    require(bool(rt), 'Empty tokenized reference: '+case['case_id'])
    kept = pt[:len(rt)]
    capped = ' '.join(kept)
    n,m = len(rt),len(pt)
    hits = sum((Counter(kept)&Counter(rt)).values())
    direct = 100*hits/len(kept) if kept else 0.0
    recall = 100*hits/n
    raw = bleu.sentence_score(pred,[ref]).precisions[0]
    historical = bleu.sentence_score(capped,[ref]).precisions[0] if kept else 0.0
    lcp = 0
    for a,b in zip(rt,pt):
        if a != b: break
        lcp += 1
    if not pt: behavior = 'empty_output'
    elif lcp == n: behavior = 'exact_completion' if m==n else 'correct_prefix_extra'
    elif lcp == m and m<n: behavior = 'correct_incomplete'
    else: behavior = 'incorrect_prediction'
    cond = record['condition']
    rank = int(cond.rsplit('_',1)[1]) if cond.startswith('guided_rank_') else None
    ref_info = case['references'][0]
    ideal = next(c['structure'] for c in case['conditions'] if c['condition']=='ideal_guidance')
    candidate = case['candidate_pool'][rank-1]['structure'] if rank else None
    return dict(case_id=case['case_id'], task_id=record['task_id'], source_relative=case['source_relative'],
        cursor_byte=case['cursor_byte'], condition=cond, repetition=record['repetition'],
        reference_text=ref, reference_structure=ref_info.get('structure'), ideal_structure=ideal,
        provided_structure=record.get('structure'), retrieved_rank=rank,
        reference_retrieval_rank=ref_info.get('retrieval_rank'),
        reference_validation=ref_info.get('validation'),
        raw_structure_match=int(candidate==ref_info.get('structure')) if rank else None,
        readable_structure_match=int(record.get('structure')==ideal) if rank else None,
        prediction_raw=pred, prediction_capped=capped, removed_tokens=json.dumps(pt[n:],ensure_ascii=False),
        reference_token_view=json.dumps(rt,ensure_ascii=False), prediction_token_view=json.dumps(pt,ensure_ascii=False),
        reference_tokens=n,prediction_tokens=m,length_ratio=m/n,excess_tokens=max(0,m-n),
        raw_precision=raw,capped_precision=historical,direct_capped_precision=direct,
        capped_recall=recall,capped_f1=2*direct*recall/(direct+recall) if direct+recall else 0.0,
        retokenization_changed=int(bleu.tokenizer(capped).split()!=kept),
        precision_difference=historical-direct,first_token_match=100*int(bool(pt) and pt[0]==rt[0]),
        exact_prefix_match=100*int(lcp==n),longest_common_prefix=lcp,lcp_pct=100*lcp/n,
        over_length=100*int(m>n),under_length=100*int(m<n),token_limited=100*int(record['status']=='token_limited'),
        generation_status=record['status'],finish_reason=record.get('finish_reason'),
        behavior_category=behavior,markdown_fence_flag=int('```' in pred),
        prompt=record['payload']['messages'][-1]['content'])


def read_run(run, language, model, bleu, expected_cases, expected_tasks):
    cohort=load(run/'cohort.json'); selected=cohort['selected']
    ids={r['case_id'] for r in selected}
    require(len(ids)==len(selected)==expected_cases and cohort['selection_sha256']==sha_obj(selected),f'Invalid cohort: {run}')
    meta=load(run/'analysis/rq2_length_meta.json')
    require(meta['policy']==POLICY and meta['n_cases']==expected_cases and meta['n_tasks']==expected_tasks,'Length metadata mismatch')
    require(meta['cohort_sha256']==sha_file(run/'cohort.json'),'Cohort checksum mismatch')
    for name,h in meta['outputs'].items():
        require(sha_file(run/'analysis'/name)==h,f'Length report checksum mismatch: {name}')
    historical={r['task_id']:r for r in csv_rows(run/'analysis/rq2_length_by_task.csv')}
    require(len(historical)==expected_tasks,'Historical task count mismatch')
    rows=[]; cases={}; seen=set(); rejected=Counter(); group_names=set(); hashes={}
    for folder in sorted((run/'files').iterdir()):
        if not folder.is_dir(): continue
        group_names.add(folder.name)
        inputs=meta['inputs'][folder.name]
        for key,filename in [('cases_sha256','cases.jsonl'),('manifest_sha256','manifest.json'),('responses_sha256','responses.jsonl'),('scores_sha256','scores.csv'),('preparation_meta_sha256','preparation_meta.json'),('scores_meta_sha256','scores_meta.json')]:
            require(sha_file(folder/filename)==inputs[key],f'Input checksum mismatch: {folder/filename}')
        manifest=read_manifest(folder); settings=manifest['settings']; prep=load(folder/'preparation_meta.json')
        from .providers import MODELS as provider_models
        require(manifest['model']==provider_models[model],'Frozen model mismatch')
        require(settings['scope']=='study' and settings['study_size']==expected_cases,'Frozen scope/size mismatch')
        scores_meta=load(folder/'scores_meta.json')
        require(all(scores_meta[k]==inputs[k] for k in ('cases_sha256','manifest_sha256','responses_sha256','scores_sha256')) and prep['cases_sha256']==inputs['cases_sha256'] and manifest['cases_sha256']==inputs['cases_sha256'],'Original score/preparation checksum mismatch')
        require(settings=={k:v for k,v in prep['config'].items() if k!='source'},'Preparation mismatch')
        group=read_jsonl(folder/'cases.jsonl')
        tasks=build_tasks(group,manifest['model'],temperature=settings['temperature'],max_tokens=settings['max_tokens'])
        require([t['task_id'] for t in tasks]==manifest['task_ids'],'Task fingerprint mismatch')
        accepted=read_success(folder,manifest)
        require(set(accepted)==set(manifest['task_ids']),'Incomplete task IDs')
        raw_records=read_jsonl(folder/'responses.jsonl')
        counts=Counter(r['task_id'] for r in raw_records if accepted_record(r) is not None)
        require(all(n==1 for n in counts.values()),'Duplicate accepted responses')
        rejected.update(r.get('status','unknown') for r in raw_records if accepted_record(r) is None)
        for c in group:
            require(c['case_id'] not in cases and c['language']==language and c['source_relative']==prep['config']['source'],'Case identity mismatch')
            cases[c['case_id']]=c
        for t in tasks:
            tid=t['task_id']; r=accepted[tid]
            require(tid not in seen and all(r.get(k)==v for k,v in t.items()),'Task mismatch/duplicate')
            seen.add(tid)
            row=measure(r,cases[r['case_id']],bleu)
            old=historical[tid]
            require(close(row['raw_precision'],old['raw_unigram_precision']) and close(row['capped_precision'],old[CAP]),'Historical scoring mismatch: '+tid)
            rows.append(dict(language=language,model=model,run_id=run.name,**row))
        hashes[folder.name]=inputs
    require(group_names==set(meta['inputs']),'Missing or extra groups')
    require(set(cases)==ids and seen==set(historical) and len(rows)==expected_tasks,'Run completeness mismatch')
    for s in selected:
        c=cases[s['case_id']]
        require((s['source'],s['cursor_byte'])==(c['source_relative'],c['cursor_byte']),'Cohort source/cursor mismatch')
    parity={k:sha_obj({x:v for x,v in c.items()}) for k,c in cases.items()}
    return rows, parity, dict(language=language,model=model,run_id=run.name,n_cases=len(cases),n_tasks=len(rows),rejected_attempts=dict(rejected),cohort_sha256=meta['cohort_sha256'],length_meta_sha256=sha_file(run/'analysis/rq2_length_meta.json'),inputs=hashes)


def summarize(rows):
    grouped=defaultdict(list); behavior=defaultdict(list)
    for r in rows:
        key=(r['language'],r['model'],r['case_id']); grouped[key].append(r)
        behavior[(r['language'],r['model'],r['condition'])].append(r)
    cases=[]
    for (lang,model,cid),items in sorted(grouped.items()):
        arms={a:[r for r in items if r['condition']==a] for a in ARMS}
        require([len(arms[a]) for a in ARMS]==[3,3,1],'Unexpected arm repetitions')
        first=items[0]
        row=dict(language=lang,model=model,case_id=cid,source_relative=first['source_relative'],
                 cursor_byte=first['cursor_byte'],reference_structure=first['reference_structure'],
                 reference_tokens=first['reference_tokens'],reference_length_group=('1' if first['reference_tokens']==1 else '2-5' if first['reference_tokens']<=5 else '6-10' if first['reference_tokens']<=10 else '11+'),reference_retrieval_rank=first['reference_retrieval_rank'],
                 reference_rank_group=('not_retrieved' if first['reference_retrieval_rank'] is None else '1' if first['reference_retrieval_rank']==1 else '2-3' if first['reference_retrieval_rank']<=3 else '4-20' if first['reference_retrieval_rank']<=20 else '21+'),
                 top1_raw_structure_match=arms['guided_rank_1'][0]['raw_structure_match'])
        for metric in METRICS:
            for arm,label in zip(ARMS,('without','ideal','top1')):
                row[label+'_'+metric]=st.mean(r[metric] for r in arms[arm])
            row['delta_ideal_'+metric]=row['ideal_'+metric]-row['without_'+metric]
            row['delta_top1_'+metric]=row['top1_'+metric]-row['without_'+metric]
        guided=[r for r in items if r['retrieved_rank'] is not None]
        for metric in ('raw_precision','capped_precision'):
            for k in (3,20):
                winner=max((r for r in guided if r['retrieved_rank']<=k),key=lambda r:(r[metric],-r['retrieved_rank']))
                row[f'top{k}_oracle_{metric}']=winner[metric]
                row[f'top{k}_oracle_{metric}_rank']=winner['retrieved_rank']
        row['raw_up_capped_down']=int(row['delta_ideal_raw_precision']>0 and row['delta_ideal_capped_precision']<0)
        cases.append(row)
    behaviors=[]
    for (lang,model,cond),items in sorted(behavior.items()):
        n=len(items); counts=Counter(r['behavior_category'] for r in items)
        behaviors.append(dict(language=lang,model=model,condition=cond,n_outputs=n,n_cases=len({r['case_id'] for r in items}),
            **{b+'_count':counts[b] for b in BEHAVIORS},**{b+'_pct':100*counts[b]/n for b in BEHAVIORS},
            **{'mean_'+m:st.mean(r[m] for r in items) for m in METRICS}))
    return cases,behaviors


def group_summary(cases,field):
    groups=defaultdict(list)
    for c in cases: groups[(c['language'],c['model'],str(c[field]))].append(c)
    return [dict(language=k[0],model=k[1],group=k[2],n_cases=len(v),
        raw_up_capped_down_count=sum(c['raw_up_capped_down'] for c in v),
        **{f'mean_delta_{arm}_{metric}':st.mean(c[f'delta_{arm}_{metric}'] for c in v) for arm in ('ideal','top1') for metric in METRICS}) for k,v in sorted(groups.items())]


def representative(cases):
    groups=defaultdict(list); result=[]
    for c in cases: groups[(c['language'],c['model'])].append(c)
    for k,items in sorted(groups.items()):
        items=sorted(items,key=lambda c:c['case_id']); key=lambda c:c['delta_ideal_capped_precision']
        rng=random.Random(2027)
        for label,chosen in [('largest_positive',sorted([c for c in items if key(c)>0],key=key,reverse=True)[:3]),('largest_negative',sorted([c for c in items if key(c)<0],key=key)[:3]),('raw_up_capped_down',sorted([c for c in items if c['delta_ideal_raw_precision']>0 and key(c)<0],key=key)[:3]),('deterministic_sample',rng.sample(items,min(5,len(items))))]:
            result.extend(dict(selection=label,language=k[0],model=k[1],case_id=c['case_id']) for c in chosen)
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('results/v6-main-study'))
    p.add_argument('--out',type=Path,default=Path('results/investigations/CP-03'))
    a=p.parse_args(argv)
    root=a.root.resolve(); out=a.out.resolve()
    require(root!=out and root not in out.parents and out not in root.parents,'Output must be outside frozen study tree')
    require(not out.exists(),'Output already exists; choose a new --out directory')
    import sacrebleu
    from sacrebleu.metrics import BLEU
    bleu=BLEU(effective_order=True,tokenize='13a')
    # Stage outside the original study; publish only after all 18 runs pass.
    # Stream one language/model at a time to bound peak memory.
    out.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='.cp03-',dir=out.parent))
    all_ids=set(); audits=[]; cases=[]; behaviors=[]; selected=[]; trunc=[]; index=[]; summaries=[]
    try:
        from .investigation_viewer import write_run_viewer, finish_viewer
        with (temp/'output_by_task.csv').open('w',encoding='utf-8',newline='') as task_file:
            writer=None
            for lang,expected in PLAN.items():
                parity=None
                for model,rid in zip(MODELS,RUN_IDS[lang]):
                    run=root/lang/model/'study'/rid
                    r,signature,audit=read_run(run,lang,model,bleu,100,expected)
                    require(parity is None or parity==signature,f'Cross-model prepared case mismatch: {lang}')
                    parity=signature
                    require(not all_ids.intersection(x['task_id'] for x in r),'Cross-run task duplicate')
                    all_ids.update(x['task_id'] for x in r); audits.append(audit)
                    rc,rb=summarize(r); rs=representative(rc)
                    cases.extend(rc); behaviors.extend(rb); selected.extend(rs)
                    trunc.append(dict(language=lang,model=model,n_outputs=len(r),retokenized=sum(x['retokenization_changed'] for x in r),score_differences=sum(abs(x['precision_difference'])>1e-8 for x in r),max_difference=max(abs(x['precision_difference']) for x in r)))
                    # Full prompts are available in the viewer shards; do not duplicate them in CSV.
                    fields=[k for k in r[0] if k!='prompt']
                    if writer is None:
                        writer=csv.DictWriter(task_file,fieldnames=fields,extrasaction='ignore'); writer.writeheader()
                    writer.writerows(r)
                    index.append(write_run_viewer(temp,r,rc,rs))
                    sr=dict(language=lang,model=model,n_cases=len(rc),n_outputs=len(r),raw_up_capped_down_count=sum(c['raw_up_capped_down'] for c in rc))
                    for arm in ('without','ideal','top1'):
                        for metric in METRICS:
                            sr[arm+'_'+metric]=st.mean(c[arm+'_'+metric] for c in rc)
                    for arm in ('ideal','top1'):
                        for metric in METRICS:
                            sr['delta_'+arm+'_'+metric]=st.mean(c['delta_'+arm+'_'+metric] for c in rc)
                    for k in (3,20):
                        for metric in ('raw_precision','capped_precision'):
                            field=f'top{k}_oracle_{metric}'; sr[field]=st.mean(c[field] for c in rc)
                    summaries.append(sr)
                    print(f'{lang:12} {model:5} {len(r):4} verified | ideal delta raw={sr["delta_ideal_raw_precision"]:+.2f} pp; capped={sr["delta_ideal_capped_precision"]:+.2f} pp; reversal={sr["raw_up_capped_down_count"]}/100',flush=True)
                    del r,rc,rb,rs
        require(len(all_ids)==40422,'Expected 40,422 accepted tasks')
        require(len(cases)==1800,'Expected 1,800 model-case pairs')
        for name,items in [('cp03_summary.csv',summaries),('output_by_case.csv',cases),('behavior_summary.csv',behaviors),('structure_analysis.csv',group_summary(cases,'reference_structure')),('retrieval_analysis.csv',group_summary(cases,'top1_raw_structure_match')),('reference_rank_analysis.csv',group_summary(cases,'reference_rank_group')),('reference_length_analysis.csv',group_summary(cases,'reference_length_group')),('truncation_audit.csv',trunc)]:
            write_csv(temp/name,items)
        (temp/'representative_cases.json').write_text(json.dumps(selected,ensure_ascii=False,indent=2),encoding='utf-8')
        (temp/'integrity_audit.json').write_text(json.dumps(dict(schema='cp03-v7',sacrebleu_version=sacrebleu.__version__,n_tasks=len(all_ids),n_model_cases=len(cases),runs=audits),indent=2),encoding='utf-8')
        finish_viewer(temp,index)
        outputs={str(f.relative_to(temp)):sha_file(f) for f in temp.rglob('*') if f.is_file()}
        (temp/'investigation_meta.json').write_text(json.dumps(dict(schema='cp03-v7',outputs=outputs,source_hashes={name:sha_file(Path(__file__).with_name(name)) for name in ('investigate.py','investigation_viewer.py')}),indent=2),encoding='utf-8')
        require(not out.exists(),'Output appeared during analysis; refusing overwrite')
        temp.rename(out)
    except BaseException:
        shutil.rmtree(temp); raise
    print(f'CP-03 complete: {len(all_ids)} outputs, {len(cases)} model-case pairs; no API requests')
    print('Saved:',out/'investigation_report.html')
    return 0

if __name__=='__main__':
    raise SystemExit(main())
