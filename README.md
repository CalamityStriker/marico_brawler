# Marico Intelligent Sales Agent

A retailer-aware, multilingual **telecalling prototype** built against the synthetic Marico General Trade challenge dataset. It demonstrates the complete decision path from an outbound-call simulation to retailer identification, replenishment recommendations, distributor stock validation, order review, explicit confirmation, and a structured demo order.

> **Prototype boundary:** the application does not place real phone calls and does not connect to a live Marico/distributor ERP. Browser microphone/speaker support is provided where the browser implements the Web Speech APIs. Orders, callbacks, escalations and insights are persisted locally in SQLite and are clearly marked as demo records. All supplied data is synthetic.

## Run locally

Python 3.11+ is recommended.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The API health check is at `/health`; the interactive OpenAPI page is at `/docs`.

The database defaults to `marico_demo.sqlite3` in the project root. Set `MARICO_DB_PATH` to use another path. The source CSVs are loaded from `docs/` at startup and are never modified by the application.

## Prototype workflow

1. Choose an eligible retailer from the 100 fictional outlets. Source-level and runtime Do Not Call flags block call creation.
2. Start a simulated outbound call. The opening prompt verifies the answering party; purchase history is not returned in the call response until the person confirms retailer identity.
3. Review the replenishment suggestion based on purchase cadence and mapped distributor inventory. Accepting a suggestion still requires the retailer to state a quantity.
4. Ask about a SKU, pack size, MRP, distributor billing price or availability. Stock is checked against the retailer's mapped distributor—not network-wide stock.
5. Add, change or remove quantities, and accept or decline a single relevant cross-sell suggestion. A box/carton quantity is not converted because the source data does not define units per box.
6. Select **Review & request confirmation**. The agent reads back SKU, pack, quantity and estimated value. Only an explicit affirmative response after this review writes a demo order.
7. Callback requests, complaints/human escalations, Do Not Call requests and competitor-promotion insights are recorded separately.

The Scenario Lab runs the 19 actual supplied scenario rows (`CS01`–`CS19`). The source pack describes 20 scenarios, but no twentieth row was supplied; the prototype reports this discrepancy instead of inventing a test case.

## Voice and language

The Call Studio supports typed text in every environment and uses browser speech recognition / speech synthesis when available (typically Chrome over localhost or HTTPS). Language can be selected explicitly; script detection also handles common language switches. Hindi and English have local deterministic phrasebooks. Other language wording can be realised through an optional OpenAI-compatible endpoint; language realisation never controls stock, price, quantity, confirmation or escalation decisions.

Optional local model endpoint (for example, an OpenAI-compatible vLLM service hosted on an A100):

```bash
cp .env.example .env
# Set MARICO_LLM_BASE_URL, MARICO_LLM_MODEL and, if required, MARICO_LLM_API_KEY.
```

The endpoint must expose `/chat/completions`. The application uses it only to translate/realise approved response text. The policy engine remains deterministic. With no endpoint configured, the application continues to work using its built-in Hindi/English phrases and language selection.

## Run tests

```bash
pytest -q
```

The tests validate data integrity, order safety, price and inventory rules, language changes, conversation-state handling, and acceptance behaviour mapped to every supplied `CS01`–`CS19` scenario.

## Container

```bash
docker build -t marico-sales-agent .
docker run --rm -p 8000:8000 -e MARICO_DB_PATH=/app/data/marico.sqlite3 -v marico-demo:/app/data marico-sales-agent
```

For a persistent container database, set `MARICO_DB_PATH=/app/data/marico.sqlite3` in the deployment environment.

## Key docs

- [Data audit](docs/DATA_AUDIT.md)
- [Business logic](docs/BUSINESS_LOGIC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Business impact and pilot measurement](docs/BUSINESS_IMPACT.md)
- [Scale plan for 500,000 outlets/day](docs/SCALE_TO_500K.md)
- [Demo guide and scenario coverage](docs/DEMO_GUIDE.md)
- [API reference](docs/API_REFERENCE.md)
- [Production roadmap](docs/PRODUCTION_ROADMAP.md)
- [Prototype results and validation](docs/RESULTS.md)
- [A100 runner validation](docs/A100_VALIDATION.md)

## Important assumptions and controls

- `Distributor_Billing_Price_INR` is used for illustrative order value; MRP is shown as reference only.
- `Available_Stock_Units` is a distributor stock snapshot. A production system must revalidate live stock and reserve inventory transactionally at order submission.
- Purchase-cycle due-ness is a prioritisation heuristic, not a statement that the retailer is actually out of stock.
- Suggested quantity is `round(Average_Monthly_Quantity_Units × Purchase_Frequency_Days / 30)`, floored at one unit and capped at the mapped distributor snapshot. The retailer controls the final quantity.
- The data has no retailer on-hand inventory, box-to-piece conversion, live credit limit, live promotion, or delivery promise fields. The agent does not fabricate these.
- Real outbound calling requires approved telephony, lawful basis/consent, DND scrubbing, local calling-hour compliance, opt-out propagation, recording notice/retention policy and approved synthetic or consented phone identifiers.
