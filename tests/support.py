"""Shared test setup: put the scripts on the import path and provide small helpers."""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def run(coroutine):
    return asyncio.run(coroutine)
