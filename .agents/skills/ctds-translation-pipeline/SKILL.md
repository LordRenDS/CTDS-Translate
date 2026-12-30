---
name: ctds-translation-pipeline
description: Specialized translation, graphics, font, banner, name-entry, and ROM build pipeline for Chrono Trigger DS (CTDS), covering all 19 python -m src.cli commands, 29 window presets, VWF reflow, control tokens, and NCER sprite rules.
---

# Chrono Trigger DS (CTDS) Translation Pipeline

Project-specific workspace skill for translating, reverse engineering, and rebuilding **Chrono Trigger DS (Europe) (En,Fr)**.

> [!IMPORTANT]
> **Text Workspace Partitioning & Strict Isolation Policy**:
> - **`translated text/`**: Author's independent manual translation workspace. AI agents, batch reflow tools, and automated QA scripts must **NEVER** overwrite, batch-reflow, or synchronize this directory with AI translations.
> - **`ai translated text/`**: Canonical active workspace for all AI-assisted translation, dialogue proofreading, reflow, QA audit, and test ROM builds (16,334 entries across 75 files).
> - **`extracted text/`**: Clean reference dump of original English and French retail ROM strings. Read-only.

---

## 1. CLI Commands Reference (`.\.venv\Scripts\python.exe -m src.cli`)

All 19 pipeline commands live in `src/cli.py`. Always invoke with the project `.venv` and `-m src.cli`.

### 1.1. Graphics Pipeline (`dump-graphics`, `build-graphics` / `insert-graphics`)
```powershell
.\.venv\Scripts\python.exe -m src.cli dump-graphics --screen "extracted rom/data/title/bg/kenri"
.\.venv\Scripts\python.exe -m src.cli dump-graphics --screen "extracted rom/data/title/obj/obj_logo_new.NCGR" --ncer "extracted rom/data/title/obj/obj_logo_new.NCER" --palette "extracted rom/data/title/obj/obj_logo_new.NCLR"
.\.venv\Scripts\python.exe -m src.cli dump-graphics --dir "menu"
.\.venv\Scripts\python.exe -m src.cli dump-graphics --all

.\.venv\Scripts\python.exe -m src.cli build-graphics --screen "translated image/title/obj/obj_logo_new.png" --ncer
.\.venv\Scripts\python.exe -m src.cli build-graphics --dir "title/obj" --ncer
.\.venv\Scripts\python.exe -m src.cli build-graphics --image-dir "translated image" --meta-dir "extracted image" --rom-data "extracted rom/data" --ncer
```

### 1.2. Text Validation, Reflow & Static QA (`validate-text-length`, `audit-scripts`)
```powershell
# Validate a single file or entire AI translation workspace:
.\.venv\Scripts\python.exe -m src.cli validate-text-length --file "ai translated text/msg/big/menu.json"
.\.venv\Scripts\python.exe -m src.cli validate-text-length --json-dir "ai translated text" --fix
.\.venv\Scripts\python.exe -m src.cli validate-text-length --file "ai translated text/msg/big/msg01.json" --fix --paginate --carry smart_syllable

# Static QA audit (must return 0 violations before commits):
.\.venv\Scripts\python.exe -m src.cli audit-scripts --json-dir "ai translated text"
```
Key flags for `validate-text-length` (alias `validate-text-lenght`): `--json-dir`, `--file`, `--preset`, `--fix`, `--out`, `--max-width`, `--max-lines`, `--paginate`, `--no-reflow`, `--force`, `--carry geo|syllable|smart_syllable`, `--font-json`, `--cyrillic-json`, `--field`.

### 1.3. Font Management (`dump-font`, `build-font`, `inject-cyrillic-font`)
```powershell
.\.venv\Scripts\python.exe -m src.cli dump-font --rom-data "extracted rom/data" --out "extracted fonts" --grid both
.\.venv\Scripts\python.exe -m src.cli build-font --font-dir "extracted fonts" --rom-data "extracted rom/data"
.\.venv\Scripts\python.exe -m src.cli inject-cyrillic-font --rom-data "extracted rom/data" --assets-dir "assets/fonts"
```

### 1.4. Banner & Name-Entry Patching (`dump-banner`, `build-banner`, `patch-name-entry`)
- **`dump-banner` / `build-banner` (alias `insert-banner`)** (`src/rom/banner.py`): dumps/rebuilds NDS `banner.bin` from `assets/banner/banner.json` and 32x32 `icon.png` with automatic CRC-16 update.
- **`patch-name-entry`** (`src/rom/name_entry_patcher.py`): patches `overlay9_0012.bin` and `arm9.bin` with the Russian 6-page keyboard layout and default character names.
```powershell
.\.venv\Scripts\python.exe -m src.cli dump-banner
.\.venv\Scripts\python.exe -m src.cli build-banner
.\.venv\Scripts\python.exe -m src.cli patch-name-entry
```

