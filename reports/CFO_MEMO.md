# CFO Memo — Zippto Night Owl Decision

**To:** CFO & VP Growth, Zippto  
**From:** Data Analytics  
**Date:** 22 December 2026  
**Subject:** Keep Night Owl in Bengaluru & Mumbai, **Pause/Consolidate Gurugram & Hyderabad**, and **End Free Delivery Immediately**

---

### Decision
**Do not shut down Night Owl network-wide, and do not roll out free night delivery.**  
Night Owl **makes +₹48.71/order in variable margin**, but fixed store costs (`₹2,300/store-night`) turn it negative (**−₹21.52/order, −₹6.32L over 8 weeks**). Execute **3 immediate actions**:
1. **End free night delivery (restore ₹25 fee)** for 100% of users — projected to save **₹5.24L per 8 weeks** vs. full rollout.
2. **Pause or halve night-enabled stores in Gurugram & Hyderabad** (from 4 → 1–2 dark stores per city, or sunset nights), eliminating up to **₹5.29L** (84% of total night losses).
3. **Test closing `02:00–04:00 IST` in remaining cities** (or moving to a minimum-order threshold ₹550+ / ₹30+ fee) while keeping `00:00–02:00 IST` in Bengaluru & Mumbai, which are already near break-even.

---

### 3 Pieces of Evidence

1. **Night losses are a *fixed-cost density problem*, not a broken unit model.**  
   Every city earns ~**₹48–50/order in variable margin** (after 22% goods margin, promos, ₹58 rider, ₹7 packaging), meaning **break-even is ~47 orders/store-night**. **Bengaluru** averages **45.0 orders/store-night** (**−₹1.77/ord**, store `SBEN01` is already profitable at **+₹0.25/ord**) and **Mumbai** averages **40.1** (**−₹9.41/ord**). **Gurugram (23.4)** and **Hyderabad (22.6)** operate at half break-even and lose **−₹50.65** and **−₹52.14/order** — **83.8% of total night losses**.

2. **Free delivery is a classic novelty trap that burns cash with zero lasting lift.**  
   The 8-week headline (`+14.86%` night orders/user, `p = 1.7e-10`) hides a steep weekly decay of **−4.26 pp/week** (`R² = 0.81, p = 0.002`): lift fell from **+36.6% in Week 1** to **+7.5% in Week 7 (`p = 0.062`)** and **−0.03% in Week 8 (`p = 0.994`)**. Yet margin destruction worsened every week — **−₹12.48/assigned user** (`₹27.82` vs `₹40.30` var CM, `p = 5.5e-48`; **−₹2.17/user** in Week 8 alone). Night conversion did **not** move (`21.53%` vs `21.18%, p = 0.38`).

3. **No daytime "habit halo" justifies subsidizing night losses.**  
   Growth's daytime habit thesis isn't supported: night buyers and non-night buyers show **no difference** in post-launch daytime orders (**3.439 vs 3.437, p = 0.96**; DiD **−0.053 orders/user, p = 0.089**). The randomized A/B test confirms zero daytime spillover (**+0.039 DiD, p = 0.125**). Meanwhile, **00:00–01:00 IST** (42% of night volume) is **+₹6.90/order profitable** under equal-hour cost allocation, while **03:00–04:00 IST** loses **−₹124.64/order**.

---

### Key Risks & Mitigations

| Risk | Why It Matters | Mitigation |
|---|---|---|
| **Churn from restoring ₹25 fee** | Heavy night buyers (`85.7%` repeat rate) may react to the fee return. | Roll out fee restoration in a **2-week holdback** (keep 10% free-delivery with min basket ₹600) to measure true elasticity; control users already paid ₹25 and retained **83.3% repeat rate**. |
| **SLA drop if consolidating stores** | Fewer night stores in Gurugram/Hyderabad increases rider distance (current night on-time is **80.3%** vs day **66.6%**). | Keep the 1–2 highest-density central stores (`SGUR02/03`, `SHYD03`) and widen promised SLA slightly (15 → 18–20 min) if needed. |
| **Demand uncertainty** | 4-week forecast projects **~13,976 night orders** (Weeks 17–20; 3,472–3,517/wk), still below 16-store break-even (~755/night). | Re-evaluate expansion **only** when Bengaluru/Mumbai sustain **>47 orders/store-night** at full ₹25 fee for 4 consecutive weeks. |
| **Hidden refund cost exposure** | Night refund rate (**2.72% of GMV**) is **1.5× day (1.81%)**; worst-case full refund hit deepens night CM from **−₹21.52 → −₹34.44/order**. | Audit late-night order accuracy/cold-chain defects alongside store consolidation. |
