"""Unit tests for the Chrono Trigger DS Russian Name Entry patcher."""

from __future__ import annotations

import struct
from pathlib import Path

import ndspy.rom
import pytest
from PIL import Image

from src.core.exceptions import RomError

pytestmark = pytest.mark.rom

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_ROM = REPO_ROOT / "rom" / "Chrono Trigger (Europe) (En,Fr).nds"


def _load_clean_overlay12() -> bytearray:
    rom = ndspy.rom.NintendoDSRom.fromFile(str(BASE_ROM))
    return bytearray(rom.loadArm9Overlays([12])[12].data)


def _load_clean_arm9_section0() -> bytearray:
    rom = ndspy.rom.NintendoDSRom.fromFile(str(BASE_ROM))
    return bytearray(rom.loadArm9().sections[0].data)


def test_encode_name_entry_text_cyrillic_digits_symbols() -> None:
    from src.rom.name_entry_patcher import encode_name_entry_text

    assert encode_name_entry_text("А") == bytes([0x82, 0x9F])
    assert encode_name_entry_text("Ё") == bytes([0x82, 0xA5])
    assert encode_name_entry_text("Я") == bytes([0x82, 0xBF])
    assert encode_name_entry_text("а") == bytes([0x82, 0xC0])
    assert encode_name_entry_text("ё") == bytes([0x82, 0xC6])
    assert encode_name_entry_text("я") == bytes([0x82, 0xE0])
    assert encode_name_entry_text("0") == bytes([0x82, 0x4F])
    assert encode_name_entry_text("9") == bytes([0x82, 0x58])
    assert encode_name_entry_text("A") == bytes([0x82, 0x60])
    assert encode_name_entry_text("z") == bytes([0x82, 0x9A])
    assert encode_name_entry_text("-!?/&'. ") == bytes.fromhex(
        "815d81498148815e8195814581448140"
    )
    assert len(encode_name_entry_text("Кроно")) == 10
    assert len(encode_name_entry_text("Надя")) == 8

    with pytest.raises(ValueError, match="Unsupported character"):
        encode_name_entry_text("Ж@")


def test_patch_overlay12_bytes_applies_and_is_idempotent() -> None:
    from src.rom.name_entry_patcher import (
        OVERLAY12_DEFAULT_BUTTON_SLOTS,
        OVERLAY12_DUP_CHECK_SLOTS,
        OVERLAY12_LOWER_ROW_OFFSETS,
        OVERLAY12_MARLE_ROYAL_OFFSET,
        OVERLAY12_UPPER_ROW_OFFSETS,
        RUSSIAN_LOWER_ROWS,
        RUSSIAN_UPPER_ROWS,
        encode_name_entry_text,
        patch_overlay12_bytes,
    )

    clean = _load_clean_overlay12()
    patched = patch_overlay12_bytes(clean)

    # 1. FUN_021242d8 toggle + tab bases
    expected_toggle = struct.pack(
        "<6I",
        0xE3A02001,
        0xE1C12CB6,
        0xE3A02002,
        0xE5C02CC8,
        0xE3A02004,
        0xE5C02CC9,
    )
    assert patched[0x2C38:0x2C50] == expected_toggle

    # 2. FUN_02124478 6-page init wiring
    for off, word in [
        (0x2DB0, 0xE1A00000),
        (0x2DCC, 0xEB000865),
        (0x2DD8, 0xEB00088E),
        (0x2DE4, 0xEB0008B7),
        (0x2DF0, 0xEB0008B4),
    ]:
        assert struct.unpack_from("<I", patched, off)[0] == word

    # 3. Russian keyboard rows (10 x 20B + trailing NUL)
    for off, row in zip(OVERLAY12_UPPER_ROW_OFFSETS, RUSSIAN_UPPER_ROWS, strict=True):
        enc = encode_name_entry_text(row)
        assert len(enc) == 20
        assert patched[off : off + 20] == enc
        assert patched[off + 20] == 0

    for off, row in zip(OVERLAY12_LOWER_ROW_OFFSETS, RUSSIAN_LOWER_ROWS, strict=True):
        enc = encode_name_entry_text(row)
        assert len(enc) == 20
        assert patched[off : off + 20] == enc
        assert patched[off + 20] == 0

    # 4. Reset/Default button strings
    for off, _orig_en, ru_name, slot_len in OVERLAY12_DEFAULT_BUTTON_SLOTS:
        enc = encode_name_entry_text(ru_name)
        assert len(enc) == slot_len
        assert patched[off : off + slot_len] == enc
        assert patched[off + slot_len] == 0

    # 5. Duplicate-name check table (8 x 16B null-padded)
    for off, _orig_en, ru_name in OVERLAY12_DUP_CHECK_SLOTS:
        enc = encode_name_entry_text(ru_name)
        assert patched[off : off + 16] == enc.ljust(16, b"\x00")

    # 6. Marle royal name slot (20B null-padded)
    assert patched[OVERLAY12_MARLE_ROYAL_OFFSET : OVERLAY12_MARLE_ROYAL_OFFSET + 20] == (
        encode_name_entry_text("Надя").ljust(20, b"\x00")
    )

    # 7. Idempotency
    patched_twice = patch_overlay12_bytes(patched)
    assert patched_twice == patched


