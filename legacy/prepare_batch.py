#!/usr/bin/env python3
"""Compatibility entry point. Prefer prepare.py."""

from benchmark.preparation import main

if __name__ == "__main__":
    raise SystemExit(main())
