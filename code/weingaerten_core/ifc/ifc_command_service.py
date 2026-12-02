"""Dispatches IFC core commands (`IFC_LIST`, `IFC_EXPORT`, `IFC_UPLOAD`, `IFC_PREVIEW`, `IFC_IMPORT`, `IFC_CHECK`, `IFC_DELETE`, `IFC_DOWNLOAD`)."""
import logging
from typing import Any, Dict

from ..model.model_cache import ModelCache
from .ifc_completeness import IfcCompletenessChecker
from .ifc_exporter import IfcExporter
from .ifc_importer import IfcImporter
from .ifc_version_store import IfcVersionStore
from .step_parser import StepParser

logger = logging.getLogger(__name__)


class IfcCommandService:
    """Executes all IFC read and write commands against `ModelCache` and `IfcVersionStore`."""

    def __init__(self, cache: ModelCache) -> None:
        """Args:
            cache: shared `ModelCache` whose lock serializes writes and cache invalidation.
        """
        self._cache = cache

    @staticmethod
    def _store() -> IfcVersionStore:
        return IfcVersionStore()

    def handle(self, command: str, request: Dict[str, Any], model: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch one `IFC_*` command and return the JSON-serializable answer."""
        store = self._store()
        home = model["home"]
        if command == "IFC_LIST":
            return {"active_instance": store.describe_home(home), "versions": store.list_versions(),
                    "store_dir": store.store_dir}
        if command == "IFC_DOWNLOAD":
            return self._download(store, request)
        if command == "IFC_EXPORT":
            return self._export(store, request, model, home)
        if command == "IFC_UPLOAD":
            return self._upload(store, request)
        if command == "IFC_PREVIEW":
            return self._preview(store, request, model, home)
        if command == "IFC_IMPORT":
            return self._import(store, request, model, home)
        if command == "IFC_CHECK":
            return self._check(store, request, model)
        if command == "IFC_DELETE":
            vid = str(request.get("id") or "")
            if not store.delete_version(vid):
                return {"error": "Version unbekannt: " + vid}
            return {"deleted": True, "id": vid}
        return {"error": "unknown command"}

    @staticmethod
    def _download(store: IfcVersionStore, request: Dict[str, Any]) -> Dict[str, Any]:
        vid = str(request.get("id") or "")
        entry = store.get_entry(vid)
        text = store.read_ifc(vid) if entry else None
        if not entry or text is None:
            return {"error": "Version unbekannt: " + vid}
        return {"id": vid, "filename": entry["file"], "content": text}

    @staticmethod
    def _export(store: IfcVersionStore, request: Dict[str, Any], model: Dict[str, Any], home: str) -> Dict[str, Any]:
        scope = request.get("catalog_scope") or "used"
        if scope not in ("used", "full"):
            return {"error": "ungültiger catalog_scope"}
        exported = IfcExporter().export(model, catalog_scope=scope)
        if "error" in exported:
            return exported
        house = model.get("house") or {}
        entry = store.save_export(
            exported["ifc_text"], home, str(house.get("id") or "house"), str(house.get("name") or "Haus"),
            exported["counts"], exported["catalog_counts"], exported["entity_count"],
            name=str(request.get("name") or ""), note=str(request.get("note") or ""),
            catalog_scope=scope, kind="export",
        )
        return {"ok": True, "version": entry}

    @staticmethod
    def _upload(store: IfcVersionStore, request: Dict[str, Any]) -> Dict[str, Any]:
        content = request.get("content")
        filename = str(request.get("filename") or "upload.ifc")
        if not isinstance(content, str) or not content.strip():
            return {"error": "IFC-Dateiinhalt fehlt"}
        parsed = StepParser.parse(content)
        check = StepParser.validate_structure(parsed)
        if not check["ok"]:
            return {"error": "Ungültige IFC4-Datei: " + "; ".join(check["errors"][:3])}
        entry = store.save_upload(content, filename, name=str(request.get("name") or ""),
                                  note=str(request.get("note") or ""),
                                  entity_count=check["entity_count"],
                                  source_house_name=parsed["header"].get("file_name", ""))
        return {"ok": True, "version": entry}

    @classmethod
    def _resolve_ifc_text(cls, store: IfcVersionStore, request: Dict[str, Any]) -> tuple:
        if isinstance(request.get("id"), str) and request["id"]:
            text = store.read_ifc(request["id"])
            if text is None:
                return None, {"error": "Version unbekannt: " + request["id"]}
            return text, None
        if isinstance(request.get("content"), str) and request["content"].strip():
            return request["content"], None
        return None, {"error": "id oder content fehlt"}

    @classmethod
    def _preview(cls, store: IfcVersionStore, request: Dict[str, Any], model: Dict[str, Any], home: str) -> Dict[str, Any]:
        text, err = cls._resolve_ifc_text(store, request)
        if err:
            return err
        return IfcImporter.preview(text, model, home, store)

    def _import(self, store: IfcVersionStore, request: Dict[str, Any], model: Dict[str, Any], home: str) -> Dict[str, Any]:
        text, err = self._resolve_ifc_text(store, request)
        if err:
            return err
        display_name = request.get("display_name") if isinstance(request.get("display_name"), str) else None
        with self._cache.lock:
            result = IfcImporter.apply(
                text, model, home, store,
                create_backup=bool(request.get("create_backup", True)),
                overwrite_catalog=bool(request.get("overwrite_catalog", True)),
                confirm_original=bool(request.get("confirm_original", False)),
                display_name=display_name,
            )
            if result.get("ok"):
                self._cache.invalidate()
        return result

    @classmethod
    def _check(cls, store: IfcVersionStore, request: Dict[str, Any], model: Dict[str, Any]) -> Dict[str, Any]:
        text, err = cls._resolve_ifc_text(store, request)
        if err:
            return err
        return IfcCompletenessChecker.check(text, model)
