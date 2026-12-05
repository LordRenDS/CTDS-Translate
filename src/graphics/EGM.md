# Graphics (`src/graphics`)

## Overview

Nintendo DS 2D graphics pipeline for Chrono Trigger DS, covering multi-layer LZ10 compression, BGR555/NCLR/NCL palette parsing and lookup tables, 4bpp/8bpp background screen tilemap (`.ncg`/`.nsc` and Nitro `.NCGR`/`.NSCR`) dumping and deduplicated rebuilding, and cell-aware `.NCGR`/`.NCER` sprite sheet extraction and reconstruction.

## Interface

- `[__init__.py:__all__]` Re-exports public symbols from `compression`, `palette`, `sprites`, and `tilemap` (`MONSTER_CHARA_PALETTE_LIST`, `OAM_SHAPES`, `SPECIAL_CELL_PALETTE_MAP`, `WH_TO_OAM_SHAPE_SIZE`, `WIRELESS_MON_PALETTE_MAP`, `DumpResult`, `GraphicsEngineError`, `TilePoolOverflowError`, `bgr555_to_rgb`, `build_all_screens`, `build_ncer_file`, `build_ncg_header`, `build_ncl_header`, `build_ncgr_sprite`, `build_nsc_header`, `build_screen`, `compress_stream`, `decompress_stream`, `deduplicate_tiles`, `dump_all_screens`, `dump_ncgr_sprite`, `dump_screen`, `find_cell_bank_for_sprite`, `find_palette_for_screen`, `find_palette_for_sprite`, `find_shared_nsc_for_tiles`, `find_tiles_for_screen`, `match_color_to_palette`, `pad_to_alignment`, `parse_ncg_header`, `parse_ncl_header`, `parse_nclr_palette`, `parse_nsc_header`, `rebuild_ncer_from_metadata`, `resolve_rom_directory`, `rgb_to_bgr555`).
- `[compression.py:decompress_stream]` `decompress_stream(raw_bytes: bytes) -> tuple[bytes, int]` unwraps nested LZ10 (`0x10`) layers and returns `(decompressed_bytes, layers)`.
- `[compression.py:compress_stream]` `compress_stream(data: bytes, layers: int = 1) -> bytes` applies sequential LZ10 compression passes.
- `[compression.py:pad_to_alignment]` `pad_to_alignment(data: bytes, align: int = 4) -> bytes` pads `data` with `b"\x00"` to `align`-byte boundaries.
- `[palette.py:MONSTER_CHARA_PALETTE_LIST]` `list[int]` monster-to-`ObjPlt` index lookup table.
- `[palette.py:WIRELESS_MON_PALETTE_MAP]` `dict[int, int]` wireless monster ID to `ObjPlt` index lookup table.
- `[palette.py:SPECIAL_CELL_PALETTE_MAP]` `dict[str, str]` special/cell basename to NCLR filename lookup table.
- `[palette.py:bgr555_to_rgb]` / `[palette.py:rgb_to_bgr555]` Converts between 15-bit BGR555 integers and 8-bit `(r, g, b)` tuples.
- `[palette.py:match_color_to_palette]` `match_color_to_palette(r: int, g: int, b: int, palette_rgb: list[tuple[int, int, int]], max_colors: int | None = None, color_cache: dict[tuple[int, int, int], int] | None = None) -> int` matches RGB color to nearest palette index.
- `[palette.py:parse_ncl_header]` / `[palette.py:build_ncl_header]` Parses and builds 8-byte `NCL\x00` headers.
- `[palette.py:parse_nclr_palette]` `parse_nclr_palette(data: bytes) -> list[int]` extracts `TTLP`/`NCL\x00`/raw BGR555 palette into a 768-int RGB list.
- `[palette.py:find_palette_for_screen]` / `[palette.py:find_palette_for_sprite]` Locates matching `.ncl`/`.NCLR` palette files for screens and sprites.
- `[tilemap.py:GraphicsEngineError]` `class GraphicsEngineError(GraphicsError)` for graphics engine failures.
- `[tilemap.py:TilePoolOverflowError]` `class TilePoolOverflowError(GraphicsEngineError)` raised when deduplicated tiles exceed hardware tile pool limits.
- `[tilemap.py:DumpResult]` `class DumpResult(int)` carrying `total`, `screens`, `slides`, and `sprites` counters.
- `[tilemap.py:parse_ncg_header]` / `[tilemap.py:build_ncg_header]` / `[tilemap.py:parse_nsc_header]` / `[tilemap.py:build_nsc_header]` Parses and constructs `NCG\x00` (8-byte) and `NSC\x00` (12-byte) headers.
- `[tilemap.py:dump_screen]` / `[tilemap.py:dump_all_screens]` Renders 4bpp/8bpp screens to indexed PNGs with metadata JSON.
- `[tilemap.py:resolve_rom_directory]` / `[tilemap.py:find_shared_nsc_for_tiles]` / `[tilemap.py:find_tiles_for_screen]` Resolves ROM asset directories and screen/tile relationships.
- `[tilemap.py:deduplicate_tiles]` / `[tilemap.py:build_screen]` / `[tilemap.py:build_all_screens]` Deduplicates 8x8 tiles (checking H/V flips) and rebuilds compressed `.ncg`/`.nsc` or `.NCGR`/`.NSCR` binaries.
- `[sprites.py:OAM_SHAPES]` / `[sprites.py:WH_TO_OAM_SHAPE_SIZE]` Bidirectional tables mapping OAM `(shape, size_code)` and `(width, height)` across the 12 NDS OAM dimensions.
- `[sprites.py:find_cell_bank_for_sprite]` `find_cell_bank_for_sprite(ncgr_path: Path | str) -> str | None` locates matching `.NCER`/`.ncer` file by stem or `_fra`/`_eng` fallback.
- `[sprites.py:dump_ncgr_sprite]` Extracts NCGR sprite tiles (NCER cell-aware or linear grid) to indexed PNG and JSON metadata.
- `[sprites.py:build_ncgr_sprite]` Rebuilds an NCGR binary from an edited PNG (`P` or `RGBA`) and metadata JSON, returning `{num_tiles, is_8bpp, total_bytes}`.
- `[sprites.py:build_ncer_file]` Serializes and optionally LZ10-compresses an NCER (`RECN`/`KBEC`/`LBAL`/`TXEU`) binary from cell components.
- `[sprites.py:rebuild_ncer_from_metadata]` Rebuilds an NCER binary from sprite metadata JSON with fallback inspection of the original NCER.

