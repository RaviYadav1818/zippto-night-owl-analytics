import json
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data" / "clean"
OUT_DIR = ROOT / "reports" / "tables"
OUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(CLEAN_DIR / "clean_delivered.parquet")
sn = pd.read_parquet(CLEAN_DIR / "store_nights.parquet")
with open(ROOT / "cost_sheet.json") as f:
    cs = json.load(f)

GM = cs["gross_margin_on_goods"]
PACK = cs["packaging_cost_per_order"]
STORE_COST_PER_NIGHT = cs["night_store_cost_per_store_per_night_inr"]

post = df[df["since_launch"]].copy()
post["gross_margin_goods"] = GM * (post["gmv"] - post["discount"])
post["net_revenue"] = post["gross_margin_goods"] + post["delivery_fee"]
post["var_cm"] = post["net_revenue"] - post["rider_cost_per_order"] - post["packaging_cost"]

post["net_rev_refund_gm"] = GM * (post["gmv"] - post["refund_amount"] - post["discount"]) + post["delivery_fee"]
post["var_cm_refund_gm"] = post["net_rev_refund_gm"] - post["rider_cost_per_order"] - post["packaging_cost"]

pre = df[~df["since_launch"]].copy()
pre["net_revenue"] = GM * (pre["gmv"] - pre["discount"]) + pre["delivery_fee"]
pre["var_cm"] = pre["net_revenue"] - pre["rider_cost_per_order"] - pre["packaging_cost"]

print("=" * 70)
print("M2: UNIT ECONOMICS & CONTRIBUTION MARGIN WATERFALL (SINCE LAUNCH)")
print("=" * 70)

print("\n--- Pre-Launch Baseline (Weeks 1-8, Day only) ---")
print(f"Orders: {len(pre):,}, AOV: {pre['gmv'].mean():.2f}, Net Rev/ord: {pre['net_revenue'].mean():.2f}, Rider/ord: {pre['rider_cost_per_order'].mean():.2f}, Pack: {PACK:.2f}, CM/ord: {pre['var_cm'].mean():.2f}, Total CM: {pre['var_cm'].sum():,.0f}")

total_fixed_night = sn["night_store_cost"].sum()
rows = []
for band in ["Night (00-04)", "Day (04-24)"]:
    sub = post[post["time_band"] == band]
    n = len(sub)
    fixed = total_fixed_night if band.startswith("Night") else 0.0
    cm_total = sub["var_cm"].sum() - fixed
    rows.append({
        "time_band": band,
        "orders": n,
        "avg_gmv": round(sub["gmv"].mean(), 2),
        "avg_discount": round(sub["discount"].mean(), 2),
        "avg_gm_on_net_goods": round(sub["gross_margin_goods"].mean(), 2),
        "avg_delivery_fee": round(sub["delivery_fee"].mean(), 2),
        "avg_net_revenue": round(sub["net_revenue"].mean(), 2),
        "avg_rider_cost": round(sub["rider_cost_per_order"].mean(), 2),
        "avg_packaging": round(sub["packaging_cost"].mean(), 2),
        "avg_var_cm": round(sub["var_cm"].mean(), 2),
        "avg_fixed_store_cost": round(fixed / n, 2),
        "avg_total_cm": round(cm_total / n, 2),
        "total_cm_inr": round(cm_total, 2),
        "avg_cm_if_refund_gm": round((sub["var_cm_refund_gm"].sum() - fixed) / n, 2),
        "avg_cm_if_full_refund_hit": round((sub["var_cm"].sum() - sub["refund_amount"].sum() - fixed) / n, 2),
    })
wf_nd = pd.DataFrame(rows)
print("\n--- Night vs Day Margin Waterfall ---")
print(wf_nd.to_string(index=False))
wf_nd.to_csv(OUT_DIR / "ue_night_vs_day.csv", index=False)

def hour_band(h):
    if h == 0: return "00:00–01:00"
    if h == 1: return "01:00–02:00"
    if h == 2: return "02:00–03:00"
    if h == 3: return "03:00–04:00"
    if 4 <= h < 6: return "04:00–06:00"
    if 6 <= h < 12: return "06:00–12:00"
    if 12 <= h < 18: return "12:00–18:00"
    if 18 <= h < 22: return "18:00–22:00"
    return "22:00–24:00"

