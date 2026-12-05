"""Unit tests for NCER (Nitro Cell Resource) binary serialization and roundtrip."""

import os
import struct
import tempfile
import pytest

from src.graphics_engine import (
    build_ncer_file,
    rebuild_ncer_from_metadata,
    dump_ncgr_sprite,
    decompress_stream,
    OAM_SHAPES,
    WH_TO_OAM_SHAPE_SIZE,
)

pytestmark = pytest.mark.graphics

ORIG_NCER = "extracted rom/data/title/obj/obj_logo_new.NCER"
ORIG_NCGR = "extracted rom/data/title/obj/obj_logo_new.NCGR"
ORIG_NCLR = "extracted rom/data/title/obj/obj_logo_new.NCLR"
TRANSLATED_JSON = "translated image/title/obj/obj_logo_new.json"


def test_ncer_roundtrip_obj_logo_new(tmp_path):
    """Verify roundtrip: read obj_logo_new.NCER, decompress, parse with dump_ncgr_sprite metadata,
    rebuild with build_ncer_file, and verify that the rebuilt NCER produces identical cells, OAMs,
    coordinates, shapes, sizes, and tiles."""
    if not os.path.isfile(ORIG_NCER) or not os.path.isfile(ORIG_NCGR):
        pytest.skip(f"Original ROM sprite files not found at '{ORIG_NCER}'")

    out_png = os.path.join(tmp_path, "orig_logo.png")
    out_json = os.path.join(tmp_path, "orig_logo.json")
    meta = dump_ncgr_sprite(ORIG_NCGR, ORIG_NCLR, out_png, out_json, ncer_path=ORIG_NCER)

    assert meta["is_cell_sheet"] is True
    assert "components" in meta

    # Rebuild NCER using build_ncer_file
    rebuilt_ncer_path = os.path.join(tmp_path, "rebuilt_logo.NCER")
    mapping_mode = meta.get("mapping_mode", 2)
    comp_layers = meta.get("compression_layers", 1)
    labels = meta.get("labels")

    rebuilt_bytes = build_ncer_file(
        components=meta["components"],
        out_ncer_path=rebuilt_ncer_path,
        mapping_mode=mapping_mode,
        compression_layers=comp_layers,
        labels=labels,
    )
    assert os.path.isfile(rebuilt_ncer_path)
    assert len(rebuilt_bytes) > 0

    # Decompress both and assert byte-for-byte match
    orig_raw = open(ORIG_NCER, "rb").read()
    orig_decomp, orig_layers = decompress_stream(orig_raw)
    reb_decomp, reb_layers = decompress_stream(rebuilt_bytes)

    assert reb_layers == orig_layers
    assert len(reb_decomp) == len(orig_decomp)
    assert reb_decomp == orig_decomp

    # Now re-dump with dump_ncgr_sprite using the rebuilt NCER
    redump_png = os.path.join(tmp_path, "redump_logo.png")
    redump_json = os.path.join(tmp_path, "redump_logo.json")
    remeta = dump_ncgr_sprite(ORIG_NCGR, ORIG_NCLR, redump_png, redump_json, ncer_path=rebuilt_ncer_path)

    orig_cells = [c for c in meta["components"] if c.get("type") == "cell"]
    reb_cells = [c for c in remeta["components"] if c.get("type") == "cell"]

    assert len(orig_cells) == len(reb_cells)
    for i in range(len(orig_cells)):
        c_orig = orig_cells[i]
        c_reb = reb_cells[i]
        assert c_orig["cell_idx"] == c_reb["cell_idx"]
        assert c_orig["min_x"] == c_reb["min_x"]
        assert c_orig["min_y"] == c_reb["min_y"]
        assert c_orig["width"] == c_reb["width"]
        assert c_orig["height"] == c_reb["height"]
        assert len(c_orig["oams"]) == len(c_reb["oams"])

        for o_orig, o_reb in zip(c_orig["oams"], c_reb["oams"]):
            assert o_orig["x"] == o_reb["x"]
            assert o_orig["y"] == o_reb["y"]
            assert o_orig["w"] == o_reb["w"]
            assert o_orig["h"] == o_reb["h"]
            assert o_orig["tile"] == o_reb["tile"]
            assert o_orig["pal"] == o_reb["pal"]
            assert o_orig["rot"] == o_reb["rot"]
            assert o_orig["hflip"] == o_reb["hflip"]
            assert o_orig["vflip"] == o_reb["vflip"]


