# Prototype results and validation

**Build date:** 2026-11-27  
**Dataset:** supplied Marico synthetic CSV pack  
**Scope:** functional prototype, automated acceptance suite, and runner validation. No live retailer call or real OMS transaction was performed.

## Dataset findings

- 100 retailers, 20 SKUs, 1,000 purchase-history lines, 10 distributors, 200 distributor-SKU inventory snapshots, 100 preference rows and 19 scenario rows.
- 97 source-eligible outlets after excluding 3 do-not-call records.
- 806/1,000 purchase lines (80.6%) are due by the explicitly assumed 80%-of-purchase-cycle rule. Each retailer has at least one due SKU line. This is a call-prioritisation heuristic, not evidence that the retailer's shelf is empty.
- ₹1,918,060 indicative monthly distributor-billing value from average monthly quantity × distributor billing price. This is a synthetic run-rate proxy, not realised sales, revenue or incremental uplift.
- Inventory snapshot: 141 Available, 43 Low stock and 16 Out of stock. The source snapshot is dated 2026-11-20 and must be refreshed before production use.
- Data integrity checks pass. All 10 distributor mappings cover all 20 SKUs.
- The challenge brief says 20 scenarios and 100 inventory rows; the supplied tables actually contain 19 scenario records (CS01–CS19) and 200 inventory rows. The prototype preserves and tests the supplied records rather than fabricating missing rows.

## Functional validation

- Local automated suite: **47 passed**.
- GitHub-hosted CI: unit, API and all-scenario acceptance steps passed.
- Self-hosted `marico` A100 run: GPU visibility check passed for **NVIDIA A100-SXM4-40GB (40,960 MiB, driver 550.90.07)**; full suite reported **47 passed, 1 warning in 19.61s**.
- Python compilation: `python -m compileall -q app tests` passed.
- Browser JavaScript syntax: `node --check app/static/app.js` passed.
- API smoke: `GET /health` returns `status: ok`.

Evidence:
- [GitHub Actions run — hosted tests and A100 suite](https://github.com/CalamityStriker/marico_brawler/actions/runs/46050316862)
- [GitHub repository](https://github.com/CalamityStriker/marico_brawler)

The one non-blocking warning is emitted by Starlette's test-client integration: it deprecates using `httpx` with `starlette.testclient` and recommends the `httpx2` test transport. The application test result remains green.

## What the results do not claim

- No real phone call, retailer consent, stock reservation, distributor dispatch, OMS delivery or payment was performed.
- No production telephony/OMS credentials or integrations were supplied; call sessions and order records are simulated and clearly marked as demo captures.
- The ₹1.918m monthly billing proxy is descriptive, not a sales uplift forecast.
- No GPU model training, LLM benchmark, speech-quality benchmark, or 500,000-outlet load test was performed. The A100 was used to validate the runner and execute the acceptance suite; sales, stock and order decisions remain deterministic application logic.
