---
name: wm-secret-authoring
description: "Load when a task validates, creates or updates a Worker Management managed secret (A17/A19): checking a secret object or payload against the WM secret contract, POSTing a new secret, or publishing a new version. Do not load for consuming secrets from plugin code, worker delivery, assignments/grants/revoke, local env/file/dpapi references, or WM backend source changes."
---

# WM managed secret authoring

Validate, create and update Worker Management managed secrets through the
management API. WM validates structure and size only; payload field meaning is
agreed by the worker configuration or consumer and is out of scope here.

## When to load

Load when any observable signal is present:

- The task validates a secret object or payload JSON against the WM secret contract.
- The task creates a managed secret on WM (`POST /workers/api/v1/secrets`, A17).
- The task updates a secret by publishing a new active version
  (`POST /workers/api/v1/secrets/{name}/versions`, A19).
- The user asks to fix a field-level secret rejection or report a secret
  contract violation with the field and rule.

Stay on the fast path when:

- Plugin code only consumes a secret (`runtime.secrets.resolve("wm:<name>")`),
  assigns/grants/revokes a secret, or checks worker delivery. Use
  `plugin-secrets-templates`.
- The task uses a local `env:`, `file:`, `systemd:` or `dpapi:` reference
  instead of a WM secret.
- The task changes WM backend code, contracts, database schema or delivery
  (A20 revoke, A21/A22 assignments, A30/A31 grants).

## Inputs

- Operation: validate, create or update.
- For validate/create: candidate secret object with required `name` and
  `payload`, optional `description`.
- For update: existing `name` (URL path) and the new complete `payload`; never
  a partial payload patch and never `name` or `description` in the body.
- WM access for create/update (see Access). For update, optionally read current
  metadata first with A18 to confirm the secret exists and is active; the
  current payload is never readable.

## Outputs

- Validation report:
  `{"verdict":"pass"|"fail","violations":[{"field":"...","rule":"..."}]}`;
  `violations` is empty on pass.
- On create/update: WM `SecretDetail` response (201) or a safe error report
  with HTTP status, `error.code`, `error.details` field(s) and `request_id`.
- No local files and no secret mutation beyond the single requested A17/A19
  call. Never echo payload keys or values into reports, logs or errors.

## Secret contract

Allowed top-level fields and rules (structural validation only):

| Field | A17 create | A19 update | Rule | WM rejection |
|---|---|---|---|---|
| `name` | required | forbidden in body; path parameter | string matching `^[a-z][a-z0-9_-]{0,63}$` (lowercase slug; no slash, colon or whitespace) | 400 `INVALID_INPUT`, `details.field` = `name`; in A19 body `details.fields` = `["name"]` |
| `description` | optional, nullable | forbidden in body | `null` or string of at most 500 characters | 400 `INVALID_INPUT`, `details.field` = `description`; in A19 body `details.fields` = `["description"]` |
| `payload` | required | required | non-empty JSON object; every key is a string 1..128 characters; every value is a string; canonical UTF-8 size at most `WM_SECRET_PAYLOAD_MAX_BYTES` (default 16384) | 400 `INVALID_INPUT`, `details.field` = `payload` for shape/type/key/value; 413 `PAYLOAD_TOO_LARGE` for size |

- `additionalProperties` is false for both bodies. Any other top-level field
  (including `secret_id`, `current_version`, `status`, `versions` and unknown
  fields) is rejected: 400 `INVALID_INPUT`, `details.fields` = sorted unknown
  field names.
- Required means present with the declared type; missing, null or wrong type
  for `name` or `payload` is 400 `INVALID_INPUT` with `details.field`.
- `description` is operator metadata only. Omitted or `null` stores `null`; it
  is never inherited or updated by A19.
- On update, `payload` replaces the complete active payload; previous fields
  are not merged. WM does not interpret payload field names or values, and all
  values must be JSON strings (numbers, booleans, null, arrays and nested
  objects are rejected).
- Build canonical payload bytes from `payload` serialized as sorted-key compact
  UTF-8 JSON (`sort_keys=True`, separators `,` and `:`, `ensure_ascii=False`).
  Its UTF-8 byte length must be at most `WM_SECRET_PAYLOAD_MAX_BYTES` (default
  16384); oversize returns 413 `PAYLOAD_TOO_LARGE`. WM computes and stores
  `fingerprint = "sha256:" + lowercase hex SHA-256` of those bytes; never send
  a fingerprint in the request.