## Invariants

- `[compression.py:decompress_stream]` Stops unwrapping LZ10 layers when `len(current_data) < 4`, `current_data[0] != 0x10`, prefix is in `(b"NCG\x00", b"NCL\x00", b"NSC\x00")`, or `ndspy.lz10.decompress` raises `Exception`.
- `[compression.py:pad_to_alignment]` Zero-pads buffer with `b"\x00"` to a multiple of `align` (default `4`).
- `[palette.py:bgr555_to_rgb]` / `[palette.py:rgb_to_bgr555]` Uses 5-bit BGR555 order (`R=0..4`, `G=5..9`, `B=10..14`) with `* 255 // 31` decode and `(v * 31 + 127) // 255` encode.
- `[palette.py:match_color_to_palette]` Searches indices `0..min(len(palette_rgb), max_colors)-1` by minimum squared Euclidean RGB distance.
- `[palette.py:parse_ncl_header]` Requires `len(data) >= 8` and `magic == b"NCL\x00"` (`<4sI`), else raises `GraphicsEngineError`.
- `[palette.py:parse_nclr_palette]` Extracts BGR555 colors from `TTLP` (`ttlp_idx + 8`), `NCL\x00` (`+8`), or raw offset `0x28`, returning exactly `256 * 3` (`768`) RGB integers.
- `[palette.py:find_palette_for_screen]` Slices `nsc_path[:-8]` assuming an 8-character suffix (`_nsc.bin`).
- `[tilemap.py:parse_ncg_header]` / `[tilemap.py:parse_nsc_header]` Require `b"NCG\x00"` (`len >= 8`) and `b"NSC\x00"` (`len >= 12`, extracting `width_tiles`, `height_tiles`, `is_affine`), raising `GraphicsEngineError` otherwise.
- `[tilemap.py:dump_screen]` Detects 8bpp via `(raw_tile_cnt >> 16) & 0xFFFF == 1`; uses `TilemapFormat.I8` when `is_affine` else `I10H1V1P4`; pads palette to 256 entries and preserves trailing bytes as hex `extra_data`.
- `[tilemap.py:resolve_rom_directory]` Checks `target` then `rom_data_dir/target`, raising `GraphicsEngineError` if neither is a directory.
- `[tilemap.py:dump_all_screens]` When `directory`, `category`, and `dump_all` are all falsy, scans only `['title', 'Ending', 'menu', 'minimap', 'special']`.
- `[tilemap.py:deduplicate_tiles]` Enforces a tile limit of `256` (`allow_flips=False`) or `1024` (`allow_flips=True`), raising `TilePoolOverflowError` on overflow; in 4bpp mode selects the dominant non-zero bank (`p // 16`) per tile and zeroes out-of-bank pixels.
- `[tilemap.py:build_screen]` Maps pixels with `alpha < 128` to index `0`, sets `allow_flips = not is_affine`, encodes 8bpp `tile_count` as `(1 << 16) | (len(unique_tiles) & 0xFFFF)`, zero-pads payloads to 4-byte alignment, and re-applies `ncg_layers`/`nsc_layers`/`ncl_layers` LZ10 passes.
- `[tilemap.py:build_all_screens]` Prefers `<image_dir>/<rel_stem>.json` over `<meta_dir>/<rel_stem>.json`, skips `.NCER` rebuilding unless `rebuild_ncer=True`, `meta["is_cell_sheet"]`, and `meta["ncer_path"]` are all truthy, and writes `is_shared_nsc` NSC outputs to `os.path.basename(meta["nsc_path"])` alongside `out_ncg`.
- `[sprites.py:dump_ncgr_sprite]` Decompressed NCGR must start with `b"RGCN"`, contain `b"RAHC"`, and yield `num_tiles > 0` (else `GraphicsEngineError`); tile size is `64` bytes (`depth_raw == 4`, 8bpp) or `32` bytes (4bpp); forces palette index `0` to `[0, 0, 0]` and saves mode `"P"` PNG with `transparency=0` (shelf packing `max_row_width=256`, `spacing=8`).
- `[sprites.py:dump_ncgr_sprite]` Decodes signed 8-bit `y`, signed 9-bit `x`, 1D tile multiplier `1 << mapping_mode` on `a2 & 0x3FF`, zeroes `hflip`/`vflip` when `rot` is set, parses LABL strings via `_parse_ncer_labels` (tolerating fewer labels than `num_cells`, or `0`), puts unreferenced tiles in `"uncovered"` (`cell_idx=-1`), and preserves occluded OAM tile bytes in `occluded_tiles`.
- `[sprites.py:build_ncgr_sprite]` Requires `meta["format"] == "NCGR"` (else `GraphicsEngineError`); enforces `raw_tile % tile_multiplier == 0` alignment (raising `GraphicsEngineError` on unaligned OAM tiles) and pads `num_tiles` up to `aligned_num_tiles` with `b"\x00"` tail bytes; converts non-`"P"` PNGs to RGBA (`alpha < 128 -> 0`, visible pixels matched against palette capped at 16 colors for 4bpp unless `len(pal_rgb) > 16`); initializes tiles with `padding_byte` (`0xCC`), restores `occluded_tiles` guarded by `_is_oam_tile_occluded_by_higher` and byte-for-byte preservation when PNG pixels match, gives unflipped OAMs priority (`2`) over flipped OAMs (`1`), patches NCGR sizes (`0x08`, `0x14`, `0x28`), pads to 4-byte alignment, and applies `compression_layers` LZ10 passes.
- `[sprites.py:build_ncer_file]` Accepts optional `num_cells: int | None = None`; skips `"uncovered"` or `cell_idx < 0` components, zero-fills missing cell indices, enforces `raw_tile % tile_multiplier == 0` alignment, encodes `tile_val = (raw_tile // (1 << mapping_mode)) & 0x3FF`, preserves caller-supplied `labels` verbatim without padding to `num_cells`, and writes 4-byte padded `RECN`/`KBEC`/`LBAL`/`TXEU` blocks.
- `[sprites.py:rebuild_ncer_from_metadata]` Defaults `compression_layers` to `1` and `mapping_mode` to `0` when absent from both metadata JSON and fallback original NCER; also extracts `num_cells` and restores missing empty cells from the original NCER when present, forwarding `num_cells` to `build_ncer_file`.

