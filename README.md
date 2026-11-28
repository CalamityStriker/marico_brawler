# Marico Intelligent Sales Agent

A retailer-aware, multilingual **telecalling prototype** built against the synthetic Marico General Trade challenge dataset. It demonstrates the complete decision path from an outbound-call simulation to retailer identification, replenishment recommendations, distributor stock validation, order review, explicit confirmation, and a structured demo order.

> **Prototype boundary:** the application does not place real phone calls and does not connect to a live Marico/distributor ERP. Browser microphone/speaker support is provided where the browser implements the Web Speech APIs. Orders, callbacks, escalations and insights are persisted locally in SQLite and are clearly marked as demo records. All supplied data is synthetic.

## Run locally

Python 3.11+ is recommended. The deterministic prototype runs without a model or GPU.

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

The Scenario Lab runs the 19 actual supplied scenario rows (`CS01`–`CS19`), and the automated suite separately covers all six stated surprise-test themes. The source pack describes 20 scenarios, but no twentieth row was supplied; the prototype reports this discrepancy instead of inventing a test case.

## Voice and language

The Call Studio supports typed text in every environment and uses browser speech recognition / speech synthesis when available (typically Chrome over localhost or HTTPS). Language can be selected explicitly; script detection also handles common language switches. Hindi and English have local deterministic phrasebooks. Other language wording can be realised through an optional OpenAI-compatible endpoint; language realisation never controls stock, price, quantity, confirmation or escalation decisions.

Optional local model endpoint (for example, an OpenAI-compatible vLLM service hosted on an A100):

```bash
cp .env.example .env
# Set MARICO_LLM_BASE_URL, MARICO_LLM_MODEL and, if required, MARICO_LLM_API_KEY.
```

The endpoint must expose `/chat/completions`. The application uses it only to translate/realise approved response text. The policy engine remains deterministic.

## Optional pretrained multilingual NLU on the A100

The local inference adapter can also parse otherwise-unclassified text into intent/slot candidates and translate trusted policy responses. It is disabled by default. The model cannot set stock, price, SKU truth, order quantity, DNC, or confirmation state.

```bash
pip install -r requirements-gpu.txt
# In .env, enable only after the GPU stack is available:
MARICO_NLU_MODEL=Qwen/Qwen3-8B
MARICO_NLU_CONFIDENCE=0.82
```

`Qwen/Qwen3-8B` is an 8.2B-parameter Apache-2.0 model whose model card describes support for 100+ languages/dialects; the implementation uses Qwen3's non-thinking mode for this bounded classification/translation task and pins Transformers 4.51.3. See the [official model card](https://huggingface.co/Qwen/Qwen3-8B). A fixed synthetic 121-example holdout tests intent/slots across 11 language groups, with separate protected-value translation integrity checks:

```bash
python scripts/evaluate_nlu.py --model Qwen/Qwen3-8B --require-cuda --output docs/nlu_gpu_evaluation.json
```

The provided synthetic tables do not justify custom fine-tuning: they contain no real call audio, human-reviewed transcripts or sufficiently large independent utterance labels. The A100 is therefore used for pretrained inference evaluation, not training. Production language quality still requires native-speaker review and consented field audio.

## Runtime diagnostics

`/api/model-status` shows whether the optional NLU is configured/loaded, the selected device and deterministic fallback counters. It never returns API keys. `/api/dashboard` and Call Studio disclose the dated distributor snapshot; the supplied snapshot is 8 days old as at 2026-11-28 and must be refreshed before any real order can be accepted.

## Run tests

```bash
pytest -q
```

The tests validate the full distributor/SKU stock matrix, price/MOQ rules, adversarial order-state transitions, DNC/handoff/callback controls, concurrent duplicate-confirmation protection, session lifecycle, multilingual slot protection and all supplied `CS01`–`CS19` scenarios. See [Validation and testing](docs/VALIDATION_AND_TESTING.md) for the 115-test result, six explicit surprise-scenario acceptance tests, reproducible local/A100 API benchmarks and 500k-attempt occupancy model.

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
- [A100 runner and model validation](docs/A100_VALIDATION.md)
- [Model selection and training decision](docs/MODEL_SELECTION_AND_TRAINING.md)
- [Validation and reproducible benchmarks](docs/VALIDATION_AND_TESTING.md)

## Important assumptions and controls

- `Distributor_Billing_Price_INR` is used for illustrative order value; MRP is shown as reference only.
- `Available_Stock_Units` is a distributor stock snapshot. The delivered snapshot is dated 2026-11-20 and is stale as at 2026-11-28. The prototype labels this and records provenance. A production system must refresh live stock and reserve inventory transactionally at order submission.
- Purchase-cycle due-ness is a prioritisation heuristic, not a statement that the retailer is actually out of stock.
- Suggested quantity is `min(mapped stock, max(round(Average_Monthly_Quantity_Units × Purchase_Frequency_Days / 30), MOQ_Units))`. Recommendations are only surfaced when mapped stock meets MOQ. The retailer controls the final quantity.
- The data has no retailer on-hand inventory, box-to-piece conversion, live credit limit, live promotion, or delivery promise fields. The agent does not fabricate these.
- Real outbound calling requires approved telephony, lawful basis/consent, DND scrubbing, local calling-hour compliance, opt-out propagation, recording notice/retention policy and approved synthetic or consented phone identifiers.
