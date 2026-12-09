"""
Tests for excel_to_cad.frames (Phase 4: frame sequencing).

Covers the standard/custom frame math directly, placement along
horizontal/vertical/diagonal segments, cross-validation against a
workbook's own reported frame counts/lengths, and -- most importantly --
an exact cross-check of every computed frame (type, length, start, end)
against all four real workbooks' own independently-generated Frame
Placement Report sheets.
"""

import math
from pathlib import Path

import openpyxl
import pytest

from excel_to_cad import (
    Point3D,
    Segment,
    build_frame_schedule,
    compute_frame_counts,
    load_segments,
    place_frames,
    place_frames_with_junction_splits,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
REAL_WORKBOOKS = [
    REPO_ROOT / "testdrawing1.xlsx",
    REPO_ROOT / "testdrawing2.xlsx",
    REPO_ROOT / "testdrawing3.xlsx",
    REPO_ROOT / "testdrawing4.xlsx",
]


def seg(segment_id, x1, y1, x2, y2, z1=0.0, z2=0.0, **kwargs):
    return Segment(
        wall_id="W1", segment_id=segment_id,
        start=Point3D(x1, y1, z1), end=Point3D(x2, y2, z2),
        **kwargs,
    )


# ---------------------------------------------------------------------
# compute_frame_counts
# ---------------------------------------------------------------------

def test_plan_worked_example_14587mm():
    # The plan's own worked example.
    count, remainder = compute_frame_counts(14587.44234, 1200)
    assert count == 12
    assert remainder == pytest.approx(187.44234, abs=1e-5)


def test_plan_worked_example_6550mm():
    count, remainder = compute_frame_counts(6550, 1200)
    assert count == 5
    assert remainder == pytest.approx(550, abs=1e-9)


def test_exact_multiple_has_no_remainder():
    count, remainder = compute_frame_counts(3600, 1200)
    assert count == 3
    assert remainder == 0.0


def test_segment_shorter_than_standard_length():
    count, remainder = compute_frame_counts(900, 1200)
    assert count == 0
    assert remainder == pytest.approx(900)


def test_floating_point_noise_just_below_exact_multiple_does_not_undercount():
    # Represents an intended-exact 3600mm, corrupted by float noise.
    count, remainder = compute_frame_counts(3599.9999999999995, 1200)
    assert count == 3
    assert remainder == 0.0


def test_floating_point_noise_just_above_exact_multiple_does_not_leave_tiny_remainder():
    count, remainder = compute_frame_counts(3600.0000000000005, 1200)
    assert count == 3
    assert remainder == 0.0


def test_non_positive_length_raises():
    with pytest.raises(ValueError):
        compute_frame_counts(0, 1200)
    with pytest.raises(ValueError):
        compute_frame_counts(-100, 1200)


def test_non_positive_frame_size_raises():
    with pytest.raises(ValueError):
        compute_frame_counts(1000, 0)


# ---------------------------------------------------------------------
# place_frames: orientation-agnostic placement, boundary exactness
# ---------------------------------------------------------------------

def test_horizontal_segment_frame_placement():
    s = seg("S1", 0, 0, 6550, 0)
    frames = place_frames(s, 1200)
    assert [f.frame_type for f in frames] == ["standard"] * 5 + ["custom"]
    assert frames[-1].length_mm == pytest.approx(550)
    assert frames[0].start == Point3D(0, 0, 0)
    assert frames[-1].end == s.end


def test_vertical_segment_frame_placement():
    s = seg("S1", 0, 0, 0, 2500)
    frames = place_frames(s, 1200)
    assert len(frames) == 3  # 2 standard + 1 custom (100mm)
    assert frames[-1].frame_type == "custom"
    assert frames[-1].length_mm == pytest.approx(100)
    assert frames[0].start == s.start
    assert frames[-1].end == s.end


def test_diagonal_segment_frame_placement():
    s = seg("S1", 0, 0, 3000, 4000)  # length 5000 (3-4-5 triangle)
    frames = place_frames(s, 1200)
    assert s.geometric_length_mm == pytest.approx(5000)
    total_length = sum(f.length_mm for f in frames)
    assert total_length == pytest.approx(5000)
    assert frames[0].start == s.start
    assert frames[-1].end == s.end
    # Each frame boundary must lie exactly on the line from start to end.
    for f in frames:
        for point in (f.start, f.end):
            # Cross product of (end-start) and (point-start) should be ~0
            # for colinearity in the XY plane.
            cross = (s.end.x - s.start.x) * (point.y - s.start.y) - \
                    (s.end.y - s.start.y) * (point.x - s.start.x)
            assert abs(cross) < 1e-6


def test_exact_multiple_segment_has_no_custom_frame():
    s = seg("S1", 0, 0, 3600, 0)
    frames = place_frames(s, 1200)
    assert len(frames) == 3
    assert all(f.frame_type == "standard" for f in frames)
    assert frames[-1].end == s.end  # still exact, not drifted


def test_segment_shorter_than_standard_is_single_custom_frame():
    s = seg("S1", 0, 0, 900, 0)
    frames = place_frames(s, 1200)
    assert len(frames) == 1
    assert frames[0].frame_type == "custom"
    assert frames[0].length_mm == pytest.approx(900)
    assert frames[0].start == s.start
    assert frames[0].end == s.end


def test_no_zero_length_custom_frame_created():
    s = seg("S1", 0, 0, 2400, 0)  # exact multiple of 1200
    frames = place_frames(s, 1200)
    assert all(f.length_mm > 0 for f in frames)
    assert not any(f.frame_type == "custom" for f in frames)


def test_frame_numbers_are_sequential_from_one():
    s = seg("S1", 0, 0, 6550, 0)
    frames = place_frames(s, 1200)
    assert [f.frame_no for f in frames] == list(range(1, len(frames) + 1))


def test_frames_have_no_gaps_or_overlaps():
    s = seg("S1", 0, 0, 6550, 0)
    frames = place_frames(s, 1200)
    for prev, curr in zip(frames, frames[1:]):
        assert prev.cumulative_end_mm == pytest.approx(curr.cumulative_start_mm)
        assert prev.end == curr.start


def test_near_zero_length_segment_raises():
    s = seg("S1", 0, 0, 0, 0.0001)
    with pytest.raises(ValueError):
        place_frames(s, 1200)


# ---------------------------------------------------------------------
# build_frame_schedule: per-segment independence, cross-validation
# ---------------------------------------------------------------------

def test_remainder_not_carried_across_segments():
    segments = [seg("S1", 0, 0, 1300, 0), seg("S2", 2000, 0, 2500, 0)]
    frames, issues = build_frame_schedule(segments)
    s1_frames = [f for f in frames if f.segment_id == "S1"]
    s2_frames = [f for f in frames if f.segment_id == "S2"]
    assert [f.frame_type for f in s1_frames] == ["standard", "custom"]
    assert s1_frames[-1].length_mm == pytest.approx(100)
    # S2 is only 500mm -- if the 100mm remainder had leaked in, this would
    # be wrong; it must be sequenced fresh as its own single custom frame.
    assert [f.frame_type for f in s2_frames] == ["custom"]
    assert s2_frames[0].length_mm == pytest.approx(500)


def test_segment_uses_its_own_standard_frame_size_when_given():
    s = seg("S1", 0, 0, 2000, 0, standard_frame_size_mm=1000.0)
    frames, _ = build_frame_schedule([s])
    assert [f.frame_type for f in frames] == ["standard", "standard"]
    assert all(f.length_mm == pytest.approx(1000) for f in frames)


def test_segment_falls_back_to_default_frame_size_when_absent():
    s = seg("S1", 0, 0, 2500, 0)  # no standard_frame_size_mm set
    frames, _ = build_frame_schedule([s], default_standard_frame_length_mm=1000.0)
    assert [f.frame_type for f in frames] == ["standard", "standard", "custom"]


def test_matching_reported_values_produce_no_warnings():
    s = seg(
        "S1", 0, 0, 6550, 0,
        reported_standard_frame_count=5,
        reported_custom_frame_length_mm=550.0,
    )
    _, issues = build_frame_schedule([s])
    assert issues == []


def test_reported_standard_count_disagreement_is_flagged_not_overwritten():
    s = seg(
        "S1", 0, 0, 6550, 0,
        reported_standard_frame_count=4,  # wrong on purpose -- real answer is 5
        reported_custom_frame_length_mm=550.0,
    )
    frames, issues = build_frame_schedule([s])
    standard = [f for f in frames if f.frame_type == "standard"]
    assert len(standard) == 5  # our own calculation wins, not silently "corrected" to 4
    assert len(issues) == 1
    assert "Standard frame count disagreement" in issues[0].message


def test_reported_custom_length_disagreement_is_flagged():
    s = seg(
        "S1", 0, 0, 6550, 0,
        reported_standard_frame_count=5,
        reported_custom_frame_length_mm=999.0,  # wrong on purpose
    )
    _, issues = build_frame_schedule([s])
    assert len(issues) == 1
    assert "Custom frame length disagreement" in issues[0].message


def test_reported_value_rounding_does_not_trigger_false_warning():
    # Mirrors the real data: true remainder 400.664002460644, reported
    # (rounded) as 400.66 -- must not be flagged as a disagreement.
    s = seg(
        "S1", 0, 0, 5200.664002460644, 0,
        reported_standard_frame_count=4,
        reported_custom_frame_length_mm=400.66,
    )
    _, issues = build_frame_schedule([s])
    assert issues == []


def test_zero_length_segment_is_reported_as_error_not_raised():
    s = seg("S1", 5, 5, 5, 5)
    frames, issues = build_frame_schedule([s])
    assert frames == []
    assert len(issues) == 1
    assert issues[0].severity == "error"


# ---------------------------------------------------------------------
# Real-data validation
# ---------------------------------------------------------------------

@pytest.mark.parametrize("path", REAL_WORKBOOKS)
def test_build_frame_schedule_matches_workbook_frame_placement_report_exactly(path):
    result = load_segments(path)
    frames, issues = build_frame_schedule(result.segments)
    assert issues == []

    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Frame Placement Report"]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    header = list(ws.iter_rows(min_row=1, max_row=1, values_only=True))[0]
    idx = {h: i for i, h in enumerate(header)}

    assert len(rows) == len(frames)
    frames_by_key = {(f.segment_id, f.frame_no): f for f in frames}

    for row in rows:
        key = (row[idx["Segment ID"]], row[idx["Frame No"]])
        match = frames_by_key.get(key)
        assert match is not None, f"Missing computed frame for {key}"
        assert match.frame_type == row[idx["Frame Type"]].lower()
        assert match.length_mm == pytest.approx(row[idx["Frame Length"]], abs=0.01)
        for axis, reported in zip(
            match.start.as_tuple(),
            (row[idx["Start X"]], row[idx["Start Y"]], row[idx["Start Z"]]),
        ):
            assert axis == pytest.approx(reported, abs=0.01)
        for axis, reported in zip(
            match.end.as_tuple(),
            (row[idx["End X"]], row[idx["End Y"]], row[idx["End Z"]]),
        ):
            assert axis == pytest.approx(reported, abs=0.01)


def test_testdrawing4_s1_matches_plan_worked_example():
    result = load_segments(REPO_ROOT / "testdrawing4.xlsx")
    s1 = next(s for s in result.segments if s.segment_id == "S1")
    frames, issues = build_frame_schedule([s1])
    assert issues == []
    standard = [f for f in frames if f.frame_type == "standard"]
    custom = [f for f in frames if f.frame_type == "custom"]
    assert len(standard) == 12
    assert len(custom) == 1
    assert custom[0].length_mm == pytest.approx(187.44233840869128, abs=1e-6)


def test_testdrawing3_s5_shorter_than_standard_is_single_custom_frame():
    result = load_segments(REPO_ROOT / "testdrawing3.xlsx")
    s5 = next(s for s in result.segments if s.segment_id == "S5")
    frames, issues = build_frame_schedule([s5])
    assert issues == []
    assert len(frames) == 1
    assert frames[0].frame_type == "custom"
    assert frames[0].length_mm == pytest.approx(1039.015671984569, abs=1e-6)


# ---------------------------------------------------------------------
# place_frames_with_junction_splits: T-junction frame-boundary placement.
#
# "Position the non-standard frame first at the T-section, then the
# standard frames around it" (not a change to the workbook's own reported
# whole-segment standard-count/custom-length -- see
# build_frame_schedule's junction_splits docstring) is read geometrically
# as: a real frame boundary must land exactly at the junction, and
# whichever sub-range on either side of it isn't an exact multiple of the
# standard length contributes ITS custom frame immediately against that
# boundary -- covering all four standard/non-standard touching
# combinations below, using only exact arithmetic against the known
# standard length (1200mm), not invented engineering dimensions.
# ---------------------------------------------------------------------

def _touching_frames(frames, split_distance_mm):
    """The frame ending at split_distance_mm (left of the split) and the
    frame starting there (right of the split), by cumulative distance."""
    left = next(f for f in frames if f.cumulative_end_mm == pytest.approx(split_distance_mm, abs=1e-6))
    right = next(f for f in frames if f.cumulative_start_mm == pytest.approx(split_distance_mm, abs=1e-6))
    return left, right


def test_junction_split_standard_to_standard():
    # [0,2400] = exactly 2 standard frames (no remainder); [2400,3600] =
    # exactly 1 standard frame -- both sides of the split are standard.
    s = seg("S1", 0, 0, 3600, 0)
    frames = place_frames_with_junction_splits(s, [2400.0], 1200.0)
    left, right = _touching_frames(frames, 2400.0)
    assert left.frame_type == "standard" and left.length_mm == pytest.approx(1200.0)
    assert right.frame_type == "standard" and right.length_mm == pytest.approx(1200.0)
    assert sum(f.length_mm for f in frames) == pytest.approx(3600.0)


def test_junction_split_standard_to_non_standard():
    # [0,2400] = exactly 2 standard frames; [2400,3100] = 700mm, shorter
    # than one standard frame -- a single custom frame on the right.
    s = seg("S1", 0, 0, 3100, 0)
    frames = place_frames_with_junction_splits(s, [2400.0], 1200.0)
    left, right = _touching_frames(frames, 2400.0)
    assert left.frame_type == "standard"
    assert right.frame_type == "custom" and right.length_mm == pytest.approx(700.0)


def test_junction_split_non_standard_to_standard():
    # [0,1300] = 1300mm = 1 standard + 100mm remainder -- custom touches
    # the junction from the left; [1300,2500] = exactly 1200mm standard.
    s = seg("S1", 0, 0, 2500, 0)
    frames = place_frames_with_junction_splits(s, [1300.0], 1200.0)
    left, right = _touching_frames(frames, 1300.0)
    assert left.frame_type == "custom" and left.length_mm == pytest.approx(100.0)
    assert right.frame_type == "standard" and right.length_mm == pytest.approx(1200.0)


def test_junction_split_non_standard_to_non_standard():
    # [0,1300] = custom 100mm remainder touching from the left;
    # [1300,2000] = 700mm, shorter than one standard frame -- custom from
    # the right too.
    s = seg("S1", 0, 0, 2000, 0)
    frames = place_frames_with_junction_splits(s, [1300.0], 1200.0)
    left, right = _touching_frames(frames, 1300.0)
    assert left.frame_type == "custom" and left.length_mm == pytest.approx(100.0)
    assert right.frame_type == "custom" and right.length_mm == pytest.approx(700.0)


def test_junction_split_preserves_standard_length_and_total_coverage():
    """Standard frames elsewhere in the schedule keep their full intended
    length -- splitting at a junction only affects the two sub-ranges
    immediately adjacent to it, not the rest of the segment -- and every
    frame's length still sums to the segment's total (no gaps/overlaps
    introduced by splitting)."""
    s = seg("S1", 0, 0, 6000, 0)
    frames = place_frames_with_junction_splits(s, [3700.0], 1200.0)
    standard = [f for f in frames if f.frame_type == "standard"]
    assert all(f.length_mm == pytest.approx(1200.0) for f in standard)
    assert sum(f.length_mm for f in frames) == pytest.approx(6000.0)
    # frame_no is contiguous and 1-based across the whole segment, not
    # reset per sub-range.
    assert [f.frame_no for f in frames] == list(range(1, len(frames) + 1))


def test_junction_split_endpoint_coordinates_are_exact():
    """The frame touching the segment's own true end still snaps exactly
    to segment.end (same float-exactness guarantee place_frames gives),
    and the two frames touching the split point share that exact
    coordinate -- no gap or overlap at the junction."""
    s = seg("S1", 100.0, 200.0, 100.0 + 2500.0, 200.0)
    frames = place_frames_with_junction_splits(s, [1300.0], 1200.0)
    left, right = _touching_frames(frames, 1300.0)
    assert left.end.as_tuple() == right.start.as_tuple()
    assert frames[-1].end.as_tuple() == s.end.as_tuple()


def test_junction_split_with_no_real_splits_matches_place_frames():
    """A split distance at (or within tolerance of) either true endpoint
    isn't a real junction -- it's filtered out, falling back to plain
    place_frames behavior, not an invented near-zero-length frame."""
    s = seg("S1", 0, 0, 2500, 0)
    via_splits = place_frames_with_junction_splits(s, [0.0, 2500.0], 1200.0)
    via_plain = place_frames(s, 1200.0)
    assert [(f.frame_type, round(f.length_mm, 6)) for f in via_splits] == \
        [(f.frame_type, round(f.length_mm, 6)) for f in via_plain]


def test_junction_split_dedupes_near_duplicate_split_points():
    """Two T-junctions whose touch points land within tolerance of each
    other (e.g. two branches meeting the host at ~the same spot) must not
    create a degenerate near-zero-length frame between them."""
    s = seg("S1", 0, 0, 2500, 0)
    frames = place_frames_with_junction_splits(s, [1300.0, 1300.0005], 1200.0, tolerance_mm=1e-3)
    distances = sorted({round(f.cumulative_start_mm, 2) for f in frames} |
                        {round(f.cumulative_end_mm, 2) for f in frames})
    assert 1300.0 in [round(d, 1) for d in distances]
    assert all(f.length_mm > 1e-3 for f in frames)


def test_build_frame_schedule_with_junction_splits_adds_info_not_warning():
    """A segment that gets split emits an informational note (not a
    warning) explaining why its standard/custom counts now differ from
    the workbook's own single whole-segment report -- the workbook report
    is intentionally superseded here, not disagreed with."""
    s = seg(
        "S1", 0, 0, 2500, 0,
        reported_standard_frame_count=2, reported_custom_frame_length_mm=100.0,
    )
    frames, issues = build_frame_schedule([s], junction_splits={"S1": [1300.0]})
    assert len(frames) == 3  # custom(1200..) + standard + ... matches the 4-combo tests above
    assert all(i.severity == "info" for i in issues)
    assert any("T-junction" in i.message for i in issues)


def test_build_frame_schedule_without_junction_splits_is_unaffected():
    """Omitting junction_splits (the default) leaves existing behavior
    completely unchanged -- same frames, same warnings, as before this
    feature existed."""
    s = seg("S1", 0, 0, 2500, 0, reported_standard_frame_count=2)
    with_default = build_frame_schedule([s])
    without_param = build_frame_schedule([s], junction_splits=None)
    assert with_default == without_param
