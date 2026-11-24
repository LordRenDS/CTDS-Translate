---
trigger: model_decision
description: Routes CTDS ARM9/overlay binary reverse engineering on Windows to ghidra-plugin_ghidra (avoiding rea Windows Ghidra P0) and enforces decompressed arm9_dec.bin usage.
---

# CTDS Reverse Engineering Routing & Binary Invariants

When disassembling, decompiling, or debugging Chrono Trigger DS ARM9/overlay binaries (`arm9.bin`, `arm9_dec.bin`, `overlay9_*`), strictly adhere to these project-specific rules:

## 1. Windows MCP Routing (`ghidra-plugin_ghidra` vs `rea`)
- On Windows, `rea` enforces the **Windows Ghidra P0** profile (accepting only PE, DOS MZ, and raw 6502 targets) and rejects raw ARM9 binaries.
- Always use the **`ghidra-plugin_ghidra`** MCP server (connected to the local Ghidra GUI project `CT`) for ARM9 and overlay reverse engineering on Windows.
- Because `bridge-mcp-ghidra` starts in `--lazy` mode, load additional tool groups via `load_tool_group(group="<name>")` (`xref`, `datatype`, `symbol`, `comment`, `analysis`) as required.

## 2. Decompressed ARM9 & Legacy `CT` Project Invariant
- The `/arm9.bin` program in the legacy Ghidra `CT` project is BLZ-compressed (and may open `read_only` or raise `SleighLanguageDescription` on older Ghidra database metadata).
- For any runtime address `>= 0x02000800`, always analyze the decompressed **`extracted rom/arm9_dec.bin`** (if missing or broken in the project, import it with `import_file(file_path=..., language="ARM:LE:32:v5t")` and image base `0x02000000`).

## 3. Canonical Local Ghidra Scripts
- Project-local dual-mode Ghidra scripts and their contract live in `tools/ghidra/` ([nds_setup_memory.py](file:///d:/Workspace/Programing/translate/CTDS/tools/ghidra/nds_setup_memory.py), [nds_overlay_manager.py](file:///d:/Workspace/Programing/translate/CTDS/tools/ghidra/nds_overlay_manager.py), documented in [tools/ghidra/EGM.md](file:///d:/Workspace/Programing/translate/CTDS/tools/ghidra/EGM.md)) and are verified by `tests/test_ghidra_tools.py`.
