"""Shared file paths and data-loading helpers for the Buffer ETF project."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "raw"
INTERIM_DIR = ROOT / "data" / "interim"
OUTPUT_DIR = ROOT / "outputs"

REQUIRED_RAW_FILES = {
    "fund_list": "fund_list_clean.csv",
    "funds": "monthly_returns_funds.csv",
    "sp500": "monthly_returns_sp500.csv",
    "tbill": "monthly_returns_tbill.csv",
}


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def check_raw_data_exists() -> None:
    ensure_directories()
    missing = [name for name in REQUIRED_RAW_FILES.values() if not (DATA_DIR / name).exists()]
    if missing:
        missing_list = "\n".join(f"- {filename}" for filename in missing)
        raise FileNotFoundError(
            "Missing required raw data files in data/raw/:\n"
            f"{missing_list}\n\n"
            "Run `python run_data_pipeline.py` if you have WRDS access, or place "
            "the CSVs manually in data/raw/."
        )


def load_raw_data():
    check_raw_data_exists()
    fund_list = pd.read_csv(DATA_DIR / REQUIRED_RAW_FILES["fund_list"])
    funds = pd.read_csv(DATA_DIR / REQUIRED_RAW_FILES["funds"])
    sp500 = pd.read_csv(DATA_DIR / REQUIRED_RAW_FILES["sp500"])
    tbill = pd.read_csv(DATA_DIR / REQUIRED_RAW_FILES["tbill"])
    return fund_list, funds, sp500, tbill


def load_fund_month_phase() -> pd.DataFrame:
    path = OUTPUT_DIR / "fund_month_phase.csv"
    if not path.exists():
        raise FileNotFoundError(
            f"Missing {path}. Run Step 5 first, or run `python run_all.py`."
        )
    return pd.read_csv(path)
