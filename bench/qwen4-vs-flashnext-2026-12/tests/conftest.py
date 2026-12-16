"""Put this campaign's helpers and scripts and the harness-delivery scripts on sys.path.

The helpers live in qf_helpers.py, not here: the campaign test command also loads other campaigns' conftest
files, and `from conftest import ...` would then get whichever conftest Python imported first.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "tests"))
sys.path.insert(0, str(HERE / "scripts"))
sys.path.insert(0, str(HERE.parent / "harness-delivery-2026-11" / "scripts"))
