"""AutoCAD native drawing automation converted from the supplied SolidWorks script.

Requirements (Windows): AutoCAD installed, Python, pywin32.
Install: py -m pip install pywin32
Run:     py autocad_automation.py

Creates native AutoCAD LINE, ARC, CIRCLE and DIMENSION entities in millimeters.
"""
import math
import os
import traceback
import pythoncom
import win32com.client

# AutoCAD drawing units: millimeters (INSUNITS=4)
REMOVE_DUPLICATE_LINES = True

LINES = [(40.0714, 21.2142, 1160.0714, 21.2142),
 (40.0714, 18.2142, 1160.0714, 18.2142),
 (40.0714, 7.3642, 1160.0714, 7.3642),
 (40.0714, 6.9142, 1160.0714, 6.9142),
 (40.0714, 6.3142, 1160.0714, 6.3142),
 (40.0714, 5.642, 1160.0714, 5.642),
 (40.0714, 2.422, 1160.0714, 2.422),
 (40.0714, 2.0008, 1160.0714, 2.0008),
 (40.0714, 1.594, 1160.0714, 1.594),
 (40.0714, 0.8344, 1160.0714, 0.8344),
 (40.0714, 0.4276, 1160.0714, 0.4276),
 (40.0714, 0.0064, 1160.0714, 0.0064),
 (40.0714, -3.2136, 1160.0714, -3.2136),
 (40.0714, -3.8858, 1160.0714, -3.8858),
 (40.0714, -4.4858, 1160.0714, -4.4858),
 (40.0714, -4.9358, 1160.0714, -4.9358),
 (40.0714, -15.7858, 1160.0714, -15.7858),
 (40.0714, -18.7858, 1160.0714, -18.7858),
 (35.0714, 86.2142, 5.0714, 86.2142),
 (5.0714, -83.7858, 35.0714, -83.7858),
 (40.0714, 41.2142, 0.0714, 41.2142),
 (40.0714, 31.2142, 0.0714, 31.2142),
 (0.0714, -28.7858, 40.0714, -28.7858),
 (0.0714, -38.7858, 40.0714, -38.7858),
 (3.0514, 21.2142, 37.0914, 21.2142),
 (37.0914, -18.7858, 3.0514, -18.7858),
 (40.0714, 18.2342, 40.0714, -15.8058),
 (40.0714, 21.2142, 37.0914, 21.2142),
 (40.0714, 18.2142, 40.0714, 21.2142),
 (40.0714, -18.7858, 40.0714, -15.7858),
 (37.0914, -18.7858, 40.0714, -18.7858),
 (0.0714, -18.7858, 3.0514, -18.7858),
 (3.0514, 21.2142, 0.0714, 21.2142),
 (0.0714, 41.2142, 0.0714, 81.2142),
 (0.0714, 31.2142, 0.0714, 41.2142),
 (0.0714, 21.2142, 0.0714, 31.2142),
 (40.0714, 41.2142, 40.0714, 81.2142),
 (40.0714, 31.2142, 40.0714, 41.2142),
 (40.0714, 21.2142, 40.0714, 31.2142),
 (0.0714, -18.7858, 0.0714, -28.7858),
 (0.0714, -28.7858, 0.0714, -38.7858),
 (0.0714, -38.7858, 0.0714, -78.7858),
 (40.0714, -18.7858, 40.0714, -28.7858),
 (40.0714, -28.7858, 40.0714, -38.7858),
 (40.0714, -38.7858, 40.0714, -78.7858),
 (1195.0714, 86.2142, 1165.0714, 86.2142),
 (1200.0714, 41.2142, 1160.0714, 41.2142),
 (1200.0714, 31.2142, 1160.0714, 31.2142),
 (1160.0714, -28.7858, 1200.0714, -28.7858),
 (1160.0714, -38.7858, 1200.0714, -38.7858),
 (1165.0714, -83.7858, 1195.0714, -83.7858),
 (1160.0714, -38.7858, 1160.0714, -78.7858),
 (1160.0714, -28.7858, 1160.0714, -38.7858),
 (1160.0714, -18.7858, 1160.0714, -28.7858),
 (1160.0714, 21.2142, 1160.0714, 31.2142),
 (1160.0714, 31.2142, 1160.0714, 41.2142),
 (1160.0714, 41.2142, 1160.0714, 81.2142),
 (1200.0714, 41.2142, 1200.0714, 81.2142),
 (1200.0714, 31.2142, 1200.0714, 41.2142),
 (1200.0714, 21.2142, 1200.0714, 31.2142),
 (1163.0514, 21.2142, 1197.0914, 21.2142),
 (1160.0714, 18.2142, 1160.0714, 21.2142),
 (1163.0514, 21.2142, 1160.0714, 21.2142),
 (1200.0714, 21.2142, 1197.0914, 21.2142),
 (1197.0914, -18.7858, 1163.0514, -18.7858),
 (1160.0714, -18.7858, 1163.0514, -18.7858),
 (1197.0914, -18.7858, 1200.0714, -18.7858),
 (1160.0714, -18.7858, 1160.0714, -15.7858),
 (1160.0714, -15.8058, 1160.0714, 18.2342)]

