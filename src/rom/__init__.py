"""ROM subpackage for Nintendo DS ROM manipulation, extraction, rebuilding, and verification."""

from src.rom.manager import (
    build_rom,
    get_nitrofs_paths,
    unpack_rom,
    verify_rom_integrity,
)
from src.rom.name_entry_patcher import (
    ARM9_DEFAULT_NAME_SLOTS,
    CYRILLIC_NAME_ALPHABET,
    OVERLAY12_DEFAULT_BUTTON_SLOTS,
    OVERLAY12_DUP_CHECK_SLOTS,
    OVERLAY12_LOWER_ROW_OFFSETS,
    OVERLAY12_MARLE_ROYAL_OFFSET,
    OVERLAY12_UPPER_ROW_OFFSETS,
    RUSSIAN_DEFAULT_NAMES,
    RUSSIAN_LOWER_ROWS,
    RUSSIAN_UPPER_ROWS,
    encode_name_entry_text,
    patch_arm9_section0_bytes,
    patch_name_entry_binaries,
    patch_overlay12_bytes,
)
from src.rom.patcher import apply_xdelta_patch, create_xdelta_patch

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
    "apply_xdelta_patch",
    "build_rom",
    "create_xdelta_patch",
    "encode_name_entry_text",
    "get_nitrofs_paths",
    "patch_arm9_section0_bytes",
    "patch_name_entry_binaries",
    "patch_overlay12_bytes",
    "unpack_rom",
    "verify_rom_integrity",
]
