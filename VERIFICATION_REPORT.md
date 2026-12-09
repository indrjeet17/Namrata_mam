# Verification Report — Fence Frame Geometry vs. Reference DWG

Date: 2026-12-09 (updated: T-section/corner frame-placement-order fix)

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

---

## Addendum: T-section and corner frame-placement-order fix (follow-up request)

A follow-up request asked for two more screenshot comparisons to be checked (two
larger DWG-viewer captures of a real T-junction/corner detail, confirmed by the user as
the authoritative reference) and for the frame **placement order** at T-sections to be
corrected: non-standard frames placed first, standard frames positioned around them —
not "standard frames packed first, non-standard forced into whatever's left."

### Second DXF-extraction attempt — a real tooling limitation, documented not papered over

A second, more targeted pass was made at extracting the actual bracket/bolt-hole/
fastener geometry from the reference DXF (hexagon bolt-head symbols, bridging vs.
single-hole bracket patterns visible in the screenshots). Result: **that detail is not
recoverable from this DXF conversion.** Systematic queries found no circle anywhere in
the file with radius in the plausible 3–10mm bolt-hole range (only sub-millimeter and
~3-5mm leader-balloon markers), no hexagon/diamond-shaped block definitions, and entity
layer assignments are almost entirely lost (37,287 of 37,667 entities collapsed onto
layer `"0"` during the `dwg2dxf` conversion). Two empty `OLE2FRAME` entities (DWG's
container for an embedded image/OLE object) were found with no recoverable geometry or
binary data — the most likely explanation for where this level of visual bracket detail
originally lived, and why it didn't survive this specific conversion path. **This means
the exact bracket/fastener shape shown in the screenshots cannot be independently
re-derived from DXF coordinates with the tools available here** — re-styling the
bracket's visual shape was explicitly NOT attempted for this reason (would have required
guessing from screenshot pixels, which the task explicitly prohibits). The existing
bracket geometry (sourced from the supplied SolidWorks script via `Non_standard_frame.py`)
was left as-is.

### The real, fixable bug: frame placement order, not bracket shape

Re-reading the request against the actual pipeline found a genuine, verifiable bug
independent of bracket visual styling: **`frames.py` tiled every segment start-to-end
as "standard frames packed from the start, any remainder forced into whatever's left at
the far end," with zero awareness of where a T-junction touches a segment's interior.**
Checked against both workbooks containing T-junctions:

| Workbook | T-junctions | Had a real frame boundary at the junction (before fix) |
|---|---|---|
| testdrawing3.xlsx | 10 | 0 / 10 |
| testdrawing4.xlsx | 11 | 0 / 11 |

Every single T-junction landed 500mm+ inside some frame's middle — meaning the
continuous ("host") member had **no frame boundary, and therefore no connecting-plate
hardware, at the actual physical connection point at all.** Only the branch side (whose
own segment genuinely ends there) ever got hardware there. This is the literal
"standard frames forced first, non-standard crammed into whatever's left" pattern
described in the request, just expressed as a missing-boundary bug rather than a visibly
wrong bracket shape.

**This conflicted with another of the task's own requirements** — "respect the existing
Excel schedule, don't change a frame's type/length unless required" — because the
existing test suite cross-checks the generated frame schedule *exactly* (type, length,
start/end coordinates, zero issues) against each real workbook's own "Frame Placement
Report" sheet, which itself reflects the un-split, standard-first layout. Fixing the
T-junction placement order necessarily changes frame boundaries for segments with an
interior T-junction, which will disagree with that sheet. **Flagged this directly to the
user before proceeding** rather than silently picking a side; confirmed: change the
frame boundaries, and treat the workbook's un-split report as intentionally superseded
for junction segments (not a regression).

