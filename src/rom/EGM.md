# ROM Manager (`src/rom`)

## Overview

Nintendo DS ROM extraction, deterministic NitroFS folder/file table reconstruction, base-ROM patching, VCDIFF (`.xdelta`) patch generation/verification, and binary integrity verification built on `ndspy` and `pyxdelta`/`xdelta3`.

## Interface

- `[__init__.py:__all__]` Re-exports banner API (`dump_banner`, `build_banner`, `parse_banner`, `build_banner_bytes`, `parse_banner_title`, `format_banner_title`, `decode_banner_icon`, `encode_banner_icon`, `recompute_banner_crcs`, constants), `apply_xdelta_patch`, `build_rom`, `create_xdelta_patch`, `get_nitrofs_paths`, `patch_name_entry_binaries`, `unpack_rom`, and `verify_rom_integrity`.
- `[banner.py:parse_banner_title]` `parse_banner_title(raw: str) -> dict[str, str]` splits NDS banner UTF-16LE title strings into `title`, `subtitle`, and `publisher`.
- `[banner.py:format_banner_title]` `format_banner_title(entry: dict[str, str]) -> str` formats 1–3 line titles and enforces the 3-line / 254-byte UTF-16LE limit.
- `[banner.py:decode_banner_icon]` `decode_banner_icon(banner_bytes: bytes) -> Image.Image` decodes the 32×32 4bpp icon and 16-color BGR555 palette into an Indexed `P` image (`transparency=0`).
- `[banner.py:encode_banner_icon]` `encode_banner_icon(image: Image.Image) -> tuple[bytes, bytes]` encodes Indexed `P` (fast path with transparency swap) or `RGBA`/`RGB` (quantized to 15 opaque colors + index `0` transparent) icons into 512 tile bytes and 32 palette bytes.
- `[banner.py:recompute_banner_crcs]` `recompute_banner_crcs(buf: bytearray) -> None` recalculates v1/v2/v3/v103 banner CRC-16 checksums via `ndspy._common.crc16`.
- `[banner.py:dump_banner]` `dump_banner(banner_path, out_dir) -> dict[str, Any]` extracts `banner.json` and `icon.png`.
- `[banner.py:build_banner]` `build_banner(banner_dir, out_banner_path, *, base_banner_path=None, title=None, subtitle=None, publisher=None, icon_path=None, langs=None) -> dict[str, Any]` rebuilds `banner.bin` from `banner.json`/`icon.png` with optional per-language CLI overrides.
- `[manager.py:get_nitrofs_paths]` `get_nitrofs_paths(rom: ndspy.rom.NintendoDSRom) -> list[str]` returns NitroFS POSIX file paths.
- `[manager.py:unpack_rom]` `unpack_rom(nds_path: str | os.PathLike[str], output_dir: str | os.PathLike[str]) -> dict[str, Any]` extracts ROM binaries, overlays, and NitroFS files and returns metadata (`name`, `id_code`, `arm9_size`, `arm7_size`, `file_count`).
- `[manager.py:build_rom]` `build_rom(extracted_dir: str | os.PathLike[str], output_nds_path: str | os.PathLike[str], base_nds_path: str | os.PathLike[str] | None = None) -> None` rebuilds an NDS ROM from extracted assets with optional base ROM template preservation.
- `[manager.py:verify_rom_integrity]` `verify_rom_integrity(original_nds_path: str | os.PathLike[str], rebuilt_nds_path: str | os.PathLike[str]) -> bool` compares two NDS ROMs for exact binary and NitroFS path/content equality.
- `[patcher.py:VCDIFF_MAGIC]` `b"\xd6\xc3\xc4\x00"` expected 4-byte VCDIFF header magic.
- `[patcher.py:create_xdelta_patch]` `create_xdelta_patch(original_nds, modified_nds, output_dir="rom/patch", patch_name=None, verify=False, xdelta_bin=None) -> dict[str, Any]` generates a VCDIFF `.xdelta` patch and optionally verifies it by decoding and comparing SHA-256.
- `[patcher.py:apply_xdelta_patch]` `apply_xdelta_patch(original_nds, patch_path, output_nds, xdelta_bin=None) -> str` decodes a `.xdelta` patch against the base ROM into `output_nds`.

## Invariants

