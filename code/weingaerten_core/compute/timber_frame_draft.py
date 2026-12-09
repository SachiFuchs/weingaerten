"""Evaluates a wall's stored timber_frame_draft into a validated preview with 2D cells and 3D solids."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..geometry.polygon import Polygon
from ..geometry.timber_frame import AREA_EPS, TimberFrame
from ..geometry.timber_frame_joints import TimberFrameJoints, VALID_CONNECTORS
from ..geometry.vector2d import Point, Vector2D
from .timber_frame_edges import TimberFrameEdges
from .timber_frame_solids import TimberFrameSolids
from .wall_data import WallData

logger = logging.getLogger(__name__)

VALID_CUTS = ("square", "flush", "miter", "bevel")


class TimberFrameDraft:
    """Validates and computes a wall's `timber_frame_draft` (beams, joints, infill cells and 3D preview)."""

    def __init__(self, model: Dict[str, Any]) -> None:
        """Args:
            model: loaded model containing `elements`.
        """
        self._elements = model.get("elements") or {}

    def evaluate(self, wall: WallData, z0: float,
                 storey_walls: Optional[Sequence[WallData]] = None) -> Optional[Dict[str, Any]]:
        """Evaluate `wall.timber_frame_draft` and return the preview dict, or None if no draft exists."""
        draft = wall.timber_frame_draft
        if not isinstance(draft, dict):
            return None
        issues: List[str] = []
        layers = wall.info["layers"]
        layer_idx = draft.get("layer")
        if not isinstance(layer_idx, int) or isinstance(layer_idx, bool) or not (0 <= layer_idx < len(layers)):
            issues.append("Kernschicht-Index ungültig: %r" % (layer_idx,))
            return self._error_preview(draft, issues)
        core = layers[layer_idx]
        layer_offset, layer_thickness = float(core["offset"]), float(core["thickness"])
        default_mat = draft.get("default_material")
        if not isinstance(default_mat, str) or default_mat not in self._elements:
            issues.append("Standard-Gefachmaterial unbekannt: %r" % (default_mat,))
        connectors = self._parse_connectors(draft.get("connectors"), issues)

        u_min, u_max = self._core_u_range(wall)
        profile = wall.profile(u_min, u_max)
        wall_parts = TimberFrame.split_wall_convex(u_min, u_max, profile)
        opening_rects = self._opening_rects(wall)
        corner_rects = TimberFrameEdges.corner_join_rects(wall, storey_walls, u_min, u_max)
        beams = self._parse_beams(draft.get("beams") or [], layer_thickness, issues)
        analysis = TimberFrameJoints.analyze(beams, connectors)
        issues.extend(analysis["issues"])
        beams = analysis["beams"]
        beam_errors = self._check_beam_bounds(beams, wall_parts, opening_rects, corner_rects, issues)
        edges = TimberFrameEdges.wall_edges(u_min, u_max, profile, corner_rects)
        edge_joints = TimberFrameEdges.detect_edge_connections(beams, edges, connectors)
        all_joints = list(analysis["joints"]) + edge_joints
        markers = TimberFrameEdges.build_markers(
            beams, analysis["joints"], analysis["half_laps"], analysis["invalid_points"], edge_joints, beam_errors)
        cells = self._build_cells(wall_parts, opening_rects, beams, draft.get("infill") or [], default_mat, issues)

        visible_first, visible_last = bool(draft.get("visible_first")), bool(draft.get("visible_last"))
        valid = len(issues) == 0
        solids = (TimberFrameSolids.build(wall, z0, layer_idx, visible_first, visible_last,
                                          beams, analysis["half_laps"], cells, analysis["joints"])
                  if valid else {"solid_parts": [], "material_volumes": {},
                                 "material_areas": {"first": {}, "last": {}}, "replaced_layers": []})
        return {
            "valid": valid, "layer": layer_idx, "layer_offset": layer_offset, "layer_thickness": layer_thickness,
            "visible_first": visible_first, "visible_last": visible_last,
            "beams": [self._beam_summary(b) for b in beams], "joints": all_joints,
            "half_laps": [{"id": h["id"], "beams": h["beams"], "connector": h["connector"], "angle": h["angle"],
                           "point": h["point"], "polygon": [[p[0], p[1]] for p in h["polygon"]]} for h in analysis["half_laps"]],
            "markers": markers,
            "cells": [{"id": c["id"], "material": c["material"], "area": c["area"], "center": list(c["center"]),
                       "polygons": [[[p[0], p[1]] for p in poly] for poly in c["pieces"]]} for c in cells],
            "issues": issues, "solid_parts": solids["solid_parts"], "material_volumes": solids["material_volumes"],
            "material_areas": solids["material_areas"], "replaced_layers": solids["replaced_layers"],
        }

    @staticmethod
    def _error_preview(draft: Dict[str, Any], issues: List[str]) -> Dict[str, Any]:
        return {"valid": False, "layer": draft.get("layer"), "layer_offset": 0.0, "layer_thickness": 0.0,
                "visible_first": bool(draft.get("visible_first")), "visible_last": bool(draft.get("visible_last")),
                "beams": [], "joints": [], "half_laps": [], "markers": [], "cells": [], "issues": issues,
                "solid_parts": [], "material_volumes": {}, "material_areas": {"first": {}, "last": {}},
                "replaced_layers": []}

    @staticmethod
    def _parse_connectors(raw: Any, issues: List[str]) -> Dict[str, str]:
        if raw is None:
            return {}
        if not isinstance(raw, dict):
            issues.append("Verbindungstypen (connectors) müssen ein Objekt sein")
            return {}
        out: Dict[str, str] = {}
        for key, val in raw.items():
            if not isinstance(key, str) or val not in VALID_CONNECTORS:
                issues.append("Ungültiger Verbindungstyp für %r: %r" % (key, val))
                continue
            out[key] = val
        return out

    @staticmethod
    def _core_u_range(wall: WallData) -> Tuple[float, float]:
        r0, r1 = wall.u_ranges[0.0], wall.u_ranges[wall.thickness]
        return (min(r0[0], r0[1], r1[0], r1[1]), max(r0[0], r0[1], r1[0], r1[1]))

    @staticmethod
    def _opening_rects(wall: WallData) -> List[Tuple[str, List[Point]]]:
        rects: List[Tuple[str, List[Point]]] = []
        for op in wall.openings:
            poly = TimberFrame.rect_polygon(op.u0, op.u1, op.z_bottom, op.z_top)
            if poly:
                rects.append((op.id, poly))
        return rects

    def _parse_beams(self, raw_beams: List[Any], layer_thickness: float,
                     issues: List[str]) -> List[Dict[str, Any]]:
        beams: List[Dict[str, Any]] = []
        seen_ids = set()
        for raw in raw_beams:
            if not isinstance(raw, dict):
                continue
            bid = str(raw.get("id") or "")
            if not bid or bid in seen_ids:
                issues.append("Balken-ID fehlt oder doppelt: %r" % (bid,))
                continue
            seen_ids.add(bid)
            beam = self._validate_beam(raw, bid, layer_thickness, issues)
            if beam is not None:
                beams.append(beam)
        return beams

    def _validate_beam(self, raw: Dict[str, Any], bid: str, layer_thickness: float,
                       issues: List[str]) -> Optional[Dict[str, Any]]:
        mat_ref = raw.get("material")
        mat = self._elements.get(mat_ref) if isinstance(mat_ref, str) else None
        if mat is None:
            issues.append("Balken %s: Material unbekannt (%r)" % (bid, mat_ref))
            return None
        stock = mat.get("timber_stock")
        if not isinstance(stock, dict) or any((stock.get(k) or 0) <= 0 for k in ("width", "height", "length")):
            issues.append("Balken %s: Material %s hat keine gültigen Balkenmaße (timber_stock)" % (bid, mat_ref))
            return None
        start = (float(raw["start"][0]), float(raw["start"][1]))
        end = (float(raw["end"][0]), float(raw["end"][1]))
        delta = Vector2D.sub(end, start)
        length = Vector2D.length(delta)
        if length <= 1e-4:
            issues.append("Balken %s hat Länge 0" % bid)
            return None
        rotated = bool(raw.get("rotated"))
        width = float(stock["height"] if rotated else stock["width"])
        depth = float(stock["width"] if rotated else stock["height"])
        if length > float(stock["length"]) + 1e-4:
            issues.append("Balken %s überschreitet Lieferlänge (%.2f m > %.2f m)" % (bid, length, stock["length"]))
        if depth > layer_thickness + 1e-4:
            issues.append("Balken %s ist tiefer als die Kernschicht (%.1f cm > %.1f cm)"
                          % (bid, depth * 100.0, layer_thickness * 100.0))
        start_cut, end_cut = raw.get("start_cut"), raw.get("end_cut")
        for label, cut in (("Start", start_cut), ("Ende", end_cut)):
            self._check_cut(bid, label, cut, issues)
        poly = TimberFrame.beam_polygon(start, end, width, start_cut, end_cut)
        if not poly:
            issues.append("Balken %s hat ungültige Geometrie" % bid)
            return None
        return {"id": bid, "material": mat_ref, "start": start, "end": end, "length": length,
                "dir": (delta[0] / length, delta[1] / length), "width": width, "depth": depth,
                "rotated": rotated, "start_cut": start_cut, "end_cut": end_cut, "poly": poly}

    @staticmethod
    def _check_beam_bounds(beams: Sequence[Dict[str, Any]], wall_parts: Sequence[List[Point]],
                           opening_rects: Sequence[Tuple[str, List[Point]]],
                           corner_rects: Sequence[Tuple[str, List[Point], Tuple[float, float, float, float]]],
                           issues: List[str]) -> Dict[str, List[str]]:
        beam_errors: Dict[str, List[str]] = {}
        for beam in beams:
            bid, poly = beam["id"], beam["poly"]
            clipped = TimberFrame.clip_to_parts(poly, wall_parts)
            inside_area = sum(TimberFrame.area(p) for p in clipped)
            if TimberFrame.area(poly) - inside_area > 1e-4:
                msg = "Balken %s ragt über Wand oder Dachprofil hinaus" % bid
                issues.append(msg)
                beam_errors.setdefault(bid, []).append(msg)
            for oid, op_poly in opening_rects:
                if TimberFrame.area(Polygon.clip(poly, op_poly)) > 1e-4:
                    msg = "Balken %s kollidiert mit Öffnung %s" % (bid, oid)
                    issues.append(msg)
                    beam_errors.setdefault(bid, []).append(msg)
            for cname, cpoly, _ in corner_rects:
                if TimberFrame.area(Polygon.clip(poly, cpoly)) > 1e-4:
                    msg = "Balken %s liegt im Eck-/Anschlussbereich von %s" % (bid, cname)
                    issues.append(msg)
                    beam_errors.setdefault(bid, []).append(msg)
        return beam_errors

    @staticmethod
    def _check_cut(bid: str, label: str, cut: Any, issues: List[str]) -> None:
        if cut is None:
            return
        if not isinstance(cut, dict) or cut.get("kind") not in VALID_CUTS:
            issues.append("Balken %s (%s): ungültiger Schnitt" % (bid, label))
            return
        if cut["kind"] == "bevel":
            angle = cut.get("angle")
            if isinstance(angle, bool) or not isinstance(angle, (int, float)) or not (-60.0 <= angle <= 60.0):
                issues.append("Balken %s (%s): Gehrungswinkel ungültig" % (bid, label))

    def _build_cells(self, wall_parts: List[List[Point]], opening_rects: List[Tuple[str, List[Point]]],
                     beams: List[Dict[str, Any]], raw_infill: List[Any], default_mat: Any,
                     issues: List[str]) -> List[Dict[str, Any]]:
        pieces = [list(p) for p in wall_parts]
        for _, op_poly in opening_rects:
            pieces = TimberFrame.subtract_convex(pieces, op_poly)
        for beam in beams:
            pieces = TimberFrame.subtract_convex(pieces, beam["poly"])
        groups = TimberFrame.group_connected(pieces)
        cells: List[Dict[str, Any]] = []
        for idx, group in enumerate(groups):
            area = sum(TimberFrame.area(p) for p in group)
            if area <= AREA_EPS:
                continue
            cu = sum(TimberFrame.centroid(p)[0] * TimberFrame.area(p) for p in group) / area
            cz = sum(TimberFrame.centroid(p)[1] * TimberFrame.area(p) for p in group) / area
            cells.append({"id": "cell-%d" % (idx + 1), "material": default_mat, "area": area,
                          "center": (cu, cz), "pieces": group, "assigned": False})
        for entry in raw_infill:
            if not isinstance(entry, dict):
                continue
            mat_ref = entry.get("material")
            if not isinstance(mat_ref, str) or mat_ref not in self._elements:
                issues.append("Gefachmaterial unbekannt: %r" % (mat_ref,))
                continue
            pt = (float(entry["point"][0]), float(entry["point"][1]))
            matches = [c for c in cells if any(Polygon.contains_or_touches(pt, p, 1e-5) for p in c["pieces"])]
            if len(matches) == 0:
                issues.append("Gefach-Punkt [%.2f, %.2f] liegt nicht in einem gültigen Gefach" % pt)
            elif len(matches) > 1 or matches[0]["assigned"]:
                issues.append("Mehrdeutige Gefachzuweisung bei [%.2f, %.2f]" % pt)
            else:
                matches[0]["material"] = mat_ref
                matches[0]["assigned"] = True
        return cells

    @staticmethod
    def _beam_summary(beam: Dict[str, Any]) -> Dict[str, Any]:
        return {"id": beam["id"], "material": beam["material"], "start": list(beam["start"]),
                "end": list(beam["end"]), "length": beam["length"], "width": beam["width"],
                "depth": beam["depth"], "rotated": beam["rotated"],
                "start_cut": beam["start_cut"], "end_cut": beam["end_cut"],
                "polygon": [[p[0], p[1]] for p in beam["poly"]]}
