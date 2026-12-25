"""Word wrapping, hyphenation carry, line break reflowing, and dialogue pagination."""

from __future__ import annotations

import re

from src.text.metrics import (
    DEFAULT_HERO_NAME_WIDTH_PX,
    DEFAULT_SPACE_WIDTH_PX,
    TAG_REGEX,
    calculate_line_width_px,
)

__all__ = [
    "CHOICE_MAX_WIDTH_PX",
    "CHOICE_OPTION_PATTERN",
    "CHOICE_TAG_PATTERN",
    "COMPOUND_KA_PREFIXES",
    "COMPOUND_TO_PREFIXES",
    "HYPHEN_BREAK_PATTERN",
    "LATIN_VOWELS",
    "PAGE_DELIM_PATTERN",
    "RUS_CONSONANTS",
    "RUS_VOWELS",
    "SUBPAGE_DELIMITER_PATTERN",
    "collapse_hyphenated_breaks",
    "format_choice_block",
    "split_word_carry",
    "wrap_line_to_width",
    "wrap_text_block",
]

RUS_VOWELS = frozenset("аеёиоуыэюяАЕЁИОУЫЭЮЯ")
RUS_CONSONANTS = frozenset("бвгджзйклмнпрстфхцчшщБВГДЖЗЙКЛМНПРСТФХЦЧШЩ")
LATIN_VOWELS = frozenset("aeiouyAEIOUY")

HYPHEN_BREAK_PATTERN = re.compile(
    r"([a-zA-Zа-яА-ЯёЁ]+)-\s*(?:\r?\n|\{LINE\}|\{PAGE\})\s*(?:(?:\r?\n|\{LINE\}|\{PAGE\})\s*)*([a-zA-Zа-яА-ЯёЁ]+)"
)

SUBPAGE_DELIMITER_PATTERN = re.compile(r"(\{WAIT_KEY\}|\{PAGE\}|\{GLYPH:407\}|\{GLYPH:408\})")
PAGE_DELIM_PATTERN = SUBPAGE_DELIMITER_PATTERN
CHOICE_TAG_PATTERN = re.compile(r"\{GLYPH:(39[4-9]|40[0-3])\}")
CHOICE_MAX_WIDTH_PX = 110
CHOICE_OPTION_PATTERN = re.compile(
    r"\{GLYPH:394\}(?P<c394>.*?)\{GLYPH:395\}"
    r"|\{GLYPH:396\}(?P<c396>.*?)\{GLYPH:397\}"
    r"|\{GLYPH:398\}(?P<c398>.*?)\{GLYPH:399\}"
    r"|\{GLYPH:400\}(?P<c400>.*?)\{GLYPH:401\}"
    r"|\{GLYPH:402\}(?P<c402>.*?)\{GLYPH:403\}",
    re.DOTALL,
)

COMPOUND_TO_PREFIXES = frozenset({
    "что", "кто", "где", "как", "куда", "когда", "почему", "зачем", "откуда",
    "отчего", "сколько",
    "кого", "кому", "кем", "ком", "чего", "чему", "чем",
    "какой", "какая", "какое", "какие", "каком", "какому", "каким", "каких", "какую", "какими",
    "чей", "чья", "чье", "чьё", "чьи", "чьего", "чьей", "чьих", "чьим", "чьими", "чьем", "чьём",
    "так", "все", "всё", "он", "она", "оно", "они", "я", "ты", "мы", "вы",
    "тут", "там", "тот", "та", "те", "то", "опять", "прямо", "да", "уж", "мало",
})

COMPOUND_KA_PREFIXES = frozenset({
    "ну", "на", "давай", "давайте", "дай", "дайте", "гляди", "глянь", "гляньте",
    "смотри", "смотрите", "поди", "постой", "постойте", "подожди", "подождите",
    "слушай", "слушайте", "скажи", "скажите", "покажи", "покажите", "знай",
    "думай", "думайте", "попробуй", "попробуйте", "пойдем", "пойдемте", "посмотрим",
    "погоди", "погодите",
})


