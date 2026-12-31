#!/usr/bin/env python3
"""Scaffold a ComEx Worker plugin repository from a repo name and task specs."""
from __future__ import annotations

import argparse
import json
import keyword
import re
import sys
from pathlib import Path, PurePosixPath

REPO_PART_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
PLUGIN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
TASK_TYPE_RE = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
VERSION = "0.1.0"
DEPENDENCIES = ["conductor-python==2.1.0"]


def fail(message: str) -> None:
    raise ValueError(message)


def parse_repo(repo: str) -> tuple[str, str]:
    parts = repo.strip().split("/")
    if len(parts) != 2 or not all(REPO_PART_RE.fullmatch(p) for p in parts):
        fail(f"--repo must be owner/name, got {repo!r}")
    owner, name = parts
    if not name.startswith("CW.Plugin."):
        fail(f"repository name must start with CW.Plugin.: {name!r}")
    return owner, name


def parse_task(spec: str) -> tuple[str, list[str], list[str]]:
    if ":" not in spec or "=" not in spec:
        fail(f"--task must be name:in1,in2=out1,out2, got {spec!r}")
    name, rest = spec.split(":", 1)
    inputs, outputs = rest.split("=", 1)
    in_keys = [k for k in inputs.split(",") if k]
    out_keys = [k for k in outputs.split(",") if k]
    if not TASK_TYPE_RE.fullmatch(name):
        fail(f"task type must match {TASK_TYPE_RE.pattern}: {name!r}")
    for key in in_keys + out_keys:
        if not KEY_RE.fullmatch(key):
            fail(f"schema key must match {KEY_RE.pattern}: {key!r}")
        if key in in_keys and keyword.iskeyword(key):
            fail(f"input key must be a usable Python parameter name: {key!r}")
    if len(set(in_keys)) != len(in_keys) or len(set(out_keys)) != len(out_keys):
        fail(f"schema keys must be unique in {spec!r}")
    return name, in_keys, out_keys


def validate_entry(entry: str) -> PurePosixPath:
    path = PurePosixPath(entry)
    if (
        not entry
        or len(entry) > 255
        or "\x00" in entry
        or "\\" in entry
        or entry.startswith("/")
        or ".." in path.parts
        or not path.name.endswith(".py")
    ):
        fail(f"--entry must be a repo-relative .py path: {entry!r}")
    return path


def function_name(task_type: str, used: set[str]) -> str:
    base = re.sub(r"[^A-Za-z0-9_]", "_", task_type)
    if keyword.iskeyword(base):
        base += "_task"
    name, n = base, 2
    while name in used:
        name = f"{base}_{n}"
        n += 1
    used.add(name)
    return name


def render_entry(tasks: list[tuple[str, list[str], list[str]]]) -> str:
    used: set[str] = set()
    blocks = []
    for task_type, in_keys, out_keys in tasks:
        fn = function_name(task_type, used)
        params = ", ".join(in_keys)
        result = "{" + ", ".join(f'"{k}": None' for k in out_keys) + "}"
        blocks.append(
            "from conductor.client.worker.worker_task import worker_task\n\n"
            + f"@worker_task(task_definition_name={json.dumps(task_type)}, register_task_def=True)\n"
            + f"def {fn}({params}):\n"
            + f"    return {result}\n"
        )
    return "\n\n".join(blocks)


def render_test() -> str:
    return '''from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from conductor.client.automator.task_handler import get_registered_workers

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "plugin.json").read_text())

spec = importlib.util.spec_from_file_location("plugin", ROOT / MANIFEST["entry_point"])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

WORKERS = {w.task_definition_name: w for w in get_registered_workers()}


def test_manifest_schema_parity():
    assert list(MANIFEST["task_schemas"]) == MANIFEST["task_types"]
    for schema in MANIFEST["task_schemas"].values():
        assert set(schema) == {"input_keys", "output_keys"}


def test_handlers_registered():
    assert set(WORKERS) == set(MANIFEST["task_types"])
    assert all(w.register_task_def for w in WORKERS.values())


def test_placeholder_output_keys():
    for task_type, schema in MANIFEST["task_schemas"].items():
        worker = WORKERS[task_type]
        kwargs = {key: None for key in schema["input_keys"]}
        assert set(worker.execute_function(**kwargs)) == set(schema["output_keys"])
'''


def render_readme(repo_name: str, plugin_id: str, entry: str, tasks) -> str:
    rows = []
    for task_type, in_keys, out_keys in tasks:
        rows.append(
            f"| `{task_type}` | {', '.join(f'`{k}`' for k in in_keys) or '-'} "
            f"| {', '.join(f'`{k}`' for k in out_keys) or '-'} |"
        )
    table = "\n".join(rows)
    return f'''# {repo_name}

ComEx-Worker plugin scaffold. Replace the placeholder handlers in `{entry}`
and keep `plugin.json` in sync with them.

## Task types

| Task type | Input keys | Output keys |
|---|---|---|
{table}

## Install

```bash
comex-worker plugin install {plugin_id}
```

## Test

```bash
uv sync --extra dev
uv run pytest
```
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="owner/CW.Plugin.Name")
    parser.add_argument("--task", action="append", required=True, help="name:in1,in2=out1,out2")
    parser.add_argument("--entry", default="plugin.py", help="repo-relative entry point (default: plugin.py)")
    parser.add_argument("--force", action="store_true", help="overwrite files in a non-empty target")
    args = parser.parse_args()

    try:
        owner, repo_name = parse_repo(args.repo)
        plugin_id = repo_name.lower()
        if not PLUGIN_ID_RE.fullmatch(plugin_id):
            fail(f"plugin id derived from repository name is invalid: {plugin_id!r}")
        tasks = [parse_task(spec) for spec in args.task]
        names = [t[0] for t in tasks]
        if len(set(names)) != len(names):
            fail("task types must be unique")
        entry = validate_entry(args.entry)
        root = Path.cwd() / repo_name
        if root.exists():
            if not root.is_dir():
                fail(f"target is not a directory: {root}")
            if any(root.iterdir()) and not args.force:
                fail(f"refusing to overwrite non-empty target without --force: {root}")

        manifest = {
            "id": plugin_id,
            "repo": f"{owner}/{repo_name}",
            "task_types": names,
            "entry_point": entry.as_posix(),
            "version": VERSION,
            "dependencies": list(DEPENDENCIES),
            "task_schemas": {
                name: {"input_keys": in_keys, "output_keys": out_keys}
                for name, in_keys, out_keys in tasks
            },
        }
        pyproject = f'''[project]
name = "{plugin_id.replace('.', '-')}"
version = "{VERSION}"
requires-python = ">=3.12"
dependencies = {json.dumps(DEPENDENCIES)}

[project.optional-dependencies]
dev = ["pytest>=8.3,<9"]

[tool.pytest.ini_options]
testpaths = ["tests"]
'''
        files = {
            "plugin.json": json.dumps(manifest, indent=2) + "\n",
            "pyproject.toml": pyproject,
            entry.as_posix(): render_entry(tasks),
            "tests/test_plugin.py": render_test(),
            "README.md": render_readme(repo_name, plugin_id, entry.as_posix(), tasks),
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\n.pytest_cache/\n",
        }
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        print(json.dumps({
            "root": str(root),
            "plugin_id": plugin_id,
            "task_types": names,
            "entry_point": entry.as_posix(),
            "files": sorted(files),
        }))
        return 0
    except (ValueError, OSError) as exc:
        print(f"plugin-bootstrap: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
