"""Mount detailed fence-frame hardware along each standard/custom outline segment.

Geometry dimensions are reused from the project's Non_standard_frame.py source.
The frame's local X axis follows each segment and local Y is its perpendicular.
"""
import math
from .frames import Frame

OFFSET = 0.0714
BRACKET_WIDTH = 40.0
LEFT_BRACKET_LINES = [(35.0714, 86.2142, 5.0714, 86.2142), (5.0714, -83.7858, 35.0714, -83.7858), (40.0714, 41.2142, 0.0714, 41.2142), (40.0714, 31.2142, 0.0714, 31.2142), (0.0714, -28.7858, 40.0714, -28.7858), (0.0714, -38.7858, 40.0714, -38.7858), (3.0514, 21.2142, 37.0914, 21.2142), (37.0914, -18.7858, 3.0514, -18.7858), (40.0714, 18.2342, 40.0714, -15.8058), (40.0714, 21.2142, 37.0914, 21.2142), (40.0714, 18.2142, 40.0714, 21.2142), (40.0714, -18.7858, 40.0714, -15.7858), (37.0914, -18.7858, 40.0714, -18.7858), (0.0714, -18.7858, 3.0514, -18.7858), (3.0514, 21.2142, 0.0714, 21.2142), (0.0714, 41.2142, 0.0714, 81.2142), (0.0714, 31.2142, 0.0714, 41.2142), (0.0714, 21.2142, 0.0714, 31.2142), (40.0714, 41.2142, 40.0714, 81.2142), (40.0714, 31.2142, 40.0714, 41.2142), (40.0714, 21.2142, 40.0714, 31.2142), (0.0714, -18.7858, 0.0714, -28.7858), (0.0714, -28.7858, 0.0714, -38.7858), (0.0714, -38.7858, 0.0714, -78.7858), (40.0714, -18.7858, 40.0714, -28.7858), (40.0714, -28.7858, 40.0714, -38.7858), (40.0714, -38.7858, 40.0714, -78.7858)]
LEFT_BRACKET_ARCS = [(3.0514, 18.2342, 2.98, 90, 180), (37.0914, 18.2342, 2.98, 0, 90), (37.0914, -15.8058, 2.98, 270, 360), (3.0514, -15.8058, 2.98, 180, 270), (5.0714, 81.2142, 5.0, 90, 180), (35.0714, 81.2142, 5.0, 0, 90), (35.0714, -78.7858, 5.0, 270, 360), (5.0714, -78.7858, 5.0, 180, 270)]
LEFT_BRACKET_CIRCLES = [(20.0714, 66.2142, 7.0), (20.0714, -63.7858, 7.0)]
FIN_LINE_YS = [21.2142, 18.2142, 7.3642, 6.9142, 6.3142, 5.642, 2.422, 2.0008, 1.594, 0.8344, 0.4276, 0.0064, -3.2136, -3.8858, -4.4858, -4.9358, -15.7858, -18.7858]
BRACKET_INNER_X = BRACKET_WIDTH + OFFSET
BRACKET_OUTER_X = OFFSET
RIGHT_POLYLINE_Y_SPAN = (21.2142, -78.7858)
LEFT_POLYLINE = [(BRACKET_OUTER_X, 21.2142), (BRACKET_OUTER_X, -18.7858)]
MIN_FRAME_LENGTH_MM = 2 * BRACKET_WIDTH + 1.0


def _mirror_x(x, length_mm):
    return (length_mm + 2 * OFFSET) - x


def _mirror_arc(arc, length_mm):
    cx, cy, radius, start, end = arc
    return (_mirror_x(cx, length_mm), cy, radius, (180 - end) % 360, (180 - start) % 360)