def test_rebuild_ncer_from_metadata(tmp_path):
    """Verify rebuild_ncer_from_metadata rebuilds an NCER from a JSON metadata file."""
    meta_json = "extracted image/title/obj/obj_logo_new.json" if os.path.isfile("extracted image/title/obj/obj_logo_new.json") else TRANSLATED_JSON
    if not os.path.isfile(meta_json):
        pytest.skip(f"Metadata JSON not found at '{meta_json}'")

    out_ncer = os.path.join(tmp_path, "from_meta.NCER")
    data = rebuild_ncer_from_metadata(meta_json, out_ncer)

    assert os.path.isfile(out_ncer)
    assert os.path.getsize(out_ncer) == len(data)

    decomp, layers = decompress_stream(data)
    assert decomp[:4] == b"RECN"

    # If original NCER is present, verify decompressed byte equivalence
    if os.path.isfile(ORIG_NCER) and meta_json == "extracted image/title/obj/obj_logo_new.json":
        orig_decomp, _ = decompress_stream(open(ORIG_NCER, "rb").read())
        assert decomp == orig_decomp

    # Also test translated JSON if present
    if os.path.isfile(TRANSLATED_JSON):
        out_trans_ncer = os.path.join(tmp_path, "from_trans_meta.NCER")
        trans_data = rebuild_ncer_from_metadata(TRANSLATED_JSON, out_trans_ncer)
        assert os.path.isfile(out_trans_ncer)
        trans_decomp, _ = decompress_stream(trans_data)
        assert trans_decomp[:4] == b"RECN"


def test_build_ncer_synthetic_various_shapes(tmp_path):
    """Verify build_ncer_file with synthetic cells covering all OAM shapes, negative coordinates, and flips."""
    # Test all 12 standard OAM dimensions
    test_dimensions = list(WH_TO_OAM_SHAPE_SIZE.keys())
    oams = []
    for idx, (w, h) in enumerate(test_dimensions):
        oams.append({
            "x": -30 + idx * 8,
            "y": -10 + idx * 4,
            "w": w,
            "h": h,
            "tile": idx * 8,
            "pal": idx % 16,
            "rot": 0,
            "hflip": idx % 2,
            "vflip": (idx // 2) % 2,
        })

    components = [
        {"type": "cell", "cell_idx": 0, "cell_attr": 42, "oams": oams[:6], "label": "CustomCell0"},
        {"type": "cell", "cell_idx": 1, "cell_attr": 99, "oams": oams[6:], "label": "CustomCell1"},
        {"type": "uncovered", "cell_idx": -1, "oams": []},
    ]

    out_path = os.path.join(tmp_path, "synthetic.NCER")
    raw_bytes = build_ncer_file(
        components,
        out_ncer_path=out_path,
        mapping_mode=0,
        compression_layers=0,
    )

    assert os.path.isfile(out_path)
    assert len(raw_bytes) % 4 == 0  # 4-byte alignment rule

    # Check header
    magic, endian, version, total_size, hdr_size, num_blocks = struct.unpack("<4sHHIHH", raw_bytes[:16])
    assert magic == b"RECN"
    assert endian == 0xFEFF
    assert version == 0x0100
    assert total_size == len(raw_bytes)
    assert hdr_size == 16
    assert num_blocks == 3

    # Check Block 0: CEBK
    cebk_magic, cebk_size = struct.unpack("<4sI", raw_bytes[16:24])
    assert cebk_magic == b"KBEC"
    assert cebk_size % 4 == 0

    num_cells = struct.unpack("<H", raw_bytes[24:26])[0]
    assert num_cells == 2

    # Check cell entries
    cell_data_off = struct.unpack("<I", raw_bytes[28:32])[0]
    cell_start = 16 + 8 + cell_data_off
    n0, attr0, oam_off0 = struct.unpack("<HHI", raw_bytes[cell_start : cell_start + 8])
    assert n0 == 6
    assert attr0 == 42
    assert oam_off0 == 0

    n1, attr1, oam_off1 = struct.unpack("<HHI", raw_bytes[cell_start + 8 : cell_start + 16])
    assert n1 == 6
    assert attr1 == 99
    assert oam_off1 == 6 * 6

    # Check Block 1: LABL
    labl_start = 16 + cebk_size
    labl_magic, labl_size = struct.unpack("<4sI", raw_bytes[labl_start : labl_start + 8])
    assert labl_magic == b"LBAL"
    assert labl_size % 4 == 0

    labl_payload = raw_bytes[labl_start + 8 : labl_start + labl_size]
    off0, off1 = struct.unpack("<II", labl_payload[:8])
    str_base = 8
    s0 = labl_payload[str_base + off0 : labl_payload.find(b"\x00", str_base + off0)].decode("latin1")
    s1 = labl_payload[str_base + off1 : labl_payload.find(b"\x00", str_base + off1)].decode("latin1")
    assert s0 == "CustomCell0"
    assert s1 == "CustomCell1"

    # Check Block 2: UEXT
    uext_start = labl_start + labl_size
    uext_magic, uext_size = struct.unpack("<4sI", raw_bytes[uext_start : uext_start + 8])
    assert uext_magic == b"TXEU"
    assert uext_size == 12
    assert raw_bytes[uext_start + 8 : uext_start + 12] == b"\x00\x00\x00\x00"


def test_build_ncer_compression_layers(tmp_path):
    """Verify build_ncer_file compression options (uncompressed, 1-layer, 2-layer)."""
    components = [
        {"cell_idx": 0, "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": 0}]}
    ]

    # Uncompressed
    uncomp = build_ncer_file(components, compression_layers=0)
    assert uncomp[:4] == b"RECN"

    # 1 layer
    comp1 = build_ncer_file(components, compression_layers=1)
    assert comp1[0] == 0x10
    decomp1, layers1 = decompress_stream(comp1)
    assert layers1 == 1
    assert decomp1 == uncomp

    # 2 layers
    comp2 = build_ncer_file(components, compression_layers=2)
    assert comp2[0] == 0x10
    decomp2, layers2 = decompress_stream(comp2)
    assert layers2 == 2
    assert decomp2 == uncomp


