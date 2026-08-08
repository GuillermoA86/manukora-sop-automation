# Prompt Used to Build This Solution

This document records the prompt that was used to generate the initial version of `sop_briefing.py`, along with the iterative improvements made afterward.

---

## Final Prompt (v2 — Used)

```
You are an AI Automation Engineer building a monthly S&OP briefing generator for Manukora, a New Zealand honey and wellness brand selling into the US via Shopify, Amazon, and retail.

Your task: Build a single, self-contained Python script that reads the mock data below, performs all calculations, and generates a written S&OP briefing that a non-technical executive can read in 5 minutes and act on.

Mock data (treat as CSV input):
[CSV data embedded]

Data rules:
- M1 = December 2025. M4 = March 2026 (most recent month).
- Shopify and Amazon orders draw from one pooled inventory position.
- Use M4 combined Shopify + Amazon demand as the current monthly sell-through baseline.
- Order_Arrival_Months = 0 means no order is currently placed. It does NOT mean immediate arrival.
- Bioactive Blends launched mid-January 2026. For those SKUs, assess trend from M2 to M4 only, not against M1.
- Propolis Tincture 30ml is being phased out in Q2 2026. Flag if it risks stockout before then, but deprioritize reorder recommendations unless cover drops below 30 days.
- MGO 1700+ 100g has a target cover of 3 months (not 2) due to premium price point and longer lead times.

Calculations to perform:
1. Total units per month per SKU (Shopify + Amazon).
2. M4 monthly sell-through rate.
3. Current stock cover in months: (Stock_On_Hand + Units_On_Order if Order_Arrival_Months == 1 else Stock_On_Hand) / M4_Sell_Through.
4. Projected monthly demand: use a simple trend-weighted average or linear regression over the relevant months (M1–M4 for most, M2–M4 for Bioactive Blends).
5. Revenue opportunity for reorder: Projected_Monthly_Demand × Retail_Price_USD.
6. Reorder recommendation: if projected cover (including arriving stock) falls below target months within the next 30–60 days, recommend reorder. Calculate suggested reorder quantity to restore target cover.

Required briefing output sections:
1. Executive Summary — 3–4 bullets on the overall state of the business.
2. What Sold Well / What Sold Poorly — Rank by M4 total units and month-over-month growth. Call out top 3 and bottom 3 with context.
3. Trend Context — For each SKU or cluster, describe the trajectory (accelerating, decelerating, flat, seasonal).
4. Stock Cover at Risk — Flag any SKU where projected cover is below target. Show current cover, target cover, and gap.
5. Reorder Recommendations (min 3 SKUs) — Rank by revenue opportunity, not just stock-cover risk. For each:
   - SKU name
   - Current cover vs. target
   - Projected monthly demand
   - Revenue at stake
   - Suggested reorder quantity
   - Business reasoning: explain the tension if high revenue opportunity but declining demand, or if lead time makes urgency critical.
6. Special Flags — Call out Propolis Tincture phase-out and Bioactive Blend launch performance separately.

Output format:
- Generate the briefing as clean Markdown text printed to stdout.
- Include a summary table of all SKUs with key metrics at the end.
- Do not just summarize the raw data. Turn numbers into decisions.

Code requirements:
- Write a single sop_briefing.py script with no external dependencies beyond the standard library.
- Embed the CSV data as a multiline string constant so the script is fully self-contained.
- Include basic validation checks (e.g., assert that totals are positive, cover calculations are reasonable).
- Add comments explaining your methodology.
- Make the code readable and modular (functions for calculations, functions for narrative generation).

Deliverables in your response:
1. The complete sop_briefing.py script.
2. A sample of the generated Markdown briefing output.
3. A short explanation of your approach, key assumptions, and how you verified the math.

Do not use placeholder logic. Build the real calculations and generate the real narrative.
```

---

## First Prompt (v1 — Discarded)

```
Write a Python script that reads this CSV of sales and inventory data and generates an S&OP briefing. Include stock cover calculations and reorder recommendations.
```

**Why it was insufficient:**
- Did not specify business rules (Bioactive Blends, Propolis phase-out, MGO 1700+ cover)
- Did not specify revenue-based ranking
- Did not require validation checks
- Did not require self-contained script
- Produced a basic data dump with no narrative reasoning

---

## Iteration Notes

| Version | Change | Reason |
|---------|--------|--------|
| v1 → v2 | Added explicit calculation formulas | Prevented ambiguous interpretations (e.g., cover math) |
| v1 → v2 | Added three-tier reorder logic | Prevented recommending reorders for well-covered SKUs |
| v1 → v2 | Added revenue-opportunity ranking | Aligned with brief requirement to prioritize by revenue |
| v1 → v2 | Added special business rules | Propolis phase-out, Bioactive launch, MGO 1700+ cover |
| v1 → v2 | Added validation requirements | Ensured output correctness |
| v1 → v2 | Required stdlib-only + embedded data | Ensured portability and ease of review |