def _is_genuine_compound(prefix: str, remainder: str) -> bool:
    """Checks whether a hyphenated pair forms a genuine compound word in Russian."""
    p_lower = prefix.lower()
    r_lower = remainder.lower()

    # Suffixes: {"то", "либо", "нибудь", "ка", "де", "с"}
    if r_lower in {"либо", "нибудь"}:
        return True

    if r_lower == "то" and (
        p_lower in COMPOUND_TO_PREFIXES
        or any(p_lower.endswith("-" + x) for x in COMPOUND_TO_PREFIXES)
    ):
        return True

    if r_lower == "ка" and p_lower in COMPOUND_KA_PREFIXES:
        return True

    if r_lower == "де" and p_lower in {
        "он", "она", "оно", "они", "я", "ты", "мы", "вы", "мол", "говорит", "сказал"
    }:
        return True

    if r_lower == "с" and p_lower in {
        "да", "нет", "извольте", "слушаю", "сударь", "помилуйте"
    }:
        return True

    # Prefixes: {"из", "кое", "по", "во", "в"} (when appropriate)
    if p_lower == "из" and r_lower in {"за", "под", "над"}:
        return True

    if p_lower in {"кое", "кой"}:
        return True

    if p_lower == "по" and (
        r_lower.endswith(("ому", "ему", "ски", "цки", "ьи", "ыни"))
        or r_lower in {"латыни", "памяти", "пустому"}
    ):
        return True

    if p_lower == "во" and r_lower in {"первых", "вторых"}:
        return True

    return bool(
        p_lower == "в"
        and r_lower in {
            "третьих",
            "четвертых",
            "пятых",
            "шестых",
            "седьмых",
            "восьмых",
            "девятых",
            "десятых",
        }
    )


_STRUCTURED_LINE_START = re.compile(r"^(?: {2,}|\{TAG:38\}|®)")
_STRUCTURED_LINE_TABULAR = re.compile(r"\{TAG:38\}\{TAG:38\}|\{TAG:7[0-9A-Fa-f]\}")
_GLYPH_402_403_PATTERN = re.compile(r"\{GLYPH:402\}.*?\{GLYPH:403\}", re.DOTALL)


def _is_structured_line(line: str) -> bool:
    """Checks whether a line uses explicit indentation or tabular tag alignment."""
    return bool(
        _STRUCTURED_LINE_START.match(line) or _STRUCTURED_LINE_TABULAR.search(line)
    )


def _collapse_inline_text(text: str) -> str:
    """Recombines hyphenated breaks and collapses inline newlines and spaces."""
    collapsed = collapse_hyphenated_breaks(text)
    collapsed = re.sub(r"\r?\n|\{LINE\}", " ", collapsed)
    return re.sub(r" +", " ", collapsed).strip()


def split_word_carry(
    word: str,
    available_width_px: int,
    glyph_widths: dict[str, int],
    mode: str = "geo",
) -> tuple[str, str] | None:
    """Splits a word for hyphenation/carry at the end of a line.

    Args:
        word: Word to split (must not contain control tokens or placeholders).
        available_width_px: Remaining pixel width available on current line.
        glyph_widths: Proportional font widths dictionary.
        mode: 'geo' (greedy geometric split), 'syllable' (Russian syllable rules),
              or 'smart_syllable' (selective syllable rules skipping compounds/short words).

    Returns:
        Tuple (prefix_with_hyphen, remainder) or None if word cannot be split.
    """
    if TAG_REGEX.search(word):
        return None

    if mode == "smart_syllable":
        if any(ch in word for ch in "-{}"):
            return None
        if word.endswith(":"):
            return None
        if word.startswith(("«", "„", "(", "[")):
            return None

    m_punct = re.search(r"([^\w\s]+)$", word)
    if m_punct:
        stem = word[: m_punct.start()]
        trailing = m_punct.group(1)
    else:
        stem = word
        trailing = ""

    clean_stem = re.sub(r"[^\w]", "", stem)
    if len(clean_stem) < 4 or len(stem) < 4:
        return None

    if mode == "smart_syllable" and sum(1 for c in stem if c.isalpha()) < 6:
        return None

    has_rus_vowels = any(c in RUS_VOWELS for c in stem)
    vowels = RUS_VOWELS if has_rus_vowels else LATIN_VOWELS

    # Greedily search from longest valid prefix down to minimum 2 chars in stem
    for k in range(len(stem) - 2, 1, -1):
        prefix = stem[:k]
        remainder_stem = stem[k:]

        if not any(c.isalnum() for c in remainder_stem):
            continue

        cand = prefix if prefix.endswith("-") else f"{prefix}-"
        cand_width = calculate_line_width_px(cand, glyph_widths)
        if cand_width > available_width_px:
            continue

        remainder = f"{remainder_stem}{trailing}"

        if mode == "geo":
            return (cand, remainder)

        if mode in ("syllable", "smart_syllable"):
            # Never split directly on an existing hyphen
            if stem[k - 1] == "-" or stem[k] == "-":
                continue

            if mode == "smart_syllable":
                if (
                    sum(1 for c in prefix if c.isalpha()) < 3
                    or sum(1 for c in remainder_stem if c.isalpha()) < 3
                ):
                    continue

            # Both parts must contain at least one vowel
            if not any(c in vowels for c in prefix):
                continue
            if not any(c in vowels for c in remainder_stem):
                continue

            # Do not detach ь, ъ, й (they stay with preceding part)
            if remainder_stem[0] in "ьъйЬЪЙ":
                continue

            # Do not start carried remainder with reflexive verb endings (-тся, -ться, -шься)
            if remainder_stem.lower() in ("тся", "ться", "шься"):
                continue

            # In Russian, do not detach a consonant from its following vowel (e.g. маль-чик, not мальч-ик; мо-локо, not мол-око)
            if (
                remainder_stem[0].lower() in vowels
                and prefix[-1].lower() in RUS_CONSONANTS
            ):
                continue

            # Indivisible double consonants between vowels:
            # Do not split before double consonants (e.g. ва-нна)
            if (
                k < len(stem) - 1
                and stem[k].lower() == stem[k + 1].lower()
                and stem[k].lower() in RUS_CONSONANTS
                and stem[k - 1].lower() in RUS_VOWELS
            ):
                continue

            # Do not split after double consonants (e.g. ванн-ый)
            if (
                k >= 2
                and stem[k - 2].lower() == stem[k - 1].lower()
                and stem[k - 1].lower() in RUS_CONSONANTS
                and stem[k].lower() in RUS_VOWELS
            ):
                continue

            return (cand, remainder)

    return None