def _make_minimal_ncgr(num_tiles: int = 4) -> bytes:
    """Builds a minimal valid uncompressed 4bpp NCGR binary for unit tests."""
    tiles_data = bytes([0x11] * (num_tiles * 32))
    rahc_size = 32 + len(tiles_data)
    total_size = 16 + rahc_size
    header = struct.pack("<4sHHIHH", b"RGCN", 0xFEFF, 0x0101, total_size, 16, 1)
    rahc = struct.pack(
        "<4sIHHIIIII",
        b"RAHC",
        rahc_size,
        0xFFFF,
        0xFFFF,
        3,  # 4bpp
        0,
        0,
        len(tiles_data),
        24,
    )
    return header + rahc + tiles_data


def _parse_ncer_blocks(raw_ncer: bytes) -> tuple[int, list[tuple[int, int, int]], bytes, bytes]:
    """Extracts (num_cells, cell_entries, oam_pool, labl_payload) from an NCER stream."""
    decomp, _ = decompress_stream(raw_ncer)
    cebk_idx = decomp.find(b"KBEC")
    assert cebk_idx != -1
    cebk_size = struct.unpack_from("<I", decomp, cebk_idx + 4)[0]
    num_cells, _, cell_off = struct.unpack_from("<HHI", decomp, cebk_idx + 8)
    cell_start = cebk_idx + 8 + cell_off
    entries = [
        struct.unpack_from("<HHI", decomp, cell_start + i * 8)
        for i in range(num_cells)
    ]
    oam_start = cell_start + num_cells * 8
    oam_pool = decomp[oam_start : cebk_idx + cebk_size]

    labl_idx = decomp.find(b"LBAL")
    labl_payload = b""
    if labl_idx != -1:
        labl_size = struct.unpack_from("<I", decomp, labl_idx + 4)[0]
        labl_payload = decomp[labl_idx + 8 : labl_idx + labl_size]
    return num_cells, entries, oam_pool, labl_payload


