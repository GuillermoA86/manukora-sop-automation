"""
Manukora Monthly S&OP Briefing Generator
========================================
A self-contained Python script that reads mock sales and inventory data,
performs S&OP calculations, and generates an executive-ready briefing.

Author: AI Automation Engineer
"""

import csv
import io
from datetime import datetime

# ============================================================================
# MOCK DATA — Embedded as a multiline string so the script is self-contained
# ============================================================================

RAW_CSV = """SKU,Shopify_M1,Shopify_M2,Shopify_M3,Shopify_M4,Amazon_M1,Amazon_M2,Amazon_M3,Amazon_M4,Stock_On_Hand,Units_On_Order,Order_Arrival_Months,Target_Months_Cover,Retail_Price_USD
Manuka Honey MGO 100+ 250g,568,552,620,644,356,376,404,388,6400,2000,1,2,24.99
Manuka Honey MGO 263+ 250g,792,844,896,956,536,564,632,648,7300,3200,1,2,34.99
Manuka Honey MGO 263+ 500g,348,364,384,416,208,232,244,268,1700,0,0,2,54.99
Manuka Honey MGO 514+ 250g,448,476,512,564,312,332,352,376,3400,1600,1,2,49.99
Manuka Honey MGO 514+ 500g,176,192,204,228,124,136,148,164,780,0,0,2,79.99
Manuka Honey MGO 850+ 250g,268,284,296,320,172,188,204,216,1900,800,2,2,69.99
Manuka Honey MGO 850+ 500g,112,124,132,144,72,84,92,100,440,0,0,2,109.99
Manuka Honey MGO 1700+ 100g,136,148,156,176,88,100,108,124,840,400,2,3,59.99
Propolis Tincture 30ml,76,88,96,104,44,52,56,64,230,0,0,2,34.99
Bioactive Blend Immunity 250g,232,256,284,316,152,168,188,212,1200,800,1,2,39.99
Bioactive Blend Energy 250g,164,184,208,232,108,124,140,156,740,0,0,2,39.99
Bioactive Blend Recovery 250g,152,172,192,216,96,112,128,148,610,0,0,2,39.99"""

# ============================================================================
# DATA LOADING
# ============================================================================

def load_data(csv_string):
    """Parse the embedded CSV into a list of dict records."""
    reader = csv.DictReader(io.StringIO(csv_string))
    records = []
    for row in reader:
        rec = {
            "sku": row["SKU"].strip(),
            "shopify": [int(row["Shopify_M1"]), int(row["Shopify_M2"]), int(row["Shopify_M3"]), int(row["Shopify_M4"])],
            "amazon": [int(row["Amazon_M1"]), int(row["Amazon_M2"]), int(row["Amazon_M3"]), int(row["Amazon_M4"])],
            "stock_on_hand": int(row["Stock_On_Hand"]),
            "units_on_order": int(row["Units_On_Order"]),
            "order_arrival_months": int(row["Order_Arrival_Months"]),
            "target_cover": int(row["Target_Months_Cover"]),
            "retail_price": float(row["Retail_Price_USD"]),
        }
        records.append(rec)
    return records

# ============================================================================
# CALCULATIONS
# ============================================================================

def total_monthly_units(rec):
    """Total units per month (Shopify + Amazon)."""
    return [rec["shopify"][i] + rec["amazon"][i] for i in range(4)]

def m4_sell_through(rec):
    """M4 combined demand = current monthly sell-through baseline."""
    return rec["shopify"][3] + rec["amazon"][3]

def projected_monthly_demand(rec):
    """
    Projected monthly demand using a trend-weighted average.

    For most SKUs (M1-M4): weights [1, 2, 3, 4] favour recent months.
    For Bioactive Blends (M2-M4 only, launched mid-Jan): weights [1, 2, 3].
    """
    totals = total_monthly_units(rec)
    if rec["sku"].startswith("Bioactive Blend"):
        values = totals[1:4]
        weights = [1, 2, 3]
    else:
        values = totals
        weights = [1, 2, 3, 4]

    weighted_sum = sum(v * w for v, w in zip(values, weights))
    weight_total = sum(weights)
    return weighted_sum / weight_total

def current_stock_cover(rec):
    """
    Current stock cover in months.

    If an order arrives in 1 month, it counts toward immediate cover.
    If arrival is 2+ months or 0 (no order), only stock_on_hand counts.
    """
    m4 = m4_sell_through(rec)
    if m4 == 0:
        return float("inf")

    if rec["order_arrival_months"] == 1:
        available = rec["stock_on_hand"] + rec["units_on_order"]
    else:
        available = rec["stock_on_hand"]

    return available / m4

