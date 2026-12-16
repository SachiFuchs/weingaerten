"""Ceiling joists computation: legacy auto-generation and explicit individual beams."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..constants import ID_RE
from ..geometry.ortho_polygon import OrthoPolygon, Rect
from ..geometry.polygon import Polygon
from ..geometry.rect_ops import AREA_TOL, RectOps
from ..json_values import JsonValues
from ..model.issue_log import IssueLog
from .ceiling_contacts import CONTACT_TOL, CeilingContacts

logger = logging.getLogger(__name__)


class CeilingJoists:
    """Builds the `joists` block of a ceiling (either legacy auto-layout or explicit beams)."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        self._model = model
        self._issues = issues

    def build(
        self,
        where: str,
        raw_joists: Any,
        polygon: List[Tuple[float, float]],
        outline_rects: Sequence[Rect],
        level: float,
        areas: Sequence[Dict[str, Any]],
        hole_rects: Sequence[Rect],
        concrete_areas: Sequence[Dict[str, Any]],
        girders: Sequence[Dict[str, Any]],
        wall_map: Dict[str, Dict[str, Any]],
        girder_map: Dict[str, Dict[str, Any]],
    ) -> Tuple[Optional[Dict[str, Any]], bool]:
        """Compute joists; return `(joists_dict_or_none, is_invalid)`."""
        if raw_joists is None:
            return None, False
        if not isinstance(raw_joists, dict):
            self._issues.error(where + ".joists", "joists muss ein Objekt sein")
            return None, True
        mat_ref = raw_joists.get("material")
        if mat_ref not in self._model["elements"]:
            self._issues.error(where + ".joists", "unbekannt: %s" % mat_ref)
            return None, True
        if not all(JsonValues.is_number(raw_joists.get(k)) and float(raw_joists[k]) > 0
                   for k in ("width", "height", "spacing")):
            self._issues.error(where + ".joists", "Balkenmaße ungültig")
            return None, True
        direction = raw_joists.get("direction")
        if direction not in ("west_east", "south_north"):
            self._issues.error(where + ".joists", "Balkenrichtung ungültig: %r" % (direction,))
            return None, True
        if "beams" not in raw_joists:
            return self._build_legacy(where, raw_joists, polygon, level, hole_rects), False
        return self._build_explicit(
            where, raw_joists, outline_rects, level, areas, hole_rects,
            concrete_areas, girders, wall_map, girder_map,
        )

    def _build_legacy(
        self,
        where: str,
        joists: Dict[str, Any],
        polygon: List[Tuple[float, float]],
        level: float,
        cutout_rects: Sequence[Rect],
    ) -> Dict[str, Any]:
        width, beam_height, spacing = float(joists["width"]), float(joists["height"]), float(joists["spacing"])
        west_east = joists.get("direction") == "west_east"
        xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
        low, high = (min(ys), max(ys)) if west_east else (min(xs), max(xs))
        span = high - low
        count = max(1, int(round(span / spacing)))
        beams = []
        for i in range(count):
            center = low + (i + 0.5) * span / count
            a0, a1 = center - width / 2, center + width / 2
            strip = ([(min(xs), a0), (max(xs), a0), (max(xs), a1), (min(xs), a1)] if west_east
                     else [(a0, min(ys)), (a1, min(ys)), (a1, max(ys)), (a0, max(ys))])
            clipped = Polygon.clip(polygon, Polygon.counter_clockwise(strip))
            beam_area = abs(Polygon.signed_area(clipped)) if len(clipped) >= 3 else 0.0
            if beam_area < 1e-9:
                continue
            beams.append({"polygon": [list(p) for p in clipped], "center": center, "material": joists["material"],
                          "width": width, "height": beam_height, "z0": level, "z1": level + beam_height,
                          "length": beam_area / width, "volume": beam_area * beam_height})
        if cutout_rects and any(OrthoPolygon.polygon_overlap([tuple(p) for p in b["polygon"]], cutout_rects) > AREA_TOL
                                for b in beams):
            self._issues.warning(where, "Deckenbalken in Aussparung – Wechsel nötig")
        return {"material": joists["material"], "width": width, "height": beam_height, "spacing": spacing,
                "spacing_actual": span / count, "direction": joists.get("direction"),
                "estimated": bool(joists.get("estimated")), "explicit": False, "z0": level, "z1": level + beam_height,
                "count": len(beams), "length": sum(b["length"] for b in beams),
                "volume": sum(b["volume"] for b in beams), "beams": beams}

    def _build_explicit(
        self,
        where: str,
        joists: Dict[str, Any],
        outline_rects: Sequence[Rect],
        level: float,
        areas: Sequence[Dict[str, Any]],
        hole_rects: Sequence[Rect],
        concrete_areas: Sequence[Dict[str, Any]],
        girders: Sequence[Dict[str, Any]],
        wall_map: Dict[str, Dict[str, Any]],
        girder_map: Dict[str, Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], bool]:
        raw_beams = joists.get("beams")
        if not isinstance(raw_beams, list):
            self._issues.error(where + ".joists.beams", "beams muss eine Liste sein")
            return self._empty_joists(joists, level), True
        area_by_beam, dup_err = self._map_beam_areas(where, areas)
        invalid = dup_err
        seen_ids = set()
        beams_out: List[Dict[str, Any]] = []
        for idx, item in enumerate(raw_beams):
            loc = "%s.joists.beams.%d" % (where, idx)
            built = self._parse_beam(
                loc, item, seen_ids, outline_rects, level, area_by_beam,
                hole_rects, concrete_areas, girders, wall_map, girder_map,
            )
            if built is None:
                invalid = True
            else:
                beams_out.append(built)
        beam_ids = {b["id"] for b in beams_out}
        for area in areas:
            for bid in area.get("beams") or []:
                if bid not in beam_ids:
                    self._issues.error(where + ".areas", "Bereich '%s' verweist auf unbekannten Balken '%s'" % (area["id"], bid))
                    invalid = True
        z0 = min((b["z0"] for b in beams_out), default=level)
        z1 = max((b["z1"] for b in beams_out), default=level + float(joists["height"]))
        return {"material": joists["material"], "width": float(joists["width"]), "height": float(joists["height"]),
                "spacing": float(joists["spacing"]), "spacing_actual": float(joists["spacing"]),
                "direction": joists.get("direction"), "estimated": bool(joists.get("estimated")), "explicit": True,
                "z0": z0, "z1": z1, "count": len(beams_out), "length": sum(b["length"] for b in beams_out),
                "volume": sum(b["volume"] for b in beams_out), "beams": beams_out}, invalid

    def _map_beam_areas(self, where: str, areas: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], bool]:
        mapping: Dict[str, Dict[str, Any]] = {}
        invalid = False
        for area in areas:
            for bid in area.get("beams") or []:
                if bid in mapping:
                    self._issues.error(where + ".areas", "Balken '%s' ist mehreren Bereichen zugeordnet" % bid)
                    invalid = True
                else:
                    mapping[bid] = area
        return mapping, invalid

    def _parse_beam(
        self,
        loc: str,
        item: Any,
        seen_ids: set,
        outline_rects: Sequence[Rect],
        level: float,
        area_by_beam: Dict[str, Dict[str, Any]],
        hole_rects: Sequence[Rect],
        concrete_areas: Sequence[Dict[str, Any]],
        girders: Sequence[Dict[str, Any]],
        wall_map: Dict[str, Dict[str, Any]],
        girder_map: Dict[str, Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        if not isinstance(item, dict):
            self._issues.error(loc, "Balken muss ein Objekt sein")
            return None
        bid = item.get("id")
        if not isinstance(bid, str) or not ID_RE.match(bid) or bid in seen_ids:
            self._issues.error(loc, "Balken-ID ungültig oder doppelt: %r" % (bid,))
            return None
        seen_ids.add(bid)
        rect, err = RectOps.rect_from_polygon(item.get("polygon"))
        if err or rect is None:
            self._issues.error(loc, "Balkenpolygon ungültig: %s" % err)
            return None
        if not RectOps.rect_inside_rects(rect, outline_rects):
            self._issues.error(loc, "Balken '%s' liegt außerhalb des Deckenumrisses" % bid)
            return None
        mat_ref = item.get("material")
        if not isinstance(mat_ref, str) or mat_ref not in self._model["elements"]:
            self._issues.error(loc, "unbekanntes Balkenmaterial: %s" % mat_ref)
            return None
        w_val, h_val = item.get("width"), item.get("height")
        if not (JsonValues.is_number(w_val) and float(w_val) > 0 and JsonValues.is_number(h_val) and float(h_val) > 0):
            self._issues.error(loc, "Balken '%s': Breite oder Höhe ungültig" % bid)
            return None
        z_off = item.get("z_offset", 0.0)
        if not JsonValues.is_number(z_off):
            self._issues.error(loc, "Balken '%s': z_offset ungültig" % bid)
            return None
        width, height, z_offset = float(w_val), float(h_val), float(z_off)
        z0, z1 = level + z_offset, level + z_offset + height
        area = area_by_beam.get(bid)
        if area is not None:
            if area["type"] != "wood":
                self._issues.error(loc, "Balken '%s' darf keinem Betonbereich zugeordnet sein" % bid)
                return None
            if abs(z0 - area["level"]) > CONTACT_TOL:
                self._issues.error(loc, "Balken '%s' liegt nicht auf Bezugshöhe des Bereichs '%s'" % (bid, area["id"]))
                return None
            if OrthoPolygon.overlap(rect, area["rect"]) <= AREA_TOL:
                self._issues.error(loc, "Balken '%s' überlappt Bereich '%s' nicht" % (bid, area["id"]))
                return None
        for hole in hole_rects:
            if OrthoPolygon.overlap(rect, hole) > AREA_TOL:
                self._issues.error(loc, "Balken '%s' schneidet Aussparung oder Schacht" % bid)
                return None
        for conc in concrete_areas:
            if OrthoPolygon.overlap_area([rect], conc["rects"]) > AREA_TOL:
                self._issues.error(loc, "Balken '%s' schneidet Betonbereich '%s'" % (bid, conc["id"]))
                return None
        for girder in girders:
            if z1 > girder["z0"] + 1e-6 and z0 < girder["z1"] - 1e-6:
                if OrthoPolygon.overlap(rect, girder["rect"]) > AREA_TOL:
                    self._issues.error(loc, "Balken '%s' überschneidet Unterzug '%s' räumlich" % (bid, girder["id"]))
                    return None
        c_errs, norm_sup, norm_free = CeilingContacts.validate_beam_ends(
            rect, width, z0, item.get("supports"), item.get("free_ends"), wall_map, girder_map, require_contacts=False
        )
        if c_errs:
            for msg in c_errs:
                self._issues.error(loc, "Balken '%s': %s" % (bid, msg))
            return None
        poly_area = RectOps.rect_area(rect)
        return {"id": bid, "polygon": RectOps.polygon_from_rect(rect), "rect": rect, "material": mat_ref,
                "width": width, "height": height, "z_offset": z_offset, "z0": z0, "z1": z1,
                "length": poly_area / width, "volume": poly_area * height, "estimated": bool(item.get("estimated")),
                "supports": norm_sup, "free_ends": norm_free, "area_id": area["id"] if area is not None else None}

    @staticmethod
    def _empty_joists(joists: Dict[str, Any], level: float) -> Dict[str, Any]:
        return {"material": joists["material"], "width": float(joists["width"]), "height": float(joists["height"]),
                "spacing": float(joists["spacing"]), "spacing_actual": float(joists["spacing"]),
                "direction": joists.get("direction"), "estimated": bool(joists.get("estimated")), "explicit": True,
                "z0": level, "z1": level + float(joists["height"]), "count": 0, "length": 0.0, "volume": 0.0, "beams": []}
