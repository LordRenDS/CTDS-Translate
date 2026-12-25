"""Idempotent binary patcher for Russian Name Entry keyboard and default character names.

Patches:
- ``overlay9_0012.bin``: enables native 6-page cNameEntry mode (3 tabs × 2 sub-pages),
  writes Russian uppercase/lowercase 5×10 keyboard rows into the unused Hiragana buffers,
  localizes Reset/Default button strings, duplicate-name check table, and Marle's royal
  name slot (``Надя``).
- ``arm9.bin`` section 0: localizes the 10 initial New Game character name slots.
"""

from __future__ import annotations

import os
import struct
from pathlib import Path
from typing import Any

import ndspy.rom

from src.core.exceptions import RomError

__all__ = [
    "ARM9_DEFAULT_NAME_SLOTS",
    "CYRILLIC_NAME_ALPHABET",
    "OVERLAY12_DEFAULT_BUTTON_SLOTS",
    "OVERLAY12_DUP_CHECK_SLOTS",
    "OVERLAY12_LOWER_ROW_OFFSETS",
    "OVERLAY12_MARLE_ROYAL_OFFSET",
    "OVERLAY12_UPPER_ROW_OFFSETS",
    "RUSSIAN_DEFAULT_NAMES",
    "RUSSIAN_LOWER_ROWS",
    "RUSSIAN_UPPER_ROWS",
    "encode_name_entry_text",
    "patch_arm9_section0_bytes",
    "patch_name_entry_binaries",
    "patch_overlay12_bytes",
]

CYRILLIC_NAME_ALPHABET: str = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя"

RUSSIAN_UPPER_ROWS: tuple[str, ...] = (
    "АБВГДЕЁЖЗИ",
    "ЙКЛМНОПРСТ",
    "УФХЦЧШЩЪЫЬ",
    "ЭЮЯ-!?/&'.",
    "0123456789",
)

RUSSIAN_LOWER_ROWS: tuple[str, ...] = (
    "абвгдеёжзи",
    "йклмнопрст",
    "уфхцчшщъыь",
    "эюя-!?/&'.",
    "0123456789",
)

RUSSIAN_DEFAULT_NAMES: dict[str, str] = {
    "Crono": "Кроно",
    "Marle": "Марле",
    "Lucca": "Лукка",
    "Robo": "Робо",
    "Frog": "Фрог",
    "Ayla": "Эйла",
    "Magus": "Магус",
    "Epoch": "Эпоха",
    "Nadia": "Надя",
}

_SYMBOL_TO_SJIS: dict[str, int] = {
    "-": 0x815D,
    "!": 0x8149,
    "?": 0x8148,
    "/": 0x815E,
    "&": 0x8195,
    "'": 0x8145,
    ".": 0x8144,
    " ": 0x8140,
}

# overlay9_0012.bin ARM32 patch sites (offset relative to overlay start, RAM base = 0x021216E0)
_OV12_TOGGLE_OFFSET = 0x2C38
_OV12_TOGGLE_ORIG = struct.pack(
    "<6I",
    0xE5C02CC6,
    0xE5C02CC7,
    0xE3A02001,
    0xE5C02CC8,
    0xE3A02002,
    0xE5C02CC9,
)
_OV12_TOGGLE_PATCHED = struct.pack(
    "<6I",
    0xE3A02001,  # mov  r2, #1
    0xE1C12CB6,  # strh r2, [r1, #0xc6]   (+0x1cc6 = 1, +0x1cc7 = 0)
    0xE3A02002,  # mov  r2, #2
    0xE5C02CC8,  # strb r2, [r0, #0xcc8]  (+0x1cc8 = 2)
    0xE3A02004,  # mov  r2, #4
    0xE5C02CC9,  # strb r2, [r0, #0xcc9]  (+0x1cc9 = 4)
)

