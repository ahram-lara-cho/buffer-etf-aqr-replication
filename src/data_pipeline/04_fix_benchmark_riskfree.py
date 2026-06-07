"""
Step 4: Fix benchmark and risk-free files.

Input:
    data/raw/monthly_returns_funds.csv

Outputs, overwritten:
    data/raw/monthly_returns_sp500.csv
    data/raw/monthly_returns_tbill.csv

Motivation:
    - CRSP Treasury fields can be awkward/stale depending on WRDS table setup.
    - This script uses FF monthly factors for the risk-free rate and fills market
      total-return gaps with the Fama-French reconstructed market return.
"""

from pathlib import Path

import pandas as pd
import wrds

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"


def query(db, sql: str) -> pd.DataFrame:
    raw_conn = db.engine.raw_connection()
    try:
        cursor = raw_conn.cursor()
        cursor.execute(sql)
        cols = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        cursor.close()
        return pd.DataFrame(rows, columns=cols)
    finally:
        raw_conn.close()


def main() -> None:
    funds_path = RAW_DIR / "monthly_returns_funds.csv"
    if not funds_path.exists():
        raise FileNotFoundError(
            f"Missing {funds_path}. Run src/data_pipeline/03_pull_returns.py first."
        )

    db = wrds.Connection()
    try:
        funds = pd.read_csv(funds_path)
        funds["caldt"] = pd.to_datetime(funds["caldt"])
        fund_max = funds["caldt"].max()
        print(f"Fund data runs through: {fund_max.date()}")

        print("\nPulling market total return from crsp.msi...")
        sql_sp500 = """
            SELECT
                date AS caldt,
                vwretd AS mkt_tr,
                sprtrn AS sp500_pr
            FROM crsp.msi
            WHERE date >= '2017-01-01'
            ORDER BY date
        """
        sp500 = query(db, sql_sp500)
        sp500["caldt"] = pd.to_datetime(sp500["caldt"], errors="coerce")
        print(f"  crsp.msi rows: {len(sp500)}, ends {sp500['caldt'].max().date()}")

        print("\nPulling Fama-French monthly factors...")
        sql_ff = """
            SELECT
                dateff AS caldt,
                mktrf,
                rf
            FROM ff.factors_monthly
            WHERE dateff >= '2017-01-01'
            ORDER BY dateff
        """
        ff = query(db, sql_ff)
        ff["caldt"] = pd.to_datetime(ff["caldt"], errors="coerce")
        ff["mkt_tr_ff"] = ff["mktrf"] + ff["rf"]
        print(f"  ff.factors_monthly rows: {len(ff)}, ends {ff['caldt'].max().date()}")

        funds["ym"] = funds["caldt"].dt.to_period("M")
        sp500["ym"] = sp500["caldt"].dt.to_period("M")
        ff["ym"] = ff["caldt"].dt.to_period("M")

        bench = ff[["ym", "rf", "mkt_tr_ff"]].copy()
        bench = bench.merge(sp500[["ym", "mkt_tr", "sp500_pr"]], on="ym", how="left")
        bench["sp500_ret"] = bench["mkt_tr"].fillna(bench["mkt_tr_ff"])

        sp500_out = bench[["ym", "sp500_ret", "sp500_pr"]].copy()
        sp500_out["caldt"] = sp500_out["ym"].dt.to_timestamp("M")
        sp500_out = sp500_out[["caldt", "sp500_ret", "sp500_pr"]].dropna(subset=["sp500_ret"])
        sp500_out.to_csv(RAW_DIR / "monthly_returns_sp500.csv", index=False)

        tbill_out = bench[["ym", "rf"]].copy()
        tbill_out["caldt"] = tbill_out["ym"].dt.to_timestamp("M")
        tbill_out = tbill_out[["caldt", "rf"]].rename(columns={"rf": "tbill_ret"})
        tbill_out = tbill_out.dropna(subset=["tbill_ret"])
        tbill_out.to_csv(RAW_DIR / "monthly_returns_tbill.csv", index=False)

        print("\nFixed files saved:")
        print(f"  {RAW_DIR / 'monthly_returns_sp500.csv'}: {len(sp500_out)} rows")
        print(f"  {RAW_DIR / 'monthly_returns_tbill.csv'}: {len(tbill_out)} rows")

        if sp500_out["caldt"].max() >= fund_max and tbill_out["caldt"].max() >= fund_max:
            print("\n✓ Benchmark and risk-free cover the full fund period.")
        else:
            print("\n⚠ Benchmark/risk-free still end before fund data. Check FF update lag.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
