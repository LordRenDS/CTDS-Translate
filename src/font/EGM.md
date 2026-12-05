# Font (`src/font`)

## Overview

Proprietary 2bpp Nintendo DS `.fnt` font parser, PNG/JSON rasterizer, binary packer, and Cyrillic glyph injector for Chrono Trigger DS. Converts ROM font binaries to editable 16-column indexed PNG sprite sheets with JSON width/offset metadata, rebuilds `.fnt` binaries, and appends 66 Cyrillic glyphs starting at glyph index `450`.

## Interface

- `[__init__.py:__all__]` Re-exports `dump_fnt_to_png_and_json`, `build_fnt_from_png_and_json`, `dump_fnt`, `build_fnt`, `inject_cyrillic_into_fnt`, `inject_cyrillic_font`, `dump_all_fonts`, `build_all_fonts`, `load_cyrillic_glyphs_from_assets`, `GRID_COLOR_CELL`, `GRID_COLOR_WIDTH`, `FONT_MAGIC`, `GRID_COLUMNS`, and `PALETTE_2BPP`.
- `[formats.py:FONT_MAGIC]` Magic header constant `b"FONT"`.
- `[formats.py:GRID_COLUMNS]` Sheet layout column count (`16`).
- `[formats.py:GRID_COLOR_CELL]` Palette index `4` for cell boundary guides.
- `[formats.py:GRID_COLOR_WIDTH]` Palette index `5` for glyph width marker guides.
- `[formats.py:PALETTE_2BPP]` 768-element RGB palette list for 2bpp indexed mode `"P"` PNG sheets and guide lines.
- `[formats.py:FntHeader]` `@dataclass(slots=True)` storing parsed `.fnt` header fields, `char_map`, and glyph `offsets`.
- `[formats.py:get_char_repr]` Maps `char_code` integers to readable string representations (also exported internally as `_get_char_repr`).
- `[formats.py:find_offsets_start]` Locates the start byte offset of the `uint32` glyph offset table (also exported internally as `_find_offsets_start`).
- `[formats.py:parse_fnt_header]` Parses and validates raw `.fnt` bytes into `FntHeader`.
- `[formats.py:sample_pixel_2bpp]` Samples a 2bpp pixel value (`0..3`) from a PIL `Image` (also exported internally as `_sample_pixel_2bpp`).
- `[formats.py:pack_fnt_binary]` Serializes header, `char_map`, offset table, and glyph bitmaps into `.fnt` bytes.
- `[cyrillic_injector.py:CYRILLIC_UPPER]` 32-character uppercase Cyrillic string (`0x80..0x9F`).
- `[cyrillic_injector.py:CYRILLIC_LOWER]` 32-character lowercase Cyrillic string (`0xA0..0xBF`).
- `[cyrillic_injector.py:CYRILLIC_SPECIAL]` Special Cyrillic pairs `[("Ё", 0xC0), ("ё", 0xC1)]`.
- `[cyrillic_injector.py:FALLBACK_SYSTEM_FONTS]` Candidate system TTF/TTC font paths for fallback rendering.
- `[cyrillic_injector.py:render_cyrillic_glyph_2bpp]` Renders a Cyrillic character to `(width, bpr, bitmap_bytes)` (also exported internally as `_render_cyrillic_glyph_2bpp`).
- `[cyrillic_injector.py:load_cyrillic_glyphs_from_assets]` Loads pre-rendered Cyrillic glyphs from `cyrillic_small` or `cyrillic_big` PNG+JSON assets.
- `[cyrillic_injector.py:inject_cyrillic_into_fnt]` Idempotently extends or updates a `.fnt` binary with 66 Cyrillic glyphs at indices `450..515` (aliased as `inject_cyrillic_font`).
- `[rasterizer.py:dump_fnt_to_png_and_json]` Dumps `.fnt` bytes to an indexed PNG sheet and JSON metadata (aliased as `dump_fnt`).
- `[rasterizer.py:build_fnt_from_png_and_json]` Rebuilds `.fnt` bytes from a PNG sheet and JSON metadata (aliased as `build_fnt`).
- `[rasterizer.py:dump_all_fonts]` Recursively dumps all `.fnt` files under `data_dir` to `output_dir`.
- `[rasterizer.py:build_all_fonts]` Recursively rebuilds all `.json`+`.png` pairs under `input_dir` into `.fnt` files in `target_data_dir`.

