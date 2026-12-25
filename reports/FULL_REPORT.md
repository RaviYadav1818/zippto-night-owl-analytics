# Zippto Night Owl — Full Analysis Report

**Dataset:** `zippto_night_owl_v1.1` (340,249 raw rows · 16 weeks: 3 Aug – 22 Nov 2026 · Night launch: 28 Sep 2026, 00:00 IST)  
**Verdict:** Night Owl is **variable-margin positive (+₹48.71/order)** but **fully-loaded negative (−₹21.52/order, −₹6.32L total)**. Keep Bengaluru & Mumbai, consolidate/pause Gurugram & Hyderabad, **end free night delivery**, and review `02:00–04:00 IST` operating hours.

---

## M1 — Data Quality & Cleaning Pipeline

Every issue was detected programmatically ([01_profile_raw.py](file:///C:/Users/RAVI%20CHANDRA%20YADAV/Downloads/DA-zippto_night_owl_v1.1/scripts/01_profile_raw.py)) and fixed sequentially ([02_clean_and_audit.py](file:///C:/Users/RAVI%20CHANDRA%20YADAV/Downloads/DA-zippto_night_owl_v1.1/scripts/02_clean_and_audit.py)). All dimension tables (`customers`, `stores`, `riders`, `experiment_assignment`, `cost_rider_by_hour`) had **0 nulls and 0 duplicates**.

| Step | Issue Detected | Rows Affected | Count Before | Count After | Fix Applied |
|---|---|---:|---:|---:|---|
| **0** | Raw `orders.csv` baseline | 0 | 340,249 | 340,249 | Preserved untouched as raw reference |
| **1** | **Mixed UTC & IST timestamps** (`source_system='legacy_pos'`, ISO `...Z`) | **102,224** | 340,249 | 340,249 | Converted UTC → `Asia/Kolkata` (+05:30); localized `app` timestamps as IST |
| **2** | **City spelling variants** (13 raw values: `Bombay`, `mumbai`, `bengaluru `, `Bangalore`, `BLR`, `Gurgaon`, `gurugram`, `hyderabad `, `Hyd`) | **102,359** | 340,249 | 340,249 | Trimmed, lowercased, mapped to 4 canonical names; 0 mismatches vs `stores.csv`, `riders.csv`, `customers.csv` |
| **3** | **Duplicate `order_id` rows** *(only 1,133 exact raw matches; remaining disguised by city spelling or UTC vs IST!)* | **3,702** | 340,249 | 336,547 | Deduplicated after tz+city normalization (0 differing business cols left); kept `app` over `legacy_pos` (`3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED`; incl. `17 is_test=True`) |
| **4** | **Internal QA test orders** (`is_test=True`, `customer_id='C_TEST_QA'`) | **900** | 336,547 | 335,647 | Removed all `is_test=True` (`870 DELIVERED, 30 CANCELLED`; none in `customers.csv` or experiment table) |
| **5** | **Negative refund rows** (`status='REFUNDED'`, suffix `-R`, negative `gmv`) | **10,005** | 335,647 | 325,642 | Converted `-gmv` to positive `refund_amount`, stripped `-R`, left-joined onto base `order_id` (100% matched `DELIVERED`, 0 orphans, 0 over-refunds) |
| **6** | **Cancelled orders** (`status='CANCELLED'`, null `delivered_minutes`) | **8,661** | 325,642 | **316,981** | Retained in `clean_orders_all.parquet`; filtered to `DELIVERED` for KPIs & Q1–Q12 |

**Critical validation — why UTC → IST matters:**  
Without converting UTC to IST before bucketing, raw naive hours count only **27,289** delivered night orders vs the true **29,343** (**−2,054 orders missed!**). After our fix, there are **0 pre-launch night orders** and **0 night orders at non-night-enabled stores**.

---

## M2 — Unit Economics & Contribution Margin

Per `cost_sheet.json`:
$$\text{Net Revenue} = 0.22 \times (\text{GMV} - \text{Discount}) + \text{Delivery Fee}$$
$$\text{Variable CM} = \text{Net Revenue} - \text{Rider Cost} - \text{Packaging (₹7)}$$
$$\text{Total CM} = \text{Variable CM} - \text{Fixed Night Store Cost (₹2,300/store-night)}$$

### Night vs. Day Waterfall (Since Launch, 56 Nights)

| Metric | Night (00:00–04:00) | Day (04:00–24:00) |
|---|---:|---:|
| Delivered orders | 29,343 | 144,383 |
| Avg GMV (AOV) | ₹475.08 | ₹575.30 |
| Avg Discount | ₹10.84 | ₹11.73 |
| 22% of (GMV − Discount) | ₹102.13 | ₹123.99 |
| Avg Delivery Fee | ₹11.58 | ₹15.00 |
| **Net Revenue / order** | **₹113.71** | **₹138.99** |
| Rider Cost / order | ₹58.00 | ₹34.81 |
| Packaging Cost / order | ₹7.00 | ₹7.00 |
| **Variable CM / order** | **+₹48.71** | **+₹97.17** |
| Fixed Night Store Cost / order *(16 stores × 56 nights = 896 store-nights = ₹20,60,800; 0 zero-order nights)* | ₹70.23 | ₹0.00 |
| **Total CM / order** | **−₹21.52** | **+₹97.17** |
| **Total 8-Week CM** | **−₹6,31,513** | **+₹1,40,30,314** |
| *Sensitivity: CM/order if refunds cut 22% goods GM* | *−₹24.36* | *+₹94.88* |
| *Sensitivity: CM/order if 100% of refund eaten* | *−₹34.44* | *+₹86.76* |

![Night Margin Waterfall](figures/01_night_margin_waterfall.png)

### By City (Night Orders Since Launch — 224 store-nights/city = ₹5,15,200 fixed cost each)

| City | Orders | Ord / Store-Night | Break-Even Ord / SN | Var CM / Ord | Fixed / Ord | **Total CM / Ord** | Total 8-Wk CM |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 10,070 | 45.0 | 46.6 | +₹49.39 | ₹51.16 | **−₹1.77** | −₹17,816 |
| **Mumbai** | 8,973 | 40.1 | 47.9 | +₹48.01 | ₹57.42 | **−₹9.41** | −₹84,422 |
| **Gurugram** | 5,239 | 23.4 | 48.2 | +₹47.68 | ₹98.34 | **−₹50.65** | −₹2,65,380 |
| **Hyderabad** | 5,061 | 22.6 | 46.3 | +₹49.65 | ₹101.80 | **−₹52.14** | −₹2,63,896 |

> **Store-level highlight:** **`SBEN01` (Bengaluru) is ALREADY profitable (+₹0.25/order, +₹637 total)** at 46.2 orders/store-night. Every other store is negative, with all 8 stores in Gurugram & Hyderabad losing **−₹48.53 to −₹54.05/order**.

![City Margin & Break-Even](figures/02_city_margin_breakeven.png)

### By Hour Band (Equal-Hour vs. Pro-Rata Night Store Cost Allocation)

| Hour Band | Orders | Avg GMV | Var CM / Ord | CM / Ord (Pro-Rata) | **CM / Ord (Equal-Hr ₹575/store-hr)** | On-Time % |
|---|---:|---:|---:|---:|---:|---:|
| **00:00–01:00** | 12,281 | ₹475.64 | +₹48.85 | −₹21.38 | **+₹6.90** | 80.9% |
| 01:00–02:00 | 8,796 | ₹473.46 | +₹48.20 | −₹22.04 | −₹10.38 | 80.1% |
| 02:00–03:00 | 5,303 | ₹475.11 | +₹48.93 | −₹21.30 | −₹48.22 | 79.4% |
| **03:00–04:00** | 2,963 | ₹477.45 | +₹49.24 | −₹20.99 | **−₹124.64** | 80.0% |
| 06:00–12:00 | 30,545 | ₹573.51 | +₹97.61 | +₹97.61 | +₹97.61 | 66.5% |
| 12:00–18:00 | 49,634 | ₹577.25 | +₹98.42 | +₹98.42 | +₹98.42 | 66.9% |
| 18:00–22:00 | 49,548 | ₹574.40 | +₹97.77 | +₹97.77 | +₹97.77 | 66.1% |
| 22:00–24:00 | 14,656 | ₹575.48 | +₹90.02 | +₹90.02 | +₹90.02 | 67.3% |

![Hour Band Margin](figures/03_hour_band_margin.png)

---

## M3 — The 12 Business Questions
See the complete answer table with executable SQL in [M3_ANSWER_TABLE.md](file:///C:/Users/RAVI%20CHANDRA%20YADAV/Downloads/DA-zippto_night_owl_v1.1/reports/M3_ANSWER_TABLE.md) and [q1_to_q12.sql](file:///C:/Users/RAVI%20CHANDRA%20YADAV/Downloads/DA-zippto_night_owl_v1.1/sql/q1_to_q12.sql).

---

## M4 — Free-Delivery Experiment Readout (Intent-to-Treat)

### 1. Randomisation, Balance & Compliance Checks
- **SRM check:** `free_delivery` = **21,098 (50.23%)**, `control` = **20,902 (49.77%)** (`χ² = 0.915, p = 0.339`) → **PASS**.
- **Pre-launch balance:** `pre_orders` (p=0.83), `pre_gmv` (p=0.53), `pre_discount` (p=0.61), `pre_var_cm` (p=0.48), and city mix (p=0.49) all balanced. *Note:* `tenure_days_at_launch` showed a tiny statistical imbalance (253.6 vs 256.6 days, SMD = −0.0255, p = 0.0088) — practically negligible (1% of tenure), likely chance across 6 tests.
- **Compliance:** **100% perfect** — `free_delivery` paid ₹0 on all 15,754 night orders; `control` paid ₹25 on all 13,589 night orders.

### 2. Primary & Secondary Treatment Effects (Welch t-test, 95% CI)

| Metric | Free Delivery | Control | Diff | % Lift (95% CI) | p-value |
|---|---:|---:|---:|---|---:|
| Night conversion rate | 21.53% | 21.18% | +0.35 pp | +1.67% (−2.0%, +5.4%) | 0.377 |
| **Night orders / assigned user** | **0.7467** | **0.6501** | **+0.0966** | **+14.85% (+10.3%, +19.4%)** | **1.66e-10** |
| Night GMV / assigned user | ₹355.09 | ₹308.51 | +₹46.57 | +15.10% (+10.4%, +19.8%) | 3.47e-10 |
| **Night var CM / assigned user** | **₹27.82** | **₹40.30** | **−₹12.48** | **−30.96% (−35.1%, −26.8%)** | **5.50e-48** |
| Day orders / assigned user | 3.4539 | 3.4213 | +0.0326 | +0.95% (−0.8%, +2.7%) | 0.275 |
| Total post orders / assigned user | 4.2006 | 4.0714 | +0.1292 | +3.17% (+1.6%, +4.8%) | 1.15e-04 |
| Total post var CM / assigned user | ₹364.37 | ₹371.84 | −₹7.47 | −2.01% (−3.7%, −0.3%) | 0.020 |
| Night AOV *(cond. on ordering)* | ₹475.54 | ₹474.54 | +₹0.99 | +0.21% (−0.9%, +1.3%) | 0.707 |
| Night var CM / order *(cond.)* | ₹37.26 | ₹61.99 | −₹24.73 | −39.89% (−41.7%, −38.1%) | <1e-300 |
| Night repeat ≥2 *(among buyers)* | 88.11% | 83.26% | +4.85 pp | +5.83% (+4.1%, +7.6%) | 5.34e-11 |

### 3. Weekly Novelty Effect Check — Lift Completely Decays by Week 8

| Launch Week | Free Deliv Ord/u | Control Ord/u | **Lift % (95% CI)** | p-value | **Var CM Diff / User** |
|---:|---:|---:|---|---:|---:|
| 1 | 0.1084 | 0.0794 | **+36.6%** (+28.0%, +45.1%) | 5.6e-17 | −₹0.77 |
| 2 | 0.1003 | 0.0789 | **+27.2%** (+18.9%, +35.5%) | 1.3e-10 | −₹1.18 |
| 3 | 0.0954 | 0.0851 | +12.1% (+4.3%, +19.8%) | 0.0023 | −₹1.76 |
| 4 | 0.0904 | 0.0790 | +14.4% (+6.5%, +22.4%) | 3.8e-04 | −₹1.50 |
| 5 | 0.0883 | 0.0801 | +10.2% (+2.3%, +18.1%) | 0.0112 | −₹1.65 |
| 6 | 0.0917 | 0.0815 | +12.5% (+4.7%, +20.3%) | 0.0017 | −₹1.63 |
| 7 | 0.0880 | 0.0819 | +7.5% (−0.4%, +15.3%) | **0.0620** | −₹1.83 |
| **8** | **0.0842** | **0.0843** | **−0.03%** (−7.5%, +7.4%) | **0.9940** | **−₹2.17** |

- **Linear decay slope:** **−4.26 pp/week** (`R² = 0.814, p = 0.0022`).  
- **Weeks 1–2 avg lift: +31.9%** → **Weeks 7–8 avg lift: +3.7%** (−28.2 pp drop).  
- **Could the experiment result be wrong?** Key threats: (1) **SUTVA / rider interference** — both arms share the same city rider pool (though on-time % matched: `80.36% vs 80.26%`), (2) **order-level selection bias** for AOV/on-time (conditional metrics), (3) **8-week horizon** cannot rule out long-term brand retention, and (4) **multiple comparisons** across cities/weeks (Bonferroni would make Week 5 marginal).

![Experiment Novelty & Margin](figures/04_experiment_novelty_margin.png)

---

## M5 — Interactive Dashboard
Built in Streamlit ([dashboard/app.py](file:///C:/Users/RAVI%20CHANDRA%20YADAV/Downloads/DA-zippto_night_owl_v1.1/dashboard/app.py)): 6 core KPIs (Orders, Net GMV, AOV, Margin/order, Repeat rate, On-time %), 4 filters (City, Hour band, Week, Experiment group), City → Store drill-down, Unit Economics waterfall, Experiment novelty chart, Bonus Forecast tab, and live SQL "Ask the Data" chat.

---

## M6 — 1-Page CFO Memo
See [CFO_MEMO.md](file:///C:/Users/RAVI%20CHANDRA%20YADAV/Downloads/DA-zippto_night_owl_v1.1/reports/CFO_MEMO.md).

---

## M7 — AI Judgment Log

- **Where AI helped:** Rapidly scaffolded profiling/cleaning scripts, DuckDB/SQLite SQL queries for Q1–Q12, Welch t-test + CI functions, matplotlib waterfall/novelty plots, and the Streamlit dashboard with built-in SQL chat.
- **How we verified every output:**
  1. Re-checked **all row counts** before/after every single cleaning step (`m1_audit_log.csv`), asserted 0 mismatches across `stores.csv`/`riders.csv`/`customers.csv`, and verified 0 differing business columns remain on duplicate `order_id`s after UTC→IST + city normalization.
  2. Verified **0 pre-launch night orders** and **0 non-night-store night orders** as an independent proof that UTC→IST conversion was exact.
  3. Cross-checked Q6 & Q7 between **SQL (`03_q12_sql.py`)** and **pandas (`04_unit_economics.py`)** to the paisa (`−₹21.52`, `−₹52.14`, `+₹97.17`).
  4. Verified **perfect compliance** (`₹0` vs `₹25` night delivery fee) and ran **SRM + pre-launch balance** checks before trusting the A/B readout.
- **Specific mistakes caught & corrected:**
  1. **Draft dashboard copy jumped to conclusions on the daytime halo:** While building `dashboard/app.py` in parallel with `06_bonus_analysis.py`, the draft callout claimed *"Yes — observational post-day gap is large"*. When the actual script output returned, naive post-day orders were literally identical (**3.439 vs 3.437, p = 0.96**) and DiD was **−0.053 (p = 0.089)** — caught and corrected immediately.
  2. **Naive deduplication trap:** Checking exact full-row duplicates finds only **1,133 rows**, missing **2,569 disguised duplicates** whose only difference is city spelling or UTC vs IST formatting. Fixing city + timezone *before* deduplicating recovered all **3,702** duplicates cleanly.

---

## Bonus Analyses (+30 pts)

### Bonus 1 — Do Night Users Order More During the Day?
**No.**
- Naive post-launch comparison: Night users **3.439** vs Non-night users **3.437** day orders (`+0.002, p = 0.960`).
- **DiD (Post − Pre day orders):** **−0.053 orders/user** (`95% CI [−0.114, +0.008], p = 0.089`), GMV DiD **−₹31.69/user** (`p = 0.110`).
- **Causal A/B check (`free_delivery` vs `control`):** Day order DiD **+0.039 (`p = 0.125`)** — not statistically significant.

### Bonus 2 — 4-Week Night Demand Forecast (Weeks 17–20: Nov 23 – Dec 20, 2026)
- Backtest on holdout Weeks 15–16 (14 nights): **14-day Moving Avg** (`MAPE 2.94%, RMSE 22.13`), **Log-Trend + DOW** (`MAPE 3.34%, RMSE 20.32` — **best RMSE**), Linear Trend + DOW (`MAPE 4.61%`).
- **Network 4-week forecast:** **13,976 night orders** (vs 14,280 actual in Weeks 13–16; weekly 3,472–3,517, ~499/night vs ~755 break-even).
- **By city (fc orders/store-night vs break-even):** Bengaluru **42.1** (vs 46.6), Mumbai **38.2** (vs 47.9), Gurugram **23.2** (vs 48.2), Hyderabad **21.2** (vs 46.3).

![Bonus 4-Week Forecast](figures/05_bonus_forecast.png)

### Bonus 3 — "Ask the Data" Live SQL Chat
Included directly inside **Tab 5** of [dashboard/app.py](file:///C:/Users/RAVI%20CHANDRA%20YADAV/Downloads/DA-zippto_night_owl_v1.1/dashboard/app.py) — zero API key required, executes real read-only SQLite queries against `data/zippto.db` and exposes the generated SQL for verification.
