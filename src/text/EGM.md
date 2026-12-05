# Text Validation & Reflow (`src/text`)

## Overview

Variable Width Font (VWF) pixel width calculation, 29-preset dialogue and UI window constraint resolution, Russian syllable/geometric word-carry reflow, choice cursor-line alignment, and batch JSON validation for Chrono Trigger DS localization scripts.

## Interface

- `[__init__.py:__all__]` Re-exports public symbols from `metrics`, `presets`, `reflow`, and `validator`.
- `[metrics.py:HERO_TOKENS]` `frozenset` of 8 runtime hero/entity name tokens (`{CRONO}`, `{MARLE}`, `{LUCCA}`, `{ROBO}`, `{FROG}`, `{AYLA}`, `{MAGUS}`, `{EPOCH}`).
- `[metrics.py:HERO_GLYPH_IDS]` `frozenset` of 5 runtime hero-name substitution glyph IDs (`{386, 387, 388, 389, 392}`).
- `[metrics.py:DYNAMIC_GLYPH_WIDTHS_PX]` `dict[int, int]` nominal pixel widths for runtime substitution glyph IDs (`360: 24`, `367: 24`, `374: 36`, `385: 65`, `390: 65`, `391: 60`).
- `[metrics.py:HERO_PATTERN]` / `[metrics.py:GLYPH_PATTERN]` / `[metrics.py:PLACEHOLDER_PATTERN]` / `[metrics.py:TAG_REGEX]` Compiled regexes matching hero tokens, `{GLYPH:\d+}`, placeholders, and `{...}` tags.
- `[metrics.py:DEFAULT_CHAR_WIDTH_PX]` (`5`), `[metrics.py:DEFAULT_SPACE_WIDTH_PX]` (`3`), `[metrics.py:DEFAULT_HERO_NAME_WIDTH_PX]` (`30`).
- `[metrics.py:GlyphWidths]` `dict[str, int]` subclass holding `glyph_by_idx: dict[int, int]` with `__missing__` and `get` defaulting to `DEFAULT_CHAR_WIDTH_PX` (`5`).
- `[metrics.py:strip_control_tags]` `strip_control_tags(text: str) -> str` removes non-visual control tags while preserving `HERO_TOKENS` and `GLYPH_PATTERN` tokens.
- `[metrics.py:load_glyph_metrics]` `load_glyph_metrics(font_json_path: str | Path, cyrillic_json_path: str | Path | None = None) -> GlyphWidths` loads glyph widths from font metadata JSONs.
- `[metrics.py:calculate_line_width_px]` `calculate_line_width_px(line: str, glyph_widths: dict[str, int], hero_name_width_px: int = 30, default_char_width: int = 5) -> int`.
- `[presets.py:TextWindowPreset]` `@dataclass(frozen=True)` with `(name: str, max_width_px: int, max_lines: int, reflow: bool, font_type: str, patterns: tuple[str, ...])`.
- `[presets.py:WINDOW_PRESETS]` `dict[str, TextWindowPreset]` with 29 named presets (`dialogue`, `field_choice_box`, `tutorial`, `chapter_title`, `battle_banner`, `ending_desc`, `ending_title`, `player_char_name`, `player_char_profile`, `encyclopedia`, `item_desc`, `item_sub`, `item_name`, `tech_name`, `tech_desc`, `monster_name`, `map_location`, `bgm_name`, `credits`, `zukan`, `battle`, `menu`, `system_big`, `small_system`, `extra_button`, `extra_desc`, `zukan_stat_label`, `zukan_discovered`, `status_tutorial`).
- `[presets.py:get_preset_for_file]` / `[presets.py:get_constraints_for_entry]` Resolves file-level presets and entry-ID/tag/text sub-preset overrides.
- `[reflow.py:RUS_VOWELS]` / `[reflow.py:RUS_CONSONANTS]` / `[reflow.py:LATIN_VOWELS]` / `[reflow.py:COMPOUND_TO_PREFIXES]` / `[reflow.py:COMPOUND_KA_PREFIXES]` Character sets and compound prefix tables for Russian hyphenation and carry.
- `[reflow.py:HYPHEN_BREAK_PATTERN]` / `[reflow.py:SUBPAGE_DELIMITER_PATTERN]` / `[reflow.py:PAGE_DELIM_PATTERN]` / `[reflow.py:CHOICE_TAG_PATTERN]` / `[reflow.py:CHOICE_MAX_WIDTH_PX]` (`110`) / `[reflow.py:CHOICE_OPTION_PATTERN]` Reflow and choice regex/constants.
- `[reflow.py:split_word_carry]` Splits an overflowing word with trailing `-` using `'geo'`, `'syllable'`, or `'smart_syllable'` mode.
- `[reflow.py:collapse_hyphenated_breaks]` Rejoins soft hyphenated breaks across newlines, `{LINE}`, or `{PAGE}` while keeping genuine compounds.
- `[reflow.py:wrap_line_to_width]` Wraps a paragraph line within `max_width_px` (accepting `carry` and `carry_min_gap_px: int = 0`).
- `[reflow.py:format_choice_block]` Formats choice prompts and single-line options while preserving cursor-line counts (accepting `target_prompt_lines: int | None = None`, `carry`, and `carry_min_gap_px: int = 0`).
- `[reflow.py:wrap_text_block]` Wraps multi-subpage blocks across `SUBPAGE_DELIMITER_PATTERN` delimiters (accepting `target_prompt_lines: int | None = None`, `carry`, and `carry_min_gap_px: int = 0`).
- `[validator.py:validate_and_format_file]` Validates and optionally reflows a single JSON translation file (accepting `carry` and `carry_min_gap_px: int = 0`).
- `[validator.py:validate_and_format_directory]` Recursively validates and optionally reflows `*.json` files in a directory (accepting `carry` and `carry_min_gap_px: int = 0`).

