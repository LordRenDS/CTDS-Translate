"""Unit tests for the Font Engine (src/font_engine.py)."""

import json
import os
import shutil
import tempfile
import unittest
import ndspy.rom
from src.font_engine import (
    dump_fnt_to_png_and_json,
    build_fnt_from_png_and_json,
    dump_fnt,
    build_fnt,
    inject_cyrillic_into_fnt,
    inject_cyrillic_font,
    dump_all_fonts,
    build_all_fonts,
    load_cyrillic_glyphs_from_assets,
    GRID_COLOR_CELL,
    GRID_COLOR_WIDTH,
)
import pytest

pytestmark = pytest.mark.font

ORIGINAL_ROM = os.path.join("rom", "Chrono Trigger (Europe) (En,Fr).nds")


class TestFontEngine(unittest.TestCase):
    """Test suite for .fnt parsing, 2bpp PNG sheet extraction, bit-exact rebuilding, and Cyrillic font injection."""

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

    def test_font_roundtrip_big(self):
        """Verify 1:1 bit-exact roundtrip on msg/big/msgcmn.fnt."""
        orig_bytes = self._get_rom_file("msg/big/msgcmn.fnt")

        png_path = os.path.join(self.temp_dir, "msgcmn_big.png")
        json_path = os.path.join(self.temp_dir, "msgcmn_big.json")

        dump_fnt_to_png_and_json(orig_bytes, png_path, json_path)
        self.assertTrue(os.path.isfile(png_path))
        self.assertTrue(os.path.isfile(json_path))

        with open(json_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        self.assertEqual(meta["magic"], "FONT")
        self.assertEqual(meta["default_width"], 10)
        self.assertEqual(meta["glyph_count"], 366)
        self.assertEqual(len(meta["glyphs"]), 366)

        rebuilt_bytes = build_fnt_from_png_and_json(png_path, json_path)
        self.assertEqual(len(rebuilt_bytes), len(orig_bytes))
        self.assertEqual(rebuilt_bytes, orig_bytes)

        # Verify pixel rasterization of '@' (glyph 356) and 'A' (glyph 39)
        from PIL import Image
        img = Image.open(png_path)
        cell_w = meta["cell_width"]
        cell_h = meta["cell_height"]
        cols = meta["grid_columns"]

        # Glyph 356 '@': row 1 should have pixels [0, 0, 1, 1, 1, 3, 0, 0] (LSB-first order)
        g356_x = (356 % cols) * cell_w
        g356_y = (356 // cols) * cell_h
        row1_pixels = [img.getpixel((g356_x + c, g356_y + 1)) for c in range(8)]
        self.assertEqual(row1_pixels, [0, 0, 1, 1, 1, 3, 0, 0])

    def test_font_roundtrip_small(self):
        """Verify 1:1 bit-exact roundtrip on msg/small/msgcmn.fnt."""
        orig_bytes = self._get_rom_file("msg/small/msgcmn.fnt")

        png_path = os.path.join(self.temp_dir, "msgcmn_small.png")
        json_path = os.path.join(self.temp_dir, "msgcmn_small.json")

        dump_fnt(orig_bytes, png_path, json_path)
        self.assertTrue(os.path.isfile(png_path))
        self.assertTrue(os.path.isfile(json_path))

        with open(json_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        self.assertEqual(meta["magic"], "FONT")
        self.assertEqual(meta["default_width"], 8)
        self.assertEqual(meta["glyph_count"], 359)
        self.assertEqual(len(meta["glyphs"]), 359)

        rebuilt_bytes = build_fnt(png_path, json_path)
        self.assertEqual(len(rebuilt_bytes), len(orig_bytes))
        self.assertEqual(rebuilt_bytes, orig_bytes)

    def test_inject_cyrillic_big_font(self):
        """Verify extending big font with 66 Cyrillic glyphs at base 450 with 0x10C offset table."""
        orig_bytes = self._get_rom_file("msg/big/msgcmn.fnt")
        injected_bytes = inject_cyrillic_into_fnt(orig_bytes)

        self.assertNotEqual(injected_bytes, orig_bytes)
        self.assertEqual(injected_bytes[4:8], b"FONT")

        png_path = os.path.join(self.temp_dir, "injected_big.png")
        json_path = os.path.join(self.temp_dir, "injected_big.json")

        dump_fnt(injected_bytes, png_path, json_path)
        with open(json_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        self.assertEqual(meta["glyph_count"], 516)
        self.assertEqual(len(meta["glyphs"]), 516)
        self.assertEqual(len(meta["char_map"]), 127)

        # Verify Cyrillic glyphs are present at indices 450..515
        glyphs = meta["glyphs"]
        for g_idx in range(450, 516):
            self.assertGreater(glyphs[g_idx]["width"], 0)
            self.assertGreater(glyphs[g_idx]["offset"], 0)
            self.assertGreaterEqual(glyphs[g_idx]["offset"], 0x91C)

        # Verify bit-exact roundtrip on injected font
        rebuilt_injected = build_fnt(png_path, json_path)
        self.assertEqual(rebuilt_injected, injected_bytes)

    def test_inject_cyrillic_small_font(self):
        """Verify extending small font with 66 Cyrillic glyphs at base 450 with 0x10C offset table."""
        orig_bytes = self._get_rom_file("msg/small/msgcmn.fnt")
        injected_bytes = inject_cyrillic_font(orig_bytes)

        self.assertNotEqual(injected_bytes, orig_bytes)
        self.assertEqual(injected_bytes[4:8], b"FONT")

        png_path = os.path.join(self.temp_dir, "injected_small.png")
        json_path = os.path.join(self.temp_dir, "injected_small.json")

        dump_fnt(injected_bytes, png_path, json_path)
        with open(json_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        self.assertEqual(meta["glyph_count"], 516)
        self.assertEqual(len(meta["char_map"]), 127)

        glyphs = meta["glyphs"]
        for g_idx in range(450, 516):
            self.assertGreater(glyphs[g_idx]["width"], 0)
            self.assertGreater(glyphs[g_idx]["offset"], 0)
            self.assertGreaterEqual(glyphs[g_idx]["offset"], 0x91C)

        rebuilt_injected = build_fnt(png_path, json_path)
        self.assertEqual(rebuilt_injected, injected_bytes)

    def test_dump_and_build_all_fonts_filesystem(self):
        """Verify batch font dumping and rebuilding across directories."""
        data_dir = os.path.join(self.temp_dir, "data")
        big_dir = os.path.join(data_dir, "msg", "big")
        small_dir = os.path.join(data_dir, "msg", "small")
        os.makedirs(big_dir, exist_ok=True)
        os.makedirs(small_dir, exist_ok=True)

        big_fnt = self._get_rom_file("msg/big/msgcmn.fnt")
        small_fnt = self._get_rom_file("msg/small/msgcmn.fnt")

        with open(os.path.join(big_dir, "msgcmn.fnt"), "wb") as f:
            f.write(big_fnt)
        with open(os.path.join(small_dir, "msgcmn.fnt"), "wb") as f:
            f.write(small_fnt)

        out_dir = os.path.join(self.temp_dir, "fonts_out")
        dumped_count = dump_all_fonts(data_dir, out_dir)
        self.assertEqual(dumped_count, 2)

        target_dir = os.path.join(self.temp_dir, "target_data")
        built_count = build_all_fonts(out_dir, target_dir)
        self.assertEqual(built_count, 2)

        with open(os.path.join(target_dir, "msg", "big", "msgcmn.fnt"), "rb") as f:
            rebuilt_big = f.read()
        with open(os.path.join(target_dir, "msg", "small", "msgcmn.fnt"), "rb") as f:
            rebuilt_small = f.read()

        self.assertEqual(rebuilt_big, big_fnt)
        self.assertEqual(rebuilt_small, small_fnt)

    def test_invalid_fnt_raises(self):
        """Verify corrupted or invalid binary raises ValueError."""
        with self.assertRaises(ValueError):
            dump_fnt_to_png_and_json(b"\x00\x00\x00\x00INVALID", "out.png", "out.json")

    def test_grid_modes(self):
        """Verify grid_mode options 'both', 'cells', 'none' and error handling."""
        orig_bytes = self._get_rom_file("msg/big/msgcmn.fnt")

        # 1. grid_mode='none'
        png_none = os.path.join(self.temp_dir, "none.png")
        json_none = os.path.join(self.temp_dir, "none.json")
        dump_fnt_to_png_and_json(orig_bytes, png_none, json_none, grid_mode="none")
        from PIL import Image
        img_none = Image.open(png_none)
        colors_none = {c[1] for c in img_none.getcolors(256)}
        self.assertNotIn(GRID_COLOR_CELL, colors_none)
        self.assertNotIn(GRID_COLOR_WIDTH, colors_none)

        # 2. grid_mode='cells'
        png_cells = os.path.join(self.temp_dir, "cells.png")
        json_cells = os.path.join(self.temp_dir, "cells.json")
        dump_fnt_to_png_and_json(orig_bytes, png_cells, json_cells, grid_mode="cells")
        img_cells = Image.open(png_cells)
        colors_cells = {c[1] for c in img_cells.getcolors(256)}
        self.assertIn(GRID_COLOR_CELL, colors_cells)
        self.assertNotIn(GRID_COLOR_WIDTH, colors_cells)

        # 3. grid_mode='both' (default)
        png_both = os.path.join(self.temp_dir, "both.png")
        json_both = os.path.join(self.temp_dir, "both.json")
        dump_fnt_to_png_and_json(orig_bytes, png_both, json_both, grid_mode="both")
        img_both = Image.open(png_both)
        colors_both = {c[1] for c in img_both.getcolors(256)}
        self.assertIn(GRID_COLOR_CELL, colors_both)
        self.assertIn(GRID_COLOR_WIDTH, colors_both)

        # 4. Invalid grid_mode raises ValueError
        with self.assertRaises(ValueError):
            dump_fnt_to_png_and_json(orig_bytes, "err.png", "err.json", grid_mode="invalid")

    def test_grid_rgb_roundtrip(self):
        """Verify that converting a grid-enabled PNG to RGB mode still rebuilds bit-exact FNT."""
        orig_bytes = self._get_rom_file("msg/big/msgcmn.fnt")
        png_path = os.path.join(self.temp_dir, "grid_rgb.png")
        json_path = os.path.join(self.temp_dir, "grid_rgb.json")

        dump_fnt_to_png_and_json(orig_bytes, png_path, json_path, grid_mode="both")

        # Convert to RGB (simulating user editing and saving in RGB format in external editor)
        from PIL import Image
        img = Image.open(png_path).convert("RGB")
        rgb_png_path = os.path.join(self.temp_dir, "saved_as_rgb.png")
        img.save(rgb_png_path)

        rebuilt = build_fnt_from_png_and_json(rgb_png_path, json_path)
        self.assertEqual(rebuilt, orig_bytes)

    def test_cli_dump_font_grid_options(self):
        """Verify CLI dump-font with --grid argument."""
        from src.cli import main
        data_dir = os.path.join(self.temp_dir, "cli_data")
        big_dir = os.path.join(data_dir, "msg", "big")
        os.makedirs(big_dir, exist_ok=True)
        big_fnt = self._get_rom_file("msg/big/msgcmn.fnt")
        with open(os.path.join(big_dir, "msgcmn.fnt"), "wb") as f:
            f.write(big_fnt)

        out_cells = os.path.join(self.temp_dir, "cli_cells")
        ret = main(["dump-font", "--rom-data", data_dir, "--out", out_cells, "--grid", "cells"])
        self.assertEqual(ret, 0)
        from PIL import Image
        img = Image.open(os.path.join(out_cells, "msg", "big", "msgcmn.png"))
        colors = {c[1] for c in img.getcolors(256)}
        self.assertIn(GRID_COLOR_CELL, colors)
        self.assertNotIn(GRID_COLOR_WIDTH, colors)

        out_both = os.path.join(self.temp_dir, "cli_both")
        ret = main(["dump-font", "--rom-data", data_dir, "--out", out_both])
        self.assertEqual(ret, 0)
        img = Image.open(os.path.join(out_both, "msg", "big", "msgcmn.png"))
        colors = {c[1] for c in img.getcolors(256)}
        self.assertIn(GRID_COLOR_CELL, colors)
        self.assertIn(GRID_COLOR_WIDTH, colors)

    def test_load_cyrillic_assets_small_and_big(self):
        """Verify that load_cyrillic_glyphs_from_assets loads all 66 characters for both small and big fonts."""
        small_glyphs = load_cyrillic_glyphs_from_assets(cell_h=8)
        self.assertIsNotNone(small_glyphs)
        self.assertEqual(len(small_glyphs), 66)

        # Check small font character metrics
        self.assertEqual(small_glyphs["А"][0], 4)
        self.assertEqual(small_glyphs["М"][0], 6)
        self.assertEqual(small_glyphs["Ш"][0], 6)
        self.assertEqual(small_glyphs["Ё"][0], 4)
        self.assertEqual(small_glyphs["ё"][0], 4)

        big_glyphs = load_cyrillic_glyphs_from_assets(cell_h=10)
        self.assertIsNotNone(big_glyphs)
        self.assertEqual(len(big_glyphs), 66)

        # Check big font character metrics
        self.assertEqual(big_glyphs["А"][0], 5)
        self.assertEqual(big_glyphs["Б"][0], 6)
        self.assertEqual(big_glyphs["М"][0], 6)
        self.assertEqual(big_glyphs["Ж"][0], 8)
        self.assertEqual(big_glyphs["Ё"][0], 5)

    def test_inject_cyrillic_with_assets_dir(self):
        """Verify inject_cyrillic_into_fnt using explicit assets_dir."""
        orig_bytes = self._get_rom_file("msg/small/msgcmn.fnt")
        assets_dir = os.path.join("assets", "fonts")
        injected = inject_cyrillic_into_fnt(orig_bytes, assets_dir=assets_dir)
        self.assertEqual(len(injected[4:8]), 4)
        self.assertEqual(injected[4:8], b"FONT")

    def test_inject_cyrillic_cli_assets_dir_arg(self):
        """Verify that CLI inject-cyrillic-font accepts --assets-dir argument."""
        from src.cli import main
        data_dir = os.path.join(self.temp_dir, "data_cli")
        small_dir = os.path.join(data_dir, "msg", "small")
        os.makedirs(small_dir, exist_ok=True)
        small_fnt = self._get_rom_file("msg/small/msgcmn.fnt")
        with open(os.path.join(small_dir, "msgcmn.fnt"), "wb") as f:
            f.write(small_fnt)

        ret = main(["inject-cyrillic-font", "--rom-data", data_dir, "--assets-dir", "assets/fonts"])
        self.assertEqual(ret, 0)

    def test_inject_cyrillic_re_injection_is_idempotent(self):
        """Verify calling inject_cyrillic_into_fnt twice overwrites Cyrillic slots instead of appending."""
        for rel_path in ("msg/big/msgcmn.fnt", "msg/small/msgcmn.fnt"):
            with self.subTest(rel_path=rel_path):
                orig_bytes = self._get_rom_file(rel_path)
                first = inject_cyrillic_into_fnt(orig_bytes)
                second = inject_cyrillic_into_fnt(first)

                self.assertEqual(second, first)

                import struct
                _, _, glyph_count, _ = struct.unpack("<BBHH", second[8:14])
                self.assertEqual(glyph_count, 516)

    def test_inject_cyrillic_cli_overwrites_and_cleans_duplicates(self):
        """Verify CLI inject-cyrillic-font overwrites existing Cyrillic glyphs and trims prior duplicates."""
        import struct
        from src.cli import main
        from src.font.formats import pack_fnt_binary, parse_fnt_header

        data_dir = os.path.join(self.temp_dir, "data_reinject")
        big_dir = os.path.join(data_dir, "msg", "big")
        os.makedirs(big_dir, exist_ok=True)

        orig_bytes = self._get_rom_file("msg/big/msgcmn.fnt")
        expected = inject_cyrillic_into_fnt(orig_bytes)

        # Simulate a previously injected font with a modified glyph at 450 and an extra duplicate block (582 glyphs)
        hdr = parse_fnt_header(expected)
        cell_h = hdr.cell_height
        glyphs = []
        for off in hdr.offsets:
            if off == 0:
                glyphs.append(None)
            else:
                w = expected[off]
                bpr = expected[off + 1]
                glyphs.append((w, bpr, expected[off + 2 : off + 2 + bpr * cell_h]))
        glyphs[450] = (4, 1, b"\x00" * cell_h)
        glyphs.extend([(4, 1, b"\xFF" * cell_h)] * 66)

        bloated = pack_fnt_binary(
            default_width=hdr.default_width,
            height_words=hdr.height_words,
            glyph_count=len(glyphs),
            char_map=hdr.char_map,
            glyphs=glyphs,
            reserved=hdr.reserved,
            zeros=hdr.zeros,
        )

        fnt_path = os.path.join(big_dir, "msgcmn.fnt")
        with open(fnt_path, "wb") as f:
            f.write(bloated)

        ret = main(["inject-cyrillic-font", "--rom-data", data_dir])
        self.assertEqual(ret, 0)

        with open(fnt_path, "rb") as f:
            repaired = f.read()

        _, _, glyph_count, _ = struct.unpack("<BBHH", repaired[8:14])
        self.assertEqual(glyph_count, 516)
        self.assertEqual(repaired, expected)

    def test_sample_pixel_2bpp_reordered_indexed_palette(self):
        """Verify indexed 'P' images resolve 2bpp values from palette RGB rather than raw index."""
        from PIL import Image
        from src.font.formats import sample_pixel_2bpp

        img = Image.new("P", (5, 1), 0)
        # Reordered palette omitting (180, 180, 180): blue cell guide sits at index 2, red width guide at index 4
        palette = [
            0, 0, 0,        # 0: background
            255, 255, 255,  # 1: white glyph body
            50, 80, 140,    # 2: slate blue cell guide (must map to 0, NOT 2)
            90, 90, 90,     # 3: dark gray outline/shadow
            180, 70, 50,    # 4: coral red width guide (must map to 0)
        ] + [0] * (256 * 3 - 15)
        img.putpalette(palette)
        for x in range(5):
            img.putpixel((x, 0), x)

        self.assertEqual(sample_pixel_2bpp(img, 0, 0), 0)
        self.assertEqual(sample_pixel_2bpp(img, 1, 0), 1)
        self.assertEqual(sample_pixel_2bpp(img, 2, 0), 0)
        self.assertEqual(sample_pixel_2bpp(img, 3, 0), 3)
        self.assertEqual(sample_pixel_2bpp(img, 4, 0), 0)

        # Also verify the real assets/fonts/cyrillic_small.png produces no bogus 2bpp==2 pixels
        small_glyphs = load_cyrillic_glyphs_from_assets(cell_h=8)
        self.assertIsNotNone(small_glyphs)
        bogus = []
        for ch, (w, bpr, bm) in small_glyphs.items():
            for r in range(8):
                for byte_idx in range(bpr):
                    b = bm[r * bpr + byte_idx]
                    for k in range(4):
                        x = byte_idx * 4 + k
                        if x < w and ((b >> (k * 2)) & 3) == 2:
                            bogus.append((ch, x, r))
        self.assertEqual(bogus, [])


if __name__ == "__main__":
    unittest.main()