### 1.5. ROM Lifecycle & VCDIFF Patches (`unpack`, `dump-text`, `insert-text`, `build-rom`, `create-patch`, `roundtrip`)
```powershell
.\.venv\Scripts\python.exe -m src.cli unpack --nds "rom/Chrono Trigger (Europe) (En,Fr).nds" --out "extracted rom"
.\.venv\Scripts\python.exe -m src.cli dump-text --rom-data "extracted rom/data" --out "extracted text"
# insert-text strips the unused French slot in .msg binaries by default:
.\.venv\Scripts\python.exe -m src.cli insert-text --json-dir "ai translated text" --rom-data "extracted rom/data"
.\.venv\Scripts\python.exe -m src.cli build-rom --extracted "extracted rom" --base "rom/Chrono Trigger (Europe) (En,Fr).nds" --out "rom/Chrono Trigger (Russian).nds"
.\.venv\Scripts\python.exe -m src.cli create-patch
.\.venv\Scripts\python.exe -m src.cli roundtrip --nds "rom/Chrono Trigger (Europe) (En,Fr).nds"
```

---

## 2. Window Presets Reference (29 Presets in `src/text/presets.py`)

Modular text engine layout: `src/text/presets.py` (presets & granular entry constraints), `src/text/metrics.py` (VWF widths & tokens), `src/text/reflow.py` (word-wrap & hyphenation carry), `src/text/validator.py` (orchestration). `src/text_validator.py` is only a compatibility shim.

| Preset Name | Max Width (px) | Max Lines | Reflow | Font Type | Target File Patterns |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `dialogue` | **238** | **3** | `True` | `big` | `msg*.json`, `cmes*.json`, `kmes*.json`, `mesi*.json`, `mesk*.json`, `mess*.json`, `mest*.json`, `exms*.json`, `comu*.json`, `ques*.json` |
| `field_choice_box` | **110** | **4** | `False` | `big` | Field choice boxes (`--preset field_choice_box`) |
| `tutorial` | **200** | **6** | `True` | `big` | `tutorial.json` |
| `chapter_title` | **130** | **1** | `False` | `big` | `ev_title.json` |
| `battle_banner` | **238** | **1** | `False` | `big` | `mon_tec.json` |
| `ending_desc` | **224** | **2** | `True` | `big` | `ex_ending.json` |
| `ending_title` | **180** | **1** | `False` | `big` | Ending sequence title labels |
| `player_char_name` | **100** | **1** | `False` | `big` | Character selection / party names |
| `player_char_profile` | **132** | **6** | `True` | `big` | Character status profile box |
| `encyclopedia` | **136** | **6** | `True` | `big` | `player.json`, `ex_mon*.json`, `ex_itemget.json`, `ex_illust.json` |
| `item_desc` | **210** | **1** | `False` | `big` | `item_mes.json`, `item_mes2.json` |
| `item_sub` | **110** | **2** | `False` | `big` | `item_sub.json` |
| `item_name` | **105** | **1** | `False` | `big` | `item.json`, `ex_item.json` |
| `tech_name` | **80** | **1** | `False` | `big` | `tech.json` |
| `tech_desc` | **170** | **1** | `False` | `big` | `tec_mes.json` |
| `monster_name` | **85** | **1** | `False` | `big` | `monster.json`, `wireless_mon*.json` |
| `map_location` | **140** | **1** | `False` | `big` | `map.json`, `w_map.json` |
| `bgm_name` | **145** | **1** | `False` | `big` | `bgm.json` |
| `credits` | **180** | **1** | `False` | `big` | `endroll*.json`, `staf.json` |
| `zukan` | **80** | **1** | `False` | `big` | `zukan.json` |
| `battle` | **180** | **2** | `True` | `big` | `battle.json` |
| `menu` | **200** | **2** | `False` | `big` | `menu.json`, `wireless*.json` |
| `system_big` | **200** | **2** | `False` | `big` | `msg/big/system.json`, `big/system.json` |
| `small_system` | **130** | **1** | `False` | `small` | `msg/small/*.json`, `sfc_*.json`, `small.json`, `small/system.json`, `system.json` |
| `extra_button` | **95** | **1** | `False` | `big` | Extra mode button labels (`extra.json`) |
| `extra_desc` | **224** | **2** | `True` | `big` | Extra mode description boxes (`extra.json`) |
| `zukan_stat_label` | **48** | **1** | `False` | `big` | Bestiary stat labels (`zukan.json`) |
| `zukan_discovered` | **65** | **1** | `False` | `big` | Bestiary discovered label (`zukan.json`) |
| `status_tutorial` | **210** | **3** | `False` | `big` | Status screen tutorial hints |

---

## 3. Granular Entry Constraints (`get_constraints_for_entry` in `src/text/presets.py`)

Single source of truth for per-entry width/line overrides lives in `get_constraints_for_entry()` in `src/text/presets.py`, covering composite UI and mixed-layout files:
`start.json`, `ex_item.json`, `ex_illust.json`, `ex_ending.json`, `player.json`, `bgm.json`, `extra.json`, `zukan.json`, `cmes0.json` (`98..114`), `ques0.json` (`44..78`), `ex_montec.json`, `ex_monspot.json`, `ex_itemget.json`, `tutorial.json`, `wireless2.json`, `menu.json`, `battle.json`, `system.json` (`big` and `small`), and `small.json`.

