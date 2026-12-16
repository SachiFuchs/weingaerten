"""Axis-parallel rectangle set operations, polygon-to-rect validation and collinear wall edge coverage."""
import logging
import math
from typing import Any, List, Optional, Sequence, Tuple

from .ortho_polygon import AXIS_LIMIT, OrthoPolygon, Rect

logger = logging.getLogger(__name__)

EPS = 1e-9
AREA_TOL = 1e-6


class RectOps:
    """Stateless geometric operations on axis-parallel rects `[x, y, w, h]`."""

    @staticmethod
    def rect_area(rect: Rect) -> float:
        """Return area of one rect `[x, y, w, h]`."""
        return max(0.0, rect[2]) * max(0.0, rect[3])

    @staticmethod
    def total_area(rects: Sequence[Rect]) -> float:
        """Return summed area of non-overlapping rects."""
        return sum(RectOps.rect_area(r) for r in rects)

    @staticmethod
    def rect_from_polygon(value: Any) -> Tuple[Optional[Rect], Optional[str]]:
        """Validate a 4-vertex axis-parallel rectangle polygon and return `([x, y, w, h], None)` or `(None, error)`."""
        if not isinstance(value, list) or len(value) != 4:
            return None, "Rechteckpolygon benötigt genau 4 Punkte"
        points, err = OrthoPolygon.parse(value)
        if err or points is None:
            return None, err or "Rechteckpolygon ungültig"
        if len(points) != 4:
            return None, "Rechteckpolygon muss genau 4 eindeutige Ecken haben"
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        w, h = x1 - x0, y1 - y0
        if w <= EPS or h <= EPS:
            return None, "Rechteck hat keine positive Fläche"
        if abs(OrthoPolygon.area(points) - w * h) > AREA_TOL:
            return None, "Polygon ist kein achsparalleles Rechteck"
        return [x0, y0, w, h], None

    @staticmethod
    def polygon_from_rect(rect: Rect) -> List[List[float]]:
        """Return counter-clockwise 4-point polygon for `[x, y, w, h]`."""
        x, y, w, h = rect
        return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]

    @staticmethod
    def intersect_one(a: Rect, b: Rect) -> Optional[Rect]:
        """Return the intersection rect of `a` and `b`, or None if they do not overlap."""
        x0 = max(a[0], b[0])
        y0 = max(a[1], b[1])
        x1 = min(a[0] + a[2], b[0] + b[2])
        y1 = min(a[1] + a[3], b[1] + b[3])
        if x1 - x0 > EPS and y1 - y0 > EPS:
            return [x0, y0, x1 - x0, y1 - y0]
        return None

    @staticmethod
    def intersect_rects(rects_a: Sequence[Rect], rects_b: Sequence[Rect]) -> List[Rect]:
        """Return pairwise intersections of two non-overlapping rect sets."""
        out: List[Rect] = []
        for a in rects_a:
            for b in rects_b:
                inter = RectOps.intersect_one(a, b)
                if inter is not None:
                    out.append(inter)
        return out

    @staticmethod
    def subtract_one(rect: Rect, hole: Rect) -> List[Rect]:
        """Return non-overlapping pieces of `rect \\ hole`."""
        inter = RectOps.intersect_one(rect, hole)
        if inter is None:
            return [list(rect)]
        rx0, ry0, rw, rh = rect
        rx1, ry1 = rx0 + rw, ry0 + rh
        hx0, hy0, hw, hh = inter
        hx1, hy1 = hx0 + hw, hy0 + hh
        pieces: List[Rect] = []
        if hy0 - ry0 > EPS:
            pieces.append([rx0, ry0, rw, hy0 - ry0])
        if ry1 - hy1 > EPS:
            pieces.append([rx0, hy1, rw, ry1 - hy1])
        if hx0 - rx0 > EPS:
            pieces.append([rx0, hy0, hx0 - rx0, hh])
        if rx1 - hx1 > EPS:
            pieces.append([hx1, hy0, rx1 - hx1, hh])
        return pieces

    @staticmethod
    def subtract_rects(rects: Sequence[Rect], holes: Sequence[Rect]) -> List[Rect]:
        """Subtract every hole from every rect; overlapping holes are subtracted only once."""
        current = [list(r) for r in rects if r[2] > EPS and r[3] > EPS]
        for hole in holes:
            if hole[2] <= EPS or hole[3] <= EPS:
                continue
            nxt: List[Rect] = []
            for piece in current:
                nxt.extend(RectOps.subtract_one(piece, hole))
            current = nxt
            if not current:
                break
        return current

    @staticmethod
    def union_rects(rects: Sequence[Rect]) -> List[Rect]:
        """Return a non-overlapping decomposition covering the union of `rects`."""
        result: List[Rect] = []
        for rect in rects:
            if rect[2] <= EPS or rect[3] <= EPS:
                continue
            added = RectOps.subtract_rects([rect], result)
            result.extend(added)
        return result

    @staticmethod
    def rect_inside_rects(rect: Rect, container_rects: Sequence[Rect], tol: float = AREA_TOL) -> bool:
        """Return True if `rect` lies completely within the union of non-overlapping `container_rects`."""
        area = RectOps.rect_area(rect)
        if area <= EPS:
            return False
        overlap = OrthoPolygon.overlap_area([rect], container_rects)
        return abs(area - overlap) <= tol

    @staticmethod
    def point_to_segment_dist(px: float, py: float, a: Sequence[float], b: Sequence[float]) -> float:
        """Return Euclidean distance from `(px, py)` to segment `a -> b`."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        len_sq = dx * dx + dy * dy
        if len_sq <= 1e-18:
            return math.hypot(px - a[0], py - a[1])
        t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / len_sq))
        return math.hypot(px - (a[0] + t * dx), py - (a[1] + t * dy))

    @staticmethod
    def edge_covered_by_segments(
        p0: Tuple[float, float],
        p1: Tuple[float, float],
        segments: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]],
        tol: float = 0.001,
    ) -> bool:
        """Return True if axis-parallel edge `p0 -> p1` is continuously covered by collinear segments within `tol`."""
        horizontal = abs(p0[1] - p1[1]) < AXIS_LIMIT
        vertical = abs(p0[0] - p1[0]) < AXIS_LIMIT
        if not (horizontal or vertical):
            return False
        if horizontal:
            coord = (p0[1] + p1[1]) * 0.5
            lo, hi = sorted((p0[0], p1[0]))
        else:
            coord = (p0[0] + p1[0]) * 0.5
            lo, hi = sorted((p0[1], p1[1]))
        intervals: List[Tuple[float, float]] = []
        for a, b in segments:
            if horizontal:
                if abs(a[1] - coord) <= tol and abs(b[1] - coord) <= tol:
                    s0, s1 = sorted((a[0], b[0]))
                    if s1 >= lo - tol and s0 <= hi + tol:
                        intervals.append((max(lo, s0), min(hi, s1)))
            else:
                if abs(a[0] - coord) <= tol and abs(b[0] - coord) <= tol:
                    s0, s1 = sorted((a[1], b[1]))
                    if s1 >= lo - tol and s0 <= hi + tol:
                        intervals.append((max(lo, s0), min(hi, s1)))
        if not intervals:
            return False
        intervals.sort()
        cur_lo, cur_hi = intervals[0]
        if cur_lo > lo + tol:
            return False
        for s0, s1 in intervals[1:]:
            if s0 > cur_hi + tol:
                return False
            cur_hi = max(cur_hi, s1)
        return cur_hi >= hi - tol
