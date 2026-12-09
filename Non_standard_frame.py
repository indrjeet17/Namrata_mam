"""
AutoCAD COM Automation - Variable-Length EC Fence Frame
Converted from the supplied SolidWorks COM sketch generator.

Usage:
    python autocad_automation.py 550
    python autocad_automation.py

Requires Windows, AutoCAD, and pywin32:
    python -m pip install pywin32

Coordinates are in millimeters. End brackets and bolt holes remain fixed;
the rails/fins and overall dimension adjust to the requested frame length.
"""

import math
import os
import sys
import time
import traceback

import pythoncom
import win32com.client


# ============================================================
# CONFIGURATION
# ============================================================

REMOVE_DUPLICATE_LINES = True
DRAW_DIMENSION_LINES_IF_NATIVE_FAILS = True
OUTPUT_FILENAME = "NonStandardFenceFrame_{length:g}mm.dwg"


# ============================================================
# ORIGINAL GEOMETRY DEFINITIONS FROM THE SOURCE FILE
# ============================================================

OFFSET = 0.0714

BRACKET_WIDTH = 40.0

STANDARD_LENGTH_MM = 1200.0

MIN_LENGTH_MM = 2 * BRACKET_WIDTH + 1.0

LEFT_BRACKET_LINES = [(35.0714, 86.2142, 5.0714, 86.2142), (5.0714, -83.7858, 35.0714, -83.7858), (40.0714, 41.2142, 0.0714, 41.2142), (40.0714, 31.2142, 0.0714, 31.2142), (0.0714, -28.7858, 40.0714, -28.7858), (0.0714, -38.7858, 40.0714, -38.7858), (3.0514, 21.2142, 37.0914, 21.2142), (37.0914, -18.7858, 3.0514, -18.7858), (40.0714, 18.2342, 40.0714, -15.8058), (40.0714, 21.2142, 37.0914, 21.2142), (40.0714, 18.2142, 40.0714, 21.2142), (40.0714, -18.7858, 40.0714, -15.7858), (37.0914, -18.7858, 40.0714, -18.7858), (0.0714, -18.7858, 3.0514, -18.7858), (3.0514, 21.2142, 0.0714, 21.2142), (0.0714, 41.2142, 0.0714, 81.2142), (0.0714, 31.2142, 0.0714, 41.2142), (0.0714, 21.2142, 0.0714, 31.2142), (40.0714, 41.2142, 40.0714, 81.2142), (40.0714, 31.2142, 40.0714, 41.2142), (40.0714, 21.2142, 40.0714, 31.2142), (0.0714, -18.7858, 0.0714, -28.7858), (0.0714, -28.7858, 0.0714, -38.7858), (0.0714, -38.7858, 0.0714, -78.7858), (40.0714, -18.7858, 40.0714, -28.7858), (40.0714, -28.7858, 40.0714, -38.7858), (40.0714, -38.7858, 40.0714, -78.7858)]

LEFT_BRACKET_ARCS = [(3.0514, 18.2342, 2.98, 90, 180), (37.0914, 18.2342, 2.98, 0, 90), (37.0914, -15.8058, 2.98, 270, 360), (3.0514, -15.8058, 2.98, 180, 270), (5.0714, 81.2142, 5.0, 90, 180), (35.0714, 81.2142, 5.0, 0, 90), (35.0714, -78.7858, 5.0, 270, 360), (5.0714, -78.7858, 5.0, 180, 270)]

LEFT_BRACKET_CIRCLES = [(20.0714, 66.2142, 7.0), (20.0714, -63.7858, 7.0)]

FIN_LINE_YS = [21.2142, 18.2142, 7.3642, 6.9142, 6.3142, 5.642, 2.422, 2.0008, 1.594, 0.8344, 0.4276, 0.0064, -3.2136, -3.8858, -4.4858, -4.9358, -15.7858, -18.7858]

BRACKET_INNER_X = BRACKET_WIDTH + OFFSET

BRACKET_OUTER_X = OFFSET