post["hour_band"] = post["order_hour_ist"].map(hour_band)
hb_order = ["00:00–01:00", "01:00–02:00", "02:00–03:00", "03:00–04:00", "04:00–06:00", "06:00–12:00", "12:00–18:00", "18:00–22:00", "22:00–24:00"]
hb_rows = []
total_night_orders = int(post["is_night"].sum())
for hb in hb_order:
    sub = post[post["hour_band"] == hb]
    if len(sub) == 0:
        continue
    n = len(sub)
    is_n = hb in hb_order[:4]
    fixed_order_share = total_fixed_night * (n / total_night_orders) if is_n else 0.0
    fixed_equal_hr = total_fixed_night / 4.0 if is_n else 0.0
    hb_rows.append({
        "hour_band": hb,
        "orders": n,
        "avg_gmv": round(sub["gmv"].mean(), 2),
        "avg_discount": round(sub["discount"].mean(), 2),
        "avg_deliv_fee": round(sub["delivery_fee"].mean(), 2),
        "avg_net_rev": round(sub["net_revenue"].mean(), 2),
        "avg_rider": round(sub["rider_cost_per_order"].mean(), 2),
        "avg_pack": round(sub["packaging_cost"].mean(), 2),
        "var_cm_per_ord": round(sub["var_cm"].mean(), 2),
        "fixed_per_ord_pro_rata": round(fixed_order_share / n, 2),
        "cm_per_ord_pro_rata": round((sub["var_cm"].sum() - fixed_order_share) / n, 2),
        "fixed_per_ord_equal_hr": round(fixed_equal_hr / n, 2),
        "cm_per_ord_equal_hr": round((sub["var_cm"].sum() - fixed_equal_hr) / n, 2),
        "on_time_pct": round(sub["on_time"].mean() * 100, 1),
    })
wf_hb = pd.DataFrame(hb_rows)
print("\n--- By Hour Band ---")
print(wf_hb.to_string(index=False))
wf_hb.to_csv(OUT_DIR / "ue_by_hour_band.csv", index=False)

sn_city = sn.groupby("city", as_index=False)["night_store_cost"].sum().rename(columns={"city": "city_clean", "night_store_cost": "fixed_store_cost"})
city_rows = []
for city in sorted(post["city_clean"].unique()):
    for band in ["Night (00-04)", "Day (04-24)"]:
        sub = post[(post["city_clean"] == city) & (post["time_band"] == band)]
        n = len(sub)
        fixed = float(sn_city.loc[sn_city["city_clean"] == city, "fixed_store_cost"].iloc[0]) if band.startswith("Night") else 0.0
        var_cm_sum = sub["var_cm"].sum()
        tot_cm = var_cm_sum - fixed
        avg_var_cm = sub["var_cm"].mean()
        be_orders = (STORE_COST_PER_NIGHT / avg_var_cm) if (band.startswith("Night") and avg_var_cm > 0) else np.nan
        actual_ord_per_sn = n / 224.0 if band.startswith("Night") else np.nan
        city_rows.append({
            "city": city,
            "time_band": band,
            "orders": n,
            "avg_gmv": round(sub["gmv"].mean(), 2),
            "avg_discount": round(sub["discount"].mean(), 2),
            "avg_deliv_fee": round(sub["delivery_fee"].mean(), 2),
            "avg_net_rev": round(sub["net_revenue"].mean(), 2),
            "avg_rider": round(sub["rider_cost_per_order"].mean(), 2),
            "avg_pack": round(sub["packaging_cost"].mean(), 2),
            "var_cm_per_ord": round(avg_var_cm, 2),
            "fixed_per_ord": round(fixed / n, 2),
            "cm_per_ord": round(tot_cm / n, 2),
            "total_cm_inr": round(tot_cm, 2),
            "orders_per_store_night": round(actual_ord_per_sn, 1) if pd.notna(actual_ord_per_sn) else None,
            "breakeven_orders_per_sn": round(be_orders, 1) if pd.notna(be_orders) else None,
            "on_time_pct": round(sub["on_time"].mean() * 100, 1),
        })
wf_city = pd.DataFrame(city_rows)
print("\n--- By City x Time Band ---")
print(wf_city.to_string(index=False))
wf_city.to_csv(OUT_DIR / "ue_by_city_time_band.csv", index=False)

print("\n--- Night Orders: City x Experiment Group (Variable Margin & Fixed Allocation) ---")
ce = (
    post[post["is_night"]]
    .groupby(["city_clean", "experiment_group"], as_index=False)
    .agg(
        orders=("order_id", "count"),
        avg_gmv=("gmv", "mean"),
        avg_discount=("discount", "mean"),
        avg_deliv_fee=("delivery_fee", "mean"),
        avg_net_rev=("net_revenue", "mean"),
        avg_var_cm=("var_cm", "mean"),
        on_time_pct=("on_time", lambda s: s.mean() * 100),
    )
)
print(ce.round(2).to_string(index=False))

