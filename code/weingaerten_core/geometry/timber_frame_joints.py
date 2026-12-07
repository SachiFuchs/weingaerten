"""End-joint trimming and half-lap crossing analysis for timber-frame beams."""
import logging
from typing import Any, Dict, List, Optional, Tuple

from .polygon import Polygon
from .timber_frame import AREA_EPS, TimberFrame
from .vector2d import Point, Vector2D

logger = logging.getLogger(__name__)

MIN_CROSSING_ANGLE = 30.0
CONTACT_TOLERANCE = 0.0002  # 0.2 mm


class TimberFrameJoints:
    """Computes end joints, miter/flush trims and half-lap crossings between wall beams."""

    @staticmethod
    def analyze(beams: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze pairwise beam contacts, end joints and half-lap crossings.

        Args:
            beams: list of beam dicts `{id, start, end, dir, width, depth, poly, start_cut, end_cut}`.

        Returns:
            `{beams, joints, half_laps, issues}`.
        """
        joints: List[Dict[str, Any]] = []
        half_laps: List[Dict[str, Any]] = []
        issues: List[str] = []
        count = len(beams)
        for i in range(count):
            for j in range(i + 1, count):
                TimberFrameJoints._analyze_pair(beams[i], beams[j], joints, half_laps, issues)
        return {"beams": beams, "joints": joints, "half_laps": half_laps, "issues": issues}

    @staticmethod
    def _analyze_pair(a: Dict[str, Any], b: Dict[str, Any], joints: List[Dict[str, Any]],
                      half_laps: List[Dict[str, Any]], issues: List[str]) -> None:
        angle = TimberFrame.angle_deg(a["dir"], b["dir"])
        hit = TimberFrameJoints._segment_hit(a["start"], a["end"], b["start"], b["end"])
        if hit is None:
            TimberFrameJoints._check_parallel_or_contact(a, b, angle, joints, issues)
            return
        point, s_a, s_b = hit
        end_a = TimberFrameJoints._end_slot(s_a, a["length"])
        end_b = TimberFrameJoints._end_slot(s_b, b["length"])
        if end_a is None and end_b is None:
            TimberFrameJoints._handle_crossing(a, b, angle, point, half_laps, issues)
            return
        if angle < MIN_CROSSING_ANGLE - 1e-6:
            issues.append("Verbindungswinkel unter 30° zwischen Balken %s und %s (%.1f°)" % (a["id"], b["id"], angle))
            return
        TimberFrameJoints._handle_end_joint(a, b, end_a, end_b, angle, point, joints)

    @staticmethod
    def _check_parallel_or_contact(a: Dict[str, Any], b: Dict[str, Any], angle: float,
                                   joints: List[Dict[str, Any]], issues: List[str]) -> None:
        overlap = Polygon.clip(a["poly"], b["poly"])
        area = TimberFrame.area(overlap)
        if area <= 1e-6:
            return
        if angle < MIN_CROSSING_ANGLE - 1e-6:
            issues.append("Balken überlappen bei Winkel unter 30°: %s und %s" % (a["id"], b["id"]))
            return
        # polygon touches near an end within contact tolerance (e.g. thick beam face contact)
        for target, other in ((a, b), (b, a)):
            for slot in ("start", "end"):
                pt = target[slot]
                if Polygon.contains_or_touches(pt, other["poly"], CONTACT_TOLERANCE):
                    TimberFrameJoints._trim_flush(target, other, slot)
                    joints.append({"kind": "end_joint", "beams": [target["id"], other["id"]],
                                   "slot": slot, "cut": (target.get(slot + "_cut") or {}).get("kind", "square"),
                                   "angle": round(angle, 2), "point": [round(pt[0], 4), round(pt[1], 4)]})
                    return
        issues.append("Balken überlappen ohne gültige Verbindung: %s und %s" % (a["id"], b["id"]))

    @staticmethod
    def _handle_crossing(a: Dict[str, Any], b: Dict[str, Any], angle: float, point: Point,
                         half_laps: List[Dict[str, Any]], issues: List[str]) -> None:
        if angle < MIN_CROSSING_ANGLE - 1e-6:
            issues.append("Kreuzungswinkel unter 30° zwischen Balken %s und %s (%.1f°)" % (a["id"], b["id"], angle))
            return
        overlap = Polygon.clip(a["poly"], b["poly"])
        if TimberFrame.area(overlap) <= AREA_EPS:
            return
        half_laps.append({"kind": "half_lap", "beams": [a["id"], b["id"]],
                          "angle": round(angle, 2), "point": [round(point[0], 4), round(point[1], 4)],
                          "polygon": Polygon.counter_clockwise(overlap)})

    @staticmethod
    def _handle_end_joint(a: Dict[str, Any], b: Dict[str, Any], end_a: Optional[str], end_b: Optional[str],
                          angle: float, point: Point, joints: List[Dict[str, Any]]) -> None:
        if end_a is not None and end_b is not None:
            cut_a = (a.get(end_a + "_cut") or {}).get("kind", "square")
            cut_b = (b.get(end_b + "_cut") or {}).get("kind", "square")
            if cut_a == "miter" or cut_b == "miter":
                TimberFrameJoints._trim_miter(a, b, end_a, end_b, point)
            elif cut_a == "flush":
                TimberFrameJoints._trim_flush(a, b, end_a)
            elif cut_b == "flush":
                TimberFrameJoints._trim_flush(b, a, end_b)
            joints.append({"kind": "corner_joint", "beams": [a["id"], b["id"]],
                           "angle": round(angle, 2), "point": [round(point[0], 4), round(point[1], 4)]})
            return
        ending, host, slot = (a, b, end_a) if end_a is not None else (b, a, end_b)
        if slot is not None:
            cut_kind = (ending.get(slot + "_cut") or {}).get("kind", "square")
            if cut_kind in ("flush", "square"):
                TimberFrameJoints._trim_flush(ending, host, slot)
            joints.append({"kind": "end_joint", "beams": [ending["id"], host["id"]], "slot": slot,
                           "cut": cut_kind, "angle": round(angle, 2),
                           "point": [round(point[0], 4), round(point[1], 4)]})

    @staticmethod
    def _trim_flush(ending: Dict[str, Any], host: Dict[str, Any], slot: str) -> None:
        # clip the ending beam against the host beam's outer face facing the ending beam's far end
        far = ending["end"] if slot == "start" else ending["start"]
        host_n = (-host["dir"][1], host["dir"][0])
        side = Vector2D.dot(Vector2D.sub(far, host["start"]), host_n)
        normal = host_n if side >= 0 else (-host_n[0], -host_n[1])
        origin = Vector2D.add(host["start"], Vector2D.scale(normal, host["width"] / 2.0))
        clipped = Polygon.clip_half_plane(ending["poly"], origin, normal)
        if len(clipped) >= 3 and TimberFrame.area(clipped) > AREA_EPS:
            ending["poly"] = Polygon.counter_clockwise(clipped)

    @staticmethod
    def _trim_miter(a: Dict[str, Any], b: Dict[str, Any], end_a: str, end_b: str, corner: Point) -> None:
        # bisect the interior angle between the two outgoing beam directions from the corner
        dir_a = a["dir"] if end_a == "start" else (-a["dir"][0], -a["dir"][1])
        dir_b = b["dir"] if end_b == "start" else (-b["dir"][0], -b["dir"][1])
        bisector = Vector2D.add(dir_a, dir_b)
        length = Vector2D.length(bisector)
        if length <= 1e-9:
            return
        u_bis = (bisector[0] / length, bisector[1] / length)
        normal_a = (-u_bis[1], u_bis[0])
        if Vector2D.dot(dir_a, normal_a) < 0:
            normal_a = (-normal_a[0], -normal_a[1])
        normal_b = (-normal_a[0], -normal_a[1])
        ca = Polygon.clip_half_plane(a["poly"], corner, normal_a)
        cb = Polygon.clip_half_plane(b["poly"], corner, normal_b)
        if len(ca) >= 3 and TimberFrame.area(ca) > AREA_EPS:
            a["poly"] = Polygon.counter_clockwise(ca)
        if len(cb) >= 3 and TimberFrame.area(cb) > AREA_EPS:
            b["poly"] = Polygon.counter_clockwise(cb)

    @staticmethod
    def _segment_hit(a0: Point, a1: Point, b0: Point, b1: Point) -> Optional[Tuple[Point, float, float]]:
        da = Vector2D.sub(a1, a0)
        db = Vector2D.sub(b1, b0)
        denom = Vector2D.cross(da, db)
        if abs(denom) < 1e-12:
            return None
        diff = Vector2D.sub(b0, a0)
        ta = Vector2D.cross(diff, db) / denom
        tb = Vector2D.cross(diff, da) / denom
        la, lb = Vector2D.length(da), Vector2D.length(db)
        tol_a = CONTACT_TOLERANCE / max(la, 1e-6)
        tol_b = CONTACT_TOLERANCE / max(lb, 1e-6)
        if -tol_a <= ta <= 1.0 + tol_a and -tol_b <= tb <= 1.0 + tol_b:
            return (Vector2D.add(a0, Vector2D.scale(da, ta)), ta * la, tb * lb)
        return None

    @staticmethod
    def _end_slot(s: float, length: float) -> Optional[str]:
        if s <= CONTACT_TOLERANCE:
            return "start"
        if s >= length - CONTACT_TOLERANCE:
            return "end"
        return None
