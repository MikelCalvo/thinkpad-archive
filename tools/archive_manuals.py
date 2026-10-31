#!/usr/bin/env python3
"""Standalone entry point; source checkout needs no installation."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from thinkpad_archive.manual_archive import main

if __name__ == '__main__':
    raise SystemExit(main())
