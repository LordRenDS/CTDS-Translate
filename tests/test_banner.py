"""Unit and integration tests for NDS ROM banner parsing, editing, and building."""

from __future__ import annotations

import os
import shutil
import struct
import tempfile
import unittest

import ndspy._common
import ndspy.fnt
import ndspy.rom
import pytest
from PIL import Image

from src.core.exceptions import RomError
from src.rom.banner import (
    BANNER_ICON_SIZE,
    BANNER_LANGUAGES_V1,
    BANNER_V1_SIZE,
    build_banner,
    build_banner_bytes,
    decode_banner_icon,
    dump_banner,
    encode_banner_icon,
    format_banner_title,
    parse_banner,
    parse_banner_title,
)
from src.rom_manager import build_rom

pytestmark = pytest.mark.rom

REAL_BANNER_PATH = os.path.join("extracted rom", "banner.bin")


def _make_sample_indexed_icon() -> Image.Image:
    """Create a deterministic 32x32 indexed P icon with 16 colors."""
    img = Image.new("P", (BANNER_ICON_SIZE, BANNER_ICON_SIZE))
    palette: list[int] = []
    for i in range(16):
        palette.extend([i * 16, (15 - i) * 16, (i * 8) % 256])
    palette.extend([0] * (768 - len(palette)))
    img.putpalette(palette)
    pixels = [(x + y) % 16 for y in range(BANNER_ICON_SIZE) for x in range(BANNER_ICON_SIZE)]
    img.putdata(pixels)
    img.info["transparency"] = 0
    return img