- `[banner.py:format_banner_title]` Raises `RomError` if formatted text exceeds 3 lines or 254 UTF-16LE bytes (127 code units).
- `[banner.py:encode_banner_icon]` Requires strictly `32×32` image; in `RGBA`/`RGB` mode pixels with `alpha < 128` always map to index `0` and opaque pixels map strictly to `1..15`.
- `[manager.py:get_nitrofs_paths]` Returns `[]` when `rom.filenames` is falsy; iterates `range(rom.filenames.firstID, len(rom.files))` and skips entries where `filenameOf(i)` is `None`.
- `[manager.py:_create_folder_from_dir]` Sorts directory entries deterministically via `sorted(os.listdir(dir_path))` and assigns contiguous file IDs starting at `start_id` (`current_id = start_id + len(file_names)`) before descending into subdirectories.
- `[manager.py:unpack_rom]` Raises `RomError` if `nds_path` is not an existing file or `ndspy.rom.NintendoDSRom.fromFile` fails; skips NitroFS entries where `fid = folder.firstID + i >= len(rom.files)`; decodes `name` and `idCode` as `latin-1` (`errors="ignore"`) with trailing `\x00` stripped.
- `[manager.py:build_rom]` Raises `RomError` if `extracted_dir` is not an existing directory, `base_nds_path` is provided and invalid/unreadable, or `rom.saveToFile(output_nds_path)` fails.
- `[manager.py:build_rom]` When `base_nds_path` is provided: updates overlays only if filename matches `(\d+)\.bin$`, `ov_id` exists in `overlays`, and bytes changed (preserving `overlays[ov_id].compressed` and regenerating `rom.arm9OverlayTable` via `ndspy.code.saveOverlayTable` only when modified); updates NitroFS `data/` files only for existing `path_to_id` entries with `fid < len(rom.files)` and changed bytes. Otherwise builds `filenames` and `files` via `_create_folder_from_dir` from `start_id=0`.
- `[manager.py:verify_rom_integrity]` Returns `False` if either path is missing or fails to load; requires exact equality of `arm9`, `arm7`, `iconBanner`, `arm9OverlayTable` (`None` coalesced to `b""`), file count, every `rom.files` entry, and `get_nitrofs_paths(r1) == get_nitrofs_paths(r2)`.
- `[patcher.py:create_xdelta_patch]` Raises `RomError` if either input file is missing, both paths resolve to the same file, encoding fails, output is empty or lacks `VCDIFF_MAGIC` (`b"\xd6\xc3\xc4\x00"`), or `verify=True` produces a SHA-256 mismatch.
- `[patcher.py:apply_xdelta_patch]` Raises `RomError` when `original_nds` or `patch_path` is missing, when no backend is available, or when decoded output is not created; resolves backend in priority order: explicit `xdelta_bin` -> `pyxdelta` -> `xdelta3`/`xdelta` on `PATH`.

## Side Effects

- `[banner.py:dump_banner]` Reads `banner_path`, creates `out_dir`, writes `icon.png` (Indexed `P`, `transparency=0`) and `banner.json`.
- `[banner.py:build_banner]` Reads `banner.json`/`icon.png` (and optional `base_banner_path`/`icon_path`), creates parent directory of `out_banner_path`, writes rebuilt `banner.bin`.
- `[manager.py:unpack_rom]` Reads `nds_path` from disk; creates `output_dir`, `output_dir/overlays` (if overlays exist), and `output_dir/data` subdirectories; writes `arm9.bin`, `arm7.bin`, `banner.bin`, `overlays/overlay9_XXXX.bin`, and NitroFS files under `data/`.
- `[manager.py:_create_folder_from_dir]` Reads directory listings and binary contents under `dir_path`.
- `[manager.py:build_rom]` Reads `base_nds_path` (if provided) and assets under `extracted_dir`; creates parent directory of `output_nds_path`; writes the rebuilt `.nds` file via `rom.saveToFile`.
- `[manager.py:verify_rom_integrity]` Reads `original_nds_path` and `rebuilt_nds_path` from disk via `ndspy.rom.NintendoDSRom.fromFile`.
- `[patcher.py:create_xdelta_patch]` Creates `output_dir` (or parent directory of explicit `.xdelta` file), removes any prior patch at target path, writes the `.xdelta` file, and (when `verify=True`) decodes to a temporary file.
- `[patcher.py:apply_xdelta_patch]` Creates parent directory of `output_nds` and writes the decoded ROM file.

## Verification

- Run: `pytest`
