"""Regression tests for trimming only colliding bracket portions at corners."""
import pytest

from excel_to_cad.frames import Frame
from excel_to_cad.models import Point3D
from excel_to_cad.mounted_frames import (
    _clip_line_outside_rect, _corner_bracket_suppression, _frame_geometry,
    _t_junction_bracket_suppression, FIN_LINE_YS,
)


def frame(segment_id, x1, y1, x2, y2, frame_type="standard"):
    length = ((x2-x1)**2 + (y2-y1)**2) ** 0.5
    return Frame(
        segment_id=segment_id, frame_no=1, frame_type=frame_type,
        length_mm=length, start=Point3D(x1, y1), end=Point3D(x2, y2),
        cumulative_start_mm=0, cumulative_end_mm=length,
    )


def test_perpendicular_frames_mark_only_shared_end_zones_for_trimming():
    frames = [frame("horizontal", 0, 0, 1200, 0), frame("vertical", 1200, 0, 1200, 1200)]
    trim_start, trim_end = _corner_bracket_suppression(frames)
    assert trim_end == [True, False]
    assert trim_start == [False, True]


def test_collinear_adjacent_frames_keep_their_end_brackets():
    frames = [frame("straight-a", 0, 0, 1200, 0), frame("straight-b", 1200, 0, 2400, 0)]
    trim_start, trim_end = _corner_bracket_suppression(frames)
    assert trim_start == [False, False]
    assert trim_end == [False, False]


def test_line_clipping_preserves_both_parts_outside_overlap_rectangle():
    pieces = _clip_line_outside_rect((-10, 0, 50, 0), (0, -5, 40, 5))
    assert len(pieces) == 2
    assert pieces[0] == (-10, 0, 0.0, 0.0)
    assert pieces[1] == (40.0, 0.0, 50, 0)


def test_corner_trim_keeps_bolt_holes_and_non_overlapping_bracket_geometry():
    lines, arcs, circles = _frame_geometry(1200, trim_start_overlap=True)
    assert len(circles) == 4  # both bolt holes on both end brackets remain
    assert len(arcs) > 0  # outer tab corners remain; only central arcs are clipped
    assert len(lines) > 0
    # Rails/fins remain continuous to the corner.
    assert any(x1 == 0.0 and x2 == 1200 + 2 * 0.0714 - (40.0 + 0.0714)
               and y1 == FIN_LINE_YS[0] for x1, y1, x2, y2 in lines)


def test_straight_frame_geometry_keeps_full_brackets():
    full_lines, full_arcs, full_circles = _frame_geometry(1200)
    assert len(full_arcs) == 16
    assert len(full_circles) == 4


def test_t_junction_branch_end_is_trimmed_against_continuous_rail():
    """A branch frame whose endpoint butts into the INTERIOR of a
    continuous host frame's span (a T-junction -- confirmed in
    connectivity.py to be a common real connection, not an edge case) must
    have that end's own overlap zone trimmed, the same as a regular corner.
    Before this fix, _corner_bracket_suppression only paired frame
    ENDPOINTS, so a T-junction (whose host frame has no endpoint at the
    touch point) was never trimmed -- the branch's full end bracket
    overlapped the host's continuous rail."""
    host = frame("host", 0, 0, 2400, 0)
    branch = frame("branch", 1200, 0, 1200, 1200)
    frames = [host, branch]

    # The old endpoint-only check finds nothing: the host has no endpoint
    # at (1200, 0), only its interior.
    corner_trim_start, corner_trim_end = _corner_bracket_suppression(frames)
    assert corner_trim_start == [False, False]
    assert corner_trim_end == [False, False]

    t_trim_start, t_trim_end = _t_junction_bracket_suppression(frames)
    assert t_trim_start == [False, True]  # branch's start touches the host's interior
    assert t_trim_end == [False, False]
    assert t_trim_start[0] is False and t_trim_end[0] is False  # host itself is never trimmed


def test_t_junction_suppression_ignores_collinear_continuations():
    """A frame whose endpoint touches another frame's interior but runs
    collinear with it (not a real junction, just two frames covering
    adjacent spans of what is geometrically the same line) must not be
    trimmed."""
    frames = [frame("a", 0, 0, 1200, 0), frame("b", 600, 0, 1800, 0)]
    trim_start, trim_end = _t_junction_bracket_suppression(frames)
    assert trim_start == [False, False]
    assert trim_end == [False, False]


# ---------------------------------------------------------------------
# Trimming is purely geometric (length/position), never conditioned on
# Frame.frame_type -- _frame_geometry only ever sees a length_mm and two
# booleans, so every standard/non-standard combination at a corner or
# T-junction must trim identically. These exercise all four combinations
# explicitly, per the task's "standard-to-standard / standard-to-non-
# standard / non-standard-to-standard / non-standard-to-non-standard"
# connection matrix.
# ---------------------------------------------------------------------

@pytest.mark.parametrize(
    "left_type,right_type",
    [
        ("standard", "standard"),
        ("standard", "custom"),
        ("custom", "standard"),
        ("custom", "custom"),
    ],
)
def test_corner_trims_identically_regardless_of_frame_type(left_type, right_type):
    horizontal = frame("h", 0, 0, 1200, 0, frame_type=left_type)
    vertical = frame("v", 1200, 0, 1200, 900, frame_type=right_type)
    trim_start, trim_end = _corner_bracket_suppression([horizontal, vertical])
    assert trim_end[0] is True   # horizontal's end (at the corner) trimmed
    assert trim_start[1] is True  # vertical's start (at the corner) trimmed
    assert trim_start[0] is False and trim_end[1] is False  # far ends untouched


@pytest.mark.parametrize(
    "branch_type,host_segment_type",
    [
        ("standard", "standard"),
        ("standard", "custom"),
        ("custom", "standard"),
        ("custom", "custom"),
    ],
)
def test_t_junction_trims_identically_regardless_of_frame_type(branch_type, host_segment_type):
    host = frame("host", 0, 0, 2400, 0, frame_type=host_segment_type)
    branch = frame("branch", 1200, 0, 1200, 900, frame_type=branch_type)
    trim_start, trim_end = _t_junction_bracket_suppression([host, branch])
    assert trim_start == [False, True]  # host has no endpoint here, never trimmed by this pass
    assert trim_end == [False, False]