LEFT_POLYLINE = [(BRACKET_OUTER_X, 21.2142), (BRACKET_OUTER_X, -18.7858)]

RIGHT_POLYLINE_Y_SPAN = (21.2142, -78.7858)

DIMENSION_Y = -58.7858

DIMENSION_LINE_Y = -108.1387


# ============================================================
# FRAME GEOMETRY GENERATION
# ============================================================

def mirror_x(x, length_mm):
    """Reflect a left-bracket X coordinate to the right bracket."""
    return (length_mm + 2 * OFFSET) - x


def mirror_arc(arc, length_mm):
    """Mirror an arc about the frame's vertical centerline."""
    cx, cy, radius, start, end = arc
    new_start = (180 - end) % 360
    new_end = (180 - start) % 360
    if new_end < new_start:
        new_end += 360
    return mirror_x(cx, length_mm), cy, radius, new_start, new_end


def generate_frame(length_mm):
    """Build all frame geometry for the requested overall length."""
    length_mm = float(length_mm)
    if length_mm < MIN_LENGTH_MM:
        raise ValueError(
            f"Frame length {length_mm:g} mm is too short. "
            f"Minimum allowed length is {MIN_LENGTH_MM:g} mm."
        )

    right_inner_x = mirror_x(BRACKET_INNER_X, length_mm)
    right_outer_x = mirror_x(BRACKET_OUTER_X, length_mm)

    lines = list(LEFT_BRACKET_LINES)
    lines.extend(
        (mirror_x(x1, length_mm), y1, mirror_x(x2, length_mm), y2)
        for x1, y1, x2, y2 in LEFT_BRACKET_LINES
    )
    lines.extend(
        (BRACKET_INNER_X, y, right_inner_x, y)
        for y in FIN_LINE_YS
    )

    polylines = [
        list(LEFT_POLYLINE),
        [
            (right_outer_x, RIGHT_POLYLINE_Y_SPAN[0]),
            (right_outer_x, RIGHT_POLYLINE_Y_SPAN[1]),
        ],
    ]

    arcs = list(LEFT_BRACKET_ARCS)
    arcs.extend(mirror_arc(a, length_mm) for a in LEFT_BRACKET_ARCS)

    circles = list(LEFT_BRACKET_CIRCLES)
    circles.extend(
        (mirror_x(cx, length_mm), cy, radius)
        for cx, cy, radius in LEFT_BRACKET_CIRCLES
    )

    p1 = (BRACKET_OUTER_X, DIMENSION_Y)
    p2 = (right_outer_x, DIMENSION_Y)
    dimension_position = (
        (p1[0] + p2[0]) / 2.0,
        DIMENSION_LINE_Y,
        0.0,
    )

    return {
        "length_mm": length_mm,
        "lines": lines,
        "polylines": polylines,
        "arcs": arcs,
        "circles": circles,
        "dimension_points": (p1, p2),
        "dimension_position": dimension_position,
        "right_outer_x": right_outer_x,
    }


# ============================================================
# LINE CLEANUP
# ============================================================

def point_key(x, y, precision=6):
    return round(float(x), precision), round(float(y), precision)


def line_key(line):
    x1, y1, x2, y2 = line
    return tuple(sorted((point_key(x1, y1), point_key(x2, y2))))


def remove_duplicate_lines(lines):
    unique = []
    seen = set()
    for line in lines:
        x1, y1, x2, y2 = line
        if point_key(x1, y1) == point_key(x2, y2):
            continue
        key = line_key(line)
        if key not in seen:
            seen.add(key)
            unique.append(line)
    return unique


