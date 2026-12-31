---
name: plugin-secrets-templates
description: "Load when a ComEx plugin task names, declares, resolves, injects or consumes a secret or query template: required_env, runtime.secrets.resolve, env:/file:/systemd:/dpapi:/wm: references, password_ref/access_key_ref/secret_key_ref, runtime.sql.query/extract with template_id, template YAML under queries_dir, allowed_templates, or Worker Management secrets/templates (A16–A34) and their assignments. Before referencing any secret or template, verify it exists and is available to the worker; if not, ask the user to create it first. Do not load for generic credentials outside ComEx plugins, WM/worker backend source changes, manifest or registration edits with no secret/template fields, or raw runtime.sql sql= use without a template."
---

# Plugin secrets and templates

## When to load

Load when any observable signal is present:

- The request names a secret or template identifier, a `wm:` reference, `runtime.secrets.resolve`, `required_env`, or `runtime.sql.query`/`extract` with `template_id`.
- A plugin file or worker config contains `env:`, `file:`, `systemd:`, `dpapi:` or `wm:` in `password_ref`, `access_key_ref`, `secret_key_ref`, `session_token_ref` or `runtime.secrets.resolve(...)`.
- The task touches Worker Management managed secrets or query templates (A16–A34), their assignments, service grants, payload fields, template `allowed_templates`, `queries_dir` YAML, `host.template_source` or `template_refresh_seconds`.
- The user asks to use, add, verify, rotate, assign, render or debug a secret or template consumed by a ComEx plugin.

Stay on the fast path when:

- The request only changes `plugin.json`/`config.json` fields with no secret or template name or reference, or only validates, registers or publishes a plugin. Use `wm-plugin-config` and `validation`.
- The request only creates a new plugin scaffold with no secret/template work. Use `plugin-bootstrap`.
- The task implements or reviews the WM/worker backend itself (management routes, delivery endpoints, storage schema) rather than consuming secrets or templates from plugin code.
- The plugin runs raw `runtime.sql.query(..., sql=...)` or `runtime.sql.mutate/procedure` with no template, and no secret reference is named.
- The secret is ordinary local developer tooling outside ComEx plugins.

Before any secret or template is referenced, complete verification under Rule 0. If missing, ask the user to create it first.

## Invocation

Load this skill before editing plugin code or config: `skill` tool name `plugin-secrets-templates` (no CLI; the skill is documentation-only). Pass the plugin path, plugin id, target worker id or UUID, and the referenced secret/template when known; infer them from the repository and worker config when absent. Ask only when the worker or identifier cannot be inferred.

## Inputs

- Required: the ComEx plugin repository or file that will reference the secret/template, or the worker config file for a resource/storage secret reference.
- Required for `wm:` checks: secret/template name and target worker UUID; WM management access via the scoped Access service token (`CF_ACCESS_CLIENT_ID`/`CF_ACCESS_CLIENT_SECRET` in the file selected by `WM_ACCESS_ENV`, default `~/.config/cw-plugins/wm-access.env`). Without the token, use the local fallback under Rule 0.
- Required for local-scheme checks: the target worker host (or its environment/config) to read `env:`, `file:`, `systemd:` or `dpapi:` availability.
- Never require the plaintext secret value as an input. Never ask the user to paste it into chat; creation/publishing happens in Worker Management.

## Procedure

1. Extract every secret reference and template id from the request, diff or target files; include resource/storage config refs and `required_env` names.
2. Verify each one before writing code using Rule 0 below. Stop and ask the user to create, publish, assign or fix anything missing, revoked or unassigned. Never proceed with a placeholder.
3. Choose the consumption path:
   - Secret used by plugin logic: `runtime.secrets.resolve(ref, label=...)` inside the task invocation; for resource/storage secrets put the reference in the worker config, not in plugin code.
   - Template: `runtime.sql.query` or `runtime.sql.extract` with `template_id` and validated `parameters`; never read template files or render SQL in the plugin.
   - Worker source/assignment verification: use WM management API or local worker YAML checks; never call worker/service delivery endpoints from plugin code.
