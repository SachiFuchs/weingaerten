"""HOME-bound CRUD and auto-discovery store for real house/renovation photos (`house/photos/photos.json`)."""
import hashlib
import logging
import os
import threading
from typing import Any, Dict, List, Optional, Tuple

from ..server_settings import ServerSettings
from .house_photo_fs import HousePhotoFs
from .house_photo_validator import (
    AREA_IDS,
    HousePhotoValidator,
    MAX_COMMENT_LEN,
    MAX_IMAGE_BYTES,
    MAX_THUMB_BYTES,
    MAX_TITLE_LEN,
    PHOTO_ID_RE,
    REF_KEYS,
    SAFE_DATE_RE,
)

logger = logging.getLogger(__name__)


class HousePhotoStore:
    """Thread-safe CRUD and folder-discovery store for real house photos bound to the active HOME."""

    def __init__(self, settings: ServerSettings) -> None:
        """Args:
            settings: server settings providing `resolved_home()`.
        """
        self._settings = settings
        self._lock = threading.Lock()

    def photos_dir(self) -> str:
        """Return the absolute `<active_home>/house/photos` directory."""
        return os.path.abspath(os.path.join(self._settings.resolved_home(), "house", "photos"))

    def handle_api(self, path: str, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Dispatch one `POST /api/photos/*` request and return `(http_status, json_body)`."""
        if path == "/api/photos/list":
            return 200, {"photos": self.list_photos(), "photos_dir": self.photos_dir()}
        if path == "/api/photos/upload":
            return self.upload_photo(request)
        if path == "/api/photos/update":
            return self.update_photos(request)
        if path == "/api/photos/camera":
            return self.set_camera(request)
        if path == "/api/photos/thumb":
            return self.save_thumb(request)
        if path == "/api/photos/delete":
            return self.delete_photos(request)
        return 404, {"error": "not found"}

    def list_photos(self) -> List[Dict[str, Any]]:
        """Sync `house/photos/` (auto-discover new files) and return enriched photo entries."""
        with self._lock:
            root = self.photos_dir()
            items = HousePhotoFs.sync_folder(root)
            return [HousePhotoFs.enrich(root, item) for item in items]

    def resolve_photo_file(self, photo_id: str, thumb: bool = False) -> Optional[Tuple[str, str]]:
        """Resolve `(abs_path, content_type)` for a photo id or its cached thumbnail."""
        if not PHOTO_ID_RE.match(photo_id):
            return None
        with self._lock:
            root = self.photos_dir()
            entry = next((p for p in HousePhotoFs.read_entries(root) if p["id"] == photo_id), None)
            if entry is None:
                return None
            return HousePhotoFs.resolve_safe_path(root, entry, thumb)

    def upload_photo(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Store an uploaded base64 image in `house/photos/` with duplicate handling (`reject`|`skip`|`overwrite`)."""
        rel_path = HousePhotoValidator.sanitize_upload_name(
            str(request.get("filename") or ""), str(request.get("subfolder") or "")
        )
        if not rel_path:
            return 400, {"error": "Ungültiger Dateiname oder nicht unterstütztes Bildformat (jpg, png, webp)."}
        on_duplicate = str(request.get("on_duplicate") or "reject").strip().lower()
        if on_duplicate not in ("reject", "skip", "overwrite"):
            return 400, {"error": "Ungültiger Duplikat-Modus (erlaubt: reject, skip, overwrite)."}
        raw_img, err = HousePhotoValidator.decode_base64(request.get("data_b64"), MAX_IMAGE_BYTES)
        if err or raw_img is None:
            return 400, {"error": err or "Ungültige Bilddaten."}
        thumb_bytes: Optional[bytes] = None
        if request.get("thumb_b64"):
            thumb_bytes, thumb_err = HousePhotoValidator.decode_base64(request.get("thumb_b64"), MAX_THUMB_BYTES)
            if thumb_err:
                thumb_bytes = None
        digest = hashlib.sha256(raw_img).hexdigest()
        with self._lock:
            root = self.photos_dir()
            items = HousePhotoFs.sync_folder(root)
            dup = self._find_duplicate(items, rel_path, digest)
            if dup is not None:
                return self._handle_duplicate(root, items, dup, raw_img, thumb_bytes, digest, on_duplicate)
            abs_file = os.path.join(root, *rel_path.split("/"))
            os.makedirs(os.path.dirname(abs_file), exist_ok=True)
            with open(abs_file, "wb") as handle:
                handle.write(raw_img)
            entry = HousePhotoFs.build_entry(rel_path, abs_file)
            self._apply_upload_metadata(entry, request)
            if thumb_bytes is not None:
                HousePhotoFs.write_thumb(root, entry["id"], thumb_bytes)
            items.append(entry)
            HousePhotoFs.write_entries(root, items)
            logger.info("Uploaded house photo %s -> %s", entry["id"], rel_path)
            return 200, {"ok": True, "photo": HousePhotoFs.enrich(root, entry),
                         "photos": [HousePhotoFs.enrich(root, i) for i in items]}

    @staticmethod
    def _find_duplicate(items: List[Dict[str, Any]], rel_path: str, digest: str) -> Optional[Dict[str, Any]]:
        rel_cf = rel_path.casefold()
        for entry in items:
            if entry["file"].casefold() == rel_cf:
                return entry
            if digest and entry.get("sha256") == digest:
                return entry
        return None

    @staticmethod
    def _handle_duplicate(root: str, items: List[Dict[str, Any]], existing: Dict[str, Any], raw_img: bytes,
                          thumb_bytes: Optional[bytes], digest: str, mode: str) -> Tuple[int, Dict[str, Any]]:
        if mode == "reject":
            return 409, {"error": f"Foto existiert bereits: {existing['file']}",
                         "duplicate": True, "existing_id": existing["id"], "existing_file": existing["file"]}
        if mode == "skip":
            return 200, {"ok": True, "skipped": True, "photo": HousePhotoFs.enrich(root, existing),
                         "photos": [HousePhotoFs.enrich(root, i) for i in items]}
        HousePhotoFs.overwrite_file(root, existing, raw_img, thumb_bytes, digest)
        HousePhotoFs.write_entries(root, items)
        logger.info("Overwrote house photo %s -> %s", existing["id"], existing["file"])
        return 200, {"ok": True, "overwritten": True, "photo": HousePhotoFs.enrich(root, existing),
                     "photos": [HousePhotoFs.enrich(root, i) for i in items]}

    def update_photos(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Apply single or bulk metadata updates (`mode`: `replace`|`add`, `comment_mode`: `replace`|`append`|`keep`)."""
        ids = HousePhotoValidator.normalize_str_list(request.get("ids"))
        if not ids:
            return 400, {"error": "Keine Foto-IDs angegeben."}
        mode = str(request.get("mode") or "replace").strip().lower()
        if mode not in ("replace", "add"):
            return 400, {"error": "Ungültiger Modus (erlaubt: replace, add)."}
        comment_mode = str(request.get("comment_mode") or mode).strip().lower()
        if comment_mode not in ("replace", "append", "keep"):
            comment_mode = "replace"
        with self._lock:
            root = self.photos_dir()
            items = HousePhotoFs.sync_folder(root)
            id_set = set(ids)
            updated_ids = [entry["id"] for entry in items if entry["id"] in id_set and self._apply_patch(entry, request, mode, comment_mode)]
            if not updated_ids:
                return 404, {"error": "Keine passenden Fotos gefunden."}
            HousePhotoFs.write_entries(root, items)
            return 200, {"ok": True, "updated": updated_ids, "photos": [HousePhotoFs.enrich(root, i) for i in items]}

    def set_camera(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Set, merge, or clear the 3D camera pose (`pos`, `focus`, `zoom`, `source`, `layers`) of one photo."""
        photo_id = str(request.get("id") or "").strip()
        if not PHOTO_ID_RE.match(photo_id):
            return 400, {"error": "Ungültige Foto-ID."}
        camera, err = HousePhotoValidator.validate_camera(request.get("camera"))
        if err:
            return 400, {"error": err}
        force = bool(request.get("force"))
        with self._lock:
            root = self.photos_dir()
            items = HousePhotoFs.sync_folder(root)
            target = next((p for p in items if p["id"] == photo_id), None)
            if target is None:
                return 404, {"error": "Foto nicht gefunden."}
            existing = target.get("camera")
            if (isinstance(existing, dict) and isinstance(camera, dict)
                    and existing.get("source") == "manual" and camera.get("source") == "ai" and not force):
                return 409, {"error": "Manuell gesetzte 3D-Kamera wird nicht automatisch überschrieben (force=true zum Überschreiben)."}
            if isinstance(existing, dict) and isinstance(camera, dict):
                merged = dict(existing)
                merged.update(camera)
                if "layers" not in camera and "layers" in existing:
                    merged["layers"] = existing["layers"]
                if not camera.get("note") and existing.get("note"):
                    merged["note"] = existing["note"]
                target["camera"] = merged
            else:
                target["camera"] = camera
            HousePhotoFs.write_entries(root, items)
            return 200, {"ok": True, "photo": HousePhotoFs.enrich(root, target),
                         "photos": [HousePhotoFs.enrich(root, i) for i in items]}

    def save_thumb(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Persist a browser-generated JPEG thumbnail for an existing photo."""
        photo_id = str(request.get("id") or "").strip()
        if not PHOTO_ID_RE.match(photo_id):
            return 400, {"error": "Ungültige Foto-ID."}
        raw, err = HousePhotoValidator.decode_base64(request.get("thumb_b64"), MAX_THUMB_BYTES)
        if err or raw is None:
            return 400, {"error": err or "Ungültiges Thumbnail."}
        with self._lock:
            root = self.photos_dir()
            if not any(p["id"] == photo_id for p in HousePhotoFs.read_entries(root)):
                return 404, {"error": "Foto nicht gefunden."}
            HousePhotoFs.write_thumb(root, photo_id, raw)
            return 200, {"ok": True, "id": photo_id}

    def delete_photos(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Soft-delete photos: move originals to `_trash/`, remove thumbs and drop metadata entries."""
        ids = HousePhotoValidator.normalize_str_list(request.get("ids"))
        if not ids:
            return 400, {"error": "Keine Foto-IDs zum Löschen angegeben."}
        with self._lock:
            root = self.photos_dir()
            items = HousePhotoFs.sync_folder(root)
            id_set = set(ids)
            removed = [p for p in items if p["id"] in id_set]
            if not removed:
                return 404, {"error": "Keine passenden Fotos gefunden."}
            remaining = [p for p in items if p["id"] not in id_set]
            for entry in removed:
                HousePhotoFs.move_to_trash(root, entry)
            HousePhotoFs.write_entries(root, remaining)
            logger.info("Moved %d house photo(s) to _trash", len(removed))
            return 200, {"ok": True, "deleted": [p["id"] for p in removed],
                         "photos": [HousePhotoFs.enrich(root, i) for i in remaining]}

    @staticmethod
    def _apply_upload_metadata(entry: Dict[str, Any], request: Dict[str, Any]) -> None:
        if request.get("title"):
            entry["title"] = str(request["title"]).strip()[:MAX_TITLE_LEN]
        if request.get("comment"):
            entry["comment"] = str(request["comment"]).strip()[:MAX_COMMENT_LEN]
        if isinstance(request.get("rooms"), list):
            entry["rooms"] = HousePhotoValidator.normalize_str_list(request["rooms"])
        if isinstance(request.get("areas"), list):
            entry["areas"] = HousePhotoValidator.normalize_str_list(request["areas"], AREA_IDS)

    @classmethod
    def _apply_patch(cls, entry: Dict[str, Any], req: Dict[str, Any], mode: str, comment_mode: str) -> bool:
        if "title" in req and req["title"] is not None:
            entry["title"] = str(req["title"]).strip()[:MAX_TITLE_LEN]
        if "taken_at" in req and isinstance(req["taken_at"], str):
            val = req["taken_at"].strip()
            if not val or SAFE_DATE_RE.match(val):
                entry["taken_at"] = val
        if "comment" in req and req["comment"] is not None and comment_mode != "keep":
            text = str(req["comment"]).strip()[:MAX_COMMENT_LEN]
            if comment_mode == "append" and text:
                entry["comment"] = (f"{entry['comment']}\n{text}" if entry["comment"] else text)[:MAX_COMMENT_LEN]
            elif comment_mode == "replace":
                entry["comment"] = text
        if "rooms" in req and isinstance(req["rooms"], list):
            entry["rooms"] = cls._merge_list(entry["rooms"], HousePhotoValidator.normalize_str_list(req["rooms"]), mode)
        if "areas" in req and isinstance(req["areas"], list):
            entry["areas"] = cls._merge_list(entry["areas"], HousePhotoValidator.normalize_str_list(req["areas"], AREA_IDS), mode)
        if "refs" in req and isinstance(req["refs"], dict):
            normalized = HousePhotoValidator.normalize_refs(req["refs"])
            for key in REF_KEYS:
                if key in req["refs"]:
                    entry["refs"][key] = cls._merge_list(entry["refs"].get(key, []), normalized[key], mode)
        return True

    @staticmethod
    def _merge_list(existing: List[str], incoming: List[str], mode: str) -> List[str]:
        if mode == "replace":
            return incoming
        seen = set(existing)
        return existing + [x for x in incoming if x not in seen]