def collapse_hyphenated_breaks(text: str) -> str:
    """Collapses hyphenated line and page breaks back into whole words or compound words.

    Distinguishes genuine hyphenated compounds (e.g., 'что-то', 'из-за', 'где-нибудь',
    'по-моему', 'во-первых') from soft hyphens introduced by word carry / hyphenation
    (e.g., 'пре-\\nкрасный' -> 'прекрасный', 'стро-{LINE}ка' -> 'строка').

    Args:
        text: Input string with potential hyphenated line breaks.

    Returns:
        String with hyphenated breaks properly collapsed.
    """
    if not text:
        return ""

    def _replace_break(match: re.Match[str]) -> str:
        prefix = match.group(1)
        remainder = match.group(2)
        if _is_genuine_compound(prefix, remainder):
            return f"{prefix}-{remainder}"
        return f"{prefix}{remainder}"

    prev = None
    curr = text
    while prev != curr:
        prev = curr
        curr = HYPHEN_BREAK_PATTERN.sub(_replace_break, curr)

    return curr


def wrap_line_to_width(
    line: str,
    glyph_widths: dict[str, int],
    max_width_px: int = 220,
    hero_name_width_px: int = DEFAULT_HERO_NAME_WIDTH_PX,
    carry: str | None = None,
    carry_min_gap_px: int = 0,
) -> list[str]:
    """Wraps a single line of text to fit within max_width_px using proportional font metrics.

    Args:
        line: Text line to wrap (may contain control tags or hero tokens).
        glyph_widths: Mapping from character to pixel width.
        max_width_px: Maximum pixel width allowed per line (default 220px).
        hero_name_width_px: Estimated pixel width for dynamic hero tokens (default 30px).
        carry: Optional word hyphenation mode ("geo", "syllable", or "smart_syllable").
        carry_min_gap_px: Minimum remaining empty line space (px) required before
                          smart_syllable attempts splitting a word (default 0 -> 55px).

    Returns:
        List of wrapped lines.
    """
    if calculate_line_width_px(line, glyph_widths, hero_name_width_px) <= max_width_px:
        return [line]

    words = line.split()
    if not words:
        return [line]

    lines: list[str] = []
    current_line = ""
    word_queue = list(words)
    word_idx = 0

    while word_idx < len(word_queue):
        word = word_queue[word_idx]
        word_idx += 1

        if not current_line:
            w = calculate_line_width_px(word, glyph_widths, hero_name_width_px)
            if w <= max_width_px:
                current_line = word
            else:
                if carry:
                    split_mode = "syllable" if carry == "smart_syllable" else carry
                    split_res = split_word_carry(
                        word, max_width_px, glyph_widths, mode=split_mode
                    )
                    if split_res is not None:
                        prefix_hyphen, remainder = split_res
                        lines.append(prefix_hyphen)
                        word_queue.insert(word_idx, remainder)
                        current_line = ""
                        continue
                lines.append(word)
                current_line = ""
        else:
            candidate = f"{current_line} {word}"
            w = calculate_line_width_px(candidate, glyph_widths, hero_name_width_px)
            if w <= max_width_px:
                current_line = candidate
            else:
                if carry:
                    curr_w = calculate_line_width_px(
                        current_line, glyph_widths, hero_name_width_px
                    )
                    space_w = glyph_widths.get(" ", DEFAULT_SPACE_WIDTH_PX)
                    available_px = max_width_px - curr_w - space_w
                    effective_min_gap = (
                        (carry_min_gap_px if carry_min_gap_px > 0 else 55)
                        if carry == "smart_syllable"
                        else 1
                    )
                    if available_px >= effective_min_gap:
                        split_res = split_word_carry(
                            word, available_px, glyph_widths, mode=carry
                        )
                        if split_res is not None:
                            prefix_hyphen, remainder = split_res
                            lines.append(f"{current_line} {prefix_hyphen}")
                            word_queue.insert(word_idx, remainder)
                            current_line = ""
                            continue
                lines.append(current_line)
                current_line = ""
                word_queue.insert(word_idx, word)

    if current_line:
        lines.append(current_line)

    return lines


