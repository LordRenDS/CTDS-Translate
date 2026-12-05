"""Tests for xdelta3 patch creation, verification, and CLI integration."""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.cli import create_parser, main
from src.core.exceptions import RomError
from src.rom.patcher import VCDIFF_MAGIC, apply_xdelta_patch, create_xdelta_patch
import pytest

pytestmark = pytest.mark.rom


class TestXdeltaPatcher(unittest.TestCase):
    """Unit and CLI integration tests for src.rom.patcher and create-patch."""

    def _create_sample_roms(self, tmp_dir: str) -> tuple[str, str]:
        orig_path = os.path.join(tmp_dir, "Chrono Trigger (Europe) (En,Fr).nds")
        mod_path = os.path.join(tmp_dir, "Chrono Trigger (Russian).nds")

        base_chunk = b"CHRONO_TRIGGER_DS_HEADER_" + bytes(range(256)) * 32
        mod_chunk = b"CHRONO_TRIGGER_RU_HEADER_" + bytes(range(256)) * 32 + b"CYRILLIC_DATA" * 16

        with open(orig_path, "wb") as f:
            f.write(base_chunk)
        with open(mod_path, "wb") as f:
            f.write(mod_chunk)
        return orig_path, mod_path

    def test_create_xdelta_patch_default_name_in_out_dir(self) -> None:
        """Creates <out_dir>/<mod_stem>.xdelta with VCDIFF header and metadata."""
        with tempfile.TemporaryDirectory() as tmp:
            orig, mod = self._create_sample_roms(tmp)
            out_dir = os.path.join(tmp, "patch")

            result = create_xdelta_patch(orig, mod, out_dir)

            expected_patch = os.path.join(out_dir, "Chrono Trigger (Russian).xdelta")
            self.assertEqual(os.path.normpath(result["patch_path"]), os.path.normpath(expected_patch))
            self.assertTrue(os.path.isfile(expected_patch))
            self.assertGreater(result["patch_size"], 0)
            self.assertEqual(result["original_size"], os.path.getsize(orig))
            self.assertEqual(result["modified_size"], os.path.getsize(mod))
            self.assertEqual(
                result["original_sha256"],
                hashlib.sha256(Path(orig).read_bytes()).hexdigest(),
            )
            self.assertEqual(
                result["modified_sha256"],
                hashlib.sha256(Path(mod).read_bytes()).hexdigest(),
            )
            self.assertEqual(
                result["patch_sha256"],
                hashlib.sha256(Path(expected_patch).read_bytes()).hexdigest(),
            )
            self.assertIn(result["backend"], ("pyxdelta", "xdelta3"))
            self.assertFalse(result["verified"])

            with open(expected_patch, "rb") as f:
                self.assertEqual(f.read(4), VCDIFF_MAGIC)

    def test_create_xdelta_patch_custom_name_and_extension(self) -> None:
        """Supports custom patch name (with auto .xdelta) and explicit .xdelta file path."""
        with tempfile.TemporaryDirectory() as tmp:
            orig, mod = self._create_sample_roms(tmp)
            out_dir = os.path.join(tmp, "patch")

            res_custom = create_xdelta_patch(orig, mod, out_dir, patch_name="ct_ru_v1")
            expected_custom = os.path.join(out_dir, "ct_ru_v1.xdelta")
            self.assertEqual(os.path.normpath(res_custom["patch_path"]), os.path.normpath(expected_custom))
            self.assertTrue(os.path.isfile(expected_custom))

            explicit_file = os.path.join(tmp, "direct", "custom_output.xdelta")
            res_explicit = create_xdelta_patch(orig, mod, explicit_file)
            self.assertEqual(os.path.normpath(res_explicit["patch_path"]), os.path.normpath(explicit_file))
            self.assertTrue(os.path.isfile(explicit_file))

    def test_create_xdelta_patch_with_verify_roundtrips_exact_bytes(self) -> None:
        """verify=True and apply_xdelta_patch reconstruct the exact modified bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            orig, mod = self._create_sample_roms(tmp)
            out_dir = os.path.join(tmp, "patch")

            result = create_xdelta_patch(orig, mod, out_dir, verify=True)
            self.assertTrue(result["verified"])

            rebuilt = os.path.join(tmp, "rebuilt.nds")
            out_path = apply_xdelta_patch(orig, result["patch_path"], rebuilt)
            self.assertEqual(os.path.normpath(out_path), os.path.normpath(rebuilt))
            self.assertEqual(Path(rebuilt).read_bytes(), Path(mod).read_bytes())

    def test_create_xdelta_patch_overwrites_existing_patch(self) -> None:
        """Running create_xdelta_patch twice to the same destination overwrites cleanly."""
        with tempfile.TemporaryDirectory() as tmp:
            orig, mod = self._create_sample_roms(tmp)
            out_dir = os.path.join(tmp, "patch")

            res1 = create_xdelta_patch(orig, mod, out_dir)
            res2 = create_xdelta_patch(orig, mod, out_dir)

            self.assertEqual(res1["patch_sha256"], res2["patch_sha256"])
            self.assertTrue(os.path.isfile(res2["patch_path"]))

    def test_create_xdelta_patch_missing_files_raises_rom_error(self) -> None:
        """Missing original or modified ROM raises RomError."""
        with tempfile.TemporaryDirectory() as tmp:
            orig, mod = self._create_sample_roms(tmp)
            out_dir = os.path.join(tmp, "patch")

            with self.assertRaises(RomError):
                create_xdelta_patch(os.path.join(tmp, "missing_orig.nds"), mod, out_dir)

            with self.assertRaises(RomError):
                create_xdelta_patch(orig, os.path.join(tmp, "missing_mod.nds"), out_dir)

    def test_create_xdelta_patch_identical_paths_raises_rom_error(self) -> None:
        """Passing the same path for original and modified raises RomError."""
        with tempfile.TemporaryDirectory() as tmp:
            orig, _ = self._create_sample_roms(tmp)
            out_dir = os.path.join(tmp, "patch")

            with self.assertRaises(RomError):
                create_xdelta_patch(orig, orig, out_dir)

    def test_cli_create_patch_defaults_and_custom_args(self) -> None:
        """CLI parser sets expected defaults for create-patch."""
        parser = create_parser()
        args = parser.parse_args(["create-patch"])

        self.assertEqual(args.command, "create-patch")
        self.assertEqual(args.original, "rom/Chrono Trigger (Europe) (En,Fr).nds")
        self.assertEqual(args.modified, "rom/Chrono Trigger (Russian).nds")
        self.assertEqual(args.out_dir, "rom/patch")
        self.assertIsNone(args.name)
        self.assertFalse(args.verify)
        self.assertIsNone(args.xdelta_bin)

    def test_cli_create_patch_end_to_end(self) -> None:
        """main(['create-patch', ...]) creates verified patch and handles missing input."""
        with tempfile.TemporaryDirectory() as tmp:
            orig, mod = self._create_sample_roms(tmp)
            out_dir = os.path.join(tmp, "patch")

            with patch("sys.stdout", new=io.StringIO()) as fake_out:
                rc = main(
                    [
                        "create-patch",
                        "--original",
                        orig,
                        "--modified",
                        mod,
                        "--out-dir",
                        out_dir,
                        "--verify",
                    ]
                )

            self.assertEqual(rc, 0)
            output = fake_out.getvalue()
            self.assertIn("Chrono Trigger (Russian).xdelta", output)
            self.assertIn("Verified", output)
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "Chrono Trigger (Russian).xdelta")))

            with patch("sys.stdout", new=io.StringIO()):
                rc_err = main(
                    [
                        "create-patch",
                        "--original",
                        os.path.join(tmp, "nonexistent.nds"),
                        "--modified",
                        mod,
                        "--out-dir",
                        out_dir,
                    ]
                )
            self.assertEqual(rc_err, 1)


if __name__ == "__main__":
    unittest.main()