4. Make the minimum code/config change. Keep secret values out of manifest, task input/output, logs, errors, `result.report`, tests and git.
5. Verify: run the plugin's existing tests/import check; if the plugin edits manifest fields, also load `validation` and run `validate_config.py`; for templates confirm `allowed_templates` and parameter validation match the worker policy.
6. Report what was verified (name, version, assignment, status — never values), what changed, and any user action still required.

Done when every referenced secret/template is proved available to the target worker and the code uses only the documented runtime API or config reference.

## Outputs

- A pass/blocked verification result per secret/template (name/ref, active status, version, whether assigned to the worker; never payload values).
- When blocked: a precise request to the user naming the missing secret/template and the required action (create, publish version, assign, fix worker policy/source).
- When unblocked: minimal plugin code/config edits using `runtime.secrets.resolve` or `runtime.sql` with the verified template id; no generated files, no secret material.

## Rule 0 — verify before referencing (mandatory)

Before writing code, config, a test or a task payload that names a secret or
template, verify it exists **and** is available to the target worker. If it is
missing, revoked, unassigned, or unreadable, stop and ask the user to create,
publish, assign or fix it first. Never invent names, payload values or SQL, and
never substitute another secret scheme or template source silently.

**WM access from CW.Plugins Agent.** Non-interactive WM calls use the scoped
Cloudflare Access service token selected by `WM_ACCESS_ENV` (default
`~/.config/cw-plugins/wm-access.env`; one credential file per agent, mode 600;
never share it between agents, commit it or print it). It contains
`CF_ACCESS_CLIENT_ID` and `CF_ACCESS_CLIENT_SECRET`. The only provisioned
Cloudflare Access identity for WM is `cw-plugins-agent-wm`, expiring
2027-12-31; do not create or reuse credentials for agents not provisioned in
Cloudflare. Send both headers as
`CF-Access-Client-Id` / `CF-Access-Client-Secret` to
`https://conductor.hecvncomex.com`. The token's Access app is scoped to exactly
`/workers/plugins*` and
`/workers/api/v1/{plugins,secrets,templates,workers,enrollments,operations}*`;
other WM paths, such as `/workers/audit`, return `403`; the agent cannot use
them. For mutations
(`POST`/`PATCH`/`DELETE`), first `GET /workers/plugins` with a cookie jar;
capture the `csrf-token` meta value and `__Host-csrf` cookie, then send
`Cookie: __Host-csrf=<token>`, `X-CSRF-Token: <token>`, and
`Origin: https://conductor.hecvncomex.com`. WM maps the service-token client ID
to the `plugin-agent` role (`worker.read`, `worker.enroll`, `worker.approve`,
`worker.manage`; delegated task types `*`). It does not grant
`worker.audit`, `worker.rotate` or `worker.revoke`; do not widen it and do not
bypass CSRF. An Access service token authenticates only management routes on
`conductor.hecvncomex.com`. Secret payloads are write-only there: management
calls return metadata and version history, never values. Worker runtime is still
blocked: this workspace has no enrolled `wm.workers` row or worker credential,
so `worker.hecvncomex.com` delivery routes (which require the worker `apikey`)
and `wm:`/`worker_management` delivery remain unavailable until worker
enrollment is approved and exchanged. WM-managed token lifecycle is specified
in ComEx-Conductor-WM issue #88 but not implemented; this service token is
provisioned in Cloudflare and expires 2027-12-31. Agents may only read their
assigned token file: never create, rotate, revoke or delete the Cloudflare
Access service token, and never obtain or use a Cloudflare account API token.
Only the account admin rotates it in Cloudflare with a grace period and updates
that agent's `WM_ACCESS_ENV` file.

**When WM management is blocked** (the `WM_ACCESS_ENV` file or scoped service
token is absent, or WM returns `401`/`403`, or no target worker UUID is
available for assignment
checks), do not call A16–A34 and do not reference `wm:` or
`host.template_source: worker_management`: those references cannot be verified
or delivered without an active enrolled worker credential. Use a local scheme
and verify it on the worker host:
- secret: `env:`, `file:`, `systemd:` or `dpapi:` from the worker config/process;
- template: `host.template_source: local` (default) with the YAML under
  `host.queries_dir` and the policy's `allowed_templates`.