def _clip_line_outside_rect(line, rect, eps=1e-9):
    """Return portions of a line segment outside an axis-aligned rectangle.

    The rectangle is a local corner overlap zone. Only the part inside it is
    removed; the rest of the same bracket line is retained.
    """
    x1, y1, x2, y2 = line
    xmin, ymin, xmax, ymax = rect
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for pval, qval in ((-dx, x1 - xmin), (dx, xmax - x1),
                       (-dy, y1 - ymin), (dy, ymax - y1)):
        if abs(pval) <= eps:
            if qval < 0:
                return [line]
            continue
        r = qval / pval
        if pval < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return [line]

    # [t0, t1] is the portion inside the rectangle. Preserve the two outside
    # portions, if present, without deleting the entire bracket line.
    result = []
    if t0 > eps:
        result.append((x1, y1, x1 + dx*t0, y1 + dy*t0))
    if t1 < 1.0 - eps:
        result.append((x1 + dx*t1, y1 + dy*t1, x2, y2))
    return [seg for seg in result
            if math.hypot(seg[2]-seg[0], seg[3]-seg[1]) > eps]


def _clip_arc_outside_rect(arc, rect, eps=1e-7):
    """Split a DXF arc at rectangle intersections and keep outside portions."""
    cx, cy, radius, start_deg, end_deg = arc
    xmin, ymin, xmax, ymax = rect
    start = math.radians(start_deg)
    end = math.radians(end_deg)
    while end <= start:
        end += 2 * math.pi
    cuts = [start, end]

    # Circle/vertical-edge intersections.
    for x in (xmin, xmax):
        q = (x - cx) / radius
        if -1.0-eps <= q <= 1.0+eps:
            q = max(-1.0, min(1.0, q))
            a = math.acos(q)
            for theta in (a, 2*math.pi-a):
                y = cy + radius * math.sin(theta)
                if ymin-eps <= y <= ymax+eps:
                    for k in range(-2, 3):
                        t = theta + 2*math.pi*k
                        if start+eps < t < end-eps:
                            cuts.append(t)

    # Circle/horizontal-edge intersections.
    for y in (ymin, ymax):
        q = (y - cy) / radius
        if -1.0-eps <= q <= 1.0+eps:
            q = max(-1.0, min(1.0, q))
            a = math.asin(q)
            for theta in (a, math.pi-a):
                x = cx + radius * math.cos(theta)
                if xmin-eps <= x <= xmax+eps:
                    for k in range(-2, 3):
                        t = theta + 2*math.pi*k
                        if start+eps < t < end-eps:
                            cuts.append(t)

    cuts = sorted(set(round(t, 10) for t in cuts))
    kept = []
    for a, b in zip(cuts, cuts[1:]):
        if b - a <= eps:
            continue
        mid = (a + b) / 2
        x, y = cx + radius*math.cos(mid), cy + radius*math.sin(mid)
        inside = xmin-eps <= x <= xmax+eps and ymin-eps <= y <= ymax+eps
        if not inside:
            kept.append((cx, cy, radius, math.degrees(a) % 360,
                         math.degrees(b) % 360))
    return kept