def test_ncer_preserves_trailing_and_middle_empty_cells(tmp_path):
    """Regression: 0-OAM cells (especially trailing cells like exicon.NCER cell 80) must survive dump & rebuild."""
    import json

    ncgr_path = tmp_path / "sample.NCGR"
    ncer_path = tmp_path / "sample.NCER"
    ncgr_path.write_bytes(_make_minimal_ncgr(4))

    components = [
        {"type": "cell", "cell_idx": 0, "cell_attr": 1, "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": 0}], "label": "Cell0"},
        {"type": "cell", "cell_idx": 1, "cell_attr": 2, "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": 1}], "label": "Cell1"},
        {"type": "cell", "cell_idx": 2, "cell_attr": 3, "oams": [], "label": "EmptyMid"},
        {"type": "cell", "cell_idx": 3, "cell_attr": 4, "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": 2}], "label": "Cell3"},
        {"type": "cell", "cell_idx": 4, "cell_attr": 5, "oams": [], "label": "EmptyTail"},
    ]
    build_ncer_file(components, out_ncer_path=ncer_path, mapping_mode=0, compression_layers=0)

    out_png = tmp_path / "sample.png"
    out_json = tmp_path / "sample.json"
    meta = dump_ncgr_sprite(ncgr_path, None, out_png, out_json, ncer_path=ncer_path)

    assert meta["num_cells"] == 5
    cell_map = {c["cell_idx"]: c for c in meta["components"] if c.get("type") == "cell"}
    assert set(cell_map.keys()) == {0, 1, 2, 3, 4}
    assert cell_map[2]["oams"] == []
    assert cell_map[4]["oams"] == []
    assert meta["labels"] == ["Cell0", "Cell1", "EmptyMid", "Cell3", "EmptyTail"]

    rebuilt_path = tmp_path / "rebuilt.NCER"
    rebuilt_bytes = rebuild_ncer_from_metadata(out_json, rebuilt_path)
    num_cells, entries, _, _ = _parse_ncer_blocks(rebuilt_bytes)
    assert num_cells == 5
    assert entries[2][0] == 0 and entries[2][1] == 3
    assert entries[4][0] == 0 and entries[4][1] == 5

    # Legacy metadata JSON missing trailing empty cell and num_cells must still recover num_cells from original NCER
    legacy_meta = json.loads(out_json.read_text(encoding="utf-8"))
    legacy_meta.pop("num_cells", None)
    legacy_meta.pop("labels", None)
    legacy_meta["components"] = [c for c in legacy_meta["components"] if c.get("oams")]
    legacy_json = tmp_path / "legacy.json"
    legacy_json.write_text(json.dumps(legacy_meta), encoding="utf-8")

    legacy_rebuilt_path = tmp_path / "legacy_rebuilt.NCER"
    legacy_bytes = rebuild_ncer_from_metadata(legacy_json, legacy_rebuilt_path)
    legacy_num_cells, legacy_entries, _, _ = _parse_ncer_blocks(legacy_bytes)
    assert legacy_num_cells == 5
    assert legacy_entries[4][0] == 0


def test_ncer_preserves_partial_and_empty_labl(tmp_path):
    """Regression: LABL chunks with fewer labels than num_cells (or 0 labels) must not corrupt label strings."""
    ncgr_path = tmp_path / "partial.NCGR"
    ncgr_path.write_bytes(_make_minimal_ncgr(8))

    # Case 1: 6 cells but only 3 labels (mirrors Common.NCER 12/38 and bticon.NCER 38/39)
    partial_ncer = tmp_path / "partial.NCER"
    comps = [
        {"type": "cell", "cell_idx": i, "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": i}]}
        for i in range(6)
    ]
    build_ncer_file(
        comps,
        out_ncer_path=partial_ncer,
        mapping_mode=0,
        compression_layers=0,
        labels=["Shadow", "Cursor", "Finger0"],
    )

    out_png = tmp_path / "partial.png"
    out_json = tmp_path / "partial.json"
    meta = dump_ncgr_sprite(ncgr_path, None, out_png, out_json, ncer_path=partial_ncer)
    assert meta["labels"] == ["Shadow", "Cursor", "Finger0"]

    rebuilt_partial = tmp_path / "partial_rebuilt.NCER"
    rebuilt_bytes = rebuild_ncer_from_metadata(out_json, rebuilt_partial)
    orig_decomp, _ = decompress_stream(partial_ncer.read_bytes())
    reb_decomp, _ = decompress_stream(rebuilt_bytes)
    assert reb_decomp == orig_decomp

    # Case 2: Empty LABL chunk (0 labels for 4 cells)
    empty_labl_ncer = tmp_path / "empty_labl.NCER"
    build_ncer_file(
        comps[:4],
        out_ncer_path=empty_labl_ncer,
        mapping_mode=0,
        compression_layers=0,
        labels=[],
    )
    meta2 = dump_ncgr_sprite(
        ncgr_path,
        None,
        tmp_path / "empty_labl.png",
        tmp_path / "empty_labl.json",
        ncer_path=empty_labl_ncer,
    )
    assert meta2["labels"] == []
    rebuilt_empty = rebuild_ncer_from_metadata(tmp_path / "empty_labl.json", tmp_path / "empty_labl_rebuilt.NCER")
    _, _, _, labl_payload = _parse_ncer_blocks(rebuilt_empty)
    assert labl_payload == b""


