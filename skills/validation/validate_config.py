#!/usr/bin/env python3
"""Validate ComEx plugin config.json / plugin.json against the WM contract."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
TASK_TYPE_RE = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
REPO_PART_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

# PEP 508 subset copied from WM plugins.py.
_DEP_NAME = r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,126}[A-Za-z0-9])?"
_DEP_VERSION = r"[A-Za-z0-9][A-Za-z0-9.*+!_-]*"
_DEP_VERSION_SPEC = rf"(?:===|==|!=|~=|<=|>=|<|>)\s*{_DEP_VERSION}"
_DEP_VERSIONS = rf"{_DEP_VERSION_SPEC}(?:\s*,\s*{_DEP_VERSION_SPEC})*"
_DEP_EXTRAS = rf"(?:\s*\[\s*{_DEP_NAME}(?:\s*,\s*{_DEP_NAME})*\s*\])?"
_DEP_URL = r"(?:git\+)?https://[A-Za-z0-9._~:/?#@!$&'()*+,=%-]+"
_MARKER_VAR = (
    r"(?:python_version|python_full_version|os_name|sys_platform|platform_release|"
    r"platform_system|platform_version|platform_machine|platform_python_implementation|"
    r"implementation_name|implementation_version|extra)"
)
_MARKER_STR = r'''(?:'[^'\\]*'|"[^"\\]*")'''
_MARKER_OPERAND = rf"(?:{_MARKER_VAR}|{_MARKER_STR})"
_MARKER_OP = r"(?:===|==|!=|~=|<=|>=|<|>|\bnot\s+in\b|\bin\b)"
_MARKER_COMPARISON = rf"{_MARKER_OPERAND}\s*{_MARKER_OP}\s*{_MARKER_OPERAND}"
_MARKER_EXPR = rf"{_MARKER_COMPARISON}(?:\s+(?:and|or)\s+{_MARKER_COMPARISON})*"
DEPENDENCY_RE = re.compile(
    rf"^(?:{_DEP_NAME}{_DEP_EXTRAS}(?:\s*{_DEP_VERSIONS})?(?:\s*;\s*{_MARKER_EXPR})?"
    rf"|{_DEP_NAME}{_DEP_EXTRAS}\s*@\s*{_DEP_URL}(?:\s*;\s*{_MARKER_EXPR})?)$"
)

REQUIRED = ("id", "repo", "entry_point", "version", "dependencies")
OPTIONAL = ("required_env", "task_schemas")
NORMALIZED_KEYS = (
    "plugin_id", "repo", "task_types", "task_schemas",
    "entry_point", "version", "dependencies", "required_env",
)


def _err(errors, field, message):
    errors.append({"field": field, "message": message})


def _repo_parts(value):
    if not isinstance(value, str) or not value:
        return None
    if (
        "://" in value or value.startswith("git@") or "\\" in value
        or ".." in value or any(c.isspace() for c in value)
    ):
        return None
    parts = value.split("/")
    if len(parts) != 2 or any(
        p in {".", ".."} or not REPO_PART_RE.fullmatch(p) for p in parts
    ):
        return None
    return parts


def _valid_dependency(value):
    return (
        isinstance(value, str) and 1 <= len(value) <= 512
        and value == value.strip() and bool(DEPENDENCY_RE.fullmatch(value))
    )


def _valid_entry_point(value):
    if not isinstance(value, str) or not value or len(value) > 255:
        return False
    if value.startswith("/") or value.endswith("/") or "\\" in value or "\x00" in value:
        return False
    if re.match(r"^[A-Za-z]:", value):
        return False
    if any(part in ("", ".", "..") for part in value.split("/")):
        return False
    return value.endswith(".py")


def _parse_task_schemas(value, task_types, errors, field="task_schemas"):
    if isinstance(value, str):
        try:
            import yaml
        except ImportError:
            try:
                value = json.loads(value)
            except ValueError:
                _err(errors, field, "YAML string task_schemas needs PyYAML; use a JSON object")
                return {}
        else:
            try:
                value = yaml.safe_load(value)
            except Exception as exc:
                _err(errors, field, f"not valid YAML: {exc}")
                return {}
    if not isinstance(value, dict):
        _err(errors, field, "must be a mapping")
        return {}
    expected = set(task_types)
    actual = set(value)
    if actual != expected:
        parts = []
        missing = [t for t in task_types if t not in actual]
        extra = sorted(str(t) for t in actual - expected)
        if missing:
            parts.append("missing task type(s): " + ", ".join(missing))
        if extra:
            parts.append("unexpected task type(s): " + ", ".join(extra))
        _err(errors, field, "; ".join(parts))
        return {}
    out = {}
    for task_type in task_types:
        entry = value[task_type]
        if not isinstance(entry, dict) or set(entry) != {"input_keys", "output_keys"}:
            _err(errors, f"{field}.{task_type}", "must contain exactly input_keys and output_keys")
            continue
        item = {}
        for name in ("input_keys", "output_keys"):
            keys = entry[name]
            if not isinstance(keys, list) or any(
                not isinstance(k, str) or not KEY_RE.fullmatch(k) for k in keys
            ):
                _err(errors, f"{field}.{task_type}.{name}", "must be a list of valid key names")
                continue
            if len(set(keys)) != len(keys):
                _err(errors, f"{field}.{task_type}.{name}", "duplicate key name")
                continue
            item[name] = list(keys)
        if len(item) == 2:
            out[task_type] = item
    return out


def validate_doc(doc, *, config_mode, root, source):
    errors = []
    warnings = []
    design = None
    if not isinstance(doc, dict):
        return None, [{"field": source, "message": "must be a JSON object"}], warnings, design

    allowed = set(REQUIRED) | set(OPTIONAL)
    if config_mode:
        allowed.add("task_type")
    else:
        allowed.update(("task_types", "task_definition_name"))
    unsupported = sorted(set(doc) - allowed)
    if unsupported:
        _err(errors, source, "unsupported field(s): " + ", ".join(unsupported))

    missing = [f for f in REQUIRED if f not in doc]
    if config_mode:
        if "task_type" not in doc:
            missing.append("task_type")
    elif "task_types" not in doc and "task_definition_name" not in doc:
        missing.append("task_types")
    if missing:
        _err(errors, source, "missing required field(s): " + ", ".join(missing))

    raw_list = []
    if config_mode:
        raw = doc.get("task_type")
        if isinstance(raw, str):
            raw_list = [raw]
            design = "single"
        elif isinstance(raw, list):
            design = "multi"
            if not raw:
                _err(errors, "task_type", "must be a non-empty list")
            else:
                raw_list = raw
        elif "task_type" in doc:
            _err(errors, "task_type", "must be a string or a non-empty list of strings")
    else:
        if "task_types" in doc and "task_definition_name" in doc:
            _err(errors, source, "specify only one of task_types or task_definition_name")
        elif "task_types" in doc:
            raw = doc["task_types"]
            if not isinstance(raw, list) or not raw:
                _err(errors, "task_types", "must be a non-empty list")
            else:
                raw_list = raw
                design = "single" if len(raw) == 1 else "multi"
        elif "task_definition_name" in doc:
            raw = doc["task_definition_name"]
            if isinstance(raw, str):
                raw_list = [raw]
                design = "single"
            else:
                _err(errors, "task_definition_name", "must be a string")

    task_types = []
    for index, task_type in enumerate(raw_list):
        label = "task_type" if config_mode else "task_types"
        if not isinstance(task_type, str) or not TASK_TYPE_RE.fullmatch(task_type):
            _err(errors, f"{label}[{index}]", "invalid task type name")
        else:
            task_types.append(task_type)
    if len(task_types) == len(raw_list) and len(set(task_types)) != len(task_types):
        _err(errors, "task_type" if config_mode else "task_types", "duplicate task type")

    plugin_id = None
    if "id" in doc:
        value = doc["id"]
        if not isinstance(value, str) or not value:
            _err(errors, "id", "must be a non-empty string")
        elif not ID_RE.fullmatch(value):
            _err(errors, "id", "invalid plugin id")
        else:
            plugin_id = value

    repo = None
    if "repo" in doc:
        value = doc["repo"]
        parts = _repo_parts(value)
        if parts is None:
            _err(errors, "repo", "must be canonical owner/name")
        else:
            repo = value
            name = parts[1]
            if not name.startswith("CW.Plugin.") or len(name) <= len("CW.Plugin."):
                _err(errors, "repo", "repository name must start with CW.Plugin.")
            if plugin_id is not None and plugin_id != name.lower():
                _err(errors, "id", "must equal the lowercased repository name")

    version = None
    if "version" in doc:
        value = doc["version"]
        if not isinstance(value, str) or not VERSION_RE.fullmatch(value):
            _err(errors, "version", "must be semver MAJOR.MINOR.PATCH[-pre][+build]")
        else:
            version = value

    entry_point = None
    if "entry_point" in doc:
        value = doc["entry_point"]
        if not _valid_entry_point(value):
            _err(errors, "entry_point", "must be a repo-relative POSIX .py path (<=255 chars, no ..)")
        else:
            entry_point = value
            if root is not None:
                candidate = root / value
                try:
                    resolved = candidate.resolve()
                except OSError:
                    _err(errors, "entry_point", "cannot resolve entry point")
                else:
                    if not resolved.is_relative_to(root.resolve()):
                        _err(errors, "entry_point", "must stay inside the plugin root")
                    elif not candidate.is_file():
                        _err(errors, "entry_point", "file does not exist")

    dependencies = []
    if "dependencies" in doc:
        value = doc["dependencies"]
        if not isinstance(value, list) or any(
            not isinstance(item, str) or not item.strip() for item in value
        ):
            _err(errors, "dependencies", "must be a list of non-empty strings")
        elif len(set(value)) != len(value):
            _err(errors, "dependencies", "duplicate dependencies")
        else:
            bad = next((item for item in value if not _valid_dependency(item)), None)
            if bad is not None:
                _err(errors, "dependencies", f"invalid dependency (PEP 508 subset): {bad[:120]}")
            else:
                dependencies = list(value)

    required_env = []
    if "required_env" in doc:
        value = doc["required_env"]
        if (
            not isinstance(value, list)
            or any(not isinstance(item, str) or not ENV_RE.fullmatch(item) for item in value)
            or len(set(value)) != len(value)
        ):
            _err(errors, "required_env", "must be a list of unique environment variable names")
        else:
            required_env = list(value)

    task_schemas = {}
    if "task_schemas" in doc and task_types:
        task_schemas = _parse_task_schemas(doc["task_schemas"], task_types, errors)

    if errors:
        return None, errors, warnings, design
    normalized = {
        "plugin_id": plugin_id,
        "repo": repo,
        "task_types": task_types,
        "task_schemas": task_schemas,
        "entry_point": entry_point,
        "version": version,
        "dependencies": dependencies,
        "required_env": required_env,
    }
    return normalized, errors, warnings, design


def _load_json(path, errors):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        _err(errors, path.name, f"cannot read: {exc}")
        return None
    try:
        return json.loads(text)
    except ValueError as exc:
        _err(errors, path.name, f"invalid JSON: {exc}")
        return None


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0] if args else ".").resolve()
    if root.is_file():
        root = root.parent

    errors = []
    warnings = []
    sources = []
    results = {}
    design = None

    for filename, config_mode in (("config.json", True), ("plugin.json", False)):
        path = root / filename
        if not path.is_file():
            continue
        sources.append(filename)
        doc = _load_json(path, errors)
        if doc is None:
            continue
        normalized, doc_errors, doc_warnings, doc_design = validate_doc(
            doc, config_mode=config_mode, root=root, source=filename
        )
        errors.extend(doc_errors)
        warnings.extend(doc_warnings)
        if design is None:
            design = doc_design
        results[filename] = normalized

    if not sources:
        _err(errors, str(root), "no config.json or plugin.json found")

    normalized = None
    if not errors:
        normalized = results.get("config.json") or results.get("plugin.json")
        if "config.json" in results and "plugin.json" in results:
            config, plugin = results["config.json"], results["plugin.json"]
            for key in NORMALIZED_KEYS:
                if config[key] != plugin[key]:
                    _err(errors, f"parity.{key}", "config.json and plugin.json differ")

    verdict = "pass" if not errors else "fail"
    report = {
        "verdict": verdict,
        "sources": sources,
        "design": design,
        "normalized": normalized if verdict == "pass" else None,
        "errors": errors,
        "warnings": warnings,
    }
    print(json.dumps(report, indent=2))
    return 0 if verdict == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
