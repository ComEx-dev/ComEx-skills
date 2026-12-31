---
name: wm-template-authoring
description: "Load when a task validates, creates or updates a Worker Management query template (A24/A27): checking a template object against the WM template contract, POSTing a new template, or publishing a new immutable version. Do not load for consuming templates from plugin code, worker bundle delivery, assignments/grants/revoke, local queries YAML, or WM backend source changes."
---

# WM query template authoring

Validate, create and update Worker Management query templates through the
management API. WM validates structure only; it never parses or executes SQL
and does not own SQL resources or policies.

## When to load

Load when any observable signal is present:

- The task validates a template object or template JSON against the WM contract.
- The task creates a query template on WM (`POST /workers/api/v1/templates`, A24).
- The task updates a query template by publishing a new immutable version
  (`POST /workers/api/v1/templates/{template_id}/versions`, A27).
- The user asks to fix a field-level template rejection or report a template
  contract violation with the field and rule.

Stay on the fast path when:

- Plugin code only consumes a template (`runtime.sql.*(..., template_id=...)`),
  assigns/grants/revokes a template, or checks worker delivery. Use
  `plugin-secrets-templates`.
- The task edits local worker `queries` YAML instead of WM
  (`host.template_source: local`).
- The task changes WM backend code, contracts, database schema or delivery
  (A34 revoke, A28/A29 assignments, A32/A33 grants).

## Inputs

- Operation: validate, create or update.
- For validate/create: candidate template object with `title`, `sql`,
  `resource_id`, `policy_id`, optional `description`, `parameters`, `limits`;
  create also needs `template_id`.
- For update: existing `template_id` (URL path) and the full new version
  content; never a partial patch.
- WM access for create/update (see Access). For update, optionally read current
  content first with A25 then A26.

## Outputs

- Validation report:
  `{"verdict":"pass"|"fail","violations":[{"field":"...","rule":"..."}]}`;
  `violations` is empty on pass.
- On create/update: WM `TemplateDetail` response (201) or a safe error report
  with HTTP status, `error.code`, `error.details` field(s) and `request_id`.
- No local files and no template mutation beyond the single requested A24/A27
  call.

## Template contract

Allowed top-level fields and rules (structural validation only):

| Field | A24 create | A27 update | Rule | WM rejection |
|---|---|---|---|---|
| `template_id` | required | forbidden in body; path parameter | string matching `^[a-z0-9][a-z0-9._-]{1,63}$` | 400 `INVALID_INPUT`, `details.field` = `template_id`; in A27 body `details.fields` = `["template_id"]` |
| `title` | required | required | string, 1..200 characters | 400 `INVALID_INPUT`, `details.field` |
| `description` | optional, default `""` | optional, default `""` | string, at most 2000 characters | 400 `INVALID_INPUT`, `details.field` |
| `sql` | required | required | non-empty string; at most 65536 characters (OpenAPI `maxLength`) and at most 65536 UTF-8 bytes (database check); included in the canonical content cap below | 400 `INVALID_INPUT`, `details.field` for type/empty; 413 `PAYLOAD_TOO_LARGE` for size |
| `parameters` | optional, default `[]` | optional, default `[]` | JSON array; every item is a JSON object; contents opaque | 400 `INVALID_INPUT`, `details.field` |
| `limits` | optional, default `{}` | optional, default `{}` | JSON object; contents opaque | 400 `INVALID_INPUT`, `details.field` |
| `resource_id` | required | required | string matching template slug `^[a-z0-9][a-z0-9._-]{1,63}$` | 400 `INVALID_INPUT`, `details.field` |
| `policy_id` | required | required | string matching template slug `^[a-z0-9][a-z0-9._-]{1,63}$` | 400 `INVALID_INPUT`, `details.field` |

- `additionalProperties` is false for both bodies. Any other top-level field
  (including `checksum`, and `template_id` in an A27 body) is rejected: 400
  `INVALID_INPUT`, `details.fields` = sorted unknown field names.
