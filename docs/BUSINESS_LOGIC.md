# Business logic and decision policy

## 1. Who to call and when

The prototype builds a schedule-aware queue; it never dials. A retailer is eligible only when the source `Do_Not_Call_Flag` is not set and no runtime DNC request has been recorded. The candidate call is shown as in-window only when the local India time falls inside `Preferred_Calling_Window`. A request to stop calls immediately blocks subsequent sessions.

Within eligible candidates, the demo priority score is:

`10 × count(due purchase-history SKU lines) + floor(Estimated_Monthly_Sales_INR / 10,000)`

This is a transparent queue-ranking heuristic, not a validated propensity-to-buy model. A production scheduler should add contact attempts, answer rates, prior outcomes, fatigue caps, local consent/quiet hours, distributor operating hours and territory workload balancing.

## 2. What to recommend

For each historical retailer/SKU line, compare days since the last order with the retailer's preference-based purchase cycle. A line is due at 80% of the stated cycle. Rank due lines by time since last purchase, then distributor billing price; recommend only items with positive stock in the retailer's mapped distributor. The first recommendation is limited to the in-stock item with the strongest due/recency signal. A small recommendation list is also returned to the supervisor view.

The agent verifies retailer identity before the call session exposes personalised purchase history. The product catalogue is the source of truth for SKU name, pack size and prices. It checks the mapped distributor—not the highest stock anywhere in the network.

## 3. How much to recommend

The illustrative starting quantity is:

`round(Average_Monthly_Quantity_Units × Purchase_Frequency_Days / 30)`

The result is floored at one unit and capped at `Available_Stock_Units` for the mapped distributor. This approximates one purchase cycle from average monthly demand. It is a suggestion only: the retailer must state/accept the quantity. Stock is rechecked before line addition in the prototype. Production must reserve against transactional live inventory and account for pack multiples, MOQ, credit, route capacity and open orders.

Quantity language is normalised to whole sellable pieces/packs, including supported numeric and number-word expressions. Ambiguous speech triggers clarification. A box/carton is not converted to pieces because no units-per-box relationship exists in the supplied source. For Saffola Gold, the README explicitly states that one unit is a 1-litre pack.

## 4. Cross-sell and upsell

One preference-mapped cross-sell is suggested only after the retailer has engaged with an initial item. The mapping uses the `Cross_Sell_Opportunity` field and the retailer's product history. Distributor availability is checked first. The suggestion is non-pushy: it is never inserted into the basket automatically; acceptance and a separately stated quantity are required. The current prototype does not use discounting or invent promotion bundles.

## 5. Price and inventory controls

- Order value uses `Distributor_Billing_Price_INR`; MRP is displayed as reference only.
- An out-of-stock item cannot be added; an in-stock alternative may be offered.
- A request greater than the mapped distributor snapshot is held for a quantity choice. The application never silently truncates the line.
- If the retailer accepts the available quantity, it adds exactly that quantity; a new quantity can also be stated.
- Inventory freshness is displayed. The provided snapshot is dated 2026-11-20; a production flow must apply a freshness SLA and revalidate at final submission.

## 6. Confirmation, callback and escalation

No order is persisted from an unreviewed draft. The application requires a separate review action, reads back every SKU/pack/quantity and estimated billing value, and only then accepts an affirmative response. A quantity amendment changes the existing line rather than incrementing it. Demo order rows have status `DEMO_CAPTURED` and confirmation status `EXPLICIT_RETAILER_CONFIRMATION`.

Busy/refusal-to-order plus callback request creates a callback task and closes the current call. Complaint about a prior delivery and request for a human sales representative create separate escalation records. DNC requests stop the current call and block future calls. Discount requests are refused unless an approved promotion source is integrated. Competitor promotion comments are saved as insights without creating an order.

## 7. Human-in-the-loop boundaries

The agent should escalate uncertain identity, low-confidence speech, SKU ambiguity that remains unresolved, repeated quantity ambiguity, prior-order complaint, pricing/credit exceptions, unavailable delivery commitments, special discount requests and explicit human requests. The current prototype implements wrong-person stop, low-confidence repetition, SKU/quantity clarification, complaint, callback and human escalation. Production policies should include configurable confidence thresholds and an audited exception queue.