def _frame_geometry(length_mm, trim_start_overlap=False, trim_end_overlap=False):
    """Return frame entities, trimming only bracket geometry in corner clashes.

    Unlike deleting a complete end bracket, this clips only line/arc portions
    in the small central plate-overlap zone. Bolt tabs, bolt holes, outer edges,
    and all rails/fins are retained.
    """
    if length_mm < MIN_FRAME_LENGTH_MM:
        return [(0.0, y, length_mm, y) for y in FIN_LINE_YS], [], []

    right_inner_x = _mirror_x(BRACKET_INNER_X, length_mm)
    bracket_lines = list(LEFT_BRACKET_LINES)
    bracket_arcs = list(LEFT_BRACKET_ARCS)
    circles = list(LEFT_BRACKET_CIRCLES)

    bracket_lines.extend((_mirror_x(x1, length_mm), y1,
                          _mirror_x(x2, length_mm), y2)
                         for x1, y1, x2, y2 in LEFT_BRACKET_LINES)
    bracket_arcs.extend(_mirror_arc(a, length_mm) for a in LEFT_BRACKET_ARCS)
    circles.extend((_mirror_x(x, length_mm), y, r)
                   for x, y, r in LEFT_BRACKET_CIRCLES)

    # Outer side rails belonging to the bracket are included in clipping so
    # they do not draw through the colliding central plate. Their remaining
    # upper/lower portions remain visible.
    bracket_lines.append((BRACKET_OUTER_X, RIGHT_POLYLINE_Y_SPAN[0],
                          BRACKET_OUTER_X, RIGHT_POLYLINE_Y_SPAN[1]))
    right_outer_x = _mirror_x(BRACKET_OUTER_X, length_mm)
    bracket_lines.append((right_outer_x, RIGHT_POLYLINE_Y_SPAN[0],
                          right_outer_x, RIGHT_POLYLINE_Y_SPAN[1]))

    # The bracket body at each end occupies roughly 40 mm along the frame and
    # y=-19..21 mm across it. A small margin removes only the shared plate area.
    overlap_rects = []
    if trim_start_overlap:
        overlap_rects.append((-0.2, -22.0, BRACKET_WIDTH + 0.2, 22.0))
    if trim_end_overlap:
        overlap_rects.append((length_mm - BRACKET_WIDTH - 0.2, -22.0,
                              length_mm + 0.2, 22.0))

    for rect in overlap_rects:
        bracket_lines = [piece for line in bracket_lines
                         for piece in _clip_line_outside_rect(line, rect)]
        bracket_arcs = [piece for arc in bracket_arcs
                        for piece in _clip_arc_outside_rect(arc, rect)]

    # Rails/fins remain continuous; they are not clipped by bracket overlap.
    rail_start_x = 0.0 if trim_start_overlap else BRACKET_INNER_X
    rail_end_x = length_mm if trim_end_overlap else right_inner_x
    rail_lines = [(rail_start_x, y, rail_end_x, y) for y in FIN_LINE_YS]
    return bracket_lines + rail_lines, bracket_arcs, circles

def _corner_bracket_suppression(frames, tolerance=1.0):
    """Find frame ends whose central bracket plates overlap at a corner.

    Only those end zones are trimmed; the full bracket is not removed.
    Straight, collinear frame runs are untouched.
    """
    starts = [f.start for f in frames]
    ends = [f.end for f in frames]
    vectors = []
    for frame in frames:
        dx = frame.end.x - frame.start.x
        dy = frame.end.y - frame.start.y
        length = math.hypot(dx, dy) or 1.0
        vectors.append((dx / length, dy / length))

    trim_start = [False] * len(frames)
    trim_end = [False] * len(frames)
    endpoints = []
    for i, frame in enumerate(frames):
        endpoints.append((i, "start", starts[i]))
        endpoints.append((i, "end", ends[i]))

    for a in range(len(endpoints)):
        i, end_i, p = endpoints[a]
        for b in range(a + 1, len(endpoints)):
            j, end_j, q = endpoints[b]
            if i == j:
                continue
            if math.hypot(p.x - q.x, p.y - q.y) > tolerance:
                continue
            ux, uy = vectors[i]
            vx, vy = vectors[j]
            # Parallel or antiparallel frames do not create the corner clash.
            if abs(ux * vx + uy * vy) >= 0.999:
                continue
            if end_i == "start":
                trim_start[i] = True
            else:
                trim_end[i] = True
            if end_j == "start":
                trim_start[j] = True
            else:
                trim_end[j] = True

    return trim_start, trim_end


def _closest_point_on_frame(point, frame):
    """Closest point to `point` on frame's line, clamped to [0,1] -- same
    formula as connectivity._closest_point_on_segment, applied to the final
    tiled Frame geometry instead of the source Segment."""
    ax, ay = frame.start.x, frame.start.y
    bx, by = frame.end.x, frame.end.y
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return 0.0, math.hypot(point.x - ax, point.y - ay)
    t = ((point.x - ax) * dx + (point.y - ay) * dy) / length_sq
    t_clamped = max(0.0, min(1.0, t))
    cx, cy = ax + t_clamped * dx, ay + t_clamped * dy
    return t_clamped, math.hypot(point.x - cx, point.y - cy)