class TestBannerModule(unittest.TestCase):
    """Tests for src.rom.banner core functions."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_parse_and_format_banner_title_variants(self) -> None:
        """1-line, 2-line (title+publisher), 3-line (title+subtitle+publisher), Cyrillic, empty."""
        self.assertEqual(
            parse_banner_title(""),
            {"title": "", "subtitle": "", "publisher": ""},
        )
        self.assertEqual(format_banner_title({"title": "", "subtitle": "", "publisher": ""}), "")

        self.assertEqual(
            parse_banner_title("CHRONO TRIGGER"),
            {"title": "CHRONO TRIGGER", "subtitle": "", "publisher": ""},
        )
        self.assertEqual(format_banner_title({"title": "CHRONO TRIGGER"}), "CHRONO TRIGGER")

        self.assertEqual(
            parse_banner_title("CHRONO TRIGGER\nSQUARE ENIX"),
            {"title": "CHRONO TRIGGER", "subtitle": "", "publisher": "SQUARE ENIX"},
        )
        self.assertEqual(
            format_banner_title({"title": "CHRONO TRIGGER", "subtitle": "", "publisher": "SQUARE ENIX"}),
            "CHRONO TRIGGER\nSQUARE ENIX",
        )

        self.assertEqual(
            parse_banner_title("DRAGON QUEST IV\nChapters of the Chosen\nSQUARE ENIX"),
            {
                "title": "DRAGON QUEST IV",
                "subtitle": "Chapters of the Chosen",
                "publisher": "SQUARE ENIX",
            },
        )
        self.assertEqual(
            format_banner_title(
                {
                    "title": "ХРОНО ТРИГГЕР",
                    "subtitle": "Русский перевод",
                    "publisher": "SQUARE ENIX",
                }
            ),
            "ХРОНО ТРИГГЕР\nРусский перевод\nSQUARE ENIX",
        )

        self.assertEqual(
            format_banner_title({"title": "CHRONO TRIGGER", "subtitle": "Русский перевод"}),
            "CHRONO TRIGGER\nРусский перевод",
        )

    def test_format_banner_title_validation_errors(self) -> None:
        """More than 3 lines or >127 UTF-16 code units (>254 bytes) must raise RomError."""
        with self.assertRaises(RomError):
            format_banner_title({"title": "A\nB", "subtitle": "C", "publisher": "D"})

        with self.assertRaises(RomError):
            format_banner_title({"title": "Я" * 128})

        # Boundary: exactly 127 UTF-16 chars is allowed.
        ok = format_banner_title({"title": "Я" * 127})
        self.assertEqual(len(ok.encode("utf-16-le")), 254)

    def test_roundtrip_real_ctds_banner_byte_exact(self) -> None:
        """dump_banner -> build_banner on unmodified CTDS banner.bin must be byte-exact."""
        if not os.path.isfile(REAL_BANNER_PATH):
            self.skipTest(f"Missing real banner: {REAL_BANNER_PATH}")

        with open(REAL_BANNER_PATH, "rb") as f:
            original = f.read()

        dump_dir = os.path.join(self.temp_dir, "banner_dump")
        out_path = os.path.join(self.temp_dir, "banner_rebuilt.bin")

        info = dump_banner(REAL_BANNER_PATH, dump_dir)
        self.assertEqual(info["version"], 1)
        self.assertTrue(os.path.isfile(info["json_path"]))
        self.assertTrue(os.path.isfile(info["icon_path"]))
        self.assertEqual(tuple(info["languages"]), BANNER_LANGUAGES_V1)

        build_info = build_banner(dump_dir, out_path)
        with open(out_path, "rb") as f:
            rebuilt = f.read()

        self.assertEqual(len(rebuilt), BANNER_V1_SIZE)
        self.assertEqual(rebuilt, original)
        self.assertEqual(build_info["crc16"], 0x0F58)

    def test_build_banner_3line_cyrillic_and_crc(self) -> None:
        """3-line Cyrillic title+subtitle+publisher encodes cleanly across 6 langs with valid CRC-16."""
        icon = _make_sample_indexed_icon()
        entry = {
            "title": "ХРОНО ТРИГГЕР",
            "subtitle": "Русский перевод",
            "publisher": "SQUARE ENIX",
        }
        titles = {lang: dict(entry) for lang in BANNER_LANGUAGES_V1}
        raw = build_banner_bytes(titles, icon)

        self.assertEqual(len(raw), BANNER_V1_SIZE)
        version, stored_crc = struct.unpack_from("<HH", raw, 0)
        self.assertEqual(version, 1)
        self.assertEqual(stored_crc, ndspy._common.crc16(raw[0x020:0x840]))

        parsed = parse_banner(raw)
        for lang in BANNER_LANGUAGES_V1:
            self.assertEqual(parsed["titles"][lang], entry)

    def test_icon_rgba_quantization_and_transparency(self) -> None:
        """RGBA icon with >15 opaque colors and transparent border preserves index 0 strictly."""
        img = Image.new("RGBA", (BANNER_ICON_SIZE, BANNER_ICON_SIZE), (0, 0, 0, 0))
        for y in range(1, BANNER_ICON_SIZE - 1):
            for x in range(1, BANNER_ICON_SIZE - 1):
                r = (x * 8) % 256
                g = (y * 8) % 256
                b = ((x + y) * 4) % 256
                img.putpixel((x, y), (r, g, b, 255))

        tile_bytes, pal_bytes = encode_banner_icon(img)
        self.assertEqual(len(tile_bytes), 512)
        self.assertEqual(len(pal_bytes), 32)

        buf = bytearray(BANNER_V1_SIZE)
        buf[0x020:0x220] = tile_bytes
        buf[0x220:0x240] = pal_bytes
        decoded = decode_banner_icon(bytes(buf))
        self.assertEqual(decoded.mode, "P")
        self.assertEqual(decoded.size, (BANNER_ICON_SIZE, BANNER_ICON_SIZE))

        for y in range(BANNER_ICON_SIZE):
            for x in range(BANNER_ICON_SIZE):
                idx = decoded.getpixel((x, y))
                if x == 0 or y == 0 or x == BANNER_ICON_SIZE - 1 or y == BANNER_ICON_SIZE - 1:
                    self.assertEqual(idx, 0, f"Border pixel ({x},{y}) must be transparent index 0")
                else:
                    self.assertGreaterEqual(idx, 1, f"Opaque pixel ({x},{y}) must not map to index 0")
                    self.assertLessEqual(idx, 15)

        wrong_size = Image.new("RGBA", (16, 16), (255, 0, 0, 255))
        with self.assertRaises(RomError):
            encode_banner_icon(wrong_size)

    def test_icon_indexed_p_non_zero_transparency_swap(self) -> None:
        """Indexed P image with transparency=5 swaps index 5 with index 0 on encode."""
        img = Image.new("P", (BANNER_ICON_SIZE, BANNER_ICON_SIZE))
        palette: list[int] = []
        for i in range(16):
            palette.extend([i * 16, i * 8, 255 - i * 16])
        palette.extend([0] * (768 - len(palette)))
        img.putpalette(palette)
        # Fill with index 1, put transparent index 5 at (0, 0) and index 0 at (1, 0)
        img.putdata([1] * (BANNER_ICON_SIZE * BANNER_ICON_SIZE))
        img.putpixel((0, 0), 5)
        img.putpixel((1, 0), 0)
        img.info["transparency"] = 5

        tile_bytes, pal_bytes = encode_banner_icon(img)
        buf = bytearray(BANNER_V1_SIZE)
        buf[0x020:0x220] = tile_bytes
        buf[0x220:0x240] = pal_bytes
        decoded = decode_banner_icon(bytes(buf))
        self.assertEqual(decoded.getpixel((0, 0)), 0)
        self.assertEqual(decoded.getpixel((1, 0)), 5)
        self.assertEqual(decoded.getpixel((2, 0)), 1)

    def test_build_banner_with_rom_manager_integration(self) -> None:
        """Modified banner.bin is embedded into rebuilt .nds by build_rom."""
        extracted_dir = os.path.join(self.temp_dir, "extracted")
        os.makedirs(extracted_dir, exist_ok=True)

        rom = ndspy.rom.NintendoDSRom()
        rom.name = bytearray(b"TEST_ROM\x00\x00\x00\x00")
        rom.idCode = bytearray(b"TEST")
        rom.arm9 = bytearray(b"\x00\x10\xa0\xe3\x1e\xff\x2f\xe1" * 16)
        rom.arm7 = bytearray(b"\x00\x10\xa0\xe3\x1e\xff\x2f\xe1" * 8)
        rom.iconBanner = bytearray(b"\x01\x00" + b"\x00" * 0x83E)
        rom.filenames = ndspy.fnt.Folder(files=["dummy.bin"], firstID=0)
        rom.files = [b"data"]
        base_nds = os.path.join(self.temp_dir, "base.nds")
        rom.saveToFile(base_nds)

        icon_path = os.path.join(self.temp_dir, "icon.png")
        _make_sample_indexed_icon().save(icon_path, format="PNG", transparency=0)

        base_banner = os.path.join(self.temp_dir, "base_banner.bin")
        with open(base_banner, "wb") as f:
            f.write(bytes(rom.iconBanner))

        banner_out = os.path.join(extracted_dir, "banner.bin")
        build_banner(
            None,
            banner_out,
            base_banner_path=base_banner,
            title="ХРОНО ТРИГГЕР",
            subtitle="Русская версия",
            publisher="SQUARE ENIX",
            icon_path=icon_path,
        )
        with open(banner_out, "rb") as f:
            expected_banner = f.read()

        out_nds = os.path.join(self.temp_dir, "out.nds")
        build_rom(extracted_dir, out_nds, base_nds_path=base_nds)

        rebuilt = ndspy.rom.NintendoDSRom.fromFile(out_nds)
        self.assertEqual(bytes(rebuilt.iconBanner), expected_banner)

    def test_cli_dump_and_build_banner_roundtrip(self) -> None:
        """CLI dump-banner, build-banner, and insert-banner roundtrip cleanly."""
        from src.cli import main

        src_banner = os.path.join(self.temp_dir, "src_banner.bin")
        icon = _make_sample_indexed_icon()
        entry = {"title": "CHRONO TRIGGER", "subtitle": "", "publisher": "SQUARE ENIX"}
        raw = build_banner_bytes({lang: dict(entry) for lang in BANNER_LANGUAGES_V1}, icon)
        with open(src_banner, "wb") as f:
            f.write(raw)

        banner_dir = os.path.join(self.temp_dir, "banner_assets")
        rebuilt1 = os.path.join(self.temp_dir, "rebuilt1.bin")
        rebuilt2 = os.path.join(self.temp_dir, "rebuilt2.bin")

        self.assertEqual(main(["dump-banner", "--banner", src_banner, "--out", banner_dir]), 0)
        self.assertEqual(main(["build-banner", "--banner-dir", banner_dir, "--out", rebuilt1]), 0)
        self.assertEqual(main(["insert-banner", "--banner-dir", banner_dir, "--out", rebuilt2]), 0)

        with open(rebuilt1, "rb") as f:
            data1 = f.read()
        with open(rebuilt2, "rb") as f:
            data2 = f.read()

        self.assertEqual(data1, raw)
        self.assertEqual(data2, raw)

    def test_cli_build_banner_quick_overrides(self) -> None:
        """CLI --title/--subtitle/--publisher/--lang updates only the targeted language."""
        from src.cli import main

        src_banner = os.path.join(self.temp_dir, "src_banner.bin")
        icon = _make_sample_indexed_icon()
        orig_entry = {"title": "CHRONO TRIGGER", "subtitle": "", "publisher": "SQUARE ENIX"}
        raw = build_banner_bytes({lang: dict(orig_entry) for lang in BANNER_LANGUAGES_V1}, icon)
        with open(src_banner, "wb") as f:
            f.write(raw)

        banner_dir = os.path.join(self.temp_dir, "banner_assets")
        out_banner = os.path.join(self.temp_dir, "out_banner.bin")

        self.assertEqual(main(["dump-banner", "--banner", src_banner, "--out", banner_dir]), 0)
        self.assertEqual(
            main(
                [
                    "build-banner",
                    "--banner-dir",
                    banner_dir,
                    "--out",
                    out_banner,
                    "--title",
                    "CHRONO TRIGGER",
                    "--subtitle",
                    "Русский перевод",
                    "--publisher",
                    "SQUARE ENIX",
                    "--lang",
                    "en",
                ]
            ),
            0,
        )

        with open(out_banner, "rb") as f:
            parsed = parse_banner(f.read())

        self.assertEqual(
            parsed["titles"]["en"],
            {
                "title": "CHRONO TRIGGER",
                "subtitle": "Русский перевод",
                "publisher": "SQUARE ENIX",
            },
        )
        self.assertEqual(parsed["titles"]["ja"], orig_entry)

