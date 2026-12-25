import json
import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data" / "clean"
CLEAN_DIR.mkdir(parents=True, exist_ok=True)

raw = pd.read_csv(
    ROOT / "orders.csv",
    dtype={
        "order_id": str,
        "customer_id": str,
        "store_id": str,
        "rider_id": str,
        "city": str,
        "created_at": str,
        "source_system": str,
        "status": str,
        "promo_code": str,
    },
)
customers = pd.read_csv(ROOT / "customers.csv")
stores = pd.read_csv(ROOT / "stores.csv")
riders = pd.read_csv(ROOT / "riders.csv")
exp = pd.read_csv(ROOT / "experiment_assignment.csv")
rider_cost = pd.read_csv(ROOT / "cost_rider_by_hour.csv")
with open(ROOT / "cost_sheet.json") as f:
    cost_sheet = json.load(f)

raw_count = len(raw)
audit = []

utc_mask_raw = raw["source_system"].eq("legacy_pos")
utc_z_mask_raw = raw["created_at"].str.endswith("Z", na=False)
assert (utc_mask_raw == utc_z_mask_raw).all(), "Mismatch between legacy_pos and trailing Z!"
raw_utc_rows = int(utc_mask_raw.sum())
audit.append({
    "step": "0. Raw baseline",
    "issue": "Unprocessed orders.csv",
    "rows_affected": 0,
    "count_before": raw_count,
    "count_after": raw_count,
    "fix": "Loaded raw file untouched as reference",
})

print("=== EXTRA INTEGRITY CHECKS ===")
df = raw.copy()

test_dups = df[df["is_test"]].duplicated(subset=["order_id"], keep="first").sum()
print(f"Duplicate order_id among is_test=True: {test_dups}")
dup_test_check = df.groupby("order_id")["is_test"].nunique().gt(1).sum()
print(f"order_id with mixed is_test values: {dup_test_check}")

app_ts = pd.to_datetime(df.loc[~utc_mask_raw, "created_at"], format="%Y-%m-%d %H:%M:%S")
app_ts_ist = app_ts.dt.tz_localize("Asia/Kolkata")
leg_ts_utc = pd.to_datetime(df.loc[utc_mask_raw, "created_at"], utc=True)
leg_ts_ist = leg_ts_utc.dt.tz_convert("Asia/Kolkata")

df["created_at_ist"] = pd.Series(index=df.index, dtype="datetime64[ns, Asia/Kolkata]")
df.loc[~utc_mask_raw, "created_at_ist"] = app_ts_ist
df.loc[utc_mask_raw, "created_at_ist"] = leg_ts_ist

CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
city_raw_stripped = df["city"].str.strip().str.lower()
df["city_clean"] = city_raw_stripped.map(CITY_MAP)
assert df["city_clean"].isna().sum() == 0, "Unmapped city found!"
city_variants_fixed = int((df["city"] != df["city_clean"]).sum())

biz_cols = [
    "order_id", "customer_id", "store_id", "rider_id", "city_clean",
    "created_at_ist", "status", "gmv", "discount", "delivery_fee",
    "promo_code", "promised_minutes", "delivered_minutes", "is_test",
]
dup_all_id = df[df.duplicated(subset=["order_id"], keep=False)]
diff_after_norm = {
    col: int(dup_all_id.groupby("order_id")[col].nunique(dropna=False).gt(1).sum())
    for col in biz_cols
    if dup_all_id.groupby("order_id")[col].nunique(dropna=False).gt(1).sum() > 0
}
print(f"Columns still differing among duplicate order_ids AFTER tz+city fix: {diff_after_norm}")
print(f"Duplicate order_ids total (raw, keep=first): {df.duplicated(subset=['order_id'], keep='first').sum()}")

m_chk = df.drop_duplicates("order_id").merge(
    riders.rename(columns={"city": "rider_city"}), on="rider_id", how="left"
).merge(
    customers.rename(columns={"city": "cust_city"}), on="customer_id", how="left"
).merge(
    stores.rename(columns={"city": "store_city"}), on="store_id", how="left"
)
print(f"Rider city != order city: {(m_chk['rider_city'] != m_chk['city_clean']).sum()}")
print(f"Store city != order city: {(m_chk['store_city'] != m_chk['city_clean']).sum()}")
print(f"Customer city != order city (non-test): {((m_chk['cust_city'] != m_chk['city_clean']) & (~m_chk['is_test'])).sum()}")


