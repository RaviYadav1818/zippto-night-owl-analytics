import pandas as pd
import numpy as np
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

print("=" * 70)
print("ZIPPTO NIGHT OWL — RAW DATA PROFILE")
print("=" * 70)

orders = pd.read_csv(ROOT / "orders.csv", dtype={"order_id": str, "customer_id": str, "store_id": str, "rider_id": str, "city": str, "created_at": str, "source_system": str, "status": str, "promo_code": str})
customers = pd.read_csv(ROOT / "customers.csv")
stores = pd.read_csv(ROOT / "stores.csv")
riders = pd.read_csv(ROOT / "riders.csv")
exp = pd.read_csv(ROOT / "experiment_assignment.csv")
rider_cost = pd.read_csv(ROOT / "cost_rider_by_hour.csv")
with open(ROOT / "cost_sheet.json") as f:
    cost_sheet = json.load(f)

tables = {
    "orders": orders,
    "customers": customers,
    "stores": stores,
    "riders": riders,
    "experiment_assignment": exp,
    "cost_rider_by_hour": rider_cost,
}

for name, df in tables.items():
    print(f"\n--- TABLE: {name} | shape={df.shape} ---")
    print("Dtypes:\n", df.dtypes.to_dict())
    print("Nulls:\n", df.isnull().sum()[df.isnull().sum() > 0].to_dict())
    print("Exact duplicate rows:", df.duplicated().sum())

print("\n" + "=" * 70)
print("ORDERS DEEP DIVE")
print("=" * 70)
print("Total raw rows:", len(orders))
print("Unique order_id:", orders["order_id"].nunique())
print("Duplicate order_id rows (keep='first'):", orders.duplicated(subset=["order_id"], keep="first").sum())
print("Duplicate order_id rows (keep=False, all involved):", orders.duplicated(subset=["order_id"], keep=False).sum())
print("Exact duplicate full rows (keep='first'):", orders.duplicated(keep="first").sum())

dup_ids = orders[orders.duplicated(subset=["order_id"], keep=False)].sort_values("order_id")
print("\nSample duplicate order_ids:")
print(dup_ids.head(12).to_string())

if len(dup_ids) > 0:
    diff_cols = {}
    for col in orders.columns:
        n_diff = dup_ids.groupby("order_id")[col].nunique(dropna=False).gt(1).sum()
        if n_diff > 0:
            diff_cols[col] = int(n_diff)
    print("\nColumns differing among duplicate order_ids:", diff_cols)

print("\n--- source_system ---")
print(orders["source_system"].value_counts(dropna=False))

print("\n--- created_at patterns by source_system ---")
has_z = orders["created_at"].str.endswith("Z", na=False)
has_t = orders["created_at"].str.contains("T", na=False)
print(pd.crosstab(orders["source_system"], [has_z.rename("ends_Z"), has_t.rename("has_T")], dropna=False))

print("\n--- status ---")
print(orders["status"].value_counts(dropna=False))

print("\n--- is_test ---")
print(orders["is_test"].value_counts(dropna=False))
print("\nis_test x status:")
print(pd.crosstab(orders["is_test"], orders["status"], dropna=False))

print("\n--- city raw values (repr to show trailing spaces) ---")
for val, cnt in orders["city"].value_counts(dropna=False).items():
    print(f"  {repr(val)}: {cnt}")

print("\n--- promo_code ---")
print(orders["promo_code"].value_counts(dropna=False))

