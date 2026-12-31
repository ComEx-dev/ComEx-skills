---
name: plugin-bootstrap
description: "Create a new ComEx Worker plugin repository (`CW.Plugin.<Name>`) from a developer's project description: choose single or multiple `task_types`, then generate the manifest, entry point, test scaffold and README. Load when the user asks to create, scaffold or start a new `CW.Plugin.*` plugin project, or gives a new plugin name plus what it should do and no plugin project exists yet. Do not load to edit an existing plugin's `plugin.json`, `task_types`, schemas or handlers, to validate or commit plugin changes, to author a skill, or for non-ComEx Python projects."
---

# Plugin project bootstrap

## When to load

Load when any observable signal is present:

- The user asks to create, scaffold, init or start a new ComEx plugin project, or names a new `CW.Plugin.<Name>` repository/directory.
- The user gives a plugin purpose and no `CW.Plugin.<Name>/plugin.json` exists for it yet.
- The user asks which task types a described new plugin should declare.

Stay on the fast path when:

- A plugin project already exists and the request edits `plugin.json`, `config.json`, `task_types`, `task_schemas`, `entry_point`, dependencies or handlers. Use `wm-plugin-config`.
- The request only validates, registers, syncs, publishes or commits plugin changes. Use `validation`.
- The request authors, edits or reviews a skill. Use `writing-skills`.
- The project is not a ComEx Worker plugin, or the user only wants a single handler added to an existing plugin.

Do not run git init, push, register, sync, publish or deploy. Bootstrap ends at generated files and a passing local test.

## Inputs

- Required: the developer's project description in plain text.
- Optional: repository `owner/name` (default owner `ComEx-dev`, name derived as `CW.Plugin.<PascalCase(domain)>`), entry point (default `plugin.py`), explicit task types/schemas, target directory (default `./<repo-name>/`).
- Never ask for information you can derive; state the assumption and continue. Stop only when the plugin name cannot be inferred at all.

## Procedure

1. Extract from the description each independently triggerable action, with required inputs, outputs/effect and who runs or approves it.
2. Split into separate task types only when both hold:
   - own schema: required input or output keys differ (not just values, format or mode);
   - independent invocation: its own task definition, assignable, approvable or runnable alone.
   Variants like `export as csv/json` stay one type with a `format` input; internal steps are helpers. When ambiguous, choose one task type and record candidate splits as open questions.
3. Name each type `<plugin-domain>.<verb>` (lowercase, `^[a-z][a-z0-9_.]{0,63}$`, unique, description order). Always use `task_types: [...]`; single = one item. Defaults: `version` `0.1.0`, `dependencies` `["conductor-python==2.1.0"]`, unknown schema `input_keys: ["value"]`, `output_keys: ["result"]`.
4. Generate from the workspace root with the skill script:

```console
python3 skills/plugin-bootstrap/bootstrap.py \
  --repo ComEx-dev/CW.Plugin.Example \
  --task 'example.echo:value=result' \
  [--task 'example.count:values=count'] \
  [--entry plugin.py] [--force]
```

   `--task` is `name:in1,in2=out1,out2` (either side may be empty). The script validates contract regexes, derives `id` as the lowercased repo name, writes the files and prints `{root, plugin_id, task_types, entry_point, files}`. It refuses a non-empty target without `--force`. Do not write these files by hand.
5. Verify inside the new project:

```console
uv sync --extra dev && uv run pytest
```

   Fallback: `python3 -m pytest` when dependencies are already installed. Optionally run `python3 skills/validation/validate_config.py <project-dir>`.
6. Report: project root, plugin id, ordered task types with the split rationale, entry point, files written, assumptions made, open questions.

Done when the generated files exist and the test command exits 0.

## Outputs

```text
CW.Plugin.<Name>/
  plugin.json          # id, repo, task_types, entry_point, version, dependencies, task_schemas
  pyproject.toml       # project + dev pytest extra + pytest ini
  plugin.py            # one @worker_task(register_task_def=True) placeholder per task type
  tests/test_plugin.py # manifest/schema parity, worker registration, placeholder output keys
  README.md            # task-type table with rationale, install and test commands
  .gitignore
```

No `config.json` and no bootstrap files are written into the project. `plugin.json` is the only manifest source; add `config.json` later through `wm-plugin-config` if the author wants an author-side alias.

## Adjacent skills

- `wm-plugin-config`: changing an existing plugin's manifest, schema or task-type design after bootstrap.
- `validation`: the pre-commit gate before committing plugin changes.
- `writing-skills`: authoring or revising this skill itself.
- `plugin-authoring.md` in `docs/plugins/`: field contract and publish/register/install steps after generation.
