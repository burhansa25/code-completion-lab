"""Unified runner orchestration; synthetic inputs and no network calls."""
import json
from pathlib import Path
from unittest.mock import patch
import pytest
import run
from benchmark import cli
from benchmark.languages import LANGUAGES
from test_multilingual_protocol_v6 import fixture


@pytest.fixture
def portal(tmp_path, monkeypatch):
    monkeypatch.setattr(run, 'REPO', tmp_path)
    return tmp_path


def batch(root, lang, historical=False):
    path = root / 'results' / (run.BATCHES[lang] if historical else f'prepared/{lang}')
    path.mkdir(parents=True, exist_ok=True)
    (path/'summary.json').write_text('{}')
    return path


def populate(root, historical=False):
    for lang in LANGUAGES:
        batch(root, lang, historical)


def fake_worker(lang, args, *, plan_only=False, expected_plan=None):
    if plan_only:
        assert '--dry-run' in args
        return {'requests': 26, 'language': lang}
    assert expected_plan == {'requests': 26, 'language': lang}
    assert args[args.index('--max-api-requests')+1] == '26'
    assert '--dry-run' not in args
    return 0


def test_all_languages_preflight_then_execute(portal):
    populate(portal)
    with patch.object(run,'benchmark_main',side_effect=fake_worker) as worker, patch.object(run,'prepare_main') as prep:
        assert run.main(['--language','all','--model','grok','--yes','--max-api-requests','234']) == 0
    prep.assert_not_called()
    assert [c.args[0] for c in worker.call_args_list] == list(LANGUAGES)*2
    assert all(c.kwargs.get('plan_only') for c in worker.call_args_list[:9])
    assert all('expected_plan' in c.kwargs for c in worker.call_args_list[9:])


def test_aggregate_budget_blocks_before_generation(portal):
    populate(portal)
    with patch.object(run,'benchmark_main',side_effect=fake_worker) as worker:
        with pytest.raises(SystemExit):
            run.main(['--language','all','--yes','--max-api-requests','233'])
    assert worker.call_count == 9
    assert all(c.kwargs['plan_only'] for c in worker.call_args_list)


def test_late_preflight_failure_prevents_all_generation(portal):
    populate(portal)
    def worker(lang,args,**kw):
        assert kw['plan_only']
        if lang=='ruby':
            raise ValueError('checksum mismatch')
        return fake_worker(lang,args,**kw)
    with patch.object(run,'benchmark_main',side_effect=worker) as mock:
        with pytest.raises(ValueError,match='checksum mismatch'):
            run.main(['--language','all','--yes','--max-api-requests','999'])
    assert mock.call_count == 8


def test_missing_general_dry_run_defers_without_writes(portal,capsys):
    with patch.object(run,'prepare_main',return_value=0) as prep, patch.object(run,'benchmark_main') as worker:
        assert run.main(['--language','all','--dry-run']) == 0
    assert prep.call_count == 9
    assert all('--dry-run' in c.args[0] for c in prep.call_args_list)
    worker.assert_not_called()
    assert not (portal/'results').exists()
    assert 'PARTIAL PLAN' in capsys.readouterr().out


def test_missing_general_automatically_prepared(portal):
    def prepare(args):
        batch(portal,args[args.index('--language')+1]); return 0
    with patch.object(run,'prepare_main',side_effect=prepare) as prep, patch.object(run,'benchmark_main',side_effect=fake_worker) as worker:
        assert run.main(['--language','c','--yes']) == 0
    assert prep.call_count == 1 and worker.call_count == 2


def test_historical_never_rebuilt(portal):
    with patch.object(run,'prepare_main') as prep, patch.object(run,'benchmark_main') as worker:
        with pytest.raises(SystemExit):
            run.main(['--language','all','--dataset','historical','--yes'])
    prep.assert_not_called(); worker.assert_not_called()


def test_partial_existing_general_not_overwritten(portal):
    (portal/'results/prepared/ruby').mkdir(parents=True)
    with patch.object(run,'prepare_main') as prep, patch.object(run,'benchmark_main') as worker:
        with pytest.raises(SystemExit):
            run.main(['--language','all','--yes'])
    prep.assert_not_called(); worker.assert_not_called()


def test_explicit_paid_stage_without_yes_blocked(portal):
    with patch.object(run,'prepare_main') as prep, patch.object(run,'benchmark_main') as worker:
        with pytest.raises(SystemExit):
            run.main(['--language','c','--stage','all'])
    prep.assert_not_called(); worker.assert_not_called()


def test_explicit_all_dry_run_needs_no_paid_consent(portal):
    populate(portal)
    with patch.object(run,'benchmark_main',side_effect=fake_worker) as worker:
        assert run.main(['--language','all','--stage','all','--dry-run']) == 0
    assert worker.call_count == 9
    assert all(c.kwargs.get('plan_only') for c in worker.call_args_list)


def test_frozen_defaults_and_model_alias(portal):
    populate(portal,True)
    with patch.object(run,'benchmark_main',side_effect=fake_worker) as worker:
        assert run.main(['--language','all','--cohort','frozen','--model','luna','--dry-run']) == 0
    for call in worker.call_args_list:
        lang,args=call.args
        assert args[args.index('--batch-dir')+1].endswith(run.BATCHES[lang])
        assert args[args.index('--scope')+1]=='study'
        assert args[args.index('--study-size')+1]=='100'
        assert args[args.index('--context-token-budget')+1]==str(run.BUDGETS[lang])
    from benchmark.providers import resolve_model
    assert resolve_model('gpt')[0]=='gpt4o'
    assert resolve_model('luna')[1]['id']=='gpt-6-luna'


def test_frozen_protocol_override_rejected(portal):
    populate(portal,True)
    with patch.object(run,'benchmark_main') as worker:
        with pytest.raises(SystemExit):
            run.main(['--language','c','--cohort','frozen','--context-token-budget','999','--dry-run'])
    worker.assert_not_called()


def test_custom_batch_single_only(portal):
    path=batch(portal,'c')
    with patch.object(run,'benchmark_main',side_effect=fake_worker) as worker:
        assert run.main(['--language','c','--batch-dir',str(path),'--dry-run']) == 0
        with pytest.raises(SystemExit):
            run.main(['--language','all','--batch-dir',str(path),'--dry-run'])
    assert worker.call_count==1


def test_real_engine_preflight_count_and_changed_plan(tmp_path):
    _, path, cases_path, _=fixture(tmp_path/'native',7)
    (cases_path.parent/'prepared.jsonl').write_bytes(cases_path.read_bytes())
    out=tmp_path/'runs'
    args=['--scope','smoke','--stage','all','--batch-dir',str(path),
          '--profile','fragment-v2','--context','full','--top-k','20','--model','grok','--output-root',str(out)]
    with patch.object(cli,'run_one_group') as engine:
        plan=cli.main('cpp',[*args,'--dry-run'],plan_only=True)
        assert plan['requests']==13 and plan['cursors']==1
        assert not out.exists()
        with pytest.raises(ValueError,match='plan changed'):
            cli.main('cpp',[*args,'--yes'],expected_plan={**plan,'requests':14})
    engine.assert_not_called()


def test_plan_only_requires_dry_run():
    with pytest.raises(ValueError,match='requires --dry-run'):
        cli.main('cpp',[],plan_only=True)
