import json
from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data" / "clean"
OUT_DIR = ROOT / "reports" / "tables"
OUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(CLEAN_DIR / "clean_delivered.parquet")
customers = pd.read_csv(ROOT / "customers.csv")
exp = pd.read_csv(ROOT / "experiment_assignment.csv")
with open(ROOT / "cost_sheet.json") as f:
    cs = json.load(f)

GM = cs["gross_margin_on_goods"]
df["net_revenue"] = GM * (df["gmv"] - df["discount"]) + df["delivery_fee"]
df["var_cm"] = df["net_revenue"] - df["rider_cost_per_order"] - df["packaging_cost"]

users = exp.merge(customers, on="customer_id", how="left")
users["signup_date"] = pd.to_datetime(users["signup_date"])
users["tenure_days_at_launch"] = (pd.Timestamp("2026-09-28") - users["signup_date"]).dt.days

pre_u = (
    df[~df["since_launch"]]
    .groupby("customer_id", as_index=False)
    .agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
        pre_discount=("discount", "sum"),
        pre_var_cm=("var_cm", "sum"),
    )
)
post_night_u = (
    df[df["since_launch"] & df["is_night"]]
    .groupby("customer_id", as_index=False)
    .agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_gmv=("net_gmv", "sum"),
        night_net_rev=("net_revenue", "sum"),
        night_var_cm=("var_cm", "sum"),
        night_discount=("discount", "sum"),
        night_deliv_fee=("delivery_fee", "sum"),
    )
)
post_day_u = (
    df[df["since_launch"] & (~df["is_night"])]
    .groupby("customer_id", as_index=False)
    .agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
        day_var_cm=("var_cm", "sum"),
    )
)

u = users.merge(pre_u, on="customer_id", how="left").merge(post_night_u, on="customer_id", how="left").merge(post_day_u, on="customer_id", how="left")
fill_cols = ["pre_orders", "pre_gmv", "pre_discount", "pre_var_cm", "night_orders", "night_gmv", "night_net_gmv", "night_net_rev", "night_var_cm", "night_discount", "night_deliv_fee", "day_orders", "day_gmv", "day_var_cm"]
u[fill_cols] = u[fill_cols].fillna(0.0)
u["night_converted"] = (u["night_orders"] >= 1).astype(int)
u["total_post_orders"] = u["night_orders"] + u["day_orders"]
u["total_post_var_cm"] = u["night_var_cm"] + u["day_var_cm"]
u["total_post_gmv"] = u["night_gmv"] + u["day_gmv"]

t = u[u["experiment_group"] == "free_delivery"]
c = u[u["experiment_group"] == "control"]

print("=" * 70)
print("M4: FREE-DELIVERY EXPERIMENT READOUT (INTENT-TO-TREAT)")
print("=" * 70)

n_t, n_c = len(t), len(c)
chi2_srm, p_srm = stats.chisquare([n_t, n_c], f_exp=[(n_t + n_c) / 2, (n_t + n_c) / 2])
print("\n--- 1. Randomisation & SRM Check ---")
print(f"free_delivery: {n_t:,} ({n_t/(n_t+n_c)*100:.2f}%), control: {n_c:,} ({n_c/(n_t+n_c)*100:.2f}%), total: {n_t+n_c:,}")
print(f"SRM Chi-square: {chi2_srm:.4f}, p-value: {p_srm:.4f} -> {'PASS (no SRM)' if p_srm > 0.01 else 'FAIL (SRM detected!)'}")

print("\n--- 2. Pre-Launch Balance Checks ---")
bal_rows = []
for col in ["tenure_days_at_launch", "pre_orders", "pre_gmv", "pre_discount", "pre_var_cm"]:
    mt, mc = t[col].mean(), c[col].mean()
    st, sc = t[col].std(ddof=1), c[col].std(ddof=1)
    smd = (mt - mc) / np.sqrt((st**2 + sc**2) / 2)
    t_stat, p_val = stats.ttest_ind(t[col], c[col], equal_var=False)
    bal_rows.append({"covariate": col, "free_delivery": round(mt, 4), "control": round(mc, 4), "diff": round(mt - mc, 4), "SMD": round(smd, 4), "p_value": round(p_val, 4)})
print(pd.DataFrame(bal_rows).to_string(index=False))

city_ct = pd.crosstab(u["city"], u["experiment_group"])
chi2_city, p_city, _, _ = stats.chi2_contingency(city_ct)
print(f"\nCity mix balance chi2={chi2_city:.4f}, p={p_city:.4f}")
print((city_ct.div(city_ct.sum(axis=0), axis=1) * 100).round(2).to_string())

night_post = df[df["since_launch"] & df["is_night"]]
print("\n--- 3. Compliance Check (Night Delivery Fee by Group) ---")
print(pd.crosstab(night_post["experiment_group"], night_post["delivery_fee"], margins=True))

