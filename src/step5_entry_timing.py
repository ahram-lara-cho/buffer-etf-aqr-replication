"""
Step 5: Entry-timing extension — does ΔSR depend on WHERE in the
        outcome period an investor holds?
-----------------------------------------------------------------
This is the contribution AQR does not make. AQR computes one Sharpe
ratio per fund over ALL months. We instead split each fund's monthly
observations by position within its 12-month outcome period and ask
whether the risk-adjusted shortfall is worse for mid-period holders.

Logic (ties directly to AQR Exhibit 7):
  - Each buffer ETF resets annually on its series month (e.g. a June
    fund resets every June). The payoff diagram only holds from reset
    to reset. Early in a fresh period the structure behaves as designed;
    mid-period, after the market has moved, the effective buffer/cap an
    investor faces is distorted.
  - We label each fund-month by "months since last reset" (1..12) and
    bin into Early (1-4), Mid (5-8), Late (9-12).
  - Compute ΔSR within each bin, pooled across funds, and compare.

Inputs:
    fund_list_clean.csv
    monthly_returns_funds.csv
    monthly_returns_sp500.csv
    monthly_returns_tbill.csv

Outputs:
    entry_timing_results.csv     -- ΔSR by entry bin (overall + by buffer type)
    entry_timing_chart.png       -- bar chart of ΔSR by Early/Mid/Late
    fund_month_phase.csv         -- per fund-month phase labels (audit trail)
"""

from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "raw"
OUTPUT_DIR = ROOT / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)


# ── Load ──────────────────────────────────────────────────────
fund_list = pd.read_csv(DATA_DIR / "fund_list_clean.csv")
funds = pd.read_csv(DATA_DIR / "monthly_returns_funds.csv")
sp500 = pd.read_csv(DATA_DIR / "monthly_returns_sp500.csv")
tbill = pd.read_csv(DATA_DIR / "monthly_returns_tbill.csv")

# ── Derive reset month from ticker suffix ────────────────────
# Every ticker ends in a 3-letter month code: DAPR->APR, FJAN->JAN, BJUL->JUL
month_map = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

def reset_month_from_ticker(ticker):
    suffix = ticker[-3:].upper()
    return month_map.get(suffix, None)

fund_list["reset_month"] = fund_list["ticker"].apply(reset_month_from_ticker)

# sanity: any unmapped?
unmapped = fund_list[fund_list["reset_month"].isna()]
if len(unmapped):
    print("WARNING — could not parse reset month for:")
    print(unmapped[["ticker", "fund_name"]].to_string(index=False))

reset_lookup = fund_list.set_index("ticker")["reset_month"].to_dict()
meta = fund_list.set_index("ticker")[["issuer", "buffer_type"]].to_dict("index")

# ── Align dates ───────────────────────────────────────────────
for df in (funds, sp500, tbill):
    df["date"] = pd.to_datetime(df["caldt"])
    df["ym"]   = df["date"].dt.to_period("M")

mkt = sp500[["ym", "sp500_ret"]].merge(tbill[["ym", "tbill_ret"]], on="ym", how="inner")

# ── Label each fund-month by position in outcome period ──────
# months_since_reset = how many months have elapsed since the most
# recent reset (the series month). The reset month itself = month 1.
def months_since_reset(obs_month, reset_month):
    # obs_month, reset_month are 1..12
    # month of the reset = phase 1; the month before next reset = phase 12
    diff = (obs_month - reset_month) % 12
    return diff + 1   # 1..12

rows = []
for ticker, g in funds.groupby("ticker"):
    rm = reset_lookup.get(ticker)
    if rm is None:
        continue
    g = g.merge(mkt, on="ym", how="inner").sort_values("ym").copy()
    g["obs_month"]   = g["date"].dt.month
    g["phase"]       = g["obs_month"].apply(lambda m: months_since_reset(m, rm))
    g["phase_bin"]   = pd.cut(g["phase"], bins=[0, 4, 8, 12],
                              labels=["Early (1-4)", "Mid (5-8)", "Late (9-12)"])
    g["ticker"]      = ticker
    g["issuer"]      = meta[ticker]["issuer"]
    g["buffer_type"] = meta[ticker]["buffer_type"]
    g["excess_fund"] = g["mret"]      - g["tbill_ret"]
    g["excess_ref"]  = g["sp500_ret"] - g["tbill_ret"]
    rows.append(g)

panel = pd.concat(rows, ignore_index=True)
panel.to_csv(OUTPUT_DIR / "fund_month_phase.csv", index=False)
print(f"Built fund-month panel: {len(panel)} observations across {panel['ticker'].nunique()} funds")

# ── Compute ΔSR within each entry bin (pooled across funds) ──
SQRT12 = np.sqrt(12)

