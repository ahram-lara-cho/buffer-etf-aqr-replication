"""Run the full Buffer ETF replication and extensions workflow."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    "step4_compute_delta_sr.py",
    "step5_entry_timing.py",
    "step6_regime_timing.py",
    "step7_significance.py",
]

for step in STEPS:
    print(f"\n=== Running {step} ===")
    subprocess.run([sys.executable, str(ROOT / "src" / step)], check=True)

print("\nDone. See outputs/ for CSV, PNG, and TXT results.")