Do not duplicate entry-ID ranges here — inspect `src/text/presets.py` directly when adding or adjusting UI constraints.

---

## 4. Control Codes, Dynamic Tokens & VWF Metrics (`src/text/metrics.py`)

### 4.1. Structural Control Codes & Newline Invariants
- `{PAGE}` (`0x02` in `big` font): page break + clear box.
- `\n` (`0x11` `big` / `0x50` `small`): newline within current page.
- `{WAIT_KEY}` (`0xC5 0xBF`): pause until button press. **Always keep a trailing `\n`** unless at EOF or followed by `{GLYPH:384}` (prevents premature DS word-wrap lookahead across sub-pages).
- `{GLYPH:407}` / `{GLYPH:408}`: auto-advance / scroll delimiters. **Always keep a trailing `\n`** before subsequent text (prevents dropping the first character).
- `{EVENT_SYNC:XX}` (`0xC6 0x95 XX 0xC6 0x96`) & `{SOUND:XX}` (`0xC6 0x97 XX 0xC6 0x98`): 5-byte VM sync and SFX opcodes.
- `{COLOR:N}`, `{GLYPH:N}`, `{TAG:XX}`: palette/glyph/raw byte preservation (`{TAG:38}` width is accounted for in `calculate_line_width_px`).

### 4.2. Dynamic Variable Tokens (`HERO_TOKENS`, `HERO_GLYPH_IDS`, `DYNAMIC_GLYPH_WIDTHS_PX`)
Never strip runtime name/value placeholders during width measurement:
- **Hero name tokens (`DEFAULT_HERO_NAME_WIDTH_PX = 30` px)**: `{CRONO}` (`C5 B7`), `{MARLE}` (`C5 B8`), `{LUCCA}` (`C5 B9`), `{ROBO}` (`C5 BA`), `{FROG}` (`C5 BB`), `{AYLA}` (`C5 BC`), `{MAGUS}` (`C5 BD`), `{EPOCH}` (`C5 BE`).
- **Hero substitution glyphs (`HERO_GLYPH_IDS`)**: `{GLYPH:386}`, `{GLYPH:387}`, `{GLYPH:388}`, `{GLYPH:389}`, `{GLYPH:392}` (30 px each).
- **Dynamic value glyphs (`DYNAMIC_GLYPH_WIDTHS_PX`)**: numeric/item/tech/enemy runtime substitutions measured using their configured reservation widths in `src/text/metrics.py`.

---

## 5. NCER Sprite & OAM Rules (`obj_logo_new`)

- **1024-Tile Hardware Limit**: OBJ character bank index is 10-bit (`0..1023`; 32 KB at 4bpp, 64 KB at 8bpp). `obj_logo_new.NCGR` uses 316 tiles.
- **Seam at `x=48`**: Cell 0 ("Режим Игры") and Cell 1 ("Режим Боя") split across Left OAM (`0..47`) and Right OAM (`48..95`). Column `x=48` must contain **zero** non-zero pixels.
- **4px Selection Gap (`x=48..51`)**: Highlighted Cells 3 and 4 shift the Right OAM +4px right; columns `x=48..51` must be completely empty (index 0).
- **Sync Workflow**: Edit base Cells 0, 1, 2 and sync/validate Cells 3, 4, 5 via `CTDS_NCER_editor`.
- **Inclusive Coordinate Formula**: $X_{\text{end}} = X_{\text{start}} + W - 1$, $Y_{\text{end}} = Y_{\text{start}} + H - 1$.

---

## 6. Standard Rebuild Sequence (`full-build.ps1`)

```powershell
# Pre-flight validation & QA:
.\.venv\Scripts\python.exe -m src.cli validate-text-length --json-dir "ai translated text" --fix
.\.venv\Scripts\python.exe -m src.cli audit-scripts --json-dir "ai translated text"

# Full end-to-end build (matches full-build.ps1):
.\.venv\Scripts\python.exe -m src.cli unpack &&
.\.venv\Scripts\python.exe -m src.cli inject-cyrillic-font &&
.\.venv\Scripts\python.exe -m src.cli patch-name-entry &&
.\.venv\Scripts\python.exe -m src.cli insert-text --json-dir "ai translated text" &&
.\.venv\Scripts\python.exe -m src.cli build-graphics --ncer &&
.\.venv\Scripts\python.exe -m src.cli build-banner &&
.\.venv\Scripts\python.exe -m src.cli build-rom &&
.\.venv\Scripts\python.exe -m src.cli create-patch
```
*(In Windows PowerShell 5.1, run `.\full-build.ps1` or chain with `; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }`.)*
Then run relevant domain tests (`.\.venv\Scripts\pytest.exe -m translation`, `text`, `graphics`, `rom`, `tools`, or `"not slow"`).
