# ROM Manager (`src/rom`)

## Overview

Nintendo DS ROM extraction, deterministic NitroFS folder/file table reconstruction, base-ROM patching, and binary integrity verification built on `ndspy`.

## Interface

- `[__init__.py:__all__]` Re-exports `build_rom`, `get_nitrofs_paths`, `unpack_rom`, and `verify_rom_integrity`.
- `[manager.py:get_nitrofs_paths]` `get_nitrofs_paths(rom: ndspy.rom.NintendoDSRom) -> list[str]` returns NitroFS POSIX file paths.
- `[manager.py:unpack_rom]` `unpack_rom(nds_path: str | os.PathLike[str], output_dir: str | os.PathLike[str]) -> dict[str, Any]` extracts ROM binaries, overlays, and NitroFS files and returns metadata (`name`, `id_code`, `arm9_size`, `arm7_size`, `file_count`).
- `[manager.py:build_rom]` `build_rom(extracted_dir: str | os.PathLike[str], output_nds_path: str | os.PathLike[str], base_nds_path: str | os.PathLike[str] | None = None) -> None` rebuilds an NDS ROM from extracted assets with optional base ROM template preservation.
- `[manager.py:verify_rom_integrity]` `verify_rom_integrity(original_nds_path: str | os.PathLike[str], rebuilt_nds_path: str | os.PathLike[str]) -> bool` compares two NDS ROMs for exact binary and NitroFS path/content equality.

## Invariants

- `[manager.py:get_nitrofs_paths]` Returns `[]` when `rom.filenames` is falsy; iterates `range(rom.filenames.firstID, len(rom.files))` and skips entries where `filenameOf(i)` is `None`.
- `[manager.py:_create_folder_from_dir]` Sorts directory entries deterministically via `sorted(os.listdir(dir_path))` and assigns contiguous file IDs starting at `start_id` (`current_id = start_id + len(file_names)`) before descending into subdirectories.
- `[manager.py:unpack_rom]` Raises `RomError` if `nds_path` is not an existing file or `ndspy.rom.NintendoDSRom.fromFile` fails; skips NitroFS entries where `fid = folder.firstID + i >= len(rom.files)`; decodes `name` and `idCode` as `latin-1` (`errors="ignore"`) with trailing `\x00` stripped.
- `[manager.py:build_rom]` Raises `RomError` if `extracted_dir` is not an existing directory, `base_nds_path` is provided and invalid/unreadable, or `rom.saveToFile(output_nds_path)` fails.
- `[manager.py:build_rom]` When `base_nds_path` is provided: updates overlays only if filename matches `(\d+)\.bin$`, `ov_id` exists in `overlays`, and bytes changed (preserving `overlays[ov_id].compressed` and regenerating `rom.arm9OverlayTable` via `ndspy.code.saveOverlayTable` only when modified); updates NitroFS `data/` files only for existing `path_to_id` entries with `fid < len(rom.files)` and changed bytes. Otherwise builds `filenames` and `files` via `_create_folder_from_dir` from `start_id=0`.
- `[manager.py:verify_rom_integrity]` Returns `False` if either path is missing or fails to load; requires exact equality of `arm9`, `arm7`, `iconBanner`, `arm9OverlayTable` (`None` coalesced to `b""`), file count, every `rom.files` entry, and `get_nitrofs_paths(r1) == get_nitrofs_paths(r2)`.

## Side Effects

- `[manager.py:unpack_rom]` Reads `nds_path` from disk; creates `output_dir`, `output_dir/overlays` (if overlays exist), and `output_dir/data` subdirectories; writes `arm9.bin`, `arm7.bin`, `banner.bin`, `overlays/overlay9_XXXX.bin`, and NitroFS files under `data/`.
- `[manager.py:_create_folder_from_dir]` Reads directory listings and binary contents under `dir_path`.
- `[manager.py:build_rom]` Reads `base_nds_path` (if provided) and assets under `extracted_dir`; creates parent directory of `output_nds_path`; writes the rebuilt `.nds` file via `rom.saveToFile`.
- `[manager.py:verify_rom_integrity]` Reads `original_nds_path` and `rebuilt_nds_path` from disk via `ndspy.rom.NintendoDSRom.fromFile`.

## Verification

- Run: `pytest`