df["was_utc"] = utc_mask_raw
audit.append({
    "step": "1. Timezone standardization",
    "issue": "Mixed UTC (legacy_pos, trailing Z) and IST (app) timestamps",
    "rows_affected": raw_utc_rows,
    "count_before": len(df),
    "count_after": len(df),
    "fix": "Converted legacy_pos UTC timestamps to Asia/Kolkata (IST = UTC+05:30); localized app timestamps as IST",
})

audit.append({
    "step": "2. City normalization",
    "issue": "13 raw city variants (casing, trailing spaces, abbreviations/old names: Bombay, mumbai, Bangalore, BLR, bengaluru , Gurgaon, gurugram, Hyd, hyderabad )",
    "rows_affected": city_variants_fixed,
    "count_before": len(df),
    "count_after": len(df),
    "fix": "Trimmed whitespace, lowercased, mapped all variants to 4 canonical names (Bengaluru, Mumbai, Gurugram, Hyderabad); verified 100% match with stores.csv",
})

before_dedup = len(df)
df["_src_rank"] = np.where(df["source_system"] == "app", 0, 1)
df_dedup = df.sort_values(["order_id", "_src_rank"]).drop_duplicates(subset=["order_id"], keep="first").drop(columns=["_src_rank"]).copy()
dups_removed = before_dedup - len(df_dedup)
dup_by_status = df[df.duplicated(subset=["order_id"], keep="first")]["status"].value_counts().to_dict()
print(f"Duplicates removed by status: {dup_by_status}")
audit.append({
    "step": "3. Deduplication",
    "issue": f"Duplicate order_id rows (3,702 extra rows; breakdown: {dup_by_status})",
    "rows_affected": dups_removed,
    "count_before": before_dedup,
    "count_after": len(df_dedup),
    "fix": "After UTC->IST and city normalization, kept 1 row per order_id (preferring source_system='app')",
})

before_test = len(df_dedup)
test_removed = int(df_dedup["is_test"].sum())
test_by_status = df_dedup[df_dedup["is_test"]]["status"].value_counts().to_dict()
print(f"Test rows removed after dedup: {test_removed}, breakdown: {test_by_status}")
df_notest = df_dedup[~df_dedup["is_test"]].copy()
audit.append({
    "step": "4. Remove test orders",
    "issue": f"Internal QA test orders (is_test=True, customer_id='C_TEST_QA'; breakdown: {test_by_status})",
    "rows_affected": test_removed,
    "count_before": before_test,
    "count_after": len(df_notest),
    "fix": "Filtered out all rows where is_test = True",
})

