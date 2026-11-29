"""Orchestrates full IFC4 STEP export of a computed Weingärten house model."""
import logging
import time
from typing import Any, Dict

from ..queries.element_counter import ElementCounter
from .ifc_arch_exporter import IfcArchExporter
from .ifc_catalog_collector import IfcCatalogCollector
from .ifc_geometry import IfcGeometry
from .ifc_guid import IfcGuid
from .ifc_pset_codec import IfcPsetCodec
from .ifc_tga_exporter import IfcTgaExporter
from .step_writer import StepWriter

logger = logging.getLogger(__name__)


class IfcExporter:
    """Exports the complete Weingärten model (KG 300 + KG 400 + catalog) as an IFC4 STEP file."""

    FORMAT_VERSION = "1.0"

    def export(self, model: Dict[str, Any], catalog_scope: str = "used") -> Dict[str, Any]:
        """Generate an IFC4 STEP document from a loaded and computed model.

        Args:
            model: computed model dict from `ModelCache`.
            catalog_scope: `"used"` (transitive used catalog) or `"full"`.

        Returns:
            Dict with `ifc_text`, `entity_count`, `counts`, and `catalog_counts`.
        """
        house = model.get("house") if isinstance(model.get("house"), dict) else {}
        if not house:
            return {"error": "Kein Haus geladen"}
        writer = StepWriter()
        oh_id, ctx_id = self._write_header_context(writer)
        project_id, site_id, building_id = self._write_spatial_root(writer, oh_id, ctx_id, house)
        materials, mat_layers = self._write_materials(writer, model)
        geom = IfcGeometry(writer, ctx_id)
        arch = IfcArchExporter(writer, geom, oh_id, model.get("elements") or {}, mat_layers, materials)
        tga_exp = IfcTgaExporter(writer, geom, oh_id)
        arch.export_foundation(model.get("foundation"), building_id)
        arch.export_shafts(model.get("shafts") or [], building_id)
        storey_ids = self._export_storeys(writer, oh_id, model, building_id, arch, tga_exp)
        tga_exp.export_house_tga(model, building_id, storey_ids)
        catalog_bundle = IfcCatalogCollector.collect(model, scope=catalog_scope)
        self._attach_roundtrip_psets(writer, oh_id, project_id, building_id, storey_ids, model, catalog_bundle)
        house_name = house.get("name") or house.get("id") or "Haus"
        ifc_text = writer.render("Weingaerten IFC4 Export (%s)" % catalog_scope, "%s.ifc" % house.get("id", "house"))
        counts = ElementCounter.counts(model)
        cat_counts = {"elements": len(catalog_bundle["elements"]), "tga_elements": len(catalog_bundle["tga_elements"])}
        logger.info("exported IFC4 for %s: %d entities", house_name, writer.entity_count)
        return {"ifc_text": ifc_text, "entity_count": writer.entity_count, "counts": counts,
                "catalog_counts": cat_counts}

    @staticmethod
    def _write_header_context(writer: StepWriter) -> tuple:
        person = writer.add("IFCPERSON", None, "Weingaerten", None, None, None, None, None, None)
        org = writer.add("IFCORGANIZATION", None, "Haus Weingaerten", None, None, None)
        p_and_o = writer.add("IFCPERSONANDORGANIZATION", writer.ref(person), writer.ref(org), None)
        app = writer.add("IFCAPPLICATION", writer.ref(org), "1.0", "Weingaerten Core", "WEINGAERTEN")
        oh_id = writer.add("IFCOWNERHISTORY", writer.ref(p_and_o), writer.ref(app), None,
                           writer.enum("READWRITE"), None, None, None, int(time.time()))
        origin = writer.ref(writer.placement3d((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)))
        ctx_id = writer.add("IFCGEOMETRICREPRESENTATIONCONTEXT", None, "Model", 3, 1e-5, origin, None)
        return oh_id, ctx_id

    def _write_spatial_root(self, writer: StepWriter, oh_id: int, ctx_id: int, house: Dict[str, Any]) -> tuple:
        u_len = writer.add("IFCSIUNIT", writer.derived(), writer.enum("LENGTHUNIT"), None, writer.enum("METRE"))
        u_area = writer.add("IFCSIUNIT", writer.derived(), writer.enum("AREAUNIT"), None, writer.enum("SQUARE_METRE"))
        u_vol = writer.add("IFCSIUNIT", writer.derived(), writer.enum("VOLUMEUNIT"), None, writer.enum("CUBIC_METRE"))
        u_ang = writer.add("IFCSIUNIT", writer.derived(), writer.enum("PLANEANGLEUNIT"), None, writer.enum("RADIAN"))
        units = writer.add("IFCUNITASSIGNMENT", [writer.ref(u) for u in (u_len, u_area, u_vol, u_ang)])
        project_id = writer.add("IFCPROJECT", IfcGuid.from_key("project:" + str(house.get("id"))),
                                writer.ref(oh_id), house.get("name") or "Haus", house.get("description"),
                                None, None, None, [writer.ref(ctx_id)], writer.ref(units))
        place = writer.ref(writer.placement3d((0.0, 0.0, 0.0)))
        site_id = writer.add("IFCSITE", IfcGuid.from_key("site:" + str(house.get("id"))), writer.ref(oh_id),
                             "Grundstück", None, None, place, None, None, writer.enum("ELEMENT"),
                             None, None, None, None, None)
        building_id = writer.add("IFCBUILDING", IfcGuid.from_key("building:" + str(house.get("id"))),
                                 writer.ref(oh_id), house.get("name") or "Haus", house.get("description"),
                                 None, place, None, None, writer.enum("ELEMENT"), None, None, None)
        self._aggregate(writer, oh_id, project_id, [site_id], "site")
        self._aggregate(writer, oh_id, site_id, [building_id], "building")
        return project_id, site_id, building_id

    @staticmethod
    def _aggregate(writer: StepWriter, oh_id: int, parent: int, children: list, key: str) -> None:
        writer.add("IFCRELAGGREGATES", IfcGuid.from_key("agg:%s:%d" % (key, parent)),
                   writer.ref(oh_id), None, None, writer.ref(parent), [writer.ref(c) for c in children])

    @staticmethod
    def _write_materials(writer: StepWriter, model: Dict[str, Any]) -> tuple:
        materials: Dict[str, int] = {}
        mat_layers: Dict[str, int] = {}
        elements = model.get("elements") or {}
        for ref, el in sorted(elements.items()):
            if ref.startswith("material:"):
                materials[ref] = writer.add("IFCMATERIAL", el.get("name") or ref, None, el.get("category"))
        for ref, el in sorted(elements.items()):
            if ref.startswith("assembly:"):
                layer_refs = []
                for layer in el.get("layers") or []:
                    mat_id = materials.get(layer.get("material", ""))
                    if mat_id:
                        lid = writer.add("IFCMATERIALLAYER", writer.ref(mat_id), float(layer.get("thickness") or 0.0),
                                         None, layer.get("material"), None, None, None)
                        layer_refs.append(writer.ref(lid))
                if layer_refs:
                    mat_layers[ref] = writer.add("IFCMATERIALLAYERSET", layer_refs, el.get("name") or ref, None)
        return materials, mat_layers

    def _export_storeys(self, writer: StepWriter, oh_id: int, model: Dict[str, Any], building_id: int,
                        arch: IfcArchExporter, tga_exp: IfcTgaExporter) -> Dict[str, int]:
        storey_ids: Dict[str, int] = {}
        ordered = sorted(model.get("storeys_out") or [], key=lambda s: float(s.get("elevation") or 0.0))
        for storey in ordered:
            elev = float(storey.get("elevation") or 0.0)
            place = writer.ref(writer.placement3d((0.0, 0.0, elev)))
            sid = writer.add("IFCBUILDINGSTOREY", IfcGuid.from_key("storey:" + storey["ref"]),
                             writer.ref(oh_id), storey.get("name") or storey["id"], None, None,
                             place, None, None, writer.enum("ELEMENT"), elev)
            storey_ids[storey["ref"]] = sid
            storey_ids[storey["id"]] = sid
            arch.export_storey_elements(storey, sid)
            tga_exp.export_storey_heating(storey, sid)
        unique_sids = list(dict.fromkeys(storey_ids.values()))
        if unique_sids:
            self._aggregate(writer, oh_id, building_id, unique_sids, "storeys")
        return storey_ids

    def _attach_roundtrip_psets(self, writer: StepWriter, oh_id: int, project_id: int, building_id: int,
                                storey_ids: Dict[str, int], model: Dict[str, Any],
                                catalog_bundle: Dict[str, Any]) -> None:
        house = model["house"]
        tga = model.get("tga") or {}
        IfcPsetCodec.attach(writer, oh_id, [project_id], "Pset_Weingaerten_Project", {
            "FormatVersion": self.FORMAT_VERSION,
            "CatalogScope": catalog_bundle["scope"],
            "SourceHouseId": house.get("id"),
            "SourceHouseName": house.get("name"),
        }, guid_key="proj")
        IfcPsetCodec.attach(writer, oh_id, [project_id], "Pset_Weingaerten_Catalog", None,
                            json_payload=catalog_bundle, guid_key="cat")
        IfcPsetCodec.attach(writer, oh_id, [building_id], "Pset_Weingaerten_House", None, json_payload={
            "house": house,
            "penetrations": tga.get("penetrations") or [],
            "runs": tga.get("runs") or {},
            "terminals": tga.get("terminals") or {},
            "parts": tga.get("parts") or {},
        }, guid_key="house")
        for sref, raw_storey in (model.get("storeys") or {}).items():
            sid = storey_ids.get(sref)
            if sid:
                IfcPsetCodec.attach(writer, oh_id, [sid], "Pset_Weingaerten_Storey", {
                    "StoreyId": raw_storey.get("id"),
                    "Elevation": raw_storey.get("elevation"),
                    "Height": raw_storey.get("height"),
                }, json_payload=raw_storey, guid_key="storey:" + sref)