Read the worker's local config and files directly; no WM request is needed.
The `comex-worker` CLI has no local secret/template verification endpoint.
Re-enable `wm:`/`worker_management` only after worker enrollment is approved
and exchanged with an active `wm.workers` row and credential; management
metadata checks can use the service token independently.

### Secrets

| Reference | Verify before use |
|---|---|
| `wm:<name>` | `name` matches `^[a-z][a-z0-9_-]{0,63}$`. Check WM `GET /workers/api/v1/secrets/<name>` (UI: `/workers/secrets`), `status == active`, `current_version >= 1`, an active version exists, and `assignments` contains the target worker UUID. 404 means ask the user to create it (A17) and assign it (A21). If unassigned, ask the user to assign it; do not use it unassigned. The payload is write-only and never returned by management APIs — never try to read or echo it. |
| `env:NAME` | Verify the variable is set and non-empty in the worker process environment. |
| `file:/absolute/path` | Verify the absolute path exists, is readable by the worker account, is UTF-8 and non-empty. |
| `systemd:NAME` | Verify `CREDENTIALS_DIRECTORY` is set and `$CREDENTIALS_DIRECTORY/NAME` exists and is readable. |
| `dpapi:/absolute/path` | Windows only: verify the DPAPI machine-scope blob exists and is readable by the worker account. |

Also verify the target worker has Worker Management enabled for `wm:` resolution
(the plugin runner enables it) and that its identity is enrolled. If you cannot
verify a `wm:` secret (no WM management credential or no enrolled worker UUID), switch
to a local scheme verified on the worker host (see Rule 0 fallback); do not
reference the `wm:` scheme unverified. Never place a placeholder reference in
committed code. Local-scheme checks must be run on the worker host, not assumed
from the development machine.

### Templates

| Source | Verify before use |
|---|---|
| Worker Management (`host.template_source: worker_management`) | Authenticate with the scoped Access service token (Rule 0). `GET /workers/api/v1/templates/<template_id>` returns 200, `status == active`, `current_version` resolves via `GET .../versions/{v}`. `assignments` contains the target worker UUID. The target worker's local config must contain `resource_id`, `policy_id`, and the policy's `allowed_templates` must include the template id (and version when pinned). The worker must opt in to `worker_management`; there is no silent local fallback. Ask the user to publish (A24/A27), assign (A28) or fix the worker policy when missing. |
| Local (`host.template_source: local`, default) | A template YAML for the id exists under the worker's `host.queries_dir` (default `<config dir>/queries`), loads with `load_templates`, matches an existing local resource and policy, and is listed in that policy's `allowed_templates`. |

WM does not validate SQL, resources or policies; a template can exist in WM
and still fail on the worker. Verify the worker-side reference too. If the WM
template source or its worker assignment cannot be verified, use the local
source instead (see Rule 0 fallback); do not switch to `worker_management`
unverified. Never fabricate a template id or SQL; ask the user to create it
first.

## Backend contract map

Implementations read: `ComEx-Conductor-WM` (WM backend and contracts) and
`ComEx-Worker` (plugin runtime and worker client). `comex-worker-cli` has no
plugin runtime secret/template API; it only handles operator password input
(`--password-stdin`, `--password-file`).

### Two delivery surfaces — do not mix them

- **Worker surface** (what a plugin running on a worker uses indirectly):
  `GET /api/worker/v1/secrets/{name}` and `GET /api/worker/v1/templates` on
  `worker.hecvncomex.com`, authenticated with the worker's existing `apikey`.
  Assignment is by `worker_id` (A21/A28).
- **Service surface** (server-side consumers only, e.g. conductor-service):
  `GET /api/service/v1/secrets/{name}` and `GET /api/service/v1/templates` on
  the internal control host, authenticated with a service consumer key and
  authorized by separate service grants (A30–A33). Worker keys and service
  keys are not interchangeable.
- **Plugin code must not call either HTTP endpoint directly.** It uses
  `get_runtime()` services, which perform these calls with the worker identity.

## Secrets

### API structure

Management (scoped Access service token; POST also needs CSRF;
`worker.read` for GET, `worker.manage` for mutations):