print("\n--- numeric summaries (orders) ---")
print(orders[["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]].describe(percentiles=[0.001, 0.01, 0.05, 0.5, 0.95, 0.99, 0.999]).to_string())

print("\n--- Negative / zero checks ---")
for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    print(f"  {col}: <0: {(orders[col] < 0).sum()}, ==0: {(orders[col] == 0).sum()}, null: {orders[col].isna().sum()}")

print("\n--- Status x GMV sign ---")
print(pd.crosstab(orders["status"], np.where(orders["gmv"] < 0, "neg", np.where(orders["gmv"] == 0, "zero", "pos"))))

print("\n--- REFUNDED rows check ---")
ref = orders[orders["status"] == "REFUNDED"].copy()
print("Refund rows count:", len(ref))
print("Refund order_id ends with -R:", ref["order_id"].str.endswith("-R").sum())
ref["base_order_id"] = ref["order_id"].str.replace(r"-R$", "", regex=True)
deliv_ids = set(orders.loc[orders["status"] == "DELIVERED", "order_id"])
all_non_ref_ids = set(orders.loc[orders["status"] != "REFUNDED", "order_id"])
print("Base order_id in DELIVERED orders:", ref["base_order_id"].isin(deliv_ids).sum())
print("Base order_id in non-REFUNDED orders:", ref["base_order_id"].isin(all_non_ref_ids).sum())
print("Duplicate base_order_ids among refunds:", ref["base_order_id"].duplicated().sum())
print("Refund rows with is_test=True:", ref["is_test"].sum())
print("Refund rows with source_system:")
print(ref["source_system"].value_counts(dropna=False))
print("Duplicate exact REFUNDED rows:", ref.duplicated(keep="first").sum())
print("Duplicate order_id in REFUNDED rows:", ref.duplicated(subset=["order_id"], keep="first").sum())

orig = orders[orders["status"] == "DELIVERED"].drop_duplicates(subset=["order_id"])[["order_id", "gmv", "discount", "delivery_fee", "created_at", "city", "store_id", "customer_id"]]
ref_m = ref.drop_duplicates(subset=["order_id"]).merge(orig, left_on="base_order_id", right_on="order_id", how="left", suffixes=("_ref", "_orig"))
ref_m["ratio"] = (-ref_m["gmv_ref"]) / ref_m["gmv_orig"]
print("Refund amount / original GMV ratio summary:")
print(ref_m["ratio"].describe(percentiles=[0.01, 0.25, 0.5, 0.75, 0.99]).to_string())
print("Full refunds (ratio ~ 1.0):", ((ref_m["ratio"] - 1.0).abs() < 0.005).sum())
print("Partial refunds (ratio < 0.995):", (ref_m["ratio"] < 0.995).sum())
print("Over-refunds (ratio > 1.005):", (ref_m["ratio"] > 1.005).sum())

print("\n--- Check status vs base_order_id for non-REFUNDED statuses ---")
for st in orders["status"].unique():
    if st != "REFUNDED":
        sub = orders[orders["status"] == st]
        print(f"  status={st}: count={len(sub)}, delivered_min nulls={sub['delivered_minutes'].isna().sum()}, order_id ends -R={sub['order_id'].str.endswith('-R').sum()}")

print("\n--- Test orders check ---")
test_df = orders[orders["is_test"] == True]
print("is_test==True count:", len(test_df))
print("test customer_ids sample:", test_df["customer_id"].value_counts().head(10).to_dict())
print("Any customer_id matching TEST/test in orders:", orders["customer_id"].str.contains("test", case=False, na=False).sum())
print("Any promo_code matching TEST/test in orders:", orders["promo_code"].str.contains("test", case=False, na=False).sum())
print("Any customer_id NOT in customers.csv:", (~orders["customer_id"].isin(customers["customer_id"])).sum())
print("Any store_id NOT in stores.csv:", (~orders["store_id"].isin(stores["store_id"])).sum())
print("Any rider_id NOT in riders.csv:", (~orders["rider_id"].isin(riders["rider_id"])).sum())
print("Any customer_id NOT in experiment_assignment.csv:", (~orders["customer_id"].isin(exp["customer_id"])).sum())

print("\n--- Dimension checks ---")
print("customers unique id:", customers["customer_id"].nunique(), "len:", len(customers))
print("customers cities:", customers["city"].value_counts(dropna=False).to_dict())
print("customers signup_date min/max:", customers["signup_date"].min(), customers["signup_date"].max())
print("exp unique id:", exp["customer_id"].nunique(), "len:", len(exp))
print("exp groups:", exp["experiment_group"].value_counts(dropna=False).to_dict())
print("exp assigned_at:", exp["assigned_at"].value_counts(dropna=False).to_dict())
print("stores count:", len(stores), "night_enabled:", stores["night_enabled"].value_counts().to_dict())
print("stores by city x night_enabled:\n", pd.crosstab(stores["city"], stores["night_enabled"]))
print("riders count:", len(riders), "by city:", riders["city"].value_counts().to_dict())

print("\n--- Check store city vs cleaned order city ---")
o_store = orders.merge(stores[["store_id", "city", "night_enabled"]], on="store_id", how="left", suffixes=("_ord", "_store"))
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "bng": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai", "mum": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram", "ggn": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
o_store["city_norm"] = o_store["city_ord"].str.strip().str.lower().map(city_map)
print("Unmapped city values:", o_store.loc[o_store["city_norm"].isna(), "city_ord"].value_counts(dropna=False).to_dict())
print("Mismatch order city_norm vs store city:", (o_store["city_norm"] != o_store["city_store"]).sum())

print("\n--- Check orders timestamps parseability & range (before tz fix) ---")
raw_app = orders.loc[orders["source_system"] == "app", "created_at"]
raw_leg = orders.loc[orders["source_system"] != "app", "created_at"]
print("app sample:", raw_app.head(5).tolist())
print("non-app sample:", raw_leg.head(5).tolist())
p_app = pd.to_datetime(raw_app, errors="coerce")
p_leg = pd.to_datetime(raw_leg, utc=True, errors="coerce")
print("app unparseable:", p_app.isna().sum(), "min:", p_app.min(), "max:", p_app.max())
print("non-app unparseable:", p_leg.isna().sum(), "min:", p_leg.min(), "max:", p_leg.max())
print("non-app converted to IST min:", p_leg.dt.tz_convert("Asia/Kolkata").min(), "max:", p_leg.dt.tz_convert("Asia/Kolkata").max())

print("\n--- Check customers with is_test in orders ---")
test_custs = set(test_df["customer_id"].unique())
print("Unique test customer_ids:", len(test_custs))
print("In customers.csv:", sum(c in set(customers["customer_id"]) for c in test_custs))
print("In experiment_assignment.csv:", sum(c in set(exp["customer_id"]) for c in test_custs))
print("Total rows for those test_custs:", orders["customer_id"].isin(test_custs).sum())
print("Rows where is_test==False for those test_custs:", ((orders["customer_id"].isin(test_custs)) & (~orders["is_test"])).sum())
