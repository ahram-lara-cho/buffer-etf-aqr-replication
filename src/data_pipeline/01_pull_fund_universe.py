"""
Step 1: Pull buffer ETF candidate list from WRDS CRSP SBF.

Outputs:
    data/interim/candidate_funds_all.csv
    data/interim/candidate_funds_24m.csv

Notes:
    - Uses a raw DBAPI cursor through WRDS to avoid SQLAlchemy/pandas version issues.
    - CRSP SBF `et_flag` can appear as values such as 'F' rather than numeric 1,
      so the ETF filter is written defensively using text casting.
"""

from datetime import date
from pathlib import Path

import pandas as pd
import wrds

ROOT = Path(__file__).resolve().parents[2]
INTERIM_DIR = ROOT / "data" / "interim"
INTERIM_DIR.mkdir(parents=True, exist_ok=True)


def query(db, sql: str) -> pd.DataFrame:
    """Execute SQL using a raw psycopg2 cursor."""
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


ETF_FILTER = "CAST(et_flag AS TEXT) IN ('F', '1', 't', 'true', 'True')"


def main() -> None:
    db = wrds.Connection()

    try:
        print("Pulling fund summary from CRSP SBF...")
        sql_summary = f"""
            SELECT DISTINCT
                ticker,
                cusip8,
                fund_name,
                et_flag,
                index_fund_flag,
                first_offer_dt,
                end_dt
            FROM crsp.fund_summary
            WHERE {ETF_FILTER}
              AND (
                  UPPER(fund_name) LIKE '%INNOVATOR%'
                  OR UPPER(fund_name) LIKE '%FT VEST%'
                  OR UPPER(fund_name) LIKE '%FIRST TRUST VEST%'
                  OR UPPER(fund_name) LIKE '%BUFFER%'
              )
            ORDER BY fund_name
        """
        funds = query(db, sql_summary)
        funds["first_offer_dt"] = pd.to_datetime(funds["first_offer_dt"], errors="coerce")
        funds["end_dt"] = pd.to_datetime(funds["end_dt"], errors="coerce")
        print(f"  Found {len(funds)} candidate rows from fund_summary")

        print("Pulling fund names table from CRSP SBF...")
        sql_names = f"""
            SELECT DISTINCT
                a.ticker,
                a.fund_name,
                b.cusip8,
                b.et_flag,
                b.first_offer_dt
            FROM crsp.fund_names a
            LEFT JOIN crsp.fund_summary b
                ON a.crsp_fundno = b.crsp_fundno
            WHERE CAST(b.et_flag AS TEXT) IN ('F', '1', 't', 'true', 'True')
              AND (
                  UPPER(a.fund_name) LIKE '%INNOVATOR%'
                  OR UPPER(a.fund_name) LIKE '%FT VEST%'
                  OR UPPER(a.fund_name) LIKE '%FIRST TRUST VEST%'
                  OR UPPER(a.fund_name) LIKE '%BUFFER%'
              )
            ORDER BY a.fund_name
        """
        funds_names = query(db, sql_names)
        funds_names["first_offer_dt"] = pd.to_datetime(
            funds_names["first_offer_dt"], errors="coerce"
        )
        print(f"  Found {len(funds_names)} candidate rows from fund_names")

        combined = pd.concat([funds, funds_names], ignore_index=True)
        combined = combined[combined["ticker"].notna()].copy()
        combined = combined.drop_duplicates(subset=["ticker"]).reset_index(drop=True)
        print(f"\nCombined unique tickers: {len(combined)}")

        mask_innovator = combined["fund_name"].str.upper().str.contains("INNOVATOR", na=False)
        mask_ftvest = (
            combined["fund_name"].str.upper().str.contains("FT VEST", na=False)
            | combined["fund_name"].str.upper().str.contains("FIRST TRUST VEST", na=False)
        )
        filtered = combined[mask_innovator | mask_ftvest].copy()
        filtered = filtered.sort_values("fund_name").reset_index(drop=True)

        filtered["issuer"] = "unknown"
        filtered.loc[
            filtered["fund_name"].str.upper().str.contains("INNOVATOR", na=False),
            "issuer",
        ] = "Innovator"
        filtered.loc[
            filtered["fund_name"].str.upper().str.contains("FT VEST", na=False)
            | filtered["fund_name"].str.upper().str.contains("FIRST TRUST VEST", na=False),
            "issuer",
        ] = "FT Vest"

        today = pd.Timestamp(date.today())
        filtered["months_since_inception"] = (
            (today - filtered["first_offer_dt"]) / pd.Timedelta(days=30.44)
        ).round(1)
        filtered_24m = filtered[filtered["months_since_inception"] >= 24].copy()

        filtered.to_csv(INTERIM_DIR / "candidate_funds_all.csv", index=False)
        filtered_24m.to_csv(INTERIM_DIR / "candidate_funds_24m.csv", index=False)

        print(f"Innovator + FT Vest funds: {len(filtered)}")
        print(f"Funds with >= 24 months history: {len(filtered_24m)}")
        print("\nSaved:")
        print(f"  {INTERIM_DIR / 'candidate_funds_all.csv'}")
        print(f"  {INTERIM_DIR / 'candidate_funds_24m.csv'}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
