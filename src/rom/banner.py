"""Nintendo DS ROM banner (banner.bin) parser, icon codec, and builder.

Supports:
- NDS banner v1 (0x0001, 2112 bytes) with v2/v3/v103 CRC-16 compatibility.
- Localized 1-3 line UTF-16LE titles (title, optional subtitle, optional publisher).
- 32x32 4bpp icon with 16-color BGR555 palette (index 0 transparent).
- Byte-exact roundtrip for unmodified banners.
"""

from __future__ import annotations

import json
import os
import struct
from typing import Any

import ndspy._common
from PIL import Image

from src.core.exceptions import RomError
from src.graphics.palette import (
    bgr555_to_rgb,
    match_color_to_palette,
    rgb_to_bgr555,
)

__all__ = [
    "BANNER_ICON_SIZE",
    "BANNER_LANGUAGES_V1",
    "BANNER_LANGUAGES_V2",
    "BANNER_LANGUAGES_V3",
    "BANNER_MAX_TITLE_CHARS",
    "BANNER_TITLE_SLOT_BYTES",
    "BANNER_V1_SIZE",
    "BANNER_V2_SIZE",
    "BANNER_V3_SIZE",
    "build_banner",
    "build_banner_bytes",
    "decode_banner_icon",
    "dump_banner",
    "encode_banner_icon",
    "format_banner_title",
    "parse_banner",
    "parse_banner_title",
    "recompute_banner_crcs",
]

BANNER_V1_SIZE = 0x840  # 2112 bytes
BANNER_V2_SIZE = 0x940
BANNER_V3_SIZE = 0xA40
BANNER_ICON_SIZE = 32
BANNER_TITLE_SLOT_BYTES = 256
BANNER_MAX_TITLE_CHARS = 127  # 254 bytes UTF-16LE + 2-byte NUL terminator

BANNER_LANGUAGES_V1 = ("ja", "en", "fr", "de", "it", "es")
BANNER_LANGUAGES_V2 = (*BANNER_LANGUAGES_V1, "zh")
BANNER_LANGUAGES_V3 = (*BANNER_LANGUAGES_V2, "ko")

_ICON_TILES_OFFSET = 0x020
_ICON_TILES_SIZE = 0x200  # 16 tiles * 32 bytes (4bpp 8x8)
_ICON_PALETTE_OFFSET = 0x220
_ICON_PALETTE_SIZE = 0x020  # 16 colors * 2 bytes (BGR555)
_TITLES_OFFSET = 0x240


def _languages_for_banner(version: int, length: int) -> tuple[str, ...]:
    """Return the language codes supported by the given banner version and size."""
    if version >= 0x0003 and length >= BANNER_V3_SIZE:
        return BANNER_LANGUAGES_V3
    if version >= 0x0002 and length >= BANNER_V2_SIZE:
        return BANNER_LANGUAGES_V2
    return BANNER_LANGUAGES_V1


def parse_banner_title(raw: str) -> dict[str, str]:
    """Parse a raw NDS banner title string into title, subtitle, and publisher.

    Mapping:
    - "" -> empty fields
    - 1 line -> title only
    - 2 lines -> title + publisher
    - 3+ lines -> title + subtitle + publisher (remaining lines joined by '\\n')
    """
    cleaned = raw.rstrip("\x00")
    if not cleaned:
        return {"title": "", "subtitle": "", "publisher": ""}
    lines = cleaned.split("\n")
    if len(lines) == 1:
        return {"title": lines[0], "subtitle": "", "publisher": ""}
    if len(lines) == 2:
        return {"title": lines[0], "subtitle": "", "publisher": lines[1]}
    return {
        "title": lines[0],
        "subtitle": lines[1],
        "publisher": "\n".join(lines[2:]),
    }