## Validate

1. Determine the operation: validate, create (A17) or update (A19).
2. Reject any top-level key outside the allowed set for that operation.
3. Check every required field and every present field against the table,
   including every payload key and value type.
4. Build the canonical payload bytes and check their UTF-8 byte size against
   `WM_SECRET_PAYLOAD_MAX_BYTES` (default 16384).
5. Report every failure as one violation with the exact field name and rule
   violated. Use the request field name as `field`; for an unknown top-level
   field use that field's name; for a payload key violation use
   `field: "payload"`. If there are no violations, return `verdict: "pass"`.

Example report for an A17 create body:

```json
{
  "verdict": "fail",
  "violations": [
    {"field": "name", "rule": "must match ^[a-z][a-z0-9_-]{0,63}$"},
    {"field": "payload", "rule": "values must be strings"}
  ]
}
```

Do not call WM when validation fails. Never print or include candidate payload
values in the validation report.

## Access (create/update)

Base URL: `https://conductor.hecvncomex.com`.

- A17 and A19 require permission `worker.manage` plus CSRF. Reads A16/A18
  require `worker.read`.
- Workspace WM access uses the scoped Cloudflare Access service token selected
  by `WM_ACCESS_ENV` (default `~/.config/cw-plugins/wm-access.env`; one
  credential file per agent, mode 600; never print, commit or share it). It
  contains `CF_ACCESS_CLIENT_ID` and `CF_ACCESS_CLIENT_SECRET`; send them as
  `CF-Access-Client-Id` and `CF-Access-Client-Secret`. The provisioned Access
  identity is `cw-plugins-agent-wm` (expires 2027-12-31) with role
  `plugin-agent` (`worker.read`, `worker.manage`); its app is scoped to
  `/workers/plugins*` and
  `/workers/api/v1/{plugins,secrets,templates,workers,enrollments,operations}*`.
  Never create, rotate or use another Cloudflare credential.

For a mutation:

1. `GET /workers/plugins` with the Access headers and a cookie jar.
2. Read the `csrf-token` meta value from the returned HTML and keep the
   `__Host-csrf` cookie set by that response.
3. Send the POST with the Access headers, the cookie jar, `X-CSRF-Token` set to
   that token, `Origin: https://conductor.hecvncomex.com`, and
   `Content-Type: application/json`.

```bash
curl -sS -b "$COOKIE_JAR" -D - \
  -H "CF-Access-Client-Id: $CF_ACCESS_CLIENT_ID" \
  -H "CF-Access-Client-Secret: $CF_ACCESS_CLIENT_SECRET" \
  -H "X-CSRF-Token: $CSRF_TOKEN" \
  -H "Origin: https://conductor.hecvncomex.com" \
  -H "Content-Type: application/json" \
  --data @secret.json \
  https://conductor.hecvncomex.com/workers/api/v1/secrets
```

If the credential file is absent or WM returns 401/403, stop and report
blocked. Do not bypass CSRF or search for another credential.

## Read endpoints

| ID | Request | Use |
|---|---|---|
| A16 | `GET /workers/api/v1/secrets` | List secret metadata (`cursor`, `limit` 1..200, default 50); never payload |
| A18 | `GET /workers/api/v1/secrets/{name}` | Metadata, versions, assignments and service grants; never payload, ciphertext, nonce or key id |

Invalid path `name` -> 400 `INVALID_INPUT` with `details.field` = `name`;
unknown secret -> 404 `NOT_FOUND`. A revoked secret remains readable as
metadata with `status: "revoked"` but cannot receive new versions.

## Create (A17)

`POST /workers/api/v1/secrets` with create body fields. On success: 201
`SecretDetail` and `Location: /workers/api/v1/secrets/{name}`; version 1 is
`active`. A duplicate `name` (including a revoked slug, which is terminal)
returns 409 `CONFLICT`. Do not silently change the `name` to work around a
conflict.

```json
{
  "name": "sql-server-main",
  "description": "Main SQL Server credentials",
  "payload": {
    "username": "<username>",
    "password": "<password>"
  }
}
```

