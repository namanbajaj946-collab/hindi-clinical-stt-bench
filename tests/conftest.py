"""Shared pytest setup.

Two jobs:
1. put the repo root on sys.path so tests can do `from src import ...`
2. provide load_script() for the number-prefixed pipeline scripts, whose
   filenames (e.g. 01_make_manifest.py) are not importable the normal way.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))


def load_script(name: str) -> ModuleType:
    """Import scripts/<name>.py by file path (e.g. load_script("01_make_manifest")).

    Safe to import: every script only acts inside `if __name__ == "__main__":`.
    """
    path = REPO_ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