| ID | Method + path | Purpose |
|---|---|---|
| A16 | `GET /workers/api/v1/secrets` | List metadata (`items[]`, `next_cursor`) |
| A17 | `POST /workers/api/v1/secrets` | Create with first version; body `{name, description?, payload}` |
| A18 | `GET /workers/api/v1/secrets/{name}` | Metadata, versions, assignments, service grants (never payload) |
| A19 | `POST /workers/api/v1/secrets/{name}/versions` | Publish new active version; body `{payload}` |
| A20 | `POST /workers/api/v1/secrets/{name}/revoke` | Revoke (terminal); body `{}` |
| A21 | `POST /workers/api/v1/secrets/{name}/assign` | Assign to worker; body `{worker_id}` (UUID) |
| A22 | `POST /workers/api/v1/secrets/{name}/unassign` | Remove worker assignment; body `{worker_id}` |

`payload` is a non-empty JSON object of string fields (field names 1..128
chars), canonical UTF-8 compact sorted-key JSON bounded by
`WM_SECRET_PAYLOAD_MAX_BYTES` (default 16 KiB). Values are write-only. Versions
are encrypted (AES-256-GCM) with exactly one `active` version; publish makes the
previous version `superseded`. Revocation clears ciphertext. A secret is
delivered only when active, assigned to the calling worker, and the worker and
credential are active (or within rotation overlap).

Worker delivery response: `{"name", "version", "fingerprint", "payload"}`
with `Cache-Control: no-store`. Unknown, unassigned, revoked and no-active-version
all return the same 404 `NOT_FOUND`. Status mapping: 400 invalid name, 401 auth,
403 `WORKER_NOT_ACTIVE`, 429 rate limited, 503 unavailable. Limit: 60 requests/min
per consumer by default (`WM_WORKER_SECRET_RATE_LIMIT_PER_MIN`).

### Worker resolution behavior

- Fetch on demand when a `wm:<name>` reference resolves; no push channel and no
  task poll/update dependency.
- Cache keyed by name/version/fingerprint in protected state
  (`state_dir/worker-management/secrets-{worker_id}.json`); reuse window is
  `host.managed_secret_cache_seconds` (default 60).
- 403/404 on a reachable check purge/stop using the cached entry (contract);
  400/401 fail closed; 429/5xx honor `Retry-After` with bounded backoff and may
  use the last-known-good cache while unreachable.
- Values are registered with the worker redactor. Never log, persist, return
  through task output/`result.report`, or send them to Conductor or metrics.

Payload selection for a plugin's `resolve()` call (`_select_value`): a
single-field payload returns that one value; a multi-field payload picks the
first present of `password`, `api_key`, `value`, `secret`, `token`, and raises
`ConfigError` / `E_CONFIG` otherwise. Prefer a single field for plugin secrets.

### How a plugin consumes secrets (secret injection)

There is **no automatic secret injection** into plugin code from the manifest.
`required_env` only lists environment variable names checked at plugin install
and runner startup; it carries no secret values and no `wm:` references. The
plugin resolves secrets explicitly at task time:

```python
from comex_worker.plugin_api import get_runtime, PluginError

def my_task(request_id: str) -> dict:
    runtime = get_runtime()
    token = runtime.secrets.resolve("wm:reports-api-token", label="reports api token")
    # use token in this operation only; never return/log/persist it
    return runtime.result.report({"request_id": request_id, "ok": True})
```

- `get_runtime()` is valid only inside a plugin task invocation.
- `resolve(ref, *, label="secret") -> str` is synchronous, supports
  `env:`, `file:`, `systemd:`, `dpapi:` and `wm:` references. Other schemes fail.
- The reference lives in plugin code or is mapped from a fixed allowlist; never
  build a reference directly from untrusted task input.
- Missing, invalid, unreadable, unsupported, unassigned or unavailable
  references raise `PluginError` with code `E_CONFIG` and a safe message; the
  value never appears in the error. `label` is the safe name in that message.
- Keep the value in a local variable for the operation that needs it; the
  redactor is a safety net, not permission to log or return it.
- Worker config references (e.g. `password_ref: wm:sql-server-main` on a SQL
  resource, storage key refs) are resolved by the worker when it opens that
  connector/storage; plugin SQL code does not resolve the resource password.