def _check_subpage_lines(lines: list[str], max_lines: int) -> list[str]:
    """Checks line counts per display sub-page, recognizing {WAIT_KEY} and {GLYPH:407} breaks."""
    warnings: list[str] = []
    sub_pages: list[list[str]] = [[]]
    for line in lines:
        sub_pages[-1].append(line)
        if PAGE_DELIM_PATTERN.search(line):
            sub_pages.append([])

    for sp in sub_pages:
        non_empty = [line for line in sp if line.strip()]
        if len(non_empty) > max_lines:
            warnings.append(f"Page has {len(non_empty)} lines (exceeds max {max_lines})")
    return warnings


def _split_words_into_target_lines(
    words: list[str],
    target_lines: int,
    glyph_widths: dict[str, int],
    max_width_px: int,
    hero_name_width_px: int = DEFAULT_HERO_NAME_WIDTH_PX,
) -> list[str] | None:
    """Attempts to partition words into exactly target_lines where each line fits max_width_px.

    Optimizes for balanced line widths and punctuation boundaries.
    """
    if len(words) < target_lines or target_lines <= 0:
        return None

    if target_lines == 1:
        line = " ".join(words)
        if calculate_line_width_px(line, glyph_widths, hero_name_width_px=hero_name_width_px) <= max_width_px:
            return [line]
        return None

    best_partition: list[str] | None = None
    best_score = float("inf")

    for i in range(1, len(words) - target_lines + 2):
        l1 = " ".join(words[:i])
        w1 = calculate_line_width_px(l1, glyph_widths, hero_name_width_px=hero_name_width_px)
        if w1 > max_width_px:
            break

        rest = _split_words_into_target_lines(
            words[i:],
            target_lines - 1,
            glyph_widths,
            max_width_px,
            hero_name_width_px=hero_name_width_px,
        )
        if rest is not None:
            cand_lines = [l1] + rest
            widths = [
                calculate_line_width_px(line, glyph_widths, hero_name_width_px=hero_name_width_px)
                for line in cand_lines
            ]
            variance = max(widths) - min(widths)

            # Bonus for ending lines at punctuation marks (.?!:;» or ...)
            punct_bonus = 0
            curr_idx = 0
            for line_idx in range(len(cand_lines) - 1):
                curr_idx += len(cand_lines[line_idx].split())
                last_w = words[curr_idx - 1]
                if re.search(r"[.?!:»]$", last_w) or last_w.endswith("..."):
                    punct_bonus -= 150
                elif re.search(r"[,;]$", last_w):
                    punct_bonus -= 30

            score = variance + punct_bonus
            if score < best_score:
                best_score = score
                best_partition = cand_lines

    return best_partition


def _check_choice_segments_width(
    text: str,
    glyph_widths: dict[str, int],
    choice_max_width_px: int,
    hero_name_width_px: int,
    warnings: list[str],
) -> None:
    """Checks bottom-screen choice segments split on {GLYPH:402}..{GLYPH:403}."""
    for seg in _GLYPH_402_403_PATTERN.split(text):
        seg_clean = seg.strip()
        if not seg_clean:
            continue
        seg_w = calculate_line_width_px(
            seg_clean, glyph_widths, hero_name_width_px=hero_name_width_px
        )
        if seg_w > choice_max_width_px:
            warnings.append(
                f"Choice option '{seg_clean}' has width {seg_w}px (exceeds max {choice_max_width_px}px)"
            )


