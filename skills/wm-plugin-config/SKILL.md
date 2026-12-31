---
name: wm-plugin-config
description: Load when a ComEx plugin task creates or changes config.json or plugin.json, declares task_type/task_types/task_definition_name, edits task_schemas/entry_point/dependencies/required_env, or asks to add/remove a plugin task type or prepare a manifest for registering, syncing or publishing. Do not load for runtime-only plugin code edits with unchanged manifest fields, WM backend source changes, or non-plugin JSON/config files.
---

# WM plugin config

## When to load

Load when any observable signal is present:

- The task names or edits `config.json` or `plugin.json` in a ComEx plugin repo.
- The request adds, removes, renames or converts `task_type`, `task_types` or `task_definition_name` values.
- The task edits `task_schemas`, `entry_point`, `dependencies`, `required_env`, or plugin `id`/`repo`/`version`.
- The user asks to make a plugin single-task or multi-task, prepare it for WM registration/sync/publish, or fix a manifest rejection.
- The `validation` skill reports a field-level failure caused by an invalid manifest/contract field.

Stay on the fast path when:

- Only plugin runtime function bodies change and no manifest field or entry-point declaration changes (still run `validation` before commit).
- The task is about WM backend source, Worker source, or non-plugin JSON/config files.
- The request is a read-only explanation of `task_types` or WM concepts with no file change; load only when authoring or validating is requested.
- The task only runs the commit gate; load `validation` alone.

## How to invoke

Load with the host `skill` tool, name `wm-plugin-config`. No arguments. Then inspect the plugin root and the requested change.

## Inputs

- Plugin root containing `config.json` and/or `plugin.json`.
- Existing entry-point file and current manifest.
- Requested design: single (`task_type` string) or multi (`task_type` list).
- Existing `plugin.json` when both files are maintained (parity check).

## Outputs / artifacts

- Edited `config.json` (and `plugin.json` when both exist) using the selected design.
- A contract-valid manifest with ordered `task_types` and matching `task_schemas`.
- Validation handoff: run the `validation` skill and report its PASS/FAIL JSON.
- No WM/GitHub write; registration, sync and publish remain WM actions.

## Procedure

1. Read the root manifest(s) and entry point.
2. Pick Design A (string) or Design B (list) below.
3. Apply the field rules; keep `plugin.json` in parity if both exist.
4. Materialize `plugin.json` with the `task_types` list and matching `task_schemas` for WM.
5. Run `validation` before commit; fix all errors and rerun.
6. Done when validation exits 0 and normalized task types, order and schemas match in both files.

## Adjacent skills

- `validation` — mandatory pre-commit gate; run after every manifest edit.
- `writing-skills` — only when editing these skill files.
- Live WM/Worker checks (`comex-worker plugin validate`, WM `/plugins/validate`) remain remote checks; this skill is local authoring.

Write and review `config.json` for a ComEx plugin. WM validates the repository-root
`plugin.json` manifest; `config.json` is the author-side source normalized from it.

## Contract fields and rules

| Field | Required | Rule |
|---|---|---|
| `id` | yes | Non-empty; equals lowercased repository name; `^[a-z0-9][a-z0-9._-]{0,127}$`. |
| `repo` | yes | Canonical `owner/name`; repository name starts `CW.Plugin.`. |
| `task_type` | yes | Design A: string. Design B: non-empty list of unique strings. Each matches `^[a-z][a-z0-9_.]{0,63}$`; order preserved. |
| `entry_point` | yes | Repo-relative POSIX `.py` path, `<=255` chars, no leading `/`, `\\`, NUL or `.`/`..` segments; file must exist in the repo. |
| `version` | yes | Semver `MAJOR.MINOR.PATCH` with optional `-pre` / `+build`. |
| `dependencies` | yes | Non-empty list of unique valid PEP 508-subset requirement strings, each `<=512` chars. |
| `required_env` | no | List of unique env var names matching `^[A-Za-z_][A-Za-z0-9_]*$`; default `[]`. |
| `task_schemas` | no | Mapping (or YAML string) keyed by every declared task type; each value has exactly `input_keys` and `output_keys`; key lists are unique names matching `^[A-Za-z_][A-Za-z0-9_]{0,127}$`; empty lists allowed. |

Unknown top-level fields are rejected (including `inputs` and `outputs`).

## Declaring `task_type`

Design A - single value:

```json
{
  "id": "cw.plugin.hello",
  "repo": "ComEx-dev/CW.Plugin.Hello",
  "task_type": "hello.work",
  "entry_point": "hello_world.py",
  "version": "0.1.0",
  "dependencies": ["conductor-python==2.1.0"],
  "task_schemas": {
    "hello.work": {"input_keys": ["name"], "output_keys": ["result"]}
  }
}
```

Design B - multiple values:

```json
{
  "id": "cw.plugin.example",
  "repo": "ComEx-dev/CW.Plugin.Example",
  "task_type": ["example.echo", "example.count"],
  "entry_point": "plugin.py",
  "version": "0.1.0",
  "dependencies": ["conductor-python==2.1.0"],
  "task_schemas": {
    "example.echo": {"input_keys": ["name"], "output_keys": ["result"]},
    "example.count": {"input_keys": ["values"], "output_keys": ["count"]}
  }
}
```

- Never mix `task_type` with `task_types` or `task_definition_name`.
- WM manifest uses `task_types` list; legacy singular `task_definition_name` is
  transition-only WM input, not a `config.json` field.
- Do not submit `config.json` to WM. Materialize `plugin.json` with the normalized
  `task_types` list and matching `task_schemas`.
- Order is significant; WM persists it. Duplicate task types are rejected.
- One decorated `@worker_task(task_definition_name=<task type>, register_task_def=True)`
  function is required per declared task type (Worker-side check, not WM manifest validation).

## Assumptions (WM contract unclear for config.json)

- The manifest contract documents only repository-root `plugin.json`; this skill
  defines `config.json` as an author-side alias.
- The `task_type` key (string or list) is this skill's design. WM's canonical field is
  `task_types: [...]`; legacy singular `task_definition_name` remains accepted only when
  `task_types` is absent.
- Offline validation cannot confirm `repo` equals the live GitHub `full_name`, the default
  branch contents, or published-state 409 conflicts. Those are checked by WM.
- `CW.Plugin.` repo-name prefix is enforced by Worker publishing and WM discovery;
  the validator applies the stricter rule.
- Worker decorated-worker verification and `task_schemas` YAML-string parsing beyond local
  JSON objects remain WM/Worker-side checks.
