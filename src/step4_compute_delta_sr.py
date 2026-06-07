"""
Step 4: Compute Delta-SR per fund and replicate AQR Exhibit 6, Panel A
-----------------------------------------------------------------------
Inputs (from steps 1b, 3, 3b):
    fund_list_clean.csv          -- 57 funds with issuer + buffer_type
    monthly_returns_funds.csv    -- monthly NAV returns per fund
    monthly_returns_sp500.csv    -- S&P 500 total return (sp500_ret)
    monthly_returns_tbill.csv    -- risk-free rate (tbill_ret)

Outputs:
    delta_sr_results.csv         -- per-fund SR, SR_ref, Delta-SR, sorted
    exhibit6_panelA.png          -- the sorted bar chart (main deliverable)
    exhibit6_by_buffer.png       -- Delta-SR by buffer type (extension teaser)

Methodology (matches AQR):
    For each fund, over its exact since-inception window:
        excess_fund = fund_ret - rf
        excess_ref  = sp500_ret - rf
        SR_fund = mean(excess_fund) / std(excess_fund) * sqrt(12)
        SR_ref  = mean(excess_ref)  / std(excess_ref)  * sqrt(12)
        Delta_SR = SR_fund - SR_ref
"""

from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "raw"
OUTPUT_DIR = ROOT / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)


# ── Load data ─────────────────────────────────────────────────
fund_list = pd.read_csv(DATA_DIR / "fund_list_clean.csv")
funds = pd.read_csv(DATA_DIR / "monthly_returns_funds.csv")
sp500 = pd.read_csv(DATA_DIR / "monthly_returns_sp500.csv")
tbill = pd.read_csv(DATA_DIR / "monthly_returns_tbill.csv")

# ── Align dates to year-month periods for safe merging ───────
for df in (funds, sp500, tbill):
    df["ym"] = pd.to_datetime(df["caldt"]).dt.to_period("M")

# Benchmark + risk-free table, one row per month
mkt = sp500[["ym", "sp500_ret"]].merge(tbill[["ym", "tbill_ret"]], on="ym", how="inner")

# ── Map ticker -> issuer, buffer_type ────────────────────────
meta = fund_list.set_index("ticker")[["issuer", "buffer_type"]].to_dict("index")

# ── Compute Delta-SR per fund ─────────────────────────────────
SQRT12 = np.sqrt(12)
records = []

for ticker, g in funds.groupby("ticker"):
    g = g.merge(mkt, on="ym", how="inner").sort_values("ym")

    # need at least 24 monthly observations (AQR filter)
    if len(g) < 24:
        continue

    excess_fund = g["mret"]      - g["tbill_ret"]
    excess_ref  = g["sp500_ret"] - g["tbill_ret"]

    # annualized Sharpe ratios over the identical window
    sr_fund = excess_fund.mean() / excess_fund.std(ddof=1) * SQRT12
    sr_ref  = excess_ref.mean()  / excess_ref.std(ddof=1)  * SQRT12
    delta   = sr_fund - sr_ref

    m = meta.get(ticker, {"issuer": "Unknown", "buffer_type": "Unknown"})
    records.append({
        "ticker":      ticker,
        "issuer":      m["issuer"],
        "buffer_type": m["buffer_type"],
        "n_months":    len(g),
        "sr_fund":     round(sr_fund, 4),
        "sr_ref":      round(sr_ref, 4),
        "delta_sr":    round(delta, 4),
    })

res = pd.DataFrame(records).sort_values("delta_sr").reset_index(drop=True)
res.to_csv(OUTPUT_DIR / "delta_sr_results.csv", index=False)

# ── Headline statistics ───────────────────────────────────────
median_dsr = res["delta_sr"].median()
mean_dsr   = res["delta_sr"].mean()
pct_neg    = (res["delta_sr"] < 0).mean() * 100