def format_choice_block(
    subpage: str,
    glyph_widths: dict[str, int],
    max_width_px: int = 220,
    max_lines: int = 3,
    auto_paginate: bool = False,
    hero_name_width_px: int = DEFAULT_HERO_NAME_WIDTH_PX,
    reflow: bool = True,
    force: bool = False,
    carry: str | None = None,
    target_prompt_lines: int | None = None,
    choice_max_width_px: int = CHOICE_MAX_WIDTH_PX,
    carry_min_gap_px: int = 0,
) -> tuple[str, list[str]] | None:
    """Formats dialogue choice blocks according to Nintendo DS touch screen invariants.

    Ensures that dialogue choice options ({GLYPH:394}..{GLYPH:403}) are placed on dedicated
    lines below prompt text with \n{TAG:38}{TAG:38} indentation, sanitizes internal newlines
    within choice options to prevent touch screen parsing corruption, and validates choice
    widths against choice_max_width_px (default CHOICE_MAX_WIDTH_PX = 110px) and top-screen
    lines against max_width_px.

    Args:
        subpage: Sub-page string potentially containing dialogue choices.
        glyph_widths: Mapping from character to pixel width.
        max_width_px: Maximum pixel width allowed per line.
        max_lines: Maximum lines allowed per page/dialog box.
        auto_paginate: If True, split into pages with {PAGE} when exceeding max_lines.
        hero_name_width_px: Estimated pixel width for dynamic hero tokens.
        reflow: If True, collapse single line breaks and re-wrap prompt text.
        force: If True, collapse all line breaks in prompt into a single flow.
        carry: Optional word hyphenation mode ("geo", "syllable", or "smart_syllable").
        target_prompt_lines: Optional expected prompt line count from English reference.
        choice_max_width_px: Maximum bottom-screen choice segment width (default 110px).
        carry_min_gap_px: Minimum remaining empty line space (px) for smart_syllable.

    Returns:
        Tuple of (formatted_subpage, list_of_warnings) if choices were detected and formatted,
        or None if no choice blocks were found in subpage.
    """
    matches = list(CHOICE_OPTION_PATTERN.finditer(subpage))
    if not matches:
        return None

    first_m = matches[0]
    prompt_raw = subpage[: first_m.start()]

    m_indent = re.search(r"((?:\{TAG:38\}|®|\s)+)$", prompt_raw)
    if m_indent:
        indent_raw = m_indent.group(1)
        prompt_text = prompt_raw[: m_indent.start()]
    else:
        indent_raw = ""
        prompt_text = prompt_raw

    prompt_clean = prompt_text.strip()
    if "{TAG:38}" in indent_raw:
        indent = "{TAG:38}{TAG:38}"
    elif "®" in indent_raw:
        indent = "®®"
    elif len(indent_raw.strip(" \t")) == 0 and len(indent_raw) >= 2:
        indent = indent_raw.rstrip("\r\n")
    elif prompt_clean:
        indent = "{TAG:38}{TAG:38}"
    else:
        indent = ""

    warnings: list[str] = []
    choice_lines: list[str] = []

    for m in matches:
        if m.group("c394") is not None:
            open_tag, close_tag, inner = "394", "395", m.group("c394")
        elif m.group("c396") is not None:
            open_tag, close_tag, inner = "396", "397", m.group("c396")
        elif m.group("c398") is not None:
            open_tag, close_tag, inner = "398", "399", m.group("c398")
        elif m.group("c400") is not None:
            open_tag, close_tag, inner = "400", "401", m.group("c400")
        else:
            open_tag, close_tag, inner = "402", "403", m.group("c402")

        if "{GLYPH:402}" in inner and "{GLYPH:403}" in inner:
            m_split = re.search(r"(\{GLYPH:402\})(.*?)(\{GLYPH:403\})", inner, re.DOTALL)
            if m_split and ("\n" in m_split.group(2) or "\r" in m_split.group(2)):
                part1 = inner[: m_split.start(1)] + "{GLYPH:402}"
                between = m_split.group(2)
                part2 = "{GLYPH:403}" + inner[m_split.end(3) :]
                p1_clean = _collapse_inline_text(part1)
                p2_clean = _collapse_inline_text(part2)
                clean_between = re.sub(r"\r?\n", "\n", between)
                formatted_opt = (
                    f"{indent}{{GLYPH:{open_tag}}}{p1_clean}{clean_between}{p2_clean}{{GLYPH:{close_tag}}}"
                )
                for vline in formatted_opt.split("\n"):
                    vw = calculate_line_width_px(
                        vline, glyph_widths, hero_name_width_px=hero_name_width_px
                    )
                    if vw > max_width_px:
                        warnings.append(
                            f"Choice option '{vline}' has width {vw}px (exceeds max {max_width_px}px)"
                        )
                _check_choice_segments_width(
                    f"{p1_clean}{clean_between}{p2_clean}",
                    glyph_widths,
                    choice_max_width_px,
                    hero_name_width_px,
                    warnings,
                )
                choice_lines.append(formatted_opt)
                continue

        clean_inner = _collapse_inline_text(inner)
        formatted_opt = f"{indent}{{GLYPH:{open_tag}}}{clean_inner}{{GLYPH:{close_tag}}}"

        if "{GLYPH:402}" in clean_inner and "{GLYPH:403}" in clean_inner:
            full_w = calculate_line_width_px(
                formatted_opt, glyph_widths, hero_name_width_px=hero_name_width_px
            )
            if full_w > max_width_px:
                warnings.append(
                    f"Choice option '{formatted_opt}' has width {full_w}px (exceeds max {max_width_px}px)"
                )
            _check_choice_segments_width(
                clean_inner,
                glyph_widths,
                choice_max_width_px,
                hero_name_width_px,
                warnings,
            )
        else:
            w = calculate_line_width_px(
                clean_inner, glyph_widths, hero_name_width_px=hero_name_width_px
            )
            if w > choice_max_width_px:
                warnings.append(
                    f"Choice option '{clean_inner}' has width {w}px (exceeds max {choice_max_width_px}px)"
                )

        choice_lines.append(formatted_opt)

    prompt_carry = None if target_prompt_lines is not None else carry
    prompt_lines: list[str] = []
    if prompt_clean:
        raw_lines = [
            collapse_hyphenated_breaks(rl).strip()
            for rl in re.split(r"\r?\n|\{LINE\}", prompt_clean)
            if rl.strip()
        ]
        all_fit = bool(
            raw_lines
            and all(
                calculate_line_width_px(rl, glyph_widths, hero_name_width_px=hero_name_width_px) <= max_width_px
                for rl in raw_lines
            )
        )

        p_text = _collapse_inline_text(prompt_clean)
        words = p_text.split() if p_text else []

        if target_prompt_lines is not None and target_prompt_lines > 1:
            if len(raw_lines) == target_prompt_lines and all_fit:
                prompt_lines = raw_lines
            elif len(raw_lines) < target_prompt_lines or not all_fit:
                sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+", p_text) if s.strip()]
                if (
                    len(sentences) == target_prompt_lines
                    and all(calculate_line_width_px(s, glyph_widths, hero_name_width_px=hero_name_width_px) <= max_width_px for s in sentences)
                ):
                    prompt_lines = sentences
                else:
                    split_cand = _split_words_into_target_lines(
                        words,
                        target_prompt_lines,
                        glyph_widths,
                        max_width_px=max_width_px,
                        hero_name_width_px=hero_name_width_px,
                    )
                    if split_cand is not None:
                        prompt_lines = split_cand
                    elif all_fit and len(raw_lines) > 0:
                        prompt_lines = raw_lines
                    elif p_text:
                        prompt_lines = wrap_line_to_width(
                            p_text,
                            glyph_widths,
                            max_width_px=max_width_px,
                            hero_name_width_px=hero_name_width_px,
                            carry=prompt_carry,
                            carry_min_gap_px=carry_min_gap_px,
                        )
            else:
                sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+", p_text) if s.strip()]
                if (
                    len(sentences) == target_prompt_lines
                    and all(calculate_line_width_px(s, glyph_widths, hero_name_width_px=hero_name_width_px) <= max_width_px for s in sentences)
                ):
                    prompt_lines = sentences
                else:
                    split_cand = _split_words_into_target_lines(
                        words,
                        target_prompt_lines,
                        glyph_widths,
                        max_width_px=max_width_px,
                        hero_name_width_px=hero_name_width_px,
                    )
                    prompt_lines = split_cand if split_cand is not None else raw_lines
        elif target_prompt_lines is None and len(raw_lines) > 1 and all_fit:
            prompt_lines = raw_lines
        elif force or reflow:
            if p_text:
                prompt_lines = wrap_line_to_width(
                    p_text,
                    glyph_widths,
                    max_width_px=max_width_px,
                    hero_name_width_px=hero_name_width_px,
                    carry=prompt_carry,
                    carry_min_gap_px=carry_min_gap_px,
                )
        else:
            for rl in raw_lines:
                prompt_lines.extend(
                    wrap_line_to_width(
                        rl,
                        glyph_widths,
                        max_width_px=max_width_px,
                        hero_name_width_px=hero_name_width_px,
                        carry=prompt_carry,
                        carry_min_gap_px=carry_min_gap_px,
                    )
                )

    page_lines = prompt_lines + choice_lines

    if auto_paginate:
        if len(page_lines) <= max_lines:
            formatted_subpage = "\n".join(page_lines)
        else:
            avail_prompt = max(0, max_lines - len(choice_lines))
            if prompt_lines:
                if avail_prompt > 0 and len(prompt_lines) > avail_prompt:
                    overflow_prompt = prompt_lines[:-avail_prompt]
                    final_prompt = prompt_lines[-avail_prompt:]
                elif avail_prompt == 0:
                    overflow_prompt = prompt_lines
                    final_prompt = []
                else:
                    overflow_prompt = []
                    final_prompt = prompt_lines

                pages: list[str] = []
                if overflow_prompt:
                    chunk_size = max(1, max_lines)
                    for i in range(0, len(overflow_prompt), chunk_size):
                        pages.append("\n".join(overflow_prompt[i : i + chunk_size]))

                final_page_lines = final_prompt + choice_lines
                pages.append("\n".join(final_page_lines))
                formatted_subpage = "{PAGE}".join(pages)
            else:
                chunk_size = max(1, max_lines)
                chunks = [
                    choice_lines[i : i + chunk_size]
                    for i in range(0, len(choice_lines), chunk_size)
                ]
                formatted_subpage = "{PAGE}".join("\n".join(c) for c in chunks)
    else:
        warnings.extend(_check_subpage_lines(page_lines, max_lines))
        formatted_subpage = "\n".join(page_lines)

    return formatted_subpage, warnings