def test_ncer_roundtrip_clean_rom_exicon_common_bticon(tmp_path):
    """Regression against clean retail ROM: exicon (trailing empty cell 80), Common (12/38 labels), bticon (38/39 labels)."""
    base_rom_path = "rom/Chrono Trigger (Europe) (En,Fr).nds"
    if not os.path.isfile(base_rom_path):
        pytest.skip(f"Clean base ROM not found at '{base_rom_path}'")

    import ndspy.rom

    rom = ndspy.rom.NintendoDSRom.fromFile(base_rom_path)
    cases = [
        ("menu/obj/exicon", 81, 81, [80]),
        ("Common/Common", 38, 12, []),
        ("menu/obj/bticon", 39, 38, []),
    ]

    for stem, expected_cells, expected_labels, expected_empty_idxs in cases:
        sub = tmp_path / stem.replace("/", "_")
        sub.mkdir(parents=True, exist_ok=True)
        ncgr_p = sub / "sprite.NCGR"
        ncer_p = sub / "sprite.NCER"
        nclr_p = sub / "sprite.NCLR"
        ncgr_p.write_bytes(rom.getFileByName(f"{stem}.NCGR"))
        ncer_p.write_bytes(rom.getFileByName(f"{stem}.NCER"))
        nclr_p.write_bytes(rom.getFileByName(f"{stem}.NCLR"))

        out_png = sub / "sprite.png"
        out_json = sub / "sprite.json"
        meta = dump_ncgr_sprite(ncgr_p, nclr_p, out_png, out_json, ncer_path=ncer_p)
        assert meta["num_cells"] == expected_cells
        assert len(meta["labels"]) == expected_labels

        rebuilt_p = sub / "rebuilt.NCER"
        rebuilt_bytes = rebuild_ncer_from_metadata(out_json, rebuilt_p)

        orig_ncells, orig_entries, orig_oams, _ = _parse_ncer_blocks(ncer_p.read_bytes())
        reb_ncells, reb_entries, reb_oams, _ = _parse_ncer_blocks(rebuilt_bytes)
        assert reb_ncells == orig_ncells == expected_cells
        assert reb_entries == orig_entries
        assert reb_oams == orig_oams
        for idx in expected_empty_idxs:
            assert reb_entries[idx][0] == 0

        # Re-dump with rebuilt NCER and ensure labels are completely intact (no drift on repeated rebuilds)
        remeta = dump_ncgr_sprite(ncgr_p, nclr_p, sub / "re.png", sub / "re.json", ncer_path=rebuilt_p)
        assert remeta["num_cells"] == expected_cells
        assert remeta["labels"] == meta["labels"]