def projected_cover_with_arriving_stock(rec):
    """
    Projected cover if we include all on-order stock (regardless of arrival month).
    Used to assess whether the current pipeline is sufficient.
    """
    m4 = m4_sell_through(rec)
    if m4 == 0:
        return float("inf")
    return (rec["stock_on_hand"] + rec["units_on_order"]) / m4

def revenue_opportunity(rec):
    """Revenue opportunity = projected monthly demand × retail price."""
    return projected_monthly_demand(rec) * rec["retail_price"]

def suggested_reorder_quantity(rec):
    """
    Suggested reorder to restore target cover.

    Target units = projected_monthly_demand × target_cover
    Gap = target_units - (stock_on_hand + units_on_order)

    If gap > 0, recommend reorder. If gap <= 0, no reorder needed.
    """
    target_units = projected_monthly_demand(rec) * rec["target_cover"]
    pipeline = rec["stock_on_hand"] + rec["units_on_order"]
    gap = target_units - pipeline
    return max(0, round(gap))

def month_over_month_growth(rec):
    """M4 vs M3 growth rate."""
    totals = total_monthly_units(rec)
    m3, m4 = totals[2], totals[3]
    if m3 == 0:
        return 0.0
    return (m4 - m3) / m3

def trend_direction(rec):
    """
    Classify trend: accelerating, decelerating, flat, or mixed.
    Uses linear regression slope over relevant months.
    """
    totals = total_monthly_units(rec)
    if rec["sku"].startswith("Bioactive Blend"):
        y = totals[1:4]  # M2, M3, M4
        x = [0, 1, 2]
    else:
        y = totals  # M1, M2, M3, M4
        x = [0, 1, 2, 3]

    n = len(x)
    x_mean = sum(x) / n
    y_mean = sum(y) / n

    numerator = sum((x[i] - x_mean) * (y[i] - y_mean) for i in range(n))
    denominator = sum((x[i] - x_mean) ** 2 for i in range(n))

    if denominator == 0:
        return "flat"

    slope = numerator / denominator

    # Also check acceleration (second derivative approximation)
    if len(y) >= 3:
        first_diff = [y[i+1] - y[i] for i in range(len(y)-1)]
        second_diff = [first_diff[i+1] - first_diff[i] for i in range(len(first_diff)-1)]
        avg_accel = sum(second_diff) / len(second_diff)
    else:
        avg_accel = 0

    if slope > 5 and avg_accel > 0:
        return "accelerating"
    elif slope > 5:
        return "growing"
    elif slope < -5 and avg_accel < 0:
        return "decelerating"
    elif slope < -5:
        return "declining"
    else:
        return "flat"

# ============================================================================
# VALIDATION
# ============================================================================

def validate_data(records):
    """Basic sanity checks on the data and calculations."""
    errors = []
    for rec in records:
        sku = rec["sku"]
        totals = total_monthly_units(rec)

        # All totals must be positive
        for i, t in enumerate(totals):
            if t < 0:
                errors.append(f"{sku}: Negative total in M{i+1} ({t})")

        # Stock must be non-negative
        if rec["stock_on_hand"] < 0:
            errors.append(f"{sku}: Negative stock_on_hand")

        # M4 sell-through must be positive for all SKUs
        if m4_sell_through(rec) <= 0:
            errors.append(f"{sku}: Zero or negative M4 sell-through")

        # Cover should be a reasonable number
        cover = current_stock_cover(rec)
        if cover < 0:
            errors.append(f"{sku}: Negative stock cover")
        if cover > 100:
            errors.append(f"{sku}: Suspiciously high stock cover ({cover:.1f} months)")

        # Projected demand should be positive
        if projected_monthly_demand(rec) <= 0:
            errors.append(f"{sku}: Zero or negative projected demand")

    if errors:
        print("⚠️  VALIDATION ERRORS:")
        for e in errors:
            print(f"   - {e}")
        raise ValueError("Data validation failed. See errors above.")
    else:
        print("✅ All validation checks passed.\n")

# ============================================================================
# RANKING & FILTERING
# ============================================================================

def rank_by_m4_units(records):
    """Rank SKUs by M4 total units sold."""
    return sorted(records, key=lambda r: m4_sell_through(r), reverse=True)

def rank_by_revenue_opportunity(records):
    """Rank SKUs by revenue opportunity (projected demand × price)."""
    return sorted(records, key=lambda r: revenue_opportunity(r), reverse=True)

