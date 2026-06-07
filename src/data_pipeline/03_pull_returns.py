"""
Step 3: Pull monthly returns from CRSP SBF.

Input:
    data/raw/fund_list_clean.csv

Outputs:
    data/raw/monthly_returns_funds.csv
    data/raw/monthly_returns_sp500.csv
    data/raw/monthly_returns_tbill.csv
    outputs/fund_coverage_summary.csv

Note:
    Step 4 in the data pipeline can overwrite the benchmark/risk-free files
    with corrected, fresher CRSP/FF series.
"""

from pathlib import Path

import pandas as pd
import wrds

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
OUTPUT_DIR = ROOT / "outputs"
RAW_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def query(db, sql: str) -> pd.DataFrame:
    """Execute SQL using the underlying psycopg2 connection directly."""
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


def sql_list(values) -> str:
    """Return a safely quoted SQL IN-list for ticker/CUSIP strings."""
    clean = [str(v).replace("'", "''") for v in values if pd.notna(v)]
    return "', '".join(clean)


def main() -> None:
    fund_list_path = RAW_DIR / "fund_list_clean.csv"
    if not fund_list_path.exists():
        raise FileNotFoundError(
            f"Missing {fund_list_path}. Run src/data_pipeline/02_clean_fund_list.py first."
        )

    db = wrds.Connection()
    try:
        funds = pd.read_csv(fund_list_path)
        print(f"Loaded {len(funds)} clean funds from {fund_list_path}")

        tickers = funds["ticker"].dropna().unique().tolist()
        cusips = funds["cusip8"].dropna().unique().tolist()
        ticker_list = sql_list(tickers)
        cusip_list = sql_list(cusips)

        print("\nPulling monthly fund returns from CRSP SBF...")
        sql_returns = f"""
            SELECT
                a.caldt,
                b.ticker,
                b.cusip8,
                b.fund_name,
                a.mret,
                a.mtna,
                a.mnav
            FROM crsp.monthly_tna_ret_nav a
            INNER JOIN crsp.fund_summary b
                ON a.crsp_fundno = b.crsp_fundno
            WHERE CAST(b.et_flag AS TEXT) IN ('F', '1', 't', 'true', 'True')
              AND (
                  b.ticker IN ('{ticker_list}')
                  OR b.cusip8 IN ('{cusip_list}')
              )
              AND a.caldt >= '2017-01-01'
            ORDER BY b.ticker, a.caldt
        """
        returns = query(db, sql_returns)
        returns["caldt"] = pd.to_datetime(returns["caldt"], errors="coerce")
        print(f"  Rows returned : {len(returns)}")
        print(f"  Unique funds  : {returns['ticker'].nunique()}")
        print(f"  Date range    : {returns['caldt'].min()} to {returns['caldt'].max()}")

        print("\nPulling market return from CRSP Indices...")
        sql_sp500 = """
            SELECT
                date AS caldt,
                vwretd AS sp500_ret
            FROM crsp.msi
            WHERE date >= '2017-01-01'
            ORDER BY date
        """
        sp500 = query(db, sql_sp500)
        sp500["caldt"] = pd.to_datetime(sp500["caldt"], errors="coerce")
        print(f"  Rows: {len(sp500)}")
        print(f"  Date range: {sp500['caldt'].min()} to {sp500['caldt'].max()}")

        print("\nPulling T-bill return from CRSP Treasury...")
        sql_tbill = """
            SELECT
                caldt,
                t90ret AS tbill_ret
            FROM crsp.tfz_mth
            WHERE caldt >= '2017-01-01'
            ORDER BY caldt
        """
        tbill = query(db, sql_tbill)
        tbill["caldt"] = pd.to_datetime(tbill["caldt"], errors="coerce")
        print(f"  Rows: {len(tbill)}")
        print(f"  Date range: {tbill['caldt'].min()} to {tbill['caldt'].max()}")

        returns_clean = returns.dropna(subset=["mret"]).copy()
        sp500_clean = sp500.dropna(subset=["sp500_ret"]).copy()
        tbill_clean = tbill.dropna(subset=["tbill_ret"]).copy()

        returns_clean.to_csv(RAW_DIR / "monthly_returns_funds.csv", index=False)
        sp500_clean.to_csv(RAW_DIR / "monthly_returns_sp500.csv", index=False)
        tbill_clean.to_csv(RAW_DIR / "monthly_returns_tbill.csv", index=False)

        coverage = (
            returns_clean.groupby("ticker")
            .agg(
                first_date=("caldt", "min"),
                last_date=("caldt", "max"),
                n_months=("mret", "count"),
                fund_name=("fund_name", "first"),
            )
            .reset_index()
            .sort_values("n_months", ascending=False)
        )
        coverage.to_csv(OUTPUT_DIR / "fund_coverage_summary.csv", index=False)

        print("\nFiles saved:")
        print(f"  {RAW_DIR / 'monthly_returns_funds.csv'}")
        print(f"  {RAW_DIR / 'monthly_returns_sp500.csv'}")
        print(f"  {RAW_DIR / 'monthly_returns_tbill.csv'}")
        print(f"  {OUTPUT_DIR / 'fund_coverage_summary.csv'}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
