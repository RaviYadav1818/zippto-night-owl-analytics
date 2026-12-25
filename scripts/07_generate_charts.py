import json
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

ROOT = Path(__file__).resolve().parent.parent
TBL = ROOT / "reports" / "tables"
FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "figure.dpi": 180,
})

NAVY = "#1B2A4A"
TEAL = "#0E9AA7"
CORAL = "#E05A47"
AMBER = "#F2A541"
SLATE = "#6C7A89"
GREEN = "#2E8B57"

nd = pd.read_csv(TBL / "ue_night_vs_day.csv")
night_row = nd[nd["time_band"].str.startswith("Night")].iloc[0]

labels = [
    "Gross GMV\n(22% goods)",
    "Promo\nDiscount",
    "Delivery\nFee",
    "Net\nRevenue",
    "Rider\nCost",
    "Packaging\nCost",
    "Variable\nCM",
    "Night Store\nFixed Cost",
    "Total CM\nper Order",
]
gm_gross = 0.22 * night_row["avg_gmv"]
disc_hit = -0.22 * night_row["avg_discount"]
dfee = night_row["avg_delivery_fee"]
net_rev = night_row["avg_net_revenue"]
rider = -night_row["avg_rider_cost"]
pack = -night_row["avg_packaging"]
var_cm = night_row["avg_var_cm"]
fixed = -night_row["avg_fixed_store_cost"]
tot_cm = night_row["avg_total_cm"]

vals = [gm_gross, disc_hit, dfee, net_rev, rider, pack, var_cm, fixed, tot_cm]
is_total = [True, False, False, True, False, False, True, False, True]
bottoms = []
heights = []
colors = []
running = 0.0
for v, tot in zip(vals, is_total):
    if tot:
        bottoms.append(0 if v >= 0 else v)
        heights.append(abs(v))
        running = v
        colors.append(NAVY if v >= 0 else CORAL)
    else:
        if v >= 0:
            bottoms.append(running)
            heights.append(v)
            colors.append(GREEN)
        else:
            bottoms.append(running + v)
            heights.append(abs(v))
            colors.append(CORAL)
        running += v

fig, ax = plt.subplots(figsize=(10.5, 5.2))
x = np.arange(len(labels))
bars = ax.bar(x, heights, bottom=bottoms, color=colors, width=0.62, edgecolor="white", linewidth=0.8)
ax.axhline(0, color="#333333", linewidth=1.0)
for i, (b, h, v, tot) in enumerate(zip(bottoms, heights, vals, is_total)):
    y_pos = (b + h + 2.5) if v >= 0 else (b - 6.5)
    txt = f"₹{v:+.1f}" if not tot else f"₹{v:.1f}"
    if i == 0:
        txt = f"₹{v:.1f}"
    ax.text(i, y_pos, txt, ha="center", va="bottom" if v >= 0 else "top", fontsize=9, fontweight="bold", color="#222")

ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=8.5)
ax.set_ylabel("INR per Delivered Night Order")
ax.set_ylim(-40, 140)
ax.set_title("Night Order Contribution Margin Waterfall (00:00–04:00 IST, Since Launch)", fontsize=12.5, fontweight="bold", color=NAVY, pad=12)
ax.text(0.01, 0.02, "Note: Fixed night store cost = ₹2,300/store-night × 16 stores × 56 nights = ₹20.61L across 29,343 night orders (0 zero-order store-nights).", transform=ax.transAxes, fontsize=7.5, color=SLATE)
plt.tight_layout()
plt.savefig(FIG / "01_night_margin_waterfall.png")
plt.close()

city_df = pd.read_csv(TBL / "ue_by_city_time_band.csv")
cn = city_df[city_df["time_band"].str.startswith("Night")].sort_values("cm_per_ord")

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.6))
bar_colors = [CORAL if v < -20 else AMBER for v in cn["cm_per_ord"]]
ax1.barh(cn["city"], cn["cm_per_ord"], color=bar_colors, height=0.55)
ax1.axvline(0, color="#333", linewidth=1)
for i, (_, r) in enumerate(cn.iterrows()):
    ax1.text(r["cm_per_ord"] - 1.2, i, f"₹{r['cm_per_ord']:.2f}\n(₹{r['total_cm_inr']/1e5:.2f}L)", ha="right", va="center", fontsize=8.5, fontweight="bold", color="#222")
ax1.set_xlim(-76, 8)
ax1.set_xlabel("Contribution Margin per Night Order (₹)")
ax1.set_title("Night Margin per Order by City", fontsize=11.5, fontweight="bold", color=NAVY)

x2 = np.arange(len(cn))
w = 0.34
ax2.bar(x2 - w/2, cn["orders_per_store_night"], w, label="Actual orders/store-night", color=TEAL)
ax2.bar(x2 + w/2, cn["breakeven_orders_per_sn"], w, label="Break-even needed", color=NAVY, alpha=0.85)
for i, (_, r) in enumerate(cn.iterrows()):
    ax2.text(i - w/2, r["orders_per_store_night"] + 0.9, f"{r['orders_per_store_night']:.1f}", ha="center", fontsize=8, fontweight="bold")
    ax2.text(i + w/2, r["breakeven_orders_per_sn"] + 0.9, f"{r['breakeven_orders_per_sn']:.1f}", ha="center", fontsize=8, fontweight="bold")
ax2.set_xticks(x2)
ax2.set_xticklabels(cn["city"])
ax2.set_ylim(0, 60)
ax2.set_ylabel("Orders per Store-Night")
ax2.set_title("Volume vs. Break-Even Threshold", fontsize=11.5, fontweight="bold", color=NAVY)
ax2.legend(frameon=False, fontsize=8.5)
fig.suptitle("Gurugram & Hyderabad Drive 84% of Night Losses Due to Low Volume per Store", fontsize=12.5, fontweight="bold", color=NAVY, y=1.01)
plt.tight_layout()
plt.savefig(FIG / "02_city_margin_breakeven.png", bbox_inches="tight")
plt.close()

