"""Wall-edge connections, corner-join exclusion zones and unified status markers for timber-frame drafts."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..geometry.timber_frame import TimberFrame
from ..geometry.timber_frame_joints import VALID_CONNECTORS
from ..geometry.vector2d import Point, Vector2D
from .wall_data import WallData

logger = logging.getLogger(__name__)

DEFAULT_EDGE_CONNECTOR = "schraube"
EDGE_ANGLE_TOL = 1.0  # degrees
EDGE_DIST_TOL = 0.005  # 5 mm


class TimberFrameEdges:
    """Computes adjacent-wall corner zones, wall-edge connections and marker statuses (green/blue/red)."""

    @staticmethod
    def corner_join_rects(wall: WallData, storey_walls: Optional[Sequence[WallData]],
                          u_min: float, u_max: float) -> List[Tuple[str, List[Point], Tuple[float, float, float, float]]]:
        """Return corner-join exclusion rectangles `(name, poly, (u0, u1, zb, zt))` for neighbouring walls."""
        if not storey_walls or not wall.footprint:
            return []
        d, n, s = wall.direction, wall.normal, wall.start
        eps = 1e-3

        def bbox(fp: Sequence[Point]) -> Tuple[float, float, float, float]:
            pts = [(Vector2D.dot(Vector2D.sub(p, s), d), Vector2D.dot(Vector2D.sub(p, s), n)) for p in fp]
            return (min(p[0] for p in pts), max(p[0] for p in pts),
                    min(p[1] for p in pts), max(p[1] for p in pts))

        me = bbox(wall.footprint)
        out: List[Tuple[str, List[Point], Tuple[float, float, float, float]]] = []
        for other in storey_walls:
            if other.id == wall.id or not other.footprint:
                continue
            b = bbox(other.footprint)
            if b[3] < me[2] - eps or b[2] > me[3] + eps or b[1] < me[0] - eps or b[0] > me[1] + eps:
                continue
            if not (b[2] < me[3] - eps and b[3] > me[2] + eps):
                continue
            u0, u1 = max(b[0], u_min), min(b[1], u_max)
            zt = min(wall.height, other.height) if other.height > 0 else wall.height
            if u1 - u0 > eps and zt > eps:
                poly = TimberFrame.rect_polygon(u0, u1, 0.0, zt)
                name = str(other.source.get("name") or other.id)
                out.append((name, poly, (u0, u1, 0.0, zt)))
        return out

    @staticmethod
    def wall_edges(u_min: float, u_max: float, profile: Sequence[Sequence[float]],
                   corner_rects: Sequence[Tuple[str, List[Point], Tuple[float, float, float, float]]]) -> List[Tuple[str, Point, Point]]:
        """Return wall boundary segments `(label, p0, p1)` including inner edges next to corner zones."""
        pts = [(float(p[0]), float(p[1])) for p in profile if u_min - 1e-6 <= p[0] <= u_max + 1e-6]
        edges: List[Tuple[str, Point, Point]] = [("Boden", (u_min, 0.0), (u_max, 0.0))]
        for a, b in zip(pts, pts[1:]):
            if Vector2D.length(Vector2D.sub(b, a)) > 1e-6:
                edges.append(("Wandkante oben", a, b))
        z_left = pts[0][1] if pts else 0.0
        z_right = pts[-1][1] if pts else 0.0
        edges.append(("Wandkante links", (u_min, 0.0), (u_min, z_left)))
        edges.append(("Wandkante rechts", (u_max, 0.0), (u_max, z_right)))
        mid_u = (u_min + u_max) / 2.0
        for name, _, (cu0, cu1, _, czt) in corner_rects:
            edge_u = cu1 if (cu0 + cu1) / 2.0 < mid_u else cu0
            if u_min + 1e-3 < edge_u < u_max - 1e-3:
                edges.append(("Wandanschluss %s" % name, (edge_u, 0.0), (edge_u, czt)))
        return edges

    @staticmethod
    def detect_edge_connections(beams: Sequence[Dict[str, Any]],
                                edges: Sequence[Tuple[str, Point, Point]],
                                connectors: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        """Detect beams lying parallel and flush along a wall edge and return their end connections."""
        conn_map = connectors or {}
        out: List[Dict[str, Any]] = []
        for beam in beams:
            matched = TimberFrameEdges._match_edge(beam, edges)
            if matched is None:
                continue
            for slot in ("start", "end"):
                jid = "edge:%s:%s" % (beam["id"], slot)
                val = conn_map.get(jid)
                conn = val if val in VALID_CONNECTORS else DEFAULT_EDGE_CONNECTOR
                pt = beam[slot]
                out.append({"id": jid, "kind": "wall_edge", "beams": [beam["id"]],
                            "beam_id": beam["id"], "slot": slot, "edge": matched,
                            "connector": conn, "point": [round(pt[0], 4), round(pt[1], 4)]})
        return out

    @staticmethod
    def _match_edge(beam: Dict[str, Any], edges: Sequence[Tuple[str, Point, Point]]) -> Optional[str]:
        half = beam["width"] / 2.0
        for label, ea, eb in edges:
            ev = Vector2D.sub(eb, ea)
            elen = Vector2D.length(ev)
            if elen <= 1e-6:
                continue
            ed = (ev[0] / elen, ev[1] / elen)
            if TimberFrame.angle_deg(beam["dir"], ed) > EDGE_ANGLE_TOL:
                continue
            dist = abs(Vector2D.cross(ed, Vector2D.sub(beam["start"], ea)))
            if abs(dist - half) > EDGE_DIST_TOL:
                continue
            s0 = Vector2D.dot(Vector2D.sub(beam["start"], ea), ed)
            s1 = Vector2D.dot(Vector2D.sub(beam["end"], ea), ed)
            if max(s0, s1) >= -0.02 and min(s0, s1) <= elen + 0.02:
                return label
        return None

    @staticmethod
    def build_markers(beams: Sequence[Dict[str, Any]], joints: Sequence[Dict[str, Any]],
                      half_laps: Sequence[Dict[str, Any]], invalid_points: Sequence[Dict[str, Any]],
                      edge_joints: Sequence[Dict[str, Any]],
                      beam_errors: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        """Build unified marker descriptors (`green`, `blue`, `red`) for endpoints and crossings."""
        end_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for j in joints:
            if j.get("kind") in ("corner_joint", "extension_joint"):
                for bid, slot in (j.get("slots") or {}).items():
                    end_map[(bid, slot)] = j
            elif j.get("beam_id") and j.get("slot"):
                end_map[(j["beam_id"], j["slot"])] = j
        edge_map = {(e["beam_id"], e["slot"]): e for e in edge_joints}
        bad_slot: Dict[Tuple[str, str], Dict[str, Any]] = {}
        extra_bad: List[Dict[str, Any]] = []
        for inv in invalid_points:
            if inv.get("beam_id") and inv.get("slot"):
                bad_slot[(inv["beam_id"], inv["slot"])] = inv
            else:
                extra_bad.append(inv)

        markers: List[Dict[str, Any]] = []
        for beam in beams:
            bid = beam["id"]
            b_errs = beam_errors.get(bid) or []
            for slot in ("start", "end"):
                pt = [round(beam[slot][0], 4), round(beam[slot][1], 4)]
                key = (bid, slot)
                if key in bad_slot:
                    inv = bad_slot[key]
                    markers.append({"id": "bad:%s:%s" % key, "beam_id": bid, "slot": slot,
                                    "beams": inv.get("beams") or [bid], "point": pt, "status": "red",
                                    "kind": "invalid", "reason": inv.get("reason")})
                elif b_errs:
                    markers.append({"id": "bad:%s:%s" % key, "beam_id": bid, "slot": slot,
                                    "beams": [bid], "point": pt, "status": "red",
                                    "kind": "invalid", "reason": b_errs[0]})
                elif key in end_map:
                    j = end_map[key]
                    markers.append({"id": j["id"], "beam_id": bid, "slot": slot, "beams": j["beams"],
                                    "point": pt, "status": "green", "kind": j["kind"],
                                    "connector": j["connector"], "angle": j.get("angle")})
                elif key in edge_map:
                    e = edge_map[key]
                    markers.append({"id": e["id"], "beam_id": bid, "slot": slot, "beams": [bid],
                                    "point": pt, "status": "green", "kind": "wall_edge",
                                    "connector": e["connector"], "edge": e["edge"]})
                else:
                    markers.append({"id": "free:%s:%s" % key, "beam_id": bid, "slot": slot,
                                    "beams": [bid], "point": pt, "status": "blue", "kind": "free_end"})
        for lap in half_laps:
            markers.append({"id": lap["id"], "beams": lap["beams"], "point": lap["point"],
                            "status": "green", "kind": "half_lap", "connector": lap["connector"],
                            "angle": lap.get("angle")})
        for idx, inv in enumerate(extra_bad):
            markers.append({"id": "bad:x:%d" % idx, "beams": inv.get("beams") or [],
                            "point": inv["point"], "status": "red", "kind": "invalid",
                            "reason": inv.get("reason"), "angle": inv.get("angle")})
        return markers