def _format_subpage(
    subpage: str,
    glyph_widths: dict[str, int],
    max_width_px: int = 220,
    max_lines: int = 3,
    auto_paginate: bool = False,
    hero_name_width_px: int = DEFAULT_HERO_NAME_WIDTH_PX,
    reflow: bool = True,
    force: bool = False,
    carry: str | None = None,
    target_prompt_lines: int | None = None,
    choice_max_width_px: int = CHOICE_MAX_WIDTH_PX,
    carry_min_gap_px: int = 0,
) -> tuple[str, list[str]]:
    """Formats and validates an individual sub-page block.

    Args:
        subpage: Sub-page string between delimiters.
        glyph_widths: Mapping from character to pixel width.
        max_width_px: Maximum pixel width allowed per line.
        max_lines: Maximum lines allowed per page/dialog box.
        auto_paginate: If True, split into pages with {PAGE} when exceeding max_lines.
        hero_name_width_px: Estimated pixel width for dynamic hero tokens.
        reflow: If True, collapse single line breaks and re-wrap paragraphs.
        force: If True, collapse all line breaks into a single flow.
        carry: Optional word hyphenation mode ("geo", "syllable", or "smart_syllable").
        target_prompt_lines: Optional expected prompt line count from English reference.
        choice_max_width_px: Maximum bottom-screen choice segment width (default 110px).
        carry_min_gap_px: Minimum remaining empty line space (px) for smart_syllable.

    Returns:
        Tuple of (formatted_subpage, list_of_warnings).
    """
    if not subpage:
        return "", []

    if CHOICE_TAG_PATTERN.search(subpage):
        choice_res = format_choice_block(
            subpage,
            glyph_widths=glyph_widths,
            max_width_px=max_width_px,
            max_lines=max_lines,
            auto_paginate=auto_paginate,
            hero_name_width_px=hero_name_width_px,
            reflow=reflow,
            force=force,
            carry=carry,
            target_prompt_lines=target_prompt_lines,
            choice_max_width_px=choice_max_width_px,
            carry_min_gap_px=carry_min_gap_px,
        )
        if choice_res is not None:
            return choice_res

    if force:
        clean_text = _collapse_inline_text(subpage)
        if not clean_text:
            return "", []

        page_lines = wrap_line_to_width(
            clean_text,
            glyph_widths,
            max_width_px=max_width_px,
            hero_name_width_px=hero_name_width_px,
            carry=carry,
            carry_min_gap_px=carry_min_gap_px,
        )
    elif max_lines == 1:
        raw_lines = re.split(r"\r?\n|\{LINE\}", subpage)
        page_lines = []
        for rl in raw_lines:
            if rl.strip() or rl == "":
                page_lines.extend(
                    wrap_line_to_width(
                        rl,
                        glyph_widths,
                        max_width_px=max_width_px,
                        hero_name_width_px=hero_name_width_px,
                        carry=carry,
                        carry_min_gap_px=carry_min_gap_px,
                    )
                )
        if not page_lines and subpage:
            page_lines = [subpage]
    elif reflow:
        raw_lines = re.split(r"\r?\n|\{LINE\}", subpage)
        if any(_is_structured_line(rl) for rl in raw_lines):
            page_lines = []
            prose_buf: list[str] = []

            def _flush_prose() -> None:
                if not prose_buf:
                    return
                p_clean = _collapse_inline_text("\n".join(prose_buf))
                if p_clean:
                    page_lines.extend(
                        wrap_line_to_width(
                            p_clean,
                            glyph_widths,
                            max_width_px=max_width_px,
                            hero_name_width_px=hero_name_width_px,
                            carry=carry,
                            carry_min_gap_px=carry_min_gap_px,
                        )
                    )
                prose_buf.clear()

            for rl in raw_lines:
                if not rl.strip():
                    _flush_prose()
                    page_lines.append("")
                elif _is_structured_line(rl):
                    _flush_prose()
                    page_lines.extend(
                        wrap_line_to_width(
                            rl,
                            glyph_widths,
                            max_width_px=max_width_px,
                            hero_name_width_px=hero_name_width_px,
                            carry=carry,
                            carry_min_gap_px=carry_min_gap_px,
                        )
                    )
                else:
                    prose_buf.append(rl)
            _flush_prose()
        else:
            paragraphs = re.split(r"(?:\r?\n){2,}", subpage)
            page_lines = []
            for para in paragraphs:
                p_clean = _collapse_inline_text(para)
                if p_clean:
                    page_lines.extend(
                        wrap_line_to_width(
                            p_clean,
                            glyph_widths,
                            max_width_px=max_width_px,
                            hero_name_width_px=hero_name_width_px,
                            carry=carry,
                            carry_min_gap_px=carry_min_gap_px,
                        )
                    )
    else:
        raw_lines = re.split(r"\r?\n|\{LINE\}", subpage)
        page_lines = []
        for raw_line in raw_lines:
            page_lines.extend(
                wrap_line_to_width(
                    raw_line,
                    glyph_widths,
                    max_width_px=max_width_px,
                    hero_name_width_px=hero_name_width_px,
                    carry=carry,
                    carry_min_gap_px=carry_min_gap_px,
                )
            )

    warnings: list[str] = []
    if auto_paginate:
        if page_lines:
            chunk_size = max(1, max_lines)
            chunks = [
                page_lines[i : i + chunk_size]
                for i in range(0, len(page_lines), chunk_size)
            ]
            formatted_subpage = "{PAGE}".join("\n".join(chunk) for chunk in chunks)
        else:
            formatted_subpage = ""
    else:
        warnings.extend(_check_subpage_lines(page_lines, max_lines))
        formatted_subpage = "\n".join(page_lines)

    return formatted_subpage, warnings


