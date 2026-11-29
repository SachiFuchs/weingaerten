"""Exports KG 400 MEP/TGA systems (heating, waste water, water supply, electrical, installed parts) to IFC4."""
import logging
from typing import Any, Dict, List, Optional, Sequence

from .ifc_geometry import IfcGeometry
from .ifc_guid import IfcGuid
from .ifc_pset_codec import IfcPsetCodec
from .step_writer import StepWriter

logger = logging.getLogger(__name__)

PART_ENTITY_BY_SHAPE = {
    "pipe": ("IFCPIPESEGMENT", "RIGIDSEGMENT"),
    "cable": ("IFCCABLESEGMENT", "CABLESEGMENT"),
    "fitting": ("IFCPIPEFITTING", "BEND"),
    "valve": ("IFCVALVE", "STOPCOCK"),
    "cap": ("IFCPIPEFITTING", "OBSTRUCTION"),
    "box": ("IFCJUNCTIONBOX", "DATA"),
    "insert": ("IFCBUILDINGELEMENTPROXY", "ELEMENT"),
}


class IfcTgaExporter:
    """Emits IFC4 MEP elements with 3D cylinder/box geometry for all KG 400 subsystems."""

    def __init__(self, writer: StepWriter, geom: IfcGeometry, owner_history: int) -> None:
        """Args:
            writer: active STEP writer.
            geom: IFC4 geometry builder.
            owner_history: `IfcOwnerHistory` id.
        """
        self._w = writer
        self._g = geom
        self._oh = owner_history
        self._origin = writer.ref(writer.placement3d((0.0, 0.0, 0.0)))

    def export_storey_heating(self, storey: Dict[str, Any], storey_id: int) -> None:
        """Export floor heating and wall heating for one storey."""
        sref = storey["ref"]
        heating = storey.get("heating")
        if heating:
            z = float(heating["z"])
            radius = max(0.004, float(heating["pipe_diameter"]) * 0.5)
            man = heating["manifold"]
            shape = self._g.oriented_box([man["position"][0], man["position"][1], man["z"] + man["height"] * 0.5],
                                         [man["width"], man["depth"], man["height"]])
            self._emit("IFCDISTRIBUTIONCONTROLELEMENT", "fhman:%s" % sref, man.get("name") or "FBH-Verteiler",
                       "ACTUATOR", shape, storey_id, {"Floor": heating["floor"]})
            for circuit in heating["circuits"]:
                solids = self._polyline_solids([[p[0], p[1], z] for p in circuit["field"]], radius)
                solids += self._polyline_solids(circuit.get("feed_supply") or [], radius)
                solids += self._polyline_solids(circuit.get("feed_return") or [], radius)
                self._emit("IFCPIPESEGMENT", "fh:%s:%s" % (sref, circuit["id"]),
                           circuit.get("name") or circuit["id"], "FLEXIBLESEGMENT",
                           self._g.multi_solid(solids), storey_id,
                           {"Room": circuit.get("room"), "Length": circuit.get("length")})
        wh = storey.get("wall_heating")
        if wh:
            self._export_wall_heating(wh, sref, storey_id)

    def _export_wall_heating(self, wh: Dict[str, Any], sref: str, storey_id: int) -> None:
        radius = max(0.004, float(wh["pipe_diameter"]) * 0.5)
        dist = wh["distributor"]
        d_shape = self._g.oriented_box([dist["position"][0], dist["position"][1], dist["z"] + dist["height"] * 0.5],
                                       [dist["width"], dist["depth"], dist["height"]])
        self._emit("IFCDISTRIBUTIONCONTROLELEMENT", "whdist:%s" % sref, dist.get("name") or "WH-Verteiler",
                   "ACTUATOR", d_shape, storey_id, {"Outlets": dist.get("outlets")})
        for field in wh["fields"]:
            for panel in field["panels"]:
                corners = panel.get("corners") or []
                poly2 = [[c[0], c[1]] for c in corners]
                z_vals = [c[2] for c in corners]
                p_shape = self._g.extruded_polygon(poly2, min(z_vals), max(z_vals)) if len(poly2) >= 3 else None
                self._emit("IFCSPACEHEATER", "whp:%s:%s:%s" % (sref, field["id"], panel["index"]),
                           panel.get("name") or "Wandheizungsplatte", "PANELRADIATOR", p_shape, storey_id,
                           {"Circuit": field["circuit"], "Area": panel.get("area")})
            solids = self._polyline_solids(field.get("feed_supply") or [], radius)
            solids += self._polyline_solids(field.get("feed_return") or [], radius)
            for panel in field["panels"]:
                solids += self._polyline_solids(panel.get("pipe") or [], radius)
            self._emit("IFCPIPESEGMENT", "whpipe:%s:%s" % (sref, field["id"]),
                       field.get("name") or field["id"], "FLEXIBLESEGMENT", self._g.multi_solid(solids),
                       storey_id, {"Circuit": field["circuit"], "PipeLength": field.get("pipe_length")})

    def export_house_tga(self, model: Dict[str, Any], building_id: int, storey_ids: Dict[str, int]) -> None:
        """Export waste water, water supply, electrical and installed parts."""
        self._export_pipe_system(model.get("waste_water"), "ww", "IFCPIPESEGMENT", "IFCPIPEFITTING", building_id)
        self._export_pipe_system(model.get("water_supply"), "ws", "IFCPIPESEGMENT", "IFCPIPEFITTING", building_id)
        self._export_electrical(model.get("electrical"), building_id)
        self._export_installed_parts(model.get("installation"), building_id, storey_ids)

    def _export_pipe_system(self, system: Optional[Dict[str, Any]], prefix: str,
                            run_entity: str, part_entity: str, container_id: int) -> None:
        if not system:
            return
        for run in system.get("runs") or []:
            radius = max(0.005, float(run.get("outer_diameter") or 0.02) * 0.5)
            solids = self._polyline_solids(run.get("points") or [], radius)
            self._emit(run_entity, "%s:run:%s" % (prefix, run["id"]), run.get("name") or run["id"],
                       "RIGIDSEGMENT", self._g.multi_solid(solids), container_id,
                       {"Component": run.get("component"), "Line": run.get("line"), "DN": run.get("dn"),
                        "Length": run.get("length")})
        for idx, part in enumerate(system.get("parts") or []):
            pos = part.get("position")
            radius = max(0.008, float(part.get("outer_diameter") or 0.025) * 0.65)
            shape = self._g.oriented_box(pos, [radius * 2, radius * 2, radius * 2]) if pos else None
            self._emit(part_entity, "%s:part:%d:%s" % (prefix, idx, part.get("component")),
                       part.get("name") or "Formteil", "BEND", shape, container_id,
                       {"Component": part.get("component"), "Run": part.get("run")})
        for term in system.get("terminals") or []:
            pos = term.get("position")
            shape = self._g.oriented_box(pos, [0.06, 0.06, 0.06]) if pos else None
            self._emit("IFCFLOWTERMINAL", "%s:term:%s" % (prefix, term["id"]), term.get("name") or term["id"],
                       None, shape, container_id, {"Component": term.get("component"), "Room": term.get("room")})

    def _export_electrical(self, elec: Optional[Dict[str, Any]], container_id: int) -> None:
        if not elec:
            return
        for run in elec.get("runs") or []:
            radius = max(0.004, float(run.get("outer_diameter") or 0.02) * 0.5)
            solids = self._polyline_solids(run.get("points") or [], radius)
            self._emit("IFCCABLESEGMENT", "el:run:%s" % run["id"], run.get("name") or run["id"],
                       "CABLESEGMENT", self._g.multi_solid(solids), container_id,
                       {"Component": run.get("component"), "Label": run.get("label"),
                        "Length": run.get("cable_length")})
        for term in elec.get("terminals") or []:
            pos = term.get("position")
            shape = self._g.oriented_box(pos, [0.085, 0.085, 0.037]) if pos else None
            self._emit("IFCJUNCTIONBOX", "el:term:%s" % term["id"], term.get("name") or term["id"],
                       "DATA", shape, container_id, {"Component": term.get("component"), "Room": term.get("room")})

    def _export_installed_parts(self, inst: Optional[Dict[str, Any]], building_id: int,
                                storey_ids: Dict[str, int]) -> None:
        if not inst:
            return
        for part in inst.get("parts") or []:
            container = storey_ids.get(part.get("storey") or "", building_id)
            radius = max(0.004, float(part.get("outer_diameter") or 0.02) * 0.5)
            solids: List[Optional[int]] = []
            for leg in part.get("legs") or []:
                if isinstance(leg, list) and len(leg) == 2:
                    solids.append(self._g.pipe_segment_solid(leg[0], leg[1], radius))
            if not solids and part.get("origin") and part.get("size"):
                solids.append(self._g.oriented_box_solid(part["origin"], part["size"]))
            etype, predef = PART_ENTITY_BY_SHAPE.get(part.get("shape") or "", ("IFCBUILDINGELEMENTPROXY", "ELEMENT"))
            self._emit(etype, "ip:%s" % part["id"], part.get("component_name") or part["id"], predef,
                       self._g.multi_solid(solids), container,
                       {"WeingaertenId": part["id"], "Component": part.get("component"),
                        "Trade": part.get("trade"), "Length": part.get("length")})

    def _polyline_solids(self, points: Sequence[Sequence[float]], radius: float) -> List[Optional[int]]:
        solids: List[Optional[int]] = []
        for idx in range(len(points) - 1):
            solids.append(self._g.pipe_segment_solid(points[idx], points[idx + 1], radius))
        return solids

    def _emit(self, entity: str, key: str, name: str, predef: Optional[str], shape: Optional[int],
              container_id: int, pset: Dict[str, Any]) -> int:
        args: List[Any] = [IfcGuid.from_key(key), self._w.ref(self._oh), name, None, None,
                           self._origin, self._w.ref(shape) if shape else None, None]
        if entity != "IFCFLOWTERMINAL":
            args.append(self._w.enum(predef) if predef else None)
        eid = self._w.add(entity, *args)
        self._w.add("IFCRELCONTAINEDINSPATIALSTRUCTURE", IfcGuid.from_key("contain:" + key),
                    self._w.ref(self._oh), None, None, [self._w.ref(eid)], self._w.ref(container_id))
        IfcPsetCodec.attach(self._w, self._oh, [eid], "Pset_Weingaerten_Tga", pset, guid_key=key)
        return eid
