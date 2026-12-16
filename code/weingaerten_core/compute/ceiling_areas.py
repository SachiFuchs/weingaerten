"""Ceiling area partitioning, openings, base_structure and concrete_areas computation."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..constants import ID_RE
from ..geometry.ortho_polygon import OrthoPolygon, Rect
from ..geometry.rect_ops import AREA_TOL, RectOps
from ..json_values import JsonValues
from ..model.issue_log import IssueLog

logger = logging.getLogger(__name__)


class CeilingAreas:
    """Validates and partitions ceiling areas, openings, base_structure and concrete slabs."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        self._model = model
        self._issues = issues

    def parse_base_structure(self, where: str, raw: Any) -> Tuple[Optional[Dict[str, Any]], bool]:
        """Validate optional `base_structure` and return `(normalized_or_none, is_invalid)`."""
        if raw is None:
            return None, False
        if not isinstance(raw, dict):
            self._issues.error(where + ".base_structure", "base_structure muss ein Objekt sein")
            return None, True
        kind = raw.get("type")
        if kind not in ("existing", "wood", "concrete"):
            self._issues.error(where + ".base_structure", "unbekannter Typ: %r" % (kind,))
            return None, True
        if kind in ("existing", "wood"):
            if "material" in raw or "thickness" in raw:
                self._issues.error(where + ".base_structure", "%s darf keine Betonfelder enthalten" % kind)
                return None, True
            return {"type": kind}, False
        mat_ref = raw.get("material")
        thick = raw.get("thickness")
        if not self._is_concrete_material(mat_ref):
            self._issues.error(where + ".base_structure", "Betonmaterial ungültig: %s" % mat_ref)
            return None, True
        if not (JsonValues.is_number(thick) and float(thick) > 0):
            self._issues.error(where + ".base_structure", "Betondicke muss > 0 sein")
            return None, True
        return {"type": "concrete", "material": mat_ref, "thickness": float(thick)}, False

    def parse_areas(
        self,
        where: str,
        raw_areas: Any,
        outline_rects: Sequence[Rect],
        wall_segments: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]],
        storey_z0: float,
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """Validate `areas` against ceiling outline, pairwise overlap and wall coverage."""
        if raw_areas is None:
            return [], False
        if not isinstance(raw_areas, list):
            self._issues.error(where + ".areas", "areas muss eine Liste sein")
            return [], True
        parsed: List[Dict[str, Any]] = []
        seen_ids = set()
        invalid = False
        for idx, item in enumerate(raw_areas):
            loc = "%s.areas.%d" % (where, idx)
            area_obj = self._parse_one_area(loc, item, seen_ids, outline_rects, wall_segments, storey_z0, parsed)
            if area_obj is None:
                invalid = True
            else:
                parsed.append(area_obj)
        return parsed, invalid

    def _parse_one_area(
        self,
        loc: str,
        item: Any,
        seen_ids: set,
        outline_rects: Sequence[Rect],
        wall_segments: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]],
        storey_z0: float,
        existing: Sequence[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        if not isinstance(item, dict):
            self._issues.error(loc, "Bereich muss ein Objekt sein")
            return None
        aid = item.get("id")
        if not isinstance(aid, str) or not ID_RE.match(aid) or aid in seen_ids:
            self._issues.error(loc, "Bereichs-ID ungültig oder doppelt: %r" % (aid,))
            return None
        seen_ids.add(aid)
        rect, err = RectOps.rect_from_polygon(item.get("polygon"))
        if err or rect is None:
            self._issues.error(loc, "Bereichspolygon ungültig: %s" % err)
            return None
        if not RectOps.rect_inside_rects(rect, outline_rects):
            self._issues.error(loc, "Bereich '%s' liegt außerhalb des Deckenumrisses" % aid)
            return None
        for other in existing:
            if OrthoPolygon.overlap(rect, other["rect"]) > AREA_TOL:
                self._issues.error(loc, "Bereich '%s' überlappt Bereich '%s'" % (aid, other["id"]))
                return None
        corners = RectOps.polygon_from_rect(rect)
        for i in range(4):
            p0 = (corners[i][0], corners[i][1])
            p1 = (corners[(i + 1) % 4][0], corners[(i + 1) % 4][1])
            if not RectOps.edge_covered_by_segments(p0, p1, wall_segments, tol=0.001):
                self._issues.error(loc, "Bereich '%s' Kante %d liegt nicht lückenlos auf Wandflächen" % (aid, i + 1))
                return None
        kind = item.get("type")
        if kind not in ("wood", "concrete"):
            self._issues.error(loc, "Bereichstyp ungültig: %r" % (kind,))
            return None
        z_rel = item.get("z")
        spacing = item.get("spacing")
        orient = item.get("orientation")
        beams = item.get("beams")
        if not JsonValues.is_number(z_rel) or not (JsonValues.is_number(spacing) and float(spacing) > 0):
            self._issues.error(loc, "Bereich '%s': z oder spacing ungültig" % aid)
            return None
        if orient not in ("longitudinal", "transverse") or not isinstance(beams, list):
            self._issues.error(loc, "Bereich '%s': orientation oder beams ungültig" % aid)
            return None
        if not all(isinstance(b, str) and ID_RE.match(b) for b in beams):
            self._issues.error(loc, "Bereich '%s': ungültige Balken-ID in beams" % aid)
            return None
        concrete_out = None
        if kind == "concrete":
            conc = item.get("concrete")
            if beams or item.get("infill") is not None:
                self._issues.error(loc, "Betonbereich '%s' darf weder Balken noch Gefach enthalten" % aid)
                return None
            if not isinstance(conc, dict) or not self._is_concrete_material(conc.get("material")) \
                    or not (JsonValues.is_number(conc.get("thickness")) and float(conc["thickness"]) > 0):
                self._issues.error(loc, "Betonbereich '%s': Betonmaterial oder Dicke ungültig" % aid)
                return None
            concrete_out = {"material": conc["material"], "thickness": float(conc["thickness"])}
        else:
            if item.get("concrete") is not None:
                self._issues.error(loc, "Holzbereich '%s' darf kein concrete enthalten" % aid)
                return None
        return {"id": aid, "name": str(item.get("name") or aid), "polygon": corners, "rect": rect, "type": kind,
                "z": float(z_rel), "level": storey_z0 + float(z_rel), "beams": list(beams),
                "spacing": float(spacing), "orientation": orient, "concrete": concrete_out,
                "infill_source": item.get("infill")}

    def parse_openings(
        self,
        where: str,
        raw_openings: Any,
        outline_rects: Sequence[Rect],
        area_ids: set,
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """Validate `openings` (`{id, polygon, area?}`) and return `(openings_out, is_invalid)`."""
        if raw_openings is None:
            return [], False
        if not isinstance(raw_openings, list):
            self._issues.error(where + ".openings", "openings muss eine Liste sein")
            return [], True
        parsed: List[Dict[str, Any]] = []
        seen = set()
        invalid = False
        for idx, item in enumerate(raw_openings):
            loc = "%s.openings.%d" % (where, idx)
            if not isinstance(item, dict):
                self._issues.error(loc, "Aussparung muss ein Objekt sein")
                invalid = True
                continue
            oid = item.get("id")
            if not isinstance(oid, str) or not ID_RE.match(oid) or oid in seen:
                self._issues.error(loc, "Aussparungs-ID ungültig oder doppelt")
                invalid = True
                continue
            seen.add(oid)
            rect, err = RectOps.rect_from_polygon(item.get("polygon"))
            if err or rect is None:
                self._issues.error(loc, "Aussparungspolygon ungültig: %s" % err)
                invalid = True
                continue
            if not RectOps.rect_inside_rects(rect, outline_rects):
                self._issues.error(loc, "Aussparung '%s' liegt außerhalb des Deckenumrisses" % oid)
                invalid = True
                continue
            area_ref = item.get("area")
            if area_ref is not None and (not isinstance(area_ref, str) or area_ref not in area_ids):
                self._issues.error(loc, "Aussparung '%s' verweist auf unbekannten Bereich %r" % (oid, area_ref))
                invalid = True
                continue
            entry: Dict[str, Any] = {"id": oid, "polygon": RectOps.polygon_from_rect(rect),
                                     "rect": rect, "area_m2": RectOps.rect_area(rect)}
            if area_ref is not None:
                entry["area"] = area_ref
            parsed.append(entry)
        return parsed, invalid

    def partition(
        self,
        outline_rects: Sequence[Rect],
        areas: List[Dict[str, Any]],
        cutout_rects: Sequence[Rect],
        openings: Sequence[Dict[str, Any]],
        base_structure: Optional[Dict[str, Any]],
        ceiling_level: float,
    ) -> Dict[str, Any]:
        """Partition outline into net remainder and net areas, subtracting overlapping holes only once."""
        hole_rects = list(cutout_rects) + [o["rect"] for o in openings]
        area_rects = [a["rect"] for a in areas]
        rem_gross = RectOps.subtract_rects(outline_rects, area_rects)
        rem_net = RectOps.subtract_rects(rem_gross, hole_rects)
        concrete_areas: List[Dict[str, Any]] = []

        for area in areas:
            net_rects = RectOps.subtract_rects([area["rect"]], hole_rects)
            area["rects"] = net_rects
            area["area"] = RectOps.total_area(net_rects)
            if area["type"] == "concrete" and area["concrete"]:
                thick = area["concrete"]["thickness"]
                c_area = area["area"]
                concrete_areas.append({"id": area["id"], "name": area["name"], "rects": net_rects,
                                       "material": area["concrete"]["material"], "thickness": thick,
                                       "z0": area["level"], "z1": area["level"] + thick,
                                       "area": c_area, "volume": c_area * thick})

        if base_structure and base_structure.get("type") == "concrete" and rem_net:
            thick = float(base_structure["thickness"])
            c_area = RectOps.total_area(rem_net)
            concrete_areas.append({"id": "remainder", "name": "Bestand (Beton)", "rects": rem_net,
                                   "material": base_structure["material"], "thickness": thick,
                                   "z0": ceiling_level, "z1": ceiling_level + thick,
                                   "area": c_area, "volume": c_area * thick})

        area_remainder = RectOps.total_area(rem_net)
        area_net = area_remainder + sum(a["area"] for a in areas)
        return {"remainder_rects": rem_net, "area_net": area_net, "area_remainder": area_remainder,
                "concrete_areas": concrete_areas}

    def _is_concrete_material(self, mat_ref: Any) -> bool:
        if not isinstance(mat_ref, str):
            return False
        mat = self._model["elements"].get(mat_ref)
        return isinstance(mat, dict) and mat.get("category") == "Beton"
