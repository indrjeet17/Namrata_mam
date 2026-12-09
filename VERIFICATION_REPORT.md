# Verification Report — Fence Frame Geometry vs. Reference DWG

Date: 2026-12-09

## 1. How the reference DWG was inspected

`EC fence 20160930.DWG` cannot be opened directly by this toolchain (no AutoCAD, no
ODA File Converter on this machine). A **copy** of the file (original left untouched)
was converted to DXF with `libredwg`'s `dwg2dxf` (installed via Homebrew) and inspected
programmatically with `ezdxf`. Key facts extracted:

- `$INSUNITS = 4` (millimeters), sheet bounding box ≈ 1187×840mm (A0 at 1:1 — this is a
  full engineering sheet with a title block, not a bare geometry file).
- Layer names (`ОСЕВЫЕ`, `ОСНОВНОЙ`, `СКРЫТЫЕ_ОБЪЕКТЫ`, `ВОДЯНЫЕ_ЗНАКИ`) are the Russian
  standard layer names used by Kompas-3D CAD, exported with its default English text
  mixed in — confirming this is a genuine CAD export, not a stock/placeholder file.
- Readable spec text recovered directly from the drawing's own MTEXT/attribute entities
  (not inferred):
  - *"Standard Fence Panel specification: Maximum Width: 1200 mm"*
  - *"Aluminium Profile specification: 40×40×2.0 Thickness"*
  - *"Single Panel Fixing Method: Cylinder Head Screw M8×45 mm"*
  - *"Panel-to-Panel Fixing Method: The post is fixed with connecting plates"*
  - *"The bottom is fixed with galvanized bracket"*
  - *"LEC FENCE FLOOR LAYOUT"* with panel-width callouts: `1200` (×7), `380`, `800`,
    `400` mm — i.e. a real floor run mixing standard 1200mm panels with several
    non-standard (custom) widths.
  - A `40.0`mm dimension appears 3 times at a scale consistent with a 1:1 detail view of
    the profile cross-section; a `60.0`mm dimension (×3) matches `1200mm ÷ 20` at the
    floor layout's stated `Scale 1:20`.

**What the DWG does *not* provide**: a dimensioned, to-scale close-up of the actual
bracket/connecting-plate overlap geometry at a junction (bolt-hole-level detail). The
floor-layout view is a schematic (panel widths + corner locations only); the rest of the
37,000+ entity sheet is title-block/border/format geometry, hundreds of small
cell-dimension entities unrelated to the fence, and spline/arc tessellation noise typical
of a scanned-and-vectorized or CAD-converted sheet. **This is documented as a genuine
limitation, not papered over**: anything below "1200mm standard / 40×40×2mm profile /
M8 fixings / connecting-plate + galvanized-bracket joinery" is this project's own
engineering judgment (already encoded in `Non_standard_frame.py`, itself converted from
a supplied SolidWorks COM sketch — not invented by this session), not something
independently re-derived from the DWG at bolt-hole precision.

## 2. Verified matches (reference vs. generated geometry)

| Reference DWG fact | Project code | Match |
|---|---|---|
| Standard panel width 1200mm | `DEFAULT_STANDARD_FRAME_LENGTH_MM = 1200.0` (`frames.py`), `STANDARD_LENGTH_MM = 1200.0` (`Non_standard_frame.py`) | ✅ |
| Aluminium profile 40×40mm | `BRACKET_WIDTH = 40.0` (`mounted_frames.py` / `Non_standard_frame.py`) | ✅ |
| Non-standard/custom panel widths occur in real layouts (380/400/800mm) | `frames.py` places a `"custom"` remainder frame per segment, same hardware geometry as standard | ✅ (confirms the custom-frame concept is real, not invented) |
| Panel-to-panel joined with connecting plates; bottom fixed with a bracket | `mounted_frames.py` draws a bracket-plate outline + 2 bolt holes at each frame end | ✅ (consistent with the described joinery, at the level of detail the DWG actually specifies) |

## 3. Mismatches found and fixed

### 3.1 Duplicate/overlapping mounting hardware at every corner (fixed)

**Finding**: With the app's default settings (`mount_detailed_frames=True` *and*
`at_corners=True`, both checked by default in `app.py`'s sidebar), `dxf_export.py` drew
**two** bracket representations at the same point: the real, detailed bracket geometry
from `mounted_frames.add_mounted_frame_geometry` (bolt holes, plate outline, tabs), *and*
a generic Phase-6 placeholder circle (`SUPPORT_SYMBOLS` layer, 50mm radius) from the
support-placement policy — landing on exactly the same corner. Confirmed concretely
(`testdrawing3.xlsx`): one such placeholder circle sat directly over **64** real
mounted-frame line endpoints.

This matches the reported symptom of duplicate/overlapping mounting brackets exactly.

**Fix** (`excel_to_cad/dxf_export.py`): once detailed hardware is drawn, the generic
placeholder is suppressed for any support point sourced from `"corner"`,
`"segment_endpoint"`, or `"frame_boundary"` — all three are guaranteed to land on a
frame terminus that already has real hardware. `"spacing"` and `"explicit"` placements
(which are not guaranteed to land on a frame end) are left untouched.

### 3.2 T-junction branch brackets not trimmed against the continuous rail (fixed)

