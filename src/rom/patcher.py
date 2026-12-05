"""VCDIFF (.xdelta) binary patch generation and verification for Nintendo DS ROMs."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from src.core.exceptions import RomError

VCDIFF_MAGIC = b"\xd6\xc3\xc4\x00"
_HASH_CHUNK_SIZE = 1024 * 1024  # 1 MiB


def _sha256_file(path: str | os.PathLike[str]) -> str:
    """Computes the lowercase SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(_HASH_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_patch_path(
    modified_nds: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    patch_name: str | None,
) -> str:
    """Resolves the destination .xdelta file path and ensures its parent directory exists."""
    out_str = os.fspath(output_dir)
    if patch_name is None and out_str.lower().endswith(".xdelta"):
        parent = os.path.dirname(out_str)
        if parent:
            os.makedirs(parent, exist_ok=True)
        return out_str

    os.makedirs(out_str, exist_ok=True)
    if patch_name:
        filename = patch_name if patch_name.lower().endswith(".xdelta") else f"{patch_name}.xdelta"
    else:
        filename = f"{Path(modified_nds).stem}.xdelta"
    return os.path.join(out_str, filename)


def _find_xdelta_cli(xdelta_bin: str | None) -> str | None:
    """Locates an xdelta3 CLI executable if configured or available on PATH."""
    if xdelta_bin:
        return xdelta_bin
    return shutil.which("xdelta3") or shutil.which("xdelta")


def _run_xdelta_cli(args: list[str], action: str) -> None:
    """Executes the external xdelta3 CLI and raises RomError on failure."""
    try:
        proc = subprocess.run(args, capture_output=True, text=True)
    except OSError as exc:
        raise RomError(f"Failed to execute xdelta3 CLI ({args[0]}): {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise RomError(f"xdelta3 {action} failed: {detail}")


def _import_pyxdelta() -> Any:
    """Imports pyxdelta if installed, returning None otherwise."""
    try:
        import pyxdelta  # type: ignore[import-not-found]

        return pyxdelta
    except ImportError:
        return None


def _run_xdelta_encode(
    original_path: str,
    modified_path: str,
    patch_path: str,
    xdelta_bin: str | None = None,
) -> str:
    """Generates an xdelta3 patch using external CLI or pyxdelta and returns backend name."""
    if os.path.exists(patch_path):
        os.remove(patch_path)

    if xdelta_bin:
        _run_xdelta_cli(
            [xdelta_bin, "-f", "-e", "-s", original_path, modified_path, patch_path],
            action="encode",
        )
        return "xdelta3"

    pyxdelta = _import_pyxdelta()
    if pyxdelta is not None:
        try:
            pyxdelta.run(original_path, modified_path, patch_path)
        except Exception as exc:
            raise RomError(f"pyxdelta encode failed: {exc}") from exc
        return "pyxdelta"

    cli_exe = _find_xdelta_cli(None)
    if cli_exe:
        _run_xdelta_cli(
            [cli_exe, "-f", "-e", "-s", original_path, modified_path, patch_path],
            action="encode",
        )
        return "xdelta3"

    raise RomError("No xdelta3 backend available. Install 'pyxdelta' or ensure 'xdelta3' is on PATH.")


def apply_xdelta_patch(
    original_nds: str | os.PathLike[str],
    patch_path: str | os.PathLike[str],
    output_nds: str | os.PathLike[str],
    xdelta_bin: str | None = None,
) -> str:
    """Applies a VCDIFF (.xdelta) patch to an original ROM and writes the patched ROM.

    Args:
        original_nds: Path to the clean base ROM file.
        patch_path: Path to the .xdelta patch file.
        output_nds: Destination path for the reconstructed ROM file.
        xdelta_bin: Optional explicit path to an xdelta3 executable.

    Returns:
        The destination path as a string.

    Raises:
        RomError: If inputs are missing or decoding fails.
    """
    orig_str = os.fspath(original_nds)
    patch_str = os.fspath(patch_path)
    out_str = os.fspath(output_nds)

    if not os.path.isfile(orig_str):
        raise RomError(f"Original ROM file not found: {orig_str}")
    if not os.path.isfile(patch_str):
        raise RomError(f"Patch file not found: {patch_str}")

    parent = os.path.dirname(out_str)
    if parent:
        os.makedirs(parent, exist_ok=True)
    if os.path.exists(out_str):
        os.remove(out_str)

    if xdelta_bin:
        _run_xdelta_cli(
            [xdelta_bin, "-f", "-d", "-s", orig_str, patch_str, out_str],
            action="decode",
        )
    else:
        pyxdelta = _import_pyxdelta()
        if pyxdelta is not None:
            try:
                pyxdelta.decode(orig_str, patch_str, out_str)
            except Exception as exc:
                raise RomError(f"pyxdelta decode failed: {exc}") from exc
        else:
            cli_exe = _find_xdelta_cli(None)
            if not cli_exe:
                raise RomError(
                    "No xdelta3 backend available. Install 'pyxdelta' or ensure 'xdelta3' is on PATH."
                )
            _run_xdelta_cli(
                [cli_exe, "-f", "-d", "-s", orig_str, patch_str, out_str],
                action="decode",
            )

    if not os.path.isfile(out_str):
        raise RomError(f"Decoded ROM output was not created: {out_str}")

    return out_str


def create_xdelta_patch(
    original_nds: str | os.PathLike[str],
    modified_nds: str | os.PathLike[str],
    output_dir: str | os.PathLike[str] = "rom/patch",
    patch_name: str | None = None,
    verify: bool = False,
    xdelta_bin: str | None = None,
) -> dict[str, Any]:
    """Creates an xdelta3 (VCDIFF) patch comparing an original and modified ROM.

    Args:
        original_nds: Path to the clean original ROM file.
        modified_nds: Path to the modified ROM file.
        output_dir: Output directory (or explicit .xdelta file path if patch_name is None).
        patch_name: Optional custom filename for the patch ('.xdelta' appended if omitted).
        verify: If True, decodes the generated patch against original_nds in a temp dir
            and verifies the reconstructed file's SHA-256 matches modified_nds.
        xdelta_bin: Optional explicit path to an xdelta3 executable.

    Returns:
        Metadata dictionary with patch_path, sizes, SHA-256 digests, backend, and verified flag.

    Raises:
        RomError: If inputs are invalid, encoding fails, output is not VCDIFF, or verification fails.
    """
    orig_str = os.fspath(original_nds)
    mod_str = os.fspath(modified_nds)

    if not os.path.isfile(orig_str):
        raise RomError(f"Original ROM file not found: {orig_str}")
    if not os.path.isfile(mod_str):
        raise RomError(f"Modified ROM file not found: {mod_str}")
    if os.path.abspath(orig_str) == os.path.abspath(mod_str):
        raise RomError("Original and modified ROM paths must refer to different files.")

    patch_path = _resolve_patch_path(mod_str, output_dir, patch_name)
    backend = _run_xdelta_encode(orig_str, mod_str, patch_path, xdelta_bin=xdelta_bin)

    if not os.path.isfile(patch_path) or os.path.getsize(patch_path) == 0:
        raise RomError(f"Generated patch file is missing or empty: {patch_path}")

    with open(patch_path, "rb") as f:
        magic = f.read(4)
    if magic != VCDIFF_MAGIC:
        raise RomError(
            f"Generated patch does not have a valid VCDIFF header (got {magic!r}): {patch_path}"
        )

    original_sha256 = _sha256_file(orig_str)
    modified_sha256 = _sha256_file(mod_str)
    patch_sha256 = _sha256_file(patch_path)

    verified = False
    if verify:
        with tempfile.TemporaryDirectory() as tmp_dir:
            rebuilt_path = os.path.join(tmp_dir, "verified_rom.nds")
            apply_xdelta_patch(orig_str, patch_path, rebuilt_path, xdelta_bin=xdelta_bin)
            rebuilt_sha256 = _sha256_file(rebuilt_path)
            if rebuilt_sha256 != modified_sha256:
                raise RomError(
                    "Patch verification failed: reconstructed ROM SHA-256 "
                    f"({rebuilt_sha256}) does not match modified ROM ({modified_sha256})."
                )
        verified = True

    return {
        "patch_path": patch_path,
        "patch_size": os.path.getsize(patch_path),
        "original_size": os.path.getsize(orig_str),
        "modified_size": os.path.getsize(mod_str),
        "original_sha256": original_sha256,
        "modified_sha256": modified_sha256,
        "patch_sha256": patch_sha256,
        "backend": backend,
        "verified": verified,
    }
