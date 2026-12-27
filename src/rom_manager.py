"""Backward-compatible facade for src.rom."""

from src.rom import (
    build_banner,
    build_rom,
    dump_banner,
    get_nitrofs_paths,
    unpack_rom,
    verify_rom_integrity,
)

__all__ = [
    "build_banner",
    "build_rom",
    "dump_banner",
    "get_nitrofs_paths",
    "unpack_rom",
    "verify_rom_integrity",
]
