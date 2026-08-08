# Part 2: Morning Intelligence Brief — Architecture

## Overview

A daily automated brief that surfaces the 3 most important things an executive needs to know about the business each morning. It pulls from Shopify, Amazon Seller Central, and Klaviyo, then generates a short narrative delivered via Slack or email. The executive does not open a dashboard. They read, decide, and move on.

---

## What It Does

Every day at the executive's local wake-up time, the system:

1. **Ingests** overnight data from Shopify (orders, revenue, AOV, returns), Amazon Seller Central (units, Buy Box share, inventory alerts), and Klaviyo (email sends, open rates, revenue attributed to campaigns).
2. **Detects** anomalies and signals:
   - Revenue vs. trailing-7-day baseline (±15% threshold)
   - SKU-level stockouts or low-cover alerts
   - Ad spend efficiency shifts (if Meta/Google connected)
   - Email list health (unsubscribe spike, deliverability drop)
   - Review sentiment shift (if connected to a reviews platform)
3. **Ranks** signals by business impact and urgency.
4. **Generates** a 150–200 word narrative with:
   - What changed overnight
   - What needs a decision today
   - What is trending wrong
   - What is noise (explicitly called out so it is ignored)
5. **Delivers** via Slack DM or email in the executive's timezone.

---

## Architecture

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Shopify   │    │   Amazon    │    │   Klaviyo   │
│    API      │    │   SP-API    │    │    API      │
└──────┬──────┘    └──────┬──────┘    └──────┬──────┘
       │                  │                  │
       └──────────────────┼──────────────────┘
                          ▼
              ┌─────────────────────┐
              │   n8n / Airbyte     │  ← Orchestration & ingestion
              │   (self-hosted)     │
              └──────────┬──────────┘
                         ▼
              ┌─────────────────────┐
              │   PostgreSQL        │  ← 30-day rolling store
              │   (lightweight)     │
              └──────────┬──────────┘
                         ▼
              ┌─────────────────────┐
              │   Python analyzer   │  ← Anomaly detection, ranking
              │   (daily cron)      │
              └──────────┬──────────┘
                         ▼
              ┌─────────────────────┐
              │   Claude API        │  ← Narrative generation
              │   (prompted)        │
              └──────────┬──────────┘
                         ▼
              ┌─────────────────────┐
              │   Slack / SendGrid  │  ← Delivery
              └─────────────────────┘
```

---

## Tools & APIs

| Component | Tool | Cost (monthly, Manukora scale) |
|-----------|------|-------------------------------|
| Orchestration | n8n self-hosted on Railway / EC2 | ~$20–40 |
| Data store | PostgreSQL (Railway or Supabase) | ~$15–25 |
| Narrative generation | Claude 3.5 Sonnet API | ~$30–50 (1 brief/day, ~2k tokens) |
| Delivery | Slack Webhook (free) or SendGrid | $0–$20 |
| **Total** | | **~$65–135/month** |

**APIs:**
- **Shopify Admin API** — orders, refunds, inventory levels
- **Amazon Selling Partner API (SP-API)** — sales, inventory, Buy Box data
- **Klaviyo API** — campaign metrics, list growth, attributed revenue

**Optional future sources:**
- **Stripe** — for DTC subscription health
- **Yotpo / Judge.me** — review sentiment
- **Google Ads / Meta Marketing API** — ad efficiency

---

## The Timezone Problem

The executive may be in New Zealand, Los Angeles, or traveling. A fixed 6am NZ send time is unreliable.

**Solution:**
1. The executive sets their "preferred send time" (e.g., 7:30am) and current timezone in a simple Slack bot command: `/brief timezone Pacific/Auckland`.
2. n8n stores this in PostgreSQL.
3. A lightweight scheduler (n8n cron or a small Python script) checks every 15 minutes: "Is it 7:30am in the executive's current timezone, and have we not sent today?"
4. If yes, trigger the brief pipeline.

**Why this works:**
- No creepy location tracking. The executive controls their timezone explicitly.
- If they forget to update it while traveling, the brief sends at the last known timezone — slightly off, but not broken.
- The 15-minute polling is simple, reliable, and avoids complex timezone math edge cases.

---

## Failure Modes & Mitigations

| Failure | Impact | Mitigation |
|---------|--------|------------|
| Shopify API rate-limits | Missing revenue data | Retry with exponential backoff; if still failing, flag "data incomplete" in the brief |
| Amazon SP-API token expires | No Amazon data | Automated token refresh via n8n; fallback to "Amazon data unavailable" |
| Claude API down | No narrative generated | Fallback to a pre-written template with raw bullet points |
| All APIs fail | Empty brief | Do not send. Log the failure. Send a single Slack message: "Brief unavailable today — check dashboard." |
| False positive anomaly | Noise | Tune thresholds weekly based on executive feedback. Keep a "noise log" in the DB. |
| Executive changes timezone and forgets | Brief at wrong time | Send a gentle Slack reminder if timezone has not been updated in 14 days. |

---

## Keeping It Useful, Not Noisy

1. **Thresholds are explicit and tunable.** Revenue must deviate ±15% from trailing-7-day average to be flagged. Stock cover must drop below target. These thresholds live in a config table, not hardcoded.
2. **The "noise" section.** Every brief explicitly lists 1–2 things that *could* have been flagged but were not worth attention. This builds trust by showing the system knows what to ignore.
3. **Weekly feedback loop.** The executive can reply to the brief with "+" (useful) or "−" (noise). This feeds back into threshold tuning.
4. **No dashboards, no links.** The brief is self-contained. If the executive wants detail, they reply "more" and the bot sends a one-page breakdown. This prevents the brief from becoming a dashboard-in-disguise.
5. **Pause on quiet days.** If no signals cross thresholds, send a 1-line brief: "Quiet overnight. No decisions needed." This prevents alert fatigue while maintaining the habit.

---

## How a Developer Starts Tomorrow

1. Spin up n8n on Railway or a small EC2 instance.
2. Connect Shopify Admin API (read-only key) and test pulling yesterday's orders.
3. Set up PostgreSQL with a simple schema: `daily_metrics`, `anomalies`, `briefs`, `user_prefs`.
4. Write a Python script that reads the last 7 days from the DB, detects anomalies, and prints a Markdown brief.
5. Connect Claude API with a structured prompt (similar to Part 1's approach).
6. Wire Slack webhook for delivery.
7. Add the timezone-aware scheduler.
8. Run for one week, collect feedback, tune thresholds.

---

*End of architecture writeup*