## Templates

### API structure

Management (same auth rules as secrets):

| ID | Method + path | Purpose |
|---|---|---|
| A23 | `GET /workers/api/v1/templates` | List metadata |
| A24 | `POST /workers/api/v1/templates` | Create with version 1; body `{template_id, title, description?, sql, parameters?, limits?, resource_id, policy_id}` |
| A25 | `GET /workers/api/v1/templates/{template_id}` | Metadata, version summaries, assignments, service grants |
| A26 | `GET /workers/api/v1/templates/{template_id}/versions/{version}` | One immutable version including `sql`, `parameters`, `limits` |
| A27 | `POST /workers/api/v1/templates/{template_id}/versions` | Publish new immutable version; body `{title, description?, sql, parameters?, limits?, resource_id, policy_id}` |
| A28 | `POST /workers/api/v1/templates/{template_id}/assign` | Assign to worker; body `{worker_id}` |
| A29 | `POST /workers/api/v1/templates/{template_id}/unassign` | Remove assignment; body `{worker_id}` |
| A34 | `POST /workers/api/v1/templates/{template_id}/revoke` | Revoke (terminal); body `{}` |
| A32/A33 | `.../grant` / `.../ungrant` | Service-consumer grants only (not worker plugins) |

`template_id` matches `^[a-z0-9][a-z0-9._-]{1,63}$`. `title` 1..200, `description`
≤2000, `sql` non-empty, `limits` object, `resource_id` and `policy_id` are
worker template slugs. Content canonical JSON is bounded to 64 KiB
(`WM_TEMPLATE_CONTENT_MAX_BYTES`). WM computes
`checksum = "sha256:" + SHA-256(sorted-key compact UTF-8 JSON of {title, description, sql, parameters, limits, resource_id, policy_id})`.
Versions are immutable; publishing identical content still creates a new
version. Revoked template slugs are terminal. WM stores SQL but never parses,
validates or executes it.

Worker bundle (`GET /api/worker/v1/templates`, no query/path params):
`{"etag": "<64 hex>", "version": "<64 hex>", "templates": [TemplateBundleVersion, ...]}`.
Only the authenticated worker's assigned **current** versions are included
(no version pinning); sorted by id; empty list when none assigned. Each entry
has exactly: `id`, `version`, `checksum`, `title`, `description`, `sql`,
`parameters`, `limits`, `resource_id`, `policy_id`. `ETag` supports
`If-None-Match` (304, no body). Bundle ETag = SHA-256 of sorted compact JSON of
`[{"id", "version", "checksum"}]`. Rate limit 60/min/consumer by default; bundle
cap 1 MiB (overflow is 500, no partial data). Worker template reads are not
audited; management mutations are.

### Worker validation and source behavior

- On 200 the worker validates the whole bundle before applying: envelope and
  entry fields, recomputes each `checksum` over canonical content, validates
  SQL against the local parser and policy, checks `resource_id`/`policy_id`
  exist locally and are consistent. Any failure rejects the whole bundle; the
  previous last-known-good stays active (atomic all-or-nothing swap).
- `host.template_source: local` (default) loads YAML from `host.queries_dir`
  (default `<config dir>/queries`); no WM calls.
- `host.template_source: worker_management` is opt-in, fetches on startup and
  refreshes every `host.template_refresh_seconds` (default 300, range 5..86400),
  keeps a protected last-known-good copy, fails closed on online 403/500 and
  never silently falls back to local templates.
- Note: `ComEx-Worker/docs/contracts/plugin-runtime-api.md` still says WM
  template source is not wired into the plugin runtime; the code in
  `plugins/runner.py` and `plugins/runtime.py` does wire it (verified at commit
  `654c8b6`). Verify the running worker version before relying on it.
- Practical WM-source limits: only the current version is delivered (pinning
  `template_version` to an older version returns not-found); WM content fields
  exclude `pagination`/`watermark` (those exist only in local YAML templates).