def compare_means(name, s_t, s_c, unit="user"):
    mt, mc = s_t.mean(), s_c.mean()
    vt, vc = s_t.var(ddof=1), s_c.var(ddof=1)
    nt, nc = len(s_t), len(s_c)
    diff = mt - mc
    se = np.sqrt(vt / nt + vc / nc)
    df_w = (vt / nt + vc / nc) ** 2 / ((vt / nt) ** 2 / (nt - 1) + (vc / nc) ** 2 / (nc - 1))
    tcrit = stats.t.ppf(0.975, df_w)
    ci_lo, ci_hi = diff - tcrit * se, diff + tcrit * se
    t_stat, p_val = stats.ttest_ind(s_t, s_c, equal_var=False)
    rel_pct = (diff / mc * 100) if mc != 0 else np.nan
    rel_ci_lo = (ci_lo / mc * 100) if mc != 0 else np.nan
    rel_ci_hi = (ci_hi / mc * 100) if mc != 0 else np.nan
    return {
        "metric": name,
        "unit": unit,
        "free_delivery": round(mt, 4),
        "control": round(mc, 4),
        "diff": round(diff, 4),
        "ci95_lo": round(ci_lo, 4),
        "ci95_hi": round(ci_hi, 4),
        "rel_lift_pct": round(rel_pct, 2),
        "rel_ci95_lo": round(rel_ci_lo, 2),
        "rel_ci95_hi": round(rel_ci_hi, 2),
        "p_value": p_val,
        "sig_5pct": bool(p_val < 0.05),
    }

metrics = [
    compare_means("Night conversion rate", t["night_converted"], c["night_converted"], "assigned_user"),
    compare_means("Night orders / assigned user", t["night_orders"], c["night_orders"], "assigned_user"),
    compare_means("Night GMV / assigned user", t["night_gmv"], c["night_gmv"], "assigned_user"),
    compare_means("Night variable CM / assigned user", t["night_var_cm"], c["night_var_cm"], "assigned_user"),
    compare_means("Day orders / assigned user", t["day_orders"], c["day_orders"], "assigned_user"),
    compare_means("Total post orders / assigned user", t["total_post_orders"], c["total_post_orders"], "assigned_user"),
    compare_means("Total post GMV / assigned user", t["total_post_gmv"], c["total_post_gmv"], "assigned_user"),
    compare_means("Total post variable CM / assigned user", t["total_post_var_cm"], c["total_post_var_cm"], "assigned_user"),
    compare_means("Night AOV (conditional on ordering)", night_post.loc[night_post["experiment_group"] == "free_delivery", "gmv"], night_post.loc[night_post["experiment_group"] == "control", "gmv"], "night_order*"),
    compare_means("Night var CM / order (conditional)", night_post.loc[night_post["experiment_group"] == "free_delivery", "var_cm"], night_post.loc[night_post["experiment_group"] == "control", "var_cm"], "night_order*"),
    compare_means("Night on-time % (conditional)", night_post.loc[night_post["experiment_group"] == "free_delivery", "on_time"], night_post.loc[night_post["experiment_group"] == "control", "on_time"], "night_order*"),
    compare_means("Night orders / night buyer (cond.)", t.loc[t["night_orders"] >= 1, "night_orders"], c.loc[c["night_orders"] >= 1, "night_orders"], "night_buyer*"),
    compare_means("Night repeat >=2 (among night buyers)", (t.loc[t["night_orders"] >= 1, "night_orders"] >= 2).astype(int), (c.loc[c["night_orders"] >= 1, "night_orders"] >= 2).astype(int), "night_buyer*"),
]

print("\n--- 4. Experiment Treatment Effects Table ---")
res_df = pd.DataFrame(metrics)
res_disp = res_df.copy()
res_disp["p_value"] = res_disp["p_value"].map(lambda p: f"{p:.2e}" if p < 0.001 else f"{p:.4f}")
print(res_disp.to_string(index=False))
res_df.to_csv(OUT_DIR / "exp_treatment_effects.csv", index=False)

u["diff_day_orders"] = u["day_orders"] - u["pre_orders"]
did_res = compare_means("DiD: (Post Day - Pre Day) orders/user", u.loc[u["experiment_group"] == "free_delivery", "diff_day_orders"], u.loc[u["experiment_group"] == "control", "diff_day_orders"], "assigned_user")
print("\n--- 5. Day Orders DiD Check (Cannibalization vs Halo) ---")
print(did_res)