## Invariants

- `[formats.py:parse_fnt_header]` Requires `len(fnt_bytes) >= 14` and `fnt_bytes[4:8] == FONT_MAGIC` (`b"FONT"`), otherwise raises `FontError`.
- `[formats.py:parse_fnt_header]` Computes `cell_height = default_width`, `cell_width = max(default_width, max_bpr * 4)`, and `char_map_len = (offsets_start - 14) // 2`.
- `[formats.py:find_offsets_start]` Scans 2-byte steps from offset `14` where `min(non_zero_offsets) == cand_start + glyph_count * 4`, falling back to `0x10C`.
- `[formats.py:sample_pixel_2bpp]` Returns `0` for out-of-bounds coordinates, unsupported image modes, palette indices `>= 4` in mode `"P"`, alpha `< 32`, or colored guide pixels (`max(r,g,b) - min(r,g,b) > 20`); maps luminance to `0` (`<32`), `1` (`>200`), `2` (`>=130`), or `3` (`32..129`).
- `[formats.py:pack_fnt_binary]` Packs `<4s` zero bytes, `FONT_MAGIC`, `<BBHH` header fields, `<{len(char_map)}H` char map, `<{glyph_count}I` offset table (`0` for `None`), and `<BB` `(width, bpr)` plus bitmap bytes per glyph.
- `[cyrillic_injector.py:inject_cyrillic_into_fnt]` Requires `len(original_fnt_bytes) >= 14` and `FONT_MAGIC` (else raises `FontError`); assumes a 127-entry `uint16` char map (`14..0x10C`) and `uint32` offset table starting at `0x10C`.
- `[cyrillic_injector.py:inject_cyrillic_into_fnt]` Extracts only `offsets[:450]` (stripping any prior duplicate trailing glyph rows when re-run on an already-injected `.fnt`), pads the glyph table with `None` up to `cyrillic_base_glyph = 450`, and overwrites/appends 66 Cyrillic glyphs at indices `450..515` (`450..481` uppercase, `482..513` lowercase, `514..515` `Ё`/`ё`).
- `[cyrillic_injector.py:render_cyrillic_glyph_2bpp]` Clamps glyph width to `[3, 12]`, renders a 1px drop shadow (value `3`) at `(0,1)`, `(1,0)`, `(1,1)` around body pixels (value `1`), and packs 4 2bpp pixels per byte LSB-first with `bpr = (width + 3) // 4`.
- `[cyrillic_injector.py:load_cyrillic_glyphs_from_assets]` Selects `"cyrillic_small"` when `cell_h <= 8` else `"cyrillic_big"`, returning `None` on missing assets or `OSError`/`JSONDecodeError`/`KeyError`/`ValueError`.
- `[rasterizer.py:dump_fnt_to_png_and_json]` Requires `grid_mode in ("both", "cells", "none")` (else raises `FontError`) and outputs a `16`-column (`GRID_COLUMNS`) mode `"P"` PNG with `PALETTE_2BPP`.
- `[rasterizer.py:build_fnt_from_png_and_json]` Raises `FontError` on `OSError`/`json.JSONDecodeError` reading JSON or `OSError` opening PNG; encodes entries with `offset == 0` or `empty == True` as `None` (offset `0`).

## Side Effects

- `[cyrillic_injector.py:render_cyrillic_glyph_2bpp]` Probes the filesystem and loads TTF/TTC font files from `font_path` or `FALLBACK_SYSTEM_FONTS`.
- `[cyrillic_injector.py:load_cyrillic_glyphs_from_assets]` Probes asset search directories and reads `<prefix>.json` and `<prefix>.png` from disk.
- `[rasterizer.py:dump_fnt_to_png_and_json]` Creates parent directories and writes the PNG sheet and UTF-8 JSON metadata to disk.
- `[rasterizer.py:build_fnt_from_png_and_json]` Reads `input_json_path` and `input_png_path` from disk.
- `[rasterizer.py:dump_all_fonts]` Recursively walks `data_dir`, reads all `.fnt` files, and writes `.png` and `.json` outputs under `output_dir`.
- `[rasterizer.py:build_all_fonts]` Recursively walks `input_dir`, reads `.json`/`.png` pairs, creates directories under `target_data_dir`, and writes `.fnt` binaries.

## Verification

- Run: `pytest`
