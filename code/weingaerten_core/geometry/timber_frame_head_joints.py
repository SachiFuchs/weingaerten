"""Head-to-head beam joint geometry: 50%/50% miter cuts and straight half-lap extensions (Gerades Blatt)."""
import logging
import math
from typing import Any, Callable, Dict, List, Tuple

from .polygon import Polygon
from .timber_frame import TimberFrame
from .vector2d import Point, Vector2D

logger = logging.getLogger(__name__)

EXTENSION_MIN_ANGLE = 178.0  # degrees (within 2° of 180° collinear continuation)
EXTENSION_OFFSET_TOL = 0.005  # 5 mm perpendicular centerline alignment tolerance
MIN_OVERLAP_LEN = 0.02  # 2 cm threshold to use existing overlap directly as lap zone


class TimberFrameHeadJoints:
    """Computes opening angles, collinear straight half-lap splices and symmetric 50%/50% miter trims."""

    @staticmethod
    def opening_angle_deg(a: Dict[str, Any], b: Dict[str, Any], end_a: str, end_b: str) -> float:
        """Return the true opening angle in [0, 180] degrees between two beams leaving a head joint."""
        dir_a = a["dir"] if end_a == "start" else (-a["dir"][0], -a["dir"][1])
        dir_b = b["dir"] if end_b == "start" else (-b["dir"][0], -b["dir"][1])
        cos_val = max(-1.0, min(1.0, Vector2D.dot(dir_a, dir_b)))
        return math.degrees(math.acos(cos_val))

    @staticmethod
    def is_extension(a: Dict[str, Any], b: Dict[str, Any], end_a: str, end_b: str,
                     opening_angle: float) -> bool:
        """Return True if two beam heads form a collinear, aligned straight extension (Verlängerung)."""
        if opening_angle < EXTENSION_MIN_ANGLE - 1e-6:
            return False
        offset = abs(Vector2D.cross(a["dir"], Vector2D.sub(b[end_b], a[end_a])))
        return offset <= EXTENSION_OFFSET_TOL

    @staticmethod
    def plan_extension(a: Dict[str, Any], b: Dict[str, Any], end_a: str, end_b: str,
                       exts: Dict[str, Dict[str, float]]) -> Dict[str, Any]:
        """Plan a straight half-lap splice (Gerades Blatt) between two collinear beam heads.

        If the two beams already overlap collinearly by at least `MIN_OVERLAP_LEN`, that overlap
        serves as the lap polygon. Otherwise both beams are extended symmetrically by `lap_len / 2`
        across their meeting point.
        """
        pa, pb = a[end_a], b[end_b]
        min_w = min(a["width"], b["width"])
        overlap = Polygon.clip(a["poly"], b["poly"])
        ov_area = TimberFrame.area(overlap)
        ov_len = ov_area / max(min_w, 1e-6)
        if ov_len >= MIN_OVERLAP_LEN and len(overlap) >= 3:
            lap_poly = Polygon.counter_clockwise(overlap)
            return {
                "point": TimberFrame.centroid(lap_poly),
                "lap_polygon": lap_poly,
                "lap_length": round(ov_len, 4),
            }

        mid = ((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0)
        lap_len = min(2.0 * min_w, 0.4 * min(a["length"], b["length"]))
        half_lap = lap_len / 2.0
        ext_dir_a = (-a["dir"][0], -a["dir"][1]) if end_a == "start" else a["dir"]
        ext_dir_b = (-b["dir"][0], -b["dir"][1]) if end_b == "start" else b["dir"]
        a_target = Vector2D.add(mid, Vector2D.scale(ext_dir_a, half_lap))
        b_target = Vector2D.add(mid, Vector2D.scale(ext_dir_b, half_lap))
        ext_a = max(0.0, Vector2D.dot(Vector2D.sub(a_target, pa), ext_dir_a))
        ext_b = max(0.0, Vector2D.dot(Vector2D.sub(b_target, pb), ext_dir_b))
        exts[a["id"]][end_a] = max(exts[a["id"]][end_a], ext_a)
        exts[b["id"]][end_b] = max(exts[b["id"]][end_b], ext_b)

        lap_start = Vector2D.add(mid, Vector2D.scale(ext_dir_a, -half_lap))
        lap_end = Vector2D.add(mid, Vector2D.scale(ext_dir_a, half_lap))
        lap_poly = TimberFrame.beam_polygon(lap_start, lap_end, min_w, None, None)
        return {
            "point": mid,
            "lap_polygon": lap_poly,
            "lap_length": round(lap_len, 4),
        }

    @staticmethod
    def plan_corner_trim(a: Dict[str, Any], b: Dict[str, Any], end_a: str, end_b: str, corner: Point,
                         opening_angle: float, clips: Dict[str, List[Tuple[Point, Point]]],
                         exts: Dict[str, Dict[str, float]],
                         plan_flush: Callable[..., None]) -> None:
        """Plan symmetric 50%/50% bisector miter trim by default, respecting explicit flush/bevel overrides."""
        cut_a = (a.get(end_a + "_cut") or {}).get("kind", "square")
        cut_b = (b.get(end_b + "_cut") or {}).get("kind", "square")
        acute = min(opening_angle, 180.0 - opening_angle)
        if cut_b == "flush" and cut_a != "miter":
            plan_flush(b, a, end_b, acute, clips, exts)
            return
        if cut_a == "flush" and cut_b != "miter":
            plan_flush(a, b, end_a, acute, clips, exts)
            return
        if cut_a == "bevel" or cut_b == "bevel":
            return

        dir_a = a["dir"] if end_a == "start" else (-a["dir"][0], -a["dir"][1])
        dir_b = b["dir"] if end_b == "start" else (-b["dir"][0], -b["dir"][1])
        bis = Vector2D.add(dir_a, dir_b)
        blen = Vector2D.length(bis)
        if blen <= 1e-9:
            return
        u_bis = (bis[0] / blen, bis[1] / blen)
        na = (-u_bis[1], u_bis[0])
        if Vector2D.dot(dir_a, na) < 0:
            na = (-na[0], -na[1])
        half_sin = max(0.25, math.sin(math.radians(opening_angle / 2.0)))
        reach = (a["width"] + b["width"]) / half_sin
        ext_a = Vector2D.length(Vector2D.sub(corner, a[end_a])) + reach
        ext_b = Vector2D.length(Vector2D.sub(corner, b[end_b])) + reach
        exts[a["id"]][end_a] = max(exts[a["id"]][end_a], ext_a)
        exts[b["id"]][end_b] = max(exts[b["id"]][end_b], ext_b)
        clips[a["id"]].append((corner, na))
        clips[b["id"]].append((corner, (-na[0], -na[1])))
