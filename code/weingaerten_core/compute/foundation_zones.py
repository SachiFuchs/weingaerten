"""Parses and computes foundation site data, zones and footings (KG 320)."""
import logging
from typing import Any, Dict, List, Optional, Tuple

from ..constants import ID_RE
from ..geometry.polygon import Polygon
from ..json_values import JsonValues
from ..model.issue_log import IssueLog
from .assembly_info import AssemblyInfo

logger = logging.getLogger(__name__)

VALID_ZONE_KINDS = ("basement_slab", "base_slab", "strip_with_slab", "crawl_space", "terrace_slab", "transition")
VALID_FOOTING_KINDS = ("strip", "pad", "frost_apron")
VALID_VERIFICATIONS = ("assumed", "plan_only", "probed", "engineered")
VALID_WATER_CLASSES = ("W1-E", "W2.1-E", "W2.2-E", "W3-E", "W4-E", "unknown")
VALID_RADON_ZONES = ("none", "elevated", "precaution_area")
R_SI_FLOOR = 0.17


class FoundationZones:
    """Builds normalized `site`, `zones` and `footings` entries for `model["foundation"]`."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        """Args:
            model: loaded model containing catalog elements.
            issues: receives validation errors and warnings.
        """
        self._model = model
        self._issues = issues

    def build_site(self, raw: Any) -> Dict[str, Any]:
        """Return normalized site parameters with safe defaults."""
        src = raw if isinstance(raw, dict) else {}
        gok = float(src["gok"]) if JsonValues.is_number(src.get("gok")) else -0.15
        frost = float(src["frost_depth"]) if JsonValues.is_number(src.get("frost_depth")) else 1.0
        water = src.get("water_class") if src.get("water_class") in VALID_WATER_CLASSES else "unknown"
        radon = src.get("radon_zone") if src.get("radon_zone") in VALID_RADON_ZONES else "none"
        raw_sides = src.get("gok_sides") if isinstance(src.get("gok_sides"), dict) else {}
        sides = {k: (float(raw_sides[k]) if JsonValues.is_number(raw_sides.get(k)) else gok)
                 for k in ("north", "east", "south", "west")}
        dwl = float(src["design_water_level"]) if JsonValues.is_number(src.get("design_water_level")) else None
        bfl = float(src["backflow_level"]) if JsonValues.is_number(src.get("backflow_level")) else None
        return {
            "soil_type": str(src.get("soil_type") or ""), "frost_depth": frost, "water_class": water,
            "design_water_level": dwl, "gok": gok, "gok_sides": sides, "backflow_level": bfl,
            "radon_zone": radon, "geotechnical_report": bool(src.get("geotechnical_report", False)),
            "note": str(src.get("note") or ""),
        }

    def build_zones(self, raw_zones: Any) -> List[Dict[str, Any]]:
        """Validate and compute all foundation zones."""
        if not isinstance(raw_zones, list):
            return []
        result, seen = [], set()
        for idx, raw in enumerate(raw_zones):
            zone = self._build_one_zone("house.foundation.zones.%d" % idx, raw, seen)
            if zone is not None:
                result.append(zone)
        return result

    def build_footings(self, raw_footings: Any) -> List[Dict[str, Any]]:
        """Validate and compute all strip, pad and frost-apron footings."""
        if not isinstance(raw_footings, list):
            return []
        result, seen = [], set()
        for idx, raw in enumerate(raw_footings):
            footing = self._build_one_footing("house.foundation.footings.%d" % idx, raw, seen)
            if footing is not None:
                result.append(footing)
        return result

    def _build_one_zone(self, where: str, raw: Any, seen: set) -> Optional[Dict[str, Any]]:
        if not isinstance(raw, dict):
            self._issues.error(where, "Gründungszone muss ein Objekt sein")
            return None
        zid, kind = raw.get("id"), raw.get("kind")
        if not isinstance(zid, str) or not ID_RE.match(zid) or zid in seen:
            self._issues.error(where, "Zonen-ID ungültig oder doppelt: %r" % (zid,))
            return None
        seen.add(zid)
        if kind not in VALID_ZONE_KINDS:
            self._issues.error(where, "unbekannte Zonenart: %r" % (kind,))
            return None
        polygon = self._parse_polygon(where, raw)
        if polygon is None or not JsonValues.is_number(raw.get("z_top")):
            if polygon is not None:
                self._issues.error(where, "z_top fehlt oder ungültig")
            return None
        z_top = float(raw["z_top"])
        cutouts, cutout_rects = self._parse_cutouts(where, raw.get("cutouts"))
        area = max(0.0, abs(Polygon.signed_area(polygon)) - sum(
            abs(Polygon.signed_area(Polygon.clip(polygon, c))) for c in cutouts))
        layers = self._zone_layers(where, raw, z_top, area)
        if layers is None:
            return None
        thickness = sum(l["thickness"] for l in layers)
        xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
        ver = raw.get("verification") if raw.get("verification") in VALID_VERIFICATIONS else "assumed"
        wp = raw.get("waterproofing") if isinstance(raw.get("waterproofing"), dict) else {}
        out: Dict[str, Any] = {
            "id": zid, "name": str(raw.get("name") or zid), "kind": kind, "verification": ver,
            "build_phase": str(raw.get("build_phase") or ""),
            "polygon": [list(p) for p in polygon],
            "rect": [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)],
            "area": area, "z_top": z_top, "z_bottom": z_top - thickness, "thickness": thickness,
            "assembly": raw.get("assembly"), "layers": layers,
            "volume": sum(l["volume"] for l in layers), "u_value": self._u_value(layers),
            "waterproofing": {"present": bool(wp.get("present", False)), "kind": str(wp.get("kind") or ""),
                              "note": str(wp.get("note") or "")},
            "storey_floor_ref": raw.get("storey_floor_ref") if isinstance(raw.get("storey_floor_ref"), dict) else None,
            "note": str(raw.get("note") or ""),
        }
        if cutouts:
            out["cutouts"], out["cutout_rects"] = [[list(p) for p in c] for c in cutouts], cutout_rects
        return out

    def _zone_layers(self, where: str, raw: Dict[str, Any], z_top: float, area: float) -> Optional[List[Dict[str, Any]]]:
        raw_layers = raw.get("layers")
        if isinstance(raw_layers, list) and raw_layers:
            return self._layers_from_list(where, raw_layers, z_top, area)
        asm_ref = raw.get("assembly")
        if isinstance(asm_ref, str) and asm_ref:
            if asm_ref not in self._model["elements"]:
                self._issues.error(where, "unbekannter Aufbau: %s" % asm_ref)
                return None
            info = AssemblyInfo.of(self._model, asm_ref)
            return self._layers_from_specs(info["layers"], z_top, area) if info else None
        self._issues.error(where, "Zone benötigt assembly oder layers")
        return None

    def _layers_from_list(self, where: str, items: List[Any], z_top: float, area: float) -> Optional[List[Dict[str, Any]]]:
        specs, offset = [], 0.0
        for idx, item in enumerate(items):
            loc = "%s.layers.%d" % (where, idx)
            if not isinstance(item, dict):
                self._issues.error(loc, "Schicht muss ein Objekt sein")
                return None
            mat_ref, thick = item.get("material"), item.get("thickness")
            if not isinstance(mat_ref, str) or mat_ref not in self._model["elements"]:
                self._issues.error(loc, "unbekanntes Material: %s" % mat_ref)
                return None
            if not (JsonValues.is_number(thick) and float(thick) > 0):
                self._issues.error(loc, "Schichtdicke muss > 0 sein")
                return None
            t = float(thick)
            specs.append({"material": mat_ref, "thickness": t, "offset": offset, "role": item.get("role")})
            offset += t
        return self._layers_from_specs(specs, z_top, area)

    def _layers_from_specs(self, specs: List[Dict[str, Any]], z_top: float, area: float) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for layer in specs:
            mat = self._model["elements"].get(layer["material"], {})
            thick, off = float(layer["thickness"]), float(layer["offset"])
            entry: Dict[str, Any] = {
                "material": layer["material"], "z0": z_top - off - thick, "z1": z_top - off,
                "thickness": thick, "volume": area * thick,
                "color": (mat.get("appearance") or {}).get("color"), "conductivity": mat.get("conductivity"),
            }
            if layer.get("role"):
                entry["role"] = layer["role"]
            out.append(entry)
        return out

    def _build_one_footing(self, where: str, raw: Any, seen: set) -> Optional[Dict[str, Any]]:
        if not isinstance(raw, dict):
            self._issues.error(where, "Fundament muss ein Objekt sein")
            return None
        fid, kind, mat_ref = raw.get("id"), raw.get("kind"), raw.get("material")
        if not isinstance(fid, str) or not ID_RE.match(fid) or fid in seen:
            self._issues.error(where, "Fundament-ID ungültig oder doppelt: %r" % (fid,))
            return None
        seen.add(fid)
        if kind not in VALID_FOOTING_KINDS:
            self._issues.error(where, "unbekannte Fundamentart: %r" % (kind,))
            return None
        if not isinstance(mat_ref, str) or mat_ref not in self._model["elements"]:
            self._issues.error(where, "unbekanntes Material: %s" % mat_ref)
            return None
        polygon = self._parse_polygon(where, raw)
        if polygon is None:
            return None
        if not (JsonValues.is_number(raw.get("z_top")) and JsonValues.is_number(raw.get("z_bottom"))):
            self._issues.error(where, "z_top und z_bottom müssen Zahlen sein")
            return None
        z_top, z_bottom = float(raw["z_top"]), float(raw["z_bottom"])
        if z_bottom >= z_top:
            self._issues.error(where, "z_bottom muss unter z_top liegen")
            return None
        area, height = abs(Polygon.signed_area(polygon)), z_top - z_bottom
        xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        mat = self._model["elements"].get(mat_ref, {})
        ver = raw.get("verification") if raw.get("verification") in VALID_VERIFICATIONS else "assumed"
        return {
            "id": fid, "name": str(raw.get("name") or fid), "kind": kind, "verification": ver,
            "material": mat_ref, "color": (mat.get("appearance") or {}).get("color"),
            "polygon": [list(p) for p in polygon], "rect": [min(xs), min(ys), w, h],
            "width": min(w, h), "length": max(w, h), "height": height,
            "area": area, "z_top": z_top, "z_bottom": z_bottom, "volume": area * height,
            "note": str(raw.get("note") or ""),
        }

    def _parse_polygon(self, where: str, raw: Dict[str, Any]) -> Optional[List[Tuple[float, float]]]:
        rect = raw.get("rect")
        if isinstance(rect, list) and len(rect) == 4 and all(JsonValues.is_number(v) for v in rect) \
                and rect[2] > 0 and rect[3] > 0:
            x, y, w, h = map(float, rect)
            return Polygon.counter_clockwise([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
        poly = raw.get("polygon")
        if isinstance(poly, list) and len(poly) >= 3 and all(
                isinstance(p, list) and len(p) == 2 and all(JsonValues.is_number(v) for v in p) for p in poly):
            pts = [(float(p[0]), float(p[1])) for p in poly]
            if abs(Polygon.signed_area(pts)) > 1e-6:
                return Polygon.counter_clockwise(pts)
        self._issues.error(where, "gültiges rect oder polygon fehlt")
        return None

    def _parse_cutouts(self, where: str, raw_cutouts: Any) -> Tuple[List[List[Tuple[float, float]]], List[List[float]]]:
        polygons, rects = [], []
        for idx, rect in enumerate(raw_cutouts or []):
            if not (isinstance(rect, list) and len(rect) == 4 and all(JsonValues.is_number(v) for v in rect)
                    and rect[2] > 0 and rect[3] > 0):
                self._issues.error("%s.cutouts.%d" % (where, idx), "Aussparung ungültig")
                continue
            x, y, w, h = map(float, rect)
            polygons.append(Polygon.counter_clockwise([(x, y), (x + w, y), (x + w, y + h), (x, y + h)]))
            rects.append([x, y, w, h])
        return polygons, rects

    @staticmethod
    def _u_value(layers: List[Dict[str, Any]]) -> Optional[float]:
        # simplified U-value estimate against earth (R_si = 0.17, R_se = 0); skips layers without conductivity
        r_sum, has_data = 0.0, False
        for layer in layers:
            lam = layer.get("conductivity")
            if JsonValues.is_number(lam) and float(lam) > 0:
                r_sum += float(layer["thickness"]) / float(lam)
                has_data = True
        return round(1.0 / (R_SI_FLOOR + r_sum), 3) if has_data else None
