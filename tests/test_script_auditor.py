"""Unit tests for the static script QA auditor tool."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import audit_script_translations
from scripts.audit_script_translations import (
    AZALA_MASC_AGREEMENT,
    KNOWN_FEMALE_SPEAKERS,
    KNOWN_MALE_SPEAKERS,
    MASCULINE_1P_VERBS,
    audit_date_consistency,
    audit_item_consistency,
    audit_location_consistency,
    audit_monster_uniqueness,
    audit_script_directory,
    audit_script_entry,
    audit_script_file,
    audit_tech_consistency,
)
from src.cli import main

pytestmark = pytest.mark.translation


def test_detects_banned_terms() -> None:
    """Flags strings containing banned MT terms: техников, уровень владения, Медленно Увеличивает."""
    # 1. 'техников' referring to techs
    entry_tech = {"id": 1, "translation": "Использование техников запрещено в этой зоне."}
    v_tech = audit_script_entry(entry_tech)
    assert any("техников" in v.lower() for v in v_tech), f"Expected 'техников' violation, got: {v_tech}"

    # 2. 'уровень владения' referring to weapon proficiencies
    entry_prof = {"id": 2, "translation": "Ваш уровень владения оружием слишком мал."}
    v_prof = audit_script_entry(entry_prof)
    assert any("уровень владения" in v.lower() for v in v_prof), (
        f"Expected 'уровень владения' violation, got: {v_prof}"
    )

    # 3. 'Медленно Увеличивает' merged status pattern
    entry_slow = {"id": 3, "translation": "Медленно Увеличивает время ожидания между ударами."}
    v_slow = audit_script_entry(entry_slow)
    assert any("медленно увеличивает" in v.lower() for v in v_slow), (
        f"Expected 'Медленно Увеличивает' violation, got: {v_slow}"
    )

    # Clean text should have no banned term violations
    entry_clean = {
        "id": 4,
        "translation": "Изучение техник доступно. Типы оружия уникальны. Замедление снижает скорость.",
    }
    assert len(audit_script_entry(entry_clean)) == 0


def test_detects_choice_tag_violations() -> None:
    """Flags choice tags missing leading newline or containing internal newline."""
    # 1. Missing leading newline before choice opening tags
    entry_missing_nl = {
        "id": 1,
        "translation": "Что скажешь? {TAG:38}{TAG:38}{GLYPH:394}Да.{GLYPH:395} {TAG:38}{TAG:38}{GLYPH:396}Нет.{GLYPH:397}",
    }
    v_missing = audit_script_entry(entry_missing_nl)
    assert any("leading" in v.lower() or "missing leading" in v.lower() for v in v_missing), (
        f"Expected missing leading newline violation, got: {v_missing}"
    )

    # 2. Internal newline within a choice option block
    entry_internal_nl = {
        "id": 2,
        "translation": "Что сыграть?\n{TAG:38}{TAG:38}{GLYPH:394}Сыграй\nгрустное!{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Весёлое!{GLYPH:397}",
    }
    v_internal = audit_script_entry(entry_internal_nl)
    assert any("internal" in v.lower() for v in v_internal), (
        f"Expected internal newline violation, got: {v_internal}"
    )

    # Clean choice format: each option starts on a newline, no internal newlines
    entry_clean = {
        "id": 3,
        "translation": "Что сыграть?\n{TAG:38}{TAG:38}{GLYPH:394}Сыграй грустное!{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Что-нибудь весёлое!{GLYPH:397}",
    }
    assert len(audit_script_entry(entry_clean)) == 0

    # 3. Multi-line choice option containing {GLYPH:402}\n...{GLYPH:403} matching original_en is allowed
    entry_multiline_button = {
        "id": 108,
        "original_en": "Choice?\n{TAG:38}{TAG:38}{GLYPH:394}Opt1.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Opt2,{GLYPH:402}\n{TAG:38}{TAG:7A}{GLYPH:403}subline.{GLYPH:397}",
        "translation": "Выбор?\n{TAG:38}{TAG:38}{GLYPH:394}Опц1.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Опц2,{GLYPH:402}\n{TAG:38}{TAG:7A}{GLYPH:403}подстрока.{GLYPH:397}",
    }
    assert len(audit_script_entry(entry_multiline_button)) == 0


def test_detects_subpage_line_overflow() -> None:
    """Flags sub-pages between {WAIT_KEY} having > 3 lines for dialogue presets."""
    # 4 lines on first subpage (> 3 lines)
    entry_overflow = {
        "id": 1,
        "translation": "Строка 1\nСтрока 2\nСтрока 3\nСтрока 4{WAIT_KEY}\nСтрока 5\nСтрока 6",
    }
    v_overflow = audit_script_entry(entry_overflow, preset="dialogue")
    assert any("sub-page" in v.lower() or "overflow" in v.lower() or "lines" in v.lower() for v in v_overflow), (
        f"Expected subpage overflow violation, got: {v_overflow}"
    )

    # 4 lines on second subpage (> 3 lines)
    entry_overflow_p2 = {
        "id": 2,
        "translation": "Строка 1\nСтрока 2{WAIT_KEY}\nСтрока 3\nСтрока 4\nСтрока 5\nСтрока 6",
    }
    v_overflow_p2 = audit_script_entry(entry_overflow_p2, preset="dialogue")
    assert any("sub-page" in v.lower() or "overflow" in v.lower() or "lines" in v.lower() for v in v_overflow_p2), (
        f"Expected subpage overflow violation on page 2, got: {v_overflow_p2}"
    )

    # Clean dialogue subpages: exactly 3 lines or less per subpage
    entry_clean = {
        "id": 3,
        "translation": "Строка 1\nСтрока 2\nСтрока 3{WAIT_KEY}\nСтрока 4\nСтрока 5",
    }
    assert len(audit_script_entry(entry_clean, preset="dialogue")) == 0


def test_detects_male_npc_female_verb_endings() -> None:
    """Flags feminine past-tense verbs (видела, сказала, пошла) in designated male speech blocks."""
    # 1. Designated male block by gender metadata
    entry_male_videla = {
        "id": 1,
        "translation": "Я никогда не видела такого прекрасного фестиваля!",
        "gender": "m",
    }
    v_videla = audit_script_entry(entry_male_videla)
    assert any("видела" in v.lower() for v in v_videla), f"Expected 'видела' gender violation, got: {v_videla}"

    entry_male_skazala = {
        "id": 2,
        "translation": "Я же тебе сказала, что это невозможно.",
        "gender": "m",
    }
    v_skazala = audit_script_entry(entry_male_skazala)
    assert any("сказала" in v.lower() for v in v_skazala), f"Expected 'сказала' gender violation, got: {v_skazala}"

    entry_male_poshla = {
        "id": 3,
        "translation": "Я сразу пошла на главную площадь ярмарки.",
        "gender": "m",
    }
    v_poshla = audit_script_entry(entry_male_poshla)
    assert any("пошла" in v.lower() for v in v_poshla), f"Expected 'пошла' gender violation, got: {v_poshla}"

    # 2. Designated male block by known file/ID mapping (cmes0.json #77 Truce Inn Patron)
    entry_patron = {
        "id": 77,
        "translation": "Невероятно, правда? Магазины, мероприятия — я никогда не видела такого фестиваля!",
    }
    v_patron = audit_script_entry(entry_patron, file_path="cmes0.json")
    assert any("видела" in v.lower() for v in v_patron), f"Expected 'видела' violation for patron #77, got: {v_patron}"

    # 3. Female speaker using feminine verb should NOT be flagged
    entry_female = {
        "id": 37,
        "translation": "Я никогда не видела, чтобы ты приводил девушек.",
        "gender": "f",
    }
    assert len(audit_script_entry(entry_female)) == 0

    # 4. Male speaker using masculine verb should NOT be flagged
    entry_male_ok = {
        "id": 77,
        "translation": "Невероятно, правда? Магазины, мероприятия — я никогда не видел такого фестиваля!",
        "gender": "m",
    }
    assert len(audit_script_entry(entry_male_ok)) == 0


def test_audit_script_file_and_directory(tmp_path: Path) -> None:
    """Verifies file-level and directory-level QA auditing and aggregation."""
    test_file = tmp_path / "test_dialogue.json"
    data = [
        {"id": 0, "translation": "Обычный диалог без ошибок."},
        {"id": 1, "translation": "Использование техников запрещено."},
        {"id": 2, "translation": "Строка 1\nСтрока 2\nСтрока 3\nСтрока 4"},
    ]
    test_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    file_result = audit_script_file(test_file, preset="dialogue")
    assert file_result["total_entries"] == 3
    assert file_result["violations_count"] == 2
    assert len(file_result["violations"]) == 2

    dir_result = audit_script_directory(tmp_path, preset="dialogue")
    assert dir_result["total_files"] == 1
    assert dir_result["scanned_entries"] == 3
    assert dir_result["total_violations"] == 2
    assert dir_result["files_with_violations"] == 1


def test_cli_audit_scripts_command(tmp_path: Path) -> None:
    """Verifies the audit-scripts subcommand integrated into src/cli.py."""
    clean_file = tmp_path / "clean.json"
    clean_file.write_text(
        json.dumps([{"id": 0, "translation": "Чистый текст диалога."}], ensure_ascii=False),
        encoding="utf-8",
    )

    bad_file = tmp_path / "bad.json"
    bad_file.write_text(
        json.dumps([{"id": 0, "translation": "Плохой перевод техников."}], ensure_ascii=False),
        encoding="utf-8",
    )

    # Clean file should exit 0
    exit_clean = main(["audit-scripts", "--file", str(clean_file)])
    assert exit_clean == 0

    # Bad file should exit 1
    exit_bad = main(["audit-scripts", "--file", str(bad_file)])
    assert exit_bad == 1


def test_detects_token_case_suffixes() -> None:
    """Flags dynamic hero/ship tokens with attached Russian case endings or apostrophes."""
    for bad in [
        "Изобретение {LUCCA}и уже готово.",
        "Прыжок на {EPOCH}е!",
        "Замок {MAGUS}'а возвышается на востоке.",
        "Камень в лапе {FROG}а!",
    ]:
        v = audit_script_entry({"id": 1, "translation": bad})
        assert any("token" in msg.lower() or "суффикс" in msg.lower() for msg in v), f"Failed to flag: {bad}"

    # Nominative token with punctuation or space should NOT be flagged
    for good in [
        "Изобретение создала {LUCCA}!",
        "Полёт на машине «{EPOCH}».",
        "Замок чародея {MAGUS} возвышается на востоке.",
    ]:
        assert len(audit_script_entry({"id": 1, "translation": good})) == 0


def test_detects_non_canonical_protagonist_and_racer_names() -> None:
    """Flags non-canonical 'Хроно' (except 'Хроно Триггер' and compounds) and non-canonical fair racer names."""
    # Non-canonical protagonist name should be flagged
    v_crono = audit_script_entry({"id": 1, "translation": "Воскрешение Хроно на Пике Смерти"})
    assert any("хроно" in msg.lower() for msg in v_crono), f"Expected 'Хроно' violation, got: {v_crono}"

    # Allowed 'Хроно Триггер' and compound words should NOT be flagged
    for allowed in [
        "Это Хроно Триггер",
        "Хроногироскоп работает",
        "Воскрешение Кроно на Пике Смерти",
    ]:
        assert len(audit_script_entry({"id": 2, "translation": allowed})) == 0, f"Unexpectedly flagged: {allowed}"

    # Non-canonical fair racer names should be flagged
    for bad_racer in [
        "Железный Бегун",
        "Кот-Спринтер",
        "Бравый Солдат",
        "Бегун-солдат",
        "Стальной бегун",
        "Зелёный тихоход",
    ]:
        v_racer = audit_script_entry({"id": 3, "translation": f"На старте {bad_racer}!"})
        assert any("racer" in msg.lower() or "бегун" in msg.lower() for msg in v_racer), (
            f"Failed to flag racer: {bad_racer}"
        )

    # Canonical fair racer names should NOT be flagged
    for canonical_racer in [
        "Стальной Бегун",
        "Зелёный Тихоход",
        "Каталак",
        "Бравый Бегун",
    ]:
        assert len(audit_script_entry({"id": 4, "translation": f"На старте {canonical_racer}!"})) == 0, (
            f"Unexpectedly flagged canonical racer: {canonical_racer}"
        )


def test_detects_new_banned_patterns() -> None:
    """Flags 'Гейтс', 'в этой зале' / 'в эту залу', and 'Впрочем, пустое'."""
    # 1. 'Гейтс'
    v_gates = audit_script_entry({"id": 1, "translation": "Искажения времени называют Гейтс."})
    assert any("гейтс" in v.lower() for v in v_gates), f"Expected 'Гейтс' violation, got: {v_gates}"

    # 2. 'в этой зале' / 'в эту залу'
    v_zale = audit_script_entry({"id": 2, "translation": "В этой зале покоится ваше грядущее."})
    assert any("зале" in v.lower() or "залу" in v.lower() for v in v_zale), (
        f"Expected 'в этой зале' violation, got: {v_zale}"
    )

    v_zalu = audit_script_entry({"id": 3, "translation": "Они вошли в эту залу без разрешения."})
    assert any("зале" in v.lower() or "залу" in v.lower() for v in v_zalu), (
        f"Expected 'в эту залу' violation, got: {v_zalu}"
    )

    # Clean forms should NOT be flagged
    assert len(audit_script_entry({"id": 4, "translation": "В этом зале покоится ваше грядущее."})) == 0
    assert len(audit_script_entry({"id": 5, "translation": "Без нашей Принцессы в этих залах погас свет."})) == 0

    # 3. 'Впрочем, пустое'
    v_pustoe = audit_script_entry({"id": 6, "translation": "Впрочем, пустое. Ты оказала мне величайшую услугу."})
    assert any("пустое" in v.lower() for v in v_pustoe), f"Expected 'Впрочем, пустое' violation, got: {v_pustoe}"

    # Clean 'пустое место' and alternative phrasing should NOT be flagged
    assert len(audit_script_entry({"id": 7, "translation": "Без меча ты — пустое место!"})) == 0
    assert len(audit_script_entry({"id": 8, "translation": "Впрочем, не будем об этом."})) == 0


def test_detects_hanging_punctuation() -> None:
    """Flags lines starting with hanging punctuation marks (?!, », ), ,, ;, etc.)."""
    # 1. Flag 'логовом-\n?!' from bug report
    entry_hanging_excl_quest = {
        "id": 1,
        "translation": "Кто бы мог подумать, что собор служил им логовом-\n?! Какое святотатство!",
    }
    v_excl_quest = audit_script_entry(entry_hanging_excl_quest)
    assert any("hanging punctuation" in v.lower() and "?!" in v for v in v_excl_quest), (
        f"Expected hanging '?!' violation, got: {v_excl_quest}"
    )

    # 2. Flag hanging closing guillemet '»'
    entry_hanging_quote = {
        "id": 2,
        "translation": "Королева произнесла: «Мы победили\n» и улыбнулась.",
    }
    v_quote = audit_script_entry(entry_hanging_quote)
    assert any("hanging punctuation" in v.lower() and "»" in v for v in v_quote), (
        f"Expected hanging '»' violation, got: {v_quote}"
    )

    # 3. Flag hanging closing parenthesis ')'
    entry_hanging_paren = {
        "id": 3,
        "translation": "Врата времени (известные также как аномалии\n) ведут в прошлое.",
    }
    v_paren = audit_script_entry(entry_hanging_paren)
    assert any("hanging punctuation" in v.lower() and ")" in v for v in v_paren), (
        f"Expected hanging ')' violation, got: {v_paren}"
    )

    # 4. Flag hanging comma ','
    entry_hanging_comma = {
        "id": 4,
        "translation": "Мы победили врага\n, забрав древнее оружие.",
    }
    v_comma = audit_script_entry(entry_hanging_comma)
    assert any("hanging punctuation" in v.lower() and "," in v for v in v_comma), (
        f"Expected hanging ',' violation, got: {v_comma}"
    )

    # 5. Flag detached ellipsis after hyphen
    entry_detached_dots = {
        "id": 5,
        "translation": "Мы пошли гулять в-\n...",
    }
    v_dots = audit_script_entry(entry_detached_dots)
    assert any("hanging punctuation" in v.lower() for v in v_dots), (
        f"Expected hanging dots violation, got: {v_dots}"
    )

    # Clean lines should NOT be flagged
    clean_dialogue = {
        "id": 6,
        "translation": "Строка 1.\nСтрока 2.\nСтрока 3.",
    }
    assert len(audit_script_entry(clean_dialogue)) == 0

    # Legitimate sentence-initial hesitation ellipsis should NOT be flagged
    hesitation_dialogue = {
        "id": 7,
        "translation": "{FROG}: Мы сразили чудовищ, что рыскали здесь.\n...Разве они доставляли вам хлопоты?",
    }
    assert len(audit_script_entry(hesitation_dialogue)) == 0

    dialogue_start_ellipsis = {
        "id": 8,
        "translation": "...Что ты имеешь в виду?",
    }
    assert len(audit_script_entry(dialogue_start_ellipsis)) == 0

    crono_silence = {
        "id": 9,
        "translation": "{CRONO}: ...",
    }
    assert len(audit_script_entry(crono_silence)) == 0


def test_detects_choice_prompt_line_count_parity() -> None:
    """Flags choice prompts where Russian line count does not match English line count."""
    # 1. EN has 2 lines, RU has 1 line -> violation
    entry_mismatch_2_to_1 = {
        "id": 73,
        "original_en": "The fare to Porre is 10 G.\nWill you be going?\n{TAG:38}{TAG:38}{GLYPH:394}Yes.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}No.{GLYPH:397}",
        "translation": "Стоимость проезда до Порре — 10 З. Вы поедете?\n{TAG:38}{TAG:38}{GLYPH:394}Да.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Нет.{GLYPH:397}",
    }
    v_mismatch_1 = audit_script_entry(entry_mismatch_2_to_1)
    assert any("choice prompt line count mismatch" in v.lower() and "EN=2 lines vs RU=1 lines" in v for v in v_mismatch_1), (
        f"Expected 2-to-1 prompt mismatch violation, got: {v_mismatch_1}"
    )

    # 2. EN has 1 line, RU has 2 lines -> violation
    entry_mismatch_1_to_2 = {
        "id": 14,
        "original_en": "Rest for a while?\n{TAG:38}{TAG:38}{GLYPH:394}Yes.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}No.{GLYPH:397}",
        "translation": "Хотите отдохнуть\nнемного?\n{TAG:38}{TAG:38}{GLYPH:394}Да.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Нет.{GLYPH:397}",
    }
    v_mismatch_2 = audit_script_entry(entry_mismatch_1_to_2)
    assert any("choice prompt line count mismatch" in v.lower() and "EN=1 lines vs RU=2 lines" in v for v in v_mismatch_2), (
        f"Expected 1-to-2 prompt mismatch violation, got: {v_mismatch_2}"
    )

    # 3. Matching prompt line counts (2 lines in EN and 2 lines in RU) -> clean
    entry_matching_2_lines = {
        "id": 73,
        "original_en": "The fare to Porre is 10 G.\nWill you be going?\n{TAG:38}{TAG:38}{GLYPH:394}Yes.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}No.{GLYPH:397}",
        "translation": "Стоимость проезда до Порре — 10 З.\nВы поедете?\n{TAG:38}{TAG:38}{GLYPH:394}Да.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Нет.{GLYPH:397}",
    }
    assert len(audit_script_entry(entry_matching_2_lines)) == 0

    # 4. Choice prompt on a second subpage after {WAIT_KEY}
    entry_subpage_choice = {
        "id": 100,
        "original_en": "First page info.{WAIT_KEY}\nWill you take this quest?\n{TAG:38}{TAG:38}{GLYPH:394}Yes.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}No.{GLYPH:397}",
        "translation": "Информация на первой странице.{WAIT_KEY}\nВозьмёте это задание?\n{TAG:38}{TAG:38}{GLYPH:394}Да.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Нет.{GLYPH:397}",
    }
    assert len(audit_script_entry(entry_subpage_choice)) == 0

    # 5. Missing original_en does not fail
    entry_no_en = {
        "id": 14,
        "translation": "Отдохнуть немного?\n{TAG:38}{TAG:38}{GLYPH:394}Да.{GLYPH:395}\n{TAG:38}{TAG:38}{GLYPH:396}Нет.{GLYPH:397}",
    }
    assert len(audit_script_entry(entry_no_en)) == 0


@pytest.mark.parametrize(
    "bad_text",
    [
        "Пришёл Далтон и отдал приказ.",
        "На сцене появилась Дива Блоха!",
        "Блоха: Я самый прекрасный из всех!",
        "Привет.{WAIT_KEY}\nБлоха: Не смей перечить!",
        "Бюстье Блохи даёт защиту от магии.",
        "В замке Гуардия начался бал.",
        "Гуардии нужны новые защитники.",
        "Бельтазар построил Крылья Времени.",
        "Легендарный меч Масамуне сломан.",
        "Встретимся На Краю Времён!",
        "Мы попали в Конец Времени.",
        "Нас ждёт Подводный дворец.",
        "Принцесса Линн пропала без вести.",
        "Звучит Колокол Лине над площадью.",
        "Увидимся на Площади Лине!",
        "Вся ярмарка проходит на Лини-сквер.",
        "Найди старого Гуру на вершине.",
        "Владыка мистиков готовит заклинание.",
        "Победим же Владыку Зла!",
        "Владыка тьмы поднял армию.",
        "Владыка демонов ждёт в замке.",
        "Великий Магистр приказал отступить.",
        "Твердыня Владыки мрачна и пуста.",
        "Горы Денадора скрыты в облаках.",
        "Нас затянуло в Пространственный вихрь.",
        "Мы отыскали Радужный панцирь!",
        "Техника Затмение Времени готова.",
        "В небе парит Чёрное Предзнаменование.",
        "Генокупол кишит роботами.",
        "Добро пожаловать на Арену Времён!",
        "Вы получили Значок Героя!",
        "Впереди раскинулось Логово Тирана.",
        "Просветлённые живут высоко над облаками.",
        "Приземлённые мёрзнут на поверхности.",
        "Земнородные не смеют сюда подниматься.",
        "{MAGUS}: Надеюсь, этого будет довольно.",
        "{GLYPH:384} Получен Осколок люмицита!",
        "Слэш: Слэшер II!",
        "Рубиновое ружьё.",
    ],
)
def test_detects_non_canonical_glossary_terms(bad_text: str) -> None:
    """Flags all ratified non-canonical / un-unified glossary terms."""
    violations = audit_script_entry({"id": 1, "translation": bad_text})
    assert len(violations) >= 1, f"Expected violation for banned term in: {bad_text!r}"


@pytest.mark.parametrize(
    "good_text",
    [
        "Горы Денадоро скрыты в облаках.",
        "Поклонитесь королеве Лине от моего имени.",
        "Наш повелитель — владыка {MAGUS}!",
        "Впереди нас поджидает Владыка големов.",
        "Мы вошли в Замок Повелителя демонов.",
        "Старый Мудрец Времени указал нам путь.",
        "Пришёл Дальтон и отдал приказ.",
        "Фли: Не смей недооценивать мою красоту!",
        "Королевство Гардия празднует тысячелетие.",
        "Бальтазар создал удивительный артефакт.",
        "Легендарный меч Масамунэ восстановлен.",
        "Мы добрались до локации Конец Времён.",
        "Океанский дворец сияет энергией Лавоса.",
        "Просвещённые воздвигли парящее королевство.",
        "Земные выживают среди вечной зимы.",
        "Королевский Кулон светится теплом.",
        "Вихрь измерений перенёс нас сквозь эпохи.",
        "Мы доставили Радужную раковину во дворец.",
        "Тройная техника Затмение Времён готова!",
        "Чёрное Знамение заслонило солнце.",
        "Купол Гено охраняется Материнским мозгом.",
        "Арена Веков принимает сильнейших бойцов.",
        "Вы получили Знак героя!",
        "Логово Тиранно таит немало опасностей.",
        "Принцесса Лина и Колокол Лины на площади Лины.",
        "Блоха в траве прыгает высоко.",
        "{MAGUS}: Надеюсь, этого хватит.",
        "{GLYPH:384} Получен Люмицит!",
        "Слэш: Рассекатель II!",
        "Рубиновый пистолет.",
    ],
)
def test_allows_canonical_glossary_terms_and_exceptions(good_text: str) -> None:
    """Allows canonical terms and contextually valid exceptions without false positives."""
    violations = audit_script_entry({"id": 2, "translation": good_text})
    assert violations == [], f"Unexpected violation for canonical text {good_text!r}: {violations}"


def test_detects_straight_ascii_quotes_in_russian_only() -> None:
    """Flags straight ASCII double quotes in Cyrillic text, but permits English credits."""
    v_ru = audit_script_entry({"id": 1, "translation": 'Правильный ответ — "Да!"'})
    assert any("quote" in v.lower() and "«...»" in v for v in v_ru), (
        f"Expected straight quote violation, got: {v_ru}"
    )

    # English-only credits with ASCII quotes must pass
    assert audit_script_entry({"id": 2, "translation": 'David "Ribs" Carrillo'}) == []

    # Russian text with proper guillemets must pass
    assert audit_script_entry({"id": 3, "translation": "Правильный ответ — «Да!»"}) == []


def test_exports_and_speaker_sets() -> None:
    """Verifies new gender exports and Бальтазар correction in KNOWN_MALE_SPEAKERS."""
    for symbol in ("KNOWN_FEMALE_SPEAKERS", "MASCULINE_1P_VERBS", "AZALA_MASC_AGREEMENT"):
        assert symbol in audit_script_translations.__all__

    assert "Бальтазар" in KNOWN_MALE_SPEAKERS
    assert "Бельтазар" not in KNOWN_MALE_SPEAKERS
    assert {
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
    } <= KNOWN_FEMALE_SPEAKERS
    assert MASCULINE_1P_VERBS.search("Я очень хотел узнать правду.")
    assert AZALA_MASC_AGREEMENT.search("Азала очень умный")

    # Male speaker Бальтазар still triggers feminine verb check
    v_bel = audit_script_entry({"id": 10, "speaker": "Бальтазар", "translation": "Я видела врата."})
    assert any("видела" in v.lower() for v in v_bel)


def test_detects_female_speaker_masculine_verbs_and_azala_agreement() -> None:
    """Flags masculine 1st-person past verbs for female speakers/prefixes and masculine Azala agreement."""
    # 1. Explicit gender="f"
    v_gender_f = audit_script_entry({"id": 1, "gender": "f", "translation": "Я видел этот свет!"})
    assert any("я видел" in v.lower() for v in v_gender_f), f"Got: {v_gender_f}"
    assert audit_script_entry({"id": 2, "gender": "f", "translation": "Я видела этот свет!"}) == []

    # 2. Known female speaker metadata
    v_speaker = audit_script_entry({"id": 3, "speaker": "Шала", "translation": "Я сразу понял, что случится."})
    assert any("я сразу понял" in v.lower() for v in v_speaker), f"Got: {v_speaker}"
    assert audit_script_entry({"id": 4, "speaker": "Шала", "translation": "Я сразу поняла, что случится."}) == []

    # 3. Inline subpage female tag/name prefix without entry-level metadata
    v_subpage = audit_script_entry(
        {
            "id": 5,
            "translation": "{CRONO}: Мы пришли.{WAIT_KEY}\n{MARLE}: Я видел всё своими глазами!",
        }
    )
    assert any("я видел" in v.lower() for v in v_subpage), f"Got: {v_subpage}"

    v_subpage_name = audit_script_entry(
        {
            "id": 6,
            "translation": "Королева Зил: Я так ждал этого дня!",
        }
    )
    assert any("я так ждал" in v.lower() for v in v_subpage_name), f"Got: {v_subpage_name}"

    # Valid female forms pass without violation
    assert (
        audit_script_entry(
            {
                "id": 7,
                "translation": "{CRONO}: Мы пришли.{WAIT_KEY}\n{MARLE}: Я видела всё своими глазами!",
            }
        )
        == []
    )
    # Neutral/male unmarked subpage with masculine 1st-person verb is allowed
    assert audit_script_entry({"id": 8, "translation": "{CRONO}: Я видел всё своими глазами!"}) == []

    # 4. Azala masculine agreement flagged regardless of speaker metadata
    for bad_azala in [
        "Да! Азала очень умный!",
        "Куда убежал Азала?",
        "Азала сбежал в своё логово.",
        "Азала: Вы меня за дурака держите?",
    ]:
        v_azala = audit_script_entry({"id": 9, "translation": bad_azala})
        assert any("azala" in v.lower() for v in v_azala), f"Expected Azala violation for {bad_azala!r}, got: {v_azala}"

    # Valid feminine forms for Azala pass
    for good_azala in [
        "Да! Азала очень умная!",
        "Куда убежала Азала?",
        "Азала: Вы меня за дуру держите?",
    ]:
        assert audit_script_entry({"id": 10, "translation": good_azala}) == []


def test_skips_debug_files_and_system_charmap_entries(tmp_path: Path) -> None:
    """Skips debug_*.json files and system_charmap entries even with quotes or banned patterns."""
    # 1. debug_*.json skipped in audit_script_entry, audit_script_file, and audit_script_directory
    debug_file = tmp_path / "debug_evt.json"
    debug_data = [{"id": 0, "translation": 'Далтон сказал "Тест" на Краю Времён.'}]
    debug_file.write_text(json.dumps(debug_data, ensure_ascii=False), encoding="utf-8")

    normal_file = tmp_path / "msg01.json"
    normal_file.write_text(
        json.dumps([{"id": 0, "translation": "Чистая строка."}], ensure_ascii=False),
        encoding="utf-8",
    )

    assert audit_script_entry(debug_data[0], file_path=debug_file) == []
    debug_file_res = audit_script_file(debug_file)
    assert debug_file_res["violations_count"] == 0
    assert debug_file_res["violations"] == []

    dir_res = audit_script_directory(tmp_path)
    assert dir_res["total_files"] == 1
    assert dir_res["total_violations"] == 0

    # 2. system_charmap IDs in system.json skipped even with ASCII quotes and Cyrillic
    for charmap_id in (3, 4, 6):
        entry_charmap = {"id": charmap_id, "translation": 'АБВГДЕ"!?'}
        assert audit_script_entry(entry_charmap, file_path="msg/big/system.json") == []
        assert audit_script_entry(entry_charmap, file_path="msg/small/system.json") == []

    # Non-charmap ID in system.json is still audited for straight ASCII quotes
    entry_non_charmap = {"id": 9, "translation": 'Получено "Зелье"!'}
    v_sys = audit_script_entry(entry_non_charmap, file_path="msg/big/system.json")
    assert any("quote" in v.lower() for v in v_sys), f"Expected quote violation on non-charmap ID, got: {v_sys}"


def test_detects_monster_inconsistencies_and_snesti_calque() -> None:
    """Flags non-canonical monster names (грязерои, Кроули, Эцитозавр) and 'снести/сносить' calques."""
    bad_samples = [
        ("В логове грязероев очень опасно.", "грязе"),
        ("Надо доложить Кроули!", "краули"),
        ("Эцитозавры обитают в древности.", "аэцитозавр"),
        ("Королеве пришлось молча снести немало боли и горя.", "снести"),
        ("Я сносил тьму в одиночестве.", "снести"),
    ]
    for bad_text, expected_substr in bad_samples:
        v = audit_script_entry({"id": 1, "translation": bad_text})
        assert any(expected_substr in msg.lower() for msg in v), (
            f"Expected {expected_substr!r} violation for {bad_text!r}, got: {v}"
        )

    clean_samples = [
        "В логове грязезверей очень опасно.",
        "Надо доложить Краули!",
        "Аэцитозавры обитают в доисторическую эпоху.",
        "Королеве пришлось молча пережить немало боли и горя.",
        "Я терпел тьму в одиночестве.",
    ]
    for clean_text in clean_samples:
        assert audit_script_entry({"id": 2, "translation": clean_text}) == [], (
            f"Unexpectedly flagged clean text: {clean_text!r}"
        )


def test_audit_uses_small_widths_for_small_font_presets() -> None:
    """Uses small_widths instead of big glyph_widths when preset font_type is 'small'."""
    from src.text.metrics import load_glyph_metrics

    big_widths = load_glyph_metrics("extracted fonts/msg/big/msgcmn.json", "assets/fonts/cyrillic_big.json")
    small_widths = load_glyph_metrics(
        "extracted fonts/msg/small/msgcmn.json",
        "assets/fonts/cyrillic_small.json",
    )
    assert small_widths is not None

    # In small font: "-65 000 000 г." is 51px <= 54px and "-12 000 г." is 35px <= 38px
    # (in big font they would be 59px > 54px and 40px > 38px, triggering a false wrap).
    for eid, good_text in [(27, "-65 000 000 г."), (28, "-12 000 г.")]:
        assert (
            audit_script_entry(
                {"id": eid, "translation": good_text},
                file_path="msg/small/small.json",
                glyph_widths=big_widths,
                small_widths=small_widths,
            )
            == []
        )

    # An overlong small-font entry ("65,000,000 ДО Н.Э." = 70px > 54px) must still be flagged
    v_overflow = audit_script_entry(
        {"id": 27, "translation": "65,000,000 ДО Н.Э."},
        file_path="msg/small/small.json",
        glyph_widths=big_widths,
        small_widths=small_widths,
    )
    assert any("overflow" in msg.lower() for msg in v_overflow), (
        f"Expected sub-page overflow for small.json #27, got: {v_overflow}"
    )


def test_detects_non_canonical_tech_variants_and_typos() -> None:
    """Flags non-canonical tech names and spelling typos codified in BANNED_PATTERNS."""
    bad_samples = [
        ("Открывает комбо «Тьма Вечности».", "вечная тьма"),
        ("Открывает комбо «Вихрь-Удар».", "удар вращением"),
        ("Изучена техника Омега Вспышка.", "омега-вспышка"),
        ("Применён Расскол.", "раскол"),
        ("Атака Хвос Динозавра!", "хвост динозавра"),
        ("Ледянной Захват сработал.", "ледяной"),
        ("Комбо Дельта-сила готово.", "дельта-форс"),
        ("Двойная техника Х-Удар.", "удар накрест"),
    ]
    for bad_text, expected_substr in bad_samples:
        v = audit_script_entry({"id": 1, "translation": bad_text})
        assert any(expected_substr in msg.lower() for msg in v), (
            f"Expected {expected_substr!r} violation for {bad_text!r}, got: {v}"
        )

    clean_samples = [
        "Открывает комбо: Вечная Тьма.",
        "Открывает комбо: Удар Вращением.",
        "Открывает комбо: Омега-Вспышка.",
        "Раскол, Хвост Динозавра, Ледяной Захват, Дельта-Форс, Удар Накрест.",
    ]
    for clean_text in clean_samples:
        assert audit_script_entry({"id": 2, "translation": clean_text}) == [], (
            f"Unexpectedly flagged clean tech text: {clean_text!r}"
        )


def test_detects_pendant_anaphora_gender_mismatch(tmp_path: Path) -> None:
    """Flags feminine anaphora ('Она лежала...') referring to masculine 'кулон' in adjacent entries."""
    bad_file = tmp_path / "cmes3.json"
    bad_entries = [
        {
            "id": 74,
            "original_en": "{MARLE}: My pendant...",
            "translation": "{MARLE}: Мой кулон...",
        },
        {
            "id": 79,
            "original_en": "Elder: I found it resting upon on your shoulder.",
            "translation": "Старейшина: Она лежала у вас на плече.",
        },
        {
            "id": 80,
            "original_en": "Elder: It was sitting beside you.",
            "translation": "Старейшина: Она лежала рядом с вами.",
        },
    ]
    bad_file.write_text(json.dumps(bad_entries, ensure_ascii=False), encoding="utf-8")
    res_bad = audit_script_file(bad_file)
    assert res_bad["violations_count"] == 2, f"Expected 2 anaphora violations, got: {res_bad}"
    assert all("anaphora gender mismatch" in v.lower() for v in res_bad["violations"])

    # Feminine heirloom ('реликвия') override and corrected masculine 'кулон' must pass cleanly
    good_file = tmp_path / "cmes3_clean.json"
    good_entries = [
        {
            "id": 39,
            "original_en": "Girl: My pendant!",
            "translation": "Девушка: Мой кулон!",
        },
        {
            "id": 42,
            "original_en": "{MARLE}: It's a family heirloom, may I have it back?",
            "translation": "{MARLE}: Это фамильная реликвия, она очень важна для меня.",
        },
        {
            "id": 79,
            "original_en": "Elder: I found it resting upon on your shoulder.",
            "translation": "Старейшина: Он лежал у вас на плече.",
        },
    ]
    good_file.write_text(json.dumps(good_entries, ensure_ascii=False), encoding="utf-8")
    res_good = audit_script_file(good_file)
    assert res_good["violations_count"] == 0, f"Unexpected violation: {res_good}"

    # Non-canonical pendant translation ('подвеска' instead of 'кулон') is flagged
    v_non_kulon = audit_script_entry(
        {"id": 1, "original_en": "My pendant!", "translation": "Моя подвеска!"}
    )
    assert any("кулон" in v.lower() for v in v_non_kulon)


def test_detects_tec_mes_element_icon_mismatch() -> None:
    """Flags elemental icon mismatches (Œ/œ and Shadow ☾ / Light ☀ vs leftover «/») in icon files."""
    bad_fire = {
        "id": 51,
        "original_en": "Attack all enemies with fire. Œ",
        "translation": "Атаковать всех врагов огнём. œ",
    }
    v_bad_fire = audit_script_entry(bad_fire, file_path="msg/big/tec_mes.json")
    assert any("element icon" in v.lower() for v in v_bad_fire), f"Expected icon mismatch, got: {v_bad_fire}"

    bad_shadow = {
        "id": 112,
        "original_en": "Deal shadow damage to all enemies. «",
        "translation": "Поразить всех врагов тьмой. «",
    }
    v_bad_shadow = audit_script_entry(bad_shadow, file_path="msg/big/tec_mes.json")
    assert any("0x58" in v for v in v_bad_shadow), f"Expected Shadow 0x58 mismatch, got: {v_bad_shadow}"

    bad_light = {
        "id": 134,
        "original_en": "Absorbs »",
        "translation": "Поглощает »",
    }
    v_bad_light = audit_script_entry(bad_light, file_path="msg/big/item_sub.json")
    assert any("0x5d" in v.lower() for v in v_bad_light), f"Expected Light 0x5D mismatch, got: {v_bad_light}"

    good_entries = [
        ("msg/big/tec_mes.json", {"id": 51, "original_en": "Attack all enemies with fire. Œ", "translation": "Атаковать всех врагов огнём. Œ"}),
        ("msg/big/tec_mes.json", {"id": 112, "original_en": "Deal shadow damage to all enemies. «", "translation": "Поразить всех врагов тьмой. ☾"}),
        ("msg/big/item_sub.json", {"id": 134, "original_en": "Absorbs »", "translation": "Поглощает ☀"}),
    ]
    for fpath, entry in good_entries:
        assert audit_script_entry(entry, file_path=fpath) == []


def test_audit_tech_consistency_cross_file(tmp_path: Path) -> None:
    """Verifies cross-file tech name consistency checks across tech, sfc_tec, items, bestiary, and mon_tec."""
    big_dir = tmp_path / "msg" / "big"
    small_dir = tmp_path / "msg" / "small"
    big_dir.mkdir(parents=True)
    small_dir.mkdir(parents=True)

    def _write(path: Path, rows: list[dict[str, object]]) -> None:
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    # 1. Failing case: duplicate in tech.json, sfc_tec mismatch, gemstone mismatch, ex_montec & mon_tec mismatch
    _write(
        big_dir / "tech.json",
        [
            {"id": 27, "original_en": "Laser Spin", "translation": "Лазерный Вихрь"},
            {"id": 63, "original_en": "Supersonic Spin", "translation": "Лазерный Вихрь"},
            {"id": 112, "original_en": "Eternal Darkness", "translation": "Вечная Тьма"},
        ],
    )
    _write(
        small_dir / "sfc_tec.json",
        [
            {"id": 27, "original_en": "Laser Spin", "translation": "Лазерный Вихрь"},
            {"id": 63, "original_en": "Supersonic Spin", "translation": "Сверхзвук. Вихрь"},
            {"id": 112, "original_en": "Eternal Darkness", "translation": "Вечная Тьма"},
        ],
    )
    _write(
        big_dir / "item_mes.json",
        [{"id": 226, "original_en": "Enables Eternal Darkness.", "translation": "Открывает комбо: Другая Тьма."}],
    )
    _write(
        big_dir / "item_sub.json",
        [{"id": 226, "original_en": "Enables use of\nEternal Darkness", "translation": "Комбо:\nВечная Тьма"}],
    )
    _write(
        big_dir / "ex_montec.json",
        [{"id": 10, "original_en": " - Laser Spin «", "translation": " - Луч лазера ☾"}],
    )
    _write(
        big_dir / "mon_tec.json",
        [{"id": 10, "original_en": "Laser Spin: Attack", "translation": "Лазерный выпад: Атака"}],
    )

    v_bad = audit_tech_consistency(tmp_path)
    assert any("Duplicate Russian tech name" in v for v in v_bad), f"Missing duplicate error: {v_bad}"
    assert any("sfc_tec.json #63" in v for v in v_bad), f"Missing sfc_tec mismatch: {v_bad}"
    assert any("item_mes.json #226" in v for v in v_bad), f"Missing item_mes mismatch: {v_bad}"
    assert any("ex_montec.json #10" in v for v in v_bad), f"Missing ex_montec mismatch: {v_bad}"
    assert any("mon_tec.json #10" in v for v in v_bad), f"Missing mon_tec mismatch: {v_bad}"

    # 2. Clean pass case
    _write(
        big_dir / "tech.json",
        [
            {"id": 27, "original_en": "Laser Spin", "translation": "Лазерный Вихрь"},
            {"id": 63, "original_en": "Supersonic Spin", "translation": "Сверхзвук. Вихрь"},
            {"id": 112, "original_en": "Eternal Darkness", "translation": "Вечная Тьма"},
        ],
    )
    _write(
        big_dir / "item_mes.json",
        [{"id": 226, "original_en": "Enables Eternal Darkness.", "translation": "Открывает комбо: Вечная Тьма."}],
    )
    _write(
        big_dir / "ex_montec.json",
        [{"id": 10, "original_en": " - Laser Spin «", "translation": " - Лазерный Вихрь ☾"}],
    )
    _write(
        big_dir / "mon_tec.json",
        [{"id": 10, "original_en": "Laser Spin: Attack", "translation": "Лазерный Вихрь: Атака"}],
    )
    assert audit_tech_consistency(tmp_path) == []


def test_detects_non_unified_era_suffixes_and_date_mismatch(tmp_path: Path) -> None:
    """Flags legacy 'до н. э.' / 'н. э.' / 'нашей эры' strings and cross-file date mismatches."""
    bad_dates = [
        "Отправиться в Мистические горы,\n65 000 000 г. до н. э.?",
        "{LUCCA}: Мы прибыли из 1000 года нашей эры.",
        "{ROBO}: Хроногироскоп показывает... 12 000 год до нашей эры!",
        "Кто возглавляет Медину в 1000 г. н. э.?",
    ]
    for sample in bad_dates:
        v = audit_script_entry({"id": 1, "translation": sample})
        assert any("non-unified era suffix" in msg.lower() for msg in v), (
            f"Expected era suffix violation for {sample!r}, got: {v}"
        )

    good_dates = [
        "Отправиться в Мистические горы,\n-65 000 000 г.?",
        "{LUCCA}: Мы прибыли из 1000 года.",
        "{ROBO}: Хроногироскоп показывает... -12 000 год!",
        "Кто возглавляет Медину в 1000 г.?",
        "Доист. — Логово рептитов",
    ]
    for sample in good_dates:
        assert audit_script_entry({"id": 2, "translation": sample}) == [], (
            f"Unexpectedly flagged unified date: {sample!r}"
        )

    # Cross-file audit_date_consistency check across menu.json, small.json, and w_map.json
    big_dir = tmp_path / "msg" / "big"
    small_dir = tmp_path / "msg" / "small"
    big_dir.mkdir(parents=True)
    small_dir.mkdir(parents=True)

    def _write(path: Path, rows: list[dict[str, object]]) -> None:
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    _write(big_dir / "menu.json", [
        {"id": 182, "original_en": "65,000,000 B.C.", "translation": "-65 000 000 г."},
        {"id": 183, "original_en": "12,000 B.C.", "translation": "-12 000 г."},
        {"id": 184, "original_en": "600 A.D.", "translation": "600 г."},
        {"id": 185, "original_en": "1000 A.D.", "translation": "1000 г."},
        {"id": 186, "original_en": "2300 A.D.", "translation": "2300 г."},
        {"id": 187, "original_en": "1999 A.D.", "translation": "1999 г."},
    ])
    _write(small_dir / "small.json", [
        {"id": 27, "original_en": "65,000,000 B.C.", "translation": "-65 000 000 г."},
        {"id": 28, "original_en": "12,000 B.C.", "translation": "-12 000 г."},
    ])
    _write(big_dir / "w_map.json", [
        {"id": 106, "original_en": "1000 A.D.", "translation": "1000 г."},
        {"id": 109, "original_en": "65,000,000 B.C.", "translation": "65 000 000 г. до н. э."},
    ])

    v_mismatch = audit_date_consistency(tmp_path)
    assert any("w_map.json #109" in v for v in v_mismatch), f"Expected w_map mismatch, got: {v_mismatch}"

    _write(big_dir / "w_map.json", [
        {"id": 106, "original_en": "1000 A.D.", "translation": "1000 г."},
        {"id": 109, "original_en": "65,000,000 B.C.", "translation": "-65 000 000 г."},
    ])
    assert audit_date_consistency(tmp_path) == []


def test_detects_single_line_width_overflow_under_max_lines() -> None:
    """Flags single-line pixel overflow even when wrapped line count <= max_lines (kmes1.json #50 regression)."""
    from src.text.metrics import load_glyph_metrics

    big_widths = load_glyph_metrics(
        "extracted fonts/msg/big/msgcmn.json",
        "assets/fonts/cyrillic_big.json",
    )
    bad_entry = {
        "id": 50,
        "translation": (
            "Ню... Что? В чём дело? Я же так крепко спал, ню!\n"
            "Дайте поспать бедному Ню!{WAIT_KEY}\n"
            "Я сменю имя герою по имени {GLYPH:386}, только верните меня\n"
            "в мир снов, ню."
        ),
    }
    v_bad = audit_script_entry(bad_entry, file_path="msg/big/kmes1.json", glyph_widths=big_widths)
    assert any("line width overflow" in v.lower() for v in v_bad), (
        f"Expected single-line width overflow violation, got: {v_bad}"
    )

    good_entry = {
        "id": 50,
        "translation": (
            "Ню... Что? В чём дело? Я же так крепко спал, ню!\n"
            "Дайте поспать бедному Ню!{WAIT_KEY}\n"
            "Я сменю имя герою по имени {GLYPH:386}, только\n"
            "верните меня в мир снов, ню."
        ),
    }
    assert audit_script_entry(good_entry, file_path="msg/big/kmes1.json", glyph_widths=big_widths) == []


def test_audit_location_consistency(tmp_path: Path) -> None:
    """Flags location-name collisions in w_map/map and Sun Shrine vs Sun Temple mismatches."""
    big_dir = tmp_path / "msg" / "big"
    big_dir.mkdir(parents=True)

    def _write(path: Path, rows: list[dict[str, object]]) -> None:
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    # 1. Failing case 1: collision in w_map.json and map.json
    _write(
        big_dir / "w_map.json",
        [
            {"id": 22, "original_en": "Sun Shrine", "translation": "Храм Солнца"},
            {"id": 49, "original_en": "Sun Temple", "translation": "Храм Солнца"},
        ],
    )
    _write(
        big_dir / "map.json",
        [
            {"id": 26, "original_en": "Sun Shrine", "translation": "Храм Солнца"},
            {"id": 61, "original_en": "Sun Temple", "translation": "Храм Солнца"},
        ],
    )
    # Failing case 2: Sun Shrine / Sun Temple canonical mismatch in ex_itemget.json
    _write(
        big_dir / "ex_itemget.json",
        [
            {"id": 307, "original_en": "Event:\n   Sun Temple", "translation": "Событие:\n   Святилище Солнца"},
            {"id": 308, "original_en": "Event:\n   Sun Shrine", "translation": "Событие:\n   Храм Солнца"},
        ],
    )

    v_bad = audit_location_consistency(tmp_path)
    assert any("w_map.json" in v and "Храм Солнца" in v for v in v_bad), (
        f"Expected w_map.json collision violation, got: {v_bad}"
    )
    assert any("map.json" in v and "Храм Солнца" in v for v in v_bad), (
        f"Expected map.json collision violation, got: {v_bad}"
    )
    assert any("ex_itemget.json #307" in v for v in v_bad), (
        f"Expected ex_itemget.json #307 Sun Temple mismatch, got: {v_bad}"
    )
    assert any("ex_itemget.json #308" in v for v in v_bad), (
        f"Expected ex_itemget.json #308 Sun Shrine mismatch, got: {v_bad}"
    )

    # 2. Passing case: distinct translations across eras and files
    _write(
        big_dir / "w_map.json",
        [
            {"id": 22, "original_en": "Sun Shrine", "translation": "Святилище Солнца"},
            {"id": 49, "original_en": "Sun Temple", "translation": "Храм Солнца"},
        ],
    )
    _write(
        big_dir / "map.json",
        [
            {"id": 26, "original_en": "Sun Shrine", "translation": "Святилище Солнца"},
            {"id": 47, "original_en": "Sun Shrine", "translation": "Святилище Солнца"},
            {"id": 61, "original_en": "Sun Temple", "translation": "Храм Солнца"},
            {"id": 62, "original_en": "Sun Shrine", "translation": "Святилище Солнца"},
        ],
    )
    _write(
        big_dir / "ex_itemget.json",
        [
            {"id": 307, "original_en": "Event:\n   Sun Temple", "translation": "Событие:\n   Храм Солнца"},
            {"id": 308, "original_en": "Event:\n   Sun Shrine", "translation": "Событие:\n   Святилище Солнца"},
        ],
    )
    assert audit_location_consistency(tmp_path) == []


def test_detects_lost_sanctum_and_awkward_banned_patterns() -> None:
    """Flags awkward 'выгада-' phrasing and non-canonical Lost Sanctum / item variants."""
    bad_samples = [
        ("вы ведь ничего не выгадаете от этого.", "выгада"),
        ("Спросите моего друга в Лесу тысячелетий.", "Лес тысячелетий"),
        ("На поляне Великого южного болота.", "Великое южное болото"),
        ("Он покоится на Изумрудном пике.", "Изумрудный пик"),
        ("Знаете ли вы о Камне призмы?", "Камень призмы"),
        ("{GLYPH:384} Получен Камень святого!", "Камень святого"),
        ("Без священного Знака рептитов вход заказан.", "Знак рептитов"),
        ("{GLYPH:384} Получен Путеводный камень!", "Путеводный камень"),
        ("{GLYPH:384} Получено Божественное древо!", "Божественное древо"),
        ("Эта божественная древесина подойдёт.", "Божественное древо"),
        ("{GLYPH:384} Получены Прочные лозы!", "Прочные лозы"),
        ("Это Гребень доблести, древнее сокровище.", "Гребень доблести"),
        ("{GLYPH:384} Получен Элементальный эгид!", "Элементальный эгид"),
        ("{GLYPH:384} Получен Доспех ящера!", "Доспех ящера"),
        ("{GLYPH:384} Получена Броня сверхновой!", "Броня сверхновой"),
        ("{GLYPH:384} Получен Осколок радуги!", "Осколок радуги"),
        ("{GLYPH:384} Получен Белый нагрудник!", "нагрудник"),
        ("{GLYPH:384} Получен Чёрный нагрудник!", "нагрудник"),
    ]
    for idx, (text, expected_substr) in enumerate(bad_samples, start=1):
        violations = audit_script_entry({"id": idx, "translation": text})
        assert any(expected_substr.lower() in v.lower() for v in violations), (
            f"Expected violation containing '{expected_substr}' for {text!r}, got: {violations}"
        )

    clean_samples = [
        "Вы ведь ничего от этого не выиграете.",
        "Спросите моего друга в Вековом лесу.",
        "На поляне Великого болота.",
        "Он покоится на Изумрудной горе.",
        "Знаете ли вы о Призма-камне?",
        "{GLYPH:384} Получен Священный камень!",
        "Без священной Метки рептитов вход заказан.",
        "{GLYPH:384} Получен Путевой камень!",
        "{GLYPH:384} Получено Древо богов!",
        "{GLYPH:384} Получены Крепкие лианы!",
        "Это Герб доблести, древнее сокровище.",
        "{GLYPH:384} Получена Стихийная эгида!",
        "{GLYPH:384} Получена Кожа ящера!",
        "{GLYPH:384} Получен Доспех Нова!",
        "{GLYPH:384} Получен Радужный осколок!",
        "{GLYPH:384} Получен Белый панцирь!",
        "{GLYPH:384} Получен Чёрный панцирь!",
    ]
    for idx, text in enumerate(clean_samples, start=100):
        assert audit_script_entry({"id": idx, "translation": text}) == []


def test_audit_item_consistency(tmp_path: Path) -> None:
    """Flags cross-file inventory mismatches and Obtained <Item>! mismatches against inventory."""
    big_dir = tmp_path / "msg" / "big"
    small_dir = tmp_path / "msg" / "small"
    big_dir.mkdir(parents=True)
    small_dir.mkdir(parents=True)

    def _write(path: Path, rows: list[dict[str, object]]) -> None:
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    # 1. Failing case: cross-file mismatch + Obtained <Item>! mismatches
    _write(
        big_dir / "item.json",
        [
            {"id": 128, "original_en": "{TAG:3E}Nova Armor", "translation": "{TAG:3E}Доспех Нова"},
            {"id": 134, "original_en": "{TAG:3E}White Plate", "translation": "{TAG:3E}Белый панцирь"},
            {"id": 149, "original_en": "{TAG:3E}Elemental Aegis", "translation": "{TAG:3E}Стихийн. эгида"},
            {"id": 241, "original_en": "{TAG:3E}Champion's Badge", "translation": "{TAG:3E}Знак чемпиона"},
            {"id": 311, "original_en": "{TAG:3E}Rainbow Shard", "translation": "{TAG:3E}Радужн. осколок"},
        ],
    )
    _write(
        big_dir / "ex_item.json",
        [
            {"id": 236, "original_en": "{TAG:3E}Champion's Badge", "translation": "{TAG:3E}Знак героя"},
        ],
    )
    _write(
        small_dir / "sfc_item.json",
        [
            {"id": 134, "original_en": "éWhite Plate", "translation": "éБелый нагрудник"},
        ],
    )
    _write(
        big_dir / "exms2.json",
        [
            {"id": 72, "original_en": "{GLYPH:384}\nObtained Champion's Badge!", "translation": "{GLYPH:384} Получен Знак героя!"},
            {"id": 94, "original_en": "{GLYPH:384}\nObtained Elemental Aegis!", "translation": "{GLYPH:384} Получен Элементальный эгид!"},
        ],
    )
    _write(
        big_dir / "mess0.json",
        [
            {"id": 104, "original_en": "{GLYPH:384}\nWhite Vest upgraded!\nObtained White Plate!", "translation": "{GLYPH:384} Белый жилет улучшен! Получен Белый нагрудник!"},
        ],
    )

    v_bad = audit_item_consistency(tmp_path)
    assert any("ex_item.json" in v and "Champion's Badge" in v for v in v_bad), f"Expected ex_item mismatch, got: {v_bad}"
    assert any("sfc_item.json" in v and "White Plate" in v for v in v_bad), f"Expected sfc_item mismatch, got: {v_bad}"
    assert any("exms2.json #72" in v for v in v_bad), f"Expected exms2 #72 mismatch, got: {v_bad}"
    assert any("exms2.json #94" in v for v in v_bad), f"Expected exms2 #94 mismatch, got: {v_bad}"
    assert any("mess0.json #104" in v for v in v_bad), f"Expected mess0 #104 mismatch, got: {v_bad}"

    # 2. Passing case: exact match and recognized full-form expansions
    _write(
        big_dir / "ex_item.json",
        [
            {"id": 236, "original_en": "{TAG:3E}Champion's Badge", "translation": "{TAG:3E}Знак чемпиона"},
        ],
    )
    _write(
        small_dir / "sfc_item.json",
        [
            {"id": 134, "original_en": "éWhite Plate", "translation": "éБелый панцирь"},
        ],
    )
    _write(
        big_dir / "exms2.json",
        [
            {"id": 72, "original_en": "{GLYPH:384}\nObtained Champion's Badge!", "translation": "{GLYPH:384} Получен Знак чемпиона!"},
            {"id": 94, "original_en": "{GLYPH:384}\nObtained Elemental Aegis!", "translation": "{GLYPH:384} Получена Стихийная эгида!"},
            {"id": 202, "original_en": "{GLYPH:384}\nObtained Nova Armor!", "translation": "{GLYPH:384} Получен Доспех Нова!"},
        ],
    )
    _write(
        big_dir / "mess0.json",
        [
            {"id": 104, "original_en": "{GLYPH:384}\nWhite Vest upgraded!\nObtained White Plate!", "translation": "{GLYPH:384} Белый жилет улучшен! Получен Белый\nпанцирь!"},
            {"id": 53, "original_en": "{GLYPH:384}\nObtained Rainbow Shard!", "translation": "{GLYPH:384} Получен Радужный осколок!"},
        ],
    )
    assert audit_item_consistency(tmp_path) == []


def test_audit_lost_sanctum_location_consistency(tmp_path: Path) -> None:
    """Flags non-canonical Lost Sanctum location names in exms1/exms2 dialogues."""
    big_dir = tmp_path / "msg" / "big"
    big_dir.mkdir(parents=True)

    def _write(path: Path, rows: list[dict[str, object]]) -> None:
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    _write(
        big_dir / "exms1.json",
        [
            {"id": 76, "original_en": "Try my friend in the Millennia Wood.", "translation": "Спросите друга в Лесу тысячелетий."},
            {"id": 90, "original_en": "Mount\nEmerald, east of the Great Southern Swamp.", "translation": "На Изумрудном пике к востоку от Великого южного болота."},
        ],
    )
    _write(
        big_dir / "exms2.json",
        [
            {"id": 97, "original_en": "Mount\nEmerald, east through the southern glade.", "translation": "На Изумрудном пике к востоку от тропы."},
        ],
    )

    v_bad = audit_location_consistency(tmp_path)
    assert any("exms1.json #76" in v and "Вековой лес" in v for v in v_bad), f"Expected exms1 #76 violation, got: {v_bad}"
    assert any("exms1.json #90" in v and "Великое болото" in v for v in v_bad), f"Expected exms1 #90 swamp violation, got: {v_bad}"
    assert any("exms1.json #90" in v and "Изумрудная гора" in v for v in v_bad), f"Expected exms1 #90 mount violation, got: {v_bad}"
    assert any("exms2.json #97" in v and "Изумрудная гора" in v for v in v_bad), f"Expected exms2 #97 mount violation, got: {v_bad}"
    assert any("exms2.json #97" in v and "Южная поляна" in v for v in v_bad), f"Expected exms2 #97 glade violation, got: {v_bad}"

    _write(
        big_dir / "exms1.json",
        [
            {"id": 76, "original_en": "Try my friend in the Millennia Wood.", "translation": "Спросите друга в Вековом\nлесу."},
            {"id": 90, "original_en": "Mount\nEmerald, east of the Great Southern Swamp.", "translation": "На Изумрудной горе, к востоку от\nВеликого болота."},
        ],
    )
    _write(
        big_dir / "exms2.json",
        [
            {"id": 76, "original_en": "Try my friend in the Millennia Wood.", "translation": "Спросите друга в Вековом\nлесу."},
        ],
    )
    _write(
        big_dir / "exms2.json",
        [
            {"id": 97, "original_en": "Mount\nEmerald, east through the southern glade.", "translation": "На Изумрудной горе, к востоку от\nЮжной поляны."},
        ],
    )
    assert audit_location_consistency(tmp_path) == []


def test_audit_bestiary_drop_width_and_speed_capsule(tmp_path: Path) -> None:
    """Flags monster drop/charm items >80px (Bestiary clipping) and verifies ITEM_ABBREV_EXPANSIONS."""
    big_dir = tmp_path / "msg" / "big"
    big_dir.mkdir(parents=True)

    def _write(path: Path, rows: list[dict[str, object]]) -> None:
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    # ex_itemget uses ig_id = item_id for <250 and item_id - 10 for >=270
    ex_itemget_rows = [{"id": i, "original_en": "Dummy", "translation": "Пустышка"} for i in range(330)]
    ex_itemget_rows[268] = {"id": 268, "original_en": "Shop:\n   Lost Sanctum\nWon:\n   Yakra XIII", "translation": ""}
    ex_itemget_rows[328] = {"id": 328, "original_en": "Won:\n   Wonder Rock", "translation": ""}
    _write(big_dir / "ex_itemget.json", ex_itemget_rows)

    # 1. Failing case: wide drop/charm names > 80px
    _write(
        big_dir / "item.json",
        [
            {"id": 278, "original_en": "{TAG:3E}Speed Capsule", "translation": "{TAG:3E}Капсула скорости"},
            {"id": 338, "original_en": "{TAG:3E}Lumicite Shard", "translation": "{TAG:3E}Осколок люмицита"},
        ],
    )
    v_bad = audit_item_consistency(tmp_path)
    assert any("item.json #278" in v and "80px" in v for v in v_bad), f"Expected #278 width violation, got: {v_bad}"
    assert any("item.json #338" in v and "80px" in v for v in v_bad), f"Expected #338 width violation, got: {v_bad}"

    # 2. Passing case: <=80px drop names + full expansion in Obtained dialogue
    _write(
        big_dir / "item.json",
        [
            {"id": 278, "original_en": "{TAG:3E}Speed Capsule", "translation": "{TAG:3E}Капсула скор."},
            {"id": 338, "original_en": "{TAG:3E}Lumicite Shard", "translation": "{TAG:3E}Люмицит"},
        ],
    )
    _write(
        big_dir / "mess0.json",
        [
            {"id": 143, "original_en": "{GLYPH:384}\nObtained Speed Capsule!", "translation": "{GLYPH:384} Получена Капсула скорости!"},
        ],
    )
    assert audit_item_consistency(tmp_path) == []


def test_detects_female_block_and_inverted_masculine_1p_verbs() -> None:
    """Flags inverted masculine 1st-person verbs ('Слыхал я') in KNOWN_FEMALE_BLOCKS."""
    assert "KNOWN_FEMALE_BLOCKS" in audit_script_translations.__all__
    known_female_blocks = audit_script_translations.KNOWN_FEMALE_BLOCKS
    assert ("mest5.json", 114) in known_female_blocks

    assert MASCULINE_1P_VERBS.search("Слыхал я, в Порре оно нынче нарасхват.")
    assert MASCULINE_1P_VERBS.search("Так думал я раньше.")
    assert MASCULINE_1P_VERBS.search("Я слыхал об этом.")

    v_bad = audit_script_entry(
        {"id": 114, "translation": "Слыхал я, в Порре оно нынче нарасхват."},
        file_path="ai translated text/msg/big/mest5.json",
    )
    assert any("gender mismatch" in v.lower() and "слыхал я" in v.lower() for v in v_bad), (
        f"Expected gender mismatch for 'Слыхал я' in mest5.json #114, got: {v_bad}"
    )

    v_good = audit_script_entry(
        {"id": 114, "translation": "Слыхала я, в Порре оно нынче нарасхват."},
        file_path="ai translated text/msg/big/mest5.json",
    )
    assert v_good == [], f"Unexpected violation for feminine verb: {v_good}"


def test_detects_mastery_possessed_calque() -> None:
    """Flags awkward 'мастерство ... владел' calque while allowing natural weapon mastery."""
    v_bad = audit_script_entry(
        {
            "id": 22,
            "translation": "Сайрус: Но твоё воинское мастерство превосходит\nвсё, чем я когда-либо владел.",
        }
    )
    assert any("мастерство" in v.lower() and "владел" in v.lower() for v in v_bad), (
        f"Expected 'мастерство ... владел' calque violation, got: {v_bad}"
    )

    v_good = audit_script_entry(
        {
            "id": 22,
            "translation": "Сайрус: Но твоё воинское мастерство превосходит\nвсё, что я когда-либо умел.",
        }
    )
    assert v_good == [], f"Unexpected violation for natural phrasing: {v_good}"


def test_detects_courtroom_female_witness_masculine_verb() -> None:
    """Flags masculine 1st-person verb in courtroom female witness line (mesk0.json #171)."""
    assert ("mesk0.json", 171) in audit_script_translations.KNOWN_FEMALE_BLOCKS

    v_bad = audit_script_entry(
        {"id": 171, "translation": "Я видел всё своими глазами!"},
        file_path="ai translated text/msg/big/mesk0.json",
    )
    assert any("gender mismatch" in v.lower() for v in v_bad), (
        f"Expected gender mismatch for mesk0.json #171, got: {v_bad}"
    )

    v_good = audit_script_entry(
        {"id": 171, "translation": "Я видела всё своими глазами!"},
        file_path="ai translated text/msg/big/mesk0.json",
    )
    assert v_good == [], f"Unexpected violation for feminine verb: {v_good}"


    v_weapon = audit_script_entry(
        {"id": 101, "translation": "Ты владеешь мечом лучше меня, и всегда владел."}
    )
    assert v_weapon == [], f"Unexpected violation for natural weapon phrasing: {v_weapon}"


def test_detects_collapsed_indented_signature_line() -> None:
    """Flags non-choice indented {TAG:38} lines collapsed onto the preceding line."""
    en_text = (
        "Blood is the sap that flows through the limbs of\n"
        "a family tree. And come what may in future days,\n"
        "we will forever be joined by that.\n"
        "{TAG:38}{TAG:38} -Queen Guardia XXI, Leene."
    )
    ru_collapsed = (
        "Кровь — древесный сок семейного древа. И что бы\n"
        "ни сулили грядущие дни, мы навеки едины этим\n"
        "началом. {TAG:38}{TAG:38}— Лина, королева Гардии XXI»."
    )
    ru_separate = (
        "Кровь — сок семейного древа. Что бы ни сулили\n"
        "грядущие дни, мы навеки едины этим началом.\n"
        "{TAG:38}{TAG:38}— Лина, королева Гардии XXI»."
    )

    v_bad = audit_script_entry(
        {"id": 44, "original_en": en_text, "translation": ru_collapsed}
    )
    assert any("{TAG:38}" in v and "indented" in v.lower() for v in v_bad), (
        f"Expected collapsed indented {{TAG:38}} violation, got: {v_bad}"
    )

    v_good = audit_script_entry(
        {"id": 44, "original_en": en_text, "translation": ru_separate}
    )
    assert v_good == [], f"Unexpected violation when signature line is preserved: {v_good}"


def test_audit_monster_uniqueness(tmp_path: Path) -> None:
    """Flags distinct English enemy names sharing an identical Russian translation."""
    big_dir = tmp_path / "msg" / "big"
    small_dir = tmp_path / "msg" / "small"
    big_dir.mkdir(parents=True)
    small_dir.mkdir(parents=True)

    def _write(path: Path, rows: list[dict[str, object]]) -> None:
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    # 1. Failing case: collisions across ex_mon, monster, sfc_mon, wireless_mon
    _write(
        big_dir / "ex_mon.json",
        [
            {"id": 197, "original_en": "Lavos Spawn (Mouth)", "translation": "Порождение (Пасть)"},
            {"id": 220, "original_en": "Elder Lavos Spawn (Mouth)", "translation": "Порождение (Пасть)"},
        ],
    )
    _write(
        big_dir / "monster.json",
        [
            {"id": 161, "original_en": "Dalton", "translation": "Дальтон"},
            {"id": 162, "original_en": "King Dalton", "translation": "Дальтон"},
        ],
    )
    _write(
        small_dir / "sfc_mon.json",
        [
            {"id": 66, "original_en": "Watcher", "translation": "Страж"},
            {"id": 212, "original_en": "Guardian", "translation": "Страж"},
        ],
    )
    _write(
        big_dir / "wireless_mon.json",
        [
            {"id": 24, "original_en": "Spearman", "translation": "Копейщик"},
            {"id": 25, "original_en": "Lancer", "translation": "Копейщик"},
        ],
    )

    v_bad = audit_monster_uniqueness(tmp_path)
    assert any("ex_mon.json" in v and "Порождение (Пасть)" in v for v in v_bad), v_bad
    assert any("monster.json" in v and "Дальтон" in v for v in v_bad), v_bad
    assert any("sfc_mon.json" in v and "Страж" in v for v in v_bad), v_bad
    assert any("wireless_mon.json" in v and "Копейщик" in v for v in v_bad), v_bad

    # 2. Passing case: distinct EN names get distinct RU names; same EN parts share RU name
    _write(
        big_dir / "ex_mon.json",
        [
            {"id": 197, "original_en": "Lavos Spawn (Mouth)", "translation": "Порождение (Пасть)"},
            {"id": 220, "original_en": "Elder Lavos Spawn (Mouth)", "translation": "Древн. порождение (Пасть)"},
        ],
    )
    _write(
        big_dir / "monster.json",
        [
            {"id": 161, "original_en": "Dalton", "translation": "Дальтон"},
            {"id": 162, "original_en": "King Dalton", "translation": "Король Дальтон"},
            {"id": 215, "original_en": "Lavos Spawn", "translation": "Порождение"},
            {"id": 216, "original_en": "Lavos Spawn", "translation": "Порождение"},
        ],
    )
    _write(
        small_dir / "sfc_mon.json",
        [
            {"id": 66, "original_en": "Watcher", "translation": "Наблюдатель"},
            {"id": 212, "original_en": "Guardian", "translation": "Страж"},
        ],
    )
    _write(
        big_dir / "wireless_mon.json",
        [
            {"id": 24, "original_en": "Spearman", "translation": "Копьеносец"},
            {"id": 25, "original_en": "Lancer", "translation": "Копейщик"},
        ],
    )

    assert audit_monster_uniqueness(tmp_path) == []


def test_audit_script_entry_flags_missing_newline_after_glyph_407_408():
    """Ensure {GLYPH:407} and non-final {GLYPH:408} without following \\n are flagged."""
    from scripts.audit_script_translations import audit_script_entry

    bad_407 = {
        "id": 139,
        "original_en": "Taban: Phew!{GLYPH:407}\nKing: No, Taban.",
        "translation": "Табан: Уф!{GLYPH:407}Король: Нет, Табан.",
    }
    v_407 = audit_script_entry(bad_407, "mesk2.json")
    assert any("{GLYPH:407}" in v for v in v_407), v_407

    bad_408 = {
        "id": 5,
        "original_en": "Gle...{GLYPH:408}\nGlenn!",
        "translation": "Гле...{GLYPH:408}Гленн!",
    }
    v_408 = audit_script_entry(bad_408, "kmes2.json")
    assert any("{GLYPH:408}" in v for v in v_408), v_408

    good = {
        "id": 139,
        "original_en": "Taban: Phew!{GLYPH:407}\nKing: No, Taban.{GLYPH:408}",
        "translation": "Табан: Уф!{GLYPH:407}\nКороль: Нет, Табан.{GLYPH:408}",
    }
    v_good = audit_script_entry(good, "mesk2.json")
    assert not any("{GLYPH:407}" in v or "{GLYPH:408}" in v for v in v_good), v_good


def test_wait_key_missing_newline_flagged():
    """Ensure non-final {WAIT_KEY} without following \\n (except before {GLYPH:384}) is flagged."""
    from scripts.audit_script_translations import audit_script_entry

    bad = {
        "id": 43,
        "original_en": "Hello.{WAIT_KEY}\nHow are you?",
        "translation": "Привет.{WAIT_KEY}Как дела?",
    }
    v_bad = audit_script_entry(bad, "mesk0.json")
    assert any("{WAIT_KEY}" in v and "newline" in v.lower() for v in v_bad), v_bad

    good_cases = [
        {
            "id": 43,
            "original_en": "Hello.{WAIT_KEY}\nHow are you?",
            "translation": "Привет.{WAIT_KEY}\nКак дела?",
        },
        {
            "id": 13,
            "original_en": "Have fun!{WAIT_KEY}{GLYPH:384}\n\nObtained 200 G!",
            "translation": "Привет!{WAIT_KEY}{GLYPH:384} Получено 200 З!",
        },
        {
            "id": 99,
            "original_en": "Hi!{WAIT_KEY}",
            "translation": "Привет!{WAIT_KEY}",
        },
    ]
    for case in good_cases:
        v_good = audit_script_entry(case, "mesk0.json")
        assert not any("{WAIT_KEY}" in v and "newline" in v.lower() for v in v_good), (
            f"Unexpected violation for {case['translation']!r}: {v_good}"
        )


def test_detects_mess0_54_female_npc_prefixed_masc_verb() -> None:
    """Flags masculine prefixed 1st-person past verb in female block mess0.json #54."""
    bad = {
        "id": 54,
        "translation": "У Таты Знак героя!{WAIT_KEY}\nСперва я подумал, что это подделка.",
    }
    v_bad = audit_script_entry(bad, file_path="ai translated text/msg/big/mess0.json")
    assert any("gender mismatch" in v.lower() for v in v_bad), v_bad

    good = {
        "id": 54,
        "translation": "У Таты Знак героя!{WAIT_KEY}\nСперва я подумала, что это подделка.",
    }
    assert audit_script_entry(good, file_path="ai translated text/msg/big/mess0.json") == []


def test_detects_awkward_vernut_u_government() -> None:
    """Flags 'вернуть ... у <кого-то>' and accepts 'забрать ... у <кого-то>'."""
    bad = {
        "id": 1,
        "translation": "Сайрус: Пора нам вернуть\nЗнак героя у Короля Лягушек.",
    }
    v_bad = audit_script_entry(bad)
    assert any("вернуть" in v.lower() for v in v_bad), v_bad

    good = {
        "id": 1,
        "translation": "Сайрус: Пора нам забрать\nЗнак героя у Короля Лягушек.",
    }
    assert audit_script_entry(good) == []


def test_detects_kingdom_feminine_pronoun_mismatch() -> None:
    """Flags feminine 'её' referring to neuter 'королевство'."""
    bad = {
        "id": 7,
        "translation": "Сайрус: Вверяю защиту королевства вашим клинкам. Храните её от врагов!",
    }
    v_bad = audit_script_entry(bad)
    assert any("королевство" in v.lower() for v in v_bad), v_bad

    good = {
        "id": 7,
        "translation": "Сайрус: Вверяю защиту королевства вашим клинкам. Храните его от врагов!",
    }
    assert audit_script_entry(good) == []


def test_detects_archaic_dative_dolzhno() -> None:
    """Flags archaic/ambiguous '<dat> должно' constructions while allowing 'мы должны' / 'мне нужно' / 'не должно'."""
    bad_53 = {
        "id": 53,
        "translation": "{FROG}: То, что нам\nдолжно сразить, сокрыто внутри.",
    }
    v_53 = audit_script_entry(bad_53)
    assert any("должно" in v.lower() for v in v_53), v_53

    bad_96 = {
        "id": 96,
        "translation": "{FROG}: Мне должно как-то совладать с сим устройством?",
    }
    v_96 = audit_script_entry(bad_96)
    assert any("должно" in v.lower() for v in v_96), v_96

    for good_text in (
        "{FROG}: То, что мы\nдолжны сразить, сокрыто внутри.",
        "{FROG}: Мне нужно как-то совладать с сим устройством?",
        "{LUCCA}: Так, должно сработать!",
    ):
        assert audit_script_entry({"id": 1, "translation": good_text}) == []


def test_detects_stilted_constructions_and_agreement_defects() -> None:
    """Flags awkward dative+'бы'+infinitive, impersonal 'никому не должно'/'обычаи должно', 'сколько ... потребны', 'я мнил', and 'дактила'."""
    bad_samples = [
        ("{FROG}: Мне никогда бы не обрести то, чем я владею ныне!", "никогда бы не"),
        ("{FROG}: Никому не должно погибать в столь юные лета.", "не должно"),
        ("Но обычаи должно блюсти.", "обычаи должно"),
        ("Но сколько же долгих лет на сие потребны?", "потребн"),
        ("{FROG}: Неужто вы владеете магией? Я мнил, ныне лишь демонам ведомо сие искусство.", "мнил"),
        ("Но сейчас нужен дактил. Дать дактила!", "дактил"),
        ("Старейшина: Дактила?", "дактил"),
    ]
    for idx, (text, expected_substr) in enumerate(bad_samples, start=1):
        violations = audit_script_entry({"id": idx, "translation": text})
        assert any(expected_substr.lower() in v.lower() for v in violations), (
            f"Expected violation containing '{expected_substr}' for {text!r}, got: {violations}"
        )

    clean_samples = [
        "{FROG}: Я бы никогда не обрёл то, чем владею ныне!",
        "{FROG}: Не должен человек погибать в столь юные годы.",
        "Но обычаи нужно соблюдать.",
        "Но сколько же долгих лет на то уйдёт?",
        "{FROG}: Неужто вы владеете магией? Я полагал, ныне она подвластна лишь демонам.",
        "Но сейчас нужен дактиль. Дать дактиля!",
        "Старейшина: Дактиля?",
    ]
    for idx, text in enumerate(clean_samples, start=100):
        assert audit_script_entry({"id": idx, "translation": text}) == []


def test_audit_tech_consistency_checks_tec_mes_parity_and_ally_number(tmp_path: Path) -> None:
    """Flags inconsistent RU descriptions for identical EN tech+desc and singular/plural ally mismatches."""
    big_dir = tmp_path / "msg" / "big"
    big_dir.mkdir(parents=True)

    tech_data = [
        {"id": 15, "original_en": "™Cure II", "translation": "™Лечение II"},
        {"id": 39, "original_en": "™Cure II", "translation": "™Лечение II"},
    ]
    tec_mes_bad = [
        {
            "id": 15,
            "original_en": "Restore a large amount of HP to an ally.",
            "translation": "Восстановить много ОЗ союзнику.",
        },
        {
            "id": 39,
            "original_en": "Restore a large amount of HP to an ally.",
            "translation": "Восстановить много ОЗ союзникам.",
        },
    ]
    (big_dir / "tech.json").write_text(json.dumps(tech_data, ensure_ascii=False), encoding="utf-8")
    (big_dir / "tec_mes.json").write_text(json.dumps(tec_mes_bad, ensure_ascii=False), encoding="utf-8")

    violations = audit_tech_consistency(tmp_path)
    assert any("singular/plural" in v.lower() and "#39" in v for v in violations), violations
    assert any("inconsistent" in v.lower() or "differ" in v.lower() or "cure ii" in v.lower() for v in violations), violations

    tec_mes_good = [
        {
            "id": 15,
            "original_en": "Restore a large amount of HP to an ally.",
            "translation": "Восстановить много ОЗ союзнику.",
        },
        {
            "id": 39,
            "original_en": "Restore a large amount of HP to an ally.",
            "translation": "Восстановить много ОЗ союзнику.",
        },
    ]
    (big_dir / "tec_mes.json").write_text(json.dumps(tec_mes_good, ensure_ascii=False), encoding="utf-8")
    assert audit_tech_consistency(tmp_path) == []




