#!/usr/bin/env python3
"""Unified benchmark portal. Offline by default; paid generation requires --yes."""
import argparse
import sys
from pathlib import Path

from benchmark.languages import LANGUAGES
from benchmark.cli import main as benchmark_main, build_parser
from prepare import main as prepare_main

REPO = Path(__file__).resolve().parent
BUDGETS = dict(c=2048, cpp=1024, haskell=2048, java=1024, javascript=8192,
               php=512, python=512, ruby=256, smallbasic=128)
BATCHES = dict(c="c-full-multilang-v3", cpp="cpp-full-multilang-v5",
               haskell="haskell-full-multilang-v4", java="java-full-multilang-v4",
               javascript="javascript-full-multilang-v4", php="php-full-multilang-v4",
               python="python-full-multilang-v4", ruby="ruby-full-multilang-v5",
               smallbasic="sb-full-multilang-v3")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
        epilog="Use --engine-help for benchmark options. GPT alias = gpt4o; historical GPT = luna.")
    p.add_argument('--language', choices=[*LANGUAGES, 'all'])
    p.add_argument('--dataset', choices=['general', 'historical'])
    p.add_argument('--cohort', choices=['sampled', 'frozen'], default='sampled')
    p.add_argument('--stage', choices=['prepare', 'run', 'all', 'report'])
    p.add_argument('--batch-dir', type=Path, help='Explicit prepared batch; single language only')
    p.add_argument('--hj-base', type=Path, help='External assets root for automatic preparation')
    p.add_argument('--max-api-requests', type=int, default=200, help='Combined planned task budget across languages')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--yes', action='store_true', help='Explicit authorization for paid tasks within budget')
    p.add_argument('--engine-help', action='store_true')
    known, extra = p.parse_known_args(argv)
    if known.engine_help:
        build_parser().print_help()
        return 0
    language = known.language
    if language is None:
        if not sys.stdin.isatty():
            p.error('--language is required in noninteractive mode')
        language = input('Language (' + ', '.join([*LANGUAGES, 'all']) + '): ').strip().lower()
        if language not in [*LANGUAGES, 'all']:
            p.error('Unknown language: ' + language)
    languages = list(LANGUAGES) if language == 'all' else [language]
    dataset = known.dataset or ('historical' if known.cohort == 'frozen' else 'general')
    if known.cohort == 'frozen' and dataset != 'historical':
        p.error('Frozen cohort requires historical dataset')
    if known.batch_dir is not None and (language == 'all' or known.dataset is not None or known.cohort == 'frozen'):
        p.error('--batch-dir is for a single custom dataset, not --dataset or frozen cohort')
    if known.hj_base is not None and (dataset == 'historical' or known.batch_dir is not None):
        p.error('--hj-base is only for general automatic preparation')
    if known.max_api_requests < 1:
        p.error('--max-api-requests must be positive')
    stage = known.stage or ('all' if known.yes else 'prepare')
    dry = known.dry_run or (known.stage is None and not known.yes)
    paid = stage in {'all', 'run'} and not dry
    if paid and not known.yes:
        p.error('Paid generation requires explicit --yes')
    if any(x.split('=', 1)[0] in {'--c-batch-dir','--sb-input','--resume-v6d'} for x in extra):
        p.error('Legacy input/resume flags require the historical implementation; use --batch-dir for generic batches')

    def has(flag):
        return any(x == flag or x.startswith(flag + '=') for x in extra)

    jobs = []
    missing = []
    for lang in languages:
        batch = (known.batch_dir.expanduser().resolve() if known.batch_dir is not None else
                 REPO / 'results' / (BATCHES[lang] if dataset == 'historical' else f'prepared/{lang}'))
        args = list(extra)
        defaults = {'--profile':'fragment-v2', '--context':'fixed', '--top-k':'20',
                    '--context-token-budget':str(BUDGETS[lang]), '--output-root':str(REPO/'results/runs'),
                    '--scope':'study' if known.cohort == 'frozen' else 'smoke'}
        if known.cohort == 'frozen':
            defaults['--study-size'] = '100'
        for flag, val in defaults.items():
            if not has(flag):
                args.extend([flag, val])
        args.extend(['--stage',stage,'--cohort',known.cohort,'--batch-dir',str(batch)])
        if known.yes:
            args.append('--yes')
        # Validate forwarded syntax even if offline preparation is still needed.
        parsed = build_parser().parse_args(args)
        if known.cohort == 'frozen' and (parsed.scope != 'study' or parsed.study_size != 100 or parsed.study_seed != 2027 or
                parsed.profile != 'fragment-v2' or parsed.context != 'fixed' or parsed.context_token_budget != BUDGETS[lang] or
                parsed.top_k != 20 or parsed.completion != 'prefix' or parsed.ideal_repetitions != 3 or
                parsed.temperature != 0.5 or parsed.max_tokens != 512):
            p.error('Frozen cohort portal requires original research prompt/context/repetition settings')
        # Do not write clean runs into the frozen research or investigation trees.
        output = parsed.output_root.expanduser().resolve()
        for protected in (REPO/'results/v6-main-study', REPO/'results/investigations', REPO/'research'):
            if output.is_relative_to(protected.resolve()):
                p.error(f'Protected output location: {output}')
        if not (batch/'summary.json').is_file():
            if batch.exists() or dataset == 'historical' or known.batch_dir is not None or stage not in {'all','prepare'}:
                p.error(f'Missing/incomplete prepared batch: {batch}; no overwrite or fallback')
            missing.append((lang,batch))
        jobs.append((lang,args))

    # All destination checks above precede any preparation. Dry-run never creates a batch.
    for lang,batch in missing:
        prep_args = ['--language',lang,'--out',str(batch)]
        if known.hj_base is not None:
            prep_args += ['--hj-base',str(known.hj_base)]
        if dry:
            prep_args.append('--dry-run')
        status = prepare_main(prep_args)
        if status:
            return status
    deferred = {lang for lang,_ in missing} if dry else set()
    plans = []
    for lang,args in jobs:
        if lang in deferred:
            print(f'{lang}: planned task count unavailable until offline preparation completes')
            continue
        plan = benchmark_main(lang, [*args,'--dry-run'], plan_only=True)
        if not isinstance(plan,dict) or not isinstance(plan.get('requests'),int) or plan['requests'] < 1:
            raise ValueError(f'Invalid execution plan: {lang}')
        plans.append((lang,args,plan))
    total = sum(plan['requests'] for _,_,plan in plans)
    if deferred:
        print(f'PARTIAL PLAN: {total:,} tasks for available batches; {len(deferred)} languages deferred. No API calls.')
    else:
        print(f'COMBINED PLAN: {total:,} planned tasks | {len(plans)} languages | budget {known.max_api_requests:,}')
    if dry:
        if total > known.max_api_requests:
            print('Paid execution would be blocked by combined budget.')
        return 0
    if paid and total > known.max_api_requests:
        p.error(f'Combined planned {total:,} tasks exceed --max-api-requests={known.max_api_requests:,}; no generation started')
    for lang,args,plan in plans:
        # Keep each execution within its preflight allocation; aggregate cannot exceed approved budget.
        status = benchmark_main(lang,[*args,'--max-api-requests',str(plan['requests'])],expected_plan=plan)
        if status:
            return status
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
