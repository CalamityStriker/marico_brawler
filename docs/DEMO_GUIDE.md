# Live demo guide

## Recommended 6–8 minute walkthrough

1. **Overview:** show outlet/SKU/history coverage, inventory status, DNC count and the data audit note (19 scenario rows; 200 inventory rows).
2. **Retailer selection:** choose an outlet not flagged DNC. Show preferred language and calling window.
3. **Identity:** start the simulated call and confirm the retailer. Point out that the purchase-history context is only returned after verification.
4. **Personalisation:** discuss the proactive replenishment suggestion; decline it once to show that it does not force an order, then ask for a specific product/price.
5. **Inventory:** request an SKU with insufficient or zero mapped-distributor stock. Show the available quantity or alternative; do not substitute another distributor's stock.
6. **Order state:** add one line, change its quantity, add a second SKU, and open review. Show the complete read-back and estimated billing value. Confirm explicitly and show the `DEMO_CAPTURED` order record.
7. **Exception handling:** show callback, complaint/human escalation and DNC. End with the 19-row scenario lab and business-impact/scale docs.

## Suggested surprise-case choices

Use one from each group to demonstrate robustness rather than rehearsing a single happy path:

- Language: start Hindi, switch to English (CS05); use typed text if browser ASR does not reliably transcribe the regional language.
- Inventory/quantity: out-of-stock SKU (CS03), exceed stock then accept the available quantity (CS13), or say “2 boxes” (CS07).
- Context/order state: change quantity after read-back (CS17/CS04), ask for ambiguous pack (CS12), or say “a few more” without a number (CS11).
- Exceptions: busy callback (CS02), incorrect prior delivery complaint (CS06), human request (CS10), or DNC request (CS16).

The Scenario Lab has one acceptance row for every supplied `CS01`–`CS19`. Because the source contains 19 rows, do not present a twentieth generated row as if it was supplied.

## Voice prerequisites

Use a modern browser that supports Web Speech APIs. Microphone access usually requires localhost or HTTPS and explicit browser permission. The text conversation works even if speech recognition is unavailable. Browser speech voices vary by OS and may not include the retailer's preferred language; use the explicit language selector and typed transcript for a deterministic demo. This is not a phone call and does not contact any synthetic phone number.

## Example utterances

- Identity: “Yes, this is the retailer.”
- Language switch: “Please tell me the price of P001.”
- SKU and quantity: “Parachute Coconut Oil 500 ml ke 15 pieces aur 200 ml ke 10 pieces.”
- Quantity change: “Make it 12 instead.”
- Box ambiguity: “P001 ke 2 boxes.”
- Confirmation: first choose review; then say “Yes, confirm this order.”
- Decline: “No, do not place it.”
- Callback: “I am busy, call me after 5 PM.”
- Complaint: “My last order arrived with the wrong quantity.”
- Opt-out: “Do not call me again.”


## High-value adversarial demonstration sequence

Use different synthetic retailers for each path and narrate the safety invariant being demonstrated:

1. **Identity and privacy:** start a call, answer as the wrong person, and show that purchase context is not revealed.
2. **DNC:** request “do not call me again”; show immediate stop and future suppression.
3. **Ambiguous SKU/pack:** request a brand without pack size and show a clarification instead of guessed SKU selection.
4. **Quantity and unit ambiguity:** say “10 boxes” and show that the system refuses to invent a box-to-piece conversion.
5. **Stock and MOQ:** request more than the mapped distributor snapshot or less than MOQ; show the constrained quantity choice.
6. **Mid-order change:** ask to change a previously read quantity; confirm the old read-back is invalidated.
7. **Human handoff:** file a complaint or request a sales representative; show that automated selling stops.
8. **Stale snapshot disclosure:** point to the 2026-11-20 stock date (8 days old on 2026-11-28) and explain why demo records retain provenance but live OMS acceptance requires a fresh stock reservation.
9. **Concurrency invariant:** show automated test evidence that simultaneous confirmations for one session produce one persisted demo order.

The voice controls use browser speech recognition/synthesis. When unavailable, use typed text; do not describe this as a carrier phone call or a dedicated production ASR/TTS deployment.


## Six surprise evaluation cases

The final evaluation brief names six surprise themes. Each has an explicit regression test and can be demonstrated live in the Scenario Lab / Call Studio:

1. **Hindi → English:** start in the retailer's preferred Hindi, then ask for Parachute 500 ml billing price in English; the language changes while the catalogue/billing source remains authoritative.
2. **Out of stock:** ask for P012 at R002; D001's snapshot shows zero, so the agent refuses the requested line and can discuss an available alternative without auto-adding it.
3. **Incorrect previous order:** state that the previous delivery had the wrong quantity; the agent opens a complaint escalation and disables further automated selling.
4. **Mid-order amendment:** add 10 Parachute 500 ml pieces, request 15 instead, review again and explicitly confirm; only 15 is persisted.
5. **Ten boxes:** request 10 boxes; because units-per-box is absent, the agent asks for sellable units and creates no draft line.
6. **Refusal + callback:** decline today's order and ask for tomorrow morning; the agent records a pending human-scheduled callback and creates no order.

All calls remain synthetic simulation sessions. These tests do not prove native speech recognition or live carrier behaviour.
