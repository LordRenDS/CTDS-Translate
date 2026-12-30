"""Static script QA auditor for Chrono Trigger DS translation files.

Audits dialogue and UI translation JSON files across the repository to detect:
1. Banned MT patterns, un-unified/non-canonical glossary terms, and straight ASCII quotes in Russian text.
2. Choice formatting violations: missing leading newline or internal newlines within choice options.
3. Sub-page line overflows: sub-pages between {WAIT_KEY} / {PAGE} exceeding line limits (>3 for dialogue).
4. NPC gender mismatches: feminine past-tense verbs in male speech blocks, masculine 1st-person verbs
   in female speech blocks/sub-pages, and masculine agreement for Azala.
5. Hanging punctuation starting a line and choice prompt line count parity against original English.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from src.text.metrics import calculate_line_width_px, load_glyph_metrics
from src.text.presets import WINDOW_PRESETS, TextWindowPreset, get_constraints_for_entry
from src.text.reflow import wrap_line_to_width

__all__ = [
    "AZALA_MASC_AGREEMENT",
    "BANNED_PATTERNS",
    "FEMININE_PAST_VERBS",
    "HANGING_PUNCT_START",
    "KNOWN_FEMALE_BLOCKS",
    "KNOWN_FEMALE_SPEAKERS",
    "KNOWN_MALE_BLOCKS",
    "KNOWN_MALE_SPEAKERS",
    "MASCULINE_1P_VERBS",
    "audit_date_consistency",
    "audit_item_consistency",
    "audit_location_consistency",
    "audit_monster_uniqueness",
    "audit_script_directory",
    "audit_script_entry",
    "audit_script_file",
    "audit_tech_consistency",
    "load_small_glyph_metrics",
    "main",
]

# 1. Banned translation patterns and machine translation artifacts
BANNED_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\bтехников\b", re.IGNORECASE),
        "banned term 'техников' found in translation (referring to techs; use 'техник')",
    ),
    (
        re.compile(r"уровень\s+владения", re.IGNORECASE),
        "banned MT term 'уровень владения' found in translation (referring to weapon types; use 'типы оружия' or 'специализация')",
    ),
    (
        re.compile(r"Медленно\s+Увеличивает", re.IGNORECASE),
        "banned merged status pattern 'Медленно Увеличивает' found in translation (use 'Замедление')",
    ),
    (
        re.compile(r"\{(?:CRONO|MARLE|LUCCA|ROBO|FROG|AYLA|MAGUS|EPOCH)\}['’`-]?[а-яёА-ЯЁa-zA-Z]+"),
        "dynamic token has attached case ending/suffix (rephrase sentence so token stands in Nominative case)",
    ),
    (
        re.compile(
            r"\b(?:Железный\s+Бегун|Кот-Спринтер|Бравый\s+Солдат|Бравого\s+Солдата|Бегун-солдат|Стальной\s+бегун|Зелёный\s+тихоход)\b"
        ),
        "non-canonical Millennial Fair racer name found (use Стальной Бегун, Зелёный Тихоход, Каталак, Бравый Бегун)",
    ),
    (
        re.compile(r"\bХроно\b(?!\s*Триггер)"),
        "non-canonical protagonist name 'Хроно' found (use 'Кроно'; only 'Хроно Триггер' is allowed with Х)",
    ),
    (
        re.compile(r"\bГейтс\b", re.IGNORECASE),
        "banned transliteration 'Гейтс' found (referring to Gates; use 'Врата' or 'Вратами')",
    ),
    (
        re.compile(r"\bв\s+(?:этой|эту)\s+зал[еу]?\b", re.IGNORECASE),
        "incorrect gender form 'в этой зале/залу' found (use 'в этом зале' or 'в этой комнате')",
    ),
    (
        re.compile(r"\bВпрочем,\s+пустое\b", re.IGNORECASE),
        "stilted translation 'Впрочем, пустое' found (use 'Впрочем, не будем об этом' or 'Ну да неважно')",
    ),
    (
        re.compile(r"\bДалтон\w*", re.IGNORECASE),
        "non-canonical character name 'Далтон' found (use 'Дальтон')",
    ),
    (
        re.compile(
            r"(?:\bДива\s+Блоха\b|(?:^|\n|\{WAIT_KEY\}|\{PAGE\}|\{GLYPH:40[78]\})Блоха:|\bБюстье\s+Блохи\b)",
            re.IGNORECASE,
        ),
        "non-canonical character name/term for Flea found (use 'Фли')",
    ),
    (
        re.compile(r"\bГуарди\w*", re.IGNORECASE),
        "non-canonical kingdom/location name 'Гуардия' found (use 'Гардия')",
    ),
    (
        re.compile(r"\bБельтазар\w*", re.IGNORECASE),
        "non-canonical character name 'Бельтазар' found (use 'Бальтазар')",
    ),
    (
        re.compile(r"\bМасамуне\b", re.IGNORECASE),
        "non-canonical weapon name 'Масамуне' found (use 'Масамунэ')",
    ),
    (
        re.compile(r"\bКра[йюе]\s+Врем[её]н\b|\bКон(?:ец|ца|цу|цом|це)\s+Времени\b", re.IGNORECASE),
        "non-canonical End of Time name found (use 'Конец Времён' / 'Конца Времён')",
    ),
    (
        re.compile(r"\bПодводн\w+\s+двор\w*", re.IGNORECASE),
        "non-canonical location name 'Подводный дворец' found (use 'Океанский дворец')",
    ),
    (
        re.compile(
            r"\bЛинн\b|\bКолокол[ауе]?\s+Лине\b|\b[Пп]лощад[иью]?\s+Лине\b|\bЛини-сквер\w*",
            re.IGNORECASE,
        ),
        "non-canonical Leene name variant found (use 'Лина' / 'Лины')",
    ),
    (
        re.compile(r"\bГуру\b", re.IGNORECASE),
        "non-canonical title 'Гуру' found (use 'Мудрец')",
    ),
    (
        re.compile(
            r"\bВладык[аиеуо]\w*\s+(?:Зла|мистиков|тьмы|демонов)\b|\bВелики[ймях]+\s+Магистр\w*\b|\bТвердын[яиюе]\s+Владыки\b",
            re.IGNORECASE,
        ),
        "non-canonical Fiendlord title/keep found (use 'Повелитель демонов')",
    ),
    (
        re.compile(r"\bДенадор(?:а|у|ом|е|ы|ов)\b", re.IGNORECASE),
        "declined 'Денадоро' form found (use indeclinable 'Денадоро')",
    ),
    (
        re.compile(r"\bПространственн\w+\s+вихр\w*", re.IGNORECASE),
        "non-canonical term 'Пространственный вихрь' found (use 'Вихрь измерений')",
    ),
    (
        re.compile(r"\bРадужн\w+\s+панцир\w*", re.IGNORECASE),
        "non-canonical item name 'Радужный панцирь' found (use 'Радужная раковина')",
    ),
    (
        re.compile(r"\bЗатмени\w+\s+Времени\b", re.IGNORECASE),
        "non-canonical tech/event name 'Затмение Времени' found (use 'Затмение Времён')",
    ),
    (
        re.compile(r"\bЧёрн\w+\s+Предзнаменован\w*", re.IGNORECASE),
        "non-canonical location name 'Чёрное Предзнаменование' found (use 'Чёрное Знамение')",
    ),
    (
        re.compile(r"\bГенокупол\w*", re.IGNORECASE),
        "non-canonical location name 'Генокупол' found (use 'Купол Гено')",
    ),
    (
        re.compile(r"\bАрен\w*\s+Времён\b", re.IGNORECASE),
        "non-canonical location name 'Арена Времён' found (use 'Арена Веков')",
    ),
    (
        re.compile(r"\bЗнач(?:ок|ка|ку|ком|ке)\s+[Гг]ероя\b", re.IGNORECASE),
        "non-canonical item name 'Значок Героя' found (use 'Знак героя')",
    ),
    (
        re.compile(r"\bЛогов\w+\s+Тирана\b", re.IGNORECASE),
        "non-canonical location name 'Логово Тирана' found (use 'Логово Тиранно')",
    ),
    (
        re.compile(r"\bПросветлённ\w*|\bПриземлённ\w*|\bЗемнородн\w*", re.IGNORECASE),
        "non-canonical Zeal caste name found (use 'Просвещённые' / 'Земные')",
    ),
    (
        re.compile(r"\bгрязеро\w*", re.IGNORECASE),
        "non-canonical monster name 'грязерои' found (use 'Грязезверь' / 'грязезверей')",
    ),
    (
        re.compile(r"\bКроули\b", re.IGNORECASE),
        "non-canonical monster name 'Кроули' found (use 'Краули')",
    ),
    (
        re.compile(r"\bЭцитозавр\w*", re.IGNORECASE),
        "non-canonical monster name 'Эцитозавр' found (use 'Аэцитозавр')",
    ),
    (
        re.compile(
            r"\b(?:снести|сносил\w*)\s+(?:немало\s+)?(?:бол[иью]|гор[еяю]|тьм[уые]|мук\w*|страдан\w*)",
            re.IGNORECASE,
        ),
        "awkward calque 'снести/сносить' for enduring pain/darkness found (use 'пережить' / 'терпеть')",
    ),
    (
        re.compile(r"\bТьм[аыуе]\s+Вечности\b", re.IGNORECASE),
        "non-canonical triple tech name 'Тьма Вечности' found (use 'Вечная Тьма')",
    ),
    (
        re.compile(r"\bВихрь-Удар\b", re.IGNORECASE),
        "non-canonical triple tech name 'Вихрь-Удар' found (use 'Удар Вращением')",
    ),
    (
        re.compile(r"\bОмега\s+Вспышка\b", re.IGNORECASE),
        "non-canonical triple tech name 'Омега Вспышка' found (use 'Омега-Вспышка')",
    ),
    (
        re.compile(r"\bРасскол\w*", re.IGNORECASE),
        "typo 'Расскол' found (use 'Раскол')",
    ),
    (
        re.compile(r"\bХвос\s+Динозавра\b", re.IGNORECASE),
        "typo 'Хвос Динозавра' found (use 'Хвост Динозавра')",
    ),
    (
        re.compile(r"\bЛедянн\w*", re.IGNORECASE),
        "spelling typo 'Ледянной/Ледянная' found (use 'Ледяной/Ледяная')",
    ),
    (
        re.compile(r"\bДельта-сил\w*", re.IGNORECASE),
        "non-canonical triple tech name 'Дельта-сила' found (use 'Дельта-Форс')",
    ),
    (
        re.compile(r"\b[ХX]-Удар\b"),
        "non-canonical dual tech name 'Х-Удар' found (use 'Удар Накрест')",
    ),
    (
        re.compile(
            r"(?:(?<![А-Яа-яЁё])до\s+н\.\s*э\.|(?<![А-Яа-яЁё])н\.\s*э\.|\b(?:до\s+)?нашей\s+эры\b)",
            re.IGNORECASE,
        ),
        "non-unified era suffix ('до н. э.' / 'н. э.' / 'нашей эры') found (use unified signed year format, e.g. '-65 000 000 г.', '1000 г.', or 'Доист.' for Prehistory)",
    ),
    (
        re.compile(r"\bвыгада\w*", re.IGNORECASE),
        "awkward verb 'выгадать' found (use 'выиграть' or 'получить')",
    ),
    (
        re.compile(r"\bЛес[ауе]?\s+тысячелет\w*", re.IGNORECASE),
        "non-canonical location 'Лес тысячелетий' found (use 'Вековой лес')",
    ),
    (
        re.compile(r"\bВелик\w+\s+южн\w+\s+болот\w*", re.IGNORECASE),
        "non-canonical location 'Великое южное болото' found (use 'Великое болото')",
    ),
    (
        re.compile(r"\bИзумрудн\w+\s+пик\w*", re.IGNORECASE),
        "non-canonical location 'Изумрудный пик' found (use 'Изумрудная гора')",
    ),
    (
        re.compile(r"\bКам(?:ень|ня|ню|нем|не)\s+призмы\b", re.IGNORECASE),
        "non-canonical item 'Камень призмы' found (use 'Призма-камень')",
    ),
    (
        re.compile(r"\bКам(?:ень|ня|ню|нем|не)\s+святого\b", re.IGNORECASE),
        "non-canonical item 'Камень святого' found (use 'Священный камень')",
    ),
    (
        re.compile(r"\bЗнак\w*\s+рептит\w*", re.IGNORECASE),
        "non-canonical item 'Знак рептитов' found (use 'Метка рептитов')",
    ),
    (
        re.compile(r"\bПутеводн\w+\s+кам(?:ень|ня|ню|нем|не)\b", re.IGNORECASE),
        "non-canonical item 'Путеводный камень' found (use 'Путевой камень')",
    ),
    (
        re.compile(r"\bБожественн\w+\s+древ\w*", re.IGNORECASE),
        "non-canonical item 'Божественное древо/древесина' found (use 'Древо богов')",
    ),
    (
        re.compile(r"\bПрочн\w+\s+лоз\w*", re.IGNORECASE),
        "non-canonical item 'Прочные лозы' found (use 'Крепкие лианы')",
    ),
    (
        re.compile(r"\bГреб(?:ень|ня|ню|нем|не)\s+доблести\b", re.IGNORECASE),
        "non-canonical item 'Гребень доблести' found (use 'Герб доблести')",
    ),
    (
        re.compile(r"\bЭлементальн\w+\s+эгид\w*", re.IGNORECASE),
        "non-canonical item 'Элементальный эгид' found (use 'Стихийная эгида')",
    ),
    (
        re.compile(r"\bДоспех\w*\s+ящера\b", re.IGNORECASE),
        "non-canonical item 'Доспех ящера' found (use 'Кожа ящера')",
    ),
    (
        re.compile(r"\bБрон[яиюе]\s+сверхновой\b", re.IGNORECASE),
        "non-canonical item 'Броня сверхновой' found (use 'Доспех Нова')",
    ),
    (
        re.compile(r"\bОскол\w+\s+радуги\b", re.IGNORECASE),
        "non-canonical item 'Осколок радуги' found (use 'Радужный осколок')",
    ),
    (
        re.compile(r"\b(?:Белы[йм]|Чёрны[йм])\s+нагрудник\w*", re.IGNORECASE),
        "non-canonical armor 'Белый/Чёрный нагрудник' found (use 'Белый панцирь' / 'Чёрный панцирь')",
    ),
    (
        re.compile(r"\bбудет\s+довольно\b", re.IGNORECASE),
        "awkward calque 'будет довольно' found (use 'хватит' or 'будет достаточно')",
    ),
    (
        re.compile(r"\bОскол\w*\s+люмицит\w*", re.IGNORECASE),
        "non-canonical / too-wide item 'Осколок люмицита' found (clips to 'Осколок' in Bestiary; use 'Люмицит')",
    ),
    (
        re.compile(r"\bСлэшер\s+II\b", re.IGNORECASE),
        "non-canonical weapon 'Слэшер II' found (use 'Рассекатель II')",
    ),
    (
        re.compile(r"\bРубинов\w+\s+ружь\w*", re.IGNORECASE),
        "non-canonical weapon 'Рубиновое ружьё' found (use 'Рубиновый пистолет')",
    ),
    (
        re.compile(r"\bмастерств\w*[^.!?]{0,60}\bвладел\w*\b", re.IGNORECASE),
        "awkward calque pairing 'мастерство' with 'владел' found (use 'умел' / 'достигал' / 'обладал')",
    ),
    (
        re.compile(r"\bверн(?:уть|ул\w*|ёт|ём|ёте|ут|и|ите)\b[^.!?]{0,60}\bу\s+[А-Яа-яЁё]", re.IGNORECASE),
        "awkward verb government 'вернуть ... у ...' found (use 'забрать/отнять у')",
    ),
    (
        re.compile(r"\bкоролевств[аоуе]м?\b[^.!?]{0,60}[.!?]\s*(?:Храните|Берегите|Защищайте)\s+её\b", re.IGNORECASE),
        "gender mismatch: feminine pronoun 'её' referring to neuter 'королевство' (use 'его')",
    ),
    (
        re.compile(r"\b(?:нам|мне|тебе|вам|ему|ей|им)\s+должно\b", re.IGNORECASE),
        "archaic/ambiguous impersonal '<dat> должно' construction found (use 'мы должны' / 'я должен' / 'мне нужно')",
    ),
    (
        re.compile(
            r"\b(?:мне|нам|тебе|вам|ему|ей|им)\s+(?:никогда|ни\s+за\s+что|уже|более)\s+бы\s+не\s+[а-яё]{4,}(?:ть|ти|чь|ться)\b",
            re.IGNORECASE,
        ),
        "stilted dative + 'никогда бы не' + infinitive construction found (use finite subjunctive, e.g. 'я бы никогда не обрёл')",
    ),
    (
        re.compile(r"\bникому\s+не\s+должно\b|\bобычаи\s+должно\b", re.IGNORECASE),
        "archaic impersonal 'никому не должно' / 'обычаи должно' construction found (use 'никто не должен' / 'обычаи нужно соблюдать')",
    ),
    (
        re.compile(r"\bсколько\b[^.!?]{0,40}\bпотребн[ы]\b", re.IGNORECASE),
        "ungrammatical plural agreement 'сколько ... потребны' found (use 'потребуется' / 'уйдёт')",
    ),
    (
        re.compile(r"\bя\s+мнил\b", re.IGNORECASE),
        "over-stilted archaism 'я мнил' found (use 'я полагал' / 'я думал')",
    ),
    (
        re.compile(r"\bдактил(?:а|у|ом|е)?\b", re.IGNORECASE),
        "misspelled 'дактил' (missing soft sign; use 'дактиль' / 'дактиля')",
    ),
)

CYRILLIC_CHAR_RE: re.Pattern[str] = re.compile(r"[А-Яа-яЁё]")

# 2. Choice tag pairs and regexes
CHOICE_OPEN_TAGS: re.Pattern[str] = re.compile(r"\{GLYPH:(394|396|398|400)\}")
CHOICE_PAIRS: tuple[tuple[int, int], ...] = (
    (394, 395),
    (396, 397),
    (398, 399),
    (400, 401),
)
CHOICE_PAIR_PATTERNS: tuple[tuple[int, re.Pattern[str]], ...] = tuple(
    (open_id, re.compile(rf"\{{GLYPH:{open_id}\}}(.*?)\{{GLYPH:{close_id}\}}", re.DOTALL))
    for open_id, close_id in CHOICE_PAIRS
)
PREC_STRIP_REGEX: re.Pattern[str] = re.compile(r"(?:\{TAG:38\}|®|[ \t])+$")

# 3. Sub-page boundary split pattern
SUBPAGE_SPLIT: re.Pattern[str] = re.compile(r"\{WAIT_KEY\}|\{PAGE\}|\{GLYPH:407\}|\{GLYPH:408\}")
GLYPH_PAGE_DELIM_MISSING_NL: re.Pattern[str] = re.compile(r"(\{GLYPH:40[78]\})(?!\n|\r\n|$)")
WAIT_KEY_MISSING_NL: re.Pattern[str] = re.compile(r"(\{WAIT_KEY\})(?!\n|\r\n|\{GLYPH:384\}|$)")

# 4. Russian gender-specific verb & agreement patterns
FEMININE_PAST_VERBS: re.Pattern[str] = re.compile(
    r"\b(видела|сказала|пошла|думала|хотела|забыла|слышала|решила|пришла|смогла|знала|нашла|была|ждала|поняла|взяла|отдала|просила|спросила)\b",
    re.IGNORECASE,
)

_MASC_1P_VERB_STEMS = (
    r"(?:был|видел|сказал|пошёл|думал|хотел|забыл|слышал|слыхал|"
    r"решил|пришёл|смог|знал|нашёл|ждал|понял|взял|отдал|просил|спросил|"
    r"подумал|увидел|услышал|узнал|поверил|боялся|пытался|надеялся|ошибался|"
    r"привык|мог|успел|захотел|попытался|собрался|стал|сделал|вспомнил|"
    r"почувствовал|пережил|потерял|остался|вернулся|отправился|решился)"
)
MASCULINE_1P_VERBS: re.Pattern[str] = re.compile(
    rf"(?:\bя\s+(?:(?:не|так|очень|уже|тоже|сразу|сперва|сначала|всегда|никогда|просто|даже)\s+)?{_MASC_1P_VERB_STEMS}\b|\b{_MASC_1P_VERB_STEMS}\s+я\b)",
    re.IGNORECASE,
)

AZALA_MASC_AGREEMENT: re.Pattern[str] = re.compile(
    r"\bАзала\s+(?:очень\s+)?умный\b|\b(?:убежал|сбежал)\s+Азала\b|\bАзала\s+(?:убежал|сбежал)\b|Азала:[^.!?\n]*\bЗа\s+дурака\b",
    re.IGNORECASE,
)

FEMALE_SPEAKER_PREFIX: re.Pattern[str] = re.compile(
    r"^\s*(?:\{(?:MARLE|LUCCA|AYLA)\}|Шала|Лина|Азала|Мама|Мать|Лара|Элейн|Атропос|Фиона|Королева\s+Зил)\s*:"
)

# 5. Designated male/female speech blocks and character names
KNOWN_MALE_BLOCKS: set[tuple[str, int]] = {
    ("cmes0.json", 77),
    ("cmes0", 77),
}

KNOWN_FEMALE_BLOCKS: set[tuple[str, int]] = {
    ("mess0.json", 54),
    ("mess0", 54),
    ("mest5.json", 114),
    ("mest5", 114),
    ("mesk0.json", 171),
    ("mesk0", 171),
    ("mesk0.json", 172),
    ("mesk0", 172),
    ("mesk0.json", 173),
    ("mesk0", 173),
    ("mesk0.json", 174),
    ("mesk0", 174),
    ("mesk0.json", 175),
    ("mesk0", 175),
    ("mesk0.json", 177),
    ("mesk0", 177),
    ("mesk0.json", 178),
    ("mesk0", 178),
}

KNOWN_MALE_SPEAKERS: frozenset[str] = frozenset({
    "Truce Inn Patron",
    "Посетитель таверны Труса",
    "Crono",
    "Кроно",
    "Glenn",
    "Гленн",
    "Frog",
    "Фрог",
    "Robo",
    "Робо",
    "Prometheus",
    "Прометей",
    "Magus",
    "Магус",
    "Janus",
    "Янус",
    "Dalton",
    "Дальтон",
    "Gaspar",
    "Гаспар",
    "Belthasar",
    "Бальтазар",
    "Melchior",
    "Мельхиор",
    "Taban",
    "Табан",
    "Kino",
    "Кино",
    "Cyrus",
    "Сайрус",
    "Ozzie",
    "Оззи",
    "Slash",
    "Слэш",
    "Flea",
    "Фли",
    "Lavos",
    "Лавос",
})

KNOWN_FEMALE_SPEAKERS: frozenset[str] = frozenset({
    "Marle",
    "Марл",
    "Lucca",
    "Лукка",
    "Ayla",
    "Эйла",
    "Schala",
    "Шала",
    "Leene",
    "Лина",
    "Queen Zeal",
    "Королева Зил",
    "Azala",
    "Азала",
    "Lara",
    "Лара",
    "Elaine",
    "Элейн",
    "Mother",
    "Мама",
    "Мать",
    "Atropos",
    "Атропос",
    "Fiona",
    "Фиона",
})


# 5b. Big-font files containing elemental icons (Œ=Fire, œ=Water, ☾=Shadow 0x58, ☀=Light 0x5D)
ELEMENT_ICON_FILES: frozenset[str] = frozenset({
    "tec_mes.json",
    "item_sub.json",
    "ex_montec.json",
    "mon_tec.json",
    "wireless1.json",
})


# 6. Hanging punctuation starting a line
HANGING_PUNCT_START: re.Pattern[str] = re.compile(
    r"(?:\r?\n|\{LINE\})[ \t]*([?!»\),;:]{1,3}|\.{2,3})(?=[ \t\wа-яА-ЯёЁ]|$)"
)


def _is_legitimate_ellipsis(text: str, match: re.Match[str]) -> bool:
    """Checks whether a line-starting punctuation mark is a legitimate hesitation ellipsis."""
    punct = match.group(1)
    if punct not in ("...", "…"):
        return False
    preceding = text[: match.start()].rstrip(" \t")
    if preceding.endswith(("-", "—", "–")):
        return False
    after = text[match.end() :].lstrip(" \t")
    if not after or after.startswith(("\r", "\n", "{WAIT_KEY}", "{PAGE}", "{LINE}")):
        return True
    if not preceding or preceding.endswith((".", "!", "?", "…", ":", "»", '"', "'", ">", "}")):
        return True
    if after and (after[0].isupper() or after[0] in ("«", "—")):
        return True
    return False


def load_small_glyph_metrics(
    font_json_path: str | Path = "extracted fonts/msg/small/msgcmn.json",
    cyrillic_json_path: str | Path | None = "assets/fonts/cyrillic_small.json",
) -> dict[str, int] | None:
    """Lazily loads small-font glyph widths if available on disk."""
    if not os.path.isfile(font_json_path):
        return None
    try:
        cyr_opt = (
            cyrillic_json_path
            if cyrillic_json_path and os.path.isfile(cyrillic_json_path)
            else None
        )
        return load_glyph_metrics(font_json_path, cyr_opt)
    except Exception:
        return None


def audit_script_entry(
    entry: dict[str, Any],
    file_path: str | Path = "",
    glyph_widths: dict[str, int] | None = None,
    preset: str | None = None,
    field: str = "translation",
    small_widths: dict[str, int] | None = None,
) -> list[str]:
    """Audits a single translation entry for static QA violations.

    Args:
        entry: Dictionary containing text entry fields (e.g. 'id', 'translation').
        file_path: Optional path or filename for context and preset resolution.
        glyph_widths: Optional character width table for pixel wrap simulation.
        preset: Optional explicit window preset override (default "auto").
        field: Name of string field to validate (default "translation").
        small_widths: Optional character width table for small-font presets.

    Returns:
        List of human-readable violation descriptions.
    """
    text = entry.get(field)
    if not text or not isinstance(text, str):
        return []

    if file_path and Path(file_path).name.startswith("debug_"):
        return []

    # Resolve preset constraints early so system_charmap entries are skipped
    entry_id = entry.get("id")
    effective_preset: TextWindowPreset
    if file_path:
        effective_preset = get_constraints_for_entry(
            str(file_path),
            entry_id=entry_id if isinstance(entry_id, int) else 0,
            explicit_preset=preset,
            entry_dict=entry,
        )
    else:
        preset_key = preset if preset and preset != "auto" else "dialogue"
        effective_preset = WINDOW_PRESETS.get(preset_key, WINDOW_PRESETS["dialogue"])

    if effective_preset.name == "system_charmap":
        return []

    violations: list[str] = []

    # Check 1: Banned translation patterns and MT artifacts
    for pattern, desc in BANNED_PATTERNS:
        if pattern.search(text):
            violations.append(desc)

    # Check 1b: Straight ASCII double quotes in Russian text
    if '"' in text and CYRILLIC_CHAR_RE.search(text):
        violations.append(
            "Straight ASCII double quote '\"' found in Russian text (use typographic «...» guillemets)"
        )

    # Check 2: Choice tag formatting violations
    # 2a. Choice opening tags missing leading newline
    for m in CHOICE_OPEN_TAGS.finditer(text):
        tag = m.group(0)
        preceding = text[: m.start()]
        prec_stripped = PREC_STRIP_REGEX.sub("", preceding)
        if prec_stripped and not prec_stripped.endswith(
            ("\n", "\r", "{WAIT_KEY}", "{PAGE}", "{GLYPH:407}", "{GLYPH:408}")
        ):
            violations.append(
                f"Choice tag {tag} is missing leading newline (must start on a new line with \\n)"
            )

    # 2b. Internal newlines within choice option blocks
    for open_id, pair_pat in CHOICE_PAIR_PATTERNS:
        for pm in pair_pat.finditer(text):
            inner = pm.group(1)
            if "\n" in inner or "\r" in inner or "{LINE}" in inner:
                if "{GLYPH:402}" in inner and "{GLYPH:403}" in inner:
                    orig_en = entry.get("original_en")
                    if isinstance(orig_en, str) and ("{GLYPH:402}\n" in orig_en or "{GLYPH:402}\r\n" in orig_en):
                        continue
                violations.append(
                    f"Choice option {{GLYPH:{open_id}}} contains internal newline: '{inner.strip()}'"
                )

    # 2c. Auto-scroll / auto-advance delimiters {GLYPH:407}/{GLYPH:408} missing trailing newline
    for m in GLYPH_PAGE_DELIM_MISSING_NL.finditer(text):
        violations.append(
            f"Missing newline after {m.group(1)} (must be followed by \\n before next text or engine drops the first character)"
        )

    # 2d. Page-break delimiter {WAIT_KEY} missing trailing newline (causes DS word-wrap lookahead across sub-pages)
    for m in WAIT_KEY_MISSING_NL.finditer(text):
        violations.append(
            f"Missing newline after {m.group(1)} (must be followed by \\n before next text or engine merges words across sub-page boundary and wraps prematurely)"
        )

    max_lines = effective_preset.max_lines

    # Check 3: Sub-page line overflows between {WAIT_KEY} / {PAGE}
    active_widths = (
        small_widths
        if (effective_preset.font_type == "small" and small_widths is not None)
        else glyph_widths
    )
    subpages = SUBPAGE_SPLIT.split(text)
    for idx, sp in enumerate(subpages):
        sp_clean = sp.strip("\r\n")
        if not sp_clean.strip():
            continue
        raw_lines = sp_clean.split("\n")
        if active_widths:
            wrapped_count = 0
            for rl in raw_lines:
                if rl.strip():
                    line_w = calculate_line_width_px(rl, active_widths)
                    if line_w > effective_preset.max_width_px:
                        violations.append(
                            f"Line width overflow: Sub-page {idx + 1} line exceeds "
                            f"{effective_preset.max_width_px}px ({line_w}px): '{rl}'"
                        )
                    wl = wrap_line_to_width(
                        rl,
                        active_widths,
                        max_width_px=effective_preset.max_width_px,
                    )
                    wrapped_count += max(1, len(wl))
                else:
                    wrapped_count += 1
            line_count = max(len(raw_lines), wrapped_count)
        else:
            line_count = len(raw_lines)

        subpage_max_lines = (
            4
            if CHOICE_OPEN_TAGS.search(sp)
            and effective_preset.name.startswith(("dialogue", "status_tutorial"))
            else max_lines
        )
        if line_count > subpage_max_lines:
            violations.append(
                f"Sub-page line overflow: Sub-page {idx + 1} has {line_count} lines (max allowed: {subpage_max_lines})"
            )

    # Check 4: NPC Gender Mismatches
    is_male = False
    is_female = False
    gender_attr = entry.get("gender") or entry.get("speaker_gender")
    if gender_attr:
        gender_norm = str(gender_attr).strip().lower()
        is_male = gender_norm in ("m", "male", "муж", "м")
        is_female = gender_norm in ("f", "female", "жен", "ж")
    else:
        if entry_id is not None and file_path:
            f_name = Path(file_path).name.lower()
            f_stem = Path(file_path).stem.lower()
            if (f_name, entry_id) in KNOWN_MALE_BLOCKS or (f_stem, entry_id) in KNOWN_MALE_BLOCKS:
                is_male = True
            if (f_name, entry_id) in KNOWN_FEMALE_BLOCKS or (f_stem, entry_id) in KNOWN_FEMALE_BLOCKS:
                is_female = True
        speaker = entry.get("speaker")
        if isinstance(speaker, str):
            speaker_clean = speaker.strip()
            if speaker_clean in KNOWN_MALE_SPEAKERS:
                is_male = True
            if speaker_clean in KNOWN_FEMALE_SPEAKERS:
                is_female = True

    if is_male:
        for fm in FEMININE_PAST_VERBS.finditer(text):
            verb = fm.group(0)
            violations.append(
                f"Gender mismatch: Designated male speech block contains feminine verb '{verb}'"
            )

    if is_female:
        for mm in MASCULINE_1P_VERBS.finditer(text):
            phrase = mm.group(0)
            violations.append(
                f"Gender mismatch: Designated female speech block contains masculine 1st-person verb '{phrase}'"
            )
    else:
        for sp in subpages:
            if FEMALE_SPEAKER_PREFIX.match(sp):
                for mm in MASCULINE_1P_VERBS.finditer(sp):
                    phrase = mm.group(0)
                    violations.append(
                        f"Gender mismatch: Female speaker sub-page contains masculine 1st-person verb '{phrase}'"
                    )

    for am in AZALA_MASC_AGREEMENT.finditer(text):
        match_text = am.group(0)
        violations.append(
            f"Gender mismatch: Masculine grammatical agreement used for female character Azala ('{match_text}')"
        )

    # Check 5: Hanging punctuation starting a line
    for hm in HANGING_PUNCT_START.finditer(text):
        punct = hm.group(1)
        if not _is_legitimate_ellipsis(text, hm):
            violations.append(f"Line starts with hanging punctuation: '{punct}'")

    # Check 6: Choice prompt line count parity against original English
    orig_en = entry.get("original_en")
    if orig_en and isinstance(orig_en, str) and orig_en.strip() and field != "original_en":
        has_choice_ru = bool(CHOICE_OPEN_TAGS.search(text))
        has_choice_en = bool(CHOICE_OPEN_TAGS.search(orig_en))
        if has_choice_ru or has_choice_en:
            subpages_ru = [sp for sp in SUBPAGE_SPLIT.split(text) if CHOICE_OPEN_TAGS.search(sp)]
            subpages_en = [sp for sp in SUBPAGE_SPLIT.split(orig_en) if CHOICE_OPEN_TAGS.search(sp)]

            sp_ru = subpages_ru[0] if subpages_ru else ""
            sp_en = subpages_en[0] if subpages_en else ""

            m_ru = CHOICE_OPEN_TAGS.search(sp_ru)
            m_en = CHOICE_OPEN_TAGS.search(sp_en)

            prompt_ru = sp_ru[: m_ru.start()] if m_ru else sp_ru
            prompt_en = sp_en[: m_en.start()] if m_en else sp_en

            prompt_ru_clean = re.sub(r"(?:\{TAG:38\}|®|[ \t\r\n])+$", "", prompt_ru)
            prompt_en_clean = re.sub(r"(?:\{TAG:38\}|®|[ \t\r\n])+$", "", prompt_en)

            lines_ru = [l for l in prompt_ru_clean.split("\n") if l.strip()]
            lines_en = [l for l in prompt_en_clean.split("\n") if l.strip()]

            n_ru = len(lines_ru)
            n_en = len(lines_en)

            if n_ru != n_en:
                violations.append(
                    f"Choice prompt line count mismatch: EN={n_en} lines vs RU={n_ru} lines (causes hardware choice cursor misalignment)"
                )

        # Check 7: Canonical pendant term parity and tec_mes elemental icon parity
        if re.search(r"\bpendant\b", orig_en, re.IGNORECASE) and "кулон" not in text.lower():
            violations.append(
                "Pendant translated without canonical masculine term 'кулон'"
            )

        if file_path and Path(file_path).name.lower() in ELEMENT_ICON_FILES:
            fname = Path(file_path).name
            for icon in ("Œ", "œ"):
                if orig_en.count(icon) != text.count(icon):
                    violations.append(
                        f"Element icon '{icon}' count mismatch in {fname}: "
                        f"EN={orig_en.count(icon)} vs RU={text.count(icon)}"
                    )
            expected_shadow = orig_en.count("«") + orig_en.count("☾")
            actual_shadow = text.count("☾")
            if expected_shadow != actual_shadow:
                violations.append(
                    f"Element icon '☾' (Shadow 0x58) count mismatch in {fname}: "
                    f"EN={expected_shadow} vs RU={actual_shadow}"
                )
            expected_light = orig_en.count("»") + orig_en.count("☀")
            actual_light = text.count("☀")
            if expected_light != actual_light:
                violations.append(
                    f"Element icon '☀' (Light 0x5D) count mismatch in {fname}: "
                    f"EN={expected_light} vs RU={actual_light}"
                )

        # Check 8: Non-choice indented {TAG:38} line parity (e.g. letter signatures)
        en_indented = sum(
            1
            for line in orig_en.split("\n")
            if line.startswith("{TAG:38}") and not CHOICE_OPEN_TAGS.search(line)
        )
        if en_indented > 0:
            ru_indented = sum(
                1
                for line in text.split("\n")
                if line.startswith("{TAG:38}") and not CHOICE_OPEN_TAGS.search(line)
            )
            if ru_indented < en_indented:
                violations.append(
                    f"Collapsed indented line: EN has {en_indented} non-choice '{{TAG:38}}' "
                    f"line(s) vs RU={ru_indented} (signature or indented line must stay on its own line)"
                )

    return violations


def audit_script_file(
    file_path: str | Path,
    glyph_widths: dict[str, int] | None = None,
    preset: str | None = None,
    field: str = "translation",
    small_widths: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Audits all entries in a single translation JSON file.

    Args:
        file_path: Path to the JSON file to inspect.
        glyph_widths: Optional character width table.
        preset: Optional window preset override.
        field: JSON string field to validate (default "translation").
        small_widths: Optional character width table for small-font presets.

    Returns:
        Dictionary with keys 'file_path', 'total_entries', 'violations_count', and 'violations'.
    """
    path_obj = Path(file_path)
    with open(path_obj, encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        if "entries" in data and isinstance(data["entries"], list):
            entries = data["entries"]
        elif any(isinstance(v, dict) for v in data.values()):
            entries = [v for v in data.values() if isinstance(v, dict)]
        else:
            entries = [data]
    else:
        entries = []

    file_violations: list[str] = []
    total_entries = len(entries)
    pendant_context_ttl = 0

    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        entry_id = entry.get("id", i)
        entry_violations = audit_script_entry(
            entry=entry,
            file_path=path_obj,
            glyph_widths=glyph_widths,
            preset=preset,
            field=field,
            small_widths=small_widths,
        )
        for ev in entry_violations:
            file_violations.append(f"[{path_obj.name} #{entry_id}] {ev}")

        # Check adjacent-context anaphora gender mismatch after 'pendant' -> 'кулон'
        en_text = entry.get("original_en")
        ru_text = entry.get(field)
        if isinstance(en_text, str) and isinstance(ru_text, str):
            if re.search(r"\bpendant\b", en_text, re.IGNORECASE) and "кулон" in ru_text.lower():
                pendant_context_ttl = 6
            elif pendant_context_ttl > 0:
                pendant_context_ttl -= 1
                if (
                    field != "original_en"
                    and re.search(r"\bit\b", en_text, re.IGNORECASE)
                    and not (
                        re.search(r"\b(?:heirloom|machine|box|shell)\b", en_text, re.IGNORECASE)
                        or "реликв" in ru_text.lower()
                    )
                    and re.search(r"\bОна\s+[а-яё]+(?:ла|лась)\b|\b(?:хранила|лежала)\b", ru_text)
                ):
                    file_violations.append(
                        f"[{path_obj.name} #{entry_id}] Anaphora gender mismatch: "
                        "feminine pronoun/verb used for masculine 'кулон'"
                    )
        elif pendant_context_ttl > 0:
            pendant_context_ttl -= 1

    return {
        "file_path": str(path_obj),
        "total_entries": total_entries,
        "violations_count": len(file_violations),
        "violations": file_violations,
    }


def _strip_tech_markers(text: str) -> str:
    """Strips control tags and decorative tech prefixes for name comparison."""
    return re.sub(r"\{[^}]+\}|™|é|\*", "", text).strip()


def _load_json_entries(path_obj: Path) -> list[dict[str, Any]]:
    """Loads a JSON translation file as a list of entry dictionaries."""
    with open(path_obj, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return [e for e in data if isinstance(e, dict)]
    if isinstance(data, dict) and isinstance(data.get("entries"), list):
        return [e for e in data["entries"] if isinstance(e, dict)]
    return []


def audit_tech_consistency(
    dir_path: str | Path,
    field: str = "translation",
) -> list[str]:
    """Verifies tech name consistency across tech.json, sfc_tec, items, bestiary, and quiz.

    Args:
        dir_path: Root translation directory (expected to contain msg/big/tech.json).
        field: JSON field containing translated text (default "translation").

    Returns:
        List of cross-file tech consistency violation strings.
    """
    root_path = Path(dir_path)
    tech_path = root_path / "msg" / "big" / "tech.json"
    if not tech_path.is_file():
        return []

    violations: list[str] = []
    tech_entries = _load_json_entries(tech_path)
    tech_by_id: dict[int, tuple[str, str]] = {}
    tech_by_en: dict[str, tuple[int, str]] = {}
    ru_to_en: dict[str, set[str]] = {}
    ru_display: dict[str, str] = {}

    for idx, entry in enumerate(tech_entries):
        tid = entry.get("id", idx)
        if not isinstance(tid, int):
            continue
        raw_en = entry.get("original_en") or ""
        raw_ru = entry.get(field) or ""
        if not isinstance(raw_en, str) or not isinstance(raw_ru, str):
            continue
        clean_en = _strip_tech_markers(raw_en)
        clean_ru = _strip_tech_markers(raw_ru)
        if not clean_en or not clean_ru:
            continue
        tech_by_id[tid] = (clean_en, clean_ru)
        tech_by_en[clean_en.lower()] = (tid, clean_ru)
        ru_key = clean_ru.lower()
        ru_to_en.setdefault(ru_key, set()).add(clean_en.lower())
        ru_display.setdefault(ru_key, clean_ru)

    # 1. Duplicate Russian tech names assigned to distinct English tech names
    for ru_key, en_names in sorted(ru_to_en.items()):
        if len(en_names) > 1:
            violations.append(
                f"[tech.json] Duplicate Russian tech name '{ru_display[ru_key]}' "
                f"used for distinct English techs: {sorted(en_names)}"
            )

    def _allowed_ru_variants(canon_ru: str) -> set[str]:
        variants = {canon_ru.lower()}
        if canon_ru == "Тёмн. Материя":
            variants.add("тёмная материя")
        return variants

    # 2. Parity between msg/big/tech.json and msg/small/sfc_tec.json
    sfc_path = root_path / "msg" / "small" / "sfc_tec.json"
    if sfc_path.is_file():
        for idx, entry in enumerate(_load_json_entries(sfc_path)):
            tid = entry.get("id", idx)
            if tid not in tech_by_id:
                continue
            sfc_en = _strip_tech_markers(str(entry.get("original_en") or ""))
            sfc_ru = _strip_tech_markers(str(entry.get(field) or ""))
            tech_en, tech_ru = tech_by_id[tid]
            if sfc_en == tech_en and sfc_ru != tech_ru:
                violations.append(
                    f"[sfc_tec.json #{tid}] Tech name mismatch with tech.json for '{tech_en}': "
                    f"'{sfc_ru}' vs '{tech_ru}'"
                )

    # 3. Gemstone triple-tech item descriptions (item_mes.json & item_sub.json)
    gemstone_pairs = ((226, 112), (227, 113), (228, 114), (229, 115), (230, 116))
    for item_rel in ("item_mes.json", "item_sub.json"):
        item_path = root_path / "msg" / "big" / item_rel
        if not item_path.is_file():
            continue
        by_id = {e.get("id", idx): e for idx, e in enumerate(_load_json_entries(item_path))}
        for item_id, tech_id in gemstone_pairs:
            if item_id not in by_id or tech_id not in tech_by_id:
                continue
            canon_ru = tech_by_id[tech_id][1]
            norm_text = " ".join(str(by_id[item_id].get(field) or "").split())
            if canon_ru.lower() not in norm_text.lower():
                violations.append(
                    f"[{item_rel} #{item_id}] Missing canonical triple tech name '{canon_ru}' "
                    f"(from tech.json #{tech_id})"
                )

    # 4. Bestiary monster tech lists (ex_montec.json)
    ex_montec_path = root_path / "msg" / "big" / "ex_montec.json"
    if ex_montec_path.is_file():
        for idx, entry in enumerate(_load_json_entries(ex_montec_path)):
            eid = entry.get("id", idx)
            en_text = str(entry.get("original_en") or "")
            ru_text = str(entry.get(field) or "")
            en_lines = [line.strip() for line in en_text.split("\n")]
            ru_lines = [line.strip() for line in ru_text.split("\n")]
            if len(en_lines) != len(ru_lines):
                continue
            for el, rl in zip(en_lines, ru_lines):
                m_en = re.match(r"^-\s*([^/Œœ«»☾☀©]+)", el)
                m_ru = re.match(r"^-\s*([^/Œœ«»☾☀©]+)", rl)
                if not (m_en and m_ru):
                    continue
                ne = m_en.group(1).strip()
                nr = m_ru.group(1).strip()
                if ne.lower() in tech_by_en:
                    tid, tru = tech_by_en[ne.lower()]
                    if nr.lower() not in _allowed_ru_variants(tru):
                        violations.append(
                            f"[ex_montec.json #{eid}] Tech '{ne}' translated as '{nr}', "
                            f"expected '{tru}' (from tech.json #{tid})"
                        )

    # 5. Battle monster tech banners (mon_tec.json)
    mon_tec_path = root_path / "msg" / "big" / "mon_tec.json"
    if mon_tec_path.is_file():
        for idx, entry in enumerate(_load_json_entries(mon_tec_path)):
            eid = entry.get("id", idx)
            en_text = str(entry.get("original_en") or "")
            ru_text = str(entry.get(field) or "")
            ne = re.split(r"[:/Œœ«»☾☀©]", en_text)[0].strip()
            nr = re.split(r"[:/Œœ«»☾☀©]", ru_text)[0].strip()
            if ne and ne.lower() in tech_by_en:
                tid, tru = tech_by_en[ne.lower()]
                if nr.lower() not in _allowed_ru_variants(tru):
                    violations.append(
                        f"[mon_tec.json #{eid}] Tech '{ne}' translated as '{nr}', "
                        f"expected '{tru}' (from tech.json #{tid})"
                    )

    # 6. Choras quiz tech options (ques0.json #53)
    ques_path = root_path / "msg" / "big" / "ques0.json"
    if ques_path.is_file():
        ques_by_id = {e.get("id", idx): e for idx, e in enumerate(_load_json_entries(ques_path))}
        if 53 in ques_by_id:
            q53_ru = str(ques_by_id[53].get(field) or "").lower()
            for en_name in ("electrocute", "flare", "dark matter", "dino tail"):
                if en_name not in tech_by_en:
                    continue
                tid, tru = tech_by_en[en_name]
                if not any(variant in q53_ru for variant in _allowed_ru_variants(tru)):
                    violations.append(
                        f"[ques0.json #53] Quiz option missing canonical tech name '{tru}' "
                        f"for '{en_name}' (from tech.json #{tid})"
                    )

    # 7. Tech description parity & singular/plural ally target parity (tec_mes.json)
    tec_mes_path = root_path / "msg" / "big" / "tec_mes.json"
    if tec_mes_path.is_file():
        desc_groups: dict[tuple[str, str], list[tuple[int, str]]] = {}
        for idx, entry in enumerate(_load_json_entries(tec_mes_path)):
            tid = entry.get("id", idx)
            if not isinstance(tid, int):
                continue
            en_desc = str(entry.get("original_en") or "").strip()
            ru_desc = str(entry.get(field) or "").strip()
            if not en_desc or not ru_desc:
                continue

            if re.search(r"\b(?:an|one|single|a\s+fallen)\s+ally\b", en_desc, re.IGNORECASE) and re.search(
                r"\b(?:союзникам|союзников|всех\s+союзн|всем\s+союзн|отряду|отряда)\b",
                ru_desc,
                re.IGNORECASE,
            ):
                violations.append(
                    f"[tec_mes.json #{tid}] Singular/plural target mismatch: "
                    f"EN='{en_desc}' vs RU='{ru_desc}'"
                )
            if (
                re.search(r"\ball\s+allies\b", en_desc, re.IGNORECASE)
                and re.search(r"\b(?:союзнику|союзника)\b", ru_desc, re.IGNORECASE)
                and not re.search(r"\b(?:союзникам|союзников|всем|всех|отряд\w*)\b", ru_desc, re.IGNORECASE)
            ):
                violations.append(
                    f"[tec_mes.json #{tid}] Singular/plural target mismatch: "
                    f"EN='{en_desc}' vs RU='{ru_desc}'"
                )

            if tid in tech_by_id:
                clean_en_tech = tech_by_id[tid][0]
                key = (clean_en_tech.lower(), en_desc.lower())
                desc_groups.setdefault(key, []).append((tid, ru_desc))

        for (tech_en_low, en_desc_low), items in sorted(desc_groups.items()):
            distinct_ru = {ru for _, ru in items}
            if len(distinct_ru) > 1:
                details = ", ".join(f"#{tid} '{ru}'" for tid, ru in items)
                violations.append(
                    f"[tec_mes.json] Inconsistent Russian descriptions for identical EN tech "
                    f"'{tech_en_low}' ('{en_desc_low}'): {details}"
                )

    return violations


_CANONICAL_DATE_LABELS: tuple[tuple[str, str], ...] = (
    ("65,000,000 B.C.", "-65 000 000 г."),
    ("12,000 B.C.", "-12 000 г."),
    ("600 A.D.", "600 г."),
    ("1000 A.D.", "1000 г."),
    ("1999 A.D.", "1999 г."),
    ("2300 A.D.", "2300 г."),
)


def audit_date_consistency(
    dir_path: str | Path,
    field: str = "translation",
) -> list[str]:
    """Verifies unified signed-year date labels across menu.json, small.json, and w_map.json.

    Args:
        dir_path: Root translation directory.
        field: JSON field containing translated text (default "translation").

    Returns:
        List of cross-file date consistency violation strings.
    """
    root_path = Path(dir_path)
    expected_by_en = dict(_CANONICAL_DATE_LABELS)
    targets: tuple[tuple[Path, tuple[int, ...]], ...] = (
        (root_path / "msg" / "big" / "menu.json", (182, 183, 184, 185, 186, 187)),
        (root_path / "msg" / "small" / "small.json", (27, 28, 29, 30, 31, 32)),
        (root_path / "msg" / "big" / "w_map.json", (106, 107, 108, 109, 110)),
    )
    violations: list[str] = []
    for path_obj, entry_ids in targets:
        if not path_obj.is_file():
            continue
        by_id = {e.get("id", idx): e for idx, e in enumerate(_load_json_entries(path_obj))}
        for eid in entry_ids:
            entry = by_id.get(eid)
            if not entry:
                continue
            orig_en = str(entry.get("original_en") or "").strip()
            expected = expected_by_en.get(orig_en)
            if not expected:
                continue
            actual = str(entry.get(field) or "").strip()
            if actual != expected:
                violations.append(
                    f"[{path_obj.name} #{eid}] Date label mismatch for '{orig_en}': "
                    f"'{actual}' vs expected '{expected}'"
                )
    return violations


def audit_location_consistency(
    dir_path: str | Path,
    field: str = "translation",
) -> list[str]:
    """Verifies distinct location names in w_map/map and canonical Sun Shrine vs Sun Temple usage.

    Args:
        dir_path: Root translation directory.
        field: JSON field containing translated text (default "translation").

    Returns:
        List of location consistency violation strings.
    """
    root_path = Path(dir_path)
    violations: list[str] = []

    map_files = (
        root_path / "msg" / "big" / "w_map.json",
        root_path / "msg" / "big" / "map.json",
    )
    for path_obj in map_files:
        if not path_obj.is_file():
            continue
        ru_to_en: dict[str, set[str]] = {}
        ru_to_entries: dict[str, list[tuple[int, str, str]]] = {}
        for idx, entry in enumerate(_load_json_entries(path_obj)):
            eid = entry.get("id", idx)
            orig_en = str(entry.get("original_en") or "").strip()
            actual = str(entry.get(field) or "").strip()
            if not orig_en or not actual:
                continue
            key = actual.lower()
            ru_to_en.setdefault(key, set()).add(orig_en.lower())
            ru_to_entries.setdefault(key, []).append((eid, orig_en, actual))
        for key, en_set in ru_to_en.items():
            if len(en_set) > 1:
                items = ru_to_entries[key]
                ru_label = items[0][2]
                details = ", ".join(f"#{eid} '{en}'" for eid, en, _ in items)
                violations.append(
                    f"[{path_obj.name}] Location name collision for '{ru_label}': {details}"
                )

    canonical_check_files = (
        root_path / "msg" / "big" / "w_map.json",
        root_path / "msg" / "big" / "map.json",
        root_path / "msg" / "big" / "ex_itemget.json",
    )
    for path_obj in canonical_check_files:
        if not path_obj.is_file():
            continue
        for idx, entry in enumerate(_load_json_entries(path_obj)):
            eid = entry.get("id", idx)
            orig_en = str(entry.get("original_en") or "")
            actual = str(entry.get(field) or "")
            en_low = orig_en.lower()
            ru_low = actual.lower()
            if "sun shrine" in en_low and ("святилище солнца" not in ru_low or "храм солнца" in ru_low):
                violations.append(
                    f"[{path_obj.name} #{eid}] Sun Shrine must use 'Святилище Солнца' (got '{actual.strip()}')"
                )
            if "sun temple" in en_low and ("храм солнца" not in ru_low or "святилище солнца" in ru_low):
                violations.append(
                    f"[{path_obj.name} #{eid}] Sun Temple must use 'Храм Солнца' (got '{actual.strip()}')"
                )

    lost_sanctum_locations: tuple[tuple[str, re.Pattern[str], str], ...] = (
        ("millennia wood", re.compile(r"веков\w+\s+лес\w*", re.IGNORECASE), "Вековой лес"),
        ("great southern swamp", re.compile(r"велик\w+\s+болот\w*", re.IGNORECASE), "Великое болото"),
        ("mount emerald", re.compile(r"изумрудн\w+\s+гор\w*", re.IGNORECASE), "Изумрудная гора"),
        ("southern glade", re.compile(r"южн\w+\s+полян\w*", re.IGNORECASE), "Южная поляна"),
    )
    for fname in ("exms1.json", "exms2.json"):
        path_obj = root_path / "msg" / "big" / fname
        if not path_obj.is_file():
            continue
        for idx, entry in enumerate(_load_json_entries(path_obj)):
            eid = entry.get("id", idx)
            orig_en = re.sub(r"\s+", " ", str(entry.get("original_en") or "")).lower()
            actual = re.sub(r"\s+", " ", str(entry.get(field) or "")).strip()
            if not orig_en or not actual:
                continue
            for en_loc, ru_pat, canonical in lost_sanctum_locations:
                if en_loc in orig_en and not ru_pat.search(actual):
                    violations.append(
                        f"[{path_obj.name} #{eid}] Lost Sanctum location mismatch: "
                        f"expected '{canonical}' in '{actual}'"
                    )

    return violations


ITEM_ABBREV_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "стихийн. эгида": ("стихийн. эгида", "стихийная эгида"),
    "радужн. осколок": ("радужн. осколок", "радужный осколок"),
    "золот. самоцвет": ("золот. самоцвет", "золотой самоцвет"),
    "серебр. самоцвет": ("серебр. самоцвет", "серебряный самоцвет"),
    "серебрян. серьга": ("серебрян. серьга", "серебряная серьга"),
    "серебрян. брошь": ("серебрян. брошь", "серебряная брошь"),
    "капсула скор.": ("капсула скор.", "капсула скорости"),
    "рубин. пистолет": ("рубин. пистолет", "рубиновый пистолет"),
}

BESTIARY_ITEM_MAX_WIDTH_PX = 80

_OBTAINED_ITEM_RE: re.Pattern[str] = re.compile(
    r"\bObtained\s+(?:an?\s+|the\s+)?([^!.?\n{]+)[!.]",
    re.IGNORECASE,
)


def _strip_item_prefix(text: str, is_small: bool = False) -> str:
    cleaned = re.sub(r"\{TAG:3E\}", "", text)
    if is_small and cleaned.startswith("é"):
        cleaned = cleaned[1:]
    return cleaned.strip()


def audit_item_consistency(
    dir_path: str | Path,
    field: str = "translation",
    glyph_widths: dict[str, int] | None = None,
) -> list[str]:
    """Verifies item name parity across item tables, Obtained <Item>! dialogues, and Bestiary drop width.

    Args:
        dir_path: Root translation directory.
        field: JSON field containing translated text (default "translation").
        glyph_widths: Optional big-font glyph width table for Bestiary drop width check.

    Returns:
        List of item consistency violation strings.
    """
    root_path = Path(dir_path)
    violations: list[str] = []

    if glyph_widths is None:
        base_font = Path("extracted fonts/msg/big/msgcmn.json")
        cyr_font = Path("assets/fonts/cyrillic_big.json")
        if base_font.is_file():
            with contextlib.suppress(Exception):
                glyph_widths = load_glyph_metrics(
                    str(base_font),
                    str(cyr_font) if cyr_font.is_file() else None,
                )

    item_path = root_path / "msg" / "big" / "item.json"
    ex_item_path = root_path / "msg" / "big" / "ex_item.json"
    ex_itemget_path = root_path / "msg" / "big" / "ex_itemget.json"
    sfc_item_path = root_path / "msg" / "small" / "sfc_item.json"

    itemget_by_id: dict[int, str] = {}
    if ex_itemget_path.is_file():
        for idx, entry in enumerate(_load_json_entries(ex_itemget_path)):
            eid = entry.get("id", idx)
            itemget_by_id[int(eid)] = str(entry.get("original_en") or "")

    canonical_items: dict[str, tuple[str, str]] = {}
    if item_path.is_file():
        for idx, entry in enumerate(_load_json_entries(item_path)):
            eid = int(entry.get("id", idx))
            orig_en = _strip_item_prefix(str(entry.get("original_en") or ""))
            actual = _strip_item_prefix(str(entry.get(field) or ""))
            if not orig_en or orig_en == "Dummy" or not actual:
                continue
            canonical_items.setdefault(orig_en.lower(), (orig_en, actual))

            if glyph_widths is not None and itemget_by_id:
                ig_id = eid if eid < 250 else (eid - 10 if eid >= 270 else -1)
                ig_en = itemget_by_id.get(ig_id, "")
                if "Won:" in ig_en or "Charm:" in ig_en:
                    w_px = calculate_line_width_px(actual, glyph_widths)
                    if w_px > BESTIARY_ITEM_MAX_WIDTH_PX:
                        violations.append(
                            f"[item.json #{eid}] Bestiary drop/charm item '{orig_en}' -> '{actual}' "
                            f"is {w_px}px (exceeds {BESTIARY_ITEM_MAX_WIDTH_PX}px Bestiary single-line limit)"
                        )

    for secondary_path, is_small in ((ex_item_path, False), (sfc_item_path, True)):
        if not secondary_path.is_file():
            continue
        for idx, entry in enumerate(_load_json_entries(secondary_path)):
            eid = entry.get("id", idx)
            orig_en = _strip_item_prefix(str(entry.get("original_en") or ""), is_small=is_small)
            actual = _strip_item_prefix(str(entry.get(field) or ""), is_small=is_small)
            if not orig_en or orig_en == "Dummy" or not actual:
                continue
            key = orig_en.lower()
            if key in canonical_items:
                _, canon_ru = canonical_items[key]
                if actual != canon_ru:
                    violations.append(
                        f"[{secondary_path.name} #{eid}] Item name mismatch for '{orig_en}': "
                        f"'{actual}' vs item.json '{canon_ru}'"
                    )
            else:
                canonical_items.setdefault(key, (orig_en, actual))

    if not canonical_items:
        return violations

    skip_names = {"item.json", "ex_item.json", "sfc_item.json"}
    for jf in sorted(root_path.rglob("*.json")):
        if jf.name.startswith("debug_") or jf.name in skip_names:
            continue
        for idx, entry in enumerate(_load_json_entries(jf)):
            eid = entry.get("id", idx)
            orig_en = str(entry.get("original_en") or "")
            actual = str(entry.get(field) or "")
            if not orig_en or not actual:
                continue
            norm_actual = re.sub(r"\s+", " ", actual).strip().lower()
            for match in _OBTAINED_ITEM_RE.finditer(orig_en):
                item_key = match.group(1).strip().lower()
                if item_key not in canonical_items:
                    continue
                item_en, canon_ru = canonical_items[item_key]
                accepted = ITEM_ABBREV_EXPANSIONS.get(
                    canon_ru.lower(),
                    (canon_ru.lower(),),
                )
                if not any(variant in norm_actual for variant in accepted):
                    violations.append(
                        f"[{jf.name} #{eid}] Obtained item mismatch for '{item_en}': "
                        f"expected '{canon_ru}' in '{actual.strip()}'"
                    )

    return violations


def audit_monster_uniqueness(
    dir_path: str | Path,
    field: str = "translation",
) -> list[str]:
    """Audits enemy/bestiary name files for duplicate Russian names across distinct English enemies.

    Args:
        dir_path: Root translation directory.
        field: JSON field containing translated text (default "translation").

    Returns:
        List of enemy uniqueness violation strings.
    """
    root_path = Path(dir_path)
    violations: list[str] = []

    target_files = (
        root_path / "msg" / "big" / "ex_mon.json",
        root_path / "msg" / "big" / "monster.json",
        root_path / "msg" / "small" / "sfc_mon.json",
        root_path / "msg" / "big" / "wireless_mon.json",
        root_path / "msg" / "big" / "wireless_mon2.json",
    )

    for path in target_files:
        if not path.is_file():
            continue
        by_ru: dict[str, list[tuple[int | str, str, str, str]]] = {}
        for idx, entry in enumerate(_load_json_entries(path)):
            eid = entry.get("id", idx)
            raw_en = re.sub(r"\s+", " ", str(entry.get("original_en") or "")).strip()
            raw_ru = re.sub(r"\s+", " ", str(entry.get(field) or "")).strip()
            if not raw_en or raw_en == "Dummy" or not raw_ru:
                continue
            by_ru.setdefault(raw_ru.lower(), []).append((eid, raw_en.lower(), raw_en, raw_ru))

        for items in by_ru.values():
            distinct_en = {item[1] for item in items}
            if len(distinct_en) > 1:
                sample_ru = items[0][3]
                details = ", ".join(f"#{eid} '{orig_en}'" for eid, _, orig_en, _ in items)
                violations.append(
                    f"[{path.name}] Duplicate enemy translation '{sample_ru}' "
                    f"used for distinct English names: {details}"
                )

    return violations


def audit_script_directory(
    dir_path: str | Path,
    glyph_widths: dict[str, int] | None = None,
    preset: str | None = None,
    field: str = "translation",
    verbose: bool = False,
    small_widths: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Audits all translation JSON files located within a directory recursively.

    Args:
        dir_path: Path to the directory containing JSON translation files.
        glyph_widths: Optional character width table.
        preset: Optional window preset override.
        field: JSON string field to validate.
        verbose: If True, prints progress details during scanning.
        small_widths: Optional character width table for small-font presets.

    Returns:
        Summary dictionary with aggregated statistics and violation log.
    """
    root_path = Path(dir_path)
    json_files = sorted(root_path.rglob("*.json"))

    total_files = 0
    total_entries = 0
    all_violations: list[str] = []
    files_with_violations = 0

    for jf in json_files:
        if jf.name.startswith("debug_"):
            continue
        res = audit_script_file(
            file_path=jf,
            glyph_widths=glyph_widths,
            preset=preset,
            field=field,
            small_widths=small_widths,
        )
        total_files += 1
        total_entries += res["total_entries"]
        if res["violations_count"] > 0:
            files_with_violations += 1
            all_violations.extend(res["violations"])
            if verbose:
                print(f"  [FAIL] {jf.name}: {res['violations_count']} violations")
        elif verbose:
            print(f"  [OK]   {jf.name}")

    tech_violations = audit_tech_consistency(root_path, field=field)
    if tech_violations:
        all_violations.extend(tech_violations)

    date_violations = audit_date_consistency(root_path, field=field)
    if date_violations:
        all_violations.extend(date_violations)

    location_violations = audit_location_consistency(root_path, field=field)
    if location_violations:
        all_violations.extend(location_violations)

    item_violations = audit_item_consistency(root_path, field=field, glyph_widths=glyph_widths)
    if item_violations:
        all_violations.extend(item_violations)

    monster_violations = audit_monster_uniqueness(root_path, field=field)
    if monster_violations:
        all_violations.extend(monster_violations)

    return {
        "total_files": total_files,
        "scanned_entries": total_entries,
        "total_violations": len(all_violations),
        "files_with_violations": files_with_violations,
        "violations": all_violations,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for scripts/audit_script_translations.py.

    Args:
        argv: Command-line arguments. If None, sys.argv[1:] is used.

    Returns:
        Exit code: 0 if no violations found, 1 if violations exist or an error occurred.
    """
    if hasattr(sys.stdout, "reconfigure"):
        with contextlib.suppress(Exception):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        with contextlib.suppress(Exception):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        prog="audit_script_translations",
        description="Static Script QA Auditor for Chrono Trigger DS Translations",
    )
    parser.add_argument(
        "--json-dir",
        action="append",
        default=None,
        help="Directory containing JSON files to audit (can be specified multiple times)",
    )
    parser.add_argument(
        "--file",
        default=None,
        help="Path to a single JSON file to audit",
    )
    parser.add_argument(
        "--preset",
        default="auto",
        help="Window preset name or 'auto' (default: 'auto')",
    )
    parser.add_argument(
        "--field",
        default="translation",
        help="JSON field to validate (default: 'translation')",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        default=False,
        help="Print detailed progress and all violations",
    )
    parser.add_argument(
        "--font-json",
        default="extracted fonts/msg/big/msgcmn.json",
        help="Path to base font metrics JSON",
    )
    parser.add_argument(
        "--cyrillic-json",
        default="assets/fonts/cyrillic_big.json",
        help="Path to Cyrillic font metrics JSON",
    )

    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    # Load metrics if available
    widths = None
    font_path = getattr(args, "font_json", None) or "extracted fonts/msg/big/msgcmn.json"
    cyr_path = getattr(args, "cyrillic_json", None) or "assets/fonts/cyrillic_big.json"
    if os.path.isfile(font_path):
        try:
            widths = load_glyph_metrics(
                font_path,
                cyr_path if os.path.isfile(cyr_path) else None,
            )
        except Exception:
            widths = None
    small_widths = load_small_glyph_metrics()

    if args.file:
        if not os.path.isfile(args.file):
            print(f"Error: JSON file not found: {args.file}")
            return 1
        res = audit_script_file(
            file_path=args.file,
            glyph_widths=widths,
            preset=args.preset,
            field=args.field,
            small_widths=small_widths,
        )
        print(f"=== Script QA Audit Report: {args.file} ===")
        print(f"Total entries: {res['total_entries']}")
        print(f"Violations found: {res['violations_count']}")
        if res["violations"]:
            print("\nViolations:")
            for v in res["violations"]:
                print(f"  - {v}")
            return 1
        return 0

    json_dirs = args.json_dir or ["translated text"]
    total_files = 0
    total_entries = 0
    total_violations = 0
    all_violations: list[str] = []

    for d in json_dirs:
        if not os.path.isdir(d):
            print(f"Warning: Directory not found, skipping: {d}")
            continue
        res = audit_script_directory(
            dir_path=d,
            glyph_widths=widths,
            preset=args.preset,
            field=args.field,
            verbose=args.verbose,
            small_widths=small_widths,
        )
        total_files += res["total_files"]
        total_entries += res["scanned_entries"]
        total_violations += res["total_violations"]
        all_violations.extend(res["violations"])

    print("=== Script QA Audit Summary ===")
    print(f"Scanned {total_files} files, {total_entries} entries.")
    print(f"Total violations found: {total_violations}")
    if all_violations:
        print("\nViolations detected:")
        display_limit = len(all_violations) if args.verbose else min(50, len(all_violations))
        for v in all_violations[:display_limit]:
            print(f"  - {v}")
        if len(all_violations) > display_limit:
            print(
                f"  ... and {len(all_violations) - display_limit} more violations (use --verbose to see all)."
            )
        return 1

    print("SUCCESS: 0 QA violations detected across all checked files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
