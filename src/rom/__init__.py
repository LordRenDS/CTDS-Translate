"""ROM subpackage for Nintendo DS ROM manipulation, extraction, rebuilding, and verification."""

from src.rom.manager import (
    build_rom,
    get_nitrofs_paths,
    unpack_rom,
    verify_rom_integrity,
)
from src.rom.patcher import apply_xdelta_patch, create_xdelta_patch

__all__ = [
    "apply_xdelta_patch",
    "build_rom",
    "create_xdelta_patch",
    "get_nitrofs_paths",
    "unpack_rom",
    "verify_rom_integrity",
]
