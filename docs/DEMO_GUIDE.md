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
