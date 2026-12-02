"""Imports IFC4 STEP files (lossless Weingärten roundtrip or best-effort external fallback) into active home."""
import json
import logging
import os
import shutil
import tempfile
from typing import Any, Dict, List, Optional

from ..constants import CATALOG_FOLDERS, TGA_FOLDERS
from ..editing.json_file_writer import JsonFileWriter
from ..model.model_cache import ModelCache
from ..queries.element_counter import ElementCounter
from .ifc_exporter import IfcExporter
from .ifc_fallback_importer import IfcFallbackImporter
from .ifc_pset_codec import IfcPsetCodec
from .ifc_version_store import IfcVersionStore
from .step_parser import StepParser

logger = logging.getLogger(__name__)

ALL_CAT_FOLDERS = {
    "material": "materials",
    "assembly": "assemblies",
    "class": "classes",
    "component": "components",
    "company": "companies",
    "document": "documents",
    "tga-class": "tga-classes",
    "tga-component": "tga-components",
    "tga-tree": "tga-trees",
}


class IfcImporter:
    """Previews and applies IFC4 imports exclusively to the active `WEINGAERTEN_HOME`."""

    @classmethod
    def extract_payload(cls, ifc_text: str, target_elements: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Parse an IFC4 file and extract either the lossless Weingärten bundle or a best-effort fallback."""
        parsed = StepParser.parse(ifc_text)
        if parsed["syntax_errors"] and not parsed["entities"]:
            return {"error": parsed["syntax_errors"][0]}
        step_check = StepParser.validate_structure(parsed)
        psets = IfcPsetCodec.read_psets(parsed)
        proj_eid = next((eid for eid, (t, _) in parsed["entities"].items() if t == "IFCPROJECT"), None)
        if proj_eid and "Pset_Weingaerten_Project" in psets.get(proj_eid, {}):
            payload = cls._extract_lossless(parsed, psets, proj_eid)
        else:
            payload = IfcFallbackImporter(target_elements).extract(parsed)
        if "error" in payload:
            return payload
        payload["step_check"] = step_check
        return payload

    @staticmethod
    def _extract_lossless(parsed: Dict[str, Any], psets: Dict[int, Dict[str, Dict[str, Any]]],
                          proj_eid: int) -> Dict[str, Any]:
        entities = parsed["entities"]
        proj_psets = psets.get(proj_eid, {})
        meta = proj_psets.get("Pset_Weingaerten_Project") or {}
        cat_bundle = IfcPsetCodec.decode_json(proj_psets.get("Pset_Weingaerten_Catalog") or {})
        bldg_eid = next((eid for eid, (t, _) in entities.items() if t == "IFCBUILDING"), None)
        house_bundle = IfcPsetCodec.decode_json((psets.get(bldg_eid, {}) if bldg_eid else {}).get("Pset_Weingaerten_House") or {})
        if not isinstance(house_bundle, dict) or not isinstance(house_bundle.get("house"), dict):
            return {"error": "Pset_Weingaerten_House fehlt oder ist ungültig"}
        storeys: Dict[str, Dict[str, Any]] = {}
        for eid, (etype, _) in entities.items():
            if etype == "IFCBUILDINGSTOREY":
                sdata = IfcPsetCodec.decode_json((psets.get(eid) or {}).get("Pset_Weingaerten_Storey") or {})
                if isinstance(sdata, dict) and isinstance(sdata.get("id"), str):
                    storeys[sdata["id"]] = sdata
        return {
            "mode": "weingaerten_lossless",
            "meta": meta,
            "house": house_bundle["house"],
            "penetrations": house_bundle.get("penetrations") or [],
            "tga": {
                "runs": house_bundle.get("runs") or {},
                "terminals": house_bundle.get("terminals") or {},
                "parts": house_bundle.get("parts") or {},
            },
            "storeys": storeys,
            "catalog": cat_bundle if isinstance(cat_bundle, dict) else {"scope": "none", "elements": {}, "tga_elements": {}},
            "warnings": [],
        }

    @classmethod
    def preview(cls, ifc_text: str, active_model: Dict[str, Any], home: str,
                store: IfcVersionStore) -> Dict[str, Any]:
        """Run a Dry-Run import in an isolated staging folder without touching `home`."""
        payload = cls.extract_payload(ifc_text, active_model.get("elements"))
        if "error" in payload:
            return payload
        staged = cls._stage_and_validate(payload, home)
        cat = payload.get("catalog") or {}
        existing_all = {**(active_model.get("elements") or {}),
                        **((active_model.get("tga") or {}).get("elements") or {})}
        incoming_all = {**(cat.get("elements") or {}), **(cat.get("tga_elements") or {})}
        additions = sum(1 for ref in incoming_all if ref not in existing_all)
        updates = sum(1 for ref, val in incoming_all.items() if ref in existing_all and existing_all[ref] != val)
        return {
            "ok": True,
            "mode": payload["mode"],
            "active_instance": store.describe_home(home),
            "source_house": {"id": payload["house"].get("id"), "name": payload["house"].get("name")},
            "current_counts": ElementCounter.counts(active_model),
            "new_counts": staged["counts"],
            "catalog_additions": additions,
            "catalog_updates": updates,
            "warnings": payload.get("warnings") or [],
            "validation": staged["validation"],
        }

    @classmethod
    def apply(cls, ifc_text: str, active_model: Dict[str, Any], home: str, store: IfcVersionStore,
              create_backup: bool = True, overwrite_catalog: bool = True,
              confirm_original: bool = False, display_name: Optional[str] = None) -> Dict[str, Any]:
        """Validate and write the imported IFC house & catalog into the active `home` only."""
        home_info = store.describe_home(home)
        if home_info["is_original"] and not confirm_original:
            return {"error": "Sicherheitsabfrage: Import ins Originalhaus muss ausdrücklich bestätigt werden"}
        payload = cls.extract_payload(ifc_text, active_model.get("elements"))
        if "error" in payload:
            return payload
        staged = cls._stage_and_validate(payload, home)
        if staged["validation"]["error_count"] > 0 and payload["mode"] == "weingaerten_lossless":
            return {"error": "Import abgebrochen: %d Modellfehler in der Vorschau" % staged["validation"]["error_count"],
                    "errors": staged["validation"]["errors"]}
        backup_entry = None
        if create_backup and isinstance(active_model.get("house"), dict):
            exported = IfcExporter().export(active_model, catalog_scope="used")
            if "ifc_text" in exported:
                backup_entry = store.save_export(
                    exported["ifc_text"], home,
                    str(active_model["house"].get("id") or "house"),
                    str(active_model["house"].get("name") or "Backup"),
                    exported["counts"], exported["catalog_counts"], exported["entity_count"],
                    name="Pre-Import Backup (%s)" % home_info["label"],
                    note="Automatisches Backup vor Import von %s" % payload["house"].get("name"),
                    catalog_scope="used", kind="backup",
                )
        written = cls._write_payload(payload, home, overwrite_catalog=overwrite_catalog)
        if display_name is not None:
            store.write_instance_display_name(home, display_name)
            home_info = store.describe_home(home)
        return {
            "ok": True,
            "mode": payload["mode"],
            "active_instance": home_info,
            "backup_version": backup_entry,
            "warnings": payload.get("warnings") or [],
            "written_files": written,
            "counts": staged["counts"],
            "validation": staged["validation"],
        }

    @classmethod
    def _stage_and_validate(cls, payload: Dict[str, Any], home: str) -> Dict[str, Any]:
        tmp = tempfile.mkdtemp(prefix="wg-ifc-stage-")
        try:
            for sub in ("schema", "reference"):
                src = os.path.join(home, "catalog", sub)
                if os.path.isdir(src):
                    shutil.copytree(src, os.path.join(tmp, "catalog", sub))
            src_cat = os.path.join(home, "catalog")
            for folder in list(CATALOG_FOLDERS.keys()) + list(TGA_FOLDERS.keys()):
                fsrc = os.path.join(src_cat, folder)
                if os.path.isdir(fsrc):
                    shutil.copytree(fsrc, os.path.join(tmp, "catalog", folder))
            cls._write_payload(payload, tmp, overwrite_catalog=True)
            model = ModelCache.load_and_compute(tmp)
            return {
                "counts": ElementCounter.counts(model),
                "validation": {
                    "ok": not model["errors"],
                    "error_count": len(model["errors"]),
                    "warning_count": len(model["warnings"]),
                    "errors": model["errors"][:15],
                },
            }
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @classmethod
    def _write_payload(cls, payload: Dict[str, Any], target_home: str, overwrite_catalog: bool) -> int:
        written = 0
        cat = payload.get("catalog") or {}
        for bucket in (cat.get("elements") or {}, cat.get("tga_elements") or {}):
            for ref, element in bucket.items():
                kind, ident = ref.split(":", 1)
                folder = ALL_CAT_FOLDERS.get(kind)
                if not folder:
                    continue
                path = os.path.join(target_home, "catalog", folder, ident + ".json")
                if overwrite_catalog or not os.path.isfile(path):
                    JsonFileWriter.write(path, element)
                    written += 1
        prop_keys = cat.get("property_keys")
        if isinstance(prop_keys, dict):
            JsonFileWriter.write(os.path.join(target_home, "catalog", "reference", "property-keys.json"), prop_keys)
            written += 1
        for sname, sdata in (cat.get("schemas") or {}).items():
            if isinstance(sname, str) and sname.endswith(".schema.json") and "/" not in sname and "\\" not in sname and isinstance(sdata, dict):
                spath = os.path.join(target_home, "catalog", "schema", sname)
                if cls._should_write_schema(spath, sdata, overwrite_catalog):
                    JsonFileWriter.write(spath, sdata)
                    written += 1
        written += cls._write_house_tree(payload, target_home)
        return written

    @staticmethod
    def _should_write_schema(spath: str, incoming: Dict[str, Any], overwrite_catalog: bool) -> bool:
        if not os.path.isfile(spath):
            return True
        if not overwrite_catalog:
            return False
        try:
            with open(spath, "r", encoding="utf-8") as handle:
                current = json.load(handle)
            return len(json.dumps(incoming, separators=(",", ":"))) > len(json.dumps(current, separators=(",", ":")))
        except Exception:
            return True

    @classmethod
    def _write_house_tree(cls, payload: Dict[str, Any], target_home: str) -> int:
        written = 0
        house_dir = os.path.join(target_home, "house")
        JsonFileWriter.write(os.path.join(house_dir, "house.json"), payload["house"])
        written += 1
        pen_path = os.path.join(house_dir, "penetrations.json")
        if payload.get("penetrations"):
            JsonFileWriter.write(pen_path, {"items": payload["penetrations"]})
            written += 1
        elif os.path.isfile(pen_path):
            os.remove(pen_path)
        written += cls._sync_json_folder(os.path.join(house_dir, "storeys"),
                                         {k: v for k, v in (payload.get("storeys") or {}).items()})
        tga = payload.get("tga") or {}
        for sub, key in (("runs", "runs"), ("terminals", "terminals"), ("parts", "parts")):
            items = {ref.split(":", 1)[1]: val for ref, val in (tga.get(key) or {}).items() if ":" in ref}
            written += cls._sync_json_folder(os.path.join(house_dir, "tga", sub), items)
        return written

    @staticmethod
    def _sync_json_folder(folder: str, items_by_id: Dict[str, Dict[str, Any]]) -> int:
        os.makedirs(folder, exist_ok=True)
        for name in os.listdir(folder):
            if name.endswith(".json") and name[:-5] not in items_by_id:
                os.remove(os.path.join(folder, name))
        count = 0
        for item_id, data in items_by_id.items():
            JsonFileWriter.write(os.path.join(folder, item_id + ".json"), data)
            count += 1
        return count
