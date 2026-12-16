"""Exports secondary KG 300 elements (structure, outdoor areas, roof, stairs, light wells, railings, facade, linings)."""
import logging
from typing import Any, Callable, Dict, List, Optional

from .ifc_geometry import IfcGeometry

logger = logging.getLogger(__name__)


class IfcArchPartsExporter:
    """Handles structure, outdoor areas, roof structure/covering, stairs, light wells, railings, facade and linings."""

    def __init__(self, geom: IfcGeometry, add_product: Callable[..., int],
                 bind_material: Callable[[int, Optional[str]], None]) -> None:
        """Args:
            geom: IFC4 geometry builder.
            add_product: callback emitting a spatial-contained IFC product with Pset.
            bind_material: callback associating material or layer set with an entity.
        """
        self._g = geom
        self._add = add_product
        self._bind = bind_material

    def export_all(self, storey: Dict[str, Any], storey_id: int) -> None:
        """Export structure, outdoor areas, roof, stairs, light wells, railings, facade and linings."""
        sref = storey["ref"]
        self._export_structure_and_outdoor(storey, sref, storey_id)
        self._export_roof(storey, sref, storey_id)
        self._export_stairs_wells_railings(storey, sref, storey_id)
        self._export_facade_and_linings(storey, sref, storey_id)

    def _export_structure_and_outdoor(self, storey: Dict[str, Any], sref: str, storey_id: int) -> None:
        for el in storey["structure"]:
            if el["kind"] == "beam":
                etype, predef = "IFCBEAM", "BEAM"
            elif el["kind"] == "chimney":
                etype, predef = "IFCCHIMNEY", "NOTDEFINED"
            else:
                etype, predef = "IFCCOLUMN", "COLUMN"
            shape = self._g.extruded_polygon(el["footprint"], el["z0"], el["z1"])
            eid = self._add(etype, "struct:%s:%s" % (sref, el["id"]), el.get("name") or el["id"],
                            predef, shape, storey_id, {"Material": el["material"], "Volume": el.get("volume")})
            self._bind(eid, el["material"])
        for oa in storey["outdoor_areas"]:
            x, y, w, h = oa["rect"]
            z0 = float(storey["elevation"])
            shape = self._g.extruded_polygon([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], z0, z0 + 0.02)
            self._add("IFCSPACE", "outdoor:%s:%s" % (sref, oa["id"]), oa.get("name") or oa["id"],
                      "EXTERNAL", shape, storey_id, {"Area": oa.get("area")})

    def _export_roof(self, storey: Dict[str, Any], sref: str, storey_id: int) -> None:
        rs = storey.get("roof_structure")
        if rs:
            for member in rs["members"]:
                shape = self._g.sloped_prism(member["footprint"], member["z0"], member["z1"],
                                             top_plane=member.get("top_plane"),
                                             bottom_plane=member.get("bottom_plane"))
                etype = "IFCBEAM" if "purlin" in member["kind"] else "IFCMEMBER"
                eid = self._add(etype, "rs:%s:%s" % (sref, member["id"]), member["name"],
                                "RAFTER" if member["kind"] == "rafter" else "PURLIN", shape, storey_id,
                                {"Material": member["material"], "Length": member.get("length")})
                self._bind(eid, member["material"])
        rc = storey.get("roof_covering")
        if rc:
            for face in rc["faces"]:
                solids = [self._g.sloped_prism_solid(face["polygon"], storey["elevation"], storey["elevation"] + 1.0,
                                                     top_plane=ly["top_plane"], bottom_plane=ly["bottom_plane"])
                          for ly in face["layers"]]
                eid = self._add("IFCROOF", "rc:%s:%s" % (sref, face["id"]), face["name"], "GABLE_ROOF",
                                self._g.multi_solid(solids, rep_type="Brep"), storey_id,
                                {"Assembly": rc["assembly"], "AreaNet": face.get("area_net")})
                self._bind(eid, rc["assembly"])

    def _export_stairs_wells_railings(self, storey: Dict[str, Any], sref: str, storey_id: int) -> None:
        for stair in storey["stairs"]:
            solids = [self._g.sloped_prism_solid(p["footprint"], p["z0"], p["z1"],
                                                 top_plane=p.get("top_plane"),
                                                 bottom_plane=p.get("bottom_plane"))
                      if p.get("top_plane") else self._g.extruded_solid(p["footprint"], p["z0"], p["z1"])
                      for p in stair["parts"]]
            eid = self._add("IFCSTAIR", "stair:%s:%s" % (sref, stair["id"]), stair.get("name") or stair["id"],
                            "QUARTER_TURN_STAIR", self._g.multi_solid(solids, rep_type="Brep"), storey_id,
                            {"Material": stair["material"], "Risers": stair.get("risers")})
            self._bind(eid, stair["material"])
        for well in storey.get("light_wells") or []:
            solids = [self._g.extruded_solid(p["footprint"], p["z0"], p["z1"]) for p in well["parts"]]
            eid = self._add("IFCBUILDINGELEMENTPROXY", "lw:%s:%s" % (sref, well["id"]),
                            well.get("name") or well["id"], "ELEMENT", self._g.multi_solid(solids),
                            storey_id, {"Material": well["material"], "Width": well.get("width")})
            self._bind(eid, well["material"])
        for rail in storey.get("railings") or []:
            solids = [self._g.extruded_solid(p["footprint"], p["z0"], p["z1"]) for p in rail["parts"]]
            eid = self._add("IFCRAILING", "rail:%s:%s" % (sref, rail["id"]), rail.get("name") or rail["id"],
                            "BALUSTRADE", self._g.multi_solid(solids), storey_id,
                            {"Material": rail["material"], "Length": rail.get("length")})
            self._bind(eid, rail["material"])

    def _export_facade_and_linings(self, storey: Dict[str, Any], sref: str, storey_id: int) -> None:
        facade = storey.get("facade")
        if facade and facade.get("parts"):
            solids = [self._g.sloped_prism_solid(p["footprint"], p["z0"], p["z1"], top_plane=p.get("top_plane"))
                      if p.get("top_plane") else self._g.extruded_solid(p["footprint"], p["z0"], p["z1"])
                      for p in facade["parts"]]
            eid = self._add("IFCCOVERING", "facade:%s" % sref, "Holzfassade", "CLADDING",
                            self._g.multi_solid(solids, rep_type="Brep"), storey_id,
                            {"Material": facade["material"], "Area": facade.get("area")})
            self._bind(eid, facade["material"])
        for lining in storey.get("linings") or []:
            solids = [self._g.sloped_prism_solid(p["footprint"], p["z0"], p["z1"], top_plane=p.get("top_plane"))
                      if p.get("top_plane") else self._g.extruded_solid(p["footprint"], p["z0"], p["z1"])
                      for p in lining["parts"]]
            eid = self._add("IFCCOVERING", "lining:%s:%s" % (sref, lining["id"]),
                            lining.get("name") or lining["id"], "WRAPPING",
                            self._g.multi_solid(solids, rep_type="Brep"), storey_id,
                            {"Assembly": lining["assembly"], "Area": lining.get("area")})
            self._bind(eid, lining["assembly"])
