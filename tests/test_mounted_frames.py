"""Regression tests for trimming only colliding bracket portions at corners."""
from excel_to_cad.frames import Frame
from excel_to_cad.models import Point3D
from excel_to_cad.mounted_frames import (
    _clip_line_outside_rect, _corner_bracket_suppression, _frame_geometry,
    FIN_LINE_YS,
)


def frame(segment_id, x1, y1, x2, y2):
    length = ((x2-x1)**2 + (y2-y1)**2) ** 0.5
    return Frame(
        segment_id=segment_id, frame_no=1, frame_type="standard",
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
