#!/usr/bin/env python3
"""Regenerate RESULTS.md solely from captured command output (never hand-edited)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(cmd: list[str], display: str, expect_ok: bool = True) -> str:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    ok = (proc.returncode == 0) if expect_ok else (proc.returncode != 0)
    status = "OK" if ok else "UNEXPECTED"
    output = (proc.stdout + proc.stderr).strip()
    return f"`{display}` - exit {proc.returncode}, {status}\n\n```\n{output}\n```\n"


def _pytest_cmd() -> list[str]:
    pytest_bin = shutil.which("pytest")
    if pytest_bin:
        return [pytest_bin, "-q"]
    return [sys.executable, "-m", "pytest", "-q"]


def main() -> int:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with tempfile.TemporaryDirectory(prefix="barkgate_results_") as tmp:
        t = Path(tmp)
        data = str(t / "data")
        run_out = str(t / "out" / "run")
        cx_out = str(t / "out" / "cx")

        blocks = [
            "# Results\n",
            f"Generated {today} by `scripts/make_results.py` - every block below is captured command output, not prose.\n",
            "## Unit, gate, and security tests\n",
            _run(_pytest_cmd(), "pytest -q", expect_ok=True),
            "## Seed the synthetic multi-breed corpus\n",
            _run([sys.executable, "-m", "barkgate", "seed", data], "python -m barkgate seed data", expect_ok=True),
            "## Happy path: six diverse dogs through DSP, DogFACS, 7 languages, and B1-B7\n",
            _run([sys.executable, "-m", "barkgate", "demo", data, "--out", run_out], "python -m barkgate demo data --out out/run", expect_ok=True),
            "## Independent gate verification on the happy path\n",
            _run([sys.executable, "-m", "barkgate", "check-dir", run_out, "--data", data], "python -m barkgate check-dir out/run --data data", expect_ok=True),
            "## Generate the seven isolated counterexamples (B1-B7)\n",
            _run([sys.executable, "-m", "barkgate", "counterexamples", cx_out, "--data", data], "python -m barkgate counterexamples out/cx --data data", expect_ok=True),
            "## Counterexamples: every packet MUST be refused, each for its own rule\n",
            _run([sys.executable, "-m", "barkgate", "check-dir", cx_out, "--data", data], "python -m barkgate check-dir out/cx --data data", expect_ok=False),
            "## Static GitHub Pages replay freshness check\n",
            _run([sys.executable, "scripts/build_site.py", "--check"], "python scripts/build_site.py --check", expect_ok=True),
        ]

    out = ROOT / "RESULTS.md"
    out.write_text("\n".join(blocks).replace(tmp, "."), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