**Finding**: The existing corner-overlap trimming (`_corner_bracket_suppression`, from a
prior session) only paired **frame endpoints** that coincide — correct for a plain
90° corner or multi-member junction, but T-junctions are different: a branch segment's
endpoint touches the *interior* of a continuous host segment's span (confirmed in
`connectivity.py`'s own docstring to be "a large fraction of genuine physical
connections" in the real sample data — not rare). The continuous host frame has **no
endpoint** at that touch point, so the existing pairwise endpoint check never fired.
Verified concretely: across all four real workbooks, **every one of the 21 T-junctions
present (10 in testdrawing3, 11 in testdrawing4)** left the branch frame's full end
bracket undrawn-around, overlapping the host's continuous rail.

**Fix** (`excel_to_cad/mounted_frames.py`, new `_t_junction_bracket_suppression`):
detects this using the actual transformed frame geometry — the same
closest-point-on-segment math `connectivity.py` already uses for segments, applied here
to the final tiled `Frame` objects. A frame endpoint within tolerance of a strictly
*interior* point of a different, non-collinear frame gets its own overlap zone trimmed,
exactly like a regular corner. The host is never trimmed (it has no endpoint there, and
the branch's trim-zone — sized to the shared 40×40 profile confirmed in §1 — already
clears the host's own rail width).

**Re-verified after the fix**: 0 of 21 T-junctions still have an untrimmed branch end
(down from 21). Bolt-hole counts are unchanged and exactly match expectations
(436/324/132/744 across the four workbooks, i.e. 4 holes × every frame long enough to
carry brackets) — confirming no bracket, bolt hole, or straight-run geometry was
removed; only the genuine overlap.

### 3.3 Items checked and found NOT to be bugs

- **Straight (collinear) runs**: both trim functions explicitly skip frame pairs whose
  directions are parallel/antiparallel (`|u·v| ≥ 0.999`) — confirmed by test and by
  inspection that no straight run's brackets are touched.
- **"Missing" bolt holes on short custom frames**: frames shorter than
  `MIN_FRAME_LENGTH_MM` (2×40 + 1 = 81mm) draw rails only, no end brackets at all — by
  design, since two 40mm-wide end brackets cannot physically fit on an 81mm-or-shorter
  piece. Confirmed this accounts for 100% of the "missing" circles when comparing raw
  frame count × 4 against actual circle count (1/2/1/8 such short frames across the four
  workbooks).
- **Multi-member (3+) junctions**: both trim functions operate per-pair over all frame
  endpoints regardless of how many meet at a node, so a 3-way junction gets every
  colliding pair trimmed independently — no special-casing needed or added.

## 4. Files changed and why

| File | Change |
|---|---|
| `excel_to_cad/dxf_export.py` | Suppress the generic placeholder bracket symbol wherever real mounted-frame hardware already covers that point (§3.1). |
| `excel_to_cad/mounted_frames.py` | Added `_closest_point_on_frame` + `_t_junction_bracket_suppression`; merged into `add_mounted_frame_geometry`'s existing trim flags via logical OR (§3.2). |
| `tests/test_dxf_export.py` | New test: `test_mounted_frame_hardware_suppresses_duplicate_corner_placeholder`. |
| `tests/test_mounted_frames.py` | New tests: `test_t_junction_branch_end_is_trimmed_against_continuous_rail`, `test_t_junction_suppression_ignores_collinear_continuations`. |

No other files were touched. No test workbook (`testdrawing*.xlsx`) was modified, per
instruction. All upstream logic (loading, connectivity, corner classification, frame
sequencing, reports) is unchanged — consistent with the project's own prior finding that
"only `dxf_export.py` needs revisiting" once a real reference becomes available.

## 5. Test results (actually executed, not assumed)

```
$ python -m pytest -q
223 passed in 2.22s
```

(220 pre-existing + 3 new: 1 for §3.1, 2 for §3.2.) No existing test was modified or
deleted to make this pass.

## 6. Sample output generated

`export_dxf(..., mount_detailed_frames=True)` was run against `testdrawing3.xlsx` and
`testdrawing4.xlsx` (the two workbooks containing T-junctions and corners). Both output
files:

- Pass `ezdxf.audit.Auditor` with **0 errors**.
- Render correctly via `ezdxf.addons.drawing` (matplotlib backend) — a zoomed view of
  one T-junction shows the branch frame's bracket (bolt hole intact) butting cleanly
  against the continuous host rail with no crossing/duplicate geometry; the full-drawing
  overview renders as a coherent, dimensioned, labeled wall layout.

## 7. Confirmed vs. needs-checking-in-AutoCAD

**Confirmed** (by this session, programmatically):
- Both fixes resolve their targeted overlap with before/after measurements.
- No regressions: full test suite passes, bolt-hole/bracket counts match
  hand-computed expectations exactly across all four real workbooks.
- Output DXF is structurally valid per `ezdxf`'s auditor.

**Not independently re-verified against the DWG at bolt-hole precision** (documented
limitation, see §1): the exact overlap-rectangle size used for trimming (40mm + 0.2mm
margin, ~44mm across) is sized from the already-existing `Non_standard_frame.py`
geometry (itself sourced from a supplied SolidWorks model, matching the DWG's stated
40×40mm profile), not re-measured from a dimensioned DWG close-up — none exists in the
file. If a more detailed reference view of an actual T-junction or corner connecting
plate becomes available, this specific numeric margin is worth re-checking against it.
- **Recommend opening the generated sample DXFs in AutoCAD directly** to visually
  confirm the T-junction and corner fixes at full scale/zoom, since this environment
  has no AutoCAD to do that final check itself.

## 8. Deliverable

A ZIP of the full project (source, tests, docs, `requirements.txt`, sample Excel
workbooks, this report) is provided, excluding the Python virtual environment and
caches. Git history (`git log`) records each change as a separate, documented commit.
