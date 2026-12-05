# CTDS (Chrono Trigger DS Translation Toolset) Blueprint

## System Overview

CTDS is a Python 3.10+ localization, binary asset extraction/repacking, and Nintendo DS (ARM9) reverse-engineering toolset for *Chrono Trigger DS* (Europe En/Fr). The codebase separates core binary pipelines (`src/`), localization automation and static QA scripts (`scripts/`), and Ghidra/ARM9 reverse-engineering helpers (`tools/`).

```text
  clean .nds ROM ──► src/rom (unpack) ──► extracted rom/{arm9,overlays,data}
                                               │
            ┌──────────────────────────────────┼──────────────────────────────────┐
            ▼                                  ▼                                  ▼
     src/text_engine &                   src/font &                         src/graphics
     src/char_map (.msg ◄► JSON)         assets/fonts (2bpp .fnt)           (LZ10, NCLR, NCGR/NSCR/NCER)
            │                                  │                                  │
            ▼                                  ▼                                  ▼
  ai translated text/ ──► scripts/audit & scripts/generate_cyrillic_assets   translated image/
            │             src/text (VWF metrics & reflow)
            └──────────────────────────────────┬──────────────────────────────────┘
                                               ▼
                                    src/rom (build_rom) ──► patched .nds ROM
                                    src/rom (patcher)   ──► .xdelta VCDIFF patch
```

## Subdirectories & System Boundaries

- `src`: [./src/EGM.md](./src/EGM.md) - Core translation and ROM-hacking library (`char_map.py`, `text_engine.py`, `cli.py`, backward-compatible facades) and five subpackages ([`src/core`](./src/core/EGM.md), [`src/font`](./src/font/EGM.md), [`src/graphics`](./src/graphics/EGM.md), [`src/rom`](./src/rom/EGM.md), [`src/text`](./src/text/EGM.md)).
- `scripts`: [./scripts/EGM.md](./scripts/EGM.md) - Standalone localization automation, static QA script auditor (`audit_script_translations.py`), batch JSON remediation (`fix_all_script_issues.py`, `fix_tag_parity.py`), Cyrillic 2bpp sheet generator (`generate_cyrillic_assets.py`), and domain-specific JSON translators.
- `tools`: [./tools/EGM.md](./tools/EGM.md) - Intermediate Blueprint grouping reverse-engineering utilities, currently [`tools/ghidra`](./tools/ghidra/EGM.md) for NDS ARM9 `y9.bin` overlay block loading and hardware memory/I/O setup.

## Global Invariants

- **Domain Exception Hierarchy (`src/core/exceptions.py`)**: Library errors derive from `CtdsError` (`RomError`, `GraphicsError`, `FontError`, `ValidationError`), and `src/cli.py:main` catches `CtdsError` to exit with status `1`.
- **Cyrillic Glyph & Codec Alignment (`src/char_map.py`, `src/font/cyrillic_injector.py`, `scripts/generate_cyrillic_assets.py`)**: All 66 Cyrillic glyphs are anchored starting at glyph index `450` (`450..515`) and encoded in `.msg` bytecode via 2-byte sequences (`0xC0 + (idx >> 6)`, `0x80 + (idx & 0x3F)` for `idx >= 128`).
- **Control Code & Cursor Line Parity (`src/text/reflow.py`, `scripts/audit_script_translations.py`)**: Runtime tokens (`HERO_TOKENS`, `HERO_GLYPH_IDS = {386, 387, 388, 389, 392}` reserved at `30px`; `DYNAMIC_GLYPH_WIDTHS_PX` in `src/text/metrics.py`), `{PAGE}`/`{WAIT_KEY}`/`{EVENT_SYNC:XX}`/`{SOUND:XX}` opcodes, and choice prompt line counts (`n_ru == n_en`) must remain intact across reflow and QA validation; `audit_script_translations.py:main` enforces per-entry checks plus four cross-file consistency audits (`audit_tech_consistency`, `audit_date_consistency`, `audit_location_consistency`, `audit_item_consistency`) and exits `0` only on zero violations.
- **NDS Binary, Patching & Graphics Constraints (`src/rom/manager.py`, `src/rom/patcher.py`, `src/graphics/sprites.py`, `src/graphics/tilemap.py`)**: Rebuilt ROMs using `base_nds_path` preserve base headers, secure areas, and NitroFS layout; VCDIFF `.xdelta` patches generated/applied via `src/rom/patcher.py` (`create_xdelta_patch` / `apply_xdelta_patch`) validate `VCDIFF_MAGIC` (`b"\xd6\xc3\xc4\x00"`) and optional SHA-256 roundtrip verification; NCGR/NCER builders enforce 4-byte alignment, palette index `0` transparency, 12 hardware OAM dimensions, and 256/1024 tile-pool limits.
- **ARM9 Overlay & Memory Layout (`tools/ghidra/nds_overlay_manager.py`, `tools/ghidra/nds_setup_memory.py`)**: Overlay entries unpack strictly as 32-byte little-endian `<8I` records (`is_compressed = (flags >> 24) & 1`), and Ghidra mutations run inside explicit `program.startTransaction` / `endTransaction` scopes.

## Global Side Effects

- **Disk I/O Across Workspace Directories**: CLI pipelines (`src/cli.py`), font/graphics builders (`src/font`, `src/graphics`), and ROM tools (`src/rom/manager.py`, `src/rom/patcher.py`) read base `.nds` ROMs, extracted NitroFS data, and `assets/fonts/` to write binaries, `.xdelta` patches (via `src/cli.py create-patch`), PNGs, and JSON files into target output directories.
- **In-Place Script Mutations**: `scripts/fix_all_script_issues.py`, `scripts/translate_*.py`, `scripts/build_complete_monsters_and_techs.py`, and `src/text/validator.py` (`fix=True`) overwrite JSON files under `ai translated text/` in place; `scripts/fix_tag_parity.py` writes to both `ai translated text/` and `translated text/`.
- **Process & Ghidra State**: `src/cli.py:main` and `scripts/audit_script_translations.py:main` reconfigure `sys.stdout`/`sys.stderr` to UTF-8 and may terminate via `sys.exit`; `tools/ghidra/` scripts mutate active Ghidra `Program` memory maps, symbol tables, and listing comments.

## System Verification

- Targeted domains (run first): `pytest -m translation`, `pytest -m text`, `pytest -m font`, `pytest -m graphics`, `pytest -m rom`, `pytest -m tools`
- All non-E2E tests: `pytest -m "not slow"`
- Full suite (includes 128 MB ROM E2E roundtrips): `pytest`