def wrap_text_block(
    text: str,
    glyph_widths: dict[str, int],
    max_width_px: int = 220,
    max_lines: int = 3,
    auto_paginate: bool = False,
    hero_name_width_px: int = DEFAULT_HERO_NAME_WIDTH_PX,
    reflow: bool = True,
    force: bool = False,
    carry: str | None = None,
    target_prompt_lines: int | list[int | None] | None = None,
    choice_max_width_px: int = CHOICE_MAX_WIDTH_PX,
    carry_min_gap_px: int = 0,
) -> tuple[str, list[str]]:
    """Word-wraps dialogue text and optionally paginates across dialog boxes.

    Preserves existing sub-page delimiters ({WAIT_KEY}, {PAGE}, {GLYPH:407}, {GLYPH:408})
    unless force=True collapses {PAGE} for re-pagination. Text blocks between delimiters
    are wrapped and validated as independent sub-pages.

    Args:
        text: Full dialogue or description text block.
        glyph_widths: Mapping from character to pixel width.
        max_width_px: Maximum pixel width allowed per line (default 220px).
        max_lines: Maximum lines allowed per page/dialog box (default 3).
        auto_paginate: If True, automatically split pages exceeding max_lines with {PAGE}.
                       If False, keep lines together and generate a warning.
        hero_name_width_px: Estimated pixel width for dynamic hero tokens (default 30px).
        reflow: If True, collapse ragged single line breaks and re-wrap paragraphs.
                If False, preserve existing line breaks if within width.
        force: If True, force complete text collapse and repacking across {PAGE}.
        carry: Optional word hyphenation mode ("geo", "syllable", or "smart_syllable").
        target_prompt_lines: Optional expected prompt line count (single int or per-subpage list).
        choice_max_width_px: Maximum bottom-screen choice segment width (default 110px).
        carry_min_gap_px: Minimum remaining empty line space (px) for smart_syllable.

    Returns:
        Tuple of (formatted_text, list_of_warnings).
    """
    if not text:
        return "", []

    text_to_process = re.sub(r"\{PAGE\}", " ", text) if force else text

    parts = re.split(SUBPAGE_DELIMITER_PATTERN, text_to_process)
    subpages = parts[0::2]
    delimiters = parts[1::2]

    formatted_subpages: list[str] = []
    all_warnings: list[str] = []

    for idx, subpage in enumerate(subpages):
        sp_target_prompt = (
            target_prompt_lines[idx]
            if isinstance(target_prompt_lines, list) and idx < len(target_prompt_lines)
            else (None if isinstance(target_prompt_lines, list) else target_prompt_lines)
        )
        f_sub, w_sub = _format_subpage(
            subpage,
            glyph_widths=glyph_widths,
            max_width_px=max_width_px,
            max_lines=max_lines,
            auto_paginate=auto_paginate,
            hero_name_width_px=hero_name_width_px,
            reflow=reflow,
            force=force,
            carry=carry,
            target_prompt_lines=sp_target_prompt,
            choice_max_width_px=choice_max_width_px,
            carry_min_gap_px=carry_min_gap_px,
        )
        formatted_subpages.append(f_sub)
        all_warnings.extend(w_sub)

    result_parts: list[str] = []
    for i, f_sub in enumerate(formatted_subpages):
        result_parts.append(f_sub)
        if i < len(delimiters):
            delim = delimiters[i]
            result_parts.append(delim)
            if (
                delim in ("{WAIT_KEY}", "{GLYPH:407}", "{GLYPH:408}")
                and i + 1 < len(formatted_subpages)
                and formatted_subpages[i + 1]
                and not formatted_subpages[i + 1].startswith("\n")
                and not (delim == "{WAIT_KEY}" and formatted_subpages[i + 1].startswith("{GLYPH:384}"))
            ):
                result_parts.append("\n")

    formatted_text = "".join(result_parts)
    return formatted_text, all_warnings
