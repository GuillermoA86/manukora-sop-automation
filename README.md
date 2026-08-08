# Manukora S&OP Briefing Automation

A self-contained Python automation that generates a monthly Sales & Operations Planning (S&OP) briefing from mock sales and inventory data. Built as a practical assessment for the AI Automation Engineer role at Manukora.

---

## What This Does

This script reads sales data across Shopify and Amazon channels, performs inventory-cover and demand-projection calculations, and outputs a Markdown briefing that a non-technical executive can read in under 5 minutes.

The briefing includes:
- Executive summary with key metrics
- Top and bottom performers by M4 sell-through
- Trend context across all SKUs
- Stock-cover risk flags
- Reorder recommendations ranked by **revenue opportunity**, not just stock risk
- Special flags for phase-out SKUs and new launches
- Full metrics summary table

---

## Quick Start

### Prerequisites
- Python 3.8+ (no external dependencies)

### Run
```bash
python sop_briefing.py
```

The script prints the full Markdown briefing to stdout. Redirect to a file if needed:
```bash
python sop_briefing.py > briefing.md
```

### Verify
The script includes built-in validation checks that run automatically:
- All monthly totals are positive
- Stock on hand is non-negative
- M4 sell-through is positive for all SKUs
- Stock cover is within reasonable bounds (0–100 months)
- Projected demand is positive

If any check fails, the script raises a `ValueError` with details.

---

## Project Structure

```
.
├── sop_briefing.py              # Main automation script (self-contained)
├── mock_data.csv                # Raw mock data (also embedded in script)
├── SOP_BRIEFING_MARCH_2026.md   # Sample generated output
├── README.md                    # This file
├── PART2_ARCHITECTURE.md        # Morning Intelligence Brief architecture
└── PROMPT.md                    # The prompt used to build this
```

---

## Approach & Methodology

### Data Model
The script treats Shopify and Amazon as two channels drawing from a single pooled inventory. All calculations use combined demand.

### Key Calculations

| Metric | Formula | Notes |
|--------|---------|-------|
| **M4 Sell-Through** | Shopify_M4 + Amazon_M4 | Current monthly baseline |
| **Projected Demand** | Weighted average of relevant months | Weights [1,2,3,4] for M1–M4; [1,2,3] for Bioactive Blends (M2–M4 only) |
| **Current Cover** | Available stock / M4 sell-through | Includes arriving stock only if `Order_Arrival_Months == 1` |
| **Revenue Opportunity** | Projected demand × Retail price | Used to rank reorder priorities |
| **Suggested Reorder** | `max(0, target_units − pipeline)` | Target units = projected demand × target cover |

### Reorder Recommendation Tiers

Recommendations are built in three tiers, then ranked by revenue opportunity:

1. **Below target + positive reorder qty** — SKUs already under-covered with a calculable gap.
2. **Trending down** — SKUs whose cover will drop below target within one month at current sell-through. Suggests a one-month preemptive reorder.
3. **Near target** — SKUs within 0.5 months of target with high revenue. Suggests a half-month safety-stock top-up.

### Special Business Rules Handled
- **Bioactive Blends**: Launched mid-January 2026. Trend assessed from M2–M4 only.
- **Propolis Tincture 30ml**: Phase-out SKU in Q2 2026. Only recommended for reorder if cover drops below ~30 days (1 month).
- **MGO 1700+ 100g**: 3-month target cover (vs. 2 months for others) due to premium positioning and longer lead times.

---

## Prompt Evolution

### First Prompt (v1)
> "Write a Python script that reads this CSV of sales and inventory data and generates an S&OP briefing. Include stock cover calculations and reorder recommendations."

**What was wrong:** Too vague. The AI produced a basic summary with raw totals but no business reasoning, no special rules for Bioactive Blends or Propolis, and no revenue-based prioritization.

### Improved Prompt (v2 — what was actually used)
The final prompt (see `PROMPT.md`) was much more specific:
- Explicitly defined each calculation with formulas
- Specified the three-tier reorder logic
- Required business reasoning paragraphs, not just data summaries
- Mandated validation checks
- Required the script to be self-contained with embedded data

**What changed and why:**
- Added weighted demand projection instead of simple average → captures recent momentum
- Added trend classification (accelerating/growing/declining) via linear regression → surfaces trajectory, not just level
- Added revenue-opportunity ranking → aligns with the brief's instruction to prioritize by revenue, not just cover
- Added tiered recommendation logic → prevents recommending reorders for well-covered SKUs just to hit a minimum count
- Added special handling for Propolis and Bioactive Blends → respects real business constraints in the data

### Where the AI Helped vs. Where It Was Wrong

**AI helped with:**
- Structuring the calculation pipeline into clean functions
- Suggesting the weighted-average approach for demand projection
- Drafting the Markdown narrative templates
- Setting up the CSV parsing and data model

**AI was wrong about:**
- Initially suggested `Order_Arrival_Months = 0` meant "arrives immediately" — had to manually correct to "no order placed"
- First draft ranked reorders purely by stock-cover gap, ignoring revenue — manually added revenue-opportunity ranking
- Initially included Propolis in standard reorder recommendations — manually added the phase-out guard
- Suggested using `pandas` and `numpy` — I kept it stdlib-only for portability

**What I changed manually:**
- Fixed the `current_stock_cover` logic: only count arriving stock if arrival is exactly 1 month out
- Added the `trend_direction` function with linear regression + acceleration check
- Built the three-tier recommendation system from scratch
- Wrote all business-reasoning narrative templates
- Added validation assertions

---

## Verification Notes

### Manual Spot Checks

| SKU | Check | Expected | Actual | Status |
|-----|-------|----------|--------|--------|
| MGO 263+ 250g | Cover | (7300+3200)/1604 = 6.5 mo | 6.5 mo | ✅ |
| MGO 850+ 500g | Cover | 440/244 = 1.8 mo | 1.8 mo | ✅ |
| MGO 1700+ 100g | Cover | (840+400)/300 = 4.1 mo (arrival=2, so only 840) | 840/300 = 2.8 mo | ✅ |
| Bioactive Blend Immunity | Proj demand | (424×1 + 472×2 + 528×3)/6 = 492 | 492 | ✅ |
| Propolis | Reorder qty | 153×2 − 230 = 76 | 76 | ✅ |
| MGO 850+ 500g | Reorder qty | 225×2 − 440 = 10 | 10 | ✅ |

### Edge Cases Tested
- Zero sell-through: handled with `inf` cover (not applicable in this dataset)
- Negative gap (over-covered): returns 0 reorder qty
- Bioactive Blend M1 ignored: confirmed trend uses M2–M4 only

---

## Tradeoffs & Assumptions

1. **Weighted average vs. linear regression for demand:** I used a weighted average because it's more robust with only 3–4 data points. Linear regression can overfit on short series.
2. **M4 as sell-through baseline:** Assumes M4 is representative of current run-rate. If March had a one-off promotion, this would overstate demand.
3. **No seasonality adjustment:** With only 4 months of data, seasonal patterns cannot be detected. In production, I'd use 12+ months and a seasonal decomposition.
4. **Single pooled inventory:** Assumes Shopify and Amazon share one warehouse. If they split into separate FCs, cover calculations would need per-channel stock allocation.
5. **Stdlib only:** Chose no external dependencies for portability. In production, I'd likely use `pandas` for data manipulation and `jinja2` for templating.

---

## License

This is a practical assessment submission. Not for production use.