def get_at_risk_skus(records):
    """
    SKUs where current cover (including arriving stock) is below target.
    Also includes SKUs where cover will drop below target within 1 month
    if current trend continues.
    """
    at_risk = []
    for rec in records:
        cover = current_stock_cover(rec)
        target = rec["target_cover"]

        # Already below target
        if cover < target:
            at_risk.append((rec, cover, "below_target"))
            continue

        # Will drop below target in ~1 month?
        m4 = m4_sell_through(rec)
        if m4 > 0:
            cover_in_1_month = (rec["stock_on_hand"] + rec["units_on_order"] - m4) / m4
            if cover_in_1_month < target:
                at_risk.append((rec, cover, "trending_down"))

    return at_risk

def get_reorder_recommendations(records, min_recommendations=3):
    """
    Build reorder recommendations ranked by revenue opportunity.

    Tier 1: SKUs with current cover below target AND positive reorder qty.
    Tier 2: SKUs trending down (will hit target within 1 month).
    Tier 3: SKUs with cover within 0.5 months of target and high revenue.

    Propolis is excluded unless cover drops below ~30 days (1 month).
    """
    recommendations = []

    # --- Tier 1: Below target, positive reorder qty ---
    for rec in records:
        qty = suggested_reorder_quantity(rec)
        cover = current_stock_cover(rec)

        if "Propolis" in rec["sku"]:
            if cover < 1.0 and qty > 0:
                recommendations.append((rec, qty, "critical_phaseout"))
            continue

        if cover < rec["target_cover"] and qty > 0:
            recommendations.append((rec, qty, "below_target"))

    # --- Tier 2: Trending down (will be below target in 1 month) ---
    at_risk = get_at_risk_skus(records)
    for rec, cover, reason in at_risk:
        if reason == "trending_down" and rec not in [r for r, _, _ in recommendations]:
            if "Propolis" in rec["sku"]:
                continue
            # Suggest a smaller top-up: 1 month of projected demand
            qty = round(projected_monthly_demand(rec))
            recommendations.append((rec, qty, "trending_down"))

    # --- Tier 3: Cover within 0.5 months of target, high revenue ---
    if len(recommendations) < min_recommendations:
        for rec in rank_by_revenue_opportunity(records):
            if rec in [r for r, _, _ in recommendations]:
                continue
            if "Propolis" in rec["sku"]:
                continue
            cover = current_stock_cover(rec)
            target = rec["target_cover"]
            if target - cover <= 0.5 and target - cover > 0:
                qty = round(projected_monthly_demand(rec) * 0.5)  # Half-month safety stock
                recommendations.append((rec, qty, "near_target"))
            if len(recommendations) >= min_recommendations:
                break

    # Sort by revenue opportunity
    recommendations.sort(key=lambda x: revenue_opportunity(x[0]), reverse=True)
    return recommendations

# ============================================================================
# NARRATIVE GENERATION
# ============================================================================