def test_all_translated_sprite_jsons_preserve_rom_cell_count_and_labels(tmp_path):
    """Whole-workspace guard: every tracked translated sprite JSON must preserve retail ROM num_cells and LABL labels."""
    import json
    from pathlib import Path

    base_rom_path = "rom/Chrono Trigger (Europe) (En,Fr).nds"
    if not os.path.isfile(base_rom_path):
        pytest.skip(f"Clean base ROM not found at '{base_rom_path}'")

    import ndspy.rom
    from src.graphics.sprites import _parse_ncer_labels

    rom = ndspy.rom.NintendoDSRom.fromFile(base_rom_path)
    translated_root = Path("translated image")
    checked = 0

    for json_path in sorted(translated_root.rglob("*.json")):
        meta = json.loads(json_path.read_text(encoding="utf-8"))
        if not meta.get("is_cell_sheet"):
            continue
        rel_ncer = json_path.relative_to(translated_root).with_suffix(".NCER").as_posix()
        orig_raw = rom.getFileByName(rel_ncer)
        orig_ncells, _, _, orig_labl_payload = _parse_ncer_blocks(orig_raw)
        orig_labels = _parse_ncer_labels(orig_labl_payload, max(orig_ncells, len(orig_labl_payload) // 4))

        assert meta.get("num_cells") == orig_ncells, (
            f"{json_path} num_cells={meta.get('num_cells')} != ROM {orig_ncells}"
        )
        present_idxs = {c["cell_idx"] for c in meta.get("components", []) if c.get("type") == "cell"}
        assert present_idxs == set(range(orig_ncells)), (
            f"{json_path} missing cells: {sorted(set(range(orig_ncells)) - present_idxs)}"
        )

        rebuilt_p = tmp_path / f"{json_path.stem}.NCER"
        rebuilt_bytes = rebuild_ncer_from_metadata(json_path, rebuilt_p)
        reb_ncells, _, _, reb_labl_payload = _parse_ncer_blocks(rebuilt_bytes)
        reb_labels = _parse_ncer_labels(reb_labl_payload, max(reb_ncells, len(reb_labl_payload) // 4))

        assert reb_ncells == orig_ncells, f"{rel_ncer}: rebuilt {reb_ncells} cells != ROM {orig_ncells}"
        assert reb_labels == orig_labels, f"{rel_ncer}: rebuilt LABL mismatch"
        checked += 1

    assert checked >= 6, f"Expected at least 6 translated sprite sheets, found {checked}"


def _extract_ncgr_tiles(raw_ncgr: bytes) -> bytes:
    """Decompresses an NCGR stream and returns its raw tile payload bytes."""
    decomp, _ = decompress_stream(raw_ncgr)
    rahc_idx = decomp.find(b"RAHC")
    assert rahc_idx != -1
    _, _, _, _, _, _, _, data_sz, data_off = struct.unpack("<4sIHHIIIII", decomp[rahc_idx : rahc_idx + 32])
    start = rahc_idx + 8 + data_off
    return decomp[start : start + data_sz]


def test_build_ncer_and_ncgr_reject_misaligned_tiles(tmp_path):
    """Regression: mapping_mode=2 (tile_multiplier=4) must reject unaligned OAM tile indices."""
    import json
    from PIL import Image
    from src.graphics_engine import GraphicsEngineError, build_ncgr_sprite

    for bad_tile in (9, 42):
        components = [
            {
                "type": "cell",
                "cell_idx": 0,
                "min_x": 0,
                "min_y": 0,
                "width": 16,
                "height": 8,
                "canvas_x": 0,
                "canvas_y": 0,
                "oams": [{"x": 0, "y": 0, "w": 16, "h": 8, "tile": bad_tile}],
            }
        ]
        with pytest.raises(GraphicsEngineError, match="not aligned"):
            build_ncer_file(components, mapping_mode=2, compression_layers=0)

        png_path = tmp_path / f"bad_{bad_tile}.png"
        json_path = tmp_path / f"bad_{bad_tile}.json"
        Image.new("P", (16, 8), 0).save(png_path)
        meta = {
            "format": "NCGR",
            "is_cell_sheet": True,
            "is_8bpp": False,
            "num_tiles": 48,
            "mapping_mode": 2,
            "compression_layers": 0,
            "components": components,
            "header_bytes": _make_minimal_ncgr(48)[:48].hex(),
        }
        json_path.write_text(json.dumps(meta), encoding="utf-8")
        with pytest.raises(GraphicsEngineError, match="not aligned"):
            build_ncgr_sprite(png_path, json_path, tmp_path / f"bad_{bad_tile}.NCGR")


def test_build_ncgr_pads_1d_mapping_num_tiles_to_multiplier(tmp_path):
    """Regression: 1D-mapped NCGR data_size must be padded to tile_multiplier * tile_bytes."""
    import json
    from PIL import Image
    from src.graphics_engine import build_ncgr_sprite

    png_path = tmp_path / "pad.png"
    json_path = tmp_path / "pad.json"
    out_ncgr = tmp_path / "pad.NCGR"
    Image.new("P", (16, 8), 0).save(png_path)
    meta = {
        "format": "NCGR",
        "is_cell_sheet": True,
        "is_8bpp": False,
        "num_tiles": 57,
        "mapping_mode": 2,
        "compression_layers": 0,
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
                "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": 0}],
            }
        ],
        "header_bytes": _make_minimal_ncgr(57)[:48].hex(),
    }
    json_path.write_text(json.dumps(meta), encoding="utf-8")

    info = build_ncgr_sprite(png_path, json_path, out_ncgr)
    assert info["num_tiles"] == 60
    tiles_data = _extract_ncgr_tiles(out_ncgr.read_bytes())
    assert len(tiles_data) == 60 * 32
    assert len(tiles_data) % 128 == 0