## Update (A19)

`POST /workers/api/v1/secrets/{name}/versions` with the payload body only:
`{"payload": {...}}`. Never include `name`, `description` or any other field
in the body. On success: 201 `SecretDetail` and `Location`; the next version is
`max(version)+1` (first version 1), `current_version` advances, the previous
active version becomes `superseded`, and the new version becomes `active`.
Publishing an identical payload still creates a new version with the same
fingerprint. Unknown secret -> 404 `NOT_FOUND`; revoked secret -> 409
`CONFLICT`.

```json
{
  "payload": {
    "username": "<username>",
    "password": "<new-password>"
  }
}
```

## Response and error handling

`SecretDetail` has `secret_id`, `name`, `description`, `status`
(`active|revoked`), `current_version`, `created_at`, `updated_at`,
`revoked_at`, `versions[]`, `assignments[]` and `service_grants[]`. Each
version summary has `version`, `fingerprint`, `status`
(`active|superseded|revoked`), `algorithm`, `created_at`, `activated_at`,
`superseded_at` and `revoked_at`; responses never contain payload, ciphertext,
nonce or key id. WM errors use the envelope
`{"error":{"code","message","request_id","details?"}}`.

| Status / code | Action |
|---|---|
| 201 | Success; return the `SecretDetail` and `Location` |
| 400 `INVALID_INPUT` | Report `details.field` or `details.fields`; fix the input and retry only if the user asks |
| 401 `UNAUTHENTICATED` / `GATEWAY_TRUST_DENIED` | Stop; fix or report WM access |
| 403 `FORBIDDEN` / `CSRF_FAILED` | Stop; report permission or CSRF failure |
| 404 `NOT_FOUND` | A19/read: unknown secret |
| 409 `CONFLICT` | A17 duplicate/terminal slug; A19 revoked secret |
| 413 `PAYLOAD_TOO_LARGE` | Request body over 1 MiB or canonical payload over `WM_SECRET_PAYLOAD_MAX_BYTES` |
| 415 `UNSUPPORTED_MEDIA_TYPE` | Send `Content-Type: application/json` |
| 429 `RATE_LIMITED` | Honor `Retry-After`; management mutations are limited to 60/min per actor |
| 500 `INTERNAL_ERROR` / 503 `SERVICE_UNAVAILABLE` | Report safely; retry only with backoff and honor `Retry-After` |

- The management request body limit is 1 MiB. Keep payload keys and values out
  of logs, error text, reports and audit metadata; WM audits only safe metadata
  (`secret_id`, `secret_name`, `version`, `fingerprint`).
- On error, report the HTTP status, `error.code`, the field detail and
  `request_id`; never echo payload values into the report.

## Assumptions

- This skill treats `endpoint-catalog.md` A17/A19, `openapi.yaml` and
  `validators.py` as the caller contract and follows the sibling
  `wm-template-authoring` SKILL.md layout; WM validates structure and size only,
  while payload field meaning and required fields are consumer-defined.

## Sources of truth

- `ComEx-Conductor-WM/docs/contracts/worker-secrets-contract.md` (worker
  delivery and consumer behavior)
- `ComEx-Conductor-WM/docs/contracts/endpoint-catalog.md` A16–A19
- `ComEx-Conductor-WM/docs/contracts/openapi.yaml` (`CreateSecretRequest`,
  `PublishSecretVersionRequest`, `SecretPayload`, `SecretDetail`,
  `SecretVersion`, `SecretSummary`)
- `ComEx-Conductor-WM/docs/contracts/database-contract.md` §4.13–4.14
- `ComEx-Conductor-WM/docs/contracts/error-contract.md` §1–3 and
  `authentication-contract.md` §4
- `ComEx-Conductor-WM/worker-management/backend/worker_management/validators.py`
  (`secret_name`, `canonical_secret_payload`, `validate_secret_create_body`,
  `validate_secret_version_body`)
- `ComEx-Conductor-WM/worker-management/backend/worker_management/security.py`
  (`SECRET_NAME_RE`)

## Adjacent skills

- `plugin-secrets-templates` — consuming secrets in plugin code, worker
  assignments/grants and local-vs-WM source checks.
- `writing-skills` — only when editing this skill file.
