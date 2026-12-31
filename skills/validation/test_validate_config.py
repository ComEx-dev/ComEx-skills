from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "validate_config", Path(__file__).with_name("validate_config.py")
)
vc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(vc)


def run(root):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = vc.main([str(root)])
    return code, json.loads(out.getvalue())


def base_config(task_type):
    return {
        "id": "cw.plugin.example",
        "repo": "ComEx-dev/CW.Plugin.Example",
        "task_type": task_type,
        "entry_point": "plugin.py",
        "version": "0.1.0",
        "dependencies": ["conductor-python==2.1.0"],
    }


class ValidationTests(unittest.TestCase):
    def make_root(self, config, plugin=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "plugin.py").write_text("", encoding="utf-8")
        (root / "config.json").write_text(json.dumps(config), encoding="utf-8")
        if plugin is not None:
            (root / "plugin.json").write_text(json.dumps(plugin), encoding="utf-8")
        return root

    def test_single_task_type_passes(self):
        root = self.make_root(base_config("example.echo"))
        code, report = run(root)
        self.assertEqual(code, 0)
        self.assertEqual(report["design"], "single")
        self.assertEqual(report["normalized"]["task_types"], ["example.echo"])

    def test_multiple_task_types_preserve_order_and_schema(self):
        config = base_config(["example.echo", "example.count"])
        config["task_schemas"] = {
            "example.echo": {"input_keys": ["name"], "output_keys": ["result"]},
            "example.count": {"input_keys": ["values"], "output_keys": ["count"]},
        }
        root = self.make_root(config)
        code, report = run(root)
        self.assertEqual(code, 0)
        self.assertEqual(report["design"], "multi")
        self.assertEqual(report["normalized"]["task_types"], ["example.echo", "example.count"])
        self.assertEqual(report["normalized"]["task_schemas"], config["task_schemas"])

    def test_duplicate_task_type_fails(self):
        root = self.make_root(base_config(["example.echo", "example.echo"]))
        code, report = run(root)
        self.assertEqual(code, 1)
        self.assertEqual(report["verdict"], "fail")
        self.assertTrue(any("duplicate" in e["message"] for e in report["errors"]))

    def test_config_and_plugin_parity_mismatch_fails(self):
        plugin = {
            "id": "cw.plugin.example",
            "repo": "ComEx-dev/CW.Plugin.Example",
            "task_types": ["example.echo"],
            "entry_point": "plugin.py",
            "version": "0.1.0",
            "dependencies": ["conductor-python==2.1.0"],
        }
        root = self.make_root(base_config(["example.echo", "example.count"]), plugin)
        code, report = run(root)
        self.assertEqual(code, 1)
        self.assertTrue(any(e["field"] == "parity.task_types" for e in report["errors"]))

    def test_legacy_plugin_json_singular_passes(self):
        plugin = {
            "id": "cw.plugin.example",
            "repo": "ComEx-dev/CW.Plugin.Example",
            "task_definition_name": "example.echo",
            "entry_point": "plugin.py",
            "version": "0.1.0",
            "dependencies": [],
        }
        root = self.make_root(base_config("example.echo"))
        (root / "config.json").unlink()
        (root / "plugin.json").write_text(json.dumps(plugin), encoding="utf-8")
        code, report = run(root)
        self.assertEqual(code, 0)
        self.assertEqual(report["design"], "single")
        self.assertEqual(report["normalized"]["task_types"], ["example.echo"])

    def test_missing_entry_point_fails(self):
        root = self.make_root(base_config("example.echo"))
        (root / "plugin.py").unlink()
        code, report = run(root)
        self.assertEqual(code, 1)
        self.assertTrue(any(e["field"] == "entry_point" for e in report["errors"]))


if __name__ == "__main__":
    unittest.main()