print("="*58)
print("REPLICATION RESULTS — AQR Exhibit 6, Panel A")
print("="*58)
print(f"Funds analyzed:           {len(res)}")
print(f"Median Delta-SR:          {median_dsr:+.4f}   (AQR full universe: -0.07)")
print(f"Mean Delta-SR:            {mean_dsr:+.4f}")
print(f"% of funds Delta-SR < 0:  {pct_neg:.1f}%")
print()
print("By buffer type:")
by_type = (res.groupby("buffer_type")["delta_sr"]
              .agg(["count", "median", "mean"])
              .round(4)
              .sort_values("median"))
print(by_type.to_string())
print()
print("By issuer:")
by_issuer = (res.groupby("issuer")["delta_sr"]
                .agg(["count", "median", "mean"])
                .round(4))
print(by_issuer.to_string())

# ══════════════════════════════════════════════════════════════
# CHART 1 — Exhibit 6, Panel A replication (sorted bar chart)
# ══════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(11, 5.5))

x = np.arange(len(res))
colors = ["#C8441A" if v < 0 else "#1A3A5C" for v in res["delta_sr"]]
ax.bar(x, res["delta_sr"], color=colors, width=0.85, edgecolor="none")

# median line
ax.axhline(median_dsr, color="#1A3A5C", linestyle="--", linewidth=1.3,
           label=f"Median ({median_dsr:+.2f})")
ax.axhline(0, color="#333333", linewidth=0.8)

ax.set_xlim(-1, len(res))
ax.set_xlabel("Funds (sorted by $\\Delta$SR, low to high)", fontsize=10)
ax.set_ylabel("$\\Delta$SR  (Fund SR $-$ S&P 500 SR)", fontsize=10)
ax.set_title("Replication of AQR Exhibit 6, Panel A\n"
             "Difference in Since-Inception Sharpe Ratios: Buffer ETF vs. S&P 500 Total Return",
             fontsize=11, loc="left")
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
ax.legend(loc="upper left", frameon=False, fontsize=9)
ax.grid(axis="y", alpha=0.25)
ax.set_axisbelow(True)
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)

# annotation
ax.text(0.99, 0.04,
        f"n = {len(res)} funds  |  {pct_neg:.0f}% below zero  |  Innovator + FT Vest",
        transform=ax.transAxes, ha="right", va="bottom",
        fontsize=8, color="#6B7280")

plt.tight_layout()
plt.savefig(OUTPUT_DIR / "exhibit6_panelA.png", dpi=200, bbox_inches="tight")
print("\nSaved chart: exhibit6_panelA.png")

# ══════════════════════════════════════════════════════════════
# CHART 2 — Delta-SR by buffer type (extension teaser)
# ══════════════════════════════════════════════════════════════
fig2, ax2 = plt.subplots(figsize=(8, 5))

order = by_type.index.tolist()
data_by_type = [res.loc[res["buffer_type"] == t, "delta_sr"].values for t in order]

bp = ax2.boxplot(data_by_type, labels=order, patch_artist=True,
                 medianprops=dict(color="#C8441A", linewidth=2),
                 widths=0.6)
for patch in bp["boxes"]:
    patch.set_facecolor("#EFF6FF")
    patch.set_edgecolor("#1A3A5C")

ax2.axhline(0, color="#333333", linewidth=0.8)
ax2.set_ylabel("$\\Delta$SR  (Fund SR $-$ S&P 500 SR)", fontsize=10)
ax2.set_xlabel("Buffer type", fontsize=10)
ax2.set_title("$\\Delta$SR Distribution by Buffer Type\n"
              "Does deeper protection cost more in risk-adjusted terms?",
              fontsize=11, loc="left")
ax2.grid(axis="y", alpha=0.25)
ax2.set_axisbelow(True)
for spine in ["top", "right"]:
    ax2.spines[spine].set_visible(False)

plt.tight_layout()
plt.savefig(OUTPUT_DIR / "exhibit6_by_buffer.png", dpi=200, bbox_inches="tight")
print("Saved chart: exhibit6_by_buffer.png")

print("\nSaved table: delta_sr_results.csv")
print("\nDone. Main deliverable: exhibit6_panelA.png")