print("\n--- 6. Weekly Novelty Check (Night Orders / Assigned User, Weeks 1-8 Since Launch) ---")
wk_rows = []
for wk in sorted(night_post["week_num"].unique()):
    sub = night_post[night_post["week_num"] == wk]
    u_wk = users[["customer_id", "experiment_group"]].merge(
        sub.groupby("customer_id", as_index=False).agg(
            n_ord=("order_id", "count"),
            n_var_cm=("var_cm", "sum"),
        ),
        on="customer_id",
        how="left",
    ).fillna(0.0)
    u_wk["conv"] = (u_wk["n_ord"] >= 1).astype(int)
    ut = u_wk[u_wk["experiment_group"] == "free_delivery"]
    uc = u_wk[u_wk["experiment_group"] == "control"]
    r_ord = compare_means(f"W{wk-8}", ut["n_ord"], uc["n_ord"])
    r_conv = compare_means(f"W{wk-8}", ut["conv"], uc["conv"])
    r_cm = compare_means(f"W{wk-8}", ut["n_var_cm"], uc["n_var_cm"])
    t_aov = sub.loc[sub["experiment_group"] == "free_delivery", "gmv"].mean()
    c_aov = sub.loc[sub["experiment_group"] == "control", "gmv"].mean()
    wk_rows.append({
        "launch_week": wk - 8,
        "calendar_week": wk,
        "fd_orders": int(ut["n_ord"].sum()),
        "ctrl_orders": int(uc["n_ord"].sum()),
        "fd_ord_per_u": r_ord["free_delivery"],
        "ctrl_ord_per_u": r_ord["control"],
        "lift_abs": r_ord["diff"],
        "lift_pct": r_ord["rel_lift_pct"],
        "ci95_lo_pct": r_ord["rel_ci95_lo"],
        "ci95_hi_pct": r_ord["rel_ci95_hi"],
        "p_value": r_ord["p_value"],
        "conv_lift_pct": r_conv["rel_lift_pct"],
        "var_cm_diff_per_u": r_cm["diff"],
        "var_cm_p": r_cm["p_value"],
        "fd_aov": round(t_aov, 2),
        "ctrl_aov": round(c_aov, 2),
    })
wk_df = pd.DataFrame(wk_rows)
wk_disp = wk_df.copy()
wk_disp["p_value"] = wk_disp["p_value"].map(lambda p: f"{p:.2e}" if p < 0.001 else f"{p:.4f}")
wk_disp["var_cm_p"] = wk_disp["var_cm_p"].map(lambda p: f"{p:.2e}" if p < 0.001 else f"{p:.4f}")
print(wk_disp.to_string(index=False))
wk_df.to_csv(OUT_DIR / "exp_weekly_novelty.csv", index=False)

slope, intercept, r_val, p_trend, std_err = stats.linregress(wk_df["launch_week"], wk_df["lift_pct"])
print(f"\nWeekly lift % linear trend: slope = {slope:+.2f} pp/week, intercept = {intercept:.2f}%, R² = {r_val**2:.3f}, p = {p_trend:.4f}")

w_early = wk_df[wk_df["launch_week"].isin([1, 2])]["lift_pct"].mean()
w_late = wk_df[wk_df["launch_week"].isin([7, 8])]["lift_pct"].mean()
print(f"Avg lift % Weeks 1–2: {w_early:.1f}% vs Weeks 7–8: {w_late:.1f}% (delta = {w_late - w_early:+.1f} pp)")

print("\n--- 7. City-Level Experiment Lift (Night Orders / Assigned User) ---")
city_exp_rows = []
for city in sorted(u["city"].unique()):
    ct = t[t["city"] == city]
    cc = c[c["city"] == city]
    r_ord = compare_means(city, ct["night_orders"], cc["night_orders"])
    r_cm = compare_means(city, ct["night_var_cm"], cc["night_var_cm"])
    city_exp_rows.append({
        "city": city,
        "n_fd": len(ct),
        "n_ctrl": len(cc),
        "fd_ord_per_u": r_ord["free_delivery"],
        "ctrl_ord_per_u": r_ord["control"],
        "lift_pct": r_ord["rel_lift_pct"],
        "p_ord": r_ord["p_value"],
        "fd_var_cm_per_u": r_cm["free_delivery"],
        "ctrl_var_cm_per_u": r_cm["control"],
        "var_cm_diff_per_u": r_cm["diff"],
        "p_cm": r_cm["p_value"],
    })
ce_df = pd.DataFrame(city_exp_rows)
print(ce_df.round(4).to_string(index=False))
ce_df.to_csv(OUT_DIR / "exp_by_city.csv", index=False)

print("\n--- 8. Profit Simulation: 0% vs 50% vs 100% Free Delivery ---")
print(f"Actual 8-week variable night CM (free_delivery arm, n={n_t:,}): INR {t['night_var_cm'].sum():,.0f} (INR {t['night_var_cm'].mean():.2f}/user)")
print(f"Actual 8-week variable night CM (control arm, n={n_c:,}): INR {c['night_var_cm'].sum():,.0f} (INR {c['night_var_cm'].mean():.2f}/user)")
print(f"Diff (free - ctrl) per user: INR {t['night_var_cm'].mean() - c['night_var_cm'].mean():.2f}/user")
print(f"Projected 8-wk incremental var CM if 100% free_delivery vs 0%: INR {(t['night_var_cm'].mean() - c['night_var_cm'].mean()) * (n_t + n_c):,.0f}")
print(f"NOTE: Fixed night store cost (8 wks) = INR {len(df[df['since_launch'] & df['is_night']]['store_id'].unique()) * 56 * cs['night_store_cost_per_store_per_night_inr']:,.0f}")