def pooled_delta_sr(sub):
    """Pooled annualized ΔSR for a set of fund-month observations."""
    ef = sub["excess_fund"]
    er = sub["excess_ref"]
    if len(sub) < 12 or ef.std(ddof=1) == 0 or er.std(ddof=1) == 0:
        return np.nan, np.nan, np.nan, len(sub)
    sr_fund = ef.mean() / ef.std(ddof=1) * SQRT12
    sr_ref  = er.mean() / er.std(ddof=1) * SQRT12
    return sr_fund, sr_ref, sr_fund - sr_ref, len(sub)

# ── Overall by phase ──────────────────────────────────────────
print("\n" + "="*60)
print("ENTRY TIMING — ΔSR BY POSITION IN OUTCOME PERIOD")
print("="*60)

overall = []
for phase in ["Early (1-4)", "Mid (5-8)", "Late (9-12)"]:
    sub = panel[panel["phase_bin"] == phase]
    srf, srr, dsr, n = pooled_delta_sr(sub)
    overall.append({"phase": phase, "n_obs": n,
                    "sr_fund": round(srf, 4), "sr_ref": round(srr, 4),
                    "delta_sr": round(dsr, 4)})

overall_df = pd.DataFrame(overall)
print("\nOverall (all 57 funds pooled):")
print(overall_df.to_string(index=False))

# ── By buffer type x phase ────────────────────────────────────
detail = []
for bt in panel["buffer_type"].unique():
    for phase in ["Early (1-4)", "Mid (5-8)", "Late (9-12)"]:
        sub = panel[(panel["buffer_type"] == bt) & (panel["phase_bin"] == phase)]
        srf, srr, dsr, n = pooled_delta_sr(sub)
        detail.append({"buffer_type": bt, "phase": phase, "n_obs": n,
                       "delta_sr": round(dsr, 4) if not np.isnan(dsr) else None})

detail_df = pd.DataFrame(detail)
print("\nBy buffer type x phase:")
pivot = detail_df.pivot(index="buffer_type", columns="phase", values="delta_sr")
pivot = pivot[["Early (1-4)", "Mid (5-8)", "Late (9-12)"]]
print(pivot.to_string())

# ── Save results ──────────────────────────────────────────────
overall_df.to_csv(OUTPUT_DIR / "entry_timing_results.csv", index=False)
detail_df.to_csv(OUTPUT_DIR / "entry_timing_by_buffer.csv", index=False)

# ══════════════════════════════════════════════════════════════
# CHART — ΔSR by entry phase
# ══════════════════════════════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

# Left: overall
phases = overall_df["phase"]
vals   = overall_df["delta_sr"]
colors = ["#C8441A" if v < 0 else "#1A3A5C" for v in vals]
ax1.bar(phases, vals, color=colors, width=0.6, edgecolor="none")
ax1.axhline(0, color="#333", linewidth=0.8)
ax1.set_ylabel("$\\Delta$SR (pooled, annualized)", fontsize=10)
ax1.set_title("Entry Timing Effect — All Funds Pooled\n"
              "Does mid-period entry produce worse risk-adjusted returns?",
              fontsize=10.5, loc="left")
ax1.grid(axis="y", alpha=0.25)
ax1.set_axisbelow(True)
for s in ["top", "right"]:
    ax1.spines[s].set_visible(False)
for i, v in enumerate(vals):
    ax1.text(i, v + (0.005 if v >= 0 else -0.005), f"{v:+.3f}",
             ha="center", va="bottom" if v >= 0 else "top", fontsize=9)

# Right: by buffer type
phase_order = ["Early (1-4)", "Mid (5-8)", "Late (9-12)"]
bt_order = ["Standard", "Power", "Deep", "Ultra"]
bt_order = [b for b in bt_order if b in pivot.index]
xpos = np.arange(len(phase_order))
width = 0.2
bt_colors = {"Standard": "#1A3A5C", "Power": "#2D6A4F",
             "Deep": "#B8860B", "Ultra": "#C8441A"}
for i, bt in enumerate(bt_order):
    yvals = [pivot.loc[bt, p] for p in phase_order]
    ax2.bar(xpos + i*width - 1.5*width, yvals, width,
            label=bt, color=bt_colors.get(bt, "#888"))
ax2.axhline(0, color="#333", linewidth=0.8)
ax2.set_xticks(xpos)
ax2.set_xticklabels(phase_order)
ax2.set_ylabel("$\\Delta$SR (pooled, annualized)", fontsize=10)
ax2.set_title("Entry Timing Effect by Buffer Type\n"
              "Deeper buffers should show stronger mid-period distortion",
              fontsize=10.5, loc="left")
ax2.legend(frameon=False, fontsize=8, ncol=2)
ax2.grid(axis="y", alpha=0.25)
ax2.set_axisbelow(True)
for s in ["top", "right"]:
    ax2.spines[s].set_visible(False)

plt.tight_layout()
plt.savefig(OUTPUT_DIR / "entry_timing_chart.png", dpi=200, bbox_inches="tight")
print("\nSaved chart: entry_timing_chart.png")
print("Saved: entry_timing_results.csv, entry_timing_by_buffer.csv, fund_month_phase.csv")
