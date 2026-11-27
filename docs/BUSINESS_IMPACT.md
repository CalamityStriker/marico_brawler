# Business impact assessment and measurement plan

## Value hypothesis

The objective is not to replace every human interaction. It is to increase the number of timely, relevant retailer conversations while preserving human judgement for exceptions. A personalised, language-aware agent can make routine replenishment outreach more consistent, reduce manual lookup time, capture order intent in structured fields and surface assortment opportunities that a short transactional call may miss.

## Baseline signals from the synthetic pack

- 100 fictional outlets, 97 not marked DNC in source data.
- 1,000 historical retailer-SKU rows across 20 SKUs and 10 mapped distributors.
- 806/1,000 purchase lines (80.6%) pass the 80%-of-usual-cycle due heuristic; each of the 100 outlets has at least one such line.
- ₹1,918,060 estimated monthly distributor-billing run-rate from average monthly quantities × billing price. This is descriptive synthetic data, not realised revenue or an incremental sales estimate.
- 200 distributor-SKU snapshot rows: 141 Available, 43 Low stock and 16 Out of stock.
- 10 preferred languages, 3 source DNC outlets and calling windows ranging from 10:00 to 19:00.

## How value could be created

| Business outcome | Mechanism | Pilot KPI / definition |
|---|---|---|
| Retailer engagement | Personalised opening, correct language and preferred calling window | Answer rate = answered eligible calls / eligible dial attempts; engagement = conversations beyond identity step / answered calls |
| Calling productivity | Automated routine calls and structured note capture | Productive conversations per agent-hour; completed eligible attempts per calling-hour; median call duration |
| Order conversion | Stock-aware suggestions, fast product answers and explicit order review | Conversion = confirmed orders / verified conversations; track cancellations separately |
| Average order value | Replenishment plus preference-relevant cross-sell | AOV = net confirmed order value / confirmed orders; report distribution and median, not only mean |
| Assortment penetration | Recommend in-stock relevant SKUs not recently purchased | Active SKU count per retailer; cross-sell acceptance and repeat-purchase rates |
| Cost per order | Lower marginal call handling and fewer repeated lookups | Total telephony + model + platform + human exception cost / successfully accepted orders |
| Reliability | Correct data and controls | Stock oversell rate, wrong-SKU rate, price error rate, confirmation defect rate, escalation precision |
| Retailer experience | Respectful contact and clear controls | Complaint rate, opt-out rate, repeat contact rate, CSAT/retailer feedback |

## Impact model (do not mistake for a forecast)

For a pilot, measure incremental accepted orders against a matched holdout group or a randomised retailer-level treatment design. A useful decomposition is:

`Incremental orders = eligible outlets × contact rate × verified-conversation rate × conversion rate uplift`

`Incremental gross contribution = incremental order value × realised contribution margin – incremental operating cost`

Do not assume a lift in conversion or AOV without a controlled experiment. Segment results by state, language, retailer type, distributor, segment and time window. Account for seasonality, promotions, distributor stock-outs, existing salesperson contact and repeat attempts.

## Pilot design

1. Start with a small, consenting set of non-DNC outlets and one distributor cluster. Keep existing human process as a control/override.
2. Freeze price, promotion, consent and stock data contracts; baseline inventory freshness and OMS reconciliation.
3. Run the agent on a limited share of eligible calls. Randomise at retailer level to avoid the same outlet receiving both treatments.
4. Audit a statistically planned sample of transcripts and orders for language, hallucination, stock compliance, correct SKU/pack, quantity and confirmation.
5. Expand only after non-inferiority/safety thresholds and a positive commercial signal are observed. Report confidence intervals and sample sizes.

## Guardrail metrics

A production pilot should require zero orders without explicit confirmation, zero deliberate oversells against the live available-to-promise response, zero calls to opted-out/DNC records, a very low critical price/SKU error rate, and auditable human handoff. Define stop thresholds before pilot launch. This synthetic demo cannot establish these production metrics.
