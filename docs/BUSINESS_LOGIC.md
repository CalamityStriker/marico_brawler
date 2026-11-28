# Business logic and decision policy

## 1. Who to call and when

The queue is a planning aid and the Call Studio is a simulation. The prototype does not dial. Source and run-time DNC both block call creation. The queue separately reports whether the retailer is inside the preferred calling window in `Asia/Kolkata`; `eligible_for_demo_call` means only “not DNC-blocked”, not permission to place a production call.

The transparent demo priority score is:

`12 × stock-feasible due SKU lines + floor(Estimated_Monthly_Sales_INR / 10,000)`

Rows are ordered by DNC status, preferred window open first, stock-feasible due-line count, priority score and retailer ID. The score is an explainable queue heuristic—not a conversion propensity model. A production scheduler must also include consent/legal basis, quiet hours, contact-attempt caps, recent outcomes, salesperson ownership, distributor working hours, campaign rules and fatigue/opt-out policy.

## 2. What is due, what is orderable

A retailer/SKU purchase line is marked due when:

`Days_Since_Last_Order >= 0.8 × Purchase_Frequency_Days`

This 80% cadence threshold is an explicit prioritisation assumption. It does not infer shelf inventory; the dataset has no retailer on-hand stock or sell-through.

A due line is **stock-feasible** only when the retailer's mapped distributor has `Available_Stock_Units >= MOQ_Units` for that SKU. For the supplied data:

- 806 of 1,000 purchase lines are due (80.6%).
- 740 of those due lines meet the mapped-distributor stock/MOQ test.
- 66 due lines are currently not orderable from that snapshot.

The two counts must not be conflated. Replenishment urgency does not guarantee supply.

## 3. Recommendation ranking

For each retailer/SKU history row, the prototype computes an explainable score:

- 45% cadence urgency: due-ratio signal above the 0.8 threshold, scaled and clipped;
- 20% preferred-brand match;
- 15% stability between the last and previous order quantities;
- 20% mapped-distributor stock coverage relative to estimated one-cycle demand.

Only due rows with stock at or above MOQ enter the recommendation set. The top six are available to the context panel; the first suitable item can be raised after identity verification. The score is a transparent heuristic and has no learned labels or demonstrated uplift. A controlled pilot should test whether its ranking improves accepted orders, assortment or contribution versus simple baselines.

## 4. How much to recommend

The base demand proxy is:

`round(Average_Monthly_Quantity_Units × Purchase_Frequency_Days / 30)`

The suggested units are:

`min(Available_Stock_Units, max(base demand proxy, MOQ_Units))`

A suggestion is surfaced only when stock is at least MOQ. The retailer controls the final quantity; the agent asks rather than auto-adding. This estimates one normal purchase cycle from the supplied history, not a forecast of current shelf stock. Production should incorporate open orders, retailer on-hand, route schedules, pack multiples, credit, expiry and live available-to-promise stock.

Quantity parsing accepts supported number words and explicit units. Pack-size numerals such as `500 ml` are not treated as order quantities. A box/carton request remains unresolved because the source has no units-per-box conversion; the agent asks for sellable units/packs. Saffola Gold is explicitly represented as one-litre packs, so 10 litres = 10 units per the source README.

## 5. Cross-sell and upsell

One preference-mapped cross-sell may be suggested after the first valid basket line. The candidate comes from `Cross_Sell_Opportunity` and purchase history, and it is checked against the retailer's mapped distributor and MOQ. The suggestion is never added automatically: the retailer must accept and state the quantity. No invented promotions, discounts or bundles are offered.

## 6. Price, stock and order controls

- `Distributor_Billing_Price_INR` drives order-value arithmetic. MRP is reference information only.
- Inventory is always resolved using the distributor mapping in `Retailer_Master`, not the most stocked distributor in the network.
- Quantity greater than mapped snapshot stock is held for a new quantity decision; the agent does not silently truncate it.
- MOQ is validated at addition and again before final confirmation.
- Stock is re-read from the current in-process dataset before demo persistence. It is still a synthetic snapshot, not a live ERP call or a reservation.
- Every call and order exposes snapshot date/age. The prototype freshness SLA is 3 days. The supplied 2026-11-20 snapshot is 8 days old on 2026-11-28; demo capture can proceed with that provenance visible, but live order acceptance must be blocked until stock is refreshed and reserved by the OMS.

## 7. Read-back, callback and escalation

Order review reads back every SKU, pack, quantity and estimated billing total, plus the snapshot date/age and absence of a live reservation. A separate explicit affirmative response is required after that read-back. A quantity revision invalidates the earlier confirmation state. A per-call lock and atomic persistence path prevent concurrent confirmation requests from creating duplicate demo orders.

Busy/callback requests create a callback task and close the current call. Prior-order complaints and explicit human requests create escalations and disable automated selling on that call. DNC stops the current call and blocks future sessions. Discount requests are refused absent an approved promotion source. Competitor promotion comments are recorded as insights without inventing a price match.

## 8. Model and human-in-the-loop boundaries

The optional pretrained multilingual parser is invoked only for otherwise unclassified utterances; deterministic markers and pending order-state slots are handled without model generation. It emits typed intent/slot candidates, never consent or commercial facts. Low confidence, invalid SKU tuples, ambiguous pack sizes, missing quantities and model failures return to clarification/fallback. Human escalation is required for complaints, explicit handoff, unresolved identity, repeated ASR ambiguity, pricing/credit exceptions or unsupported requests.
