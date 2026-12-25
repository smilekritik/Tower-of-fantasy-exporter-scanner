import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "main_scanning_files.py"


def modifier(attr):
    return {"Attribute": {"AttributeName": attr}}


class ScanTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.source = self.base / "game"
        self.output = self.base / "Exported"
        self.source.mkdir()

    def put(self, filename, *entries):
        path = self.source / filename
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(json.dumps([{"Properties": p} for p in entries]), encoding="utf-8")

    def scan(self, mode, ok=True, root=None):
        run = subprocess.run([sys.executable, "-B", str(SCRIPT), str(root or self.source)],
                             input=f"{mode}\n", cwd=self.base, capture_output=True, text=True)
        self.assertEqual(run.returncode == 0, ok, run.stdout + run.stderr)
        return run

    def mapping(self, name="module_extra_to_files_mapping3.json"):
        return json.loads((self.output / name).read_text(encoding="utf-8"))

    def snapshot(self):
        return {path.name: path.read_bytes() for path in self.output.glob("*.json")}

    def test_noop_append_and_basename_collision(self):
        self.put("one/buff.json", {"Modifiers": [modifier("Fire")]})
        self.put("two/deep/unique.json", {"CustomApplicationRequirement": [
            {"GameplayModifierInfos": [{"GameplayModifierInfo": modifier("HP"), "ModuleExtraType": "Matrix"}]}]})
        self.scan(1)
        first = self.snapshot()
        self.assertIn("Files read: 0", self.scan(2).stdout)
        self.assertEqual(first, self.snapshot())
        self.put("two/buff.json", {"ModuleExtraModifierInfos": [
            {**modifier("Fire"), "ModuleExtraType": "Matrix"}, {**modifier("Fire"), "ModuleExtraType": "Matrix"}]})
        self.scan(2)
        self.assertEqual(self.mapping(), {"NoModule": {"Fire": ["one/buff.json"]},
                                          "Matrix": {"HP": ["unique.json"], "Fire": ["two/buff.json"]}})
        self.assertEqual(self.mapping("attribute_files_map1.json")["Fire"], ["one/buff.json", "two/buff.json"])
        self.assertEqual(self.mapping("attribute_to_module_mapping2.json")["Fire"]["Matrix"], ["two/buff.json"])
        self.assertEqual(self.mapping("unique_attributes_sorted.json"), ["Fire", "HP"])

    def test_partial_rescans_replace_bindings_and_keep_unselected_records(self):
        self.put("a.json", {"Modifiers": [modifier("Old")]})
        self.put("b.json", {"Modifiers": []})
        self.scan(1)
        self.put("a.json", {"Modifiers": [modifier("New")]})
        self.put("b.json", {"Modifiers": [modifier("Found")]})
        self.put("c.json", {"Modifiers": [modifier("NotScannedYet")]})
        self.scan(3)
        self.assertEqual(self.mapping()["NoModule"], {"Old": ["a.json"], "Found": ["b.json"]})
        self.put("b.json")
        self.scan(4)
        self.assertEqual(self.mapping()["NoModule"], {"New": ["a.json"]})
        self.assertEqual((self.base / "Logs/log_empty_files.txt").read_text().splitlines(), ["b.json"])
        (self.source / "a.json").unlink()
        self.scan(2)
        self.assertIn("New", self.mapping()["NoModule"])
        self.scan(1)
        self.assertEqual(self.mapping()["NoModule"], {"NotScannedYet": ["c.json"]})

    def test_legacy_and_invalid_input_cannot_clobber_index(self):
        self.output.mkdir()
        index = self.output / "module_extra_to_files_mapping3.json"
        index.write_bytes(b'{"legacy":{}}')
        self.put("a.json", {"Modifiers": [modifier("HP")]})
        (self.base / "Logs").mkdir()
        (self.base / "Logs/log_scanned_files.txt").write_text("a.json\n")
        for mode in (2, 3, 4):
            self.assertIn("Full scan", self.scan(mode, False).stderr)
            self.assertEqual(index.read_bytes(), b'{"legacy":{}}')
        self.scan(1)
        original = self.snapshot()
        state = self.base / "Logs/scan-state-v1.json"
        checkpoint = state.read_bytes()
        (self.source / "bad.json").write_bytes(b"{")
        self.assertIn("bad.json", self.scan(2, False).stderr)
        self.assertEqual(original, self.snapshot())
        self.assertEqual(checkpoint, state.read_bytes())
        self.put("bad.json", {"Modifiers": [modifier("Fixed")]})
        self.scan(2)
        self.assertEqual(self.mapping()["NoModule"]["Fixed"], ["bad.json"])
        empty = self.base / "another-input"
        empty.mkdir()
        original = self.snapshot()
        self.scan(2, False, empty)
        self.scan(1, False, empty)
        self.scan(1, False, self.base / "missing")
        self.assertEqual(original, self.snapshot())

    def test_generated_outputs_not_scanned_when_cwd_is_input(self):
        self.put("a.json", {"Modifiers": [modifier("HP")]})
        self.scan(1, root=self.base)
        self.assertIn("Files read: 0", self.scan(2, root=self.base).stdout)
        self.assertEqual((self.base / "Logs/log_scanned_files.txt").read_text().splitlines(), ["game/a.json"])


if __name__ == "__main__":
    unittest.main()
