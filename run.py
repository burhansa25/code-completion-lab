#!/usr/bin/env python3
"""Nine-language portal for one shared offline/paid RQ2 benchmark engine.

No-argument interactive use asks for the language and performs ONLY a
smoke/prepare dry-run. Explicit flags + --yes are needed for paid generation.
"""
import argparse
import sys
from pathlib import Path

# Provisional P90 rounded budgets; explicit CLI overrides always win.
BUDGETS = dict(c=2048, cpp=1024, haskell=2048, java=1024, javascript=8192,
               php=512, python=512, ruby=256, smallbasic=128)
BATCHES = dict(c="c-full-multilang-v3", cpp="cpp-full-multilang-v5",
               haskell="haskell-full-multilang-v4", java="java-full-multilang-v4",
               javascript="javascript-full-multilang-v4", php="php-full-multilang-v4",
               python="python-full-multilang-v4", ruby="ruby-full-multilang-v5",
               smallbasic="sb-full-multilang-v3")

from benchmark_v2.languages import LANGUAGES
from benchmark_v2.cli import main as benchmark_main


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    p = argparse.ArgumentParser(description=__doc__, add_help=False)
    p.add_argument('--language', choices=list(LANGUAGES))
    p.add_argument('-h', '--help', action='store_true')
    known, others = p.parse_known_args(argv)
    if known.help:
        print('Unified nine-language RQ2 portal. Choose --language from: ' + ', '.join(LANGUAGES))
        print('No flags: interactive language selection; dry-run only.')
        print('Examples: run.py --language python --scope smoke --stage prepare --dry-run')
        print('          run.py --language python --scope smoke --stage all --model gpt --yes')
        return 0
    language = known.language
    if not language:
        if not sys.stdin.isatty():
            p.error('--language is required in noninteractive mode')
        print('Choose a programming language: ' + ', '.join(LANGUAGES))
        language = input('Language: ').strip().lower()
        if language not in LANGUAGES:
            p.error('Unknown programming language: ' + language)
    if not others:
        others = ['--scope', 'smoke', '--stage', 'prepare', '--dry-run']
    # The new portal uses the new protocol; older run_c/smallbasic entrypoints
    # retain their frozen default prompts and contexts.
    def get(flag, default=None):
        for i, value in enumerate(others):
            if value == flag:
                return others[i+1] if i+1 < len(others) else None
            if value.startswith(flag + '='):
                return value.split('=', 1)[1]
        return default
    def has(flag):
        return any(x == flag or x.startswith(flag + '=') for x in others)
    for flag, value in (('--profile', 'fragment-v2'), ('--context', 'fixed'),
                        ('--stage', 'prepare'), ('--scope', 'smoke')):
        if not has(flag):
            others.extend([flag, value])
    if get('--profile') == 'fragment-v2':
        if not any(has(flag) for flag in ('--batch-dir', '--c-batch-dir', '--sb-input')):
            others.extend(['--batch-dir', str(Path(__file__).resolve().parent / 'results' / BATCHES[language])])
        if not has('--context-token-budget'):
            others.extend(['--context-token-budget', str(BUDGETS[language])])
        if not has('--top-k'):
            others.extend(['--top-k', '20'])
    if get('--stage') in {'run', 'all'} and '--yes' not in others:
        p.error('Portal paid generation requires explicit --yes')
    return benchmark_main(language, others)


if __name__ == '__main__':
    sys.exit(main())
