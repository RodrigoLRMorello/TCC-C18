"""Check the upstream regression on the original and patched dependency."""

import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
expected = sys.argv[1]
if expected not in {"original", "patched"}:
    raise ValueError("expected original or patched")
result = subprocess.run(
    [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(root / "regression")],
    capture_output=True, text=True, check=False, timeout=60, cwd="/tmp",
)
log = result.stdout + result.stderr
(root / f"regression-{expected}.log").write_text(log, encoding="utf-8")
print(log)
expected_code, expected_summary = (1, "3 failed") if expected == "original" else (0, "3 passed")
if result.returncode != expected_code or expected_summary not in log:
    raise RuntimeError(f"unexpected {expected} dependency regression result")
