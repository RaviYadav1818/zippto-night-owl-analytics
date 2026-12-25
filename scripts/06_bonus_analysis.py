import json
from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats
from sklearn.linear_model import Ridge, LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data" / "clean"
OUT_DIR = ROOT / "reports" / "tables"
OUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(CLEAN_DIR / "clean_delivered.parquet")
customers = pd.read_csv(ROOT / "customers.csv")
exp = pd.read_csv(ROOT / "experiment_assignment.csv")

print("=" * 70)
print("BONUS 1: DO NIGHT USERS ORDER MORE DURING THE DAY?")
print("=" * 70)

u = exp.merge(customers, on="customer_id", how="left")

pre_day = df[(~df["since_launch"]) & (~df["is_night"])].groupby("customer_id", as_index=False).agg(
    pre_day_orders=("order_id", "count"),
    pre_day_gmv=("gmv", "sum"),
)
post_day = df[df["since_launch"] & (~df["is_night"])].groupby("customer_id", as_index=False).agg(
    post_day_orders=("order_id", "count"),
    post_day_gmv=("gmv", "sum"),
)
post_night = df[df["since_launch"] & df["is_night"]].groupby("customer_id", as_index=False).agg(
    post_night_orders=("order_id", "count"),
    post_night_gmv=("gmv", "sum"),
)

u = u.merge(pre_day, on="customer_id", how="left").merge(post_day, on="customer_id", how="left").merge(post_night, on="customer_id", how="left")
for col in ["pre_day_orders", "pre_day_gmv", "post_day_orders", "post_day_gmv", "post_night_orders", "post_night_gmv"]:
    u[col] = u[col].fillna(0.0)

u["is_night_user"] = (u["post_night_orders"] >= 1).astype(int)
u["day_order_change"] = u["post_day_orders"] - u["pre_day_orders"]
u["day_gmv_change"] = u["post_day_gmv"] - u["pre_day_gmv"]

nu = u[u["is_night_user"] == 1]
nnu = u[u["is_night_user"] == 0]
t_obs, p_obs = stats.ttest_ind(nu["post_day_orders"], nnu["post_day_orders"], equal_var=False)
print("\n--- 1A. Observational Comparison (Night Users vs Non-Night Users) ---")
print(f"Night users (n={len(nu):,}): Pre day orders={nu['pre_day_orders'].mean():.3f}, Post day orders={nu['post_day_orders'].mean():.3f}, Change={nu['day_order_change'].mean():+.3f}")
print(f"Non-night users (n={len(nnu):,}): Pre day orders={nnu['pre_day_orders'].mean():.3f}, Post day orders={nnu['post_day_orders'].mean():.3f}, Change={nnu['day_order_change'].mean():+.3f}")
print(f"Naive Post-day diff: {nu['post_day_orders'].mean() - nnu['post_day_orders'].mean():+.3f} (p={p_obs:.4e})")

t_did, p_did = stats.ttest_ind(nu["day_order_change"], nnu["day_order_change"], equal_var=False)
did_est = nu["day_order_change"].mean() - nnu["day_order_change"].mean()
se_did = np.sqrt(nu["day_order_change"].var(ddof=1)/len(nu) + nnu["day_order_change"].var(ddof=1)/len(nnu))
print("\n--- 1B. Difference-in-Differences (Post - Pre Day Orders: Night vs Non-Night) ---")
print(f"DiD estimate: {did_est:+.4f} day orders/user over 8 wks (95% CI [{did_est - 1.96*se_did:+.4f}, {did_est + 1.96*se_did:+.4f}], p={p_did:.4f})")

did_gmv = nu["day_gmv_change"].mean() - nnu["day_gmv_change"].mean()
t_dg, p_dg = stats.ttest_ind(nu["day_gmv_change"], nnu["day_gmv_change"], equal_var=False)
print(f"DiD GMV estimate: INR {did_gmv:+.2f}/user over 8 wks (p={p_dg:.4f})")

u["night_tier"] = pd.cut(u["post_night_orders"], bins=[-1, 0, 1, 3, 100], labels=["0 orders", "1 order", "2–3 orders", "4+ orders"])
tier_summary = u.groupby("night_tier", observed=False).agg(
    users=("customer_id", "count"),
    pre_day_ord=("pre_day_orders", "mean"),
    post_day_ord=("post_day_orders", "mean"),
    day_ord_change=("day_order_change", "mean"),
    post_day_gmv=("post_day_gmv", "mean"),
    day_gmv_change=("day_gmv_change", "mean"),
).round(3)
print("\n--- 1C. Day Orders by Night Frequency Tier ---")
print(tier_summary.to_string())
tier_summary.reset_index().to_csv(OUT_DIR / "bonus_halo_tiers.csv", index=False)

