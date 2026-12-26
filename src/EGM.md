# CTDS Source Root (`src`)

## Overview

Core source package for the Chrono Trigger DS translation, font rasterization, 2D graphics, and ROM management toolkit. Provides the character/bytecode codec (`char_map.py`), binary `.msg` script compiler/decompiler (`text_engine.py`), unified CLI entrypoint (`cli.py`), and backward-compatible top-level facades (`font_engine.py`, `graphics_engine.py`, `rom_manager.py`, `text_validator.py`) delegating to the modular subpackages.

## Interface

### Subpackages
- Core exceptions: [./core/EGM.md](./core/EGM.md) — `CtdsError`, `RomError`, `GraphicsError`, `FontError`, and `ValidationError` hierarchy.
- Font engine: [./font/EGM.md](./font/EGM.md) — `.fnt` 2bpp parsing, PNG/JSON rasterization, binary packing, and Cyrillic glyph injection.
- Graphics engine: [./graphics/EGM.md](./graphics/EGM.md) — LZ10 compression, BGR555/NCLR palettes, screen tilemaps, and NCGR/NCER sprite sheets.
- ROM manager: [./rom/EGM.md](./rom/EGM.md) — NDS ROM unpacking, NitroFS reconstruction, base-ROM patching, and integrity verification.
- Text validation & reflow: [./text/EGM.md](./text/EGM.md) — VWF metrics, 29 window presets, Russian word-carry reflow, and batch JSON validation.

### Direct Modules & CLI
- `[__init__.py:__all__]` Exports `__version__` (`'0.2.0'`) and modules/subpackages `char_map`, `core`, `font`, `graphics`, `rom`, `text`, and `text_engine`.
- `[char_map.py:BIG_CHAR_TO_GLYPH]` / `[char_map.py:SMALL_CHAR_TO_GLYPH]` / `[char_map.py:BIG_GLYPH_TO_CHAR]` / `[char_map.py:SMALL_GLYPH_TO_CHAR]` Bidirectional character-to-glyph tables for `'big'` and `'small'` fonts (including Cyrillic at indices `450..515`, typographic guillemets `'«'`/`'»'` at `100`/`101`, and elemental icons `'☾'`/`'☀'` at `88`/`93` in `'big'`).
- `[char_map.py:CYRILLIC_UPPER]` / `[char_map.py:CYRILLIC_LOWER]` / `[char_map.py:CYRILLIC_SPECIAL]` / `[char_map.py:ALL_CYRILLIC]` / `[char_map.py:CYRILLIC_BASE_GLYPH]` 66 Cyrillic characters registered starting at glyph index `450`.
- `[char_map.py:PARTY_CONTROL_TOKENS]` / `[char_map.py:REV_PARTY_CONTROL_TOKENS]` Bidirectional 2-byte bytecode mappings for `{CRONO}`, `{MARLE}`, `{LUCCA}`, `{ROBO}`, `{FROG}`, `{AYLA}`, `{MAGUS}`, and `{EPOCH}`.
- `[char_map.py:glyph_to_bytes]` / `[char_map.py:bytes_to_glyph]` / `[char_map.py:tokenize_bytes]` / `[char_map.py:detokenize_string]` / `[char_map.py:decode_char]` / `[char_map.py:encode_char]` `.msg` bytecode tokenizer and detokenizer.
- `[text_engine.py:dump_msg]` / `[text_engine.py:build_msg]` / `[text_engine.py:dump_all_msg]` / `[text_engine.py:insert_all_msg]` Binary `.msg` parser, pointer-table compiler, and recursive directory batch handlers.
- `[font_engine.py:__all__]` Backward-compatible facade re-exporting public symbols from `src.font` plus `CYRILLIC_LOWER`, `CYRILLIC_SPECIAL`, `CYRILLIC_UPPER`, `FALLBACK_SYSTEM_FONTS`, `_render_cyrillic_glyph_2bpp`, `_find_offsets_start`, `_get_char_repr`, and `_sample_pixel_2bpp`.
- `[graphics_engine.py:__all__]` Backward-compatible facade re-exporting public symbols from `src.graphics` plus `_is_oam_tile_occluded`.
- `[rom_manager.py:__all__]` Backward-compatible facade re-exporting the 4 legacy `src.rom.manager` functions (`build_rom`, `get_nitrofs_paths`, `unpack_rom`, `verify_rom_integrity`); excludes `create_xdelta_patch` and `apply_xdelta_patch`.
- `[text_validator.py:__all__]` Backward-compatible facade re-exporting public symbols from `src.text`.
- `[cli.py:create_parser]` / `[cli.py:main]` CLI argument parser and entrypoint supporting 13 subcommands (`unpack`, `dump-text`, `insert-text`, `dump-font`, `build-font`, `inject-cyrillic-font`, `build-rom`, `create-patch`, `roundtrip`, `validate-text-length` / `validate-text-lenght`, `audit-scripts`, `dump-graphics`, `build-graphics` / `insert-graphics`).
- `[cli.py:cmd_unpack]` / `[cli.py:cmd_dump_text]` / `[cli.py:cmd_insert_text]` / `[cli.py:cmd_dump_font]` / `[cli.py:cmd_build_font]` / `[cli.py:cmd_inject_cyrillic_font]` / `[cli.py:cmd_build_rom]` / `[cli.py:cmd_create_patch]` / `[cli.py:cmd_roundtrip]` / `[cli.py:cmd_validate_text_length]` / `[cli.py:cmd_audit_scripts]` / `[cli.py:cmd_dump_graphics]` / `[cli.py:cmd_build_graphics]` Subcommand handler functions returning integer exit codes.

