# Buffer ETF AQR Replication and Entry-Timing Extensions

This repository contains a Python workflow for building a core Innovator / FT Vest S&P 500 buffer ETF sample from WRDS/CRSP, replicating an AQR-style Buffer ETF Sharpe-ratio comparison, and extending it with entry-timing, regime-conditional, and statistical significance analyses.

## Project structure

```text
buffer-etf-aqr-replication/
├── data/
│   ├── interim/              # generated candidate fund lists; ignored by Git
│   └── raw/                  # generated analysis CSVs; ignored by Git
├── outputs/                  # generated charts/tables/reports; ignored by Git
├── src/
│   ├── data_loader.py
│   ├── data_pipeline/
│   │   ├── 01_pull_fund_universe.py
│   │   ├── 02_clean_fund_list.py
│   │   ├── 03_pull_returns.py
│   │   └── 04_fix_benchmark_riskfree.py
│   ├── step4_compute_delta_sr.py
│   ├── step5_entry_timing.py
│   ├── step6_regime_timing.py
│   └── step7_significance.py
├── run_data_pipeline.py       # WRDS/CRSP data pull and cleaning pipeline
├── run_all.py                 # analysis pipeline using existing data/raw CSVs
├── requirements.txt
├── .gitignore
└── README.md
```

## Data policy

Raw/intermediate CSVs are intentionally ignored by Git because they may be derived from licensed WRDS/CRSP data.

The repository commits the code that generates the data, not the generated data itself.

The four analysis inputs are generated into `data/raw/`:

- `fund_list_clean.csv`
- `monthly_returns_funds.csv`
- `monthly_returns_sp500.csv`
- `monthly_returns_tbill.csv`

## Setup

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate      # macOS/Linux
# .venv\Scripts\activate       # Windows PowerShell

pip install -r requirements.txt
```

WRDS access is required only for the data pipeline.

## Option A: Run the full data pipeline from WRDS

```bash
python run_data_pipeline.py
```

This runs:

1. `src/data_pipeline/01_pull_fund_universe.py`  
   Pulls candidate Innovator / FT Vest / buffer ETF rows from WRDS CRSP SBF.

2. `src/data_pipeline/02_clean_fund_list.py`  
   Filters to core S&P 500 / US Equity buffer funds and creates `fund_list_clean.csv`.

3. `src/data_pipeline/03_pull_returns.py`  
   Pulls monthly fund returns, market return, and initial risk-free series.

4. `src/data_pipeline/04_fix_benchmark_riskfree.py`  
   Rebuilds benchmark/risk-free files using CRSP market return and Fama-French monthly factors.

## Option B: Use existing local CSVs

If you already have the four CSVs, place them manually in `data/raw/`:

```text
data/raw/fund_list_clean.csv
data/raw/monthly_returns_funds.csv
data/raw/monthly_returns_sp500.csv
data/raw/monthly_returns_tbill.csv
```

## Run the analysis

```bash
python run_all.py
```

This runs the analysis steps using the files in `data/raw/`.

### Step 4 — Delta-SR replication

Computes each fund's since-inception Sharpe ratio, compares it with the S&P 500 over the same window, and outputs sorted Delta-SR results.

Outputs:

- `outputs/delta_sr_results.csv`
- `outputs/exhibit6_panelA.png`
- `outputs/exhibit6_by_buffer.png`

### Step 5 — Entry-timing extension

Labels each fund-month by position within its annual outcome period: Early, Mid, or Late. Then computes pooled Delta-SR by entry phase.

Outputs:

- `outputs/fund_month_phase.csv`
- `outputs/entry_timing_results.csv`
- `outputs/entry_timing_by_buffer.csv`
- `outputs/entry_timing_chart.png`

### Step 6 — Regime-conditional timing

Splits fund-months into up-market and down-market regimes based on S&P 500 monthly returns, then compares relative fund performance by phase and regime.

Outputs:

- `outputs/regime_timing_results.csv`
- `outputs/regime_timing_chart.png`

### Step 7 — Significance tests

Runs formal tests for regime, phase, and buffer-depth effects. The regression uses month-clustered standard errors to account for common cross-fund shocks.

Output:

- `outputs/significance_tests.txt`

## Suggested Git workflow

```bash
git init
git add .
git commit -m "Initial buffer ETF replication workflow"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/buffer-etf-aqr-replication.git
git push -u origin main
```

Before committing, check that raw data is not staged:

```bash
git status
```

Files such as `monthly_returns_funds.csv`, `monthly_returns_sp500.csv`, `monthly_returns_tbill.csv`, and `fund_list_clean.csv` should not appear in the staged file list.