def format_banner_title(entry: dict[str, str]) -> str:
    """Format structured banner metadata back into an NDS UTF-16LE title string.

    Raises:
        RomError: If the formatted text exceeds 3 lines or 254 bytes in UTF-16LE.
    """
    title = entry.get("title", "") or ""
    subtitle = entry.get("subtitle", "") or ""
    publisher = entry.get("publisher", "") or ""

    if subtitle:
        parts = [title, subtitle, publisher] if publisher else [title, subtitle]
    else:
        parts = [title, publisher] if publisher else [title]

    text = "\n".join(parts)
    if len(text.split("\n")) > 3:
        raise RomError(
            f"Banner title exceeds maximum of 3 lines: {text!r}"
        )

    encoded = text.encode("utf-16-le")
    if len(encoded) > BANNER_TITLE_SLOT_BYTES - 2:
        raise RomError(
            f"Banner title exceeds {BANNER_MAX_TITLE_CHARS} UTF-16 code units "
            f"({len(encoded)} bytes > {BANNER_TITLE_SLOT_BYTES - 2} bytes): {text!r}"
        )
    return text


def decode_banner_icon(banner_bytes: bytes) -> Image.Image:
    """Decode the 32x32 4bpp banner icon into an Indexed P Pillow image.

    Preserves the exact 16-color BGR555 palette and sets ``transparency=0``.
    """
    if len(banner_bytes) < _TITLES_OFFSET:
        raise RomError(
            f"Banner data too short for icon ({len(banner_bytes)} bytes < {_TITLES_OFFSET} bytes)."
        )

    pals_u16 = struct.unpack_from("<16H", banner_bytes, _ICON_PALETTE_OFFSET)
    palette_rgb = [bgr555_to_rgb(c) for c in pals_u16]

    pixels = [0] * (BANNER_ICON_SIZE * BANNER_ICON_SIZE)
    tiles_per_row = BANNER_ICON_SIZE // 8  # 4
    pos = _ICON_TILES_OFFSET

    for tile_y in range(tiles_per_row):
        for tile_x in range(tiles_per_row):
            base_x = tile_x * 8
            base_y = tile_y * 8
            for py in range(8):
                row_offset = (base_y + py) * BANNER_ICON_SIZE + base_x
                for px in range(0, 8, 2):
                    byte = banner_bytes[pos]
                    pos += 1
                    pixels[row_offset + px] = byte & 0x0F
                    pixels[row_offset + px + 1] = (byte >> 4) & 0x0F

    img = Image.new("P", (BANNER_ICON_SIZE, BANNER_ICON_SIZE))
    flat_palette: list[int] = []
    for r, g, b in palette_rgb:
        flat_palette.extend((r, g, b))
    flat_palette.extend([0] * (768 - len(flat_palette)))
    img.putpalette(flat_palette)
    img.putdata(pixels)
    img.info["transparency"] = 0
    return img


def _pack_icon_4bpp(indices: list[int], palette_rgb: list[tuple[int, int, int]]) -> tuple[bytes, bytes]:
    """Pack 32x32 palette indices (0..15) and 16 RGB colors into NDS banner icon bytes."""
    tile_buf = bytearray(_ICON_TILES_SIZE)
    tiles_per_row = BANNER_ICON_SIZE // 8  # 4
    pos = 0

    for tile_y in range(tiles_per_row):
        for tile_x in range(tiles_per_row):
            base_x = tile_x * 8
            base_y = tile_y * 8
            for py in range(8):
                row_offset = (base_y + py) * BANNER_ICON_SIZE + base_x
                for px in range(0, 8, 2):
                    lo = indices[row_offset + px] & 0x0F
                    hi = indices[row_offset + px + 1] & 0x0F
                    tile_buf[pos] = lo | (hi << 4)
                    pos += 1

    padded_rgb = list(palette_rgb[:16])
    while len(padded_rgb) < 16:
        padded_rgb.append((0, 0, 0))
    pal_u16 = [rgb_to_bgr555(r, g, b) for r, g, b in padded_rgb]
    pal_buf = struct.pack("<16H", *pal_u16)
    return bytes(tile_buf), pal_buf


