---
trigger: model_decision
description: Enforces systematic whole-workspace defect remediation, test-driven regressions, and prohibits localized one-off patching.
---

# Systematic Defect Remediation & Regression Safeguards

When investigating, fixing, or responding to user bug reports, translation inaccuracies, layout glitches, or engine defects, you must strictly follow this protocol:

## 1. Zero Tolerance for Single-Instance Patching
- Never fix only the single string or file referenced in the user's report/screenshot.
- Always identify the underlying defect class (e.g., choice cursor line count mismatch, female speaker with masculine verb, dynamic token suffixing, hanging punctuation, duplicated word, missing trailing `\n` after `{WAIT_KEY}`/`{GLYPH:407|408}`, duplicate entity/monster translations, singular/plural target parity in `tec_mes.json`).
- Formulate a global scan across all 75 JSON files in `ai translated text/` (16,334 entries) to identify and fix all instances of the same defect pattern across the entire game.

## 2. Ephemeral Scratch Scripts Prohibition
- Helper scripts created in `<brain-dir>/scratch/` are strictly exploratory.
- Any script logic that detects a bug, invalid pattern, or layout flaw must be permanently integrated into `scripts/audit_script_translations.py` (or `src/text/validator.py`) and backed by a regression unit test in `tests/test_script_auditor.py`.

## 3. Batch Reflow Safeguards
- Never run indiscriminate batch reflow (`validate-text-length --fix` or `reflow.py`) across the workspace without verifying dialogue choice line invariants:
  $$N_{\text{RU}} = N_{\text{EN}} \quad \text{(Choice prompt line count parity)}$$
- Always execute `.\.venv\Scripts\python.exe -m src.cli audit-scripts --json-dir "ai translated text"` and `.\.venv\Scripts\pytest.exe -m translation` (or `.\.venv\Scripts\pytest.exe -m "translation or text"` when validator/codec changed; escalate to full `pytest` only if errors appear) after any text modification before claiming completion.

## 4. Gender & Speaker Verification Protocol
- Dialogue lines spoken by female characters (Marle, Lucca, Ayla, Queen Leene, Schala, Crono's Mother, Taban's Wife) must be strictly audited for feminine past-tense verb agreement (`-ла`, `-лась`).
- When adding or correcting speaker attribution, update the permanent speaker registry in `scripts/audit_script_translations.py`.
