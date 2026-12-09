"""End-joint trimming, miter/flush cuts, connectors and half-lap (Überblattung) analysis."""
import logging
import math
from typing import Any, Dict, List, Optional, Tuple

from .polygon import Polygon
from .timber_frame import AREA_EPS, TimberFrame
from .timber_frame_head_joints import EXTENSION_MIN_ANGLE, TimberFrameHeadJoints
from .vector2d import Point, Vector2D

logger = logging.getLogger(__name__)

MIN_CROSSING_ANGLE = 30.0
CONTACT_TOLERANCE = 0.002  # 2 mm
VALID_CONNECTORS = ("zapfen", "schraube", "konstruktionsschraube", "gewindestange", "gerades_blatt")
DEFAULT_END_CONNECTOR = "zapfen"
DEFAULT_CORNER_CONNECTOR = "konstruktionsschraube"
DEFAULT_EXTENSION_CONNECTOR = "gerades_blatt"
DEFAULT_LAP_CONNECTOR = "gewindestange"


class TimberFrameJoints:
    """Computes end joints, gapless flush/miter trims and half-lap crossings between wall beams."""

    @staticmethod
    def analyze(beams: List[Dict[str, Any]],
                connectors: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """Analyze pairwise beam contacts, end joints and half-lap crossings.

        Args:
            beams: list of beam dicts `{id, start, end, dir, length, width, depth, poly, start_cut, end_cut}`.
            connectors: optional mapping `joint_id -> connector` (`zapfen`, `schraube`, `gewindestange`).

        Returns:
            `{beams, joints, half_laps, invalid_points, issues}`.
        """
        conn_map = connectors or {}
        joints: List[Dict[str, Any]] = []
        half_laps: List[Dict[str, Any]] = []
        invalid_points: List[Dict[str, Any]] = []
        issues: List[str] = []
        clips: Dict[str, List[Tuple[Point, Point]]] = {b["id"]: [] for b in beams}
        exts: Dict[str, Dict[str, float]] = {b["id"]: {"start": 0.0, "end": 0.0} for b in beams}
        pending_laps: List[Tuple[Dict[str, Any], Dict[str, Any], float, Point]] = []

        for i in range(len(beams)):
            for j in range(i + 1, len(beams)):
                TimberFrameJoints._analyze_pair(
                    beams[i], beams[j], joints, pending_laps, invalid_points, issues, conn_map, clips, exts)
        TimberFrameJoints._apply_clips(beams, clips, exts)
        for a, b, angle, point in pending_laps:
            TimberFrameJoints._finalize_crossing(a, b, angle, point, half_laps, conn_map)
        return {"beams": beams, "joints": joints, "half_laps": half_laps,
                "invalid_points": invalid_points, "issues": issues}

    @staticmethod
    def _analyze_pair(a: Dict[str, Any], b: Dict[str, Any], joints: List[Dict[str, Any]],
                      pending_laps: List[Tuple[Dict[str, Any], Dict[str, Any], float, Point]],
                      invalid_points: List[Dict[str, Any]], issues: List[str],
                      conn_map: Dict[str, str], clips: Dict[str, List[Tuple[Point, Point]]],
                      exts: Dict[str, Dict[str, float]]) -> None:
        angle = TimberFrame.angle_deg(a["dir"], b["dir"])
        a_ends = [s for s in ("start", "end") if Polygon.contains_or_touches(a[s], b["poly"], CONTACT_TOLERANCE)]
        b_ends = [s for s in ("start", "end") if Polygon.contains_or_touches(b[s], a["poly"], CONTACT_TOLERANCE)]
        if a_ends or b_ends:
            TimberFrameJoints._handle_touching(
                a, b, a_ends, b_ends, angle, joints, invalid_points, issues, conn_map, clips, exts)
            return
        hit = TimberFrameJoints._segment_hit(a["start"], a["end"], b["start"], b["end"])
        if hit is not None:
            point, _, _ = hit
            if angle < MIN_CROSSING_ANGLE - 1e-6:
                reason = "Überblattungswinkel unter 30° zwischen Balken %s und %s (%.1f°)" % (a["id"], b["id"], angle)
                issues.append(reason)
                invalid_points.append({"beams": [a["id"], b["id"]], "point": TimberFrameJoints._r2(point),
                                       "angle": round(angle, 2), "reason": reason})
                return
            pending_laps.append((a, b, angle, point))
            return
        overlap = Polygon.clip(a["poly"], b["poly"])
        if TimberFrame.area(overlap) > 1e-6:
            c = TimberFrame.centroid(overlap)
            reason = ("Balken überlappen bei Winkel unter 30°: %s und %s" if angle < MIN_CROSSING_ANGLE - 1e-6
                      else "Balken überlappen ohne gültige Verbindung: %s und %s") % (a["id"], b["id"])
            issues.append(reason)
            invalid_points.append({"beams": [a["id"], b["id"]], "point": TimberFrameJoints._r2(c),
                                   "angle": round(angle, 2), "reason": reason})

    @staticmethod
    def _handle_touching(a: Dict[str, Any], b: Dict[str, Any], a_ends: List[str], b_ends: List[str],
                         angle: float, joints: List[Dict[str, Any]], invalid_points: List[Dict[str, Any]],
                         issues: List[str], conn_map: Dict[str, str],
                         clips: Dict[str, List[Tuple[Point, Point]]], exts: Dict[str, Dict[str, float]]) -> None:
        if len(a_ends) == 1 and len(b_ends) == 1:
            TimberFrameJoints._handle_head_joint(
                a, b, a_ends[0], b_ends[0], joints, invalid_points, issues, conn_map, clips, exts)
            return
        if angle < MIN_CROSSING_ANGLE - 1e-6:
            reason = "Anschlusswinkel unter 30° zwischen Balken %s und %s (%.1f°)" % (a["id"], b["id"], angle)
            issues.append(reason)
            for beam, slots in ((a, a_ends), (b, b_ends)):
                for slot in slots:
                    invalid_points.append({"beam_id": beam["id"], "slot": slot, "beams": [a["id"], b["id"]],
                                           "point": TimberFrameJoints._r2(beam[slot]),
                                           "angle": round(angle, 2), "reason": reason})
            return
        if a_ends:
            for slot in a_ends:
                TimberFrameJoints._add_end_joint(a, b, slot, angle, joints, conn_map, clips, exts)
        else:
            for slot in b_ends:
                TimberFrameJoints._add_end_joint(b, a, slot, angle, joints, conn_map, clips, exts)

    @staticmethod
    def _handle_head_joint(a: Dict[str, Any], b: Dict[str, Any], end_a: str, end_b: str,
                           joints: List[Dict[str, Any]], invalid_points: List[Dict[str, Any]],
                           issues: List[str], conn_map: Dict[str, str],
                           clips: Dict[str, List[Tuple[Point, Point]]],
                           exts: Dict[str, Dict[str, float]]) -> None:
        opening = TimberFrameHeadJoints.opening_angle_deg(a, b, end_a, end_b)
        if TimberFrameHeadJoints.is_extension(a, b, end_a, end_b, opening):
            ext_info = TimberFrameHeadJoints.plan_extension(a, b, end_a, end_b, exts)
            ids = sorted((a["id"], b["id"]))
            jid = "ext:%s:%s" % (ids[0], ids[1])
            joints.append({
                "id": jid, "kind": "extension_joint", "beams": [a["id"], b["id"]],
                "slots": {a["id"]: end_a, b["id"]: end_b},
                "connector": TimberFrameJoints._connector(conn_map, jid, DEFAULT_EXTENSION_CONNECTOR),
                "angle": round(opening, 2), "point": TimberFrameJoints._r2(ext_info["point"]),
                "lap_polygon": ext_info["lap_polygon"], "lap_length": ext_info["lap_length"],
            })
            return
        if opening < MIN_CROSSING_ANGLE - 1e-6 or opening >= EXTENSION_MIN_ANGLE - 1e-6:
            reason = (
                "Versetzter Parallelstoß zwischen Balken %s und %s"
                if opening >= EXTENSION_MIN_ANGLE - 1e-6
                else "Anschlusswinkel unter 30° zwischen Balken %s und %s (%.1f°)" % (a["id"], b["id"], opening)
            )
            if "%s" in reason:
                reason = reason % (a["id"], b["id"])
            issues.append(reason)
            for beam, slot in ((a, end_a), (b, end_b)):
                invalid_points.append({"beam_id": beam["id"], "slot": slot, "beams": [a["id"], b["id"]],
                                       "point": TimberFrameJoints._r2(beam[slot]),
                                       "angle": round(opening, 2), "reason": reason})
            return
        corner = TimberFrameJoints._corner_point(a, b, end_a, end_b)
        TimberFrameHeadJoints.plan_corner_trim(
            a, b, end_a, end_b, corner, opening, clips, exts, TimberFrameJoints._plan_flush)
        jid = "end:%s:%s" % (a["id"], end_a)
        joints.append({"id": jid, "kind": "corner_joint", "beams": [a["id"], b["id"]],
                       "slots": {a["id"]: end_a, b["id"]: end_b},
                       "connector": TimberFrameJoints._connector(conn_map, jid, DEFAULT_CORNER_CONNECTOR),
                       "angle": round(opening, 2), "point": TimberFrameJoints._r2(corner)})

    @staticmethod
    def _add_end_joint(ending: Dict[str, Any], host: Dict[str, Any], slot: str, angle: float,
                       joints: List[Dict[str, Any]], conn_map: Dict[str, str],
                       clips: Dict[str, List[Tuple[Point, Point]]], exts: Dict[str, Dict[str, float]]) -> None:
        cut_kind = (ending.get(slot + "_cut") or {}).get("kind", "square")
        if cut_kind in ("flush", "square"):
            TimberFrameJoints._plan_flush(ending, host, slot, angle, clips, exts)
        jid = "end:%s:%s" % (ending["id"], slot)
        joints.append({"id": jid, "kind": "end_joint", "beams": [ending["id"], host["id"]],
                       "beam_id": ending["id"], "slot": slot, "cut": cut_kind,
                       "connector": TimberFrameJoints._connector(conn_map, jid, DEFAULT_END_CONNECTOR),
                       "angle": round(angle, 2), "point": TimberFrameJoints._r2(ending[slot])})

    @staticmethod
    def _plan_flush(ending: Dict[str, Any], host: Dict[str, Any], slot: str, angle: float,
                    clips: Dict[str, List[Tuple[Point, Point]]], exts: Dict[str, Dict[str, float]]) -> None:
        far = ending["end"] if slot == "start" else ending["start"]
        host_n = (-host["dir"][1], host["dir"][0])
        side = Vector2D.dot(Vector2D.sub(far, host["start"]), host_n)
        normal = host_n if side >= 0 else (-host_n[0], -host_n[1])
        origin = Vector2D.add(host["start"], Vector2D.scale(normal, host["width"] / 2.0))
        sin_a = max(0.25, math.sin(math.radians(angle)))
        ext = (ending["width"] / sin_a) + host["width"]
        exts[ending["id"]][slot] = max(exts[ending["id"]][slot], ext)
        clips[ending["id"]].append((origin, normal))

    @staticmethod
    def _apply_clips(beams: List[Dict[str, Any]], clips: Dict[str, List[Tuple[Point, Point]]],
                     exts: Dict[str, Dict[str, float]]) -> None:
        for beam in beams:
            b_clips = clips.get(beam["id"]) or []
            es, ee = exts[beam["id"]]["start"], exts[beam["id"]]["end"]
            if not b_clips and es <= 0 and ee <= 0:
                continue
            start = Vector2D.add(beam["start"], Vector2D.scale(beam["dir"], -es)) if es > 0 else beam["start"]
            end = Vector2D.add(beam["end"], Vector2D.scale(beam["dir"], ee)) if ee > 0 else beam["end"]
            sc = None if es > 0 else beam.get("start_cut")
            ec = None if ee > 0 else beam.get("end_cut")
            poly = TimberFrame.beam_polygon(start, end, beam["width"], sc, ec)
            for origin, normal in b_clips:
                poly = Polygon.clip_half_plane(poly, origin, normal)
            if len(poly) >= 3 and TimberFrame.area(poly) > AREA_EPS:
                beam["poly"] = Polygon.counter_clockwise(poly)

    @staticmethod
    def _finalize_crossing(a: Dict[str, Any], b: Dict[str, Any], angle: float, point: Point,
                           half_laps: List[Dict[str, Any]], conn_map: Dict[str, str]) -> None:
        overlap = Polygon.clip(a["poly"], b["poly"])
        if TimberFrame.area(overlap) <= AREA_EPS:
            return
        ids = sorted((a["id"], b["id"]))
        hid = "cross:%s:%s" % (ids[0], ids[1])
        half_laps.append({"id": hid, "kind": "half_lap", "beams": [a["id"], b["id"]],
                          "connector": TimberFrameJoints._connector(conn_map, hid, DEFAULT_LAP_CONNECTOR),
                          "angle": round(angle, 2), "point": TimberFrameJoints._r2(point),
                          "polygon": Polygon.counter_clockwise(overlap)})

    @staticmethod
    def _corner_point(a: Dict[str, Any], b: Dict[str, Any], end_a: str, end_b: str) -> Point:
        hit = Vector2D.intersect(a["start"], a["dir"], b["start"], b["dir"])
        if hit is not None:
            return hit
        pa, pb = a[end_a], b[end_b]
        return ((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0)

    @staticmethod
    def _segment_hit(a0: Point, a1: Point, b0: Point, b1: Point) -> Optional[Tuple[Point, float, float]]:
        da, db = Vector2D.sub(a1, a0), Vector2D.sub(b1, b0)
        denom = Vector2D.cross(da, db)
        if abs(denom) < 1e-12:
            return None
        diff = Vector2D.sub(b0, a0)
        ta = Vector2D.cross(diff, db) / denom
        tb = Vector2D.cross(diff, da) / denom
        la, lb = Vector2D.length(da), Vector2D.length(db)
        tol_a, tol_b = CONTACT_TOLERANCE / max(la, 1e-6), CONTACT_TOLERANCE / max(lb, 1e-6)
        if -tol_a <= ta <= 1.0 + tol_a and -tol_b <= tb <= 1.0 + tol_b:
            return (Vector2D.add(a0, Vector2D.scale(da, ta)), ta * la, tb * lb)
        return None

    @staticmethod
    def _connector(conn_map: Dict[str, str], key: str, default: str) -> str:
        val = conn_map.get(key)
        return val if val in VALID_CONNECTORS else default

    @staticmethod
    def _r2(pt: Point) -> List[float]:
        return [round(pt[0], 4), round(pt[1], 4)]