_OV12_PAGE_INIT_PATCHES: tuple[tuple[int, int, int], ...] = (
    (0x2DB0, 0x1A000010, 0xE1A00000),  # bne 0x21244d8 -> nop
    (0x2DCC, 0xEB0007D9, 0xEB000865),  # bl  0x2126418 -> bl 0x2126648 (page 2: ABC)
    (0x2DD8, 0xEB0007F9, 0xEB00088E),  # bl  0x21264a4 -> bl 0x21266f8 (page 3: abc)
    (0x2DE4, 0xEB000819, 0xEB0008B7),  # bl  0x2126530 -> bl 0x21267a8 (page 4: Accented)
    (0x2DF0, 0xEB000839, 0xEB0008B4),  # bl  0x21265bc -> bl 0x21267a8 (page 5: Accented)
)

OVERLAY12_UPPER_ROW_OFFSETS: tuple[int, ...] = (
    0x354A4,
    0x354B9,
    0x354CE,
    0x354E3,
    0x354F8,
)

OVERLAY12_LOWER_ROW_OFFSETS: tuple[int, ...] = (
    0x3550D,
    0x35522,
    0x35537,
    0x3554C,
    0x35561,
)

# (offset, original_en_name, russian_name, byte_length_without_nul)
OVERLAY12_DEFAULT_BUTTON_SLOTS: tuple[tuple[int, str, str, int], ...] = (
    (0x35362, "Crono", "Кроно", 10),
    (0x3531D, "Marle", "Марле", 10),
    (0x35328, "Lucca", "Лукка", 10),
    (0x3536D, "Robo", "Робо", 8),
    (0x35376, "Frog", "Фрог", 8),
    (0x35345, "Ayla", "Эйла", 8),
    (0x3534E, "Magus", "Магус", 10),
    (0x3537F, "Epoch", "Эпоха", 10),
)

# (offset, original_en_name, russian_name) — 16-byte null-padded slots
OVERLAY12_DUP_CHECK_SLOTS: tuple[tuple[int, str, str], ...] = (
    (0x32F40, "Crono", "Кроно"),
    (0x32F50, "Marle", "Марле"),
    (0x32F60, "Lucca", "Лукка"),
    (0x32F70, "Robo", "Робо"),
    (0x32F80, "Frog", "Фрог"),
    (0x32F90, "Ayla", "Эйла"),
    (0x32FA0, "Magus", "Магус"),
    (0x32FB0, "Epoch", "Эпоха"),
)

OVERLAY12_MARLE_ROYAL_OFFSET = 0x32A30

# arm9 section 0 default names — 16-byte null-padded slots
ARM9_DEFAULT_NAME_SLOTS: tuple[tuple[int, str, str], ...] = (
    (0x552B8, "Crono", "Кроно"),
    (0x552C8, "Marle", "Марле"),
    (0x552D8, "Lucca", "Лукка"),
    (0x552E8, "Robo", "Робо"),
    (0x552F8, "Frog", "Фрог"),
    (0x55308, "Ayla", "Эйла"),
    (0x55318, "Magus", "Магус"),
    (0x55328, "Epoch", "Эпоха"),
    (0x55338, "Crono", "Кроно"),
    (0x55348, "Nadia", "Надя"),
)


def encode_name_entry_text(text: str) -> bytes:
    """Encodes text into 2-byte big-endian Shift-JIS codes used by the CTDS name entry engine."""
    out = bytearray()
    for ch in text:
        idx = CYRILLIC_NAME_ALPHABET.find(ch)
        if idx != -1:
            code = 0x829F + idx
        elif "0" <= ch <= "9":
            code = 0x824F + (ord(ch) - ord("0"))
        elif "A" <= ch <= "Z":
            code = 0x8260 + (ord(ch) - ord("A"))
        elif "a" <= ch <= "z":
            code = 0x8281 + (ord(ch) - ord("a"))
        elif ch in _SYMBOL_TO_SJIS:
            code = _SYMBOL_TO_SJIS[ch]
        else:
            raise ValueError(f"Unsupported character {ch!r} in name entry text {text!r}")
        out.append((code >> 8) & 0xFF)
        out.append(code & 0xFF)
    return bytes(out)


