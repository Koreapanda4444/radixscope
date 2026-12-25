# Desktop redesign verification

Review baseline: `fab9b1e7c644314538cf4108c9e70dbb2c07537b`.

The existing Core, CLI entry points and public API were retained. New representation
helpers live in `numeric_tools.py`, bounded imports in `imports.py`, and UI components
in `gui/summary.py`, `gui/flow.py`, `gui/fields.py` and `gui/import_dialog.py`.
`calculations.py` adapts new desktop modes to the existing worker and numeric models.
Settings schema 1 remains in use; new options are additive workspace state.

## Automated checks

Run from the repository root with GUI dependencies installed:

```sh
QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m unittest discover -s tests -v
```

On Windows PowerShell, set `$env:QT_QPA_PLATFORM="offscreen"` and
`$env:PYTHONPATH="src"`, then run the Python command without its Unix assignments.

16 tests passed on Linux, Python 3.12.16, PySide6 6.12.1:

- 500 exact rational radix roundtrips across bases 2–36.
- 3000 seeded binary16/32/64 samples compared with Python `struct`, excluding nonfinite
  random input patterns. Overflow and sign are checked independently.
- All 65536 patterns in each of binary16 and bfloat16, checking re-encoding of every
  finite pattern (128768 finite patterns total), including signed zero.
- Negative rounding ties, exact mixed-base expressions and fixed-width overflow.
- Byte input length, endian order, unused high bits and invalid syntax.
- Signed field edits, unrelated-bit preservation, overlap/range rejection and saved definitions.
- BOM CSV headers, quoted cells and source-line preservation.
- All four GUI workspaces, worker execution and live/manual history behavior.
- Input invalidation, canonical formatting, sorting/filtering/copy/export row identity.
- English/Korean and System/Light/Dark switching without changing input/report data.
- Logical window sizes 640×480, 900×650 and 1220×800.
- Regression coverage for bit digits remaining `0`/`1` during localization.

## Visual and packaging checks

All four screens were launched and rendered in the Qt offscreen platform. Overview,
integer width comparison, floating bit editing and imported CSV previews were inspected.
The UI was also rendered at scale factors 1.5 and 2.0 with the expected device pixel ratios.
Removed form-label remnants and a numeric localization issue were fixed during inspection.
`python -m compileall -q src` completed successfully.

`packaging/windows_resources.py` successfully generated the existing ICO/PNG family and
Windows product metadata on Linux. `build_windows.bat`, the EXE name, `_internal/` structure,
version fields and release behavior are unchanged.

**Not verified:** native Windows EXE build/startup, Explorer/taskbar integration, native
Windows DPI changes and a physical Linux desktop session. No Windows runtime was available;
offscreen rendering is not claimed as validation of those operating-system behaviors.

## Implementation choices

- Wide layouts switch at 980 logical pixels; existing saved window dimensions remain valid.
- Live preview uses 350 ms debounce and a 3-second worker limit; expensive detailed work is manual.
- Field overlaps are rejected, and field-value edits apply atomically.
- Presentation decorations never change report keys, exact values or transfer payloads.
- Import limits are 4 MiB / 10000 records / 256 CSV columns, with a 100000-character selected input limit.
- The original 1000-row compute limit remains; skipped nonempty rows are explicit in the desktop report.
- No installer, GitHub Release, updater or version bump was added.