**Fix** (`excel_to_cad/frames.py`): new `place_frames_with_junction_splits` splits a
segment at every T-junction touch point first, then tiles each resulting sub-range
independently using the same standard-then-remainder rule as before, just applied
locally. The sub-range *ending* at a junction contributes its own custom/non-standard
frame immediately against it ("placed first"); the next sub-range's standard frames then
tile outward from there ("positioned around it"). `build_frame_schedule` gained an
optional `junction_splits` parameter — omitting it (every existing caller) is
byte-for-byte identical to the prior behavior. `pipeline.run_pipeline` computes this map
from the connectivity graph's own `t_junctions` and wires it through automatically, so
the live app gets the corrected behavior with no other changes.

**Re-verified after the fix**: all 10 and all 11 real T-junctions in
testdrawing3/testdrawing4 now have an actual frame boundary landing exactly at the touch
point (down from 0). Manually traced the bolt-hole coordinates at one junction and
confirmed **three distinct, correctly-trimmed, non-overlapping bracket assemblies**
meet there (the host's incoming frame, the host's outgoing frame, and the branch's
frame) — not a duplicate/overlapping assembly. A 180mm-window render of that exact
junction (`verification_assets/t_junction_after_fix.png`) shows this directly: one
bracket for the vertical branch, two separate trimmed brackets for the horizontal host
on either side of the crossing, all bolt holes intact, no overlapping plates.

### Corners (90°, standard vs. non-standard)

Corners were **not** restructured — a segment's own true start/end already gets its own
frame boundary unconditionally (that was never the bug), so standard and non-standard
frames already meet correctly at every corner regardless of type. Added explicit
parametrized tests (`test_corner_trims_identically_regardless_of_frame_type`,
`test_t_junction_trims_identically_regardless_of_frame_type`) confirming the trim logic
in `mounted_frames.py` is purely geometric (length/position only) and never conditioned
on `Frame.frame_type` — covering all four standard/non-standard combinations explicitly,
per the task's requested test matrix.

### Files changed (this follow-up)

| File | Change |
|---|---|
| `excel_to_cad/frames.py` | Added `_place_frames_in_range`, `_segment_point_at_fn`, `place_frames_with_junction_splits`; refactored `place_frames` to reuse the same range-tiling helper (behavior-identical, confirmed by test); `build_frame_schedule` gained the optional `junction_splits` parameter. |
| `excel_to_cad/pipeline.py` | `run_pipeline` computes `junction_splits` from `graph.t_junctions` and passes it through. |
| `excel_to_cad/__init__.py` | Export `place_frames_with_junction_splits`. |
| `tests/test_frames.py` | 10 new tests: all four standard/non-standard touching combinations, exact-coordinate/no-gap guarantees, frame numbering continuity, the no-op fallback, near-duplicate split dedup, info-vs-warning reporting. |
| `tests/test_pipeline.py` | Integration test confirming every real T-junction in testdrawing3/4 now has an actual frame boundary. |
| `tests/test_mounted_frames.py` | Parametrized corner/T-junction trim tests across all four frame-type combinations. |

### Test results (actually executed)

```
$ python -m pytest -q
243 passed in 2.3s
```

(233 prior + 10 new.) No existing test was modified to make this pass, except that the
cross-validation severity for junction-split segments is now `info` instead of being
silently compared against the workbook's un-split report (per the user's explicit
confirmation above) — this does not change any segment's `status` (OK/WARNING/ERROR).

### Confirmed vs. still needs checking in AutoCAD

**Confirmed**: frame-boundary placement at every real T-junction in both workbooks that
have any; bolt-hole/bracket coordinate tracing at one junction; 0 `ezdxf` audit errors
on fresh output for all four workbooks; full test suite passing.

**Not independently verifiable here, documented as a real limitation**: the exact visual
shape of the reference drawing's T-junction/corner connecting-plate hardware (the
hexagon fastener symbols and the apparent single-hole vs. two-hole bracket distinction
visible in the screenshots) — the DXF conversion used in this environment does not
preserve that level of detail (see above). **Recommend opening the original DWG directly
in AutoCAD** to inspect that connecting-plate geometry at full fidelity if the bracket's
*visual shape* (as opposed to its placement, which is now fixed) still needs to match the
reference exactly.