def test_build_ncgr_extracts_edited_foreground_overlapping_oam(tmp_path):
    """Regression: Pass 2 preserves unedited occluded_tiles and extracts edited foreground overlapping OAMs."""
    import json
    from PIL import Image
    from src.graphics_engine import build_ncgr_sprite

    # Tile 0..1: foreground 16x8 OAM (y=4, overlapping OAM 1)
    # Tile 4..7: background 16x16 OAM (y=0)
    # In cell 0, tile 0 & 1 of OAM 0 overlap OAM 1's bottom half (tiles 6 & 7).
    orig_fg_tile0 = bytes([0x11] * 32)  # solid color 1
    orig_fg_tile1 = bytes([0x22] * 32)  # solid color 2
    bg_tile6 = bytes([0x33] * 32)       # solid color 3
    bg_tile7 = bytes([0x33] * 32)

    png_path = tmp_path / "overlap.png"
    json_path = tmp_path / "overlap.json"
    img = Image.new("P", (16, 16), 0)
    colors = []
    for i in range(16):
        colors.extend([i * 16, i * 16, i * 16])
    colors.extend([0] * (256 * 3 - len(colors)))
    img.putpalette(colors)

    # Render background 16x16 (tiles 4..7) with color 3, and foreground 16x8 at y=8 with color 1 (left) and color 2 (right)
    for y in range(16):
        for x in range(16):
            img.putpixel((x, y), 3)
    for y in range(8, 16):
        for x in range(8):
            img.putpixel((x, y), 1)
        for x in range(8, 16):
            img.putpixel((x, y), 2)
    img.save(png_path)

    meta = {
        "format": "NCGR",
        "is_cell_sheet": True,
        "is_8bpp": False,
        "num_tiles": 8,
        "mapping_mode": 2,
        "compression_layers": 0,
        "occluded_tiles": {
            "0": orig_fg_tile0.hex(),
            "1": orig_fg_tile1.hex(),
            "6": bg_tile6.hex(),
            "7": bg_tile7.hex(),
        },
        "components": [
            {
                "type": "cell",
                "cell_idx": 0,
                "min_x": 0,
                "min_y": 0,
                "width": 16,
                "height": 16,
                "canvas_x": 0,
                "canvas_y": 0,
                "oams": [
                    {"x": 0, "y": 8, "w": 16, "h": 8, "tile": 0},
                    {"x": 0, "y": 0, "w": 16, "h": 16, "tile": 4},
                ],
            }
        ],
        "header_bytes": _make_minimal_ncgr(8)[:48].hex(),
    }
    json_path.write_text(json.dumps(meta), encoding="utf-8")

    # 1. Unedited PNG preserves occluded_tiles byte-for-byte
    out_unedited = tmp_path / "unedited.NCGR"
    build_ncgr_sprite(png_path, json_path, out_unedited)
    tiles_u = _extract_ncgr_tiles(out_unedited.read_bytes())
    assert tiles_u[0:32] == orig_fg_tile0
    assert tiles_u[32:64] == orig_fg_tile1
    assert tiles_u[6 * 32 : 7 * 32] == bg_tile6
    assert tiles_u[7 * 32 : 8 * 32] == bg_tile7

    # 2. Edited PNG: replace left foreground tile with color 5 and transparent holes (background color 3)
    for y in range(8, 16):
        for x in range(8):
            img.putpixel((x, y), 5 if (x + y) % 2 == 0 else 3)
    edited_png = tmp_path / "overlap_edited.png"
    img.save(edited_png)

    out_edited = tmp_path / "edited.NCGR"
    build_ncgr_sprite(edited_png, json_path, out_edited)
    tiles_e = _extract_ncgr_tiles(out_edited.read_bytes())
    # Tile 0 must now contain color 5 where edited and 0 (transparent) where background color 3 showed through
    for py in range(8):
        for px in range(8):
            b = tiles_e[py * 4 + px // 2]
            v = (b >> 4) if (px % 2) else (b & 0x0F)
            expected_v = 5 if (px + (py + 8)) % 2 == 0 else 0
            assert v == expected_v, f"Tile 0 pixel ({px},{py}) = {v}, expected {expected_v}"
    # Tile 1 (unedited) and lower OAM's tiles 6 & 7 must remain intact
    assert tiles_e[32:64] == orig_fg_tile1
    assert tiles_e[6 * 32 : 7 * 32] == bg_tile6
    assert tiles_e[7 * 32 : 8 * 32] == bg_tile7


def test_build_ncgr_rgba_black_maps_to_visible_index(tmp_path):
    """Regression: 4bpp RGBA pure black (0,0,0,255) must map to visible subpalette index 1, not zero-padded index 16."""
    import json
    from PIL import Image
    from src.graphics_engine import build_ncgr_sprite

    nclr_path = "extracted rom/data/menu/obj/icon.NCLR"
    if not os.path.isfile(nclr_path):
        pytest.skip(f"Palette not found at '{nclr_path}'")

    png_path = tmp_path / "rgba_black.png"
    json_path = tmp_path / "rgba_black.json"
    out_ncgr = tmp_path / "rgba_black.NCGR"

    img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    for y in range(8):
        for x in range(8):
            img.putpixel((x, y), (0, 0, 0, 255) if (x + y) % 2 == 0 else (255, 255, 255, 255))
    img.save(png_path)

    meta = {
        "format": "NCGR",
        "is_cell_sheet": True,
        "is_8bpp": False,
        "num_tiles": 4,
        "mapping_mode": 2,
        "compression_layers": 0,
        "nclr_path": nclr_path,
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
                "oams": [{"x": 0, "y": 0, "w": 8, "h": 8, "tile": 0, "pal": 0}],
            }
        ],
        "header_bytes": _make_minimal_ncgr(4)[:48].hex(),
    }
    json_path.write_text(json.dumps(meta), encoding="utf-8")

    build_ncgr_sprite(png_path, json_path, out_ncgr)
    tiles_data = _extract_ncgr_tiles(out_ncgr.read_bytes())
    for py in range(8):
        for px in range(8):
            b = tiles_data[py * 4 + px // 2]
            v = (b >> 4) if (px % 2) else (b & 0x0F)
            expected = 1 if (px + py) % 2 == 0 else 7
            assert v == expected, f"Pixel ({px},{py}) = {v}, expected {expected}"


def test_translated_cell_sheets_alignment_and_rebuilt_text(tmp_path):
    """Audit all translated cell sheets for alignment and verify fldicon/icon text & padding fixes."""
    import json
    from pathlib import Path
    from src.graphics_engine import build_ncgr_sprite

    translated_root = Path("translated image")
    for json_path in sorted(translated_root.rglob("*.json")):
        meta = json.loads(json_path.read_text(encoding="utf-8"))
        if meta.get("format") != "NCGR" or not meta.get("is_cell_sheet"):
            continue
        mult = 1 << meta.get("mapping_mode", 0)
        for comp in meta.get("components", []):
            if comp.get("type") == "uncovered" or comp.get("cell_idx", 0) < 0:
                continue
            for o in comp.get("oams", []):
                assert o["tile"] % mult == 0, (
                    f"{json_path} cell {comp.get('cell_idx')} has unaligned tile {o['tile']} (mult={mult})"
                )

    def _tile_nibbles(tiles_bytes: bytes, tile_idx: int) -> set[int]:
        tb = tiles_bytes[tile_idx * 32 : (tile_idx + 1) * 32]
        return {(b & 0x0F) for b in tb} | {(b >> 4) for b in tb}

    for stem, expected_tiles in [("menu/obj/fldicon", 64), ("menu/obj/icon", 364)]:
        png_p = translated_root / f"{stem}.png"
        json_p = translated_root / f"{stem}.json"
        if not png_p.is_file() or not json_p.is_file():
            pytest.skip(f"Translated asset not found: {png_p}")
        out_ncgr = tmp_path / f"{Path(stem).stem}.NCGR"
        out_ncer = tmp_path / f"{Path(stem).stem}.NCER"
        info = build_ncgr_sprite(png_p, json_p, out_ncgr)
        rebuild_ncer_from_metadata(json_p, out_ncer)
        assert info["num_tiles"] == expected_tiles
        tiles_data = _extract_ncgr_tiles(out_ncgr.read_bytes())
        assert len(tiles_data) == expected_tiles * 32

        if stem.endswith("fldicon"):
            # ОЗ (tiles 40..41) and ДЕЙСТВИЕ (tiles 0..3) must not be solid 0xCC padding
            assert tiles_data[40 * 32 : 41 * 32] != bytes([0xCC] * 32)
            assert tiles_data[41 * 32 : 42 * 32] != bytes([0xCC] * 32)
            assert tiles_data[3 * 32 : 4 * 32] != bytes([0xCC] * 32)
            assert 1 in _tile_nibbles(tiles_data, 0), "fldicon tile 0 (ДЕЙСТВИЕ) missing black outline index 1"
            # ПРЫЖОК overlapping tiles 49..50 must differ from original English WARP occluded_tiles
            meta = json.loads(json_p.read_text(encoding="utf-8"))
            assert tiles_data[49 * 32 : 50 * 32] != bytes.fromhex(meta["occluded_tiles"]["49"])
            assert tiles_data[50 * 32 : 51 * 32] != bytes.fromhex(meta["occluded_tiles"]["50"])
        elif stem.endswith("icon"):
            assert 1 in _tile_nibbles(tiles_data, 248), "icon tile 248 (ПРЫЖОК) missing black outline index 1"
            meta = json.loads(json_p.read_text(encoding="utf-8"))
            assert tiles_data[249 * 32 : 250 * 32] != bytes.fromhex(meta["occluded_tiles"]["249"])
            assert tiles_data[250 * 32 : 251 * 32] != bytes.fromhex(meta["occluded_tiles"]["250"])


