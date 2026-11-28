# API reference

Local base URL: `http://127.0.0.1:8000`. Interactive OpenAPI: `/docs`.

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Service and dataset health |
| GET | `/api/dashboard` | Dataset metrics, due vs stock-feasible lines, snapshot freshness and operational counts |
| GET | `/api/data-quality` | Validation checks, row counts and source discrepancies |
| GET | `/api/model-status` | Optional local NLU state, selected device, last safe metrics and fallback counters (no secrets) |
| GET | `/api/retailers?q=` | Search/list synthetic retailers with DNC/window metadata |
| GET | `/api/retailers/{retailer_id}/context` | Retailer history, preference, mapped-distributor recommendations and snapshot provenance |
| POST | `/api/calls` | Start a simulated call: `{ "retailer_id": "R002" }` |
| POST | `/api/calls/{call_id}/message` | Submit a transcript and optional ASR confidence: `{ "message": "...", "confidence": 0.95 }` |
| POST | `/api/calls/{call_id}/language` | Set a supported language |
| POST | `/api/calls/{call_id}/review` | Read back draft and request explicit confirmation |
| POST | `/api/calls/{call_id}/end` | Close a simulated call and discard unsubmitted draft |
| GET | `/api/orders` | List captured demo orders with inventory provenance |
| GET | `/api/callbacks` | List callback tasks |
| GET | `/api/escalations` | List human escalation tasks |
| GET | `/api/insights` | List competitor/promotion insights |
| GET | `/api/scenarios` | Return the 19 supplied source scenarios |
| GET | `/api/call-plan` | Schedule-aware planning queue; never dials |

## Order safety sequence

`POST /api/calls` → identity verification through `/message` → SKU/pack/quantity messages → `/review` → separate affirmative response after read-back → `GET /api/orders`.

`/review` never creates an order. It reads back every line and estimated value, and includes stock snapshot date/age plus `live_stock_recheck_required: true`. Only explicit confirmation while awaiting that exact read-back writes a `DEMO_CAPTURED` order. It does not reserve stock or submit to a real OMS. The current source snapshot is stale as at 2026-11-28; the demo marks this, and a production commit must refresh and reserve live ATP.

## Session and persistence model

Call state is in process memory with a per-call lock. Transcript history is capped at 80 messages. Idle active sessions expire after 30 minutes; closed sessions expire after 5 minutes. This bounds the single-process prototype but does not survive process restart and is not a multi-worker session store. Demo orders, callbacks, escalations, insights and run-time DNC overrides are stored in SQLite.

## Error handling

- `404`: retailer or call session not found.
- `409`: DNC/eligibility conflict, no reviewable basket or other state conflict.
- `403`: unverified session attempts to request order review, or closed/human-handled session.
- `422`: invalid input or unsupported language.

## Limitations

Endpoints are unauthenticated and not suitable for public internet or real retailer data. SQLite/process-local sessions are single-instance demo infrastructure. Production requires auth/RBAC, rate limiting, audit, secure storage, distributed session/event state, consent/opt-out service, telephony, OMS integration and API versioning.
