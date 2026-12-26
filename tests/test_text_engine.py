"""Unit tests for the Text Script Engine (src/text_engine.py)."""

import os
import json
import shutil
import struct
import tempfile
import unittest
import ndspy.rom
from src.rom_manager import get_nitrofs_paths
from src.text_engine import (
    dump_msg,
    build_msg,
    dump_all_msg,
    insert_all_msg,
)
import pytest

pytestmark = pytest.mark.text

ORIGINAL_ROM = os.path.join("rom", "Chrono Trigger (Europe) (En,Fr).nds")


class TestTextEngine(unittest.TestCase):
    """Test suite for .msg binary parsing, building, and directory batch operations."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _get_rom_file(self, file_path: str) -> bytes:
        """Helper to retrieve raw file bytes from original clean ROM."""
        if not os.path.isfile(ORIGINAL_ROM):
            self.skipTest(f"Original ROM not found at {ORIGINAL_ROM}")
        rom = ndspy.rom.NintendoDSRom.fromFile(ORIGINAL_ROM)
        return rom.getFileByName(file_path)

    def test_msg_roundtrip_system(self):
        """Verify 1:1 bit-exact roundtrip on msg/big/system.msg."""
        orig_bytes = self._get_rom_file("msg/big/system.msg")
        entries = dump_msg(orig_bytes, font_type="big")
        self.assertGreater(len(entries), 0)
        self.assertIn("original_en", entries[0])
        self.assertIn("original_fr", entries[0])

        rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type="big")
        self.assertEqual(len(rebuilt_bytes), len(orig_bytes))
        self.assertEqual(rebuilt_bytes, orig_bytes)

    def test_msg_roundtrip_cmes0(self):
        """Verify 1:1 bit-exact roundtrip and human-readable text on msg/big/cmes0.msg."""
        orig_bytes = self._get_rom_file("msg/big/cmes0.msg")
        entries = dump_msg(orig_bytes, font_type="big")
        self.assertEqual(len(entries), 256)

        # Verify human-readable dialogue
        self.assertIn("Mother: Come on, sleepyhead!", entries[1]["original_en"])
        self.assertIn("Leene's Bell", entries[2]["original_en"])

        rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type="big")
        self.assertEqual(rebuilt_bytes, orig_bytes)

    def test_msg_roundtrip_cmes1(self):
        """Verify human-readable dialogue on msg/big/cmes1.msg."""
        orig_bytes = self._get_rom_file("msg/big/cmes1.msg")
        entries = dump_msg(orig_bytes, font_type="big")
        self.assertEqual(entries[0]["original_en"], "Hold it right there!")
        self.assertEqual(entries[1]["original_en"], "Robots: Oh!")
        self.assertEqual(entries[2]["original_en"], "Robots: Bro!")

        rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type="big")
        self.assertEqual(rebuilt_bytes, orig_bytes)

    def test_msg_roundtrip_item(self):
        """Verify 1:1 bit-exact roundtrip and item names on msg/big/item.msg."""
        orig_bytes = self._get_rom_file("msg/big/item.msg")
        entries = dump_msg(orig_bytes, font_type="big")
        self.assertEqual(len(entries), 347)
        self.assertIn("Wooden Sword", entries[1]["original_en"])
        self.assertIn("Bronze Blade", entries[2]["original_en"])

        rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type="big")
        self.assertEqual(rebuilt_bytes, orig_bytes)

    def test_msg_roundtrip_bgm(self):
        """Verify 1:1 bit-exact roundtrip on msg/big/bgm.msg."""
        orig_bytes = self._get_rom_file("msg/big/bgm.msg")
        entries = dump_msg(orig_bytes, font_type="big")
        self.assertEqual(len(entries), 69)

        rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type="big")
        self.assertEqual(rebuilt_bytes, orig_bytes)

    def test_msg_roundtrip_small(self):
        """Verify 1:1 bit-exact roundtrip on msg/small/small.msg."""
        orig_bytes = self._get_rom_file("msg/small/small.msg")
        entries = dump_msg(orig_bytes, font_type="small")
        self.assertEqual(len(entries), 48)

        rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type="small")
        self.assertEqual(rebuilt_bytes, orig_bytes)

    def test_all_rom_msg_files_roundtrip(self):
        """Verify 1:1 bit-exact roundtrip across all 75 .msg files in the ROM."""
        if not os.path.isfile(ORIGINAL_ROM):
            self.skipTest(f"Original ROM not found at {ORIGINAL_ROM}")
        rom = ndspy.rom.NintendoDSRom.fromFile(ORIGINAL_ROM)
        msg_paths = [p for p in get_nitrofs_paths(rom) if p.endswith(".msg")]
        self.assertEqual(len(msg_paths), 75)

        for p in msg_paths:
            orig_bytes = rom.getFileByName(p)
            font_type = "small" if "small" in p.lower() else "big"
            entries = dump_msg(orig_bytes, font_type=font_type)
            rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type=font_type)
            self.assertEqual(
                rebuilt_bytes,
                orig_bytes,
                f"Roundtrip failed for {p}",
            )

    def test_translation_injection(self):
        """Verify Cyrillic translation replacement and roundtrip."""
        orig_bytes = self._get_rom_file("msg/big/cmes0.msg")
        entries = dump_msg(orig_bytes, font_type="big")

        cyrillic_text = "Привет, Хроно!\nТы проснулся?"
        entries[0]["translation"] = cyrillic_text

        rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type="big")
        self.assertNotEqual(rebuilt_bytes, orig_bytes)

        re_dumped = dump_msg(rebuilt_bytes, font_type="big")
        self.assertEqual(re_dumped[0]["original_en"], cyrillic_text)

    def test_build_from_scratch(self):
        """Verify building .msg without original base binary."""
        entries = [
            {"id": 0, "original_en": "Wake up, Crono!", "original_fr": "Reveille-toi, Crono!", "translation": ""},
            {"id": 1, "original_en": "Hello world!", "original_fr": "Bonjour monde!", "translation": "Привет мир!"},
        ]
        msg_bytes = build_msg(entries, original_msg_bytes=None, font_type="big")
        self.assertGreater(len(msg_bytes), 16)

        re_dumped = dump_msg(msg_bytes, font_type="big")
        self.assertEqual(len(re_dumped), 2)
        self.assertEqual(re_dumped[0]["original_en"], "Wake up, Crono!")
        self.assertEqual(re_dumped[1]["original_en"], "Привет мир!")

    def test_dump_and_insert_all_msg_filesystem(self):
        """Verify batch dumping and insertion across directory tree."""
        data_dir = os.path.join(self.temp_dir, "data")
        msg_big_dir = os.path.join(data_dir, "msg", "big")
        msg_small_dir = os.path.join(data_dir, "msg", "small")
        os.makedirs(msg_big_dir, exist_ok=True)
        os.makedirs(msg_small_dir, exist_ok=True)

        system_bytes = self._get_rom_file("msg/big/system.msg")
        small_bytes = self._get_rom_file("msg/small/small.msg")

        with open(os.path.join(msg_big_dir, "system.msg"), "wb") as f:
            f.write(system_bytes)
        with open(os.path.join(msg_small_dir, "small.msg"), "wb") as f:
            f.write(small_bytes)

        json_dir = os.path.join(self.temp_dir, "json_out")
        dumped_count = dump_all_msg(data_dir, json_dir)
        self.assertEqual(dumped_count, 2)

        sys_json_path = os.path.join(json_dir, "msg", "big", "system.json")
        small_json_path = os.path.join(json_dir, "msg", "small", "small.json")
        self.assertTrue(os.path.isfile(sys_json_path))
        self.assertTrue(os.path.isfile(small_json_path))

        with open(sys_json_path, "r", encoding="utf-8") as f:
            sys_entries = json.load(f)
        sys_entries[0]["translation"] = "Новый системный текст"
        with open(sys_json_path, "w", encoding="utf-8") as f:
            json.dump(sys_entries, f, ensure_ascii=False, indent=2)

        inserted_count = insert_all_msg(json_dir, data_dir)
        self.assertEqual(inserted_count, 2)

        # Verify updated msg
        with open(os.path.join(msg_big_dir, "system.msg"), "rb") as f:
            updated_sys_bytes = f.read()
        re_dumped_sys = dump_msg(updated_sys_bytes, font_type="big")
        self.assertEqual(re_dumped_sys[0]["original_en"], "Новый системный текст")

    def test_invalid_magic_raises(self):
        """Verify passing corrupted or non-TEXT binary raises ValueError."""
        invalid_bytes = b"\x00\x00\x00\x00INVALID_DATA"
        with self.assertRaises(ValueError):
            dump_msg(invalid_bytes)

    def test_build_msg_strips_unused_french_when_translated(self):
        """Verify translated .msg strips unused French slot while keeping strictly monotonic pointers."""
        orig_bytes = self._get_rom_file("msg/big/cmes0.msg")
        entries = dump_msg(orig_bytes, font_type="big")
        entries[0]["translation"] = "Привет, {CRONO}!"

        rebuilt_bytes = build_msg(entries, original_msg_bytes=orig_bytes, font_type="big")
        rebuilt_with_fr = build_msg(
            entries,
            original_msg_bytes=orig_bytes,
            font_type="big",
            strip_unused_langs=False,
        )

        self.assertLess(len(rebuilt_bytes), len(orig_bytes))
        self.assertLess(len(rebuilt_bytes), len(rebuilt_with_fr))

        re_dumped = dump_msg(rebuilt_bytes, font_type="big")
        self.assertEqual(re_dumped[0]["original_en"], "Привет, {CRONO}!")
        self.assertTrue(all(e["original_fr"] == "" for e in re_dumped))

        lang_count, entry_count, _unk, total_size = struct.unpack_from("<BHBI", rebuilt_bytes, 8)
        self.assertEqual(total_size, len(rebuilt_bytes))
        ptrs = [
            struct.unpack_from("<I", rebuilt_bytes, 16 + j * 4)[0]
            for j in range(entry_count * lang_count)
        ]
        for i in range(len(ptrs) - 1):
            self.assertLess(ptrs[i], ptrs[i + 1], f"Pointer {i} not strictly monotonic")
        self.assertLess(ptrs[-1], total_size)

    def test_build_msg_keep_french_when_strip_disabled(self):
        """Verify strip_unused_langs=False preserves the original French language track."""
        orig_bytes = self._get_rom_file("msg/big/cmes0.msg")
        entries = dump_msg(orig_bytes, font_type="big")
        orig_fr_0 = entries[0]["original_fr"]
        entries[0]["translation"] = "Привет, {CRONO}!"

        rebuilt_bytes = build_msg(
            entries,
            original_msg_bytes=orig_bytes,
            font_type="big",
            strip_unused_langs=False,
        )
        re_dumped = dump_msg(rebuilt_bytes, font_type="big")
        self.assertEqual(re_dumped[0]["original_en"], "Привет, {CRONO}!")
        self.assertEqual(re_dumped[0]["original_fr"], orig_fr_0)

    def test_classic_battle_subheap_budget_all_maps(self):
        """Verify Classic Mode battle .msg + .fnt + any map .msg stays within 195 KB budget."""
        ai_dir = "ai translated text"
        if not os.path.isdir(ai_dir) or not os.path.isfile(ORIGINAL_ROM):
            self.skipTest("Requires retail ROM and 'ai translated text/' directory")

        rom = ndspy.rom.NintendoDSRom.fromFile(ORIGINAL_ROM)
        battle_msgs = [
            "msg/big/battle.msg",
            "msg/big/tech.msg",
            "msg/big/tec_mes.msg",
            "msg/big/mon_tec.msg",
            "msg/big/item_mes.msg",
            "msg/big/menu.msg",
            "msg/big/monster.msg",
            "msg/big/item.msg",
            "msg/small/small.msg",
            "msg/small/sfc_btl.msg",
            "msg/small/sfc_item.msg",
            "msg/small/sfc_mon.msg",
            "msg/small/sfc_tec.msg",
        ]

        def _compile_rel(rel_msg: str) -> int:
            json_path = os.path.join(ai_dir, rel_msg[:-4] + ".json")
            with open(json_path, "r", encoding="utf-8") as f:
                entries = json.load(f)
            orig_bytes = rom.getFileByName(rel_msg)
            font_type = "small" if "small" in rel_msg.lower() else "big"
            return len(build_msg(entries, original_msg_bytes=orig_bytes, font_type=font_type))

        battle_total = sum(_compile_rel(rel) for rel in battle_msgs)
        font_total = 0
        for rel_fnt in ("msg/big/msgcmn.fnt", "msg/small/msgcmn.fnt"):
            ext_fnt = os.path.join("extracted rom", "data", rel_fnt)
            if os.path.isfile(ext_fnt):
                font_total += os.path.getsize(ext_fnt)
            else:
                font_total += len(rom.getFileByName(rel_fnt)) + 1800

        map_msg_names = [
            *(f"cmes{i}.msg" for i in range(6)),
            *(f"kmes{i}.msg" for i in range(3)),
            "mesi0.msg",
            *(f"mesk{i}.msg" for i in range(5)),
            "mess0.msg",
            *(f"mest{i}.msg" for i in range(6)),
            *(f"msg0{i}.msg" for i in range(1, 5)),
            *(f"exms{i}.msg" for i in range(4)),
        ]
        for fname in map_msg_names:
            rel = f"msg/big/{fname}"
            combined = battle_total + font_total + _compile_rel(rel)
            self.assertLessEqual(
                combined,
                195_000,
                f"Classic battle sub-heap budget exceeded for {rel}: {combined:,} > 195,000 B",
            )


if __name__ == "__main__":
    unittest.main()