st_agg = (
    post[post["is_night"]]
    .groupby(["store_id", "city_clean"], as_index=False)
    .agg(
        night_orders=("order_id", "count"),
        avg_gmv=("gmv", "mean"),
        var_cm_total=("var_cm", "sum"),
        var_cm_per_ord=("var_cm", "mean"),
        on_time_pct=("on_time", lambda s: s.mean() * 100),
    )
)
sn_store = sn.groupby("store_id", as_index=False)["night_store_cost"].sum()
st_agg = st_agg.merge(sn_store, on="store_id", how="left")
st_agg["total_cm"] = st_agg["var_cm_total"] - st_agg["night_store_cost"]
st_agg["cm_per_ord"] = st_agg["total_cm"] / st_agg["night_orders"]
st_agg["orders_per_night"] = st_agg["night_orders"] / 56.0
st_agg = st_agg.sort_values("cm_per_ord", ascending=False)
print("\n--- Store-level Night Economics (all 16 night-enabled stores) ---")
print(st_agg.round(2).to_string(index=False))
st_agg.to_csv(OUT_DIR / "ue_by_store_night.csv", index=False)

wk = (
    post[post["is_night"]]
    .groupby("week_num", as_index=False)
    .agg(
        night_orders=("order_id", "count"),
        avg_gmv=("gmv", "mean"),
        avg_discount=("discount", "mean"),
        avg_deliv_fee=("delivery_fee", "mean"),
        var_cm_total=("var_cm", "sum"),
        var_cm_per_ord=("var_cm", "mean"),
        on_time_pct=("on_time", lambda s: s.mean() * 100),
        refund_rate_pct=("refund_amount", lambda s: 0.0),
    )
)
wk_ref = post[post["is_night"]].groupby("week_num", as_index=False).agg(g=("gmv", "sum"), r=("refund_amount", "sum"))
wk["refund_rate_pct"] = (wk_ref["r"] / wk_ref["g"]) * 100
wk["fixed_store_cost"] = 16 * 7 * STORE_COST_PER_NIGHT
wk["total_cm"] = wk["var_cm_total"] - wk["fixed_store_cost"]
wk["cm_per_ord"] = wk["total_cm"] / wk["night_orders"]
print("\n--- Night Weekly Trend (Weeks 9–16) ---")
print(wk.round(2).to_string(index=False))
wk.to_csv(OUT_DIR / "ue_night_weekly.csv", index=False)

ch = (
    post[post["is_night"]]
    .groupby(["city_clean", "hour_band"], as_index=False)
    .agg(
        orders=("order_id", "count"),
        avg_gmv=("gmv", "mean"),
        var_cm_per_ord=("var_cm", "mean"),
        on_time_pct=("on_time", lambda s: s.mean() * 100),
    )
)
print("\n--- Night Orders: City x Hour Band ---")
print(ch.round(2).to_string(index=False))
ch.to_csv(OUT_DIR / "ue_night_city_hour.csv", index=False)

night = post[post["is_night"]]
overall_var_cm = night["var_cm"].mean()
overall_cm = (night["var_cm"].sum() - total_fixed_night) / len(night)
print("\n--- Break-even Levers (Overall Night) ---")
print(f"Current night avg GMV: INR {night['gmv'].mean():.2f}")
print(f"Current night variable CM/order: INR {overall_var_cm:.2f}")
print(f"Current night fixed store cost/order: INR {total_fixed_night / len(night):.2f}")
print(f"Current night TOTAL CM/order: INR {overall_cm:.2f} (Total 8-wk night CM: INR {night['var_cm'].sum() - total_fixed_night:,.0f})")
print(f"Current avg orders/store-night: {len(night)/896:.1f}")
print(f"Break-even orders/store-night (at current var CM): {STORE_COST_PER_NIGHT/overall_var_cm:.1f}x? -> {STORE_COST_PER_NIGHT/overall_var_cm:.1f} orders/store-night")
print(f"Required extra net revenue/order to break even (at current volume): INR {-overall_cm:.2f}")
print(f"Equivalent extra GMV/order at 22% margin: INR {-overall_cm/GM:.2f} (target AOV ~ INR {night['gmv'].mean() + (-overall_cm/GM):.2f})")

print("\n--- Promo Code Usage Since Launch ---")
print(post.groupby(["time_band", post["promo_code"].fillna("NONE")]).agg(
    orders=("order_id", "count"),
    avg_gmv=("gmv", "mean"),
    avg_discount=("discount", "mean"),
    var_cm_per_ord=("var_cm", "mean"),
).round(2).to_string())

print("\n--- Delivery Fee Distribution (Since Launch) ---")
print(pd.crosstab([post["time_band"], post["experiment_group"]], post["delivery_fee"]))
