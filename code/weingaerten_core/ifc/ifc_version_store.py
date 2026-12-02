"""Central IFC version store (`ifc-versions/`): shared across Original and Trainingshaus instances."""
import datetime
import hashlib
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from ..constants import ID_RE
from ..editing.json_file_writer import JsonFileWriter

logger = logging.getLogger(__name__)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DEFAULT_IFC_DIR = os.path.join(PROJECT_ROOT, "ifc-versions")
ORIGINAL_ROOT = os.path.join(PROJECT_ROOT, "homes", "original")
TRAINING_ROOT = os.path.join(PROJECT_ROOT, "homes", "training")
SLUG_RE = re.compile(r"[^a-z0-9]+")


class IfcVersionStore:
    """Manages versioned `.ifc` exports, uploads and pre-import backups in `ifc-versions/manifest.json`."""

    def __init__(self, store_dir: Optional[str] = None) -> None:
        """Args:
            store_dir: override folder; defaults to `WEINGAERTEN_IFC_DIR` or `<project_root>/ifc-versions`.
        """
        self._dir = os.path.abspath(store_dir or os.environ.get("WEINGAERTEN_IFC_DIR") or DEFAULT_IFC_DIR)
        self._manifest_path = os.path.join(self._dir, "manifest.json")

    @property
    def store_dir(self) -> str:
        """Return the active IFC version storage directory."""
        return self._dir

    @staticmethod
    def instance_path(home: str) -> str:
        """Return the path to `house/instance.json` inside `home`."""
        return os.path.join(os.path.abspath(home), "house", "instance.json")

    @classmethod
    def read_instance_display_name(cls, home: str) -> str:
        """Read an optional custom `display_name` from `house/instance.json`."""
        path = cls.instance_path(home)
        if not os.path.isfile(path):
            return ""
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            name = data.get("display_name") if isinstance(data, dict) else ""
            return name.strip() if isinstance(name, str) else ""
        except Exception:
            return ""

    @classmethod
    def write_instance_display_name(cls, home: str, display_name: str) -> None:
        """Persist or clear the custom `display_name` in `house/instance.json`."""
        path = cls.instance_path(home)
        cleaned = display_name.strip()
        if cleaned:
            JsonFileWriter.write(path, {"display_name": cleaned})
        elif os.path.isfile(path):
            os.remove(path)

    @classmethod
    def describe_home(cls, home: str) -> Dict[str, Any]:
        """Classify a `WEINGAERTEN_HOME` path as Original, Trainingshaus, or external instance."""
        norm_home = os.path.normcase(os.path.abspath(home))
        is_original = norm_home == os.path.normcase(os.path.abspath(ORIGINAL_ROOT))
        is_training = norm_home == os.path.normcase(os.path.abspath(TRAINING_ROOT))
        if is_original:
            label = "Original"
            default_display = "Original"
        elif is_training:
            label = "Trainingshaus"
            default_display = "Training"
        else:
            base = os.path.basename(os.path.abspath(home))
            label = "Instanz (%s)" % base
            default_display = base
        display_name = cls.read_instance_display_name(home) or default_display
        return {"home": os.path.abspath(home), "is_original": is_original,
                "is_training": is_training, "label": label,
                "default_display_name": default_display, "display_name": display_name}

    def list_versions(self) -> List[Dict[str, Any]]:
        """Return all stored versions sorted newest first."""
        manifest = self._read_manifest()
        return list(reversed(manifest["versions"]))

    def get_entry(self, version_id: str) -> Optional[Dict[str, Any]]:
        """Return the manifest entry for `version_id`, or None if missing."""
        if not ID_RE.match(version_id):
            return None
        for entry in self._read_manifest()["versions"]:
            if entry.get("id") == version_id:
                return entry
        return None

    def read_ifc(self, version_id: str) -> Optional[str]:
        """Read the `.ifc` text for `version_id`, or None if missing."""
        entry = self.get_entry(version_id)
        if not entry:
            return None
        path = os.path.join(self._dir, entry["file"])
        if not os.path.isfile(path):
            return None
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()

    def save_export(self, ifc_text: str, home: str, house_id: str, house_name: str,
                    counts: Dict[str, int], catalog_counts: Dict[str, int], entity_count: int,
                    name: str = "", note: str = "", catalog_scope: str = "used",
                    kind: str = "export") -> Dict[str, Any]:
        """Store a newly exported (or pre-import backup) IFC4 file as a new numbered version."""
        info = self.describe_home(home)
        return self._write_version(
            ifc_text=ifc_text, kind=kind, source_label=info["label"], source_home=info["home"],
            source_house_id=house_id, source_house_name=house_name, catalog_scope=catalog_scope,
            name=name, note=note, counts=counts, catalog_counts=catalog_counts, entity_count=entity_count,
        )

    def save_upload(self, ifc_text: str, filename: str, name: str = "", note: str = "",
                    entity_count: int = 0, source_house_name: str = "") -> Dict[str, Any]:
        """Store an uploaded external `.ifc` file in the central version store."""
        stem = os.path.splitext(os.path.basename(filename or "upload.ifc"))[0]
        return self._write_version(
            ifc_text=ifc_text, kind="upload", source_label="Upload", source_home="",
            source_house_id=SLUG_RE.sub("-", stem.lower()).strip("-") or "upload",
            source_house_name=source_house_name or stem, catalog_scope="external",
            name=name or stem, note=note, counts={}, catalog_counts={}, entity_count=entity_count,
        )

    def delete_version(self, version_id: str) -> bool:
        """Delete a stored version entry and its `.ifc` file."""
        if not ID_RE.match(version_id):
            return False
        manifest = self._read_manifest()
        kept: List[Dict[str, Any]] = []
        removed: Optional[Dict[str, Any]] = None
        for entry in manifest["versions"]:
            if entry.get("id") == version_id:
                removed = entry
            else:
                kept.append(entry)
        if removed is None:
            return False
        manifest["versions"] = kept
        JsonFileWriter.write(self._manifest_path, manifest)
        ifc_path = os.path.join(self._dir, removed["file"])
        if os.path.isfile(ifc_path):
            os.remove(ifc_path)
        logger.info("deleted IFC version %s", version_id)
        return True

    def _write_version(self, **fields: Any) -> Dict[str, Any]:
        os.makedirs(self._dir, exist_ok=True)
        manifest = self._read_manifest()
        seq = int(manifest.get("next_seq", 1))
        manifest["next_seq"] = seq + 1
        now = datetime.datetime.now()
        slug_src = SLUG_RE.sub("-", (fields["source_house_id"] or "house").lower()).strip("-") or "house"
        version_id = "v%03d-%s-%s" % (seq, now.strftime("%Y%m%d-%H%M%S"), slug_src)
        filename = version_id + ".ifc"
        raw_bytes = fields["ifc_text"].encode("utf-8")
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        ifc_path = os.path.join(self._dir, filename)
        tmp = ifc_path + ".tmp"
        with open(tmp, "wb") as handle:
            handle.write(raw_bytes)
        os.replace(tmp, ifc_path)
        entry = {
            "id": version_id,
            "version": "v%d" % seq,
            "name": fields["name"] or ("%s %s" % (fields["source_label"], "v%d" % seq)),
            "note": fields["note"],
            "kind": fields["kind"],
            "created_at": now.isoformat(timespec="seconds"),
            "source_label": fields["source_label"],
            "source_home": fields["source_home"],
            "source_house_id": fields["source_house_id"],
            "source_house_name": fields["source_house_name"],
            "catalog_scope": fields["catalog_scope"],
            "file": filename,
            "size_bytes": len(raw_bytes),
            "sha256": sha256,
            "entity_count": fields["entity_count"],
            "counts": fields["counts"],
            "catalog_counts": fields["catalog_counts"],
        }
        manifest["versions"].append(entry)
        JsonFileWriter.write(self._manifest_path, manifest)
        logger.info("saved IFC version %s (%d bytes)", version_id, len(raw_bytes))
        return entry

    def _read_manifest(self) -> Dict[str, Any]:
        if not os.path.isfile(self._manifest_path):
            return {"next_seq": 1, "versions": []}
        with open(self._manifest_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict) or not isinstance(data.get("versions"), list):
            return {"next_seq": 1, "versions": []}
        return data
