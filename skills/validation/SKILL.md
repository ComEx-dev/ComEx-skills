---
name: validation
description: Load before any git commit in a ComEx plugin repo when staged files include config.json, plugin.json, a Python plugin file or plugin tests; or when asked to validate a plugin manifest, run the validation gate, or check config.json/plugin.json. Mandatory and blocking for every plugin development commit. Do not load for read-only WM/task_type explanations, docs-only commits, or non-plugin repos.
---

# Validation gate

Must remain established. Runs before every commit of plugin development changes
and blocks until the WM contract checks pass.

## When to load

Load immediately when any signal is present:

- The user asks to commit, stage for commit, or prepare a commit in a ComEx plugin repo, and staged changes include `config.json`, `plugin.json`, `pyproject.toml`, or any `*.py` (entry point, plugin module, tests).
- The user asks to "validate", "check" or "verify" a plugin manifest, `config.json`, `plugin.json`, `task_type`/`task_types`, or `task_schemas`.
- A pre-commit hook invoking `validate_config.py` fired and returned non-zero.
- A manifest edit was just made and the task is about to commit, register, sync or publish.
- A `wm-plugin-config` authoring task reaches its commit step.

Stay on the fast path when:

- The request is a read-only explanation of the WM contract or `task_type` design; no manifest or commit action is requested.
- The commit touches only docs/README or files outside plugin repositories, with no plugin contract field changed.
- The task edits runtime plugin code but is not about committing; the gate runs at commit time.
- The user is only editing WM backend code unrelated to plugin manifests.

## How to invoke

Load with the host `skill` tool, name `validation`. Then run:

```console
python3 skills/validation/validate_config.py <plugin-root>
```

No skill arguments; the command takes the plugin root. Exit 0 = PASS; exit 1 = FAIL.

## Inputs

- Plugin root directory containing `config.json` and/or `plugin.json`.
- Declared entry-point `.py` file and the staged file list (or the change under review).
- Optional GitHub `owner/repo` metadata for remote-equality verification.
- Design derived from `config.json`: `task_type` string = single; list = multi.

## Outputs / artifacts

- JSON report on stdout: `verdict` (`pass`/`fail`), `sources`, `design`, `normalized` (`plugin_id`, `repo`, ordered `task_types[]`, `task_schemas`, `entry_point`, `version`, `dependencies[]`, `required_env[]`), `errors[]` (`field`, `message`), `warnings[]`.
- Exit code: 0 PASS, 1 FAIL.
- No files written; the report is transient.

## Procedure

1. Resolve the plugin root (git toplevel or provided path).
2. Confirm `config.json` or `plugin.json` exists; inspect the change.
3. Run the validator command.
4. On FAIL: report every error with its field, stop the commit, do not auto-fix; fix the root cause and rerun.
5. On PASS: allow the commit; report design, ordered task types and warnings.
6. Done when the command exits 0 for the staged tree.

## Pass/fail behavior

- PASS: allow the commit.
- FAIL: block the commit (non-zero exit); list every error with its field; do not
  auto-fix, amend, register, sync or publish; fix the root cause and rerun.
- Never bypass a failing gate. Missing `config.json` and `plugin.json` is a failure.

## Adjacent skills

- `wm-plugin-config` — authoring rules for `config.json`/`plugin.json`; load it when a failure is a field-design problem.
- `verification-before-completion` — general completion gate; does not replace this plugin-specific check.
- `writing-skills` — only when editing these skill files.

## Automatic enforcement (git pre-commit hook)

Install in each plugin repository so validation runs before every commit:

```sh
#!/bin/sh
set -eu
root=$(git rev-parse --show-toplevel)
validator=${WM_VALIDATOR:-"$root/skills/validation/validate_config.py"}
git diff --cached --name-only --diff-filter=ACMR |
  grep -Eq '(^|/)(config\.json|plugin\.json|pyproject\.toml|.*\.py)$' || exit 0
[ -f "$validator" ] || { echo "validation skill: validator not found: $validator" >&2; exit 1; }
exec python3 "$validator" "$root"
```

Save as `.git/hooks/pre-commit` and make it executable. Set `WM_VALIDATOR` when
the validator lives outside the repository.

Done when the command exits 0 and the staged commit includes a passing validation report.
