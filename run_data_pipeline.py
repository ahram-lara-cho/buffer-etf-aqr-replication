"""Run the WRDS/CRSP data pull and cleaning pipeline."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    "01_pull_fund_universe.py",
    "02_clean_fund_list.py",
    "03_pull_returns.py",
    "04_fix_benchmark_riskfree.py",
]

for step in STEPS:
    print(f"\n=== Running data pipeline: {step} ===")
    subprocess.run([sys.executable, str(ROOT / "src" / "data_pipeline" / step)], check=True)

print("\nData pipeline complete. See data/raw/ for analysis inputs.")