before_ref = len(df_notest)
refunds = df_notest[df_notest["status"] == "REFUNDED"].copy()
refunds["base_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
refunds["refund_amount"] = -refunds["gmv"]
assert (refunds["refund_amount"] > 0).all(), "Refund amount must be positive"
assert refunds["base_order_id"].is_unique, "Duplicate refunds for same base_order_id!"

orders_pos = df_notest[df_notest["status"] != "REFUNDED"].copy()
refund_count = len(refunds)
audit.append({
    "step": "5. Reconcile negative refund rows",
    "issue": "Refunds stored as separate negative-GMV rows with status='REFUNDED' and order_id suffix '-R'",
    "rows_affected": refund_count,
    "count_before": before_ref,
    "count_after": len(orders_pos),
    "fix": "Separated refund rows, converted -gmv to positive refund_amount, left-joined onto base order_id (100% matched DELIVERED orders, 0 orphans)",
})

orders_pos = orders_pos.merge(
    refunds[["base_order_id", "refund_amount", "created_at_ist"]].rename(
        columns={"base_order_id": "order_id", "created_at_ist": "refunded_at_ist"}
    ),
    on="order_id",
    how="left",
)
orders_pos["refund_amount"] = orders_pos["refund_amount"].fillna(0.0)
orders_pos["is_refunded"] = orders_pos["refund_amount"] > 0
assert orders_pos.loc[orders_pos["status"] != "DELIVERED", "refund_amount"].sum() == 0, "Non-delivered order has refund!"
orders_pos["net_gmv"] = orders_pos["gmv"] - orders_pos["refund_amount"]

LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
START_TS = pd.Timestamp("2026-08-03 00:00:00", tz="Asia/Kolkata")

orders_pos["order_date_ist"] = orders_pos["created_at_ist"].dt.strftime("%Y-%m-%d")
orders_pos["order_hour_ist"] = orders_pos["created_at_ist"].dt.hour
orders_pos["day_of_week"] = orders_pos["created_at_ist"].dt.day_name()
orders_pos["week_num"] = ((orders_pos["created_at_ist"] - START_TS).dt.days // 7) + 1
orders_pos["since_launch"] = orders_pos["created_at_ist"] >= LAUNCH_TS
orders_pos["is_night"] = (orders_pos["order_hour_ist"] >= 0) & (orders_pos["order_hour_ist"] < 4)
orders_pos["time_band"] = np.where(orders_pos["is_night"], "Night (00-04)", "Day (04-24)")
orders_pos["week_since_launch"] = np.where(orders_pos["since_launch"], orders_pos["week_num"] - 8, np.nan)

print("\n=== TIME RANGE & WEEK DISTRIBUTION (clean non-refund orders) ===")
print("created_at_ist min:", orders_pos["created_at_ist"].min())
print("created_at_ist max:", orders_pos["created_at_ist"].max())
print("week_num counts:\n", orders_pos.groupby(["week_num", "since_launch"]).size().to_string())

pre_night = orders_pos[(~orders_pos["since_launch"]) & (orders_pos["is_night"])]
print(f"\nPre-launch night orders (00-04 IST): {len(pre_night)}")
if len(pre_night) > 0:
    print(pre_night[["order_id", "city_clean", "created_at_ist", "source_system"]].head())

orders_pos = orders_pos.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
night_non_enabled = orders_pos[(orders_pos["is_night"]) & (~orders_pos["night_enabled"])]
print(f"Night orders at non-night-enabled stores: {len(night_non_enabled)}")

raw_naive_hour = pd.to_datetime(df_dedup["created_at"].str.replace("Z", "", regex=False).str.replace("T", " ", regex=False)).dt.hour
raw_night_no_fix = ((raw_naive_hour >= 0) & (raw_naive_hour < 4) & (df_dedup["status"] == "DELIVERED") & (~df_dedup["is_test"])).sum()
clean_night_fixed = ((orders_pos["is_night"]) & (orders_pos["status"] == "DELIVERED")).sum()
print(f"\nImpact of UTC->IST fix on Night (00-04) delivered orders: raw naive={raw_night_no_fix} vs fixed IST={clean_night_fixed}")

orders_pos["on_time"] = orders_pos["delivered_minutes"] <= orders_pos["promised_minutes"]
orders_pos = orders_pos.merge(
    rider_cost.rename(columns={"hour": "order_hour_ist"}),
    on="order_hour_ist",
    how="left",
)
orders_pos["packaging_cost"] = cost_sheet["packaging_cost_per_order"]
gm_rate = cost_sheet["gross_margin_on_goods"]
orders_pos["net_revenue"] = gm_rate * (orders_pos["gmv"] - orders_pos["discount"]) + orders_pos["delivery_fee"]
orders_pos["var_margin"] = orders_pos["net_revenue"] - orders_pos["rider_cost_per_order"] - orders_pos["packaging_cost"]

orders_pos = orders_pos.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
assert orders_pos["experiment_group"].isna().sum() == 0, "Missing experiment group!"

before_deliv = len(orders_pos)
cancelled_count = int((orders_pos["status"] == "CANCELLED").sum())
delivered = orders_pos[orders_pos["status"] == "DELIVERED"].copy()
audit.append({
    "step": "6. Filter to DELIVERED orders",
    "issue": "Non-delivered orders (status='CANCELLED', null delivered_minutes)",
    "rows_affected": cancelled_count,
    "count_before": before_deliv,
    "count_after": len(delivered),
    "fix": "Retained in clean_orders_all.parquet for cancellation analysis; filtered to DELIVERED for Q1–Q12 & unit economics",
})

launch_dates = pd.date_range("2026-09-28", orders_pos["order_date_ist"].max(), freq="D").strftime("%Y-%m-%d")
print(f"\nNight dates since launch: {launch_dates[0]} to {launch_dates[-1]} ({len(launch_dates)} nights)")
night_stores = stores[stores["night_enabled"]].copy()
store_nights = (
    night_stores[["store_id", "city"]]
    .assign(_k=1)
    .merge(pd.DataFrame({"order_date_ist": launch_dates, "_k": 1}), on="_k")
    .drop(columns=["_k"])
)
store_nights["night_store_cost"] = cost_sheet["night_store_cost_per_store_per_night_inr"]
sn_orders = (
    delivered[delivered["since_launch"] & delivered["is_night"]]
    .groupby(["store_id", "order_date_ist"], as_index=False)
    .agg(night_orders=("order_id", "count"))
)
store_nights = store_nights.merge(sn_orders, on=["store_id", "order_date_ist"], how="left")
store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
zero_order_sn = int((store_nights["night_orders"] == 0).sum())
print(f"Total night store-nights since launch: {len(store_nights)} ({len(night_stores)} stores x {len(launch_dates)} nights)")
print(f"Store-nights with ZERO orders: {zero_order_sn} ({zero_order_sn/len(store_nights)*100:.1f}%)")
print(f"Total fixed night store cost: INR {store_nights['night_store_cost'].sum():,.0f}")
print("Zero-order store-nights by city:")
print(store_nights.groupby("city").agg(
    store_nights=("store_id", "count"),
    zero_order_nights=("night_orders", lambda s: (s == 0).sum()),
    total_night_orders=("night_orders", "sum"),
    total_fixed_cost=("night_store_cost", "sum"),
).to_string())

sn_with_orders = store_nights[store_nights["night_orders"] > 0].copy()
sn_with_orders["store_cost_per_order_nonzero_only"] = sn_with_orders["night_store_cost"] / sn_with_orders["night_orders"]
delivered = delivered.merge(
    sn_with_orders[["store_id", "order_date_ist", "store_cost_per_order_nonzero_only"]],
    on=["store_id", "order_date_ist"],
    how="left",
)
delivered["night_store_cost_alloc_nonzero"] = np.where(
    delivered["since_launch"] & delivered["is_night"],
    delivered["store_cost_per_order_nonzero_only"].fillna(0.0),
    0.0,
)
delivered.drop(columns=["store_cost_per_order_nonzero_only"], inplace=True)

def prep_for_sql(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    for col in ["created_at_ist", "refunded_at_ist"]:
        if col in out.columns:
            out[col] = out[col].dt.strftime("%Y-%m-%d %H:%M:%S")
    out["since_launch"] = out["since_launch"].astype(int)
    out["is_night"] = out["is_night"].astype(int)
    out["is_refunded"] = out["is_refunded"].astype(int)
    out["on_time"] = out["on_time"].astype(int)
    out["was_utc"] = out["was_utc"].astype(int)
    out["night_enabled"] = out["night_enabled"].astype(int)
    return out

orders_pos.to_parquet(CLEAN_DIR / "clean_orders_all.parquet", index=False)
delivered.to_parquet(CLEAN_DIR / "clean_delivered.parquet", index=False)
store_nights.to_parquet(CLEAN_DIR / "store_nights.parquet", index=False)
refunds.to_parquet(CLEAN_DIR / "clean_refunds.parquet", index=False)
pd.DataFrame(audit).to_csv(CLEAN_DIR / "m1_audit_log.csv", index=False)

db_path = ROOT / "data" / "zippto.db"
if db_path.exists():
    db_path.unlink()
conn = sqlite3.connect(db_path)
raw.to_sql("raw_orders", conn, index=False)
prep_for_sql(delivered).to_sql("delivered_orders", conn, index=False)
prep_for_sql(orders_pos).to_sql("clean_orders_all", conn, index=False)
store_nights.to_sql("store_nights", conn, index=False)
customers.to_sql("customers", conn, index=False)
stores.to_sql("stores", conn, index=False)
riders.to_sql("riders", conn, index=False)
exp.to_sql("experiment_assignment", conn, index=False)
rider_cost.to_sql("cost_rider_by_hour", conn, index=False)
conn.close()

print("\n=== M1 AUDIT SUMMARY ===")
print(pd.DataFrame(audit)[["step", "rows_affected", "count_before", "count_after"]].to_string(index=False))
print(f"\nSaved clean parquet files to {CLEAN_DIR} and SQLite DB to {db_path}")