def test_patch_overlay12_bytes_rejects_corrupted_binary() -> None:
    from src.rom.name_entry_patcher import patch_overlay12_bytes

    clean = _load_clean_overlay12()
    clean[0x2C38:0x2C3C] = b"\xde\xad\xbe\xef"
    with pytest.raises(RomError, match="overlay9_0012"):
        patch_overlay12_bytes(clean)


def test_patch_arm9_section0_bytes_applies_and_is_idempotent() -> None:
    from src.rom.name_entry_patcher import (
        ARM9_DEFAULT_NAME_SLOTS,
        encode_name_entry_text,
        patch_arm9_section0_bytes,
    )

    rom = ndspy.rom.NintendoDSRom.fromFile(str(BASE_ROM))
    arm9 = rom.loadArm9()
    orig_sec0 = bytearray(arm9.sections[0].data)
    patched_sec0 = patch_arm9_section0_bytes(orig_sec0)

    for off, _orig_en, ru_name in ARM9_DEFAULT_NAME_SLOTS:
        enc = encode_name_entry_text(ru_name)
        assert patched_sec0[off : off + 16] == enc.ljust(16, b"\x00")

    # Idempotency
    assert patch_arm9_section0_bytes(patched_sec0) == patched_sec0

    # Lossless ndspy BLZ recompression roundtrip (compStaticEnd at codeSettingsOffs+0x14 updates with size)
    arm9.sections[0].data = patched_sec0
    compressed = arm9.save(compress=True)
    rom2 = ndspy.rom.NintendoDSRom.fromFile(str(BASE_ROM))
    rom2.arm9 = bytearray(compressed)
    reloaded = bytes(rom2.loadArm9().sections[0].data)
    assert len(reloaded) == len(patched_sec0)
    cs_end_off = arm9.codeSettingsOffs + 0x14
    diffs = [
        i
        for i in range(len(reloaded))
        if reloaded[i] != patched_sec0[i] and not (cs_end_off <= i < cs_end_off + 4)
    ]
    assert diffs == []

    # Rejects unexpected data
    corrupted = bytearray(orig_sec0)
    corrupted[0x552B8:0x552BC] = b"\xca\xfe\xba\xbe"
    with pytest.raises(RomError, match="arm9"):
        patch_arm9_section0_bytes(corrupted)


def test_obj_moji_name_sprite_has_cyrillic_toggle() -> None:
    orig_path = REPO_ROOT / "extracted image" / "menu" / "obj" / "obj_moji_name.png"
    dst_path = REPO_ROOT / "translated image" / "menu" / "obj" / "obj_moji_name.png"
    assert dst_path.is_file()

    orig = Image.open(orig_path)
    dst = Image.open(dst_path)

    assert dst.mode == "P"
    assert dst.size == orig.size
    assert dst.getpalette()[:48] == orig.getpalette()[:48]

    # Verify CellAnime1 (32..63, 8..39) matches CellAnime2 (72..103, 8..23) shifted by (+1, +8)
    for y in range(8, 40):
        for x in range(32, 64):
            rel_x = x - 32
            rel_y = y - 8
            src_x = 72 + (rel_x - 1)
            src_y = 8 + (rel_y - 8)
            if 72 <= src_x < 104 and 8 <= src_y < 24:
                expected = orig.getpixel((src_x, src_y))
            else:
                expected = 0
            assert dst.getpixel((x, y)) == expected, f"Mismatch at ({x}, {y})"


def test_cli_patch_name_entry_command(tmp_path: Path) -> None:
    from src.cli import main as cli_main

    ext_dir = tmp_path / "extracted"
    ov_dir = ext_dir / "overlays"
    ov_dir.mkdir(parents=True)

    rom = ndspy.rom.NintendoDSRom.fromFile(str(BASE_ROM))
    (ov_dir / "overlay9_0012.bin").write_bytes(rom.loadArm9Overlays([12])[12].data)
    (ext_dir / "arm9.bin").write_bytes(rom.arm9)

    rc = cli_main(
        ["patch-name-entry", "--extracted", str(ext_dir), "--base", str(BASE_ROM)]
    )
    assert rc == 0

    # Re-run to confirm CLI idempotency
    rc2 = cli_main(
        ["patch-name-entry", "--extracted", str(ext_dir), "--base", str(BASE_ROM)]
    )
    assert rc2 == 0
