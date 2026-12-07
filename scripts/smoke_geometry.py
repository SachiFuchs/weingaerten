"""Focused geometry regression suite for weingaerten_core.geometry primitives and building-level cases.

Covers Vector2D, Polygon, OrthoPolygon, Polyline, and SegmentPrism with independently calculated
expectations: orientation, clipping, containment, degenerate/parallel cases, crossing and boundary
behavior, tolerance thresholds (both sides), and building-level wall-junction, opening, overlap,
and roof-intersection cases.

Usage:
    python scripts/smoke_geometry.py
"""
import math
import os
import sys
from typing import Callable, List, Sequence, Tuple

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPTS_DIR)
CODE_DIR = os.path.join(PROJECT_DIR, "code")
if CODE_DIR not in sys.path:
    sys.path.insert(0, CODE_DIR)

from weingaerten_core.constants import TOLERANCE  # noqa: E402
from weingaerten_core.geometry.ortho_polygon import AXIS_LIMIT, OrthoPolygon  # noqa: E402
from weingaerten_core.geometry.polygon import Polygon  # noqa: E402
from weingaerten_core.geometry.polyline import MIN_SEGMENT, Polyline  # noqa: E402
from weingaerten_core.geometry.segment_prism import EPS, SegmentPrism  # noqa: E402
from weingaerten_core.geometry.vector2d import Vector2D  # noqa: E402


def _close(a: float, b: float, eps: float = 1e-9) -> bool:
    return math.isclose(a, b, rel_tol=0.0, abs_tol=eps)


def _pt_close(a: Sequence[float], b: Sequence[float], eps: float = 1e-9) -> bool:
    return len(a) == len(b) and all(_close(x, y, eps) for x, y in zip(a, b))


def _check(cond: bool, msg: str, failures: List[str]) -> None:
    if not cond:
        failures.append(msg)


