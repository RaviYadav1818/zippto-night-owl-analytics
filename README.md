# 🦉 Zippto Night Owl — Late-Night Delivery Analytics

> **Business Question:** *Zippto, a 10-minute grocery app, launched midnight-to-4 AM delivery in 4 cities 8 weeks ago and waived the ₹25 delivery fee for a random half of users. The CFO thinks nights burn cash. Growth says they build a habit. Settle it with data.*

[![GitHub Repo](https://img.shields.io/badge/GitHub-zippto--night--owl--analytics-181717?logo=github)](https://github.com/RaviYadav1818/zippto-night-owl-analytics)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Live%20Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://zippto-night-owl-analytics-muqhapdabdaniuawyvrkwm.streamlit.app/)
[![SQL](https://img.shields.io/badge/SQL-SQLite%20%2F%20DuckDB-003B57?logo=sqlite&logoColor=white)](sql/q1_to_q12.sql)

**Quick Links:** [🚀 Live Dashboard](https://zippto-night-owl-analytics-muqhapdabdaniuawyvrkwm.streamlit.app/) · [Full Report](reports/FULL_REPORT.md) · [1-Page CFO Memo](reports/CFO_MEMO.md) · [Q1–Q12 Answer Table](reports/M3_ANSWER_TABLE.md) · [Executable SQL](sql/q1_to_q12.sql) · [Dashboard Code](dashboard/app.py) · [Original Dataset README](DATASET_README.md)

---

## Table of Contents
1. [Executive Verdict & Headline Metrics](#1-executive-verdict--headline-metrics)
2. [Dataset & Definitions](#2-dataset--definitions)
3. [M1 — Data Quality & Cleaning Pipeline](#3-m1--data-quality--cleaning-pipeline)
4. [M2 — Unit Economics & Contribution Margin](#4-m2--unit-economics--contribution-margin)
5. [M3 — The 12 Business Questions & SQL](#5-m3--the-12-business-questions--sql)
6. [M4 — Free-Delivery A/B Experiment Readout](#6-m4--free-delivery-ab-experiment-readout)
7. [M5 — Interactive Streamlit Dashboard](#7-m5--interactive-streamlit-dashboard)
8. [M6 — CFO Decision Memo & Risks](#8-m6--cfo-decision-memo--risks)
9. [M7 — AI Judgment Log](#9-m7--ai-judgment-log)
10. [Bonus Analyses (+30 pts)](#10-bonus-analyses-30-pts)
11. [Walkthrough Prep (Key Discussion Points)](#11-walkthrough-prep-key-discussion-points)
12. [Repository Structure & Tech Stack](#12-repository-structure--tech-stack)
13. [How to Run Locally & Deploy](#13-how-to-run-locally--deploy)

---

## 1. Executive Verdict & Headline Metrics

**Both the CFO and Growth are half right — and free night delivery is a novelty trap.**

| Key Metric | Value | Business Meaning |
|---|---|---|
| Raw order rows audited | **340,249** | 16 weeks (3 Aug – 22 Nov 2026), 4 cities |
| Clean delivered orders | **316,981** | 173,726 since launch (29,343 night · 144,383 day) |
| Night variable margin / order | **+₹48.71** | Unit model works *before* fixed night store costs |
| Fixed night store cost / order | **₹70.23** | ₹2,300/store-night × 16 stores × 56 nights = ₹20.61L |
| **Night total CM / order** | **−₹21.52** | **−₹6,31,513** total 8-week night loss |
| **Day total CM / order** | **+₹97.17** | **+₹1,40,30,314** total 8-week day profit |
| Break-even orders / store-night | **47.2** | Actual average is **32.7** (Bengaluru is **45.0**!) |
| Gurugram + Hyderabad loss share | **83.8%** | **₹5.29L** of the ₹6.32L total night loss |
| Free-delivery headline lift | **+14.86%** | Decays from **+36.6% (Wk 1)** to **−0.03% (Wk 8, p=0.994)** |
| Free-delivery margin impact | **−₹12.48 / user** | −31.0% variable CM/user (p = 5.5e-48) |

### Strategic Decision (3 Immediate Actions)
1. **End free night delivery (restore ₹25 fee):** Projected to save **₹5.24L per 8 weeks** vs. full 100% rollout (`₹2.63L` vs. current 50% experiment arm). Control users already paid ₹25 and maintained an **83.3%** repeat rate.
2. **Pause or halve night stores in Gurugram & Hyderabad (4 → 1–2 stores/city):** Eliminates up to **₹5.29L** (**83.8%** of total night losses).
3. **Keep Bengaluru & Mumbai, test closing `02:00–04:00 IST`:** Store `SBEN01` is already profitable (**+₹0.25/order**), and **`00:00–01:00 IST`** earns **+₹6.90/order** under equal-hour fixed cost split (vs. **`03:00–04:00`** losing **−₹124.64/order**).

---

## 2. Dataset & Definitions

### Official Definitions
- **Night** = orders placed between `00:00` and `04:00 IST`. Everything else is **day**.
- **Since launch** = orders placed on or after **`2026-09-28 00:00:00 IST`** (Weeks 9–16, **56 nights**).
- **Cleaned delivered orders** = delivered orders after UTC→IST fix, city normalization, deduplication, QA test removal, and refund reconciliation.

### Source Tables (All Dimensions Verified: 0 Nulls, 0 Duplicates)
| File | Rows | Purpose |
|---|---:|---|
| `orders.csv` | 340,249 | 16 weeks of raw orders (promos, delivery fees, promised/delivered min, negative refund rows, UTC/IST mix, duplicates, test rows) |
| `customers.csv` | 42,000 | Customer master (`customer_id`, `city`, `signup_date`) |
| `stores.csv` | 28 | Store directory (7 per city; **4 `night_enabled=True` per city = 16 total**) |
| `riders.csv` | 240 | Rider pool (60 per city) |
| `experiment_assignment.csv` | 42,000 | Random 50/50 split: `free_delivery` (**21,098**) vs. `control` (**20,902**), assigned `2026-09-28` |
| `cost_rider_by_hour.csv` | 24 | Rider payout/order by IST hour (`₹58` for 00–04, `₹42` for 04–06 & 22–24, `₹34` for 06–22) |
| `cost_sheet.json` | 1 | `22%` gross margin on `(GMV − discount)`, `₹7` packaging/order, `₹2,300` fixed night store cost/store-night |

---

## 3. M1 — Data Quality & Cleaning Pipeline

All checks and fixes are reproducible in [`scripts/01_profile_raw.py`](scripts/01_profile_raw.py) and [`scripts/02_clean_and_audit.py`](scripts/02_clean_and_audit.py) (audit log saved in [`data/clean/m1_audit_log.csv`](data/clean/m1_audit_log.csv)).

| Step | Issue Detected | Rows Affected | Count Before | Count After | Fix Applied |
|---|---|---:|---:|---:|---|
| **0** | Raw `orders.csv` baseline | 0 | 340,249 | 340,249 | Preserved untouched |
| **1** | **Mixed UTC & IST timestamps** (`source_system='legacy_pos'`, ISO `...Z`) | **102,224** | 340,249 | 340,249 | Converted UTC → `Asia/Kolkata` (+05:30); localized `app` timestamps as IST |
| **2** | **City spelling variants** (13 raw values: `Bombay`, `mumbai`, `bengaluru `, `Bangalore`, `BLR`, `Gurgaon`, `gurugram`, `hyderabad `, `Hyd`) | **102,359** | 340,249 | 340,249 | Trimmed, lowercased, mapped to 4 canonical cities (**0** mismatches vs `stores.csv`, `riders.csv`, `customers.csv`) |
| **3** | **Duplicate `order_id` rows** *(only 1,133 look exact raw! Remaining 2,569 disguised by city spelling or UTC vs IST)* | **3,702** | 340,249 | 336,547 | Deduplicated *after* tz + city normalization (0 differing business cols left); kept `app` over `legacy_pos` (`3,477 DELIVERED`, `123 REFUNDED`, `102 CANCELLED`; incl. `17 is_test=True`) |
| **4** | **Internal QA test orders** (`is_test=True`, `customer_id='C_TEST_QA'`) | **900** | 336,547 | 335,647 | Filtered out (`870 DELIVERED`, `30 CANCELLED`; none in `customers.csv` or experiment table) |
| **5** | **Negative refund rows** (`status='REFUNDED'`, suffix `-R`, negative `gmv`) | **10,005** | 335,647 | 325,642 | Converted `-gmv` → positive `refund_amount`, stripped `-R`, left-joined onto base `order_id` (100% matched `DELIVERED`, 0 orphans, 0 over-refunds) |
| **6** | **Cancelled orders** (`status='CANCELLED'`, null `delivered_minutes`) | **8,661** | 325,642 | **316,981** | Retained in `clean_orders_all.parquet`; filtered to `DELIVERED` for KPIs & Q1–Q12 |

> **Why UTC → IST matters:** Without fixing timezones, raw naive hours count only **27,289** delivered night orders vs. the true **29,343** (**−2,054 orders missed**). After conversion, there are **0 pre-launch night orders** and **0 night orders at non-night-enabled stores**.

---

## 4. M2 — Unit Economics & Contribution Margin

Per `cost_sheet.json`:
```text
Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee
Variable CM = Net Revenue − Rider Cost − Packaging (₹7)
Total CM    = Variable CM − Fixed Night Store Cost (₹2,300/store-night across full 896 store-night spine)
```

### Night vs. Day Waterfall (Since Launch, 56 Nights)
| Line Item | Night (00:00–04:00) | Day (04:00–24:00) |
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
| Fixed Night Store Cost / order *(16 stores × 56 nights = ₹20,60,800; 0 zero-order store-nights)* | ₹70.23 | ₹0.00 |
| **Total CM / order** | **−₹21.52** | **+₹97.17** |
| **Total 8-Week CM** | **−₹6,31,513** | **+₹1,40,30,314** |
| *Sensitivity: refunds reduce 22% goods GM* | *−₹24.36* | *+₹94.88* |
| *Sensitivity: 100% of refund absorbed* | *−₹34.44* | *+₹86.76* |

![Night Margin Waterfall](reports/figures/01_night_margin_waterfall.png)

### City-Level Night Economics (224 Store-Nights / ₹5,15,200 Fixed Cost per City)
| City | Night Orders | Orders / Store-Night | Break-Even Ord / SN | Var CM / Ord | Fixed / Ord | **Total CM / Ord** | Total 8-Wk CM |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 10,070 | 45.0 | 46.6 | +₹49.39 | ₹51.16 | **−₹1.77** | −₹17,816 |
| **Mumbai** | 8,973 | 40.1 | 47.9 | +₹48.01 | ₹57.42 | **−₹9.41** | −₹84,422 |
| **Gurugram** | 5,239 | 23.4 | 48.2 | +₹47.68 | ₹98.34 | **−₹50.65** | −₹2,65,380 |
| **Hyderabad** | 5,061 | 22.6 | 46.3 | +₹49.65 | ₹101.80 | **−₹52.14** | −₹2,63,896 |

- **Store-level highlight:** **`SBEN01` (Bengaluru)** is **already profitable (+₹0.25/order, +₹637 total)** at 46.2 orders/store-night. Every store in Gurugram & Hyderabad loses **−₹48.53 to −₹54.05/order**.

![City Margin & Break-Even](reports/figures/02_city_margin_breakeven.png)

### Hour-Band Margin (Equal-Hour ₹575/store-hr vs. Pro-Rata Allocation)
| Hour Band | Orders | Avg GMV | Var CM / Ord | CM / Ord (Pro-Rata) | **CM / Ord (Equal-Hr)** | On-Time % |
|---|---:|---:|---:|---:|---:|---:|
| **00:00–01:00** | 12,281 | ₹475.64 | +₹48.85 | −₹21.38 | **+₹6.90** | 80.9% |
| 01:00–02:00 | 8,796 | ₹473.46 | +₹48.20 | −₹22.04 | −₹10.38 | 80.1% |
| 02:00–03:00 | 5,303 | ₹475.11 | +₹48.93 | −₹21.30 | −₹48.22 | 79.4% |
| **03:00–04:00** | 2,963 | ₹477.45 | +₹49.24 | −₹20.99 | **−₹124.64** | 80.0% |
| 06:00–12:00 | 30,545 | ₹573.51 | +₹97.61 | +₹97.61 | +₹97.61 | 66.5% |
| 12:00–18:00 | 49,634 | ₹577.25 | +₹98.42 | +₹98.42 | +₹98.42 | 66.9% |
| 18:00–22:00 | 49,548 | ₹574.40 | +₹97.77 | +₹97.77 | +₹97.77 | 66.1% |
| 22:00–24:00 | 14,656 | ₹575.48 | +₹90.02 | +₹90.02 | +₹90.02 | 67.3% |

![Hour Band Margin](reports/figures/03_hour_band_margin.png)

---

## 5. M3 — The 12 Business Questions & SQL

All 12 executable queries are saved in [`sql/q1_to_q12.sql`](sql/q1_to_q12.sql) and [`reports/M3_ANSWER_TABLE.md`](reports/M3_ANSWER_TABLE.md).

| # | Question | Verified Answer |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| **Q2** | Net GMV (GMV − refunds) by city since launch, ranked | **#1 Bengaluru** ₹32,123,771.74 · **#2 Mumbai** ₹29,164,027.49 · **#3 Gurugram** ₹17,017,372.66 · **#4 Hyderabad** ₹16,815,852.52 |
| **Q3** | Share of orders since launch that are night (%) | **16.89%** (29,343 / 173,726) |
| **Q4** | Average order value (gross GMV) — night vs day | **Night:** ₹475.08 · **Day:** ₹575.30 *(Net GMV/ord: ₹462.16 vs ₹564.89)* |
| **Q5** | On-time % (delivered ≤ promised minutes) — night vs day | **Night:** 80.31% (avg 12.51 / 15 min) · **Day:** 66.58% (avg 9.12 / 10 min) |
| **Q6** | Contribution margin / order — night vs day *(incl. store-nights)* | **Night:** **−₹21.52** *(−₹631,513.43)* · **Day:** **+₹97.17** *(+₹14,030,313.76)* |
| **Q7** | City with most negative CM per night order | **Hyderabad:** **−₹52.14/order** *(−₹263,896.17)* |
| **Q8** | Night repeat rate (% with ≥2 night orders since launch) | **85.72%** (7,687 / 8,968 night customers) |
| **Q9** | Refund rate (refunded GMV as % of GMV) — night vs day | **Night:** **2.72%** *(4.62% of orders)* · **Day:** **1.81%** *(2.99% of orders)* |
| **Q10** | Duplicate order rows removed | **3,702** *(3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED; 3,685 excl. test rows first)* |
| **Q11** | Raw rows with timestamps in UTC | **102,224** *(all `legacy_pos`, trailing `'Z'`)* |
| **Q12** | Experiment night orders / assigned user & % lift | **free_delivery:** **0.7467** (15,754 / 21,098) · **control:** **0.6501** (13,589 / 20,902) · **Lift:** **+14.86%** |

---

## 6. M4 — Free-Delivery A/B Experiment Readout

### Randomisation, Balance & Compliance
- **SRM check:** `free_delivery` **21,098 (50.23%)** vs `control` **20,902 (49.77%)** (`χ² = 0.915, p = 0.339`) → **PASS**.
- **Pre-launch balance:** `pre_orders` (p=0.83), `pre_gmv` (p=0.53), `pre_discount` (p=0.61), `pre_var_cm` (p=0.48), city mix (p=0.49) all balanced. *Minor note:* `tenure_days_at_launch` showed a tiny difference (253.6 vs 256.6 days, SMD −0.0255, p = 0.0088 — practically negligible at 1% of tenure).
- **Compliance:** **100%** — all 15,754 `free_delivery` night orders paid `₹0`; all 13,589 `control` night orders paid `₹25`.

### Treatment Effects Table (Intent-to-Treat, Welch t-test, 95% CI)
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

### Weekly Novelty Decay (Weeks 1–8 Since Launch)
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

- **Linear trend:** **−4.26 pp/week** (`R² = 0.814, p = 0.0022`) — **Weeks 1–2 avg: +31.9%** → **Weeks 7–8 avg: +3.7%**.
- **Threats to validity:** (1) Shared rider pool / SUTVA interference (though on-time % matched: `80.36% vs 80.26%`), (2) order-level selection bias on conditional AOV/on-time, (3) 8-week observation horizon, (4) multiple testing across weeks/cities.

![Experiment Novelty & Margin](reports/figures/04_experiment_novelty_margin.png)

---

## 7. M5 — Interactive Streamlit Dashboard

Built in [`dashboard/app.py`](dashboard/app.py) with **2 clean left-sidebar buttons** and bordered, color-consistent Plotly charts:

- **`🏠 Home`** — Full project overview, executive verdict, dataset table, 7-step pipeline, expandable M1 audit log, tech stack, margin formula, Q1–Q12 summary & recommended actions.
- **`📊 Dashboard`** — Dynamic sidebar filters (**Period, City, Time/Hour Band, Week Range, Experiment Group**), 6 live KPI cards (including exact fixed store-night costs), and 5 tabs:
  1. **Overview & Drill-Down** (weekly & city charts, City → Store table)
  2. **Unit Economics** (waterfall, city margin, hour-band profitability, 16-store table)
  3. **A/B Experiment** (novelty decay + margin erosion + full ITT table)
  4. **Halo & Forecast (Bonus)** (daytime halo tiers + 4-week forecast with 95% PI)
  5. **Ask the Data (Bonus)** (natural-language SQL chat with expandable executed SQL)

---

## 8. M6 — CFO Decision Memo & Risks

See the full 1-page executive memo in [`reports/CFO_MEMO.md`](reports/CFO_MEMO.md).

**Key Risks & Mitigations:**
- **Fee-restoration churn:** Use a 2-week 10% holdback (`₹600+` min basket) to validate true fee elasticity.
- **SLA impact from store consolidation:** Retain central high-density stores (`SGUR02/03`, `SHYD03`); adjust promised SLA (`15 → 18–20 min`) if needed.
- **Demand shortfall:** Forecast projects `~13,976` night orders over Weeks 17–20 (~499/night vs ~755 network break-even).
- **Late-night refund exposure:** Night refund rate (**2.72%**) is **1.5× day (1.81%)**; audit late-night order accuracy.

---

## 9. M7 — AI Judgment Log

- **Where AI helped:** Rapidly built profiling/cleaning scripts, SQLite/DuckDB queries, Welch t-tests + CIs, Matplotlib/Plotly visuals, and the Streamlit dashboard with live SQL chat.
- **How outputs were verified:** Before/after row-count audit (`m1_audit_log.csv`), zero-mismatch foreign-key assertions, proof of 0 pre-launch/non-night-store night orders after UTC→IST fix, SQL-vs-pandas cross-checks to the paisa, and SRM + compliance checks.
- **Real mistakes caught & fixed:**
  1. **Premature halo-effect copy:** An early dashboard draft stated *"Yes — observational post-day gap is large"* before `06_bonus_analysis.py` finished. Actual data showed **3.439 vs 3.437 (p = 0.96)** and DiD **−0.053 (p = 0.089)** — corrected immediately.
  2. **Naive deduplication trap:** Exact raw deduplication only catches **1,133** duplicates vs. the true **3,702** (2,569 disguised by city spelling or UTC vs IST timestamp differences).

---

## 10. Bonus Analyses (+30 pts)

### Bonus 1 — Do Night Users Order More During the Day?
**No.**
- Naive post-launch comparison: Night users **3.439** vs Non-night **3.437** day orders (`+0.002, p = 0.960`).
- **DiD (Post − Pre):** **−0.053 day orders/user** (`95% CI [−0.114, +0.008], p = 0.089`); GMV DiD **−₹31.69/user** (`p = 0.110`).
- **Causal A/B check (`free_delivery` vs `control`):** Day order DiD **+0.039 (`p = 0.125`)** — not significant.

### Bonus 2 — 4-Week Night Demand Forecast (Weeks 17–20: Nov 23 – Dec 20, 2026)
- **Holdout backtest (Weeks 15–16):** 14-day Moving Avg (`MAPE 2.94%`), Log-Trend + DOW (`MAPE 3.34%, RMSE 20.32` — **best RMSE**), Linear Trend + DOW (`MAPE 4.61%`).
- **Network 4-week forecast:** **13,976 night orders** (3,472–3,517/wk, vs 14,280 actual in Weeks 13–16).
- **City forecast (orders/store-night vs break-even):** Bengaluru **42.1** (vs 46.6), Mumbai **38.2** (vs 47.9), Gurugram **23.2** (vs 48.2), Hyderabad **21.2** (vs 46.3).

![4-Week Night Demand Forecast](reports/figures/05_bonus_forecast.png)

### Bonus 3 — "Ask the Data" Live SQL Chat
Built into **Tab 5** of [`dashboard/app.py`](dashboard/app.py) — zero API key required; runs read-only SQLite queries and reveals the SQL behind every answer.

---

## 11. Walkthrough Prep (Key Discussion Points)
1. **Cleaning decision:** Why we converted UTC → IST and normalized city names *before* deduplicating — caught all **3,702** duplicates (vs. 1,133 raw) and recovered **2,054** real night orders.
2. **Margin calculation:** `0.22 × (GMV − discount) + delivery fee − rider − ₹7 pack − ₹2,300/store-night` over a complete 896 store-night spine (variable **+₹48.71**, total **−₹21.52**).
3. **Why the experiment could be wrong:** Shared rider pool (SUTVA), conditional AOV selection bias, short 8-week window, tiny `tenure_days_at_launch` imbalance (`p = 0.0088`), and Week 1→8 novelty decay (**+36.6% → −0.03%**).

---

## 12. Repository Structure & Tech Stack

```text
├── dashboard/app.py             # Streamlit app (Home + 5-tab Dashboard + SQL chat)
├── scripts/
│   ├── 01_profile_raw.py        # Raw schema, null, dup, timezone & integrity audit
│   ├── 02_clean_and_audit.py    # M1 cleaning pipeline, parquet outputs & SQLite DB builder
│   ├── 03_q12_sql.py            # Q1–Q12 SQL execution & JSON/SQL export
│   ├── 04_unit_economics.py     # M2 contribution margin waterfall (band, hour, city, store)
│   ├── 05_experiment.py         # M4 SRM, balance, ITT t-tests, CIs & novelty decay
│   ├── 06_bonus_analysis.py     # Daytime halo test & 4-week demand forecast
│   └── 07_generate_charts.py    # Publication-grade Matplotlib chart generator
├── sql/q1_to_q12.sql            # Clean executable SQL queries for Q1–Q12
├── data/clean/                  # Cleaned Parquet datasets & M1 audit log
├── reports/
│   ├── FULL_REPORT.md           # Full M1–M7 + Bonus analysis report
│   ├── CFO_MEMO.md              # 1-page executive decision memo
│   ├── M3_ANSWER_TABLE.md       # Standalone Q1–Q12 answer table
│   ├── figures/                 # 5 exported PNG charts
│   └── tables/                  # Exported CSV/JSON result tables
├── DATASET_README.md            # Original dataset description
└── requirements.txt             # Python dependencies for Streamlit Cloud
```

**Tech Stack:** Python 3.12 · Pandas · NumPy · SQL (SQLite / DuckDB compatible) · SciPy · Scikit-learn · Plotly · Matplotlib · Streamlit · PyArrow (Parquet)

---

## 13. How to Run Locally & Deploy

```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```

**Re-run full pipeline from raw CSVs:**
```bash
python scripts/01_profile_raw.py
python scripts/02_clean_and_audit.py
python scripts/03_q12_sql.py
python scripts/04_unit_economics.py
python scripts/05_experiment.py
python scripts/06_bonus_analysis.py
python scripts/07_generate_charts.py
```

**Live Dashboard:** [https://zippto-night-owl-analytics-muqhapdabdaniuawyvrkwm.streamlit.app/](https://zippto-night-owl-analytics-muqhapdabdaniuawyvrkwm.streamlit.app/)

**Deployed on Streamlit Community Cloud** (branch **`main`**, main file path **`dashboard/app.py`**).  
*(The 177 MB `data/zippto.db` is gitignored; `dashboard/app.py` automatically creates an in-memory SQLite DB from `data/clean/clean_delivered.parquet` in the cloud.)*
