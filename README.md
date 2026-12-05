**English** | [Русский](README.ru.md)

# Chrono Trigger DS (CTDS) Translation Toolset

A comprehensive translation and romhacking toolset for **Chrono Trigger DS** (Nintendo DS, European En/Fr release).

## Features

- **ROM Management**: Unpack and rebuild Nintendo DS `.nds` ROM images with NitroFS filesystem integrity.
- **Text Engine**: Extract script dialogue from binary `.msg` files to structured JSON and compile translated JSON back to binary.
- **Font Engine**: Extract 2bpp `.fnt` font files to PNG glyph sheets and JSON metrics, inject custom Cyrillic pixel-art glyphs, and compile fonts back to binary.
- **Text Validator & Reflow**: Calibrated variable-width font (VWF) pixel width validator with 29 window presets (plus entry-level overrides), automatic dialogue line breaking, hyphenation, and pagination (`{PAGE}`).
- **Graphics Engine**: Full support for Nintendo DS 2D graphics formats:
  - **NCGR**: Character / Tile Graphics (4bpp & 8bpp tiles)
  - **NSCR**: Screen Tilemaps (background plane assembly)
  - **NCLR**: Color Palettes (BGR555 / RGB conversions)
  - **NCER**: Cell / Sprite Bank metadata and OAM piece layout reconstruction
  - **LZ10**: Bios decompression and byte-aligned compression

## Applying the Translation Patch

To play the Russian localization, you need to apply the distributed `.xdelta` (VCDIFF) patch to a clean European Nintendo DS ROM dump. **No copyrighted ROM files are included in this repository.**

### Required Base ROM

- **Title**: `Chrono Trigger (Europe) (En,Fr).nds` (128 MiB / `134,217,728` bytes, Game ID: `YQUP`)
- **Checksums** (verify your clean dump before patching):
  - **CRC32**: `82B3787C`
  - **MD5**: `4f3e02394f359aa0b9b4cf680d00e49f`
  - **SHA-256**: `89809681bc0210a5d973d84110104bc138bce60048d394d42d2a1dcb6a404b2e`

### Method 1 — Delta Patcher (Windows / Linux / macOS, Recommended)

1. Download **Delta Patcher** (GUI wrapper for `xdelta3`).
2. In **Original file**, select your clean `Chrono Trigger (Europe) (En,Fr).nds`.
3. In **XDelta patch**, select the downloaded `Chrono Trigger (Russian).xdelta` file.
4. Click **Apply patch** (the patched `.nds` file will be saved next to the original or at your chosen destination).

### Method 2 — RomPatcher.js (Web Browser, No Installation)

1. Open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) in any modern browser.
2. Select `Chrono Trigger (Europe) (En,Fr).nds` in **ROM file** and `Chrono Trigger (Russian).xdelta` in **Patch file**.
3. Click **Apply patch** and save the resulting `.nds` ROM.

### Method 3 — UniPatcher (Android)

1. Install **UniPatcher** from Google Play / F-Droid.
2. Choose the `.xdelta` patch file, the clean `Chrono Trigger (Europe) (En,Fr).nds` ROM, and the output path, then tap **Apply**.

### Method 4 — `xdelta3` CLI or Python API

```bash
xdelta3 -d -s "Chrono Trigger (Europe) (En,Fr).nds" "Chrono Trigger (Russian).xdelta" "Chrono Trigger (Russian).nds"
```

Or using this repository's Python helper (with `pyxdelta` or `xdelta3` installed):

```python
from src.rom.patcher import apply_xdelta_patch

apply_xdelta_patch(
    original_nds="rom/Chrono Trigger (Europe) (En,Fr).nds",
    patch_path="rom/patch/Chrono Trigger (Russian).xdelta",
    output_nds="rom/Chrono Trigger (Russian).nds",
)
```

### Troubleshooting

- **Source checksum / XDelta decode error**: Make sure you are using the **Europe (`En,Fr`)** dump (`YQUP`), not the USA (`YQPE`) or Japan (`YQUJ`) release.
- **Emulators & Hardware**: Tested on **melonDS**, **DeSmuME**, and real Nintendo DS / 3DS hardware via **TWiLight Menu++**.

## Requirements

- Python 3.10 or newer
- Dependencies:
  - `ndspy>=4.0.0`
  - `pillow>=9.5.0`
  - `pyxdelta>=0.3.0`
- Development dependencies:
  - `pytest>=7.0.0`
  - `ruff>=0.1.0`
  - `mypy>=1.0.0`

## Installation

Clone the repository and set up a virtual environment:

```bash
git clone https://github.com/LordRenDS/CTDS-Translate.git
cd CTDS-Translate
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Architecture

The codebase is organized into modular subpackages under `src/`:

- `src/core/`: Domain exceptions and base types (`CtdsError`, `RomError`, `GraphicsError`, `FontError`, `ValidationError`).
- `src/rom/`: ROM unpacking, rebuilding, VCDIFF (`.xdelta`) patch generation/verification, and integrity verification.
- `src/font/`: Font binary parsing, PNG rasterization, and glyph injection.
- `src/text/`: Dialogue script extraction, VWF metrics calculation, window presets, and reflow algorithms.
- `src/graphics/`: LZ10 compression, NCLR palette matching, NCGR/NSCR tilemaps, and NCER sprite engines.
- `src/cli.py`: Unified command-line interface entry point.

## Translation Workspaces & Directories

The project partitions game text across three dedicated workspaces:
- **`translated text/`**: Author's manual translation workspace. Reserved for the project author's human-crafted translation. AI tools and automated batch scripts must never overwrite or synchronize this directory.
- **`ai translated text/`**: Active AI-assisted translation workspace. Used for full-script AI translations, dialogue proofreading, line-wrap reflow, QA validation, and game test builds.
- **`extracted text/`**: Clean reference dump of original English and French strings directly from the European retail ROM. Read-only.

## CLI Usage

Run the CLI using `python src/cli.py <subcommand> [options]`.

### ROM Operations

- **Unpack ROM**:
  ```bash
  python src/cli.py unpack --nds "rom/Chrono Trigger (Europe) (En,Fr).nds" --out "extracted rom"
  ```

- **Build Patched ROM**:
  ```bash
  python src/cli.py build-rom --extracted "extracted rom" --base "rom/Chrono Trigger (Europe) (En,Fr).nds" --out "rom/Chrono Trigger (Russian).nds"
  ```

- **Create `.xdelta` Patch**:
  ```bash
  python src/cli.py create-patch --original "rom/Chrono Trigger (Europe) (En,Fr).nds" --modified "rom/Chrono Trigger (Russian).nds" --out-dir "rom/patch" --verify
  ```

### Script & Dialogue Operations

- **Dump Text to JSON**:
  ```bash
  python src/cli.py dump-text --rom-data "extracted rom/data" --out "extracted text"
  ```

- **Insert Translated Text (AI-assisted workspace)**:
  ```bash
  python src/cli.py insert-text --json-dir "ai translated text" --rom-data "extracted rom/data"
  ```

- **Validate & Reflow Dialogue Length**:
  ```bash
  python src/cli.py validate-text-length --json-dir "ai translated text" --fix
  ```

- **Audit Translations for QA Violations**:
  ```bash
  python src/cli.py audit-scripts --json-dir "ai translated text"
  ```

### Font Operations

- **Dump Fonts to PNG & JSON**:
  ```bash
  python src/cli.py dump-font --rom-data "extracted rom/data" --out "extracted fonts" --grid both
  ```

- **Build Fonts from PNG & JSON**:
  ```bash
  python src/cli.py build-font --font-dir "extracted fonts" --rom-data "extracted rom/data"
  ```

- **Inject Cyrillic Glyphs**:
  ```bash
  python src/cli.py inject-cyrillic-font --rom-data "extracted rom/data"
  ```

### Graphics Operations

- **Dump Screen & Sprite Graphics**:
  ```bash
  python src/cli.py dump-graphics --rom-data "extracted rom/data" --out "extracted image"
  ```

- **Build Graphics**:
  ```bash
  python src/cli.py build-graphics --image-dir "translated image" --meta-dir "extracted image" --rom-data "extracted rom/data"
  ```

### Verification & Roundtrip

- **Run Roundtrip Test**:
  ```bash
  python src/cli.py roundtrip --nds "rom/Chrono Trigger (Europe) (En,Fr).nds"
  ```

## Running Tests

Run targeted tests for the domain you modified first; run the full suite (which includes 128 MB ROM E2E roundtrips) only if errors appear, cross-domain code changed, or before a release:

| Command | Scope | Typical Duration |
| :--- | :--- | :---: |
| `pytest -m translation` | Translation integrity, glossary canon, and static QA auditor | ~2s |
| `pytest -m text` | Text codec (`char_map`, `text_engine`) and VWF validator/reflow | ~3.5s |
| `pytest -m "translation or text"` | Combined text and translation checks | ~5.5s |
| `pytest -m font` | 2bpp font engine and Cyrillic glyph injection | ~2.5s |
| `pytest -m graphics` | 2D screens, sprites, NCER cell banks, and title logo OAM checks | ~15s |
| `pytest -m rom` | Core exceptions, ROM manager, `.xdelta` patcher, CLI help | ~0.5s |
| `pytest -m tools` | Ghidra/ARM9 reverse-engineering helpers | <0.2s |
| `pytest -m "not slow"` | All unit & integration tests excluding full 128 MB ROM roundtrips | ~25s |
| `pytest` (or `pytest -m e2e`) | Full suite including 128 MB ROM unpack/rebuild E2E roundtrips | >2m |

Run specific test modules directly:

```bash
pytest tests/test_core_exceptions.py -v
pytest tests/test_char_map.py -v
pytest tests/test_text_validator.py -v
pytest tests/test_script_auditor.py -v
```

## Linting and Type Checking

```bash
ruff check .
mypy src
```