def merge_overlapping_lines(lines, tol=1e-6):
    """Merge genuinely overlapping horizontal/vertical segments."""
    groups = {}
    other = []

    for x1, y1, x2, y2 in lines:
        if abs(y1 - y2) < tol:
            key = ("H", round(y1, 6))
            lo, hi = sorted((x1, x2))
        elif abs(x1 - x2) < tol:
            key = ("V", round(x1, 6))
            lo, hi = sorted((y1, y2))
        else:
            other.append((x1, y1, x2, y2))
            continue
        groups.setdefault(key, []).append((lo, hi))

    merged = []
    for (kind, fixed), spans in groups.items():
        spans.sort()
        cur_lo, cur_hi = spans[0]
        for lo, hi in spans[1:]:
            if lo < cur_hi - tol:
                cur_hi = max(cur_hi, hi)
            else:
                merged.append((kind, fixed, cur_lo, cur_hi))
                cur_lo, cur_hi = lo, hi
        merged.append((kind, fixed, cur_lo, cur_hi))

    result = []
    for kind, fixed, lo, hi in merged:
        if kind == "H":
            result.append((lo, fixed, hi, fixed))
        else:
            result.append((fixed, lo, fixed, hi))
    result.extend(other)
    return result


def get_all_line_segments(frame):
    segments = list(frame["lines"])
    for vertices in frame["polylines"]:
        for i in range(len(vertices) - 1):
            x1, y1 = vertices[i]
            x2, y2 = vertices[i + 1]
            segments.append((x1, y1, x2, y2))

    if REMOVE_DUPLICATE_LINES:
        segments = remove_duplicate_lines(segments)
        segments = merge_overlapping_lines(segments)
    return segments


# ============================================================
# AUTOCAD COM HELPERS
# ============================================================

def acad_point(x, y, z=0.0):
    """Return a 3D point in the array format expected by AutoCAD COM."""
    return win32com.client.VARIANT(
        pythoncom.VT_ARRAY | pythoncom.VT_R8,
        (float(x), float(y), float(z)),
    )


def com_retry(operation, description, attempts=30, delay=1.0):
    """Retry AutoCAD COM calls while AutoCAD is busy or starting up."""
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            pythoncom.PumpWaitingMessages()
            return operation()
        except pythoncom.com_error as exc:
            last_error = exc
            # RPC_E_CALL_REJECTED / RPC_E_SERVERCALL_RETRYLATER
            hresult = getattr(exc, "hresult", None)
            if hresult not in (-2147418111, -2147417846):
                raise
            print(
                f"AutoCAD is busy; retrying {description} "
                f"({attempt}/{attempts})..."
            )
            time.sleep(delay)
    raise RuntimeError(
        f"AutoCAD remained busy; could not complete {description}. "
        f"Last COM error: {last_error}. "
        "Close any AutoCAD pop-up dialogs and try again."
    )


def connect_to_autocad():
    try:
        acad = win32com.client.GetActiveObject("AutoCAD.Application")
        print("Connected to an existing AutoCAD instance.")
    except Exception:
        acad = win32com.client.Dispatch("AutoCAD.Application")
        print("Started a new AutoCAD instance.")

    com_retry(lambda: setattr(acad, "Visible", True), "showing AutoCAD")

    # Do not call GetVariable on the Application object: AutoCAD exposes it
    # on a Document, not on AutoCAD.Application. The actual Documents.Add call
    # in main() is wrapped in com_retry, which handles startup/busy rejections.
    return acad


def add_dimension(modelspace, frame):
    """Try a native, editable horizontal AutoCAD dimension."""
    p1, p2 = frame["dimension_points"]
    xdim, ydim, zdim = frame["dimension_position"]

    try:
        dimension = modelspace.AddDimRotated(
            acad_point(p1[0], p1[1]),
            acad_point(p2[0], p2[1]),
            acad_point(xdim, ydim, zdim),
            0.0,
        )
        return 1, 0
    except Exception as exc:
        print(f"Native dimension creation failed: {exc}")
        if not DRAW_DIMENSION_LINES_IF_NATIVE_FAILS:
            return 0, 0

    # Fallback dimension as plain linework.
    x1, x2 = sorted((p1[0], p2[0]))
    y = ydim
    a = 2.5
    w = 0.5
    segments = [
        (x1, -78.7858, x1, y),
        (x2, -78.7858, x2, y),
        (x1, y, x2, y),
        (x1, y, x1 + a, y + w),
        (x1, y, x1 + a, y - w),
        (x1 + a, y + w, x1 + a, y - w),
        (x2, y, x2 - a, y + w),
        (x2, y, x2 - a, y - w),
        (x2 - a, y + w, x2 - a, y - w),
    ]
    for ax, ay, bx, by in segments:
        modelspace.AddLine(acad_point(ax, ay), acad_point(bx, by))
    return 0, len(segments)


