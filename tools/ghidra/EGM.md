# Ghidra NDS Tools (`tools/ghidra`)

## Overview
Provides dual-mode (Ghidra Script Manager/Headless/PyGhidra and standalone CLI) Python utilities for Nintendo DS ARM9 reverse engineering. `nds_overlay_manager.py` parses 32-byte `y9.bin` ARM9 overlay tables (from binary files or `.nds` ROMs via `ndspy`), summarizes/exports overlay metadata, and creates Ghidra overlay memory blocks with optional binary loading, decompression, BSS allocation, and `sinit` symbol labeling. `nds_setup_memory.py` maps standard ARM9 hardware memory regions (`itcm`, `dtcm`, `io_regs`, `io_romdata`, `bios`) and labels 37 hardware I/O registers (including cartridge/AP registers `REG_ROMCTRL`, `REG_EXMEMCNT`, and `REG_ROMDATA`) inside a Ghidra `Program`.

## Interface
- `[nds_overlay_manager.py:OverlayEntry]`: Represents a 32-byte NDS ARM9 `y9.bin` overlay record with properties `is_compressed`, `compressed_size`, and `total_ram_size`, plus `to_dict()` and `__repr__()`.
- `[nds_overlay_manager.py:parse_overlay_table]`: Parses a bytes-like `y9.bin` buffer into a list of `OverlayEntry` objects.
- `[nds_overlay_manager.py:load_overlay_table_from_file]`: Reads a `y9.bin` file from disk and returns parsed `OverlayEntry` objects.
- `[nds_overlay_manager.py:load_overlay_table_from_rom]`: Extracts `rom.arm9OverlayTable` from an `.nds` ROM via `ndspy` and returns parsed `OverlayEntry` objects (raises `RuntimeError` if `ndspy` is unavailable).
- `[nds_overlay_manager.py:print_overlay_summary]`: Formats and prints an overlay table summary and totals to stdout.
- `[nds_overlay_manager.py:create_ghidra_overlay_blocks]`: Creates Ghidra overlay memory blocks (`ov_%04d`), optional BSS blocks (`ov_%04d_bss`), and `ov_%04d_sinit_init`/`ov_%04d_sinit_end` labels in a Ghidra `Program`.
- `[nds_overlay_manager.py:find_default_y9_path]`: Searches the directory of `program.getExecutablePath()` for `y9.bin`, `arm9_overlay_table.bin`, or `y9_table.bin`.
- `[nds_overlay_manager.py:run_in_ghidra]`: Ghidra script entry point resolving `currentProgram`, script arguments / default path / `askFile` prompt, and `overlays_dir` to create overlay blocks.
- `[nds_overlay_manager.py:main]`: Dual-mode entry point delegating to `run_in_ghidra()` when `currentProgram` is defined, or parsing standalone CLI flags (`table`, `--rom`, `--export-json`, `--overlays-dir`; `--overlays-dir` is parsed but unused in standalone mode).
- `[nds_setup_memory.py:NDS_MEMORY_BLOCKS]`: Module-level list of 5 ARM9 memory block definitions: `itcm` (`0x01000000`, `0x8000`), `dtcm` (`0x027E0000`, `0x4000`), `io_regs` (`0x04000000`, `0x10000`), `io_romdata` (`0x04100000`, `0x1000`), and `bios` (`0xFFFF0000`, `0x8000`).
- `[nds_setup_memory.py:NDS_IO_REGISTERS]`: Module-level list of 37 hardware I/O register tuples `(address, symbol_name, description)` including `REG_ROMCTRL` (`0x040001A4`), `REG_EXMEMCNT` (`0x04000204`), `REG_IME` (`0x04000208`), `REG_IE` (`0x04000210`), `REG_IF` (`0x04000214`), and `REG_ROMDATA` (`0x04100010`).
- `[nds_setup_memory.py:setup_nds_memory]`: Creates `NDS_MEMORY_BLOCKS` and applies `NDS_IO_REGISTERS` symbols/comments on a Ghidra `Program` (defaults to `currentProgram`).
- `[nds_setup_memory.py:print_standalone_info]`: Prints the ARM9 memory map, I/O register table, and Ghidra usage instructions to stdout.

