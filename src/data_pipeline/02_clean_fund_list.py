"""
Step 2: Clean the raw fund list from WRDS.

Input:
    data/interim/candidate_funds_24m.csv

Output:
    data/raw/fund_list_clean.csv

This keeps core S&P 500 / US Equity buffer funds and removes noisy matches
such as Nasdaq, EM, small-cap, gold, or Treasury buffer products.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INTERIM_DIR = ROOT / "data" / "interim"
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)


def get_buffer_type(name: str) -> str:
    if "Ultra Buffer" in name:
        return "Ultra"
    if "Power Buffer" in name:
        return "Power"
    if "Deep Buffer" in name:
        return "Deep"
    if "Buffer" in name:
        return "Standard"
    return "Unknown"


def get_buffer_pct(name: str):
    if "Ultra Buffer" in name:
        return 30
    if "Power Buffer" in name:
        return 20
    if "Deep Buffer" in name:
        return 15
    if "Buffer" in name:
        return 10
    return None


def main() -> None:
    input_path = INTERIM_DIR / "candidate_funds_24m.csv"
    if not input_path.exists():
        raise FileNotFoundError(
            f"Missing {input_path}. Run src/data_pipeline/01_pull_fund_universe.py first."
        )

    df = pd.read_csv(input_path)
    print(f"Raw rows loaded: {len(df)} | Unique tickers: {df['ticker'].nunique()}")

    core_mask = (
        df["fund_name"].str.contains(
            "S&P 500 Buffer|S&P 500 Power Buffer|S&P 500 Ultra Buffer",
            na=False,
        )
        | df["fund_name"].str.contains(
            "FT Vest US Equity Buffer ETF|FT Vest US Equity Deep Buffer ETF",
            na=False,
        )
    )

    core = df[core_mask].drop_duplicates(subset=["ticker"]).copy()
    core = core.reset_index(drop=True)
    core["buffer_type"] = core["fund_name"].apply(get_buffer_type)
    core["buffer_pct"] = core["fund_name"].apply(get_buffer_pct)
    core = core.sort_values(["issuer", "buffer_type", "ticker"]).reset_index(drop=True)

    output_path = RAW_DIR / "fund_list_clean.csv"
    core.to_csv(output_path, index=False)

    print(f"\nClean fund list: {len(core)} funds")
    print("\nBy issuer and buffer type:")
    print(core.groupby(["issuer", "buffer_type"]).size().to_string())
    print(f"\nSaved: {output_path}")


if __name__ == "__main__":
    main()