## Invariants

- `[metrics.py:GlyphWidths.__missing__]` Missing character lookups return `DEFAULT_CHAR_WIDTH_PX` (`5`); `glyph_by_idx` defaults to `{}` when `None`.
- `[metrics.py:strip_control_tags]` Strips `{GLYPH:405}<hex>{GLYPH:406}`, `{GLYPH:407}<hex>{GLYPH:408}`, standalone `{GLYPH:405}`–`{GLYPH:408}`, and `TAG_REGEX` matches except `HERO_TOKENS` and `GLYPH_PATTERN`.
- `[metrics.py:load_glyph_metrics]` Maps `char_map` codes via `range(0x1F, min(len(char_map), 0x7E))` (exclusive upper bound, i.e., `0x1F..0x7D`, excluding `0xFFFF`) to `chr(code + 1)`, overlays `BIG_CHAR_TO_GLYPH`, single-char `char_repr`, and Cyrillic glyphs, and guarantees a positive width for `' '` (`glyph_by_idx[1]` or `DEFAULT_SPACE_WIDTH_PX = 3`).
- `[metrics.py:calculate_line_width_px]` Strips control tags first, ignores `\r` and `\n`, measures `HERO_TOKENS` at `hero_name_width_px`, and resolves `{GLYPH:N}` in order: `glyph_widths['{GLYPH:N}']` -> `glyph_widths['GLYPH:N']` -> `HERO_GLYPH_IDS` (`hero_name_width_px`) -> `DYNAMIC_GLYPH_WIDTHS_PX[N]` -> `glyph_widths.glyph_by_idx[N]` -> `default_char_width`.
- `[presets.py:get_preset_for_file]` Raises `ValidationError` if `explicit_preset` is not `None`, `'auto'`, or a key in `WINDOW_PRESETS`; checks `system_big` and `small_system` path heuristics before ordered pattern matching and falls back to `WINDOW_PRESETS['dialogue']`.
- `[presets.py:get_constraints_for_entry]` Substitutes `entry_index` when `entry_id == 0`; applies entry-ID/filename overrides (including `system_charmap` `9999`x`99`, `wireless2.json` -> `wireless_arena` `238`x`2`, `reflow=False`, `font_type="big"`); and expands `max_lines` to `4` on `{GLYPH:394}`/`{GLYPH:396}` or to `original_en`/`en` max non-empty subpage line count (`>= 4`) for `dialogue`/`status_tutorial`.
- `[reflow.py:split_word_carry]` Returns `None` for words matching `TAG_REGEX`; requires stem and clean alphanumeric stem length `>= 4`, prefix and `remainder_stem >= 2` chars, and `cand` width `<= available_width_px`. In `'syllable'` and `'smart_syllable'` modes, both halves must have a vowel, `remainder_stem` cannot start with `ь`/`ъ`/`й`, consonants cannot detach from a following vowel, and double identical consonants between vowels are not split; `wrap_line_to_width` triggers carry only when remaining gap exceeds `carry_min_gap_px` (and in `'smart_syllable'` mode prefers whole-word wrap when possible).
- `[reflow.py:collapse_hyphenated_breaks]` Iteratively collapses `HYPHEN_BREAK_PATTERN` matches until convergence, keeping `'-'` only when `_is_genuine_compound(prefix, remainder)` holds.
- `[reflow.py:format_choice_block]` Collapses newlines/`{LINE}` inside options (keeping internal breaks between nested `{GLYPH:402}..{GLYPH:403}`), prefixes options with detected `{TAG:38}{TAG:38}` / `®®` / whitespace indent (defaulting to `{TAG:38}{TAG:38}` when prompt is non-empty), and warns if option width exceeds `CHOICE_MAX_WIDTH_PX` (`110` px).
- `[reflow.py:wrap_text_block]` Preserves `{WAIT_KEY}`, `{PAGE}`, `{GLYPH:407}`, and `{GLYPH:408}` delimiters unless `force=True` replaces `{PAGE}` with `' '`; warns when `auto_paginate=False` and subpage lines exceed `max_lines`.
- `[validator.py:validate_and_format_file]` `dry_run=True` forces `fix=False`; supports list, `{'entries': list}`, dict-of-dicts, and single dict shapes; skips `wrap_text_block` when not `fix` and `field in ('original_en', 'original_fr')`; enforces single-line overflow checks on originals when `entry_max_lines == 1`; switches to `small_widths` when `entry_preset.font_type == 'small'`.
- `[validator.py:validate_and_format_directory]` Raises `FileNotFoundError` if `json_dir` is not an existing directory; walks `json_dir` recursively in sorted `.json` order.

## Side Effects

- `[metrics.py:load_glyph_metrics]` Reads JSON files from `font_json_path` and optional `cyrillic_json_path` (`FileNotFoundError` / `json.JSONDecodeError` on failure).
- `[validator.py:validate_and_format_file]` Reads target JSON and default font JSONs (`extracted fonts/msg/big/msgcmn.json`, `assets/fonts/cyrillic_big.json`, `extracted fonts/msg/small/msgcmn.json`, `assets/fonts/cyrillic_small.json`) when widths are omitted; when `fix=True` and modified (or `out_path` set), mutates parsed entries and writes UTF-8 JSON (`indent=2`, `ensure_ascii=False`) to `out_path` or in-place.
- `[validator.py:validate_and_format_directory]` Reads font JSONs, walks `json_dir`, and delegates to `validate_and_format_file` (writing modified JSON files in-place or to `out_dir` when `fix=True`).

## Verification

- Run: `pytest`
