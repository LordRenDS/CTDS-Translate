"""Tests for Chrono Trigger DS master glossary integrity and canon adherence."""

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
GLOSSARY_PATH = REPO_ROOT / "glossary" / "ctds_terms.json"

# Ensure plugin scripts can be imported
_PLUGIN_SCRIPT_CANDIDATES = (
    REPO_ROOT / ".agents" / "plugins" / "game-localization-plugin" / "scripts",
    Path.home() / ".gemini" / "config" / "plugins" / "game-localization-plugin" / "scripts",
)
PLUGIN_SCRIPTS = next(
    (candidate for candidate in _PLUGIN_SCRIPT_CANDIDATES if candidate.is_dir()),
    _PLUGIN_SCRIPT_CANDIDATES[0],
)
if str(PLUGIN_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PLUGIN_SCRIPTS))

from glossary_tool import Glossary  # noqa: E402

pytestmark = pytest.mark.translation


def test_glossary_file_exists_and_loads():
    """Verify that glossary file exists and is parseable by Glossary engine."""
    assert GLOSSARY_PATH.is_file(), f"Glossary not found at: {GLOSSARY_PATH}"

    glossary = Glossary(str(GLOSSARY_PATH))
    assert len(glossary.terms) >= 30, f"Expected at least 30 terms, got {len(glossary.terms)}"


def test_glossary_categories():
    """Verify presence of core categories in glossary."""
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    terms = data if isinstance(data, list) else data.get("terms", [])
    categories = {t.get("category") for t in terms}

    expected_categories = {"character", "location", "item", "skill", "system"}
    assert expected_categories.issubset(categories), (
        f"Missing categories: {expected_categories - categories}"
    )


def test_core_canon_characters():
    """Verify official canon character names."""
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    terms = {t["source"].lower(): t for t in data if isinstance(t, dict)}

    expected_chars = {
        "crono": "Кроно",
        "marle": "Марле",
        "lucca": "Лукка",
        "robo": "Робо",
        "frog": "Фрог",
        "ayla": "Эйла",
        "magus": "Магус",
        "schala": "Шала",
        "dalton": "Дальтон",
        "lavos": "Лавос",
        "epoch": "Эпоха",
    }

    for en_name, ru_expected in expected_chars.items():
        assert en_name in terms, f"Missing core character term: {en_name}"
        assert ru_expected in terms[en_name]["ru"], (
            f"Expected {ru_expected} in {en_name} translation, got: {terms[en_name]['ru']}"
        )


def test_core_items_and_skills():
    """Verify essential combat, item, and tech terminology."""
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    terms = {t["source"].lower(): t for t in data if isinstance(t, dict)}

    expected_terms = {
        "potion": "Зелье",
        "ether": "Эфир",
        "elixir": "Эликсир",
        "shelter": "Убежище",
        "luminaire": "Люминар",
        "flare": "Вспышка",
        "attack": "Атака",
        "tech": "Техника",
        "item": "Предмет",
        "escape": "Побег",
    }

    for en_term, ru_expected in expected_terms.items():
        assert en_term in terms, f"Missing essential term: {en_term}"
        assert ru_expected in terms[en_term]["ru"], (
            f"Expected {ru_expected} in {en_term} translation, got: {terms[en_term]['ru']}"
        )


def test_fair_racers_in_glossary():
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    terms = {t["source"].lower(): t for t in data if isinstance(t, dict)}
    expected_racers = {
        "steel runner": "Стальной Бегун",
        "green ambler": "Зелёный Тихоход",
        "catalack": "Каталак",
        "g.i. jogger": "Бравый Бегун",
    }
    for en_name, ru_expected in expected_racers.items():
        assert en_name in terms, f"Missing fair racer in glossary: {en_name}"
        assert terms[en_name]["ru"] == ru_expected


def test_expanded_canon_glossary_terms():
    """Verify newly confirmed canonical glossary entries and Azala gender."""
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    terms = {t["source"].lower(): t for t in data if isinstance(t, dict)}

    expected_terms = {
        "leene": "Лина",
        "guru": "Мудрец",
        "fiendlord": "Повелитель демонов",
        "pendant": "Кулон",
        "rainbow shell": "Радужная раковина",
        "denadoro": "Денадоро",
        "enlightened": "Просвещённые",
        "azala": "Азала",
        "dimensional vortex": "Вихрь измерений",
        "reptites": "Рептиты",
        "time's eclipse": "Затмение Времён",
        "sun keep": "Святилище Солнца",
        "sun shrine": "Святилище Солнца",
        "sun temple": "Храм Солнца",
    }

    for en_term, ru_expected in expected_terms.items():
        assert en_term in terms, f"Missing canonical term: {en_term}"
        assert terms[en_term]["ru"] == ru_expected, (
            f"Expected '{ru_expected}' for '{en_term}', got: '{terms[en_term]['ru']}'"
        )

    assert terms["azala"].get("gender") == "f", (
        f"Expected gender 'f' for Azala, got: {terms['azala'].get('gender')!r}"
    )


def test_canonical_monster_glossary_entries():
    """Verify canonical monster and den terms added to prevent dialogue/bestiary drift."""
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    terms = {t["source"].lower(): t for t in data if isinstance(t, dict)}

    expected_monsters = {
        "mudbeast": "Грязезверь",
        "mudbeast den": "Логово грязезверей",
        "krawlie": "Краули",
        "aecytosaur": "Аэцитозавр",
    }

    for en_term, ru_expected in expected_monsters.items():
        assert en_term in terms, f"Missing monster glossary entry: {en_term}"
        assert terms[en_term]["ru"] == ru_expected, (
            f"Expected '{ru_expected}' for '{en_term}', got: '{terms[en_term]['ru']}'"
        )


