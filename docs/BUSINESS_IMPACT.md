# Business impact assessment and measurement plan

## Value hypothesis

The opportunity is to make more eligible retailer conversations relevant and consistent—not to replace every field interaction. A language-aware assistant can prioritise replenishment conversations, answer routine product/pack questions, capture draft orders and route exceptions to people. Commercial benefit must be established by controlled measurement, not by the synthetic dataset's estimated billing value.

## What the supplied data suggests

- 100 synthetic outlets and 1,000 retailer/SKU purchase-history lines.
- 806/1,000 lines (80.6%) are due under an assumed 80%-of-cycle threshold.
- Only 740 of those 806 lines meet mapped distributor snapshot stock/MOQ (91.8% of due lines); 66 are not currently orderable on that snapshot.
- Three of 100 source retailers are marked DNC; 97 are not source-flagged DNC.
- ₹1,918,060 is the monthly billing-value proxy from average monthly quantities × distributor billing price. It is descriptive of the synthetic sample, not sales forecast, actual revenue or uplift.
- The source stock snapshot is 8 days old as at 2026-11-28 and outside the prototype's 3-day freshness SLA. A live pilot must refresh stock before order confirmation/reservation.

## Impact hypotheses and KPI definitions

| Outcome | Mechanism | Pilot KPI and denominator |
|---|---|---|
| Retailer engagement | Preferred language/window and purchase context | Answer rate = answered eligible attempts / eligible dial attempts; engaged rate = conversations beyond identity / answered calls |
| Calling productivity | Automated routine interactions and structured capture | Verified conversations per staffed hour; eligible attempts/hour; median conversation time |
| Order conversion | Stock-aware recommendations and clear read-back | Accepted OMS orders / verified conversations; report incomplete/cancelled orders separately |
| Average order value | Relevant multi-SKU basket and cross-sell | Net fulfilled order value / fulfilled orders; median and distribution, not mean alone |
| Assortment penetration | Relevant items not recently purchased | Active SKU count/outlet; newly activated SKUs; 30/60/90-day repeat rate |
| Cost per order | Reduce marginal call effort and rework | Telephony + ASR/TTS + model + platform + human exception cost / accepted & fulfilled orders |
| Operational quality | Deterministic validation and timely inventory | Wrong-SKU/pack, quantity correction, stock rejection, price mismatch, OMS reconciliation rate |
| Retailer experience | Non-pushy conversation, reliable opt-out and human handoff | Complaint/opt-out rate, call-back fulfilment SLA, CSAT and repeat engagement |

## Impact model — not a forecast

Use a matched retailer-level holdout or randomised retailer-level treatment design. A useful funnel is:

`Incremental accepted orders = eligible outlets × contact rate × verified-conversation rate × incremental conversion rate`

`Incremental contribution = incremental fulfilled order value × realised contribution margin – incremental telephony/AI/platform/human cost`

Do not assume conversion, AOV or assortment lift from the challenge CSV. Segment impact by state, language, outlet type, distributor, retailer segment, time window and prior salesperson touch. Account for seasonality, schemes, inventory availability and repeated attempts.

## Pilot design

1. Start with a small cohort of consenting, non-DNC outlets and one distributor cluster; keep the human process as baseline/control.
2. Freeze source data contracts and record inventory/price freshness. Integrate live stock/price APIs and OMS sandbox before any live order submission.
3. Randomise at retailer level to prevent one outlet receiving both treatment and control; predefine sample size and stop rules.
4. Audit a preplanned sample of calls/orders for language quality, SKU/pack, units, price, stock, confirmation, complaints and opt-out propagation.
5. Expand only when critical safety metrics meet thresholds and confidence intervals show a positive commercial signal after costs.

## Guardrails

Zero DNC violations; zero orders without explicit confirmation; zero deliberate oversells against commit-time live ATP; audited price accuracy; per-language SKU/quantity accuracy; human escalation coverage; OMS reconciliation; privacy/retention approval. Stop thresholds must be agreed before the pilot. The synthetic prototype cannot demonstrate these production outcomes.
