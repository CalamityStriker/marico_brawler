# API reference

Base URL for local use: `http://127.0.0.1:8000`. Interactive schema: `/docs`.

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Service and dataset health |
| GET | `/api/dashboard` | Dataset and derived business metrics plus operational record counts |
| GET | `/api/data-quality` | Validation results, row counts and observed source discrepancies |
| GET | `/api/retailers?q=` | Search/list retailers and calling preferences |
| GET | `/api/retailers/{retailer_id}/context` | Retailer context, history, stock-aware recommendations and cross-sell |
| POST | `/api/calls` | Start a simulated call with `{ "retailer_id": "R002" }` |
| POST | `/api/calls/{call_id}/message` | Submit `{ "message": "...", "confidence": 0.95 }` |
| POST | `/api/calls/{call_id}/language` | Set `{ "language": "Hindi" }` or another supported language |
| POST | `/api/calls/{call_id}/review` | Read back the current basket and request explicit confirmation |
| GET | `/api/orders` | List demo order records |
| GET | `/api/callbacks` | List callback tasks |
| GET | `/api/escalations` | List human escalation tasks |
| GET | `/api/insights` | List competitor/promotion insights |
| GET | `/api/scenarios` | Return supplied acceptance scenarios |
| GET | `/api/call-plan` | Schedule-aware planning queue; does not dial |

## Order safety sequence

`POST /api/calls` → retailer identity response via `POST /message` → product and quantity messages → `POST /review` → affirmative `/message` after read-back → `GET /api/orders`.

The `/review` endpoint returns an order preview and marks the session as awaiting confirmation; it does not create an order. Only an affirmative response while awaiting confirmation writes the demo order. The application rejects a review with no valid line items or an unverified call.

## Error handling

- `404`: retailer or call session not found.
- `409`: DNC/eligibility conflict, no reviewable basket or other conversation state conflict.
- `403`: unverified session attempts to request confirmation.
- `422`: invalid input or unsupported language.

## Prototype limitations

Calls and conversation state are process-local; restart clears active sessions. SQLite is suitable for a single-instance prototype only. `/api/retailers/{id}/context` and the rest of the API are not authenticated; do not expose this demo to the public internet or real retailer data. Production requires auth/RBAC, audit, secure storage, a shared event/session store, OMS integration and API versioning.