def test_canonical_triple_and_shared_tech_glossary_entries():
    """Verify canonical triple tech and shared tech names across game and extras."""
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    terms = {t["source"].lower(): t for t in data if isinstance(t, dict)}

    expected_techs = {
        "eternal darkness": "Вечная Тьма",
        "omega flare": "Омега-Вспышка",
        "spin strike": "Удар Вращением",
        "poyozo dance": "Танец Пойозо",
        "master mune": "Мастер Мунэ",
        "delta force": "Дельта-Форс",
        "twister": "Смерч",
        "cleave": "Раскол",
        "frenzy": "Безумие",
        "heal": "Исцеление",
        "rocket punch": "Ракетный Удар",
        "cure beam": "Лечащий Луч",
        "laser spin": "Лазерный Вихрь",
        "supersonic spin": "Сверхзвук. Вихрь",
        "robo tackle": "Робо-удар",
        "rapid-fire fist": "Кулак-Пулемёт",
        "proximity bomb": "Пиро-Сфера",
        "electrocute": "Удар Током",
        "slurp": "Облизывание",
        "roundillo kick": "Удар Наскоком",
        "dino tail": "Хвост Динозавра",
        "fire whirl": "Вихрь Огня",
        "x-strike": "Удар Накрест",
        "ice tackle": "Ледяной Захват",
    }

    for en_term, ru_expected in expected_techs.items():
        assert en_term in terms, f"Missing tech glossary entry: {en_term}"
        assert terms[en_term]["ru"] == ru_expected, (
            f"Expected '{ru_expected}' for '{en_term}', got: '{terms[en_term]['ru']}'"
        )


def test_lost_sanctum_glossary_entries():
    """Verify Lost Sanctum locations and items are registered canonically in ctds_terms.json."""
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    terms = {t["source"].lower(): t for t in data if isinstance(t, dict)}

    expected_terms = {
        "lost sanctum": "Забытое Святилище",
        "millennia wood": "Вековой лес",
        "great southern swamp": "Великое болото",
        "southern glade": "Южная поляна",
        "winding passage": "Извилистый проход",
        "lightless cave": "Тёмная пещера",
        "primeval fortress": "Древняя крепость",
        "mount emerald": "Изумрудная гора",
        "great bridge": "Великий мост",
        "tower of the ancients": "Башня Древних",
        "golden sand": "Золотой песок",
        "golden hammer": "Золотой молот",
        "prismastone": "Призма-камень",
        "saintstone": "Священный камень",
        "reptmark": "Метка рептитов",
        "waystone": "Путевой камень",
        "godwood": "Древо богов",
        "steel ingot": "Стальной слиток",
        "sturdy vines": "Крепкие лианы",
        "hearty lunch": "Сытный обед",
        "rusted blade": "Ржавый клинок",
        "lumicite shard": "Люмицит",
        "valor crest": "Герб доблести",
        "champion's badge": "Знак чемпиона",
        "dragon's tear": "Слеза дракона",
        "saurian leathers": "Кожа ящера",
        "elemental aegis": "Стихийная эгида",
    }

    for en_term, ru_expected in expected_terms.items():
        assert en_term in terms, f"Missing Lost Sanctum glossary entry: {en_term}"
        assert terms[en_term]["ru"] == ru_expected, (
            f"Expected '{ru_expected}' for '{en_term}', got: '{terms[en_term]['ru']}'"
        )


def test_monster_drop_items_in_glossary():
    """Verify every Won:/Charm: monster drop item is registered in ctds_terms.json and matches item.json."""
    import re
    from scripts.audit_script_translations import ITEM_ABBREV_EXPANSIONS

    item_path = REPO_ROOT / "ai translated text" / "msg" / "big" / "item.json"
    ex_itemget_path = REPO_ROOT / "ai translated text" / "msg" / "big" / "ex_itemget.json"
    items = json.loads(item_path.read_text(encoding="utf-8"))
    itemget = json.loads(ex_itemget_path.read_text(encoding="utf-8"))
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        glossary_data = json.load(f)
    terms = {t["source"].lower(): t for t in glossary_data if isinstance(t, dict)}

    for entry in items:
        eid = entry["id"]
        en = re.sub(r"\{TAG:3E\}", "", str(entry.get("original_en") or "")).strip()
        ru = re.sub(r"\{TAG:3E\}", "", str(entry.get("translation") or "")).strip()
        if not en or en == "Dummy":
            continue
        ig_id = eid if eid < 250 else eid - 10
        if not (0 <= ig_id < len(itemget)):
            continue
        ig_en = str(itemget[ig_id].get("original_en") or "")
        if "Won:" not in ig_en and "Charm:" not in ig_en:
            continue

        assert en.lower() in terms, f"Missing monster drop/charm item in glossary: {en!r} (item.json #{eid})"
        gloss_ru = terms[en.lower()]["ru"].lower()
        accepted = ITEM_ABBREV_EXPANSIONS.get(ru.lower(), (ru.lower(),))
        assert gloss_ru in accepted, (
            f"Glossary mismatch for {en!r}: glossary={terms[en.lower()]['ru']!r} vs item.json={ru!r}"
        )