def test_vector2d(failures: List[str]) -> None:
    """Test Vector2D arithmetic, length, cross/dot, tolerance equality, and line intersection."""
    _check(Vector2D.add((1.5, -2.0), (2.5, 5.0)) == (4.0, 3.0), "Vector2D.add", failures)
    _check(Vector2D.sub((4.0, 3.0), (1.0, -1.0)) == (3.0, 4.0), "Vector2D.sub", failures)
    _check(Vector2D.scale((3.0, -4.0), 0.5) == (1.5, -2.0), "Vector2D.scale", failures)
    _check(_close(Vector2D.length((3.0, 4.0)), 5.0), "Vector2D.length 3-4-5", failures)
    _check(_close(Vector2D.length((0.0, 0.0)), 0.0), "Vector2D.length zero", failures)
    _check(_close(Vector2D.dot((2.0, 3.0), (4.0, -1.0)), 5.0), "Vector2D.dot", failures)
    # Cross product sign: (1,0) x (0,1) = +1 (CCW), reversed = -1 (CW), parallel = 0
    _check(_close(Vector2D.cross((1.0, 0.0), (0.0, 1.0)), 1.0), "Vector2D.cross CCW", failures)
    _check(_close(Vector2D.cross((0.0, 1.0), (1.0, 0.0)), -1.0), "Vector2D.cross CW", failures)
    _check(_close(Vector2D.cross((2.0, 4.0), (1.0, 2.0)), 0.0), "Vector2D.cross parallel", failures)

    # Tolerance boundaries (both sides of TOLERANCE)
    _check(Vector2D.equal((1.0, 2.0), (1.0 + TOLERANCE * 0.5, 2.0 - TOLERANCE * 0.5)), "Vector2D.equal inside tol", failures)
    _check(Vector2D.equal((1.0, 2.0), (1.0 + TOLERANCE, 2.0)), "Vector2D.equal exact tol", failures)
    _check(not Vector2D.equal((1.0, 2.0), (1.0 + TOLERANCE * 1.1, 2.0)), "Vector2D.equal outside x tol", failures)
    _check(not Vector2D.equal((1.0, 2.0), (1.0, 2.0 + TOLERANCE * 1.1)), "Vector2D.equal outside y tol", failures)

    # Line intersections: perpendicular, oblique, parallel, nearly parallel
    hit = Vector2D.intersect((0.0, 0.0), (1.0, 1.0), (0.0, 2.0), (1.0, -1.0))
    _check(hit is not None and _pt_close(hit, (1.0, 1.0)), f"Vector2D.intersect oblique got {hit}", failures)
    _check(Vector2D.intersect((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (2.0, 0.0)) is None, "Vector2D.intersect parallel", failures)
    _check(Vector2D.intersect((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1e-13)) is None, "Vector2D.intersect near-parallel", failures)
    _check(Vector2D.intersect((0.0, 0.0), (0.0, 0.0), (0.0, 1.0), (1.0, 0.0)) is None, "Vector2D.intersect degenerate zero dir", failures)


def test_polygon(failures: List[str]) -> None:
    """Test Polygon area, orientation, clipping, half-plane clipping, containment, and offset."""
    rect_ccw = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
    rect_cw = list(reversed(rect_ccw))
    # 4x3 rectangle -> area 12
    _check(_close(Polygon.signed_area(rect_ccw), 12.0), "Polygon.signed_area 4x3 CCW", failures)
    _check(_close(Polygon.signed_area(rect_cw), -12.0), "Polygon.signed_area 4x3 CW", failures)
    _check(_close(Polygon.signed_area(Polygon.counter_clockwise(rect_cw)), 12.0), "Polygon.counter_clockwise flips CW", failures)
    _check(_close(Polygon.signed_area(Polygon.counter_clockwise(rect_ccw)), 12.0), "Polygon.counter_clockwise keeps CCW", failures)

    # L-shaped polygon: 6x4 minus 3x2 cutout = 24 - 6 = 18
    l_poly = [(0.0, 0.0), (6.0, 0.0), (6.0, 2.0), (3.0, 2.0), (3.0, 4.0), (0.0, 4.0)]
    _check(_close(Polygon.signed_area(l_poly), 18.0), "Polygon.signed_area L-shape = 18", failures)

    # Clipping: overlap of [0..4]x[0..3] with [2..5]x[1..4] -> [2..4]x[1..3] = area 4
    clip_rect = [(2.0, 1.0), (5.0, 1.0), (5.0, 4.0), (2.0, 4.0)]
    clipped = Polygon.clip(rect_ccw, clip_rect)
    _check(_close(abs(Polygon.signed_area(clipped)), 4.0), f"Polygon.clip overlap = 4, got {clipped}", failures)

    # Disjoint clip -> empty
    disjoint = [(10.0, 10.0), (12.0, 10.0), (12.0, 12.0), (10.0, 12.0)]
    _check(Polygon.clip(rect_ccw, disjoint) == [], "Polygon.clip disjoint empty", failures)

    # Clipping L-shape against vertical strip [2..5]x[0..4]:
    # [2..3]x[0..4] = 4, [3..5]x[0..2] = 4 -> total area = 8
    strip = [(2.0, 0.0), (5.0, 0.0), (5.0, 4.0), (2.0, 4.0)]
    clipped_l = Polygon.clip(l_poly, strip)
    _check(_close(abs(Polygon.signed_area(clipped_l)), 8.0), "Polygon.clip L-shape strip = 8", failures)

    # Half-plane clip: keep x >= 1.5 on 4x3 rectangle -> 2.5 x 3 = 7.5
    hp = Polygon.clip_half_plane(rect_ccw, (1.5, 0.0), (1.0, 0.0))
    _check(_close(abs(Polygon.signed_area(hp)), 7.5), "Polygon.clip_half_plane x>=1.5 = 7.5", failures)
    # Half-plane completely outside -> empty
    _check(Polygon.clip_half_plane(rect_ccw, (5.0, 0.0), (1.0, 0.0)) == [], "Polygon.clip_half_plane outside", failures)
    # Diagonal half-plane (roof pitch cut): y <= x on [0..4]x[0..3] -> trapezoid area = (4 + 1) * 3 / 2 = 7.5
    roof_cut = Polygon.clip_half_plane(rect_ccw, (0.0, 0.0), (1.0, -1.0))
    _check(_close(abs(Polygon.signed_area(roof_cut)), 7.5), "Polygon.clip_half_plane diagonal = 7.5", failures)

    # Containment and boundary tolerances (inside, outside, inside corner of L, both sides of TOLERANCE)
    _check(Polygon.contains((2.0, 1.5), rect_ccw), "Polygon.contains interior", failures)
    _check(not Polygon.contains((4.5, 1.5), rect_ccw), "Polygon.contains exterior", failures)
    _check(Polygon.contains((1.0, 3.0), l_poly), "Polygon.contains L-shape upper arm", failures)
    _check(not Polygon.contains((4.0, 3.0), l_poly), "Polygon.contains L-shape concave cutout", failures)

    # contains_or_touches around edge x=4 at y=1.5
    _check(Polygon.contains_or_touches((4.0, 1.5), rect_ccw), "contains_or_touches exact edge", failures)
    _check(Polygon.contains_or_touches((4.0 + TOLERANCE * 0.5, 1.5), rect_ccw), "contains_or_touches within tol", failures)
    _check(not Polygon.contains_or_touches((4.0 + TOLERANCE * 1.5, 1.5), rect_ccw), "contains_or_touches outside tol", failures)
    # Near corner (4, 3): distance sqrt(2) * d
    _check(Polygon.contains_or_touches((4.0 + TOLERANCE * 0.5, 3.0 + TOLERANCE * 0.5), rect_ccw), "contains_or_touches corner within tol", failures)
    _check(not Polygon.contains_or_touches((4.0 + TOLERANCE, 3.0 + TOLERANCE), rect_ccw), "contains_or_touches corner outside tol", failures)

    # Offset outwards & inwards (4x3 offset +0.5 -> 5x4 = 20; offset -0.5 -> 3x2 = 6; offset 0 -> unchanged)
    off_out = Polygon.offset(rect_ccw, 0.5)
    _check(_close(abs(Polygon.signed_area(off_out)), 20.0), "Polygon.offset +0.5 -> 20", failures)
    off_in = Polygon.offset(rect_ccw, -0.5)
    _check(_close(abs(Polygon.signed_area(off_in)), 6.0), "Polygon.offset -0.5 -> 6", failures)
    _check(Polygon.offset(rect_ccw, 0.0) == rect_ccw, "Polygon.offset 0 unchanged", failures)

    # L-shape offset (tests both outside 270° and inside 90° reflex corners):
    # Original L: 6x4 - 3x2 = 18. Offset +0.5 expands every outer edge by 0.5 and shifts reflex corner
    # from (3, 2) to (3.5, 2.5): bounding rect [-0.5..6.5]x[-0.5..4.5] = 7x5 = 35 minus cutout [3.5..6.5]x[2.5..4.5] = 3x2 = 6 -> 29!
    off_l = Polygon.offset(l_poly, 0.5)
    _check(_close(abs(Polygon.signed_area(off_l)), 29.0), f"Polygon.offset L-shape +0.5 -> 29, got {abs(Polygon.signed_area(off_l))}", failures)


def test_ortho_polygon(failures: List[str]) -> None:
    """Test OrthoPolygon parsing, tolerances, area/perimeter, rect decomposition, and overlaps."""
    # Valid rectangle with collinear middle point and CW input -> normalized to 4 CCW vertices
    pts, err = OrthoPolygon.parse([[0, 0], [0, 3], [2, 3], [4, 3], [4, 0]])
    _check(err is None and pts is not None and len(pts) == 4, f"OrthoPolygon.parse removes collinear: {err}", failures)
    if pts:
        _check(_close(OrthoPolygon.area(pts), 12.0), "OrthoPolygon.area 4x3 = 12", failures)
        _check(_close(OrthoPolygon.perimeter(pts), 14.0), "OrthoPolygon.perimeter 4x3 = 14", failures)
        _check(Polygon.signed_area(pts) > 0, "OrthoPolygon.parse returns CCW", failures)

    # Tolerance boundaries for AXIS_LIMIT and TOLERANCE
    near_axis_ok, err_ok = OrthoPolygon.parse([[0, 0], [4, AXIS_LIMIT * 0.5], [4, 3], [0, 3]])
    _check(err_ok is None and near_axis_ok is not None, "OrthoPolygon.parse accepts drift < AXIS_LIMIT", failures)
    _, err_skew = OrthoPolygon.parse([[0, 0], [4, AXIS_LIMIT * 1.5], [4, 3], [0, 3]])
    _check(err_skew is not None and "90°" in err_skew, "OrthoPolygon.parse rejects skew >= AXIS_LIMIT", failures)

    # Duplicate point within TOLERANCE rejected
    _, err_dup = OrthoPolygon.parse([[0, 0], [TOLERANCE * 0.5, 0], [4, 0], [4, 3], [0, 3]])
    _check(err_dup is not None and "doppelte" in err_dup, "OrthoPolygon.parse rejects duplicate point", failures)

    # Too few points / non-list rejected
    _, err_few = OrthoPolygon.parse([[0, 0], [4, 0], [4, 3]])
    _check(err_few is not None, "OrthoPolygon.parse rejects < 4 points", failures)

    # Self-intersecting bowtie / figure-8 rejected
    _, err_self = OrthoPolygon.parse([[0, 0], [4, 0], [4, 4], [2, 4], [2, -1], [0, -1]])
    _check(err_self is not None and "überschneidet" in err_self, "OrthoPolygon.parse rejects self-intersection", failures)

    # L-shape decomposition into non-overlapping rects
    l_pts, err_l = OrthoPolygon.parse([[0, 0], [6, 0], [6, 2], [3, 2], [3, 4], [0, 4]])
    _check(err_l is None and l_pts is not None, "OrthoPolygon.parse L-shape", failures)
    if l_pts:
        rects = OrthoPolygon.rects(l_pts)
        _check(len(rects) == 2, f"OrthoPolygon.rects L-shape -> 2 rects, got {len(rects)}", failures)
        _check(_close(sum(r[2] * r[3] for r in rects), 18.0), "OrthoPolygon.rects area sum = 18", failures)
        _check(_close(OrthoPolygon.overlap(rects[0], rects[1]), 0.0), "OrthoPolygon.rects non-overlapping", failures)
        _check(_close(OrthoPolygon.perimeter(l_pts), 20.0), "OrthoPolygon.perimeter L-shape = 20", failures)

        # U-shape decomposition: 6x4 minus 2x2 notch in top middle -> area 20
        u_pts, err_u = OrthoPolygon.parse([[0, 0], [6, 0], [6, 4], [4, 4], [4, 2], [2, 2], [2, 4], [0, 4]])
        _check(err_u is None and u_pts is not None, "OrthoPolygon.parse U-shape", failures)
        if u_pts:
            u_rects = OrthoPolygon.rects(u_pts)
            _check(_close(sum(r[2] * r[3] for r in u_rects), 20.0), "OrthoPolygon.rects U-shape area = 20", failures)
            # Overlap between L-shape and U-shape:
            # Lower band [0..6]x[0..2] = 12; upper left [0..2]x[2..4] = 4 -> total = 16
            _check(_close(OrthoPolygon.overlap_area(rects, u_rects), 16.0), "OrthoPolygon.overlap_area L & U = 16", failures)

        # Arbitrary (non-axis-aligned) polygon overlap with ortho rects:
        # Triangle (0,0)-(4,0)-(0,4) has area 8; inside L-shape (which contains [0..3]x[0..4] and [3..6]x[0..2]):
        # Entire triangle lies inside L-shape because at x=3, y=1 <= 2! So overlap == 8.0.
        tri = [(0.0, 0.0), (4.0, 0.0), (0.0, 4.0)]
        _check(_close(OrthoPolygon.polygon_overlap(tri, rects), 8.0), "OrthoPolygon.polygon_overlap triangle in L = 8", failures)

        # JSON roundtrip
        as_json = OrthoPolygon.to_json(l_pts)
        _check(len(as_json) == 6 and all(isinstance(p, list) and len(p) == 2 for p in as_json), "OrthoPolygon.to_json", failures)


def test_polyline(failures: List[str]) -> None:
    """Test Polyline cleaning, length, short-segment thresholds, and mitred offsets."""
    # Cleaning removes duplicate (< MIN_SEGMENT) and collinear middle points, keeps >= MIN_SEGMENT
    raw = [(0.0, 0.0), (MIN_SEGMENT * 0.2, 0.0), (2.0, 0.0), (4.0, 0.0), (4.0, 3.0)]
    cleaned = Polyline.cleaned(raw)
    _check(len(cleaned) == 3, f"Polyline.cleaned expected 3 points, got {cleaned}", failures)
    _check(_close(Polyline.length(cleaned), 7.0), "Polyline.length 4 + 3 = 7", failures)

    # Short distinct perpendicular segment above MIN_SEGMENT is preserved
    tiny_step = [(0.0, 0.0), (MIN_SEGMENT * 10.0, 0.0), (MIN_SEGMENT * 10.0, 1.0)]
    _check(len(Polyline.cleaned(tiny_step)) == 3, "Polyline.cleaned keeps segment > MIN_SEGMENT", failures)

    # Mitred offset of 90° bend: (0,0) -> (4,0) -> (4,3)
    # Left offset +0.5 -> (0, 0.5) -> (3.5, 0.5) -> (3.5, 3.0) (inside corner shortens both arms by 0.5)
    left = Polyline.offset([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], 0.5)
    _check(len(left) == 3 and _pt_close(left[0], (0.0, 0.5)) and _pt_close(left[1], (3.5, 0.5)) and _pt_close(left[2], (3.5, 3.0)),
           f"Polyline.offset left inside corner got {left}", failures)
    # Right offset -0.5 -> (0, -0.5) -> (4.5, -0.5) -> (4.5, 3.0) (outside corner extends both arms by 0.5)
    right = Polyline.offset([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], -0.5)
    _check(len(right) == 3 and _pt_close(right[0], (0.0, -0.5)) and _pt_close(right[1], (4.5, -0.5)) and _pt_close(right[2], (4.5, 3.0)),
           f"Polyline.offset right outside corner got {right}", failures)

    # Degenerate polyline (< 2 distinct points)
    _check(Polyline.offset([(1.0, 1.0), (1.0, 1.0)], 0.5) == [(1.0, 1.0)], "Polyline.offset degenerate", failures)


def test_segment_prism(failures: List[str]) -> None:
    """Test 3D SegmentPrism intervals, point evaluation, concave multi-crossings, and Z/XY bounds."""
    rect = [(0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (0.0, 2.0)]

    # Horizontal segment crossing wall prism x in [0, 4] from x=-2 to x=6 at y=1, z=1 (z in [0, 2.5]):
    # t = (0 - (-2))/8 = 0.25 to (4 - (-2))/8 = 0.75
    ivs = SegmentPrism.intervals((-2.0, 1.0, 1.0), (6.0, 1.0, 1.0), rect, 0.0, 2.5)
    _check(len(ivs) == 1 and _pt_close(ivs[0], (0.25, 0.75)), f"SegmentPrism horizontal crossing got {ivs}", failures)
    _check(_pt_close(SegmentPrism.point((-2.0, 1.0, 1.0), (6.0, 1.0, 1.0), 0.25), [0.0, 1.0, 1.0]), "SegmentPrism.point", failures)

    # Vertical segment inside XY crossing Z=[1.0, 2.0] from z=0 to z=4 -> [0.25, 0.5]
    ivs_v = SegmentPrism.intervals((2.0, 1.0, 0.0), (2.0, 1.0, 4.0), rect, 1.0, 2.0)
    _check(len(ivs_v) == 1 and _pt_close(ivs_v[0], (0.25, 0.5)), f"SegmentPrism vertical crossing got {ivs_v}", failures)

    # Completely outside Z range
    _check(SegmentPrism.intervals((-2.0, 1.0, 3.0), (6.0, 1.0, 3.0), rect, 0.0, 2.5) == [], "SegmentPrism outside Z", failures)
    # Horizontal segment exactly on Z boundary z=2.5 (inclusive) vs slightly above
    _check(len(SegmentPrism.intervals((-2.0, 1.0, 2.5), (6.0, 1.0, 2.5), rect, 0.0, 2.5)) == 1, "SegmentPrism on Z boundary", failures)
    _check(SegmentPrism.intervals((-2.0, 1.0, 2.5 + 1e-6), (6.0, 1.0, 2.5 + 1e-6), rect, 0.0, 2.5) == [], "SegmentPrism above Z boundary", failures)

    # Diagonal 3D segment (e.g. pipe or rafter) clipped by both XY and Z:
    # p0=(0, 1, 0) -> p1=(4, 1, 4), prism XY=[1..3]x[0..2], Z=[0.5..2.5]
    # XY range: t in [0.25, 0.75]; Z range: t in [0.125, 0.625] -> intersection [0.25, 0.625]
    inner_rect = [(1.0, 0.0), (3.0, 0.0), (3.0, 2.0), (1.0, 2.0)]
    ivs_diag = SegmentPrism.intervals((0.0, 1.0, 0.0), (4.0, 1.0, 4.0), inner_rect, 0.5, 2.5)
    _check(len(ivs_diag) == 1 and _pt_close(ivs_diag[0], (0.25, 0.625)), f"SegmentPrism 3D diagonal got {ivs_diag}", failures)

    # Concave U-shaped prism: horizontal segment at y=3 crosses TWO arms: [0..2] and [4..6] for x in [0..6]
    u_poly = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (4.0, 4.0), (4.0, 2.0), (2.0, 2.0), (2.0, 4.0), (0.0, 4.0)]
    ivs_u = SegmentPrism.intervals((0.0, 3.0, 1.0), (6.0, 3.0, 1.0), u_poly, 0.0, 2.0)
    _check(len(ivs_u) == 2 and _pt_close(ivs_u[0], (0.0, 1.0 / 3.0)) and _pt_close(ivs_u[1], (2.0 / 3.0, 1.0)),
           f"SegmentPrism concave U-shape double crossing got {ivs_u}", failures)

    # Zero-length / degenerate below EPS inside vs outside
    _check(SegmentPrism.intervals((2.0, 1.0, 1.0), (2.0 + EPS * 0.1, 1.0, 1.0), rect, 0.0, 2.0) == [(0.0, 1.0)],
           "SegmentPrism degenerate inside", failures)
    _check(SegmentPrism.intervals((9.0, 1.0, 1.0), (9.0, 1.0, 1.0), rect, 0.0, 2.0) == [],
           "SegmentPrism degenerate outside", failures)


def test_building_level_cases(failures: List[str]) -> None:
    """Isolated building-level geometry cases: wall junctions, openings, overlaps, and roof pitch."""
    # 1. Wall L-junction overlap: South wall [0..5]x[0..0.3], East wall [4.7..5.0]x[0..4.0]
    # Shared corner block is 0.3 x 0.3 = 0.09 m^2; union footprint = 1.5 + 1.2 - 0.09 = 2.61 m^2.
    wall_s = [[0.0, 0.0, 5.0, 0.3]]
    wall_e = [[4.7, 0.0, 0.3, 4.0]]
    corner_overlap = OrthoPolygon.overlap_area(wall_s, wall_e)
    _check(_close(corner_overlap, 0.09), f"Wall L-junction overlap = 0.09, got {corner_overlap}", failures)

    # 2. Wall elevation with window opening: 5.0m x 2.5m wall, window [1.5..2.7] x [0.9..2.1] (1.2 x 1.2 = 1.44 m^2)
    wall_elev = [(0.0, 0.0), (5.0, 0.0), (5.0, 2.5), (0.0, 2.5)]
    win_box = [(1.5, 0.9), (2.7, 0.9), (2.7, 2.1), (1.5, 2.1)]
    win_clip = Polygon.clip(wall_elev, win_box)
    net_wall_area = Polygon.signed_area(wall_elev) - abs(Polygon.signed_area(win_clip))
    _check(_close(net_wall_area, 12.5 - 1.44), f"Wall net elevation area = 11.06, got {net_wall_area}", failures)

    # 3. Gable wall clipped by symmetric 45° pitched roof (eaves at z=1.0, ridge at x=3.0, z=4.0):
    # Wall rectangle [0..6]x[0..4]: left slope z <= 1 + x -> (x - z + 1 >= 0); right slope z <= 7 - x -> (-x - z + 7 >= 0)
    # Expected gable area: lower rect 6*1 = 6 + triangle 0.5 * 6 * 3 = 9 -> 15.0 m^2.
    gable = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)]
    gable_l = Polygon.clip_half_plane(gable, (0.0, 1.0), (1.0, -1.0))
    gable_both = Polygon.clip_half_plane(gable_l, (6.0, 1.0), (-1.0, -1.0))
    _check(_close(abs(Polygon.signed_area(gable_both)), 15.0),
           f"Gable roof intersection area = 15.0, got {abs(Polygon.signed_area(gable_both))}", failures)

    # 4. Pipe penetration through interior wall prism (wall thickness 0.15m at x in [2.0, 2.15], height [0, 2.5]):
    wall_prism = [(2.0, 0.0), (2.15, 0.0), (2.15, 4.0), (2.0, 4.0)]
    pen = SegmentPrism.intervals((1.0, 2.0, 1.2), (3.0, 2.0, 1.2), wall_prism, 0.0, 2.5)
    _check(len(pen) == 1, "Pipe penetration produces 1 interval", failures)
    if pen:
        p_in = SegmentPrism.point((1.0, 2.0, 1.2), (3.0, 2.0, 1.2), pen[0][0])
        p_out = SegmentPrism.point((1.0, 2.0, 1.2), (3.0, 2.0, 1.2), pen[0][1])
        pen_len = abs(p_out[0] - p_in[0])
        _check(_close(pen_len, 0.15), f"Pipe wall penetration length = 0.15, got {pen_len}", failures)


def main() -> int:
    """Run all geometry regression tests and return 0 on success, 1 on failure."""
    suites: List[Tuple[str, Callable[[List[str]], None]]] = [
        ("Vector2D", test_vector2d),
        ("Polygon", test_polygon),
        ("OrthoPolygon", test_ortho_polygon),
        ("Polyline", test_polyline),
        ("SegmentPrism", test_segment_prism),
        ("BuildingCases", test_building_level_cases),
    ]
    all_failures: List[str] = []
    for name, fn in suites:
        suite_failures: List[str] = []
        fn(suite_failures)
        status = "ok" if not suite_failures else f"FAIL ({len(suite_failures)})"
        print(f"{name:<15} {status}")
        for msg in suite_failures:
            print(f"  - {msg}")
        all_failures.extend(suite_failures)

    if all_failures:
        print(f"FAILED: {len(all_failures)} geometry regression failure(s)")
        return 1
    print(f"ALL OK ({len(suites)} geometry suites passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
