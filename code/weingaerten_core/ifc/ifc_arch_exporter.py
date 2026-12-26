"""Exports primary KG 300 architectural elements (foundation, walls, openings, rooms, floors, ceilings)."""
import logging
from typing import Any, Dict, List, Optional, Tuple

from .ifc_arch_parts_exporter import IfcArchPartsExporter
from .ifc_geometry import IfcGeometry
from .ifc_guid import IfcGuid
from .ifc_pset_codec import IfcPsetCodec
from .step_writer import StepWriter

logger = logging.getLogger(__name__)


class IfcArchExporter:
    """Emits IFC4 building elements for foundation, walls, openings, rooms, coverings, floors and ceilings."""

    def __init__(self, writer: StepWriter, geom: IfcGeometry, owner_history: int,
                 elements: Dict[str, Any], mat_layers: Dict[str, int], materials: Dict[str, int]) -> None:
        """Args:
            writer: active STEP writer.
            geom: IFC4 geometry builder.
            owner_history: `IfcOwnerHistory` id.
            elements: raw catalog dict `{ref: element}`.
            mat_layers: map of assembly ref -> `IfcMaterialLayerSet` id.
            materials: map of material ref -> `IfcMaterial` id.
        """
        self._w = writer
        self._g = geom
        self._oh = owner_history
        self._elements = elements
        self._mat_layers = mat_layers
        self._materials = materials
        self._origin_place = writer.ref(writer.placement3d((0.0, 0.0, 0.0)))
        self._parts = IfcArchPartsExporter(geom, self._add_product, self._bind_material)

    def export_foundation(self, foundation: Optional[Dict[str, Any]], container_id: int) -> None:
        """Export foundation slabs (`IfcSlab` `BASESLAB`) and footings (`IfcFooting`)."""
        if not foundation:
            return
        if foundation.get("zoned"):
            self._export_zoned_foundation(foundation, container_id)
            return
        if not foundation.get("polygon"):
            return
        z_top = float(foundation["top"])
        z_bot = z_top - float(foundation["thickness"])
        shape = self._g.extruded_polygon(foundation["polygon"], z_bot, z_top)
        eid = self._add_product("IFCSLAB", "foundation:main", "Bodenplatte", "BASESLAB", shape,
                                container_id, {"Assembly": foundation["assembly"], "Area": foundation.get("area"),
                                               "Volume": foundation.get("volume")})
        self._bind_material(eid, foundation["assembly"])
        self._export_slab_cutouts(foundation.get("cutouts"), eid, "foundation:cutout", z_bot, z_top)

    def _export_zoned_foundation(self, foundation: Dict[str, Any], container_id: int) -> None:
        for zone in foundation.get("zones") or []:
            if zone.get("storey_floor_ref") or not zone.get("polygon"):
                continue
            z_bot, z_top = float(zone["z_bottom"]), float(zone["z_top"])
            shape = self._g.extruded_polygon(zone["polygon"], z_bot, z_top)
            eid = self._add_product("IFCSLAB", "foundation:zone:%s" % zone["id"], zone["name"], "BASESLAB", shape,
                                    container_id, {"ZoneKind": zone["kind"], "Verification": zone.get("verification"),
                                                   "Area": zone.get("area"), "Volume": zone.get("volume")})
            if zone.get("assembly"):
                self._bind_material(eid, zone["assembly"])
            elif zone.get("layers"):
                self._bind_material(eid, zone["layers"][0]["material"])
            self._export_slab_cutouts(zone.get("cutouts"), eid, "foundation:zone:%s:cutout" % zone["id"], z_bot, z_top)
        footing_types = {"strip": "STRIP_FOOTING", "pad": "PAD_FOOTING", "frost_apron": "STRIP_FOOTING"}
        for footing in foundation.get("footings") or []:
            if not footing.get("polygon"):
                continue
            shape = self._g.extruded_polygon(footing["polygon"], float(footing["z_bottom"]), float(footing["z_top"]))
            predef = footing_types.get(footing.get("kind") or "", "NOTDEFINED")
            eid = self._add_product("IFCFOOTING", "foundation:footing:%s" % footing["id"], footing["name"], predef,
                                    shape, container_id, {"FootingKind": footing.get("kind"),
                                                          "Verification": footing.get("verification"),
                                                          "Volume": footing.get("volume")})
            self._bind_material(eid, footing["material"])

    def export_storey_elements(self, storey: Dict[str, Any], storey_id: int) -> None:
        """Export all KG 300 architectural elements belonging to one computed storey."""
        sref = storey["ref"]
        wall_eids = {w["id"]: self._export_wall(w, sref, storey_id) for w in storey["walls"]}
        self._export_rooms(storey, sref, storey_id)
        self._export_floors_and_ceilings(storey, sref, storey_id)
        self._parts.export_all(storey, storey_id)
        logger.debug("exported %d walls for %s", len(wall_eids), sref)

    def _export_wall(self, wall: Dict[str, Any], sref: str, storey_id: int) -> int:
        solids: List[Optional[int]] = []
        sloped = any(p.get("top_plane") for layer in wall["layers"] for p in layer["pieces"])
        for layer in wall["layers"]:
            for piece in layer["pieces"]:
                if piece.get("top_plane"):
                    solids.append(self._g.sloped_prism_solid(piece["footprint"], piece["z0"], piece["z1"],
                                                             top_plane=piece["top_plane"]))
                else:
                    solids.append(self._g.extruded_solid(piece["footprint"], piece["z0"], piece["z1"]))
        if not solids:
            solids.append(self._g.extruded_solid(wall["footprint"], wall["z0"], wall["z1"]))
        shape = self._g.multi_solid(solids, rep_type="Brep" if sloped else "SweptSolid")
        etype, predef, obj_type = self._ifc_type(wall["assembly"], None, "IFCWALL",
                                                 "STANDARD" if wall["category"] == "exterior_wall" else "PARTITIONING")
        wall_eid = self._add_product(etype, "%s:%s" % (sref, wall["id"]), wall["name"], predef, shape, storey_id,
                                     {"WeingaertenId": wall["id"], "Assembly": wall["assembly"],
                                      "Category": wall["category"], "Length": wall.get("ref_length"),
                                      "Thickness": wall.get("thickness")}, object_type=obj_type)
        self._bind_material(wall_eid, wall["assembly"])
        for opening in wall["openings"]:
            self._export_opening(opening, wall, wall_eid, sref, storey_id)
        return wall_eid

    def _export_opening(self, opening: Dict[str, Any], wall: Dict[str, Any], wall_eid: int,
                        sref: str, storey_id: int) -> None:
        rough = opening["rough"]
        plan_out, plan_in = opening["plan"]["outside"], opening["plan"]["inside"]
        poly = [plan_out[0], plan_out[1], plan_in[1], plan_in[0]]
        open_shape = self._g.extruded_polygon(poly, wall["z0"] + rough["zb"], wall["z0"] + rough["zt"])
        open_eid = self._w.add("IFCOPENINGELEMENT", IfcGuid.from_key("opening:%s:%s" % (sref, opening["id"])),
                               self._w.ref(self._oh), opening["id"], opening.get("name"), None,
                               self._origin_place, self._w.ref(open_shape) if open_shape else None, None,
                               self._w.enum("OPENING"))
        self._w.add("IFCRELVOIDSELEMENT", IfcGuid.from_key("void:%s:%s" % (sref, opening["id"])),
                    self._w.ref(self._oh), None, None, self._w.ref(wall_eid), self._w.ref(open_eid))
        if opening.get("geometry") == "passage":
            return
        part_solids = [self._g.oriented_box_solid(p["center"], p["size"], p.get("direction", 0.0))
                       for p in opening.get("parts") or []]
        fill_shape = self._g.multi_solid(part_solids) or open_shape
        default_ent = "IFCDOOR" if opening.get("geometry") == "door" else "IFCWINDOW"
        default_pre = "DOOR" if opening.get("geometry") == "door" else "WINDOW"
        etype, predef, obj_type = self._ifc_type(opening.get("component"), opening.get("class"),
                                                 default_ent, default_pre)
        fill_eid = self._add_product(etype, "fill:%s:%s" % (sref, opening["id"]), opening.get("name") or opening["id"],
                                     predef, fill_shape, storey_id,
                                     {"WeingaertenId": opening["id"], "Component": opening["component"],
                                      "Width": rough["width"], "Height": rough["height"]}, object_type=obj_type)
        self._w.add("IFCRELFILLSELEMENT", IfcGuid.from_key("fillrel:%s:%s" % (sref, opening["id"])),
                    self._w.ref(self._oh), None, None, self._w.ref(open_eid), self._w.ref(fill_eid))

    def _export_rooms(self, storey: Dict[str, Any], sref: str, storey_id: int) -> None:
        for room in storey["rooms"]:
            z0 = float(room["floor_top"])
            shape = self._g.extruded_polygon(room["polygon"], z0, z0 + float(room["height"]))
            eid = self._w.add("IFCSPACE", IfcGuid.from_key("space:%s:%s" % (sref, room["id"])),
                              self._w.ref(self._oh), str(room.get("number") or room["id"]), room.get("name"),
                              None, self._origin_place, self._w.ref(shape) if shape else None,
                              room.get("name"), self._w.enum("ELEMENT"), self._w.enum("INTERNAL"), None)
            self._contain(eid, storey_id, "space:" + room["id"])
            IfcPsetCodec.attach(self._w, self._oh, [eid], "Pset_Weingaerten_Space", {
                "WeingaertenId": room["id"], "Number": room.get("number"), "Usage": room.get("usage"),
                "UsageName": room.get("usage_name"), "Area": room.get("area"), "Volume": room.get("volume")},
                guid_key="space:%s:%s" % (sref, room["id"]))
            for cov in room.get("coverings") or []:
                self._export_covering(cov, room, storey, sref, storey_id)

    def _export_covering(self, cov: Dict[str, Any], room: Dict[str, Any], storey: Dict[str, Any],
                         sref: str, storey_id: int) -> None:
        solids: List[Optional[int]] = []
        if cov.get("scope") == "wall":
            for seg in cov.get("segments") or []:
                line = seg.get("line") or []
                if len(line) == 2:
                    cx, cy = (line[0][0] + line[1][0]) * 0.5, (line[0][1] + line[1][1]) * 0.5
                    length = max(0.01, float(seg.get("length") or 0.1))
                    cz = float(storey["elevation"]) + (float(seg.get("z0") or 0.0) + float(seg.get("z1") or 1.0)) * 0.5
                    hz = max(0.01, float(seg.get("z1") or 1.0) - float(seg.get("z0") or 0.0))
                    dx = abs(line[1][0] - line[0][0]) >= abs(line[1][1] - line[0][1])
                    solids.append(self._g.oriented_box_solid([cx, cy, cz], [length, 0.01, hz] if dx else [0.01, length, hz]))
        else:
            for rect in cov.get("rects") or []:
                x, y, w, h = rect
                solids.append(self._g.extruded_solid([[x, y], [x + w, y], [x + w, y + h], [x, y + h]],
                                                     cov["z0"], cov["z1"]))
        predef = "FLOORING" if cov.get("surface") == "floor" else "CLADDING"
        eid = self._add_product("IFCCOVERING", "cov:%s:%s:%s" % (sref, room["id"], cov["id"]),
                                cov.get("name") or cov["id"], predef, self._g.multi_solid(solids), storey_id,
                                {"WeingaertenId": cov["id"], "Room": room["id"], "Assembly": cov["assembly"],
                                 "Area": cov.get("area")})
        self._bind_material(eid, cov["assembly"])

    def _export_floors_and_ceilings(self, storey: Dict[str, Any], sref: str, storey_id: int) -> None:
        for floor in storey["floors"]:
            solids = [self._g.extruded_solid([[r[0], r[1]], [r[0] + r[2], r[1]],
                                              [r[0] + r[2], r[1] + r[3]], [r[0], r[1] + r[3]]],
                                             floor["z_bottom"], floor["z_top"])
                      for rm in floor["rooms"] for r in rm["rects"]]
            eid = self._add_product("IFCCOVERING", "floor:%s:%s" % (sref, floor["id"]),
                                    floor.get("name") or floor["id"], "FLOORING", self._g.multi_solid(solids),
                                    storey_id, {"Assembly": floor["assembly"], "Area": floor.get("area")})
            self._bind_material(eid, floor["assembly"])
        for ceiling in storey["ceilings"]:
            shape = self._g.extruded_polygon(ceiling["polygon"], ceiling["z_bottom"], ceiling["z_top"])
            eid = self._add_product("IFCSLAB", "ceil:%s:%s" % (sref, ceiling["id"]),
                                    ceiling.get("name") or ceiling["id"], "FLOOR", shape, storey_id,
                                    {"Assembly": ceiling["assembly"], "Area": ceiling.get("area")})
            self._bind_material(eid, ceiling["assembly"])
            self._export_slab_cutouts(ceiling.get("cutouts"), eid, "ceil:%s:%s:cutout" % (sref, ceiling["id"]),
                                      ceiling["z_bottom"], ceiling["z_top"])
            joists = ceiling.get("joists")
            if joists:
                solids = [self._g.extruded_solid(b["polygon"], joists["z0"], joists["z1"]) for b in joists["beams"]]
                jeid = self._add_product("IFCBEAM", "joists:%s:%s" % (sref, ceiling["id"]), "Deckenbalken", "JOIST",
                                         self._g.multi_solid(solids), storey_id, {"Material": joists["material"]})
                self._bind_material(jeid, joists["material"])

    def _export_slab_cutouts(self, cutouts: Optional[List[Any]], slab_eid: int, key_prefix: str,
                             z_bot: float, z_top: float) -> None:
        # IFC4 standard: each slab cutout is an IfcOpeningElement voiding the IfcSlab via IfcRelVoidsElement
        for index, poly in enumerate(cutouts or []):
            open_shape = self._g.extruded_polygon(poly, z_bot, z_top)
            key = "%s:%d" % (key_prefix, index)
            open_eid = self._w.add("IFCOPENINGELEMENT", IfcGuid.from_key("opening:" + key),
                                   self._w.ref(self._oh), "Aussparung %d" % (index + 1), None, None,
                                   self._origin_place, self._w.ref(open_shape) if open_shape else None, None,
                                   self._w.enum("OPENING"))
            self._w.add("IFCRELVOIDSELEMENT", IfcGuid.from_key("void:" + key),
                        self._w.ref(self._oh), None, None, self._w.ref(slab_eid), self._w.ref(open_eid))

    def _ifc_type(self, ref1: Optional[str], ref2: Optional[str],
                  default_entity: str, default_predef: str) -> Tuple[str, Optional[str], Optional[str]]:
        for ref in (ref1, ref2):
            ifc = (self._elements.get(ref) or {}).get("ifc") if ref else None
            if isinstance(ifc, dict) and isinstance(ifc.get("entity"), str):
                return ifc["entity"].upper(), ifc.get("predefined_type"), ifc.get("object_type")
        return default_entity, default_predef, None

    def _add_product(self, entity: str, key: str, name: str, predef: Optional[str], shape: Optional[int],
                     container_id: int, pset: Dict[str, Any], object_type: Optional[str] = None) -> int:
        args: List[Any] = [IfcGuid.from_key(key), self._w.ref(self._oh), name, None, object_type,
                           self._origin_place, self._w.ref(shape) if shape else None, None]
        if entity == "IFCSPACE":
            args = [IfcGuid.from_key(key), self._w.ref(self._oh), name, None, object_type,
                    self._origin_place, self._w.ref(shape) if shape else None, name,
                    self._w.enum("ELEMENT"), self._w.enum(predef or "EXTERNAL"), None]
        elif entity != "IFCOPENINGELEMENT" or predef:
            args.append(self._w.enum(predef) if predef else None)
        eid = self._w.add(entity, *args)
        self._contain(eid, container_id, key)
        IfcPsetCodec.attach(self._w, self._oh, [eid], "Pset_Weingaerten_Element", pset, guid_key=key)
        return eid

    def _contain(self, element_id: int, container_id: int, key: str) -> None:
        self._w.add("IFCRELCONTAINEDINSPATIALSTRUCTURE", IfcGuid.from_key("contain:" + key),
                    self._w.ref(self._oh), None, None, [self._w.ref(element_id)], self._w.ref(container_id))

    def _bind_material(self, element_id: int, ref: Optional[str]) -> None:
        mat_id = self._mat_layers.get(ref or "") or self._materials.get(ref or "")
        if mat_id:
            self._w.add("IFCRELASSOCIATESMATERIAL", IfcGuid.from_key("matrel:%d:%d" % (element_id, mat_id)),
                        self._w.ref(self._oh), None, None, [self._w.ref(element_id)], self._w.ref(mat_id))