def _apply_checked_patch(
    buf: bytearray,
    offset: int,
    orig: bytes,
    patched: bytes,
    label: str,
) -> None:
    """Writes ``patched`` at ``offset`` if current bytes match ``orig`` or ``patched``."""
    length = len(patched)
    if len(orig) != length:
        raise RomError(f"{label}: patch length mismatch ({len(orig)} != {length})")
    if offset < 0 or offset + length > len(buf):
        raise RomError(f"{label}: offset 0x{offset:X} out of bounds for buffer size 0x{len(buf):X}")
    current = bytes(buf[offset : offset + length])
    if current == orig or current == patched:
        buf[offset : offset + length] = patched
        return
    raise RomError(
        f"{label}: unexpected bytes at 0x{offset:X} (got {current.hex()}, "
        f"expected orig {orig.hex()} or patched {patched.hex()})"
    )


def patch_overlay12_bytes(data: bytes | bytearray) -> bytearray:
    """Patches ``overlay9_0012.bin`` for Russian 6-page keyboard and Russian default names.

    Idempotent: safely re-applies on an already patched overlay. Raises ``RomError``
    if unexpected binary contents are found at any patch site.
    """
    buf = bytearray(data)

    # 1. FUN_021242d8: enable case toggle button (+0x1cc6 = 1) and {0, 2, 4} tab bases
    _apply_checked_patch(
        buf,
        _OV12_TOGGLE_OFFSET,
        _OV12_TOGGLE_ORIG,
        _OV12_TOGGLE_PATCHED,
        "overlay9_0012 FUN_021242d8 toggle",
    )

    # 2. FUN_02124478: route EN/FR branch through 6-page init
    for off, orig_word, patched_word in _OV12_PAGE_INIT_PATCHES:
        _apply_checked_patch(
            buf,
            off,
            struct.pack("<I", orig_word),
            struct.pack("<I", patched_word),
            f"overlay9_0012 FUN_02124478 @0x{off:X}",
        )

    # 3. Russian keyboard rows (keep trailing NUL byte intact)
    for offsets, rows, page_label in [
        (OVERLAY12_UPPER_ROW_OFFSETS, RUSSIAN_UPPER_ROWS, "upper"),
        (OVERLAY12_LOWER_ROW_OFFSETS, RUSSIAN_LOWER_ROWS, "lower"),
    ]:
        for off, row in zip(offsets, rows, strict=True):
            enc = encode_name_entry_text(row)
            if len(enc) != 20:
                raise RomError(f"overlay9_0012 {page_label} row must encode to 20 bytes, got {len(enc)}")
            if off + 21 > len(buf) or buf[off + 20] != 0:
                raise RomError(f"overlay9_0012 {page_label} row missing trailing NUL at 0x{off + 20:X}")
            buf[off : off + 20] = enc

    # 4. Reset/Default button strings (exact-length null-terminated strings)
    for off, orig_en, ru_name, slot_len in OVERLAY12_DEFAULT_BUTTON_SLOTS:
        orig_enc = encode_name_entry_text(orig_en)
        ru_enc = encode_name_entry_text(ru_name)
        if len(orig_enc) != slot_len or len(ru_enc) != slot_len:
            raise RomError(f"overlay9_0012 default button {orig_en!r} length mismatch")
        if off + slot_len + 1 > len(buf) or buf[off + slot_len] != 0:
            raise RomError(f"overlay9_0012 default button {orig_en!r} missing trailing NUL")
        _apply_checked_patch(
            buf,
            off,
            orig_enc,
            ru_enc,
            f"overlay9_0012 default button {orig_en}",
        )

    # 5. Duplicate-name check table (8 × 16-byte null-padded slots)
    for off, orig_en, ru_name in OVERLAY12_DUP_CHECK_SLOTS:
        orig_slot = encode_name_entry_text(orig_en).ljust(16, b"\x00")
        ru_slot = encode_name_entry_text(ru_name).ljust(16, b"\x00")
        _apply_checked_patch(
            buf,
            off,
            orig_slot,
            ru_slot,
            f"overlay9_0012 dup-check {orig_en}",
        )

    # 6. Marle royal name slot (20-byte null-padded slot)
    orig_nadia = encode_name_entry_text("Nadia").ljust(20, b"\x00")
    ru_nadia = encode_name_entry_text("Надя").ljust(20, b"\x00")
    _apply_checked_patch(
        buf,
        OVERLAY12_MARLE_ROYAL_OFFSET,
        orig_nadia,
        ru_nadia,
        "overlay9_0012 Marle royal name Nadia",
    )

    return buf


