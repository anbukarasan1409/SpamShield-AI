# API

The platform API is under `/api/v1`. A running instance serves the full reference at `/api/docs` and the schema at `/api/openapi.json`. This page covers what the reference does not.

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/system/health` | Is the process running? Checks nothing else. |
| `GET /api/v1/system/ready` | Status of each service. Answers 503 only when a required one is down. |
| `POST /api/v1/detections` | Analyse one message |

There are no accounts yet, so no endpoint needs authentication. That arrives in Phase 3.

## Responses

Every response has the same outer shape. The request ID is also in the `X-Request-ID` header and in the server logs.

```json
{ "data": { }, "meta": { "request_id": "8593091c75304ceaba9987a1d71d3832" } }
```

```json
{
  "error": { "code": "validation_error", "message": "The request is not valid.", "details": [{ "field": "text", "message": "Field required" }] },
  "meta": { "request_id": "8593091c75304ceaba9987a1d71d3832" }
}
```

Rely on `code`, not on `message`.

| Code | Status | Meaning |
|---|---|---|
| `validation_error` | 422 | The input is not valid. `details` lists the fields. |
| `payload_too_large` | 413 | The request body is over the size limit |
| `rate_limited` | 429 | Too many requests. `Retry-After` says how many seconds to wait. |
| `not_found`, `method_not_allowed` | 404, 405 | No such endpoint or method |
| `internal_error` | 500 | An unexpected failure. The logs have the details. |

## Detections

```bash
curl http://localhost:8000/api/v1/detections \
  --header "Content-Type: application/json" \
  --data '{"text": "Verify now at chase-verify.xyz/login", "channel": "sms"}'
```

`text` can hold up to 20,000 characters. `channel` is `sms` (default) or `email`. The text is not stored or logged, and links in it are never opened.

| Field | Meaning |
|---|---|
| `classification` | `spam`, `legitimate`, or `undetermined` when no model is available |
| `risk` | Overall level and the version of the policy that set it. `unknown` means there was not enough to judge, not that the message is safe. |
| `model` | The model's prediction, or `null`. `calibrated: false` means that 0.8 is more suspicious than 0.6, not that 80% of such messages are spam. |
| `heuristics` | How strongly the written rules matched, from 0 to 1. Not a probability. |
| `intelligence` | Always `not_consulted` until providers are added in Phase 5 |
| `evidence` | What was found, where, and by what |
| `notices` | Limits of this result that users should be told about |

| Notice | Meaning |
|---|---|
| `model_unavailable` | Only rules were used |
| `demo_model` | The model was trained on 70 examples and is not fit for real use |
| `channel_ignored_by_model` | The model scores email the same way as SMS |
| `evidence_truncated` | The message had more than 100 different links, or more than 100 matches of one item. Flagged links are kept first. |

**Positions.** Evidence marks positions as `start` and `end` in the submitted text, counted in Unicode code points. JavaScript counts UTF-16 units, so an emoji before a match shifts its position there. Convert before slicing, for example with `Array.from(text).slice(start, end).join("")`.

The older, unversioned endpoints of the [legacy application](architecture/current-state.md#api) are separate and unchanged.
