"""Best-effort importer for external IFC4 STEP files without `Pset_Weingaerten_*` metadata."""
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(text: str, prefix: str, index: int) -> str:
    """Build a valid kebab-case Weingärten id from arbitrary IFC text."""
    cleaned = SLUG_RE.sub("-", text.lower()).strip("-")
    return cleaned if cleaned else "%s-%d" % (prefix, index)


class IfcFallbackImporter:
    """Extracts storeys, axis-parallel walls, openings, spaces and base slab from generic IFC4 files."""

    def __init__(self, target_elements: Optional[Dict[str, Any]] = None) -> None:
        """Args:
            target_elements: active catalog elements `{ref: dict}` used to pick default assemblies/components.
        """
        self._cat = target_elements or {}

    def extract(self, parsed: Dict[str, Any]) -> Dict[str, Any]:
        """Extract a Weingärten house + storeys dict and conversion warnings from a parsed IFC4 file."""
        entities = parsed["entities"]
        warnings: List[str] = ["Fremde IFC4-Datei erkannt – Best-Effort-Import ohne Weingärten-Metadaten."]
        project = self._first_entity(entities, "IFCPROJECT")
        building = self._first_entity(entities, "IFCBUILDING")
        house_name = (building[1][2] if building and len(building[1]) > 2 else None) or (
            project[1][2] if project and len(project[1]) > 2 else "Importiertes IFC4-Haus")
        contained = self._containment_map(entities)
        voids, fills = self._opening_maps(entities)
        ext_asm = self._pick_assembly("exterior_wall", "assembly:exterior-wall-ew1")
        int_asm = self._pick_assembly("interior_wall", "assembly:interior-wall-iw1")
        slab_asm = self._pick_assembly("base_slab", "assembly:base-slab-bs1")
        win_comp, door_comp = self._pick_opening_components()
        storeys_out: Dict[str, Dict[str, Any]] = {}
        storey_refs: List[str] = []
        foundation_rect: Optional[List[float]] = None

        for idx, (sid, sname, elev, height) in enumerate(self._collect_storeys(entities)):
            storey_id = _slug(sname, "storey", idx + 1)
            storey_refs.append("storey:" + storey_id)
            walls, skipped_op = self._extract_walls(entities, contained.get(sid, []), voids, fills,
                                                    ext_asm, int_asm, win_comp, door_comp, warnings)
            rooms = self._extract_rooms(entities, contained.get(sid, []), warnings)
            if foundation_rect is None:
                foundation_rect = self._extract_foundation(entities, contained.get(sid, []))
            if skipped_op:
                warnings.append("Geschoss %s: %d Öffnungen nicht eindeutig zugeordnet" % (storey_id, skipped_op))
            storeys_out[storey_id] = {"id": storey_id, "name": sname, "elevation": round(elev, 4),
                                      "height": round(height, 4), "walls": walls, "rooms": rooms}

        if foundation_rect is None:
            foundation_rect = self._bbox_from_walls(storeys_out)
        house = {"id": _slug(str(house_name), "ifc-house", 1), "name": str(house_name),
                 "description": "Best-Effort-Import aus externer IFC4-Datei",
                 "foundation": {"assembly": slab_asm, "rect": foundation_rect, "top": 0.0},
                 "storeys": storey_refs}
        return {"mode": "external_best_effort", "house": house, "storeys": storeys_out, "penetrations": [],
                "tga": {"runs": {}, "terminals": {}, "parts": {}},
                "catalog": {"scope": "none", "elements": {}, "tga_elements": {}, "property_keys": None},
                "warnings": warnings}

    @staticmethod
    def _first_entity(entities: Dict[int, tuple], etype: str) -> Optional[tuple]:
        return next(((eid, val[1]) for eid, val in entities.items() if val[0] == etype), None)

    @staticmethod
    def _containment_map(entities: Dict[int, tuple]) -> Dict[int, List[int]]:
        mapping: Dict[int, List[int]] = {}
        for _, (etype, args) in entities.items():
            if etype == "IFCRELCONTAINEDINSPATIALSTRUCTURE" and len(args) >= 6:
                target = args[5]
                if isinstance(target, tuple) and target[0] == "_step_ref":
                    bucket = mapping.setdefault(target[1], [])
                    bucket.extend(r[1] for r in (args[4] or ()) if isinstance(r, tuple) and r[0] == "_step_ref")
        return mapping

    @staticmethod
    def _opening_maps(entities: Dict[int, tuple]) -> Tuple[Dict[int, List[int]], Dict[int, int]]:
        voids: Dict[int, List[int]] = {}
        fills: Dict[int, int] = {}
        for _, (etype, args) in entities.items():
            if etype == "IFCRELVOIDSELEMENT" and len(args) >= 6 and isinstance(args[4], tuple) and isinstance(args[5], tuple):
                voids.setdefault(args[4][1], []).append(args[5][1])
            elif etype == "IFCRELFILLSELEMENT" and len(args) >= 6 and isinstance(args[4], tuple) and isinstance(args[5], tuple):
                fills[args[4][1]] = args[5][1]
        return voids, fills

    @staticmethod
    def _collect_storeys(entities: Dict[int, tuple]) -> List[Tuple[int, str, float, float]]:
        rows = [(eid, str(args[2] or "Geschoss"),
                 float(args[9]) if len(args) > 9 and isinstance(args[9], (int, float)) else 0.0)
                for eid, (etype, args) in entities.items() if etype == "IFCBUILDINGSTOREY"]
        rows.sort(key=lambda r: r[2])
        return [(eid, name, elev, max(2.0, min(5.0, rows[i + 1][2] - elev if i + 1 < len(rows) and rows[i + 1][2] > elev else 2.75)))
                for i, (eid, name, elev) in enumerate(rows)]

    def _extract_walls(self, entities: Dict[int, tuple], member_ids: List[int], voids: Dict[int, List[int]],
                       fills: Dict[int, int], ext_asm: str, int_asm: str, win_comp: str, door_comp: str,
                       warnings: List[str]) -> Tuple[List[Dict[str, Any]], int]:
        walls: List[Dict[str, Any]] = []
        skipped_openings = 0
        for idx, eid in enumerate(member_ids):
            ent = entities.get(eid)
            if not ent or ent[0] not in ("IFCWALL", "IFCWALLSTANDARDCASE"):
                continue
            name = str(ent[1][2] or ("Wand %d" % (idx + 1)))
            poly = self._product_polygon(entities, ent[1][6] if len(ent[1]) > 6 else None)
            if not poly:
                warnings.append("Wand %s ohne extrudierte Geometrie übersprungen" % name)
                continue
            xs, ys = [p[0] for p in poly], [p[1] for p in poly]
            w_dx, w_dy = max(xs) - min(xs), max(ys) - min(ys)
            if min(w_dx, w_dy) < 0.04:
                warnings.append("Wand %s hat zu geringe Dicke – übersprungen" % name)
                continue
            horiz = w_dx >= w_dy
            start = [round(min(xs), 4), round((min(ys) + max(ys)) * 0.5, 4)] if horiz else [
                round((min(xs) + max(xs)) * 0.5, 4), round(min(ys), 4)]
            end = [round(max(xs), 4), start[1]] if horiz else [start[0], round(max(ys), 4)]
            predef = ent[1][8][1] if len(ent[1]) > 8 and isinstance(ent[1][8], tuple) else "STANDARD"
            is_ext = predef != "PARTITIONING"
            wall_id = _slug(name, "wall", idx + 1)
            openings: List[Dict[str, Any]] = []
            for o_idx, oid in enumerate(voids.get(eid, [])):
                o_ent = entities.get(oid)
                o_poly = self._product_polygon(entities, o_ent[1][6] if o_ent and len(o_ent[1]) > 6 else None)
                if not o_poly:
                    skipped_openings += 1
                    continue
                fill_ent = entities.get(fills.get(oid, -1))
                comp = door_comp if fill_ent and fill_ent[0] == "IFCDOOR" else win_comp
                oxs, oys = [p[0] for p in o_poly], [p[1] for p in o_poly]
                offset = (min(oxs) - start[0]) if horiz else (min(oys) - start[1])
                openings.append({"id": "%s-o%d" % (wall_id, o_idx + 1), "component": comp,
                                 "offset": round(max(0.0, offset), 4),
                                 "sill": 0.0 if comp == door_comp else 0.9, "joint": 0.01, "inset": 0.1})
            wall: Dict[str, Any] = {"id": wall_id, "name": name, "assembly": ext_asm if is_ext else int_asm,
                                    "start": start, "end": end, "reference": "center"}
            if is_ext:
                wall["outside"] = "left"
            if openings:
                wall["openings"] = openings
            walls.append(wall)
        return walls, skipped_openings

    def _extract_rooms(self, entities: Dict[int, tuple], member_ids: List[int],
                       warnings: List[str]) -> List[Dict[str, Any]]:
        rooms: List[Dict[str, Any]] = []
        for idx, eid in enumerate(member_ids):
            ent = entities.get(eid)
            if not ent or ent[0] != "IFCSPACE":
                continue
            poly = self._product_polygon(entities, ent[1][6] if len(ent[1]) > 6 else None)
            if not poly or len(poly) < 4:
                warnings.append("Raum #%d ohne gültiges Polygon übersprungen" % eid)
                continue
            name = str(ent[1][7] or ent[1][2] or ("Raum %d" % (idx + 1)))
            rooms.append({"id": _slug(name, "room", idx + 1), "name": name, "polygon": poly})
        return rooms

    def _extract_foundation(self, entities: Dict[int, tuple], member_ids: List[int]) -> Optional[List[float]]:
        for eid in member_ids:
            ent = entities.get(eid)
            if ent and ent[0] == "IFCSLAB":
                poly = self._product_polygon(entities, ent[1][6] if len(ent[1]) > 6 else None)
                if poly:
                    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
                    return [round(min(xs), 4), round(min(ys), 4),
                            round(max(xs) - min(xs), 4), round(max(ys) - min(ys), 4)]
        return None

    def _product_polygon(self, entities: Dict[int, tuple], shape_ref: Any) -> Optional[List[List[float]]]:
        if not (isinstance(shape_ref, tuple) and shape_ref[0] == "_step_ref"):
            return None
        shape = entities.get(shape_ref[1])
        if not shape or shape[0] != "IFCPRODUCTDEFINITIONSHAPE":
            return None
        for rep_ref in shape[1][2] or ():
            rep = entities.get(rep_ref[1]) if isinstance(rep_ref, tuple) else None
            if not rep or rep[0] != "IFCSHAPEREPRESENTATION":
                continue
            for item_ref in rep[1][3] or ():
                item = entities.get(item_ref[1]) if isinstance(item_ref, tuple) else None
                if item and item[0] == "IFCEXTRUDEDAREASOLID":
                    return self._solid_polygon(entities, item[1])
        return None

    @staticmethod
    def _solid_polygon(entities: Dict[int, tuple], solid_args: tuple) -> Optional[List[List[float]]]:
        prof = entities.get(solid_args[0][1]) if isinstance(solid_args[0], tuple) else None
        if not prof or prof[0] not in ("IFCARBITRARYCLOSEDPROFILEDEF", "IFCARBITRARYPROFILEDEFWITHVOIDS"):
            return None
        curve = entities.get(prof[1][2][1]) if isinstance(prof[1][2], tuple) else None
        if not curve or curve[0] != "IFCPOLYLINE":
            return None
        pts = []
        for p_ref in curve[1][0] or ():
            pt = entities.get(p_ref[1]) if isinstance(p_ref, tuple) else None
            if pt and pt[0] == "IFCCARTESIANPOINT":
                coords = pt[1][0]
                pts.append([round(float(coords[0]), 4), round(-float(coords[1]), 4)])
        if len(pts) >= 4 and pts[0] == pts[-1]:
            pts = pts[:-1]
        return pts if len(pts) >= 4 else None

    @staticmethod
    def _bbox_from_walls(storeys: Dict[str, Dict[str, Any]]) -> List[float]:
        pts = [p for s in storeys.values() for w in s.get("walls") or [] for p in (w["start"], w["end"])]
        if not pts:
            return [0.0, 0.0, 10.0, 8.0]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return [round(min(xs) - 0.2, 4), round(min(ys) - 0.2, 4),
                round(max(xs) - min(xs) + 0.4, 4), round(max(ys) - min(ys) + 0.4, 4)]

    def _pick_assembly(self, category: str, fallback: str) -> str:
        if fallback in self._cat:
            return fallback
        return next((r for r, e in sorted(self._cat.items()) if r.startswith("assembly:") and e.get("category") == category), fallback)

    def _pick_opening_components(self) -> Tuple[str, str]:
        win = "component:window-w1"
        door = "component:door-d1"
        if win not in self._cat:
            win = next((r for r in sorted(self._cat) if r.startswith("component:window")), win)
        if door not in self._cat:
            door = next((r for r in sorted(self._cat) if r.startswith("component:door")), door)
        return win, door
