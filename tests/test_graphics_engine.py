"""Tests for Chrono Trigger DS graphics engine."""

import os
import struct
import json
import pytest
from src.graphics_engine import (
    decompress_stream,
    compress_stream,
    parse_ncl_header,
    parse_ncg_header,
    parse_nsc_header,
    build_ncl_header,
    build_ncg_header,
    build_nsc_header,
)

pytestmark = pytest.mark.graphics


def test_decompress_and_compress_stream():
    payload = b"NCG\x00\x10\x00\x00\x00" + b"\x12\x34\x56\x78" * 8
    # Single layer compression
    c1 = compress_stream(payload, layers=1)
    d1, l1 = decompress_stream(c1)
    assert l1 == 1
    assert d1 == payload

    # Double layer compression
    c2 = compress_stream(payload, layers=2)
    d2, l2 = decompress_stream(c2)
    assert l2 == 2
    assert d2 == payload


def test_ncl_header_roundtrip():
    header = build_ncl_header(color_count=256)
    info = parse_ncl_header(header)
    assert info["magic"] == b"NCL\x00"
    assert info["color_count"] == 256


def test_ncg_header_roundtrip():
    header = build_ncg_header(tile_count=89)
    info = parse_ncg_header(header)
    assert info["magic"] == b"NCG\x00"
    assert info["tile_count"] == 89


def test_nsc_header_roundtrip():
    header = build_nsc_header(width_tiles=32, height_tiles=24, flags=0x00030000)
    info = parse_nsc_header(header)
    assert info["magic"] == b"NSC\x00"
    assert info["width_tiles"] == 32
    assert info["height_tiles"] == 24
    assert info["flags"] == 0x00030000