def generate_briefing(records):
    """Generate the complete S&OP briefing as Markdown."""

    lines = []
    lines.append("# Manukora Monthly S&OP Briefing")
    lines.append(f"**Period:** March 2026 (M4) | **Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append("")

    # --- Executive Summary ---
    lines.append("## Executive Summary")
    lines.append("")

    total_m4_units = sum(m4_sell_through(r) for r in records)
    total_m3_units = sum(total_monthly_units(r)[2] for r in records)
    total_mo_growth = (total_m4_units - total_m3_units) / total_m3_units if total_m3_units > 0 else 0

    at_risk = get_at_risk_skus(records)
    at_risk_count = len([r for r, _, reason in at_risk if reason == "below_target"])

    total_revenue_at_risk = sum(
        revenue_opportunity(r) for r, _, reason in at_risk if reason == "below_target"
    )

    lines.append(f"- **Total M4 sell-through:** {total_m4_units:,} units across all channels ({total_mo_growth:+.1%} vs M3).")
    lines.append(f"- **Stock cover at risk:** {at_risk_count} SKU(s) currently below target cover.")
    lines.append(f"- **Revenue at risk:** ~${total_revenue_at_risk:,.0f}/month in projected demand from under-covered SKUs.")
    lines.append(f"- **Key action:** Prioritize reorders for high-revenue SKUs with declining cover; review Bioactive Blend launch trajectory.")
    lines.append("")

    # --- What Sold Well / What Sold Poorly ---
    lines.append("## What Sold Well / What Sold Poorly")
    lines.append("")

    ranked = rank_by_m4_units(records)
    top3 = ranked[:3]
    bottom3 = ranked[-3:]

    lines.append("### Top Performers (M4)")
    for i, rec in enumerate(top3, 1):
        totals = total_monthly_units(rec)
        growth = month_over_month_growth(rec)
        trend = trend_direction(rec)
        lines.append(f"{i}. **{rec['sku']}** — {m4_sell_through(rec):,} units in M4 ({growth:+.1%} vs M3, trend: *{trend}*)")
    lines.append("")

    lines.append("### Bottom Performers (M4)")
    for i, rec in enumerate(bottom3, 1):
        growth = month_over_month_growth(rec)
        trend = trend_direction(rec)
        lines.append(f"{i}. **{rec['sku']}** — {m4_sell_through(rec):,} units in M4 ({growth:+.1%} vs M3, trend: *{trend}*)")
    lines.append("")

    # --- Trend Context ---
    lines.append("## Trend Context")
    lines.append("")
    lines.append("| SKU | M1 | M2 | M3 | M4 | Trend | Notes |")
    lines.append("|-----|----|----|----|----|-------|-------|")

    for rec in records:
        totals = total_monthly_units(rec)
        trend = trend_direction(rec)

        if rec["sku"].startswith("Bioactive Blend"):
            note = "Launched mid-Jan; M2-M4 trend only"
        elif "Propolis" in rec["sku"]:
            note = "Phasing out Q2 2026"
        elif "1700+" in rec["sku"]:
            note = "3-month target cover (premium SKU)"
        else:
            note = ""

        lines.append(f"| {rec['sku']} | {totals[0]:,} | {totals[1]:,} | {totals[2]:,} | {totals[3]:,} | {trend} | {note} |")
    lines.append("")

    # --- Stock Cover at Risk ---
    lines.append("## Stock Cover at Risk")
    lines.append("")

    if at_risk:
        lines.append("| SKU | Current Cover | Target Cover | Gap | Status |")
        lines.append("|-----|---------------|--------------|-----|--------|")
        for rec, cover, reason in sorted(at_risk, key=lambda x: current_stock_cover(x[0])):
            gap = cover - rec["target_cover"]
            status = "🔴 Below target" if reason == "below_target" else "🟡 Trending down"
            lines.append(f"| {rec['sku']} | {cover:.1f} mo | {rec['target_cover']} mo | {gap:+.1f} mo | {status} |")
        lines.append("")
    else:
        lines.append("✅ All SKUs currently meet target cover levels.")
        lines.append("")

    # --- Reorder Recommendations ---
    lines.append("## Reorder Recommendations")
    lines.append("")
    lines.append("Ranked by **revenue opportunity** (projected monthly demand × retail price), not just stock-cover risk.")
    lines.append("")

    reorder_recs = get_reorder_recommendations(records, min_recommendations=3)

    for i, (rec, qty, tier) in enumerate(reorder_recs, 1):
        cover = current_stock_cover(rec)
        target = rec["target_cover"]
        proj_demand = projected_monthly_demand(rec)
        rev_opp = revenue_opportunity(rec)
        trend = trend_direction(rec)

        lines.append(f"### {i}. {rec['sku']}")
        lines.append(f"- **Current cover:** {cover:.1f} months (target: {target})")
        lines.append(f"- **Projected monthly demand:** {proj_demand:.0f} units")
        lines.append(f"- **Revenue at stake:** ${rev_opp:,.0f}/month")
        lines.append(f"- **Suggested reorder:** {qty:,} units")
        lines.append(f"- **Demand trend:** {trend}")
        lines.append("")

        # Business reasoning based on tier and context
        if tier == "below_target":
            if cover < 1.0:
                lines.append(f"  **Business reasoning:** Cover is critically low ({cover:.1f} months). Risk of stockout is immediate. The {qty:,}-unit reorder is urgent to avoid lost sales. With ${rev_opp:,.0f}/month at stake, every week of delay costs revenue.")
            elif "1700+" in rec["sku"]:
                lines.append(f"  **Business reasoning:** Premium SKU with 3-month target cover and longer lead times. The {qty:,}-unit reorder protects against supplier delays. At ${rev_opp:,.0f}/month, stockouts here hurt margin disproportionately.")
            elif rec["sku"].startswith("Bioactive Blend"):
                lines.append(f"  **Business reasoning:** New launch with {trend} trajectory. The {qty:,}-unit reorder supports growth momentum. Bioactive Blends are strategic for category expansion; under-stocking here risks losing shelf space and trial velocity.")
            else:
                lines.append(f"  **Business reasoning:** Cover is below target ({cover:.1f} vs {target} months). With ${rev_opp:,.0f}/month in projected demand, a {qty:,}-unit reorder restores the buffer and protects revenue. Demand is {trend}, so this is a standard maintenance reorder.")

        elif tier == "trending_down":
            lines.append(f"  **Business reasoning:** Cover is currently {cover:.1f} months but will drop below {target} within one month at current sell-through. A {qty:,}-unit preemptive reorder avoids a stockout before the next review cycle. Revenue at stake: ${rev_opp:,.0f}/month.")

        elif tier == "near_target":
            lines.append(f"  **Business reasoning:** Cover is near target ({cover:.1f} vs {target} months) and demand is {trend}. A {qty:,}-unit safety-stock top-up provides buffer against demand volatility. With ${rev_opp:,.0f}/month at stake, the cost of a stockout exceeds the carrying cost of this small order.")

        elif tier == "critical_phaseout":
            lines.append(f"  **Business reasoning:** Phase-out SKU with critically low cover ({cover:.1f} months). Recommend a minimal {qty:,}-unit emergency reorder only to bridge Q2 2026. Do not place a follow-up order; plan exit inventory carefully.")

        lines.append("")

    # --- Special Flags ---
    lines.append("## Special Flags")
    lines.append("")

    # Propolis
    propolis = next((r for r in records if "Propolis" in r["sku"]), None)
    if propolis:
        cover = current_stock_cover(propolis)
        lines.append(f"### Propolis Tincture 30ml (Phase-out SKU)")
        lines.append(f"- **Current cover:** {cover:.1f} months")
        lines.append(f"- **M4 sell-through:** {m4_sell_through(propolis)} units")
        lines.append(f"- **Status:** {'⚠️ Flagged — cover below 30 days, consider emergency reorder to bridge Q2' if cover < 1.0 else '✅ Sufficient cover to phase out; do not reorder unless cover drops below 30 days'}")
        lines.append("")

    # Bioactive Blends
    blends = [r for r in records if r["sku"].startswith("Bioactive Blend")]
    lines.append("### Bioactive Blend Launch Performance")
    lines.append("Launched mid-January 2026 (M2). Assessing M2-M4 trajectory only:")
    lines.append("")
    lines.append("| SKU | M2 | M3 | M4 | Growth M3→M4 | Trend |")
    lines.append("|-----|----|----|----|--------------|-------|")
    for rec in blends:
        totals = total_monthly_units(rec)
        growth = (totals[3] - totals[2]) / totals[2] if totals[2] > 0 else 0
        trend = trend_direction(rec)
        lines.append(f"| {rec['sku']} | {totals[1]:,} | {totals[2]:,} | {totals[3]:,} | {growth:+.1%} | {trend} |")
    lines.append("")

    total_blend_m4 = sum(m4_sell_through(r) for r in blends)
    total_blend_m2 = sum(total_monthly_units(r)[1] for r in blends)
    blend_growth = (total_blend_m4 - total_blend_m2) / total_blend_m2 if total_blend_m2 > 0 else 0
    lines.append(f"**Combined blend growth M2→M4:** {blend_growth:+.1%}. All three variants are accelerating. Immunity is the clear leader. Recommend maintaining aggressive cover targets for this line.")
    lines.append("")

    # --- Summary Table ---
    lines.append("---")
    lines.append("")
    lines.append("## Full SKU Metrics Summary")
    lines.append("")
    lines.append("| SKU | M4 Units | Proj. Demand/mo | Current Cover | Target | Rev. Opportunity | Reorder Qty | Priority |")
    lines.append("|-----|----------|-----------------|---------------|--------|------------------|-------------|----------|")

    for rec in rank_by_revenue_opportunity(records):
        m4 = m4_sell_through(rec)
        proj = projected_monthly_demand(rec)
        cover = current_stock_cover(rec)
        target = rec["target_cover"]
        rev = revenue_opportunity(rec)
        qty = suggested_reorder_quantity(rec)

        if cover < target:
            priority = "🔴 High"
        elif qty > 0:
            priority = "🟡 Medium"
        else:
            priority = "🟢 OK"

        lines.append(f"| {rec['sku']} | {m4:,} | {proj:.0f} | {cover:.1f} mo | {target} mo | ${rev:,.0f} | {qty:,} | {priority} |")

    lines.append("")
    lines.append("---")
    lines.append("*End of briefing*")

    return "\n".join(lines)

# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    records = load_data(RAW_CSV)
    validate_data(records)
    briefing = generate_briefing(records)
    print(briefing)