## Invariants
- `[nds_overlay_manager.py:parse_overlay_table]`: Overlay records are unpacked strictly as 32-byte little-endian `<8I` structs (`len(table_data) // 32` entries); non-multiple-of-32 table lengths emit a warning.
- `[nds_overlay_manager.py:OverlayEntry.is_compressed]`: Compression state is read from bit 24 of `flags` (`(self.flags >> 24) & 1`), and `compressed_size` is masked to the lower 24 bits (`self.flags & 0x00FFFFFF`).
- `[nds_overlay_manager.py:create_ghidra_overlay_blocks]`: Existing blocks named `ov_%04d` or `ov_%04d_bss` are never overwritten (when `ov_%04d` already exists, `continue` skips BSS block and `ov_%04d_sinit_*` symbol creation for that entry as well); overlay blocks are created with `isOverlay=True` and R/W/X permissions, while BSS blocks are uninitialized at `ram_address + ram_size` in the overlay address space with R/W and `Execute=False`. Searches `overlays_dir` in a fixed 6-pattern order (`overlay9_%04d.bin`, `overlay_%04d.bin`, `ov_%04d.bin`, `overlay9_%d.bin`, `overlay_%d.bin`, `file_%04d.bin`), silently falls back to raw bytes if `ndspy.code.codeCompression.decompress` fails/is unavailable, and falls back to `createUninitializedBlock` if `createInitializedBlock` raises.
- `[nds_overlay_manager.py:run_in_ghidra]`: Automatically falls back to `<y9_dir>/overlays` (if a directory) or `<y9_dir>` when `overlays_dir` is not supplied via script args.
- `[nds_overlay_manager.py:create_ghidra_overlay_blocks]`: Ghidra mutations are wrapped in `program.startTransaction("NDS Setup ARM9 Overlays")` and committed or rolled back via `program.endTransaction(tx_id, success)` in a `finally` block.
- `[nds_overlay_manager.py:main]`: Standalone CLI requires either a positional `table` path or `--rom` and exits with status `1` if neither is provided or if `args.table` does not exist.
- `[nds_setup_memory.py:setup_nds_memory]`: Raises `RuntimeError` if `program` is `None` and `currentProgram` is undefined.
- `[nds_setup_memory.py:setup_nds_memory]`: Existing memory blocks matching by name (`memory.getBlock(name)`) or start address (`memory.getBlock(addr)`) are skipped; new blocks are created as non-overlay uninitialized blocks (`isOverlay=False`).
- `[nds_setup_memory.py:setup_nds_memory]`: I/O register symbols and comments are only applied when `memory.contains(addr)` is `True`.
- `[nds_setup_memory.py:setup_nds_memory]`: Ghidra mutations are wrapped in `program.startTransaction("NDS Setup Memory & I/O Symbols")` and finalized via `program.endTransaction(tx_id, success)` in a `finally` block.

## Side Effects
- `[nds_overlay_manager.py:load_overlay_table_from_file]`: Reads a binary overlay table file from disk.
- `[nds_overlay_manager.py:load_overlay_table_from_rom]`: Reads an `.nds` ROM file from disk via `ndspy` and prints to stdout if `arm9OverlayTable` is empty/missing.
- `[nds_overlay_manager.py:parse_overlay_table]`: Prints a warning to stdout when table byte length is not a multiple of 32.
- `[nds_overlay_manager.py:print_overlay_summary]`: Writes formatted overlay table summaries to stdout.
- `[nds_overlay_manager.py:create_ghidra_overlay_blocks]`: Reads candidate overlay binary files from `overlays_dir` (optionally decompressing via `ndspy`), mutates Ghidra `Program` memory blocks, comments, and symbol table (`ov_%04d_sinit_init`/`ov_%04d_sinit_end`), and logs to stdout.
- `[nds_overlay_manager.py:run_in_ghidra]`: May open a Ghidra `askFile` GUI dialog, reads `y9.bin` and overlay binaries from disk, mutates `currentProgram`, and logs to stdout.
- `[nds_overlay_manager.py:main]`: May exit via `sys.exit(1)`, prints summaries to stdout, and writes JSON output to disk when `--export-json` is specified.
- `[nds_setup_memory.py:setup_nds_memory]`: Mutates Ghidra `Program` memory blocks (permissions, volatility, comments), symbol table labels, and listing comments (writes `PLATE_COMMENT` `"%s: %s"`, falling back to `EOL_COMMENT` `reg_desc` only if `CodeUnit.PLATE_COMMENT` is `None`), and logs to stdout.
- `[nds_setup_memory.py:print_standalone_info]`: Writes the ARM9 memory map, register table, and usage instructions to stdout.

## Verification
- Run: `pytest`
