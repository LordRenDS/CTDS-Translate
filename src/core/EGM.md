# Core (`src/core`)

## Overview

Foundational exception hierarchy for the Chrono Trigger DS translation and ROM tooling pipeline. All subsystem-specific errors inherit from a shared base class so callers and CLI handlers can catch domain failures uniformly.

## Interface

- `[__init__.py:__all__]` Re-exports `CtdsError`, `FontError`, `GraphicsError`, `RomError`, and `ValidationError` from `src.core.exceptions`.
- `[exceptions.py:CtdsError]` `class CtdsError(Exception)` — base exception for all errors raised by the CTDS translation toolset.
- `[exceptions.py:RomError]` `class RomError(CtdsError)` — exception raised during ROM unpacking, building, or integrity verification.
- `[exceptions.py:GraphicsError]` `class GraphicsError(CtdsError)` — exception raised during graphics conversion, palette mapping, or sprite handling.
- `[exceptions.py:FontError]` `class FontError(CtdsError, ValueError)` — exception raised during font extraction, compilation, or Cyrillic injection.
- `[exceptions.py:ValidationError]` `class ValidationError(CtdsError, ValueError)` — exception raised during dialogue length validation, metric calculation, or reflow.

## Invariants

- None

## Side Effects

- None

## Verification

- Run: `pytest`