Local YAML template shape (worker `QueryTemplate`): `id`, `version` (default 1),
`title`, `description`, `resource_id`, `policy_id`, `sql`, `parameters`, `limits`
(`max_rows`, `max_bytes`, `timeout_seconds`, `batch_rows`), optional
`pagination` (keyset: `key_column`, `parameter`, `limit_parameter?`, `page_size`),
optional `watermark` (`column`, `since_parameter`, `until_parameter`). SQL uses
named `:param` placeholders; every placeholder must be declared and every
declared parameter used. Placeholders outside strings/comments/brackets are
bound; the policy's `allowed_templates` must list the id/version and the SQL
must pass the policy validator.

### How a plugin consumes templates

There is **no `runtime.templates` service**; a plugin cannot list, fetch or
render a template definition directly. It passes a template id to `runtime.sql`
and the worker resolves, validates and renders the SQL:

```python
from comex_worker.plugin_api import get_runtime

async def my_task(region: str) -> dict:
    runtime = get_runtime()
    result = await runtime.sql.query(
        "sql-server-main",
        template_id="sales_daily",
        template_version=2,            # omit for the current/latest version
        parameters={"region": region},
    )
    return runtime.result.report({"rows": result["row_count"]})
```

- `await runtime.sql.query(resource_id, *, template_id=None, template_version=None, parameters=None, sql=None, limits=None) -> dict`.
  Exactly one of `template_id` or `sql` must be given. Returns `resource_id`,
  `mode` (`template`/`restricted`), `template_id`, `template_version`, `columns`,
  `rows`, `row_count`, `duration_ms`.
- `await runtime.sql.extract(*, task_type, idempotency_key, request_id, resource_id, destination_id, template_id=None, template_version=None, parameters=None, sql=None, output_format="parquet", compression="none", expires_in_seconds=None, watermark=None, limits=None) -> dict`.
  Streams to an artifact destination; use `runtime.context.idempotency_key` as
  `idempotency_key`. `watermark` (`since`/`until`) only applies when the template
  declares watermark parameters. Returns the stored artifact manifest.
- The worker checks the template is allowed by the resource policy
  (`allowed_templates`), validates `parameters` against the template's declared
  parameters, rejects caller-set worker-managed pagination parameters, binds
  values and renders SQL. Plugins never render SQL or read template files.
- Errors: unknown/missing/extra parameters or worker-managed pagination params
  → `PluginError(E_VALIDATION)`; unknown template/version → `E_NOT_FOUND`; not
  allowed by policy → `E_SQL_POLICY`; overruns → `E_RESOURCE_LIMIT`; timeouts →
  `E_QUERY_TIMEOUT`.
- `runtime.sql.procedure` and `runtime.sql.mutate` do not take templates.

## Adjacent skills

- `wm-plugin-config`: manifest authoring/editing (`plugin.json`, `config.json`, `task_types`, `task_schemas`, `required_env`). Load it with this skill when adding `required_env` or other manifest fields.
- `validation`: pre-commit gate for plugin changes; load after editing plugin files, especially when manifest fields changed.
- `plugin-bootstrap`: creates a new plugin scaffold; run bootstrap first, then this skill when the new plugin needs secrets or templates.
- `writing-skills`: authoring or revising this skill itself.
- `ComEx-Conductor-WM/docs/contracts/worker-{secrets,templates}-contract.md`, `endpoint-catalog.md` and `ComEx-Worker/docs/contracts/plugin-runtime-api.md`: deeper contract reading after this skill identifies the needed endpoint or runtime service.

## Sources of truth

- WM contracts: `ComEx-Conductor-WM/docs/contracts/worker-secrets-contract.md`,
  `worker-templates-contract.md`, `endpoint-catalog.md` (A16–A34),
  `database-contract.md` (§4.13–4.18), `error-contract.md`.
- WM code: `worker-management/backend/worker_management/{managed_secrets.py,query_templates.py,routes_worker.py,routes_service.py,routes_management.py,validators.py}`.
- Worker contract: `ComEx-Worker/docs/contracts/plugin-runtime-api.md`; worker
  code: `src/comex_worker/{plugin_api.py,plugins/runtime.py,plugins/runner.py,security/secrets.py,security/templates.py,security/worker_management.py,core/config.py}`.
- Operator credential input (not plugin API): `comex-worker-cli/src/comex_worker_cli/secret_input.py`.
