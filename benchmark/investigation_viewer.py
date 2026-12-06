"""Portable local HTML report. No network requests or third-party assets."""
from collections import defaultdict
import json
from pathlib import Path

HTML = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CP-03 | Completion investigation</title><style>
*{box-sizing:border-box}body{font:15px system-ui,sans-serif;margin:0;background:#f5f6f8;color:#192b40}header{background:#162b43;color:white;padding:24px 5%}header h1{margin:0 0 8px;font-size:25px}main{max-width:1500px;margin:auto;padding:24px}h2{font-size:19px}p{line-height:1.5}.panel{background:white;border:1px solid #d6dce4;border-radius:9px;padding:18px;margin-bottom:18px}.controls{display:flex;flex-wrap:wrap;gap:14px}label{display:grid;gap:5px;font-size:12px;font-weight:600}select,input{max-width:100%;padding:9px;border:1px solid #b6c0ce;border-radius:5px;background:white;color:#192b40;font:inherit}select{max-width:440px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f4f7;padding:12px;border-radius:5px;font:13px/1.5 Consolas,monospace;max-height:450px;overflow:auto;margin:6px 0 12px}.cols{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}article{border:1px solid #d6dce4;border-radius:7px;padding:14px;min-width:0}table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:8px;border-bottom:1px solid #d6dce4;text-align:right}td:first-child,th:first-child{text-align:left}small,.muted{color:#58697b}.scroll{overflow:auto}details{margin:8px 0}summary{cursor:pointer;font-weight:600}.tag{display:inline-block;background:#e9eff6;padding:4px 7px;border-radius:4px;font-size:12px;margin:4px 4px 4px 0}button{padding:8px 12px;background:#23486a;color:white;border:0;border-radius:5px;cursor:pointer}#status{min-height:22px}@media(max-width:850px){.cols{grid-template-columns:1fr}main{padding:12px}}
</style></head><body><header><h1>Code completion | CP-03</h1>Frozen study • offline output investigation • token-level diagnostics</header><main>
<section class="panel"><p>Raw and oracle reference-length-capped precision are preserved. Capped strings below are 13a token views, not formatted source. All responses are retained; no API calls. Exact match refers to token sequence, not functional correctness. Oracle Top-K selects independently for each score and is not deployable.</p><div class="controls"><label>Language / model<select id="run"></select></label><label>Case selection<select id="filter"><option value="all">All cases</option><option value="largest_positive">Largest capped gain</option><option value="largest_negative">Largest capped loss</option><option value="raw_up_capped_down">Raw up / capped down (examples)</option><option value="deterministic_sample">Deterministic sample</option><option value="all_reversal">All raw up / capped down</option></select></label><label>Search file or case ID<input id="search" placeholder="Search"></label><label>Cursor<select id="case"></select></label></div><p id="status" role="status"></p></section>
<section class="panel"><h2>Run summary</h2><div id="summary" class="scroll"></div></section>
<section class="panel"><h2>Selected cursor</h2><div id="info"></div><div id="caseSummary" class="scroll"></div><h3>Reference (original)</h3><pre id="reference"></pre><h3>Ideal structural guidance</h3><pre id="structure"></pre><details open><summary>Actual prompt / context — Without</summary><pre id="prompt"></pre></details><div class="controls"><label>Left condition<select id="left"></select></label><label>Right condition<select id="right"></select></label><label>Repetition display<select id="rep"><option value="all">All repetitions</option><option>1</option><option>2</option><option>3</option></select></label></div><div class="cols"><div id="leftOut"></div><div id="rightOut"></div></div></section></main>
<script src="viewer_data/index.js"></script><script>
'use strict';const $=id=>document.getElementById(id);let data=null, seq=0;const cache={};
const el=(tag,text,cls)=>{const x=document.createElement(tag);if(text!==undefined)x.textContent=String(text);if(cls)x.className=cls;return x};
function options(id,items,selected){const n=$(id);n.replaceChildren();for(const [v,l] of items){const o=el('option',l);o.value=v;n.append(o)}if(items.some(x=>x[0]===selected))n.value=selected}
function table(parent,heads,rows){parent.replaceChildren();const t=el('table'),h=el('tr');heads.forEach(x=>h.append(el('th',x)));t.append(h);for(const row of rows){const tr=el('tr');row.forEach(x=>tr.append(el('td',x)));t.append(tr)}parent.append(t)}
const fmt=n=>Number(n).toFixed(2);const average=(rows,key)=>rows.reduce((s,r)=>s+r[key],0)/rows.length;
window.registerInvestigation=(id,value)=>{cache[id]=value};
function loadRun(){const id=$('run').value, ticket=++seq;$('status').textContent='Loading '+id;data=null;const done=()=>{if(ticket!==seq)return;data=cache[id];if(!data){$('status').textContent='Could not load local data';return}renderRun();filterCases()};if(cache[id])return done();for(const key of Object.keys(cache))delete cache[key];const script=document.createElement('script');script.src='viewer_data/'+id+'.js';script.onload=()=>{script.remove();done()};script.onerror=()=>{$('status').textContent='Missing data file. Keep viewer_data beside the HTML.';script.remove()};document.head.append(script)}
function renderRun(){const rows=data.cases;const arms=['without','ideal','top1'];table($('summary'),['Condition','Raw %','Capped %','Recall %','F1 %','Exact prefix %','Mean tokens'],[...arms.map(a=>[a,...['raw_precision','capped_precision','capped_recall','capped_f1','exact_prefix_match','prediction_tokens'].map(m=>fmt(average(rows,a+'_'+m)))]),...[3,20].map(k=>['Top-'+k+'*',fmt(average(rows,'top'+k+'_oracle_raw_precision')),fmt(average(rows,'top'+k+'_oracle_capped_precision')),'—','—','—','—'])])}
function filterCases(){if(!data)return;const filter=$('filter').value,q=$('search').value.toLowerCase(),prev=$('case').value;let rows=data.cases.filter(c=>(c.source_relative+' '+c.case_id).toLowerCase().includes(q));if(filter==='all_reversal')rows=rows.filter(c=>c.delta_ideal_raw_precision>0&&c.delta_ideal_capped_precision<0);else if(filter!=='all'){const ids=new Set(data.selected.filter(c=>c.selection===filter).map(c=>c.case_id));rows=rows.filter(c=>ids.has(c.case_id))}options('case',rows.map(c=>[c.case_id,c.source_relative+' @ '+c.cursor_byte+' | Δ '+fmt(c.delta_ideal_capped_precision)+' pp']),prev);$('status').textContent=rows.length+' of '+data.cases.length+' cases';renderCase()}
function renderCase(){if(!data)return;const c=data.cases.find(x=>x.case_id===$('case').value);if(!c){for(const id of ['info','reference','structure','prompt','caseSummary','leftOut','rightOut'])$(id).replaceChildren();return}const rows=data.tasks[c.case_id];const r=rows[0],w=rows.find(x=>x.condition==='without_guidance');$('info').textContent=c.source_relative+' | cursor byte '+c.cursor_byte+' | '+c.case_id+' | reference rank: '+(c.reference_retrieval_rank??'not retrieved');$('reference').textContent=r.reference_text;$('structure').textContent=r.ideal_structure;$('prompt').textContent=w.prompt;table($('caseSummary'),['Condition','Raw %','Capped %','Recall %','Exact prefix %','Tokens'],['without','ideal','top1'].map(a=>[a,...['raw_precision','capped_precision','capped_recall','exact_prefix_match','prediction_tokens'].map(m=>fmt(c[a+'_'+m]))]));const cond=[...new Set(rows.map(x=>x.condition))].sort((a,b)=>{const n=x=>x==='without_guidance'?0:x==='ideal_guidance'?1:2+Number(x.split('_').pop());return n(a)-n(b)});for(const [id,def] of [['left','without_guidance'],['right','ideal_guidance']])options(id,cond.map(x=>[x,x]),$(id).value||def);renderOutputs()}
function renderOutputs(){if(!data)return;const rows=data.tasks[$('case').value]||[];for(const side of ['left','right']){const target=$(side+'Out');target.replaceChildren();const condition=$(side).value;target.append(el('h2',condition));let chosen=rows.filter(r=>r.condition===condition&&($('rep').value==='all'||String(r.repetition)===$('rep').value)).sort((a,b)=>a.repetition-b.repetition);if(!chosen.length)target.append(el('p','No repetition for this condition.'));for(const r of chosen){const a=el('article');a.append(el('h3','Repetition '+r.repetition));for(const tag of [r.behavior_category,r.generation_status,'Raw '+fmt(r.raw_precision)+'%','Capped '+fmt(r.capped_precision)+'%','Recall '+fmt(r.capped_recall)+'%','F1 '+fmt(r.capped_f1)+'%','Tokens '+r.prediction_tokens+'/'+r.reference_tokens,'LCP '+r.longest_common_prefix])a.append(el('span',tag,'tag'));for(const [label,value] of [['Provided structure',r.provided_structure??'(none)'],['Original LLM output',r.prediction_raw],['Capped token view',r.prediction_capped],['Removed tokens',r.removed_tokens],['Reference tokens',r.reference_token_view]]){a.append(el('h4',label),el('pre',value))}const d=el('details');d.append(el('summary','Full actual prompt'),el('pre',r.prompt));a.append(d);target.append(a)}}}
options('run',window.investigationIndex.map(x=>[x.id,x.language+' / '+x.model]));$('run').onchange=loadRun;$('filter').onchange=filterCases;$('search').oninput=filterCases;$('case').onchange=renderCase;for(const id of ['left','right','rep'])$(id).onchange=renderOutputs;loadRun();
</script></body></html>'''


def js_json(value):
    # Data is loaded as external local JS, never interpreted as HTML.
    return json.dumps(value,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')


def write_run_viewer(out, rows, cases, selected):
    """Write one run shard; only the selected run is needed in the browser."""
    out=Path(out); data=out/'viewer_data'; data.mkdir(exist_ok=True)
    groups=defaultdict(list)
    lang,model=rows[0]['language'],rows[0]['model']
    for r in rows:
        if (r['language'],r['model'])!=(lang,model):
            raise ValueError('Mixed viewer shard')
        groups[r['case_id']].append(r)
    ident=f'{lang}-{model}'
    payload=dict(tasks=groups,cases=cases,selected=selected)
    (data/(ident+'.js')).write_text('window.registerInvestigation('+js_json(ident)+','+js_json(payload)+');\n',encoding='utf-8')
    return dict(id=ident,language=lang,model=model)


def finish_viewer(out,index):
    out=Path(out)
    (out/'viewer_data/index.js').write_text('window.investigationIndex='+js_json(index)+';\n',encoding='utf-8')
    (out/'investigation_report.html').write_text(HTML,encoding='utf-8')


def write_viewer(out,rows,cases,selected):
    groups=defaultdict(list)
    for r in rows: groups[(r['language'],r['model'])].append(r)
    index=[]
    for (lang,model),tasks in sorted(groups.items()):
        index.append(write_run_viewer(out,tasks,[c for c in cases if (c['language'],c['model'])==(lang,model)],[s for s in selected if (s['language'],s['model'])==(lang,model)]))
    finish_viewer(out,index)
