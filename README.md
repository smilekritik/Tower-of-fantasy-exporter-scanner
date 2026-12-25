# Scripts that scan Tower of Fantasy files
- `main_scanning_files.py` for scanning multiple buffs and generating JSON results
- `scanned_result_to_exel.py` for converting JSON results to Excel tables
- `patch_difference.py` for comparing JSON files between patches
> [!NOTE]
> This project is prepared for working with already exported game files.

## [To begin with](#start-export)
You need to export game files to JSON format using tools like:
- [FModel](https://fmodel.app/)
- [UnrealExporter](https://github.com/whotookzakum/UnrealExporter)

Set `UE_Version` to `"GAME_TowerOfFantasy"` and use the following AES keys:
- **Global AES Key**: `0x6E6B325B02B821BD46AF6B62B1E929DC89957DC6F8AA78210D5316798B7508F8`
- **CN AES Key**: `0x857C7D3936769F2CA4CDC8A1DEB1A2D8A61649ADE7192E2C51870A66850DF9AC`

Export the entire game to JSON in any folder. Be prepared, as this process may take time.

## [Using scripts](#script-use)
### [Scanning multiple buffs](#script-scan)
Run the scanner from a working folder where it may write `Exported/` and `Logs/`. Use a separate working folder to keep a historical result or to scan a different game client. Scanning and patch comparison use only the Python standard library; only the Excel converter requires `openpyxl`.

```console
python path/to/main_scanning_files.py "path/to/exported/game/JSON"
```

Choose a mode when prompted:
1. **Full scan:** rebuild the index from all current JSON files. Run this once after upgrading from basename-only logs, or to remove entries for deleted files.
2. **Scan only new files:** add previously unseen relative paths and retain the entire previous index. This mode does not detect edits to already-scanned files.
3. **Rescan empty files:** replace the results for previously scanned files that had no matching attributes.
4. **Rescan files with attributes:** replace the results for previously matched files, including removal of bindings that no longer occur. Unselected files are retained.

Modes 2–4 need the checkpoint from a successful Full scan of the same directory. Do not copy just the old logs to start an incremental scan: they cannot distinguish files with the same basename. A missing source directory, empty Full scan, or unreadable selected JSON stops the scan before it publishes results.

Results will be in the `Exported` folder:
- `unique_attributes_sorted.json`: Contains all unique buffs found.
- `attribute_files_map1.json`: Maps `AttributeName` to `[file_name]`.
> [!NOTE]
> Some buffs have the same `AttributeName` but different `ModuleExtraType` headers, meaning they are multiplicative.
> For accurate information, use the following results:
- `attribute_to_module_mapping2.json`: Maps `AttributeName` to `ModuleExtraType` to `[file_name]`.
- `module_extra_to_files_mapping3.json`: Maps `ModuleExtraType` to `AttributeName` to `[file_name]`.

Names in the four JSON files stay compatible with older ToF Hub mappings: unique matching filenames keep their basename, while duplicate matching filenames use paths relative to the scan root (with `/` separators). Keep `Logs/scan-state-v1.json` with the run; it records each file separately. After an interrupted output write, rerun mode 2 to regenerate all four files from the checkpoint.

Additionally, log files will be stored in the `Logs` folder:
- `log_empty_files.txt`: Files scanned but found to have no attributes.
- `log_processed_files.txt`: Files where attributes were found.
- `log_scanned_files.txt`: All files scanned by the script.
- `log_info.txt`: Summary of the script's execution.

### [Converting results to Excel table](#script-excel)
After scanning with `main_scanning_files.py`, use `scanned_result_to_exel.py`.

Results will be in:
- `exported_v1.xlsx`: Contains all information from `module_extra_to_files_mapping3.json`.

### [Making a difference between patches](#script-difference)
1. Save the file from the previous patch in the `Exported` folder as `module_extra_to_files_mapping3_old.json`.
2. After scanning with `main_scanning_files.py`, use `patch_difference.py`.

Results will be in the `Exported` folder:
- `difference.json`: Lists new filenames by module and attribute, including completely new modules and attributes. Removed entries are not included. Identical snapshots produce `{}`. During a migration from old basename-only snapshots, newly qualified paths for duplicated names appear as additions.

You can then use `scanned_result_to_exel.py` again by editing the path to the file.

## License

The [MIT License](LICENSE) covers the original Python scripts in the repository root and their tests in `tests/`.

It does not cover Tower of Fantasy game files or the scan results in `Exported/`. This project grants no rights to third-party game content. FModel, UnrealExporter, and Python dependencies such as openpyxl retain their own licenses.