def encode_banner_icon(image: Image.Image) -> tuple[bytes, bytes]:
    """Encode a 32x32 Pillow image into NDS banner 4bpp tile bytes and BGR555 palette bytes.

    - Indexed ``P`` images with pixel indices strictly in ``0..15`` preserve their palette
      directly (swapping a non-zero transparent index to ``0`` if present).
    - ``RGBA``, ``RGB``, or ``P`` images using indices >= 16 are converted via ``RGBA``:
      pixels with ``alpha < 128`` map strictly to index ``0``; opaque pixels are quantized
      to at most 15 colors in indices ``1..15``.
    """
    if image.size != (BANNER_ICON_SIZE, BANNER_ICON_SIZE):
        raise RomError(
            f"Banner icon must be {BANNER_ICON_SIZE}x{BANNER_ICON_SIZE} pixels, "
            f"got {image.size[0]}x{image.size[1]}."
        )

    if image.mode == "P":
        raw_pixels = list(image.get_flattened_data())
        if not raw_pixels or max(raw_pixels) < 16:
            raw_pal = image.getpalette() or []
            palette_rgb: list[tuple[int, int, int]] = []
            for i in range(16):
                base = i * 3
                if base + 2 < len(raw_pal):
                    palette_rgb.append((raw_pal[base], raw_pal[base + 1], raw_pal[base + 2]))
                else:
                    palette_rgb.append((0, 0, 0))

            trans = image.info.get("transparency")
            swap_idx: int | None = None
            if isinstance(trans, int) and 0 < trans < 16:
                swap_idx = trans
            elif isinstance(trans, (bytes, bytearray)):
                for i in range(min(16, len(trans))):
                    if trans[i] < 128:
                        if i > 0:
                            swap_idx = i
                        break

            indices = list(raw_pixels)
            if swap_idx is not None:
                palette_rgb[0], palette_rgb[swap_idx] = palette_rgb[swap_idx], palette_rgb[0]
                for idx_pos, px_val in enumerate(indices):
                    if px_val == 0:
                        indices[idx_pos] = swap_idx
                    elif px_val == swap_idx:
                        indices[idx_pos] = 0

            return _pack_icon_4bpp(indices, palette_rgb)

    rgba = image.convert("RGBA")
    rgba_pixels = list(rgba.get_flattened_data())
    opaque_rgbs = [(r, g, b) for r, g, b, a in rgba_pixels if a >= 128]
    unique_opaque = list(dict.fromkeys(opaque_rgbs))

    if len(unique_opaque) <= 15:
        pal_1_to_15 = unique_opaque
    else:
        strip = Image.new("RGB", (len(opaque_rgbs), 1))
        strip.putdata(opaque_rgbs)
        quant = strip.quantize(
            colors=15,
            method=Image.Quantize.MEDIANCUT,
            dither=Image.Dither.NONE,
        )
        qpal = quant.getpalette() or []
        pal_1_to_15 = [
            (qpal[i * 3], qpal[i * 3 + 1], qpal[i * 3 + 2])
            for i in range(min(15, len(qpal) // 3))
        ]

    palette_rgb = [(0, 0, 0)] + list(pal_1_to_15)
    color_cache: dict[tuple[int, int, int], int] = {}
    indices = []
    for r, g, b, a in rgba_pixels:
        if a < 128:
            indices.append(0)
        else:
            matched = match_color_to_palette(
                r, g, b, pal_1_to_15, color_cache=color_cache
            )
            indices.append(1 + matched)

    return _pack_icon_4bpp(indices, palette_rgb)


def recompute_banner_crcs(buf: bytearray) -> None:
    """Recompute all applicable NDS banner CRC-16 checksums in place."""
    if len(buf) < BANNER_V1_SIZE:
        raise RomError(
            f"Banner buffer too short ({len(buf)} bytes < {BANNER_V1_SIZE} bytes)."
        )

    version = struct.unpack_from("<H", buf, 0)[0]
    crc1 = ndspy._common.crc16(bytes(buf[0x020:BANNER_V1_SIZE]))
    struct.pack_into("<H", buf, 0x002, crc1)

    if version >= 0x0002 and len(buf) >= BANNER_V2_SIZE:
        crc2 = ndspy._common.crc16(bytes(buf[0x020:BANNER_V2_SIZE]))
        struct.pack_into("<H", buf, 0x004, crc2)

    if version >= 0x0003 and len(buf) >= BANNER_V3_SIZE:
        crc3 = ndspy._common.crc16(bytes(buf[0x020:BANNER_V3_SIZE]))
        struct.pack_into("<H", buf, 0x006, crc3)

    if version >= 0x0103 and len(buf) >= 0x23C0:
        crc4 = ndspy._common.crc16(bytes(buf[0x1240:0x23C0]))
        struct.pack_into("<H", buf, 0x008, crc4)


def parse_banner(banner_bytes: bytes) -> dict[str, Any]:
    """Parse raw NDS banner bytes into version, CRC-16, titles dict, and PIL icon."""
    if len(banner_bytes) < BANNER_V1_SIZE:
        raise RomError(
            f"Banner data too short ({len(banner_bytes)} bytes < {BANNER_V1_SIZE} bytes)."
        )

    version, crc16_val = struct.unpack_from("<HH", banner_bytes, 0)
    langs = _languages_for_banner(version, len(banner_bytes))
    titles: dict[str, dict[str, str]] = {}

    for idx, lang in enumerate(langs):
        start = _TITLES_OFFSET + idx * BANNER_TITLE_SLOT_BYTES
        end = start + BANNER_TITLE_SLOT_BYTES
        raw_str = banner_bytes[start:end].decode("utf-16-le", errors="ignore")
        titles[lang] = parse_banner_title(raw_str)

    icon = decode_banner_icon(banner_bytes)
    return {
        "version": version,
        "crc16": crc16_val,
        "titles": titles,
        "icon": icon,
    }


def build_banner_bytes(
    titles: dict[str, dict[str, str]],
    icon_image: Image.Image,
    base_banner_bytes: bytes | None = None,
) -> bytes:
    """Build raw NDS banner bytes from localized titles and a 32x32 icon image."""
    if base_banner_bytes is not None:
        if len(base_banner_bytes) < BANNER_V1_SIZE:
            raise RomError(
                f"Base banner too short ({len(base_banner_bytes)} bytes < {BANNER_V1_SIZE} bytes)."
            )
        buf = bytearray(base_banner_bytes)
    else:
        buf = bytearray(BANNER_V1_SIZE)
        struct.pack_into("<H", buf, 0, 1)

    tile_bytes, pal_bytes = encode_banner_icon(icon_image)
    buf[_ICON_TILES_OFFSET : _ICON_TILES_OFFSET + _ICON_TILES_SIZE] = tile_bytes
    buf[_ICON_PALETTE_OFFSET : _ICON_PALETTE_OFFSET + _ICON_PALETTE_SIZE] = pal_bytes

    version = struct.unpack_from("<H", buf, 0)[0]
    langs = _languages_for_banner(version, len(buf))
    for idx, lang in enumerate(langs):
        if lang in titles:
            formatted = format_banner_title(titles[lang])
            encoded = formatted.encode("utf-16-le")
            slot = encoded.ljust(BANNER_TITLE_SLOT_BYTES, b"\x00")
            start = _TITLES_OFFSET + idx * BANNER_TITLE_SLOT_BYTES
            buf[start : start + BANNER_TITLE_SLOT_BYTES] = slot

    recompute_banner_crcs(buf)
    return bytes(buf)


def dump_banner(
    banner_path: str | os.PathLike[str],
    out_dir: str | os.PathLike[str],
) -> dict[str, Any]:
    """Dump an NDS ``banner.bin`` into editable ``banner.json`` and ``icon.png``."""
    if not os.path.isfile(banner_path):
        raise RomError(f"Banner file not found: {banner_path}")

    with open(banner_path, "rb") as f:
        banner_bytes = f.read()

    parsed = parse_banner(banner_bytes)
    os.makedirs(out_dir, exist_ok=True)

    icon_filename = "icon.png"
    icon_path = os.path.join(out_dir, icon_filename)
    parsed["icon"].save(icon_path, format="PNG", transparency=0)

    json_path = os.path.join(out_dir, "banner.json")
    payload = {
        "version": parsed["version"],
        "icon": icon_filename,
        "titles": parsed["titles"],
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    return {
        "version": parsed["version"],
        "json_path": json_path,
        "icon_path": icon_path,
        "languages": list(parsed["titles"].keys()),
    }


def build_banner(
    banner_dir: str | os.PathLike[str] | None,
    out_banner_path: str | os.PathLike[str],
    *,
    base_banner_path: str | os.PathLike[str] | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    publisher: str | None = None,
    icon_path: str | os.PathLike[str] | None = None,
    langs: list[str] | None = None,
) -> dict[str, Any]:
    """Build an NDS ``banner.bin`` from ``banner.json`` / ``icon.png`` and optional overrides."""
    meta_path = os.path.join(banner_dir, "banner.json") if banner_dir else None
    has_meta = bool(meta_path and os.path.isfile(meta_path))
    has_base = bool(base_banner_path and os.path.isfile(base_banner_path))

    if not has_meta and not has_base:
        raise RomError(
            "Neither banner.json nor base_banner_path exists; cannot build banner."
        )

    base_bytes: bytes | None = None
    base_parsed: dict[str, Any] | None = None
    if has_base:
        with open(base_banner_path, "rb") as f:  # type: ignore[arg-type]
            base_bytes = f.read()
        base_parsed = parse_banner(base_bytes)

    meta: dict[str, Any] | None = None
    if has_meta:
        with open(meta_path, encoding="utf-8") as f:  # type: ignore[arg-type]
            meta = json.load(f)

    if meta is not None:
        titles: dict[str, dict[str, str]] = {
            k: dict(v) for k, v in meta.get("titles", {}).items()
        }
        version = int(meta.get("version", 1))
        if base_bytes is None:
            buf_init = bytearray(BANNER_V1_SIZE)
            struct.pack_into("<H", buf_init, 0, version)
            base_bytes = bytes(buf_init)
    else:
        assert base_parsed is not None
        titles = {k: dict(v) for k, v in base_parsed["titles"].items()}

    # Resolve icon image
    resolved_icon: Image.Image | None = None
    if icon_path is not None:
        if not os.path.isfile(icon_path):
            raise RomError(f"Banner icon file not found: {icon_path}")
        with Image.open(icon_path) as im:
            im.load()
            resolved_icon = im.copy()
    elif meta is not None and banner_dir is not None:
        meta_icon_rel = meta.get("icon", "icon.png")
        meta_icon_path = os.path.join(banner_dir, meta_icon_rel)
        if os.path.isfile(meta_icon_path):
            with Image.open(meta_icon_path) as im:
                im.load()
                resolved_icon = im.copy()
    if resolved_icon is None and base_parsed is not None:
        resolved_icon = base_parsed["icon"]
    if resolved_icon is None:
        raise RomError("No banner icon found (provide icon.png or --icon).")

    # Determine valid languages for the target banner
    target_version = struct.unpack_from("<H", base_bytes, 0)[0] if base_bytes else 1
    target_len = len(base_bytes) if base_bytes else BANNER_V1_SIZE
    valid_langs = _languages_for_banner(target_version, target_len)

    if langs is not None:
        if "all" in langs:
            target_langs = list(titles.keys()) if titles else list(valid_langs)
        else:
            unknown = [lg for lg in langs if lg not in valid_langs]
            if unknown:
                raise RomError(
                    f"Unknown banner language(s): {', '.join(unknown)}. "
                    f"Supported: {', '.join(valid_langs)}"
                )
            target_langs = list(langs)
    else:
        target_langs = list(titles.keys()) if titles else list(valid_langs)

    if any(val is not None for val in (title, subtitle, publisher)):
        for lang in target_langs:
            entry = dict(titles.get(lang, {"title": "", "subtitle": "", "publisher": ""}))
            if title is not None:
                entry["title"] = title
            if subtitle is not None:
                entry["subtitle"] = subtitle
            if publisher is not None:
                entry["publisher"] = publisher
            titles[lang] = entry

    banner_bytes = build_banner_bytes(titles, resolved_icon, base_banner_bytes=base_bytes)

    out_parent = os.path.dirname(os.path.abspath(out_banner_path))
    if out_parent:
        os.makedirs(out_parent, exist_ok=True)
    with open(out_banner_path, "wb") as f:
        f.write(banner_bytes)

    crc16_val = struct.unpack_from("<H", banner_bytes, 0x002)[0]
    return {
        "out_path": str(out_banner_path),
        "size": len(banner_bytes),
        "crc16": crc16_val,
        "languages": [lg for lg in valid_langs if lg in titles],
    }