- Required means present with the declared type; missing, null or wrong type is
  400 `INVALID_INPUT` with `details.field`.
- `description`, `parameters` and `limits` defaults apply when omitted. On
  update, send the full version content; omitted optional fields take their
  defaults and are not inherited from the previous version.
- WM does not parse, validate or execute `sql`. `resource_id` and `policy_id`
  are structural references resolved later by the worker against local config.
  `parameters` and `limits` are shape-checked only.
- Build canonical version content from `{title, description, sql, parameters,
  limits, resource_id, policy_id}` with defaults applied, serialized as
  sorted-key compact UTF-8 JSON (`sort_keys=True`, separators `,` and `:`,
  `ensure_ascii=False`). Its UTF-8 byte length must be at most
  `WM_TEMPLATE_CONTENT_MAX_BYTES` (default 65536); oversize returns 413
  `PAYLOAD_TOO_LARGE`. WM computes and stores
  `checksum = "sha256:" + lowercase hex SHA-256` of those bytes; never send
  `checksum` in the request.

## Validate

1. Determine the operation: validate, create (A24) or update (A27).
2. Reject any top-level key outside the allowed set for that operation.
3. Check every required field and every present field against the table.
4. Build the canonical version content with defaults applied and check its
   UTF-8 byte size against `WM_TEMPLATE_CONTENT_MAX_BYTES` (default 65536).
5. Report every failure as one violation with the exact field name and rule
   violated. Use the request field name as `field`; for an unknown top-level
   field use that field's name; for the aggregate canonical size cap use
   `field: "content"`. If there are no violations, return `verdict: "pass"`.

Example report for an A24 create body:

```json
{
  "verdict": "fail",
  "violations": [
    {"field": "template_id", "rule": "must match ^[a-z0-9][a-z0-9._-]{1,63}$"},
    {"field": "checksum", "rule": "unknown top-level field; allowed fields for A24: description, limits, parameters, policy_id, resource_id, sql, template_id, title"}
  ]
}
```

Do not call WM when validation fails.

## Access (create/update)

Base URL: `https://conductor.hecvncomex.com`.

- A24 and A27 require permission `worker.manage` plus CSRF. Reads A23/A25/A26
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
  --data @template.json \
  https://conductor.hecvncomex.com/workers/api/v1/templates