hb = pd.read_csv(TBL / "ue_by_hour_band.csv")
fig, ax = plt.subplots(figsize=(10.5, 4.7))
hb_colors = [GREEN if v > 0 else CORAL for v in hb["cm_per_ord_equal_hr"]]
bars = ax.bar(hb["hour_band"], hb["cm_per_ord_equal_hr"], color=hb_colors, width=0.62)
ax.axhline(0, color="#333", linewidth=1)
for i, r in hb.iterrows():
    v = r["cm_per_ord_equal_hr"]
    ax.text(i, v + (3 if v >= 0 else -4), f"₹{v:.1f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8.2, fontweight="bold")
ax.set_ylabel("Contribution Margin per Order (₹)")
ax.set_ylim(-150, 125)
ax.tick_params(axis="x", rotation=20)
ax.set_title("Contribution Margin per Order by Hour Band (Equal-Hour Fixed Night Store Cost)", fontsize=12, fontweight="bold", color=NAVY)
ax.text(0.01, 0.02, "Night fixed cost (₹2,300/store-night) split equally across the 4 night hours (₹575/store-hour) to show marginal hour profitability.", transform=ax.transAxes, fontsize=7.5, color=SLATE)
plt.tight_layout()
plt.savefig(FIG / "03_hour_band_margin.png")
plt.close()

wk = pd.read_csv(TBL / "exp_weekly_novelty.csv")
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.7))

ax1.axhline(0, color="#333", linewidth=1, linestyle="--")
ax1.fill_between(wk["launch_week"], wk["ci95_lo_pct"], wk["ci95_hi_pct"], color=TEAL, alpha=0.18, label="95% CI")
ax1.plot(wk["launch_week"], wk["lift_pct"], marker="o", color=TEAL, linewidth=2.4, markersize=7, label="Weekly lift %")
z = np.polyfit(wk["launch_week"], wk["lift_pct"], 1)
ax1.plot(wk["launch_week"], np.polyval(z, wk["launch_week"]), color=CORAL, linestyle=":", linewidth=1.8, label=f"Linear trend ({z[0]:+.2f} pp/wk, p=0.002)")
for _, r in wk.iterrows():
    ax1.text(r["launch_week"], r["lift_pct"] + 2.3, f"{r['lift_pct']:.1f}%", ha="center", fontsize=8, fontweight="bold", color=NAVY)
ax1.set_xlabel("Launch Week (1 = Sep 28, 8 = Nov 16)")
ax1.set_ylabel("Night Orders/User Lift vs. Control (%)")
ax1.set_xticks(wk["launch_week"])
ax1.set_ylim(-14, 52)
ax1.set_title("Order Lift Decays to 0% by Week 8 (Novelty Effect)", fontsize=11, fontweight="bold", color=NAVY)
ax1.legend(frameon=False, fontsize=8, loc="upper right")

ax2.axhline(0, color="#333", linewidth=1, linestyle="--")
ax2.bar(wk["launch_week"], wk["var_cm_diff_per_u"], color=CORAL, width=0.58, alpha=0.9)
for _, r in wk.iterrows():
    ax2.text(r["launch_week"], r["var_cm_diff_per_u"] - 0.08, f"₹{r['var_cm_diff_per_u']:.2f}", ha="center", va="top", fontsize=8, fontweight="bold", color="#222")
ax2.set_xlabel("Launch Week (1 = Sep 28, 8 = Nov 16)")
ax2.set_ylabel("Variable CM Diff / Assigned User (₹)")
ax2.set_xticks(wk["launch_week"])
ax2.set_ylim(-2.7, 0.35)
ax2.set_title("Yet Margin Loss Deepens Every Week", fontsize=11, fontweight="bold", color=NAVY)

fig.suptitle("Free-Delivery Experiment: Order Lift Vanishes, Margin Erosion Persists", fontsize=12.5, fontweight="bold", color=NAVY, y=1.01)
plt.tight_layout()
plt.savefig(FIG / "04_experiment_novelty_margin.png", bbox_inches="tight")
plt.close()

fc = pd.read_csv(TBL / "bonus_forecast_daily.csv")
fc["dt"] = pd.to_datetime(fc["order_date_ist"])
act = fc[fc["type"] == "actual"]
prd = fc[fc["type"] == "forecast"]

fig, ax = plt.subplots(figsize=(11, 4.6))
ax.plot(act["dt"], act["orders"], color=NAVY, linewidth=1.6, label="Actual daily night orders (Weeks 9–16)")
ax.plot(prd["dt"], prd["forecast_orders"], color=TEAL, linewidth=2.0, linestyle="--", label="Forecast (Log-trend + DOW)")
ax.fill_between(prd["dt"], prd["pi95_lo"], prd["pi95_hi"], color=TEAL, alpha=0.2, label="95% prediction interval")
ax.axhline(16 * 47.2, color=CORAL, linestyle=":", linewidth=1.6, label="Network break-even (~755 orders/night)")
ax.axvline(act["dt"].max(), color=SLATE, linestyle="-", linewidth=1, alpha=0.6)
ax.set_ylabel("Night Orders per Day (All 4 Cities)")
ax.set_title("4-Week Night Demand Forecast (Weeks 17–20: Nov 23 – Dec 20, 2026)", fontsize=12, fontweight="bold", color=NAVY)
ax.legend(frameon=False, fontsize=8.5, loc="upper right")
plt.tight_layout()
plt.savefig(FIG / "05_bonus_forecast.png")
plt.close()

print("Saved 5 charts to", FIG)
