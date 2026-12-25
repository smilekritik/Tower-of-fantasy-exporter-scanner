import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys
import time

from scanner_io import write_atomic

directory = r"D:\TofMods\Exporter\some"  # Used when no JSON export directory is supplied.
OUTPUT = Path("Exported")
LOGS = Path("Logs")
CHECKPOINT = LOGS / "scan-state-v1.json"


def extract_bindings(data):
    """Read the three modifier layouts used by the original scanner."""
    bindings = set()
    for entry in data if isinstance(data, list) else [data]:
        if not isinstance(entry, dict) or not isinstance(entry.get("Properties"), dict):
            continue
        props = entry["Properties"]
        if "ModuleExtraModifierInfos" in props:
            modifiers = props["ModuleExtraModifierInfos"]
            use_module = True
        elif "Modifiers" in props:
            modifiers = props["Modifiers"]
            use_module = False
        else:
            modifiers = (item for block in props.get("CustomApplicationRequirement", [])
                         if isinstance(block, dict) for item in block.get("GameplayModifierInfos", []))
            use_module = True
        for item in modifiers:
            if not isinstance(item, dict):
                continue
            info = item.get("GameplayModifierInfo", item) if use_module else item
            attribute = info.get("Attribute") if isinstance(info, dict) else None
            name = attribute.get("AttributeName") if isinstance(attribute, dict) else None
            module = item.get("ModuleExtraType", "NoModule") if use_module else "NoModule"
            if isinstance(name, str) and isinstance(module, str):
                bindings.add((module, name))
    return sorted(bindings)


def projections(files):
    # Curated ToF Hub labels use plain filenames. Qualify only actual collisions.
    names = Counter(Path(key).name for key, values in files.items() if values)
    by_attribute = {}
    by_attribute_module = {}
    by_module_attribute = {}
    for key in sorted(files):
        name = Path(key).name
        label = key if names[name] > 1 else name
        for module, attribute in files[key]:
            by_attribute.setdefault(attribute, set()).add(label)
            by_attribute_module.setdefault(attribute, {}).setdefault(module, []).append(label)
            by_module_attribute.setdefault(module, {}).setdefault(attribute, []).append(label)
    return {
        "unique_attributes_sorted.json": sorted(by_attribute),
        "attribute_files_map1.json": {attr: sorted(group) for attr, group in by_attribute.items()},
        "attribute_to_module_mapping2.json": by_attribute_module,
        "module_extra_to_files_mapping3.json": by_module_attribute,
    }


def load_state(root, mode):
    if mode == 1:
        return {}
    if not CHECKPOINT.exists():
        raise ValueError("No path-aware checkpoint. Run a Full scan (1) first; existing results were not changed.")
    state = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
    if state["version"] != 1 or Path(state["root"]) != root:
        raise ValueError("Checkpoint belongs to another input or version. Run a Full scan (1) first.")
    files = state["files"]
    if not isinstance(files, dict):
        raise ValueError("Invalid scan checkpoint.")
    return files


def raise_walk_error(error):
    raise error


def scan(source, mode):
    root = Path(source).resolve(strict=True)
    excluded = {OUTPUT.resolve(), LOGS.resolve()}
    if not root.is_dir() or any(parent == root or parent in root.parents for parent in excluded):
        raise ValueError("Use a source directory separate from this run's Exported and Logs directories.")
    files = load_state(root, mode)
    read = found = seen = 0
    start = time.monotonic()

    for folder, dirs, names in os.walk(root, onerror=raise_walk_error):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if (base / d).resolve() not in excluded)
        for name in sorted(names):
            path = base / name
            if path.suffix.lower() != ".json":
                continue
            seen += 1
            key = path.relative_to(root).as_posix()
            if ((mode == 2 and key in files)
                    or (mode == 3 and (key not in files or files[key]))
                    or (mode == 4 and not files.get(key))):
                continue
            try:
                with path.open(encoding="utf-8-sig") as source_file:
                    files[key] = extract_bindings(json.load(source_file))
            except (UnicodeError, ValueError, TypeError, OSError) as error:
                raise ValueError(f"Cannot scan {key}: {error}") from error
            read += 1
            found += bool(files[key])

    if mode == 1 and not seen:
        raise ValueError("No source JSON files found; previous results were not changed.")

    outputs = projections(files)
    # All input has been read. If writing a projection is interrupted, the next
    # partial run regenerates every export from this complete checkpoint.
    if mode == 1 or read:
        write_atomic(CHECKPOINT, json.dumps({"version": 1, "root": str(root), "files": files},
                                           ensure_ascii=False, separators=(",", ":")))
    for filename, mapping in outputs.items():
        write_atomic(OUTPUT / filename, json.dumps(mapping, indent=4, ensure_ascii=False))
    for filename, keys in (
        ("log_scanned_files.txt", files),
        ("log_empty_files.txt", (k for k, values in files.items() if not values)),
        ("log_processed_files.txt", (k for k, values in files.items() if values)),
    ):
        write_atomic(LOGS / filename, "".join(k + "\n" for k in sorted(keys)))
    summary = (f"Files read: {read}\nFiles with attributes found this run: {found}\n"
               f"Unique attributes in index: {len(outputs['unique_attributes_sorted.json'])}\n"
               f"Time spent: {time.monotonic() - start:.2f} seconds\n")
    write_atomic(LOGS / "log_info.txt", summary)
    print(summary, end="")


def main():
    parser = argparse.ArgumentParser(description="Scan exported Tower of Fantasy JSON files.")
    parser.add_argument("directory", nargs="?", default=directory, help="root of the exported game JSON")
    args = parser.parse_args()
    print("1. Full scan\n2. Scan only new files\n3. Rescan empty files\n4. Rescan files with attributes found")
    try:
        mode = int(input("Enter mode (1/2/3/4): "))
        if mode not in (1, 2, 3, 4):
            raise ValueError("Choose a mode from 1 to 4.")
        scan(args.directory, mode)
    except (OSError, ValueError, KeyError, TypeError, EOFError) as error:
        print(f"Scan failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