def test_dump_kenri_screen(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_screen

    ncg = "extracted rom/data/title/bg/kenri_ncg.bin"
    ncl = "extracted rom/data/title/bg/kenri_ncl.bin"
    nsc = "extracted rom/data/title/bg/kenri_nsc.bin"
    out_png = os.path.join(tmp_path, "kenri.png")
    out_json = os.path.join(tmp_path, "kenri.json")

    info = dump_screen(ncg, ncl, nsc, out_png, out_json)
    assert os.path.isfile(out_png)
    assert os.path.isfile(out_json)

    with Image.open(out_png) as img:
        assert img.size == (256, 192)
    assert info["width_px"] == 256
    assert info["height_px"] == 192


def test_dump_all_screens_category(tmp_path):
    from src.graphics_engine import dump_all_screens

    out_dir = os.path.join(tmp_path, "extracted_img")
    count = dump_all_screens(
        rom_data_dir="extracted rom/data",
        output_image_dir=out_dir,
        category="special",
    )
    assert count > 0
    assert os.path.isdir(os.path.join(out_dir, "special"))


def test_rebuild_screen_roundtrip(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_screen, build_screen

    ncg = "extracted rom/data/title/bg/kenri_ncg.bin"
    ncl = "extracted rom/data/title/bg/kenri_ncl.bin"
    nsc = "extracted rom/data/title/bg/kenri_nsc.bin"
    dump_png = os.path.join(tmp_path, "kenri.png")
    dump_json = os.path.join(tmp_path, "kenri.json")
    dump_screen(ncg, ncl, nsc, dump_png, dump_json)

    reb_ncg = os.path.join(tmp_path, "rebuilt_ncg.bin")
    reb_ncl = os.path.join(tmp_path, "rebuilt_ncl.bin")
    reb_nsc = os.path.join(tmp_path, "rebuilt_nsc.bin")
    build_screen(dump_png, dump_json, reb_ncg, reb_ncl, reb_nsc)

    assert os.path.isfile(reb_ncg)
    assert os.path.isfile(reb_ncl)
    assert os.path.isfile(reb_nsc)

    # Re-dump from rebuilt files to verify pixel-perfect roundtrip
    reb_png = os.path.join(tmp_path, "rebuilt.png")
    reb_json = os.path.join(tmp_path, "rebuilt.json")
    dump_screen(reb_ncg, reb_ncl, reb_nsc, reb_png, reb_json)

    with Image.open(dump_png) as orig_img, Image.open(reb_png) as test_img:
        assert orig_img.convert("RGB").tobytes() == test_img.convert("RGB").tobytes()


def test_rebuild_8bpp_screen_roundtrip(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_screen, build_screen

    ncg = "extracted rom/data/title/bg/square_enix_tm_ncg.bin"
    ncl = "extracted rom/data/title/bg/square_enix_tm_ncl.bin"
    nsc = "extracted rom/data/title/bg/square_enix_tm_nsc.bin"
    dump_png = os.path.join(tmp_path, "sq.png")
    dump_json = os.path.join(tmp_path, "sq.json")
    dump_screen(ncg, ncl, nsc, dump_png, dump_json)

    reb_ncg = os.path.join(tmp_path, "rebuilt_sq_ncg.bin")
    reb_ncl = os.path.join(tmp_path, "rebuilt_sq_ncl.bin")
    reb_nsc = os.path.join(tmp_path, "rebuilt_sq_nsc.bin")
    build_screen(dump_png, dump_json, reb_ncg, reb_ncl, reb_nsc)

    reb_png = os.path.join(tmp_path, "rebuilt_sq.png")
    reb_json = os.path.join(tmp_path, "rebuilt_sq.json")
    dump_screen(reb_ncg, reb_ncl, reb_nsc, reb_png, reb_json)

    with Image.open(dump_png) as orig_img, Image.open(reb_png) as test_img:
        assert orig_img.convert("RGB").tobytes() == test_img.convert("RGB").tobytes()


def test_cli_dump_single_screen(tmp_path):
    from src.cli import main

    out_dir = os.path.join(tmp_path, "extracted_img")
    code = main([
        "dump-graphics",
        "--screen", "extracted rom/data/title/bg/kenri",
        "--out", out_dir,
    ])
    assert code == 0
    assert os.path.isfile(os.path.join(out_dir, "title/bg/kenri.png"))
    assert os.path.isfile(os.path.join(out_dir, "title/bg/kenri.json"))


def test_cli_build_single_screen(tmp_path):
    from src.cli import main

    out_dir = os.path.join(tmp_path, "extracted_img")
    target_rom_dir = os.path.join(tmp_path, "rom_data")

    # 1. Dump screen
    dump_code = main([
        "dump-graphics",
        "--screen", "extracted rom/data/title/bg/kenri",
        "--out", out_dir,
    ])
    assert dump_code == 0

    # 2. Build screen into target_rom_dir
    build_code = main([
        "build-graphics",
        "--screen", os.path.join(out_dir, "title/bg/kenri.png"),
        "--meta-dir", out_dir,
        "--rom-data", target_rom_dir,
    ])
    assert build_code == 0
    assert os.path.isfile(os.path.join(target_rom_dir, "title/bg/kenri_ncg.bin"))
    assert os.path.isfile(os.path.join(target_rom_dir, "title/bg/kenri_ncl.bin"))

def test_rebuild_affine_minimap_roundtrip(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_screen, build_screen

    ncg = "extracted rom/data/minimap/bg/gendai_fiona_ncg.bin"
    ncl = "extracted rom/data/minimap/bg/gendai_fiona_ncl.bin"
    nsc = "extracted rom/data/minimap/bg/gendai_fiona_nsc.bin"
    dump_png = os.path.join(tmp_path, "fiona.png")
    dump_json = os.path.join(tmp_path, "fiona.json")
    info = dump_screen(ncg, ncl, nsc, dump_png, dump_json)

    assert info["is_affine"] is True
    assert info["width_px"] == 256
    assert info["height_px"] == 256
    assert len(info["extra_data"]) == 1024 * 2  # 1024 bytes in hex

    reb_ncg = os.path.join(tmp_path, "rebuilt_fiona_ncg.bin")
    reb_ncl = os.path.join(tmp_path, "rebuilt_fiona_ncl.bin")
    reb_nsc = os.path.join(tmp_path, "rebuilt_fiona_nsc.bin")
    build_screen(dump_png, dump_json, reb_ncg, reb_ncl, reb_nsc)

    reb_png = os.path.join(tmp_path, "rebuilt_fiona.png")
    reb_json = os.path.join(tmp_path, "rebuilt_fiona.json")
    reb_info = dump_screen(reb_ncg, reb_ncl, reb_nsc, reb_png, reb_json)

    assert reb_info["extra_data"] == info["extra_data"]
    with Image.open(dump_png) as orig_img, Image.open(reb_png) as test_img:
        assert orig_img.convert("RGB").tobytes() == test_img.convert("RGB").tobytes()


def test_ncgr_sprite_roundtrip(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_ncgr_sprite, build_ncgr_sprite, decompress_stream

    ncgr = "extracted rom/data/menu/obj/icon.NCGR"
    nclr = "extracted rom/data/menu/obj/icon.NCLR"
    ncer = "extracted rom/data/menu/obj/icon.NCER"
    out_png = os.path.join(tmp_path, "icon.png")
    out_json = os.path.join(tmp_path, "icon.json")

    meta = dump_ncgr_sprite(ncgr, nclr, out_png, out_json)
    assert meta["format"] == "NCGR"
    assert meta["is_cell_sheet"] is True
    assert meta["num_tiles"] == 364
    assert os.path.isfile(out_png)

    reb_ncgr = os.path.join(tmp_path, "rebuilt_icon.NCGR")
    build_ncgr_sprite(out_png, out_json, reb_ncgr)
    assert os.path.isfile(reb_ncgr)

    # 100% bit-exact binary roundtrip verification
    orig_decomp, _ = decompress_stream(open(ncgr, "rb").read())
    reb_decomp, _ = decompress_stream(open(reb_ncgr, "rb").read())
    assert orig_decomp == reb_decomp

    # Re-dump to verify pixel equivalence
    redump_png = os.path.join(tmp_path, "redump_icon.png")
    redump_json = os.path.join(tmp_path, "redump_icon.json")
    dump_ncgr_sprite(reb_ncgr, nclr, redump_png, redump_json, ncer_path=ncer)

    with Image.open(out_png) as img1, Image.open(redump_png) as img2:
        assert img1.tobytes() == img2.tobytes()


def test_cli_sprite_roundtrip(tmp_path):
    from src.cli import main

    out_dir = os.path.join(tmp_path, "extracted_img")
    target_rom_dir = os.path.join(tmp_path, "rom_data")

    # 1. Dump sprite
    dump_code = main([
        "dump-graphics",
        "--screen", "extracted rom/data/menu/obj/icon.NCGR",
        "--out", out_dir,
    ])
    assert dump_code == 0
    assert os.path.isfile(os.path.join(out_dir, "menu/obj/icon.png"))
    assert os.path.isfile(os.path.join(out_dir, "menu/obj/icon.json"))

    # 2. Build sprite
    build_code = main([
        "build-graphics",
        "--screen", os.path.join(out_dir, "menu/obj/icon.png"),
        "--meta-dir", out_dir,
        "--rom-data", target_rom_dir,
    ])
    assert build_code == 0
    assert os.path.isfile(os.path.join(target_rom_dir, "menu/obj/icon.NCGR"))


def test_nclr_palette_parsing_accurate_colors():
    from src.graphics_engine import parse_nclr_palette
    with open("extracted rom/data/menu/obj/icon.NCLR", "rb") as f:
        data = f.read()
    colors = parse_nclr_palette(data)

    # Color 0 must be 0x61ad -> RGB(106, 106, 197), not 0x0020
    assert colors[0] == 106
    assert colors[1] == 106
    assert colors[2] == 197

    # Color 7 must be 0x7fff -> RGB(255, 255, 255)
    assert colors[7 * 3] == 255
    assert colors[7 * 3 + 1] == 255
    assert colors[7 * 3 + 2] == 255

    # Color 12 must be 0x2108 -> RGB(65, 65, 65)
    assert colors[12 * 3] == 65
    assert colors[12 * 3 + 1] == 65
    assert colors[12 * 3 + 2] == 65


def test_find_palette_for_sprite():
    from src.graphics_engine import find_palette_for_sprite

    # Direct match
    pal_icon = find_palette_for_sprite("extracted rom/data/menu/obj/icon.NCGR")
    assert pal_icon is not None
    assert pal_icon.replace("\\", "/").endswith("menu/obj/icon.NCLR")

    # Language variant fallback
    pal_fra = find_palette_for_sprite("extracted rom/data/menu/obj/icon_fra.NCGR")
    assert pal_fra is not None
    assert pal_fra.replace("\\", "/").endswith("menu/obj/icon.NCLR")

    # Menu window element
    pal_win = find_palette_for_sprite("extracted rom/data/menu/obj/obj_win_item.NCGR")
    assert pal_win is not None
    assert pal_win.replace("\\", "/").endswith("menu/obj/win_ncl.bin")


def test_ncgr_sprite_transparency_and_rgba_rebuild(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_ncgr_sprite, build_ncgr_sprite, decompress_stream

    ncgr_path = "extracted rom/data/menu/obj/icon.NCGR"
    nclr_path = "extracted rom/data/menu/obj/icon.NCLR"
    out_png = os.path.join(tmp_path, "icon.png")
    out_json = os.path.join(tmp_path, "icon.json")

    dump_ncgr_sprite(ncgr_path, nclr_path, out_png, out_json)

    # Verify PNG has transparency=0
    with Image.open(out_png) as img:
        assert img.mode == "P"
        assert img.info.get("transparency") == 0

    # Test roundtrip directly with indexed image
    reb_ncgr_p = os.path.join(tmp_path, "reb_p.NCGR")
    build_ncgr_sprite(out_png, out_json, reb_ncgr_p)

    orig_decomp, _ = decompress_stream(open(ncgr_path, "rb").read())
    reb_decomp, _ = decompress_stream(open(reb_ncgr_p, "rb").read())
    assert orig_decomp == reb_decomp

    # Test roundtrip when user saved PNG as RGBA in an external image editor
    rgba_png = os.path.join(tmp_path, "icon_rgba.png")
    with Image.open(out_png) as img:
        img.convert("RGBA").save(rgba_png)

    reb_ncgr_rgba = os.path.join(tmp_path, "reb_rgba.NCGR")
    build_ncgr_sprite(rgba_png, out_json, reb_ncgr_rgba)
    reb_rgba_decomp, _ = decompress_stream(open(reb_ncgr_rgba, "rb").read())
    assert len(reb_rgba_decomp) == len(orig_decomp)


def test_find_cell_bank_for_sprite():
    from src.graphics_engine import find_cell_bank_for_sprite

    # Direct match
    cb_icon = find_cell_bank_for_sprite("extracted rom/data/menu/obj/icon.NCGR")
    assert cb_icon is not None
    assert cb_icon.replace("\\", "/").endswith("menu/obj/icon.NCER")

    # Language variant fallback
    cb_fra = find_cell_bank_for_sprite("extracted rom/data/menu/obj/icon_fra.NCGR")
    assert cb_fra is not None
    assert cb_fra.replace("\\", "/").endswith("menu/obj/icon_fra.NCER") or cb_fra.replace("\\", "/").endswith("menu/obj/icon.NCER")


def test_ncer_cell_sheet_icon_fra_roundtrip(tmp_path):
    from src.graphics_engine import dump_ncgr_sprite, build_ncgr_sprite, decompress_stream

    ncgr_path = "extracted rom/data/menu/obj/icon_fra.NCGR"
    nclr_path = "extracted rom/data/menu/obj/icon.NCLR"
    out_png = os.path.join(tmp_path, "icon_fra.png")
    out_json = os.path.join(tmp_path, "icon_fra.json")

    meta = dump_ncgr_sprite(ncgr_path, nclr_path, out_png, out_json)
    assert meta["is_cell_sheet"] is True
    assert meta["num_tiles"] == 356

    reb_ncgr = os.path.join(tmp_path, "rebuilt_icon_fra.NCGR")
    build_ncgr_sprite(out_png, out_json, reb_ncgr)

    orig_decomp, _ = decompress_stream(open(ncgr_path, "rb").read())
    reb_decomp, _ = decompress_stream(open(reb_ncgr, "rb").read())
    assert orig_decomp == reb_decomp


def test_dump_worldbreak_minimap_no_index_error(tmp_path):
    from src.graphics_engine import dump_screen, find_tiles_for_screen, find_palette_for_screen

    nsc = "extracted rom/data/WorldMap/worldBreakMinimap_nsc.bin"
    ncg = find_tiles_for_screen(nsc)
    ncl = find_palette_for_screen(nsc)
    assert ncg is not None
    assert ncl is not None

    out_png = os.path.join(tmp_path, "wm.png")
    out_json = os.path.join(tmp_path, "wm.json")
    info = dump_screen(ncg, ncl, nsc, out_png, out_json)
    assert os.path.isfile(out_png)
    assert info["width_px"] == 256
    assert info["height_px"] == 256


def test_dump_all_screens_dir_sprites(tmp_path):
    from src.graphics_engine import dump_all_screens

    out_dir = os.path.join(tmp_path, "extracted_img")
    res = dump_all_screens(
        rom_data_dir="extracted rom/data",
        output_image_dir=out_dir,
        directory="menu/obj",
    )
    assert res > 0
    assert res.sprites > 200
    assert os.path.isfile(os.path.join(out_dir, "menu/obj/icon.png"))
    assert os.path.isfile(os.path.join(out_dir, "menu/obj/icon.json"))


def test_dump_all_screens_shared_slides(tmp_path):
    from src.graphics_engine import dump_all_screens

    out_dir = os.path.join(tmp_path, "extracted_img")
    res = dump_all_screens(
        rom_data_dir="extracted rom/data",
        output_image_dir=out_dir,
        directory="menu/Extra/illust",
    )
    assert res > 0
    assert res.slides == 31
    assert os.path.isfile(os.path.join(out_dir, "menu/Extra/illust/000.png"))
    assert os.path.isfile(os.path.join(out_dir, "menu/Extra/illust/000.json"))


def test_cli_dump_graphics_dir_flag(tmp_path):
    from src.cli import main

    out_dir = os.path.join(tmp_path, "extracted_img")
    code = main([
        "dump-graphics",
        "--dir", "title/bg",
        "--out", out_dir,
    ])
    assert code == 0
    assert os.path.isfile(os.path.join(out_dir, "title/bg/kenri.png"))


def test_sprite_base_palette_detection(tmp_path):
    from src.graphics_engine import dump_ncgr_sprite

    face_ncgr = "extracted rom/data/menu/obj/face_01.NCGR"
    face_nclr = "extracted rom/data/menu/obj/face.NCLR"
    meta_face = dump_ncgr_sprite(face_ncgr, face_nclr, os.path.join(tmp_path, "face01.png"), os.path.join(tmp_path, "face01.json"))
    assert meta_face["base_palette_index"] == 1

    bike_ncgr = "extracted rom/data/menu/obj/obj_win_bike_2.NCGR"
    bike_nclr = "extracted rom/data/menu/obj/win_ncl.bin"
    meta_bike = dump_ncgr_sprite(bike_ncgr, bike_nclr, os.path.join(tmp_path, "bike.png"), os.path.join(tmp_path, "bike.json"))
    assert meta_bike["base_palette_index"] == 1

    slv_ncgr = "extracted rom/data/menu/obj/obj_slv_name_01.NCGR"
    slv_nclr = "extracted rom/data/menu/obj/obj_slv_name.NCLR"
    meta_slv = dump_ncgr_sprite(slv_ncgr, slv_nclr, os.path.join(tmp_path, "slv.png"), os.path.join(tmp_path, "slv.json"))
    assert meta_slv["base_palette_index"] == 1

    soroll_ncgr = "extracted rom/data/menu/obj/obj_soroll_2.NCGR"
    soroll_nclr = "extracted rom/data/menu/obj/win_ncl.bin"
    meta_soroll = dump_ncgr_sprite(soroll_ncgr, soroll_nclr, os.path.join(tmp_path, "soroll.png"), os.path.join(tmp_path, "soroll.json"))
    assert meta_soroll["base_palette_index"] == 1

    icon_ncgr = "extracted rom/data/menu/obj/icon.NCGR"
    icon_nclr = "extracted rom/data/menu/obj/icon.NCLR"
    meta_icon = dump_ncgr_sprite(icon_ncgr, icon_nclr, os.path.join(tmp_path, "icon.png"), os.path.join(tmp_path, "icon.json"))
    assert meta_icon["base_palette_index"] == 0


def test_sprite_flips_and_roundtrip(tmp_path):
    from src.graphics_engine import dump_ncgr_sprite, build_ncgr_sprite, decompress_stream

    ncgr = "extracted rom/data/menu/obj/cursor.NCGR"
    nclr = "extracted rom/data/menu/obj/cursor_1.NCLR"
    out_png = os.path.join(tmp_path, "cursor.png")
    out_json = os.path.join(tmp_path, "cursor.json")
    reb_ncgr = os.path.join(tmp_path, "reb_cursor.NCGR")

    meta = dump_ncgr_sprite(ncgr, nclr, out_png, out_json)
    assert meta["is_cell_sheet"] is True
    found_flip = any(
        o.get("hflip", 0) or o.get("vflip", 0)
        for comp in meta["components"]
        for o in comp["oams"]
    )
    assert found_flip is True

    build_ncgr_sprite(out_png, out_json, reb_ncgr)
    orig_decomp, _ = decompress_stream(open(ncgr, "rb").read())
    reb_decomp, _ = decompress_stream(open(reb_ncgr, "rb").read())
    assert orig_decomp == reb_decomp


def test_sprite_unified_cells_and_occluded_tiles(tmp_path):
    from src.graphics_engine import dump_ncgr_sprite, build_ncgr_sprite, decompress_stream

    ncgr = "extracted rom/data/menu/obj/icon.NCGR"
    nclr = "extracted rom/data/menu/obj/icon.NCLR"
    out_png = os.path.join(tmp_path, "icon.png")
    out_json = os.path.join(tmp_path, "icon.json")

    meta = dump_ncgr_sprite(ncgr, nclr, out_png, out_json)
    cell_50 = next((c for c in meta["components"] if c.get("cell_idx") == 50), None)
    assert cell_50 is not None
    assert cell_50["type"] == "cell"
    assert len(cell_50["oams"]) == 2

    assert "occluded_tiles" in meta
    assert "212" in meta["occluded_tiles"]
    assert "214" in meta["occluded_tiles"]

    reb_ncgr = os.path.join(tmp_path, "reb_icon.NCGR")
    build_ncgr_sprite(out_png, out_json, reb_ncgr)
    orig_decomp, _ = decompress_stream(open(ncgr, "rb").read())
    reb_decomp, _ = decompress_stream(open(reb_ncgr, "rb").read())
    assert orig_decomp == reb_decomp


def test_cli_build_graphics_ncer_flag_single(tmp_path):
    from src.cli import main
    from src.graphics_engine import dump_ncgr_sprite

    ncgr = "extracted rom/data/menu/obj/icon.NCGR"
    nclr = "extracted rom/data/menu/obj/icon.NCLR"
    ncer = "extracted rom/data/menu/obj/icon.NCER"
    if not os.path.isfile(ncgr) or not os.path.isfile(ncer):
        pytest.skip("NCGR/NCER source files not found")

    img_dir = os.path.join(tmp_path, "img")
    target_rom_dir = os.path.join(tmp_path, "rom_data")
    os.makedirs(os.path.join(img_dir, "menu", "obj"), exist_ok=True)
    out_png = os.path.join(img_dir, "menu", "obj", "icon.png")
    out_json = os.path.join(img_dir, "menu", "obj", "icon.json")

    dump_ncgr_sprite(ncgr, nclr, out_png, out_json, ncer_path=ncer)

    out_ncgr_file = os.path.join(target_rom_dir, "menu", "obj", "icon.NCGR")
    out_ncer_file = os.path.join(target_rom_dir, "menu", "obj", "icon.NCER")

    # 1. Without --ncer flag: NCGR should be built, but NCER should NOT be rebuilt
    code = main([
        "build-graphics",
        "--screen", out_png,
        "--meta-dir", img_dir,
        "--rom-data", target_rom_dir,
    ])
    assert code == 0
    assert os.path.isfile(out_ncgr_file)
    assert not os.path.exists(out_ncer_file)

    # 2. With --ncer flag: NCER should be rebuilt
    code_with_ncer = main([
        "build-graphics",
        "--screen", out_png,
        "--meta-dir", img_dir,
        "--rom-data", target_rom_dir,
        "--ncer",
    ])
    assert code_with_ncer == 0
    assert os.path.isfile(out_ncer_file)
    assert os.path.getsize(out_ncer_file) > 0


def test_cli_build_graphics_ncer_flag_batch(tmp_path):
    from src.cli import main
    from src.graphics_engine import dump_ncgr_sprite

    ncgr = "extracted rom/data/menu/obj/icon.NCGR"
    nclr = "extracted rom/data/menu/obj/icon.NCLR"
    ncer = "extracted rom/data/menu/obj/icon.NCER"
    if not os.path.isfile(ncgr) or not os.path.isfile(ncer):
        pytest.skip("NCGR/NCER source files not found")

    img_dir = os.path.join(tmp_path, "translated_image")
    meta_dir = os.path.join(tmp_path, "extracted_image")
    target_rom_dir = os.path.join(tmp_path, "rom_data")
    os.makedirs(os.path.join(img_dir, "menu", "obj"), exist_ok=True)
    os.makedirs(os.path.join(meta_dir, "menu", "obj"), exist_ok=True)

    trans_png = os.path.join(img_dir, "menu", "obj", "icon.png")
    trans_json = os.path.join(img_dir, "menu", "obj", "icon.json")
    meta_json = os.path.join(meta_dir, "menu", "obj", "icon.json")

    # Dump metadata to both
    dump_ncgr_sprite(ncgr, nclr, trans_png, trans_json, ncer_path=ncer)
    dump_ncgr_sprite(ncgr, nclr, trans_png, meta_json, ncer_path=ncer)

    out_ncgr_file = os.path.join(target_rom_dir, "menu", "obj", "icon.NCGR")
    out_ncer_file = os.path.join(target_rom_dir, "menu", "obj", "icon.NCER")

    # 1. Batch mode without --ncer: NCGR created, NCER not created
    code = main([
        "build-graphics",
        "--image-dir", img_dir,
        "--meta-dir", meta_dir,
        "--rom-data", target_rom_dir,
    ])
    assert code == 0
    assert os.path.isfile(out_ncgr_file)
    assert not os.path.exists(out_ncer_file)

    # 2. Batch mode with --ncer: NCER created
    code_ncer = main([
        "build-graphics",
        "--image-dir", img_dir,
        "--meta-dir", meta_dir,
        "--rom-data", target_rom_dir,
        "--ncer",
    ])
    assert code_ncer == 0
    assert os.path.isfile(out_ncer_file)
    assert os.path.getsize(out_ncer_file) > 0


def test_find_palette_for_chara_and_trans():
    from src.graphics_engine import find_palette_for_sprite

    # Chara/Chara_0000 -> Chara/ObjPlt_0000.NCLR
    chara_ncgr = "extracted rom/data/Chara/Chara_0000.NCGR"
    if os.path.isfile(chara_ncgr):
        pal = find_palette_for_sprite(chara_ncgr)
        assert pal is not None
        assert "ObjPlt_0000.NCLR" in os.path.basename(pal)

    # Chara_Trans/Chara_0000 -> Chara/ObjPlt_0000.NCLR
    trans_ncgr = "extracted rom/data/Chara_Trans/Chara_0000.NCGR"
    if os.path.isfile(trans_ncgr):
        pal = find_palette_for_sprite(trans_ncgr)
        assert pal is not None
        assert "ObjPlt_0000.NCLR" in os.path.basename(pal)


def test_find_palette_for_effect_and_wireless():
    from src.graphics_engine import find_palette_for_sprite

    # effect/obj/ObjEffect_010.NCGR -> effect/obj/ObjEffect.NCLR
    eff_ncgr = "extracted rom/data/effect/obj/ObjEffect_010.NCGR"
    if os.path.isfile(eff_ncgr):
        pal = find_palette_for_sprite(eff_ncgr)
        assert pal is not None
        assert os.path.basename(pal) == "ObjEffect.NCLR"

    # wireless/obj/obj_efe_cmu_02_0.NCGR -> wireless/obj/obj_efe_cmu_02.NCLR
    wire_ncgr = "extracted rom/data/wireless/obj/obj_efe_cmu_02_0.NCGR"
    if os.path.isfile(wire_ncgr):
        pal = find_palette_for_sprite(wire_ncgr)
        assert pal is not None
        assert os.path.basename(pal) == "obj_efe_cmu_02.NCLR"


def test_find_palette_for_worldmap():
    from src.graphics_engine import find_palette_for_sprite

    # WorldMap/WorldObj_0001.NCGR -> WorldMap/WorldObjPlt_0001.NCLR
    wobj_ncgr = "extracted rom/data/WorldMap/WorldObj_0001.NCGR"
    if os.path.isfile(wobj_ncgr):
        pal = find_palette_for_sprite(wobj_ncgr)
        assert pal is not None
        assert os.path.basename(pal) == "WorldObjPlt_0001.NCLR"


def test_find_palette_for_minimap_screen():
    from src.graphics_engine import find_palette_for_screen

    # menu/bg/minimap_002_nsc.bin -> menu/bg/minimap_000_ncl.bin
    mmap_nsc = "extracted rom/data/menu/bg/minimap_002_nsc.bin"
    if os.path.isfile(mmap_nsc):
        pal = find_palette_for_screen(mmap_nsc)
        assert pal is not None
        assert os.path.basename(pal) == "minimap_000_ncl.bin"


def test_fallback_grayscale_palette_banks(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_ncgr_sprite

    # Create dummy 4bpp NCGR without NCLR
    ncgr_path = os.path.join(tmp_path, "dummy.NCGR")
    # Minimal NCGR binary header: 'RGCN', size, ...
    rahc_header = struct.pack("<4sIHHIIIII", b"RAHC", 32 + 32, 1, 1, 3, 0, 0, 32, 24)
    # Fill tile with nibble 1 (color 1)
    tile_data = b"\x11" * 32
    rgcn_header = struct.pack("<4sHHI", b"RGCN", 0xFEFF, 0x0101, 16 + len(rahc_header) + len(tile_data)) + b"\x00" * 4
    with open(ncgr_path, "wb") as f:
        f.write(rgcn_header + rahc_header + tile_data)

    out_png = os.path.join(tmp_path, "dummy.png")
    out_json = os.path.join(tmp_path, "dummy.json")
    dump_ncgr_sprite(ncgr_path, None, out_png, out_json)

    # Check that palette in dummy.png has distinct ramp per bank and is not solid white for banks 1..15
    with Image.open(out_png) as img:
        palette = img.getpalette()
        assert palette is not None
        # Color 0 of bank 1 (index 16) should be black (0, 0, 0), not pure white (255, 255, 255)
        r0 = palette[16 * 3]
        assert r0 == 0
        # Color 1 of bank 1 (index 17) should be 17, not 255
        r1 = palette[17 * 3]
        assert r1 == 17


def test_face_multi_palette_dump(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_ncgr_sprite

    face_ncgr = "extracted rom/data/menu/obj/face.NCGR"
    face_nclr = "extracted rom/data/menu/obj/face.NCLR"
    face_ncer = "extracted rom/data/menu/obj/face.NCER"
    if not (os.path.isfile(face_ncgr) and os.path.isfile(face_nclr) and os.path.isfile(face_ncer)):
        pytest.skip("Face source files not found")

    out_png = os.path.join(tmp_path, "face.png")
    out_json = os.path.join(tmp_path, "face.json")
    dump_ncgr_sprite(face_ncgr, face_nclr, out_png, out_json, ncer_path=face_ncer)

    # In face.json, verify that cell 1 (Marle) has pixels rendered in palette bank 1 (indices 16..31)
    with Image.open(out_png) as img:
        with open(out_json, "r", encoding="utf-8") as f:
            meta = json.load(f)
        cell1 = meta["components"][1] # Cell 1 = Marle
        cx, cy = cell1["canvas_x"], cell1["canvas_y"]
        # Sample non-transparent pixels in cell 1
        cell1_pixels = [img.getpixel((cx + x, cy + y)) for y in range(cell1["height"]) for x in range(cell1["width"])]
        non_zero = [p for p in cell1_pixels if p != 0]
        # At least some pixels must be in palette bank 1 (16 <= p < 32)
        bank1_pixels = [p for p in non_zero if 16 <= p < 32]
        assert len(bank1_pixels) > 0


def test_worldobj_0000_multi_palette_dump(tmp_path):
    from PIL import Image
    from src.graphics_engine import dump_ncgr_sprite

    wobj_ncgr = "extracted rom/data/WorldMap/WorldObj_0000.NCGR"
    wobj_ncer = "extracted rom/data/WorldMap/WorldObj_0000.NCER"
    if not (os.path.isfile(wobj_ncgr) and os.path.isfile(wobj_ncer)):
        pytest.skip("WorldObj_0000 source files not found")

    out_png = os.path.join(tmp_path, "WorldObj_0000.png")
    out_json = os.path.join(tmp_path, "WorldObj_0000.json")
    dump_ncgr_sprite(wobj_ncgr, None, out_png, out_json, ncer_path=wobj_ncer)

    with Image.open(out_png) as img:
        with open(out_json, "r", encoding="utf-8") as f:
            meta = json.load(f)
        # Verify Crono (cell 0) uses bank 0, Marle (cell 8) uses bank 1
        cell8 = meta["components"][8] # Cell 8 = Marle walking frame
        cx, cy = cell8["canvas_x"], cell8["canvas_y"]
        cell8_pixels = [img.getpixel((cx + x, cy + y)) for y in range(cell8["height"]) for x in range(cell8["width"])]
        non_zero = [p for p in cell8_pixels if p != 0]
        bank1_pixels = [p for p in non_zero if 16 <= p < 32]
        assert len(bank1_pixels) > 0


def test_build_ncgr_sprite_rgba_respects_oam_subpalette(tmp_path):
    """Verify RGBA cell-sheet quantization matches each OAM strictly against its own subpalette."""
    import struct
    from PIL import Image
    from src.graphics.palette import rgb_to_bgr555
    from src.graphics_engine import build_ncgr_sprite

    # Build a 2-subpalette (32 colors) 4bpp NCLR with inverted bright/dark indices
    # Subpal 0 (pal=0): index 1 = dark (16, 0, 0), index 15 = bright (255, 255, 246)
    # Subpal 1 (pal=1): index 1 = bright (255, 255, 255), index 15 = dark (0, 0, 32)
    pal_colors = [(0, 0, 0)] * 32
    pal_colors[1] = (16, 0, 0)
    pal_colors[15] = (255, 255, 246)
    pal_colors[16 + 1] = (255, 255, 255)
    pal_colors[16 + 15] = (0, 0, 32)

    pal_bytes = b"".join(struct.pack("<H", rgb_to_bgr555(r, g, b)) for r, g, b in pal_colors)
    ttlp = struct.pack("<4sIIIII", b"TTLP", 24 + len(pal_bytes), 3, 0, len(pal_bytes), 16) + pal_bytes
    nclr_data = struct.pack("<4sIIHH", b"RLCN", 0xFEFF, 0x0100, 16 + len(ttlp), 16) + b""
    # Use standard RLCN header: magic(4) bom(2) ver(2) file_size(4) header_size(2) num_blocks(2)
    nclr_data = struct.pack("<4sHHIIHH", b"RLCN", 0xFEFF, 0x0100, 16 + len(ttlp), 16, 1, 0)[:16]
    # Actually 4s H H I H H = 16 bytes
    nclr_data = struct.pack("<4sHHIHH", b"RLCN", 0xFEFF, 0x0100, 16 + len(ttlp), 16, 1) + ttlp

    nclr_path = tmp_path / "test.NCLR"
    nclr_path.write_bytes(nclr_data)

    # 2 tiles (8x8 each): tile 0 in Cell 0 (pal=0), tile 1 in Cell 1 (pal=1)
    header_bytes = (
        struct.pack("<4sHHIHH", b"RGCN", 0xFEFF, 0x0100, 16 + 32 + 64, 16, 1)
        + struct.pack("<4sIHHIIIII", b"RAHC", 32 + 64, 1, 2, 3, 0, 0, 64, 24)
    )
    meta = {
        "format": "NCGR",
        "is_cell_sheet": True,
        "is_8bpp": False,
        "num_tiles": 2,
        "num_cells": 2,
        "sheet_width": 32,
        "sheet_height": 16,
        "compression_layers": 0,
        "ncgr_path": str(tmp_path / "test.NCGR"),
        "nclr_path": str(nclr_path),
        "base_palette_index": 0,
        "occluded_tiles": {},
        "padding_byte": 0,
        "mapping_mode": 0,
        "components": [
            {
                "type": "cell",
                "cell_idx": 0,
                "min_x": 0,
                "min_y": 0,
                "width": 8,
                "height": 8,
                "canvas_x": 0,
                "canvas_y": 0,
                "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": 0, "pal": 0, "rot": 0, "hflip": 0, "vflip": 0}],
            },
            {
                "type": "cell",
                "cell_idx": 1,
                "min_x": 0,
                "min_y": 0,
                "width": 8,
                "height": 8,
                "canvas_x": 16,
                "canvas_y": 0,
                "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": 1, "pal": 1, "rot": 0, "hflip": 0, "vflip": 0}],
            },
        ],
        "header_bytes": header_bytes.hex(),
    }
    meta_path = tmp_path / "test.json"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    # Paint Cell 0 with (255,255,255) at (0,0) and (9,1,1) at (1,0)
    # Paint Cell 1 with (255,255,255) at (16,0) and (0,0,32) at (17,0)
    img = Image.new("RGBA", (32, 16), (0, 0, 0, 0))
    img.putpixel((0, 0), (255, 255, 255, 255))
    img.putpixel((1, 0), (9, 1, 1, 255))
    img.putpixel((16, 0), (255, 255, 255, 255))
    img.putpixel((17, 0), (0, 0, 32, 255))
    png_path = tmp_path / "test.png"
    img.save(png_path)

    out_ncgr = tmp_path / "out.NCGR"
    build_ncgr_sprite(png_path, meta_path, out_ncgr)

    raw = out_ncgr.read_bytes()
    tiles = raw[48:]  # 16 (RGCN) + 32 (RAHC)
    # Tile 0 byte 0: low nibble = px 0 (bright -> index 15 in subpal 0), high nibble = px 1 (dark -> index 1 in subpal 0)
    t0_px0 = tiles[0] & 0x0F
    t0_px1 = (tiles[0] >> 4) & 0x0F
    # Tile 1 byte 0: low nibble = px 0 (bright -> index 1 in subpal 1), high nibble = px 1 (dark -> index 15 in subpal 1)
    t1_px0 = tiles[32] & 0x0F
    t1_px1 = (tiles[32] >> 4) & 0x0F

    assert (t0_px0, t0_px1) == (15, 1), f"Cell 0 matched wrong subpalette: {(t0_px0, t0_px1)}"
    assert (t1_px0, t1_px1) == (1, 15), f"Cell 1 matched wrong subpalette: {(t1_px0, t1_px1)}"