## Side Effects

- `[palette.py:match_color_to_palette]` Mutates caller-supplied `color_cache` dict in-place when provided.
- `[palette.py:find_palette_for_screen]` / `[palette.py:find_palette_for_sprite]` Perform read-only filesystem checks (`os.path.isfile`, `glob.glob`).
- `[tilemap.py:dump_screen]` / `[tilemap.py:dump_all_screens]` Read NCG/NCL/NSC files, create parent directories, write PNG and JSON files, overwrite slide JSON with `is_shared_nsc=True`, and print warnings to stdout on exceptions.
- `[tilemap.py:build_screen]` / `[tilemap.py:build_all_screens]` Read PNG/JSON/palette files, create parent directories, write NCG/NCL/NSC or NCGR/NCER binaries, and print status/warning messages to stdout.
- `[sprites.py:dump_ncgr_sprite]` Reads `.NCGR`, `.NCLR` (or `Chara/ObjPlt_0000..0006.NCLR` / `WorldObjPlt_0007.NCLR` for `WorldObj_0000`), and `.NCER`; creates parent directories, writes PNG and JSON, and prints warnings to stdout if NCER cell extraction fails.
- `[sprites.py:build_ncgr_sprite]` Reads metadata JSON, PNG, and optional NCLR; creates parent directories and writes `out_ncgr_path`.
- `[sprites.py:build_ncer_file]` Operates on an in-memory `components` list; creates parent directories and writes `out_ncer_path` only when provided.
- `[sprites.py:rebuild_ncer_from_metadata]` Reads `meta_json_path` and optional original NCER from disk; creates parent directories and writes `out_ncer_path`.

## Verification

- Run: `pytest`
