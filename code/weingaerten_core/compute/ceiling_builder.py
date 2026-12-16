"""Ceilings of a storey: layers, areas, joists, girders, openings, infill and base structure."""
import copy
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..geometry.ortho_polygon import OrthoPolygon, Rect
from ..geometry.polygon import Polygon
from ..geometry.rect_ops import RectOps
from ..json_values import JsonValues
from ..model.issue_log import IssueLog
from .assembly_info import AssemblyInfo
from .ceiling_areas import CeilingAreas
from .ceiling_contacts import CeilingContacts
from .ceiling_girders import CeilingGirders
from .ceiling_infill import CeilingInfill
from .ceiling_joists import CeilingJoists
from .ceiling_layers import CeilingLayers

logger = logging.getLogger(__name__)


class CeilingBuilder:
    """Builds the `ceilings` answer of a storey."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        """Args:
            model: the loaded model (assemblies, materials).
            issues: receives ceiling errors and warnings.
        """
        self._model = model
        self._issues = issues
        self._areas = CeilingAreas(model, issues)
        self._girders = CeilingGirders(model, issues)
        self._joists = CeilingJoists(model, issues)
        self._infill = CeilingInfill(model, issues)
        self._layers = CeilingLayers(model, issues)

    def build(
        self,
        storey_ref: str,
        storey: Dict[str, Any],
        z0: float,
        height: float,
        ring: Optional[Dict[str, Any]],
        walls_out: Optional[Sequence[Dict[str, Any]]] = None,
        structure: Optional[Sequence[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """Return the computed ceilings for one storey."""
        result: List[Dict[str, Any]] = []
        wall_list = list(walls_out or [])
        struct_list = list(structure or [])
        for ceiling in storey.get("ceilings") or []:
            if not isinstance(ceiling, dict):
                continue
            built = self._ceiling(storey_ref, ceiling, z0, height, ring, wall_list, struct_list)
            if built is not None:
                result.append(built)
        return result

    def _ceiling(
        self,
        storey_ref: str,
        ceiling: Dict[str, Any],
        z0: float,
        height: float,
        ring: Optional[Dict[str, Any]],
        walls_out: Sequence[Dict[str, Any]],
        structure: Sequence[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        where = "%s.%s" % (storey_ref, ceiling.get("id"))
        assembly_ref = ceiling.get("assembly")
        assembly = self._model["elements"].get(assembly_ref)
        if assembly is None:
            self._issues.error(where, "unbekannt: %s" % assembly_ref)
            return None
        if assembly.get("category") != "slab":
            self._issues.error(where, "%s ist keine Decke (slab)" % assembly_ref)
            return None
        info = AssemblyInfo.of(self._model, assembly_ref)
        if info is None:
            return None

        polygon = self._resolve_outline(where, ceiling, ring)
        if polygon is None:
            return None
        outline_rects = OrthoPolygon.rects(polygon)
        cutouts, cutout_rects = self._cutouts(where, ceiling)
        z_rel = float(ceiling["z"]) if JsonValues.is_number(ceiling.get("z")) else height
        level = z0 + z_rel

        wall_segments = CeilingContacts.wall_segments(walls_out)
        wall_map = CeilingContacts.wall_map(walls_out)

        base_struct, base_invalid = self._areas.parse_base_structure(where, ceiling.get("base_structure"))
        areas, areas_invalid = self._areas.parse_areas(where, ceiling.get("areas"), outline_rects, wall_segments, z0)
        openings, openings_invalid = self._areas.parse_openings(where, ceiling.get("openings"), outline_rects,
                                                                {a["id"] for a in areas})
        part = self._areas.partition(outline_rects, areas, cutout_rects, openings, base_struct, level)
        hole_rects = list(cutout_rects) + [o["rect"] for o in openings]

        girders, girders_invalid = self._girders.build(
            where, ceiling.get("girders"), z0, height, wall_map, structure, hole_rects, part["concrete_areas"]
        )
        girder_map = CeilingContacts.girder_map(girders, structure)

        joists, joists_invalid = self._joists.build(
            where, ceiling.get("joists"), polygon, outline_rects, level, areas,
            hole_rects, part["concrete_areas"], girders, wall_map, girder_map,
        )
        infill, infill_invalid = self._infill.build_all(
            where, ceiling.get("infill"), part["remainder_rects"], areas, joists, hole_rects
        )

        require_roles = bool(areas) or (base_struct is not None and base_struct.get("type") in ("wood", "concrete"))
        layer_specs, layers_invalid = self._layers.resolve_specs(
            where, assembly, info, ceiling.get("layer_overrides"), require_roles
        )
        layers, z_bottom, thickness = self._layers.build_layers(
            layer_specs, level, part["remainder_rects"], areas, base_struct, girders
        )

        cutout_union = RectOps.intersect_rects(outline_rects, RectOps.union_rects(cutout_rects)) if cutout_rects else []
        cutout_area = RectOps.total_area(cutout_union)

        result: Dict[str, Any] = {
            "id": ceiling.get("id"),
            "name": ceiling.get("name"),
            "assembly": assembly_ref,
            "floor_ref": copy.deepcopy(ceiling.get("floor_ref")),
            "polygon": [list(p) for p in polygon],
            "area": part["area_net"],
            "area_remainder": part["area_remainder"],
            "cutout_area": cutout_area,
            "shaft_area": cutout_area,
            "z": z_rel,
            "z_bottom": z_bottom,
            "z_top": level,
            "thickness": thickness,
            "layers": layers,
            "joists": joists,
            "joists_source": copy.deepcopy(ceiling.get("joists")),
            "openings": [{"id": o["id"], "polygon": o["polygon"], **({"area": o["area"]} if "area" in o else {})}
                         for o in openings],
            "areas": [self._public_area(a) for a in areas],
            "concrete_areas": part["concrete_areas"],
            "girders": [self._public_girder(g) for g in girders],
            "infill": infill,
            "infill_source": copy.deepcopy(ceiling.get("infill")),
            "base_structure": base_struct or {"type": "existing"},
            "joists_invalid": joists_invalid,
            "openings_invalid": openings_invalid,
            "layer_overrides_invalid": layers_invalid,
            "areas_invalid": areas_invalid,
            "girders_invalid": girders_invalid,
            "infill_invalid": infill_invalid,
            "base_structure_invalid": base_invalid,
        }
        if ceiling.get("layer_overrides") is not None:
            result["layer_overrides"] = copy.deepcopy(ceiling["layer_overrides"])
        if cutouts:
            result["cutouts"] = [[list(p) for p in c] for c in cutouts]
        return result

    def _resolve_outline(
        self, where: str, ceiling: Dict[str, Any], ring: Optional[Dict[str, Any]]
    ) -> Optional[List[Tuple[float, float]]]:
        outline = ceiling.get("outline", "storey")
        if outline == "storey" or outline is None:
            if not ring:
                self._issues.warning(where, "Decke nicht berechnet – Umriss des Geschosses nicht geschlossen")
                return None
            return Polygon.counter_clockwise([tuple(p) for p in ring["inner"]])
        pts, err = OrthoPolygon.parse(outline)
        if err or pts is None:
            self._issues.error(where, "Deckenumriss ungültig: %s" % err)
            return None
        return pts

    def _cutouts(self, where: str, ceiling: Dict[str, Any]) -> Tuple[List[List[Tuple[float, float]]], List[Rect]]:
        polygons, rects = [], []
        for index, rect in enumerate(ceiling.get("cutouts") or []):
            if not (isinstance(rect, list) and len(rect) == 4 and all(JsonValues.is_number(v) for v in rect)
                    and rect[2] > 0 and rect[3] > 0):
                self._issues.error("%s.cutouts.%d" % (where, index), "Aussparung ungültig")
                continue
            x, y, w, h = map(float, rect)
            polygons.append(Polygon.counter_clockwise([(x, y), (x + w, y), (x + w, y + h), (x, y + h)]))
            rects.append([x, y, w, h])
        return polygons, rects

    @staticmethod
    def _public_area(area: Dict[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "id": area["id"],
            "name": area["name"],
            "polygon": area["polygon"],
            "rects": area["rects"],
            "type": area["type"],
            "z": area["z"],
            "beams": area["beams"],
            "spacing": area["spacing"],
            "orientation": area["orientation"],
            "area": area["area"],
        }
        if area.get("concrete") is not None:
            out["concrete"] = area["concrete"]
        if area.get("infill_source") is not None:
            out["infill"] = copy.deepcopy(area["infill_source"])
        return out

    @staticmethod
    def _public_girder(girder: Dict[str, Any]) -> Dict[str, Any]:
        return {k: v for k, v in girder.items() if k != "rect"}
