# ONE-PAGE CFO MEMO: Zippto Night Owl (00:00–04:00 IST)

**To:** Chief Financial Officer, Zippto  
**From:** Analytics & Strategy Team  
**Date:** 26 December 2026  
**Subject:** Decision on Midnight–4 AM Grocery Delivery & Free-Delivery Experiment  
**Analysis Window:** 28 Sep – 22 Nov 2026 (Weeks 9–16; 56 nights; 173,726 cleaned delivered orders)

---

## 1. Executive Recommendation: **MODIFY & RESTRICT**

**Do not shut down night delivery everywhere, and do not keep free delivery.** Execute three immediate actions:
1. **End the ₹25 free-delivery waiver immediately** across all cities — it generated **0.0% steady-state lift** by Week 16 while destroying **₹2.63 L** in variable contribution margin.
2. **Keep night delivery active in Bengaluru and Mumbai** at the full ₹25 delivery fee — **both are already margin-positive** in the control group (**+₹10.58/order** and **+₹4.31/order**).
3. **Pause night delivery (or consolidate from 4 → 2 night-enabled stores) in Hyderabad and Gurugram** — both are structurally underwater (**-₹38.24** and **-₹37.14/order** even *with* the ₹25 fee) due to low order density (~23 vs 37.1 break-even orders/store-night).

---

## 2. Three Strongest Pieces of Evidence

1. **Overall night orders burn cash, driven by fixed store cost dilution — not variable economics.**  
   Using `cost_sheet.json` (`Net Rev = 22% × (GMV − Discount) + Delivery Fee`), night orders lose **-₹21.52/order (-₹6,31,513 total over 8 weeks)** vs **+₹97.17/order (+₹1.40 Cr)** during the day. However, *before* the ₹2,300/store-night fixed cost (896 store-nights = ₹20,60,800), each night order actually generates **+₹48.71 blended (+₹61.99 at full ₹25 fee)**. City density decides profitability:
   - **Bengaluru:** 45.0 orders/store-night → **+₹10.58/order** in Control (+₹50,076) | -₹12.72 Free Delivery
   - **Mumbai:** 40.1 orders/store-night → **+₹4.31/order** in Control (+₹17,513) | -₹20.78 Free Delivery
   - **Gurugram:** 23.4 orders/store-night → **-₹37.14/order** in Control (-₹88,580) | -₹61.95 Free Delivery
   - **Hyderabad:** 22.6 orders/store-night → **-₹38.24/order** in Control (-₹92,000) | -₹64.74 Free Delivery

2. **Free delivery was a textbook novelty effect that vanished completely by Week 16.**  
   Headline lift appears strong (**+14.85%** night orders/assigned user: `0.7467` vs `0.6501`, `p = 1.66e-10`), **but weekly lift collapsed by -4.26 pp/week (`R² = 0.814, p = 0.0022`)**:  
   `W9: +36.6%` → `W10: +27.2%` → `W11: +12.0%` → `W12: +14.4%` → `W13: +10.2%` → `W14: +12.5%` → `W15: +7.5% (p=0.062)` → **`W16: -0.03% (p=0.994)`**.  
   Moreover, **night conversion rate lift was NOT significant** (`21.53%` vs `21.18%`, `p = 0.377`), and **AOV was unchanged** (`₹475.54` vs `₹474.54`, `p = 0.702`). Zippto waived **₹3,93,850** in delivery fees mainly to pull forward orders from existing night buyers — lowering variable CM by **-₹12.48/user (-₹2,63,248 total, `p = 5.5e-48`)**.

3. **No evidence of daytime habit formation ("halo effect").**  
   Growth's hypothesis that night delivery increases daytime engagement is contradicted by the data: post-launch daytime orders per user are virtually identical for night buyers (`3.439`) vs non-night users (`3.437`, `p = 0.960`). Difference-in-Differences against pre-launch Weeks 1–8 yields **-0.053 orders/user (`p = 0.089`, not significant)**.

---

## 3. Operational & Financial Impact

| Lever | 8-Week Historical Loss | Projected 8-Week Impact |
|---|---:|---:|
| End free-delivery waiver (restore ₹25 fee) | -₹3,93,850 foregone fees | **~+₹3.5L to +₹3.9L** margin recovery (W16 shows ~0% volume loss) |
| Pause Hyderabad & Gurugram night ops (448 store-nights) | -₹5,29,276 total night loss | **~+₹1.8L** saved vs Control-only run-rate (or consolidate 4→2 stores) |
| Discontinue `NIGHT15` promo stacking | -₹13.91/order deeper loss | Stops ~₹74K additional margin erosion |
| **Sensitivity check (refunds deducted from 22% GM)** | Night: -₹24.36/ord (v2) / -₹34.44 (v3) | Bengaluru Control stays **+₹7.57/ord**; Mumbai Control **+₹1.33/ord** |

**Operational Note (SLA Illusion):** Night on-time % appears *higher* (`80.31%` vs `66.58%` day) **only** because night promises **15 minutes** vs **10 minutes** during the day. Actual mean delivery time is **12.51 min** at night (3.39 min *slower* than day's **9.12 min**), and night GMV refund rate is **50% higher** (`2.72%` vs `1.81%`).

---

## 4. Key Risks & Limitations

- **Baseline imbalance:** Treatment and control passed SRM (`p = 0.339`), city balance (`p = 0.493`), and pre-launch orders/GMV (`p > 0.53`), but showed slight differences in tenure (`253.6` vs `256.6` days, `p = 0.009`) and pre-launch active rate (`86.8%` vs `85.8%`, `p = 0.002`). This does not explain the decay to 0% in W16.
- **Short window:** Only 8 weeks of night history exist; winter/festival seasonality and potential long-run churn from removing free delivery must be monitored.
- **Consolidation test risk:** Halving stores in Hyderabad/Gurugram could increase delivery time beyond the 15-minute SLA and elevate refund rates (currently `2.40%–2.73%`).

---

## 5. Recommended Next Steps (30-Day Execution Plan)

1. **Week 1:** Revert free-delivery treatment to ₹25 night fee across all users; sunset `NIGHT15` stacking; monitor W17–W18 order retention closely.
2. **Week 2:** Run a **2-store consolidated night pilot** in Hyderabad and Gurugram (or pause entirely if post-consolidation orders/store-night stay below `37.1` / SLA exceeds 15 min).
3. **Week 3–4:** Investigate why night refund rate is **50% higher** than day (`2.72%` vs `1.81%`) — stockouts, picking errors, and late deliveries — and consider dynamic minimum-basket thresholds (e.g., ₹550+) to offset the ₹58 rider cost.
