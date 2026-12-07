"""2D wall-plane (u, z) geometry helpers for timber-frame walls."""
import logging
import math
from typing import List, Optional, Sequence, Tuple

from .polygon import Polygon
from .vector2d import Point, Vector2D

logger = logging.getLogger(__name__)

AREA_EPS = 1e-8


class TimberFrame:
    """Stateless 2D geometry operations in wall-local (u, z) coordinates."""

    @staticmethod
    def split_wall_convex(u_min: float, u_max: float, profile: Sequence[Sequence[float]]) -> List[List[Point]]:
        """Return 1 or 2 convex CCW polygons covering the wall elevation below `profile`.

        Args:
            u_min, u_max: horizontal u range of the wall face.
            profile: ascending `[[u, z], ...]` top edge points (with optional ridge kink).

        Returns:
            List of convex CCW polygons in `(u, z)`.
        """
        pts = [(float(p[0]), float(p[1])) for p in profile if u_min - 1e-6 <= p[0] <= u_max + 1e-6]
        if len(pts) < 2:
            return []
        polys: List[List[Point]] = []
        for a, b in zip(pts, pts[1:]):
            if b[0] - a[0] <= 1e-6:
                continue
            poly = Polygon.counter_clockwise([(a[0], 0.0), (b[0], 0.0), b, a])
            if abs(Polygon.signed_area(poly)) > AREA_EPS:
                polys.append(poly)
        return polys

    @staticmethod
    def beam_polygon(start: Point, end: Point, width: float,
                     start_cut: Optional[dict], end_cut: Optional[dict]) -> List[Point]:
        """Build the convex CCW polygon of a beam in `(u, z)` applying square or bevel end cuts.

        Args:
            start, end: centerline endpoints `(u, z)` in metres.
            width: beam face width in the wall plane in metres.
            start_cut, end_cut: optional cut dicts `{kind, angle?}`.
        """
        delta = Vector2D.sub(end, start)
        length = Vector2D.length(delta)
        if length <= 1e-9 or width <= 1e-9:
            return []
        d = (delta[0] / length, delta[1] / length)
        n = (-d[1], d[0])
        half = width / 2.0
        p_sl, p_sr = TimberFrame._cut_endpoints(start, d, n, half, start_cut, -1.0)
        p_el, p_er = TimberFrame._cut_endpoints(end, d, n, half, end_cut, 1.0)
        poly = Polygon.counter_clockwise([p_sr, p_er, p_el, p_sl])
        return poly if abs(Polygon.signed_area(poly)) > AREA_EPS else []

    @staticmethod
    def _cut_endpoints(origin: Point, d: Point, n: Point, half: float,
                       cut: Optional[dict], sign: float) -> Tuple[Point, Point]:
        # left edge is origin + half*n, right edge is origin - half*n; bevel rotates cut line around origin
        kind = (cut or {}).get("kind", "square")
        angle_deg = float((cut or {}).get("angle", 0.0) or 0.0) if kind == "bevel" else 0.0
        shift = math.tan(math.radians(angle_deg)) * half * sign
        left = Vector2D.add(Vector2D.add(origin, Vector2D.scale(n, half)), Vector2D.scale(d, shift))
        right = Vector2D.add(Vector2D.add(origin, Vector2D.scale(n, -half)), Vector2D.scale(d, -shift))
        return left, right

    @staticmethod
    def rect_polygon(u0: float, u1: float, z0: float, z1: float) -> List[Point]:
        """Return a CCW rectangle polygon for `[u0, u1] x [z0, z1]`."""
        if u1 <= u0 + 1e-9 or z1 <= z0 + 1e-9:
            return []
        return [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]

    @staticmethod
    def subtract_convex(polygons: Sequence[Sequence[Point]], cutter: Sequence[Point]) -> List[List[Point]]:
        """Subtract a convex CCW `cutter` polygon from a list of convex CCW polygons."""
        if len(cutter) < 3 or abs(Polygon.signed_area(cutter)) <= AREA_EPS:
            return [list(p) for p in polygons]
        result: List[List[Point]] = []
        for poly in polygons:
            result.extend(TimberFrame._subtract_one(poly, cutter))
        return result

    @staticmethod
    def _subtract_one(poly: Sequence[Point], cutter: Sequence[Point]) -> List[List[Point]]:
        if len(poly) < 3:
            return []
        overlap = Polygon.clip(poly, cutter)
        if len(overlap) < 3 or abs(Polygon.signed_area(overlap)) <= AREA_EPS:
            return [list(poly)]
        pieces: List[List[Point]] = []
        remaining = list(poly)
        for i in range(len(cutter)):
            a, b = cutter[i], cutter[(i + 1) % len(cutter)]
            edge = Vector2D.sub(b, a)
            edge_len = Vector2D.length(edge)
            if edge_len <= 1e-12:
                continue
            outward = (edge[1] / edge_len, -edge[0] / edge_len)
            outside = Polygon.clip_half_plane(remaining, a, outward)
            if len(outside) >= 3 and abs(Polygon.signed_area(outside)) > AREA_EPS:
                pieces.append(Polygon.counter_clockwise(outside))
            inward = (-outward[0], -outward[1])
            remaining = Polygon.clip_half_plane(remaining, a, inward)
            if len(remaining) < 3 or abs(Polygon.signed_area(remaining)) <= AREA_EPS:
                break
        return pieces

    @staticmethod
    def clip_to_parts(poly: Sequence[Point], parts: Sequence[Sequence[Point]]) -> List[List[Point]]:
        """Clip a convex polygon against a list of disjoint convex wall parts."""
        out: List[List[Point]] = []
        for part in parts:
            clipped = Polygon.clip(poly, part)
            if len(clipped) >= 3 and abs(Polygon.signed_area(clipped)) > AREA_EPS:
                out.append(Polygon.counter_clockwise(clipped))
        return out

    @staticmethod
    def area(poly: Sequence[Point]) -> float:
        """Return the positive area of a polygon."""
        return abs(Polygon.signed_area(poly)) if len(poly) >= 3 else 0.0

    @staticmethod
    def centroid(poly: Sequence[Point]) -> Point:
        """Return the area-weighted centroid of a simple polygon."""
        if not poly:
            return (0.0, 0.0)
        area2 = 0.0
        cx, cy = 0.0, 0.0
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            cross = a[0] * b[1] - b[0] * a[1]
            area2 += cross
            cx += (a[0] + b[0]) * cross
            cy += (a[1] + b[1]) * cross
        if abs(area2) <= 1e-12:
            return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
        return (cx / (3.0 * area2), cy / (3.0 * area2))

    @staticmethod
    def angle_deg(dir_a: Point, dir_b: Point) -> float:
        """Return the acute angle in degrees [0, 90] between two unit direction vectors."""
        cos_val = min(1.0, abs(Vector2D.dot(dir_a, dir_b)))
        return math.degrees(math.acos(cos_val))

    @staticmethod
    def group_connected(pieces: Sequence[List[Point]], tol: float = 1e-4) -> List[List[List[Point]]]:
        """Group convex polygon pieces that share an edge segment into connected cells."""
        count = len(pieces)
        visited = [False] * count
        groups: List[List[List[Point]]] = []
        for i in range(count):
            if visited[i]:
                continue
            stack, comp = [i], []
            visited[i] = True
            while stack:
                cur = stack.pop()
                comp.append(pieces[cur])
                for j in range(count):
                    if not visited[j] and TimberFrame._share_edge(pieces[cur], pieces[j], tol):
                        visited[j] = True
                        stack.append(j)
            groups.append(comp)
        return groups

    @staticmethod
    def _share_edge(poly_a: Sequence[Point], poly_b: Sequence[Point], tol: float) -> bool:
        for i in range(len(poly_a)):
            a1, a2 = poly_a[i], poly_a[(i + 1) % len(poly_a)]
            for j in range(len(poly_b)):
                b1, b2 = poly_b[j], poly_b[(j + 1) % len(poly_b)]
                if TimberFrame._collinear_overlap(a1, a2, b1, b2, tol):
                    return True
        return False

    @staticmethod
    def _collinear_overlap(a1: Point, a2: Point, b1: Point, b2: Point, tol: float) -> bool:
        edge = Vector2D.sub(a2, a1)
        length = Vector2D.length(edge)
        if length <= tol:
            return False
        d = (edge[0] / length, edge[1] / length)
        for p in (b1, b2):
            if abs(Vector2D.cross(d, Vector2D.sub(p, a1))) > tol:
                return False
        p1 = Vector2D.dot(Vector2D.sub(b1, a1), d)
        p2 = Vector2D.dot(Vector2D.sub(b2, a1), d)
        lo, hi = min(p1, p2), max(p1, p2)
        return min(length, hi) - max(0.0, lo) > tol