POLYLINES = [[(0.0714, 21.2142), (0.0714, -18.7858)], [(1200.0714, 21.2142), (1200.0714, -78.7858)]]

ARCS = [(3.0514, 18.2342, 2.98, 90, 180),
 (37.0914, 18.2342, 2.98, 0, 90),
 (37.0914, -15.8058, 2.98, 270, 360),
 (3.0514, -15.8058, 2.98, 180, 270),
 (5.0714, 81.2142, 5.0, 90, 180),
 (35.0714, 81.2142, 5.0, 0, 90),
 (35.0714, -78.7858, 5.0, 270, 360),
 (5.0714, -78.7858, 5.0, 180, 270),
 (1163.0514, -15.8058, 2.98, 180, 270),
 (1197.0914, -15.8058, 2.98, 270, 360),
 (1197.0914, 18.2342, 2.98, 0, 90),
 (1163.0514, 18.2342, 2.98, 90, 180),
 (1165.0714, -78.7858, 5.0, 180, 270),
 (1195.0714, -78.7858, 5.0, 270, 360),
 (1165.0714, 81.2142, 5.0, 90, 180),
 (1195.0714, 81.2142, 5.0, 0, 90)]

CIRCLES = [(20.0714, 66.2142, 7.0),
 (20.0714, -63.7858, 7.0),
 (1180.0714, 66.2142, 7.0),
 (1180.0714, -63.7858, 7.0)]

DIMENSIONS = [((0.0714, -58.7858), (1200.0714, -58.7858), (600.0714, -108.1387))]

REMOVE_DUPLICATE_LINES = True

DIMENSION_EXTENSION_START_Y = -78.7858

DIMENSION_ARROW_LENGTH = 2.5

DIMENSION_ARROW_HALF_WIDTH = 0.5

def point_key(x, y, precision=6):
    return round(float(x), precision), round(float(y), precision)


def line_key(line):
    x1, y1, x2, y2 = line
    return tuple(sorted((point_key(x1, y1), point_key(x2, y2))))


def remove_duplicate_lines(lines):
    unique, seen = [], set()
    for line in lines:
        if len(line) != 4:
            raise ValueError(f"Invalid line definition: {line}")
        x1, y1, x2, y2 = line
        if point_key(x1, y1) == point_key(x2, y2):
            print(f"Skipping zero-length line: {line}")
            continue
        key = line_key(line)
        if key not in seen:
            seen.add(key)
            unique.append(line)
        else:
            print(f"Skipping duplicate line: {line}")
    return unique


def merge_overlapping_lines(lines, tol=1e-6):
    """Merge genuinely overlapping horizontal/vertical line segments."""
    groups, other = {}, []
    for x1, y1, x2, y2 in lines:
        if abs(y1-y2) < tol:
            key, lo, hi = ("H", round(y1, 6)), *sorted((x1, x2))
        elif abs(x1-x2) < tol:
            key, lo, hi = ("V", round(x1, 6)), *sorted((y1, y2))
        else:
            other.append((x1, y1, x2, y2))
            continue
        groups.setdefault(key, []).append((lo, hi))

    result = []
    for (kind, fixed), spans in groups.items():
        spans.sort()
        cur_lo, cur_hi = spans[0]
        for lo, hi in spans[1:]:
            if lo < cur_hi - tol:
                cur_hi = max(cur_hi, hi)
            else:
                result.append((cur_lo, fixed, cur_hi, fixed) if kind == "H"
                              else (fixed, cur_lo, fixed, cur_hi))
                cur_lo, cur_hi = lo, hi
        result.append((cur_lo, fixed, cur_hi, fixed) if kind == "H"
                      else (fixed, cur_lo, fixed, cur_hi))
    result.extend(other)
    return result


def all_line_segments():
    segments = list(LINES)
    for vertices in POLYLINES:
        for i in range(len(vertices)-1):
            x1, y1 = vertices[i]
            x2, y2 = vertices[i+1]
            segments.append((x1, y1, x2, y2))
    if REMOVE_DUPLICATE_LINES:
        segments = merge_overlapping_lines(remove_duplicate_lines(segments))
    return segments