```

If the credential file is absent or WM returns 401/403, stop and report
blocked. Do not bypass CSRF or search for another credential.

## Read endpoints

| ID | Request | Use |
|---|---|---|
| A23 | `GET /workers/api/v1/templates` | List template metadata (`cursor`, `limit` 1..200, default 50) |
| A25 | `GET /workers/api/v1/templates/{template_id}` | Metadata, version summaries, assignments, service grants; never SQL/parameters/limits |
| A26 | `GET /workers/api/v1/templates/{template_id}/versions/{version}` | One immutable version including `sql`, `parameters`, `limits` |

Invalid path `template_id` → 400 `INVALID_INPUT` with `details.field` =
`template_id`; unknown template or version → 404 `NOT_FOUND`.

To update from the current content: A25 returns `current_version`; A26 for that
version returns the full content.

## Create (A24)

`POST /workers/api/v1/templates` with create body fields. On success: 201
`TemplateDetail` and `Location: /workers/api/v1/templates/{template_id}`;
version 1 is immutable. A duplicate `template_id` (including a revoked slug,
which is terminal) returns 409 `CONFLICT`. Do not silently change the
`template_id` to work around a conflict.

```json
{
  "template_id": "active-users",
  "title": "Active users",
  "sql": "SELECT id, email FROM users WHERE active = true",
  "resource_id": "sql-server-main",
  "policy_id": "sql-readonly"
}
```

## Update (A27)

`POST /workers/api/v1/templates/{template_id}/versions` with the full version
body: `title`, `description?`, `sql`, `parameters?`, `limits?`,
`resource_id`, `policy_id`. Never include `template_id` or `checksum` in the
body. On success: 201 `TemplateDetail` and `Location`; next version is
`max(version)+1` (first version 1), `current_version` advances, prior versions
stay immutable. Publishing identical content still creates a new version with
the same checksum. Unknown template → 404 `NOT_FOUND`; revoked template → 409
`CONFLICT`.

```json
{
  "title": "Active users",
  "description": "Active users only",
  "sql": "SELECT id, email FROM users WHERE active = true",
  "parameters": [],
  "limits": {},
  "resource_id": "sql-server-main",
  "policy_id": "sql-readonly"
}
```

## Response and error handling

`TemplateDetail` has `template_id`, `current_version`, `status`,
`revoked_at`, `created_at`, `updated_at`, `versions[]`,
`assignments[]` and `service_grants[]`. Each version summary has `version`,
`title`, `description`, `resource_id`, `policy_id`, `checksum`,
`created_by` and `created_at`; summaries omit SQL, parameters and limits.
WM errors use the envelope
`{"error":{"code","message","request_id","details?"}}`.

| Status / code | Action |
|---|---|
| 201 | Success; return the `TemplateDetail` and `Location` |
| 400 `INVALID_INPUT` | Report `details.field` or `details.fields`; fix the input and retry only if the user asks |
| 401 `UNAUTHENTICATED` / `GATEWAY_TRUST_DENIED` | Stop; fix or report WM access |
| 403 `FORBIDDEN` / `CSRF_FAILED` | Stop; report permission or CSRF failure |
| 404 `NOT_FOUND` | A27/read: unknown template or version |
| 409 `CONFLICT` | A24 duplicate/terminal slug; A27 revoked template |
| 413 `PAYLOAD_TOO_LARGE` | Request body over 1 MiB or canonical content over `WM_TEMPLATE_CONTENT_MAX_BYTES` |
| 415 `UNSUPPORTED_MEDIA_TYPE` | Send `Content-Type: application/json` |
| 429 `RATE_LIMITED` | Honor `Retry-After`; management mutations are limited to 60/min per actor |
| 500 `INTERNAL_ERROR` / 503 `SERVICE_UNAVAILABLE` | Report safely; retry only with backoff and honor `Retry-After` |

- The management request body limit is 1 MiB. Keep SQL, parameters and limits
  out of logs, error text and audit metadata; WM audits only safe metadata
  (`template_id`, `version`, `checksum`).
- On error, report the HTTP status, `error.code`, the field detail and
  `request_id`; never echo SQL or parameter values into the report.

## Assumptions

- WM validates structure and size only; SQL validity, parameter semantics,
  limits keys and resource/policy existence are worker-local and out of scope.
- The contract bounds `sql` by OpenAPI `maxLength: 65536` and by the database
  check `octet_length(sql) <= 65536`; this skill requires both the character
  length and the UTF-8 byte length to be at most 65536.

## Sources of truth

- `ComEx-Conductor-WM/docs/contracts/worker-templates-contract.md` (bundle
  fields and worker-side validation)
- `ComEx-Conductor-WM/docs/contracts/endpoint-catalog.md` A23–A27
- `ComEx-Conductor-WM/docs/contracts/openapi.yaml` (`CreateTemplateRequest`,
  `PublishTemplateVersionRequest`, `TemplateParameters`, `TemplateLimits`,
  `TemplateDetail`, `TemplateVersion`, `TemplateVersionSummary`)
- `ComEx-Conductor-WM/docs/contracts/database-contract.md` §4.16–4.17
- `ComEx-Conductor-WM/docs/contracts/error-contract.md` §1–3 and
  `authentication-contract.md` §4
- `ComEx-Conductor-WM/worker-management/backend/worker_management/validators.py`
  (`template_id`, `template_version_content`, `validate_template_create_body`,
  `validate_template_version_body`)

## Adjacent skills

- `plugin-secrets-templates` — consuming templates in plugin code, worker
  assignments/grants and local-vs-WM template source checks.
- `writing-skills` — only when editing this skill file.
