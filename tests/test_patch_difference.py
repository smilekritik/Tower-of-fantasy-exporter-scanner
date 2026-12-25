import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "patch_difference.py"
MAPPING = "module_extra_to_files_mapping3.json"
OLD = "module_extra_to_files_mapping3_old.json"


class PatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.output = self.base / "Exported"
        self.output.mkdir()
        self.diff = self.output / "difference.json"

    def put(self, filename, data):
        (self.output / filename).write_text(json.dumps(data), encoding="utf-8")

    def compare(self, ok=True):
        run = subprocess.run([sys.executable, "-B", str(SCRIPT)], cwd=self.base,
                             capture_output=True, text=True)
        self.assertEqual(run.returncode == 0, ok, run.stdout + run.stderr)
        return json.loads(self.diff.read_text(encoding="utf-8"))

    def test_added_files_attributes_and_entire_modules(self):
        self.put(OLD, {"A": {"HP": ["keep", "gone"], "Removed": ["x"]}, "Removed": {"Old": ["a"]}})
        self.put(MAPPING, {"A": {"HP": ["new", "keep", "new"], "Fire": ["one"]}, "B": {"Frost": ["two"]}})
        self.assertEqual(self.compare(), {"A": {"HP": ["new"], "Fire": ["one"]}, "B": {"Frost": ["two"]}})
        self.assertFalse((self.output / "difference_4.3.json").exists())

    def test_published_snapshot_unchanged_and_all_new(self):
        snapshot = json.loads((REPO / "Exported" / MAPPING).read_text(encoding="utf-8"))
        self.put(MAPPING, snapshot)
        self.put(OLD, snapshot)
        self.assertEqual(self.compare(), {})
        self.put(OLD, {})
        self.assertEqual(self.compare(), snapshot)

    def test_invalid_or_missing_input_keeps_previous_diff(self):
        self.put("difference.json", {"keep": True})
        self.put(MAPPING, {})
        self.assertEqual(self.compare(False), {"keep": True})
        self.put(OLD, {"A": {"HP": "not a list"}})
        self.assertEqual(self.compare(False), {"keep": True})
        (self.output / OLD).write_text("{", encoding="utf-8")
        self.assertEqual(self.compare(False), {"keep": True})


if __name__ == "__main__":
    unittest.main()