def _t_junction_bracket_suppression(frames, tolerance=1.0):
    """Find a frame end that butts into the INTERIOR span of a different
    frame (a T-junction, per connectivity.py's t_junction node
    classification -- a real and common connection in the sample data, not
    an edge case) and trim only that end's own overlap zone.

    The continuous frame being butted into is not itself trimmed: it has no
    endpoint at the touch point (a T-junction never splits a segment's own
    geometry -- see connectivity.py), so there is no bracket of its own
    there to clip, only mid-span rails/fins, which the branch frame's own
    end-zone trim (sized to the shared 40x40 profile width on both sides,
    confirmed against the reference drawing's "Aluminium Profile
    specification: 40x40x2.0") is already sized to clear.
    """
    vectors = []
    for frame in frames:
        dx = frame.end.x - frame.start.x
        dy = frame.end.y - frame.start.y
        length = math.hypot(dx, dy) or 1.0
        vectors.append((dx / length, dy / length))

    trim_start = [False] * len(frames)
    trim_end = [False] * len(frames)

    for i, frame in enumerate(frames):
        for which_end, p in (("start", frame.start), ("end", frame.end)):
            best = None  # (distance, j, t)
            for j, target in enumerate(frames):
                if j == i:
                    continue
                t, dist = _closest_point_on_frame(p, target)
                if 0.0 + 1e-6 < t < 1.0 - 1e-6 and (best is None or dist < best[0]):
                    best = (dist, j, t)
            if best is None or best[0] > tolerance:
                continue
            _, j, _ = best
            ux, uy = vectors[i]
            vx, vy = vectors[j]
            if abs(ux * vx + uy * vy) >= 0.999:
                continue  # collinear with the frame it touches -- not a real clash
            if which_end == "start":
                trim_start[i] = True
            else:
                trim_end[i] = True

    return trim_start, trim_end


def add_mounted_frame_geometry(msp, frames, layer="MOUNTED_FRAME_GEOMETRY"):
    """Draw every standard/custom frame as detailed hardware aligned to its segment."""
    count = 0
    trim_start, trim_end = _corner_bracket_suppression(frames)
    t_trim_start, t_trim_end = _t_junction_bracket_suppression(frames)
    trim_start = [a or b for a, b in zip(trim_start, t_trim_start)]
    trim_end = [a or b for a, b in zip(trim_end, t_trim_end)]
    for frame_index, frame in enumerate(frames):
        dx = frame.end.x - frame.start.x
        dy = frame.end.y - frame.start.y
        length = math.hypot(dx, dy)
        if length <= 1e-9:
            continue
        angle = math.atan2(dy, dx)
        ca, sa = math.cos(angle), math.sin(angle)
        ox, oy, oz = frame.start.x, frame.start.y, frame.start.z

        def world(x, y):
            return (ox + x * ca - y * sa, oy + x * sa + y * ca, oz)

        lines, arcs, circles = _frame_geometry(
            length,
            trim_start_overlap=trim_start[frame_index],
            trim_end_overlap=trim_end[frame_index],
        )
        for x1, y1, x2, y2 in lines:
            if math.hypot(x2-x1, y2-y1) <= 1e-8:
                continue
            msp.add_line(world(x1, y1), world(x2, y2), dxfattribs={"layer": layer})
            count += 1
        for cx, cy, radius, start, end in arcs:
            start_world = (start + math.degrees(angle)) % 360
            end_world = (end + math.degrees(angle)) % 360
            # Keep a positive CCW sweep for DXF ARC entities.
            if end_world <= start_world:
                end_world += 360
            msp.add_arc(world(cx, cy)[:2], radius, start_world, end_world,
                        dxfattribs={"layer": layer})
            count += 1
        for cx, cy, radius in circles:
            msp.add_circle(world(cx, cy), radius, dxfattribs={"layer": layer})
            count += 1
    return count
