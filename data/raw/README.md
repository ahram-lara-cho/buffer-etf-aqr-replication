# Raw data files

This folder is intentionally empty in Git.

If you have WRDS access, run:

```bash
python run_data_pipeline.py
```

That pipeline creates the four analysis inputs here:

- `fund_list_clean.csv`
- `monthly_returns_funds.csv`
- `monthly_returns_sp500.csv`
- `monthly_returns_tbill.csv`

These files are ignored by Git because they may be derived from licensed WRDS/CRSP data.
