#!/usr/bin/env python3
"""Compatibility wrapper for the four-layer machine-fact gate."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def run(script: Path, test_dir: str) -> int:
    result = subprocess.run([sys.executable, str(script), test_dir], text=True)
    return result.returncode


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: check_report_gate.py <tests/需求目录>")
        return 2
    root = Path(__file__).resolve().parents[3]
    scripts = root / "scripts"
    return run(scripts / "validate_all.py", sys.argv[1])


if __name__ == "__main__":
    raise SystemExit(main())