def variant_point(x, y, z=0.0):
    """Create a 3D point array accepted by AutoCAD's COM API."""
    return win32com.client.VARIANT(
        pythoncom.VT_ARRAY | pythoncom.VT_R8,
        (float(x), float(y), float(z))
    )


def get_autocad():
    try:
        acad = win32com.client.GetActiveObject("AutoCAD.Application")
        print("Connected to the running AutoCAD instance.")
    except Exception:
        acad = win32com.client.Dispatch("AutoCAD.Application")
        print("Started AutoCAD.")
    acad.Visible = True
    return acad


def add_dimension_or_fallback(modelspace):
    """Prefer a real editable AutoCAD dimension; use linework if COM fails."""
    for p1, p2, pos in DIMENSIONS:
        try:
            dim = modelspace.AddDimAligned(
                variant_point(p1[0], p1[1]),
                variant_point(p2[0], p2[1]),
                variant_point(pos[0], pos[1])
            )
            try:
                dim.TextOverride = "1200"
                dim.Update()
            except Exception:
                pass
            return 1, 0
        except Exception as exc:
            print(f"Native dimension failed; drawing dimension as linework: {exc}")
            y = pos[1]
            xl, xr = sorted((p1[0], p2[0]))
            a, w = DIMENSION_ARROW_LENGTH, DIMENSION_ARROW_HALF_WIDTH
            segs = [
                (xl, DIMENSION_EXTENSION_START_Y, xl, y),
                (xr, DIMENSION_EXTENSION_START_Y, xr, y),
                (xl, y, xr, y),
                (xl, y, xl+a, y+w), (xl, y, xl+a, y-w),
                (xr, y, xr-a, y+w), (xr, y, xr-a, y-w),
            ]
            for x1, y1, x2, y2 in segs:
                modelspace.AddLine(variant_point(x1, y1), variant_point(x2, y2))
            return 0, len(segs)
    return 0, 0


def main():
    created = {"LINE": 0, "ARC": 0, "CIRCLE": 0, "DIMENSION": 0, "DIMENSION_LINE": 0}
    errors = []
    try:
        acad = get_autocad()
        doc = acad.Documents.Add()
        try:
            doc.SetVariable("INSUNITS", 4)  # millimeters
            doc.SetVariable("MEASUREMENT", 1)  # metric
        except Exception:
            pass
        ms = doc.ModelSpace

        lines = all_line_segments()
        print(f"Creating {len(lines)} line segments...")
        for i, (x1, y1, x2, y2) in enumerate(lines, 1):
            try:
                ms.AddLine(variant_point(x1, y1), variant_point(x2, y2))
                created["LINE"] += 1
            except Exception as exc:
                errors.append(f"Line {i} {(x1,y1,x2,y2)}: {exc}")

        print(f"Creating {len(ARCS)} arcs...")
        for i, (cx, cy, radius, start_deg, end_deg) in enumerate(ARCS, 1):
            try:
                ms.AddArc(variant_point(cx, cy), float(radius),
                          math.radians(start_deg), math.radians(end_deg))
                created["ARC"] += 1
            except Exception as exc:
                errors.append(f"Arc {i}: {exc}")

        print(f"Creating {len(CIRCLES)} circles...")
        for i, (cx, cy, radius) in enumerate(CIRCLES, 1):
            try:
                ms.AddCircle(variant_point(cx, cy), float(radius))
                created["CIRCLE"] += 1
            except Exception as exc:
                errors.append(f"Circle {i}: {exc}")

        dim_count, dim_line_count = add_dimension_or_fallback(ms)
        created["DIMENSION"] += dim_count
        created["DIMENSION_LINE"] += dim_line_count

        doc.Regen(1)
        try:
            acad.ZoomExtents()
        except Exception:
            pass

        # Save the generated drawing to the Desktop (or Documents if needed).
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        if not os.path.isdir(desktop):
            desktop = os.path.join(os.path.expanduser("~"), "Documents")
        save_path = os.path.join(desktop, "ReconstructedSketch_AutoCAD.dwg")
        try:
            doc.SaveAs(save_path)
            print(f"Saved drawing: {save_path}")
        except Exception as exc:
            print(f"Automatic save failed: {exc}")
            print("Use AutoCAD > Save As to save the new drawing manually.")

        print("\n========== AUTOCAD AUTOMATION SUMMARY ==========")
        for name, count in created.items():
            print(f"{name}: {count}")
        print(f"Errors: {len(errors)}")
        for error in errors:
            print("-", error)
        print("================================================")
    except Exception as exc:
        print(f"FATAL ERROR: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        print("Check that AutoCAD is installed and pywin32 is available.")


if __name__ == "__main__":
    main()
