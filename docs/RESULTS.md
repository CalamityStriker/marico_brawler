# Prototype results and validation

**Build date:** 2026-11-27. **Dataset:** supplied synthetic CSV pack. **Scope:** local functional prototype and automated tests; no live telephony, real retailer contact or live OMS transaction was performed.

## Results observed from the data

- 100 retailers, 20 SKUs, 1,000 purchase-history lines, 10 distributors, 200 inventory snapshots, 100 preference rows and 19 scenario rows.
- 97 source-eligible outlets after excluding 3 DNC records.
- 806/1,000 purchase lines are due by the explicitly assumed 80%-of-cycle rule; each retailer has at least one due line.
- ₹1,918,060 estimated monthly billing value from average monthly quantity × distributor billing price; descriptive run-rate only.
- Inventory: 141 Available, 43 Low stock, 16 Out of stock. Latest source snapshot: 2026-11-20.
- Data integrity checks pass; all 10 distributor mappings cover all 20 SKUs.

## Functional validation

The local automated suite currently reports **47 passing tests** (`pytest -q`). It covers the data contract, primary/foreign keys, inventory and price checks, retailer identity, DNC, stock constraints, quantity changes, box ambiguity, billing price, callback, complaint and human escalation, cross-sell acceptance, multi-SKU utterances, explicit confirmation and all 19 supplied `CS01`–`CS19` acceptance scenarios, API health/data-quality checks, and the identity-gated proactive recommendation / decline flow.

Additional static checks:

- Python bytecode compilation: `python -m compileall -q app tests`
- Browser JavaScript syntax: `node --check app/static/app.js`
- API health smoke: `GET /health` returns service status `ok` (also run in CI).

## What this result does not claim

The local 41-test result is not yet a GitHub Actions result. The A100 runner check is triggered by the repository workflow and must be read from the actual Actions run before claiming GPU validation. The project does not use the GPU to train a model; the optional A100 use case is inference via an OpenAI-compatible endpoint. No real call, retailer consent, distributor stock reservation, OMS delivery or commercial uplift was measured.