## Invariants

- `[char_map.py:CYRILLIC_BASE_GLYPH]` Maps all 66 `ALL_CYRILLIC` characters sequentially from glyph index `450` in both `'big'` and `'small'` tables; in `'big'`, maps `'«'`/`'»'` to `100`/`101` and `'☾'`/`'☀'` to `88`/`93`.
- `[char_map.py:glyph_to_bytes]` Encodes glyph indices `< 128` as 1 byte and `>= 128` as 2 bytes `(0xC0 + (idx >> 6), 0x80 + (idx & 0x3F))`, inverted by `bytes_to_glyph`.
- `[char_map.py:tokenize_bytes]` Decodes `0xC6 0x95 XX 0xC6 0x96` as `{EVENT_SYNC:XX}`, `0xC6 0x97 XX 0xC6 0x98` as `{SOUND:XX}`, `0xC5 0xBF` as `{WAIT_KEY}`, byte `0` as `'e'` (`'big'`) or `'{NULL}'`, and byte `2` as `'{PAGE}'` (`'big'`).
- `[char_map.py:detokenize_string]` Replaces `'…'` with `'...'` in `'big'` font mode, encodes `{LINE}`/`\n` as byte `17` (`'big'`) or `80` (`'small'`), and raises `ValueError` on unmapped characters.
- `[text_engine.py:dump_msg]` Requires `len >= 16` and `b"TEXT"` magic at `bytes[4:8]` (else raises `ValueError`); parses `<BHBI` header at offset `8` and `<I` pointer table at offset `16`, extracting EN from slot `1` and FR from slot `3` when `lang_count >= 4`.
- `[text_engine.py:build_msg]` Preserves `original_msg_bytes` verbatim when provided, no entry has a truthy `'translation'`, and entries match `dump_msg(original_msg_bytes, font_type)`; otherwise rebuilds the 16-byte `TEXT` header, 4 pointers per entry, and delimiter-wrapped payloads. When `strip_unused_langs=True` (default) and any entry is translated, emits an empty payload for the unused French slot (`slot 3`) while keeping strictly monotonic 1-byte delimiters so `.msg`+`.fnt` stays within the 256 KB Classic Mode battle sub-heap (`--keep-french` on `insert-text` disables stripping).
- `[text_engine.py:dump_all_msg]` / `[text_engine.py:insert_all_msg]` Infer `font_type = 'small'` when `'small'` appears in the lowercased relative path, else `'big'`.
- `[cli.py:create_parser]` / `[cli.py:main]` Missing required files/directories cause subcommands to print an error and return `1`, except `cmd_audit_scripts` in directory mode (which prints a warning, skips missing `--json-dir` directories, and returns `0` if no violations are found across remaining/empty results). `cmd_build_rom` passes `base_nds_path=None` unless `args.base` is an existing file; `cmd_create_patch` wraps `src.rom.create_xdelta_patch`; `cmd_roundtrip` returns `0` only if `verify_rom_integrity` passes; `cmd_validate_text_length` gives `--file` precedence over `--json-dir` and returns `1` on dry-run overflows/warnings; `cmd_audit_scripts` imports/delegates to `scripts.audit_script_translations` (`audit_script_file`, `audit_script_directory`), defaults `--json-dir` to `["translated text"]`, and returns `1` on violations; `cmd_dump_graphics` checks `.NCGR` before `_nsc.bin` and gives `--directory` precedence over `--category`; `cmd_build_graphics` dispatches `meta['format'] == 'NCGR'` to `build_ncgr_sprite` (and `rebuild_ncer_from_metadata` when `--ncer` is set on cell sheets); `main` prints help returning `0` when no subcommand is given and catches `CtdsError` returning `1`.

## Side Effects

- `[char_map.py:ALL_CYRILLIC]` Module import mutates `BIG_CHAR_TO_GLYPH`, `BIG_GLYPH_TO_CHAR`, `SMALL_CHAR_TO_GLYPH`, and `SMALL_GLYPH_TO_CHAR` to register 66 Cyrillic mappings.
- `[text_engine.py:dump_all_msg]` / `[text_engine.py:insert_all_msg]` Walk directories, read `.msg` or `.json` files, create output directories, and write `.json` or `.msg` files on disk.
- `[cli.py:main]` Reconfigures `sys.stdout` and `sys.stderr` to `utf-8` (`errors='backslashreplace'`) when supported; subcommands print status/warnings to stdout and invoke the corresponding ROM, `.xdelta` patch (`cmd_create_patch`), text, font, or graphics I/O pipelines (including `cmd_inject_cyrillic_font` overwriting `.fnt` files in-place and `cmd_roundtrip` creating/cleaning up temporary work directories).

## Verification

- Run: `pytest`
