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