def main():
    pythoncom.CoInitialize()
    doc = None

    try:
        if len(sys.argv) > 1:
            length_mm = float(sys.argv[1])
        else:
            raw = input(
                f"Enter overall frame length in mm [{STANDARD_LENGTH_MM:g}]: "
            ).strip()
            length_mm = float(raw) if raw else STANDARD_LENGTH_MM

        frame = generate_frame(length_mm)
        acad = connect_to_autocad()

        # Create a fresh drawing and set insertion units to millimeters.
        doc = com_retry(
            lambda: acad.Documents.Add(),
            "creating a new drawing",
            attempts=60,
            delay=1.0,
        )
        com_retry(lambda: doc.SetVariable("INSUNITS", 4), "setting millimetre units")
        com_retry(lambda: doc.SetVariable("MEASUREMENT", 1), "setting measurement units")
        modelspace = com_retry(lambda: doc.ModelSpace, "accessing ModelSpace")

        lines = get_all_line_segments(frame)
        line_count = arc_count = circle_count = 0
        errors = []

        print(f"\nCreating AutoCAD drawing for {length_mm:g} mm frame...")
        print(f"Line segments to create: {len(lines)}")

        for index, (x1, y1, x2, y2) in enumerate(lines, start=1):
            try:
                modelspace.AddLine(
                    acad_point(x1, y1),
                    acad_point(x2, y2),
                )
                line_count += 1
            except Exception as exc:
                errors.append(f"Line {index}: {exc}")
                print(f"ERROR line {index}: {exc}")

        for index, (cx, cy, radius, start, end) in enumerate(
            frame["arcs"], start=1
        ):
            try:
                # AutoCAD AddArc expects start/end angles in radians.
                modelspace.AddArc(
                    acad_point(cx, cy),
                    float(radius),
                    math.radians(start),
                    math.radians(end),
                )
                arc_count += 1
            except Exception as exc:
                errors.append(f"Arc {index}: {exc}")
                print(f"ERROR arc {index}: {exc}")

        for index, (cx, cy, radius) in enumerate(frame["circles"], start=1):
            try:
                modelspace.AddCircle(
                    acad_point(cx, cy),
                    float(radius),
                )
                circle_count += 1
            except Exception as exc:
                errors.append(f"Circle {index}: {exc}")
                print(f"ERROR circle {index}: {exc}")

        native_dim_count, fallback_line_count = add_dimension(
            modelspace, frame
        )

        doc.Regen(1)
        try:
            acad.ZoomExtents()
        except Exception:
            pass

        output_name = OUTPUT_FILENAME.format(length=length_mm)
        output_path = os.path.join(os.path.expanduser("~"), "Desktop", output_name)
        if not os.path.isdir(os.path.dirname(output_path)):
            output_path = os.path.join(os.path.expanduser("~"), output_name)

        doc.SaveAs(output_path)

        print("\n" + "=" * 56)
        print("AUTOCAD FRAME CREATION SUMMARY")
        print("=" * 56)
        print(f"Frame length:             {length_mm:g} mm")
        print(f"Lines created:            {line_count}")
        print(f"Arcs created:             {arc_count}")
        print(f"Circles created:          {circle_count}")
        print(f"Native dimensions:         {native_dim_count}")
        print(f"Dimension fallback lines:  {fallback_line_count}")
        print(f"Errors:                   {len(errors)}")
        print(f"Saved drawing:             {output_path}")
        print("=" * 56)

        if errors:
            print("\nSome entities could not be created:")
            for error in errors:
                print("-", error)

    except Exception as exc:
        print(f"\nFATAL ERROR: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        print(
            "\nCheck that AutoCAD is installed and registered for COM, "
            "and that pywin32 is installed in the Python environment."
        )
    finally:
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    main()