def patch_arm9_section0_bytes(data: bytes | bytearray) -> bytearray:
    """Patches the 10 default character name slots in ARM9 section 0.

    Idempotent: safely re-applies on an already patched binary. Raises ``RomError``
    if unexpected binary contents are found at any slot.
    """
    buf = bytearray(data)
    for off, orig_en, ru_name in ARM9_DEFAULT_NAME_SLOTS:
        orig_slot = encode_name_entry_text(orig_en).ljust(16, b"\x00")
        ru_slot = encode_name_entry_text(ru_name).ljust(16, b"\x00")
        _apply_checked_patch(
            buf,
            off,
            orig_slot,
            ru_slot,
            f"arm9 default name {orig_en} @0x{off:X}",
        )
    return buf


def patch_name_entry_binaries(
    extracted_dir: str | os.PathLike[str],
    base_nds_path: str | os.PathLike[str],
) -> dict[str, Any]:
    """Patches ``overlay9_0012.bin`` and ``arm9.bin`` inside ``extracted_dir``.

    Also updates ``extracted_dir/arm9_dec.bin`` if it exists so static analysis
    copies stay synchronized.
    """
    ext = Path(extracted_dir)
    base = Path(base_nds_path)

    if not ext.is_dir():
        raise RomError(f"Extracted directory not found: {ext}")
    if not base.is_file():
        raise RomError(f"Base ROM file not found: {base}")

    ov12_path = ext / "overlays" / "overlay9_0012.bin"
    if not ov12_path.is_file():
        raise RomError(f"overlay9_0012.bin not found: {ov12_path}")

    ov12_patched = patch_overlay12_bytes(ov12_path.read_bytes())
    ov12_path.write_bytes(ov12_patched)

    rom = ndspy.rom.NintendoDSRom.fromFile(str(base))
    arm9_path = ext / "arm9.bin"
    if arm9_path.is_file():
        rom.arm9 = bytearray(arm9_path.read_bytes())

    arm9 = rom.loadArm9()
    patched_sec0 = patch_arm9_section0_bytes(arm9.sections[0].data)
    arm9.sections[0].data = patched_sec0
    compressed = arm9.save(compress=True)

    # Verify lossless reload before writing back (ndspy updates compStaticEnd at codeSettingsOffs + 0x14)
    verify_rom = ndspy.rom.NintendoDSRom.fromFile(str(base))
    verify_rom.arm9 = bytearray(compressed)
    reloaded = bytes(verify_rom.loadArm9().sections[0].data)
    if len(reloaded) != len(patched_sec0):
        raise RomError(
            f"arm9 BLZ recompression size mismatch ({len(reloaded)} != {len(patched_sec0)})"
        )
    cs_end_off = arm9.codeSettingsOffs + 0x14 if arm9.codeSettingsOffs is not None else -1
    diffs = [
        i
        for i in range(len(reloaded))
        if reloaded[i] != patched_sec0[i] and not (cs_end_off <= i < cs_end_off + 4)
    ]
    if diffs:
        raise RomError(f"arm9 BLZ recompression roundtrip diff at 0x{diffs[0]:X}")

    arm9_path.write_bytes(compressed)

    arm9_dec_path = ext / "arm9_dec.bin"
    if arm9_dec_path.is_file():
        arm9_dec_path.write_bytes(patch_arm9_section0_bytes(arm9_dec_path.read_bytes()))

    return {
        "overlay12_patched": True,
        "arm9_patched": True,
        "arm9_compressed_size": len(compressed),
    }
