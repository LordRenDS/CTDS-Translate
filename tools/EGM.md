# Tools (`tools`)

## Overview
Groups standalone and third-party reverse-engineering helper utilities supporting the Chrono Trigger DS localization and analysis pipeline. Currently contains the Ghidra Nintendo DS ARM9 setup and overlay management scripts under `ghidra/`.

## Subdirectories & Boundaries
- `ghidra`: [./ghidra/EGM.md](./ghidra/EGM.md) - Dual-mode Ghidra and standalone CLI Python scripts (`nds_overlay_manager.py`, `nds_setup_memory.py`) for parsing `y9.bin` ARM9 overlay tables, creating Ghidra overlay/BSS blocks, mapping ARM9 hardware regions (ITCM/DTCM/IO/BIOS), and labeling 31 NDS hardware I/O registers.