t_arm = u[u["experiment_group"] == "free_delivery"]
c_arm = u[u["experiment_group"] == "control"]
t_exp, p_exp = stats.ttest_ind(t_arm["day_order_change"], c_arm["day_order_change"], equal_var=False)
print("\n--- 1D. Causal Experiment Check (Free Delivery vs Control on Day Order Change) ---")
print(f"free_delivery day change: {t_arm['day_order_change'].mean():+.4f} vs control: {c_arm['day_order_change'].mean():+.4f}")
print(f"Diff: {t_arm['day_order_change'].mean() - c_arm['day_order_change'].mean():+.4f} (p={p_exp:.4f})")

print("\n" + "=" * 70)
print("BONUS 2: 4-WEEK NIGHT DEMAND FORECAST (WEEKS 17–20)")
print("=" * 70)

night_post = df[df["since_launch"] & df["is_night"]].copy()
daily = (
    night_post.groupby("order_date_ist", as_index=False)
    .agg(orders=("order_id", "count"))
    .sort_values("order_date_ist")
)
daily["dt"] = pd.to_datetime(daily["order_date_ist"])
daily["dow"] = daily["dt"].dt.dayofweek
daily["t"] = np.arange(len(daily))
daily["week_num"] = (daily["t"] // 7) + 9

dow_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
dow_summary = daily.groupby("dow")["orders"].mean()
print("\n--- Average Daily Night Orders by Day of Week ---")
for d_idx, val in dow_summary.items():
    print(f"  {dow_names[d_idx]}: {val:.1f} orders/night")

train = daily.iloc[:42].copy()
val = daily.iloc[42:].copy()

def build_features(d):
    X = pd.DataFrame({"t": d["t"].values})
    for k in range(1, 7):
        X[f"dow_{k}"] = (d["dow"].values == k).astype(float)
    return X

X_tr, y_tr = build_features(train), train["orders"].values
X_val, y_val = build_features(val), val["orders"].values

m_ols = LinearRegression().fit(X_tr, y_tr)
p_ols = m_ols.predict(X_val)

dow_means_tr = train.groupby("dow")["orders"].mean().to_dict()
p_snaive = val["dow"].map(dow_means_tr).values

X_tr_log = X_tr.copy(); X_tr_log["t"] = np.log1p(X_tr["t"])
X_val_log = X_val.copy(); X_val_log["t"] = np.log1p(X_val["t"])
m_log = LinearRegression().fit(X_tr_log, y_tr)
p_log = m_log.predict(X_val_log)

p_ma = np.full(len(val), train["orders"].tail(14).mean())

bt_rows = []
for name, pred in [
    ("14-day Moving Avg", p_ma),
    ("DOW Seasonal Naive", p_snaive),
    ("Linear Trend + DOW", p_ols),
    ("Log-Trend (Decay) + DOW", p_log),
]:
    mae = mean_absolute_error(y_val, pred)
    rmse = np.sqrt(mean_squared_error(y_val, pred))
    mape = np.mean(np.abs((y_val - pred) / y_val)) * 100
    bt_rows.append({"model": name, "val_MAE": round(mae, 2), "val_RMSE": round(rmse, 2), "val_MAPE_pct": round(mape, 2)})
bt_df = pd.DataFrame(bt_rows).sort_values("val_MAPE_pct")
print("\n--- Backtest on Holdout Weeks 15–16 (14 nights) ---")
print(bt_df.to_string(index=False))
bt_df.to_csv(OUT_DIR / "bonus_forecast_backtest.csv", index=False)

X_all = build_features(daily)
X_all_log = X_all.copy(); X_all_log["t"] = np.log1p(X_all["t"])
best_model_name = bt_df.iloc[0]["model"]
m_final = LinearRegression().fit(X_all_log, daily["orders"].values)
resid = daily["orders"].values - m_final.predict(X_all_log)
sigma = resid.std(ddof=X_all_log.shape[1] + 1)

future_dates = pd.date_range("2026-11-23", periods=28, freq="D")
fut = pd.DataFrame({
    "order_date_ist": future_dates.strftime("%Y-%m-%d"),
    "dt": future_dates,
    "dow": future_dates.dayofweek,
    "t": np.arange(56, 84),
    "week_num": (np.arange(56, 84) // 7) + 9,
})
X_fut = build_features(fut)
X_fut_log = X_fut.copy(); X_fut_log["t"] = np.log1p(X_fut["t"])
fut["forecast_orders"] = m_final.predict(X_fut_log)
h_factor = np.sqrt(1 + 1/len(daily) + (X_fut_log["t"].values - X_all_log["t"].mean())**2 / np.sum((X_all_log["t"].values - X_all_log["t"].mean())**2))
fut["pi95_lo"] = np.maximum(0, fut["forecast_orders"] - 1.96 * sigma * h_factor)
fut["pi95_hi"] = fut["forecast_orders"] + 1.96 * sigma * h_factor

wk_fc = fut.groupby("week_num", as_index=False).agg(
    start_date=("order_date_ist", "min"),
    end_date=("order_date_ist", "max"),
    forecast_orders=("forecast_orders", "sum"),
    pi95_lo=("pi95_lo", "sum"),
    pi95_hi=("pi95_hi", "sum"),
)
wk_fc["pi95_lo_weekly"] = np.maximum(0, wk_fc["forecast_orders"] - 1.96 * sigma * np.sqrt(7))
wk_fc["pi95_hi_weekly"] = wk_fc["forecast_orders"] + 1.96 * sigma * np.sqrt(7)
wk_fc = wk_fc.round(0)
print(f"\n--- 4-Week Total Night Demand Forecast (Log-Trend + DOW, sigma={sigma:.1f}/day) ---")
print(wk_fc[["week_num", "start_date", "end_date", "forecast_orders", "pi95_lo_weekly", "pi95_hi_weekly"]].to_string(index=False))
print(f"4-week total forecast (Weeks 17–20): {wk_fc['forecast_orders'].sum():,.0f} orders (vs Weeks 13–16 actual: {daily[daily['week_num']>=13]['orders'].sum():,.0f})")

daily_out = daily[["order_date_ist", "week_num", "orders"]].assign(type="actual", forecast_orders=np.nan, pi95_lo=np.nan, pi95_hi=np.nan)
fut_out = fut[["order_date_ist", "week_num", "forecast_orders", "pi95_lo", "pi95_hi"]].assign(type="forecast", orders=np.nan)
pd.concat([daily_out, fut_out], ignore_index=True).to_csv(OUT_DIR / "bonus_forecast_daily.csv", index=False)

print("\n--- City-Level 4-Week Night Demand Forecast (Weeks 17–20) ---")
city_fc_rows = []
for city in sorted(night_post["city_clean"].unique()):
    dc = (
        night_post[night_post["city_clean"] == city]
        .groupby("order_date_ist", as_index=False)
        .agg(orders=("order_id", "count"))
        .sort_values("order_date_ist")
    )
    dc["dt"] = pd.to_datetime(dc["order_date_ist"])
    dc["dow"] = dc["dt"].dt.dayofweek
    dc["t"] = np.arange(len(dc))
    Xc = build_features(dc); Xc["t"] = np.log1p(Xc["t"])
    mc = LinearRegression().fit(Xc, dc["orders"].values)
    sig_c = (dc["orders"].values - mc.predict(Xc)).std(ddof=Xc.shape[1]+1)
    pc = mc.predict(X_fut_log)
    be_4wk = 4 * 28 * 47.2
    city_fc_rows.append({
        "city": city,
        "actual_wk13_16": int(dc.tail(28)["orders"].sum()),
        "forecast_wk17_20": round(float(pc.sum()), 0),
        "pi95_lo": round(float(pc.sum() - 1.96 * sig_c * np.sqrt(28)), 0),
        "pi95_hi": round(float(pc.sum() + 1.96 * sig_c * np.sqrt(28)), 0),
        "fc_orders_per_store_night": round(float(pc.sum() / 112), 1),
        "breakeven_ord_per_sn": 46.6 if city == "Bengaluru" else (47.9 if city == "Mumbai" else (48.2 if city == "Gurugram" else 46.3)),
    })
city_fc = pd.DataFrame(city_fc_rows)
print(city_fc.to_string(index=False))
city_fc.to_csv(OUT_DIR / "bonus_forecast_by_city.csv", index=False)
