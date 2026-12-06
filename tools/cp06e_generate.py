#!/usr/bin/env python3
"""CP-06E: isolated, resumable generation for exactly the frozen new-task plan.
Dry-run by default. No automatic retries, no historical result writes.
Run from code-completion-lab; uses the verified historical providers.py.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
from getpass import getpass
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import time
import zipfile

PLAN_SHA = 'f61f7e95267b5dd70da7373b87591020330ec8606e86cf315fb5736ed3187d91'
PROVIDER_SHA = 'bcf028ec09c4b72573ac0b41ead83e3b61af282f386595a6b2cf49af4cc06f0b'
ACCEPTED = {'ok', 'empty_completion', 'token_limited'}
MODELS = {'luna': 'gpt-6-luna', 'grok': 'grok-4.20-0309-non-reasoning'}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def obj_sha(value):
    return sha(canonical(value).encode('utf-8'))

def utc():
    return datetime.now(timezone.utc).isoformat()

def task_id(task):
    # Separate namespace: cannot overwrite or masquerade as historical tasks.
    return obj_sha({'namespace': 'CP-06E', 'plan_sha256': PLAN_SHA,
                    **{k: task[k] for k in ('language', 'model', 'case_id', 'condition', 'repetition', 'payload_sha256')}})

def load_plan(path):
    require(sha(path.read_bytes()) == PLAN_SHA, 'Wrong or modified payload audit ZIP')
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, 'Payload audit ZIP CRC failure')
        plan = json.loads(z.read('task_plan.json'))
        refs = json.loads(z.read('references.json'))
    require(len(plan) == 39690 and len(refs) == 891, 'Wrong plan or reference count')
    require(Counter(t['status'] for t in plan) == {'same_condition': 31300, 'cross_rank': 7254, 'new': 1136}, 'Wrong plan status counts')
    keys = [(t['language'], t['model'], t['case_id'], t['condition'], t['repetition']) for t in plan]
    require(len(set(keys)) == len(keys), 'Duplicate planned task identity')
    new = []
    for t in plan:
        if t['status'] != 'new':
            continue
        require(t['model'] in MODELS and t['case_id'] in refs, 'Unexpected model/case')
        require(refs[t['case_id']]['language'] == t['language'], 'Reference language mismatch')
        require(t['condition'] in {f'guided_rank_{i}' for i in range(14, 21)} and t['repetition'] == 1, 'Unexpected condition')
        require(t['original_task_id'] is None, 'New task contains historical ID')
        p = t['payload']
        require(obj_sha(p) == t['payload_sha256'], 'Payload hash mismatch')
        require(p['model'] == MODELS[t['model']], 'Model ID mismatch')
        require(p['temperature'] == 0.5 and len(p['messages']) == 1 and p['messages'][0]['role'] == 'user', 'Unexpected historical request settings')
        require(p.get('max_tokens' if t['model'] == 'grok' else 'max_completion_tokens') == 512, 'Unexpected token limit')
        if t['model'] == 'luna':
            require(p.get('reasoning_effort') == 'none', 'Unexpected reasoning effort')
        new.append({**t, 'new_task_id': task_id(t)})
    require(Counter(t['model'] for t in new) == {'grok': 568, 'luna': 568}, 'Wrong model counts')
    require(len({t['new_task_id'] for t in new}) == len(new), 'Duplicate new task IDs')
    # Fixed shuffled execution order; resume preserves relative order.
    random.Random(42).shuffle(new)
    return new

def load_provider(root):
    path = root / 'benchmark_v2/providers.py'
    require(path.is_file() and sha(path.read_bytes()) == PROVIDER_SHA,
            'providers.py differs from exported historical provenance; stop for review')
    spec = importlib.util.spec_from_file_location('cp06e_verified_provider', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, model_id in MODELS.items():
        require(module.resolve_model(name)[1]['id'] == model_id, 'Provider model mismatch')
    return module

def response_status(finish, content):
    if not isinstance(content, str):
        return 'incomplete'
    if finish == 'stop':
        return 'ok' if content.strip() else 'empty_completion'
    if finish == 'length' and content.strip():
        return 'token_limited'
    return 'incomplete'

def decode_response(response):
    choice = response['choices'][0]
    content = choice['message'].get('content') or ''  # same as historical engine
    finish = choice.get('finish_reason')
    return response_status(finish, content), content, finish

def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.tmp-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(canonical(value) + '\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def validate_record(record, task):
    for k in ('new_task_id', 'language', 'model', 'case_id', 'condition', 'repetition', 'payload_sha256', 'payload'):
        require(record[k] == task[k], f'Checkpoint identity mismatch: {k}')
    require(record['status'] in ACCEPTED, 'Invalid checkpoint status')
    status, content, finish = decode_response(record['response'])
    require((status, content, finish) == (record['status'], record['content'], record['finish_reason']), 'Checkpoint response mismatch')
    return record

def read_completed(directory, tasks):
    byid = {t['new_task_id']: t for t in tasks}
    complete = {}
    for path in sorted((directory / 'accepted').glob('*.json')):
        tid = path.stem
        require(tid in byid, f'Unexpected accepted checkpoint: {tid}')
        envelope = json.loads(path.read_text(encoding='utf-8'))
        r = envelope['record']
        require(obj_sha(r) == envelope['record_sha256'], f'Checkpoint checksum mismatch: {tid}')
        complete[tid] = validate_record(r, byid[tid])
    return complete

def export(out, tasks, complete, manifest):
    require(len(complete) == len(tasks) == 1136, 'Cannot export incomplete run')
    data = b''.join((canonical(complete[t['new_task_id']]) + '\n').encode('utf-8') for t in tasks)
    meta = {'plan_sha256': PLAN_SHA, 'provider_sha256': PROVIDER_SHA,
            'accepted_tasks': len(complete), 'response_sha256': sha(data),
            'status_counts': dict(Counter(r['status'] for r in complete.values())),
            'model_counts': dict(Counter(r['model'] for r in complete.values())),
            'returned_model_counts': dict(Counter(str(r['response'].get('model')) for r in complete.values())),
            'system_fingerprint_counts': dict(Counter(str(r['response'].get('system_fingerprint')) for r in complete.values())),
            'note': 'Only new planned generations. No control reruns. Historical outputs untouched.'}
    if out.exists():
        with zipfile.ZipFile(out) as z:
            require(z.testzip() is None and z.read('responses.jsonl') == data and json.loads(z.read('meta.json')) == meta and json.loads(z.read('manifest.json')) == manifest,
                    'Output ZIP already exists with different contents')
        print('Verified existing:', out)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.cp06e-', suffix='.zip', dir=out.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('responses.jsonl', data)
            z.writestr('meta.json', json.dumps(meta, indent=2))
            z.writestr('manifest.json', json.dumps(manifest, indent=2))
        with zipfile.ZipFile(temp) as z:
            require(z.testzip() is None, 'Export CRC failure')
        require(not out.exists(), 'Export appeared concurrently')
        os.replace(temp, out)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    print('Saved:', out)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--model', choices=['all', 'luna', 'grok'], default='all')
    p.add_argument('--execute', action='store_true', help='Authorize paid generation; without this flag no requests are made')
    p.add_argument('--delay', type=float, default=0.2, help='Seconds between successful requests')
    a = p.parse_args()
    require(a.delay >= 0, 'Negative delay')
    root = Path.cwd()
    tasks = load_plan(a.plan)
    provider = load_provider(root)
    directory = root / 'results/investigations/CP-06E-selective-generation'
    manifest = {'plan_sha256': PLAN_SHA, 'provider_sha256': PROVIDER_SHA,
                'task_ids': [t['new_task_id'] for t in tasks], 'response_policy': 'accept_nonempty_length_v1', 'order_seed': 42}
    manifest_path = directory / 'manifest.json'
    def check_manifest():
        if manifest_path.exists():
            require(json.loads(manifest_path.read_text(encoding='utf-8')) == manifest, 'Existing manifest differs')
        else:
            require(not any((directory / 'accepted').glob('*.json')), 'Checkpoints without manifest')
    def pending_from(completed):
        return [t for t in tasks if t['new_task_id'] not in completed and (a.model == 'all' or a.model == t['model'])]
    check_manifest()
    completed = read_completed(directory, tasks)
    pending = pending_from(completed)
    print('Plan verified:', len(tasks), '| Accepted:', len(completed), '| Selected pending:', len(pending), flush=True)
    print('Pending per model:', dict(Counter(t['model'] for t in pending)), flush=True)
    if not a.execute:
        print('DRY RUN: 0 API calls. Add --execute to run the verified pending tasks.')
        return
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'run.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another CP-06E runner is active') from None
        check_manifest()
        if not manifest_path.exists():
            atomic_json(manifest_path, manifest)
        completed = read_completed(directory, tasks)
        pending = pending_from(completed)
        model_configs = {m: provider.resolve_model(m)[1] for m in sorted({t['model'] for t in pending})}
        # Collect required credentials before the first request. Never write keys to disk.
        for config in model_configs.values():
            env = config['key_env']
            if not os.environ.get(env, '').strip():
                require(sys.stdin.isatty(), f'Set {env} in environment')
                os.environ[env] = getpass(f'{env} (hidden): ').strip()
                require(bool(os.environ[env]), f'Missing {env}')
        for i, t in enumerate(pending, 1):
            started = time.monotonic()
            record = {**t, 'created_utc': utc()}
            try:
                response = provider.call_api(model_configs[t['model']], t['payload'])
                status, content, finish = decode_response(response)
                record.update(status=status, content=content, finish_reason=finish, response=response)
            except (RuntimeError, ValueError, KeyError, IndexError, TypeError, OSError) as exc:
                msg = str(exc)
                for config in model_configs.values():
                    secret = os.environ.get(config['key_env'], '')
                    if secret:
                        msg = msg.replace(secret, '[REDACTED]')
                record.update(status='error', error=msg)
            record['latency_seconds'] = time.monotonic() - started
            tid = t['new_task_id']
            if record['status'] not in ACCEPTED:
                atomic_json(directory / 'failures' / (tid + '-' + str(time.time_ns()) + '.json'), record)
                raise RuntimeError(f'{t["model"]} {t["language"]} {t["condition"]}: {record["status"]}. Failure saved; rerun same command to resume. {record.get("error", "")}'.strip())
            atomic_json(directory / 'accepted' / (tid + '.json'), {'record': record, 'record_sha256': obj_sha(record)})
            completed[tid] = record
            print(f'[{i}/{len(pending)}] total={len(completed)}/1136 {t["model"]} {t["language"]} {t["condition"]} {record["status"]}', flush=True)
            if i < len(pending) and a.delay:
                time.sleep(a.delay)
        completed = read_completed(directory, tasks)
        if len(completed) == len(tasks):
            export(a.out, tasks, completed, manifest)
        else:
            print(f'Checkpointed {len(completed)}/1136; run remaining model(s) to export final ZIP.')

if __name__ == '__main__':
    main()
