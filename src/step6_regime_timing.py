"""
Step 6: Regime-conditional entry timing — testing period-dependence
--------------------------------------------------------------------
Step 5 found early-period holding looked WORST in the full (bull-market)
sample. We argued this is period-dependent: in down markets, fresh
protection (early phase) should look BEST because the buffer actually
pays off.

This script tests that claim by splitting all fund-months into:
  - UP months   : S&P 500 total return >= 0
  - DOWN months : S&P 500 total return < 0
and re-computing the Early/Mid/Late ΔSR pattern within each regime.

Rather than mean/vol Sharpe (unstable in short down samples), we use
a cleaner regime metric: average monthly excess return of the fund
minus the reference, per phase. This isolates whether buffer funds
add or subtract value in each phase x regime cell.

Input:  fund_month_phase.csv  (from step 5)
Output: regime_timing_results.csv
        regime_timing_chart.png
"""

from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "raw"
OUTPUT_DIR = ROOT / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)


panel = pd.read_csv(OUTPUT_DIR / "fund_month_phase.csv")
panel["date"] = pd.to_datetime(panel["date"])

# ── Define regime by sign of S&P 500 monthly total return ────
panel["regime"] = np.where(panel["sp500_ret"] >= 0, "Up market", "Down market")

# relative monthly performance: fund return minus reference return
panel["rel_ret"] = panel["mret"] - panel["sp500_ret"]

phase_order = ["Early (1-4)", "Mid (5-8)", "Late (9-12)"]

# ── Mean relative return by regime x phase ───────────────────
print("="*60)
print("REGIME-CONDITIONAL ENTRY TIMING")
print("Mean monthly relative return (fund - S&P 500), in %")
print("="*60)

summary = (panel.groupby(["regime", "phase_bin"], observed=True)["rel_ret"]
           .agg(["mean", "count"])
           .reset_index())
summary["mean_pct"] = (summary["mean"] * 100).round(3)

pivot_mean = summary.pivot(index="regime", columns="phase_bin", values="mean_pct")[phase_order]
pivot_n    = summary.pivot(index="regime", columns="phase_bin", values="count")[phase_order]

print("\nMean relative return per month (%):")
print(pivot_mean.to_string())
print("\nObservation counts:")
print(pivot_n.to_string())

# ── Also annualized and by buffer type for the key contrast ──
print("\n" + "="*60)
print("DOWN MARKETS ONLY — by buffer type x phase")
print("Mean monthly relative return (%) — does fresh protection help?")
print("="*60)
down = panel[panel["regime"] == "Down market"]
down_pivot = (down.groupby(["buffer_type", "phase_bin"], observed=True)["rel_ret"]
              .mean().mul(100).round(3)
              .reset_index()
              .pivot(index="buffer_type", columns="phase_bin", values="rel_ret")[phase_order])
print(down_pivot.to_string())

summary.to_csv(OUTPUT_DIR / "regime_timing_results.csv", index=False)

# ══════════════════════════════════════════════════════════════
# CHART
# ══════════════════════════════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

# Left: Up vs Down, by phase
x = np.arange(len(phase_order))
width = 0.38
up_vals   = pivot_mean.loc["Up market"].values
down_vals = pivot_mean.loc["Down market"].values

ax1.bar(x - width/2, up_vals, width, label="Up market", color="#1A3A5C")
ax1.bar(x + width/2, down_vals, width, label="Down market", color="#C8441A")
ax1.axhline(0, color="#333", linewidth=0.8)
ax1.set_xticks(x); ax1.set_xticklabels(phase_order)
ax1.set_ylabel("Mean monthly relative return (%)", fontsize=10)
ax1.set_title("Buffer ETF vs. S&P 500 by Entry Phase and Regime\n"
              "Does fresh protection (early phase) help in down markets?",
              fontsize=10.5, loc="left")
ax1.legend(frameon=False, fontsize=9)
ax1.grid(axis="y", alpha=0.25); ax1.set_axisbelow(True)
for s in ["top", "right"]: ax1.spines[s].set_visible(False)
for i, v in enumerate(up_vals):
    ax1.text(i - width/2, v + (0.03 if v>=0 else -0.03), f"{v:+.2f}",
             ha="center", va="bottom" if v>=0 else "top", fontsize=7.5)
for i, v in enumerate(down_vals):
    ax1.text(i + width/2, v + (0.03 if v>=0 else -0.03), f"{v:+.2f}",
             ha="center", va="bottom" if v>=0 else "top", fontsize=7.5)

# Right: down markets, by buffer type x phase
bt_order = [b for b in ["Standard","Power","Deep","Ultra"] if b in down_pivot.index]
bt_colors = {"Standard":"#1A3A5C","Power":"#2D6A4F","Deep":"#B8860B","Ultra":"#C8441A"}
w = 0.2
for i, bt in enumerate(bt_order):
    yvals = [down_pivot.loc[bt, p] for p in phase_order]
    ax2.bar(x + i*w - 1.5*w, yvals, w, label=bt, color=bt_colors.get(bt,"#888"))
ax2.axhline(0, color="#333", linewidth=0.8)
ax2.set_xticks(x); ax2.set_xticklabels(phase_order)
ax2.set_ylabel("Mean monthly relative return (%)", fontsize=10)
ax2.set_title("Down Markets Only — by Buffer Type\n"
              "Deeper buffers should protect more when fresh",
              fontsize=10.5, loc="left")
ax2.legend(frameon=False, fontsize=8, ncol=2)
ax2.grid(axis="y", alpha=0.25); ax2.set_axisbelow(True)
for s in ["top", "right"]: ax2.spines[s].set_visible(False)

plt.tight_layout()
plt.savefig(OUTPUT_DIR / "regime_timing_chart.png", dpi=200, bbox_inches="tight")
print("\nSaved chart: regime_timing_chart.png")
print("Saved: regime_timing_results.csv")
