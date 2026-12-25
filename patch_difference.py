import json
from pathlib import Path
import sys

from scanner_io import write_atomic

OUTPUT = Path("Exported")


def load_mapping(path):
    with path.open(encoding="utf-8-sig") as source:
        mapping = json.load(source)
    if not isinstance(mapping, dict):
        raise ValueError(f"{path}: expected a module-to-attribute mapping")
    for group, attributes in mapping.items():
        if not isinstance(attributes, dict):
            raise ValueError(f"{path}: expected an attribute mapping in {group}")
        for attr, files in attributes.items():
            if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
                raise ValueError(f"{path}: expected a list of filenames at {group}/{attr}")
    return mapping


def find_new_elements(new, old):
    diff = {}
    for group, attributes in new.items():
        for attribute, filenames in attributes.items():
            previous = set(old.get(group, {}).get(attribute, []))
            added = [name for name in dict.fromkeys(filenames) if name not in previous]
            if added:
                diff.setdefault(group, {})[attribute] = added
    return diff


def main():
    try:
        before = load_mapping(OUTPUT / "module_extra_to_files_mapping3_old.json")
        after = load_mapping(OUTPUT / "module_extra_to_files_mapping3.json")
        target = OUTPUT / "difference.json"
        write_atomic(target, json.dumps(find_new_elements(after, before), indent=4, ensure_ascii=False))
    except (ValueError, OSError) as error:
        print(f"Comparison failed: {error}", file=sys.stderr)
        return 1
    print(f"Difference saved to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
