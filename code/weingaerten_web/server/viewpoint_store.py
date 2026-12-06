"""Stores named 3D camera viewpoints per active HOME in `<home>/house/viewpoints.json`."""
import json
import logging
import math
import os
import threading
import uuid
from typing import Any, Dict, List, Optional, Tuple

from ..server_settings import ServerSettings

logger = logging.getLogger(__name__)

VIEWPOINTS_FILENAME = "viewpoints.json"
MAX_NAME_LENGTH = 80


def _is_vec3(value: Any) -> bool:
    return (isinstance(value, list) and len(value) == 3
            and all(isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) for n in value))


def _valid_camera(entry: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(entry, dict):
        return None
    pos, focus, zoom = entry.get("pos"), entry.get("focus"), entry.get("zoom")
    if not _is_vec3(pos) or not _is_vec3(focus):
        return None
    if math.dist(pos, focus) <= 1e-4:
        return None
    if not isinstance(zoom, (int, float)) or isinstance(zoom, bool) or not math.isfinite(zoom) or zoom <= 0:
        return None
    return {"pos": [float(c) for c in pos], "focus": [float(c) for c in focus], "zoom": float(zoom)}


def _valid_viewpoint(entry: Any) -> Optional[Dict[str, Any]]:
    cam = _valid_camera(entry)
    if cam is None:
        return None
    vp_id = str(entry.get("id") or "").strip()
    name = str(entry.get("name") or "").strip()
    if not vp_id or not name:
        return None
    return {"id": vp_id, "name": name[:MAX_NAME_LENGTH], **cam}


class ViewpointStore:
    """Thread-safe CRUD store for 3D camera viewpoints bound to the active HOME."""

    def __init__(self, settings: ServerSettings) -> None:
        self._settings = settings
        self._lock = threading.Lock()

    def _file_path(self) -> str:
        return os.path.join(self._settings.resolved_home(), "house", VIEWPOINTS_FILENAME)

    def handle_api(self, path: str, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Dispatch one `POST /api/viewpoints/*` request and return `(http_status, json_body)`."""
        if path == "/api/viewpoints/list":
            with self._lock:
                items, default_vp = self._read_unlocked()
            return 200, {"viewpoints": items, "default": default_vp}
        if path == "/api/viewpoints/save":
            return self.save_viewpoint(request)
        if path == "/api/viewpoints/delete":
            return self.delete_viewpoint(str(request.get("id") or "").strip())
        if path == "/api/viewpoints/set_default":
            return self.set_default(request)
        return 404, {"error": "not found"}

    def list_viewpoints(self) -> List[Dict[str, Any]]:
        """Return all valid viewpoints of the active HOME."""
        with self._lock:
            items, _ = self._read_unlocked()
            return items

    def get_default(self) -> Optional[Dict[str, Any]]:
        """Return the saved default/initial camera viewpoint of the active HOME, or None."""
        with self._lock:
            _, default_vp = self._read_unlocked()
            return default_vp

    def set_default(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Save the current camera view as the default/initial viewpoint of the active HOME."""
        pos, focus, zoom = request.get("pos"), request.get("focus"), request.get("zoom")
        if not _is_vec3(pos) or not _is_vec3(focus) or math.dist(pos, focus) <= 1e-4:
            return 400, {"error": "Ungültige Kameraposition oder Blickrichtung."}
        if not isinstance(zoom, (int, float)) or isinstance(zoom, bool) or not math.isfinite(zoom) or zoom <= 0:
            return 400, {"error": "Ungültiger Zoom-Wert."}
        default_vp = {"pos": [float(c) for c in pos], "focus": [float(c) for c in focus], "zoom": float(zoom)}
        with self._lock:
            items, _ = self._read_unlocked()
            self._write_unlocked(items, default_vp)
            return 200, {"ok": True, "default": default_vp}

    def save_viewpoint(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Create a new viewpoint or overwrite an existing one with the same name."""
        name = str(request.get("name") or "").strip()
        if not name:
            return 400, {"error": "Name darf nicht leer sein."}
        if len(name) > MAX_NAME_LENGTH:
            return 400, {"error": f"Name darf maximal {MAX_NAME_LENGTH} Zeichen lang sein."}
        pos, focus, zoom = request.get("pos"), request.get("focus"), request.get("zoom")
        if not _is_vec3(pos) or not _is_vec3(focus) or math.dist(pos, focus) <= 1e-4:
            return 400, {"error": "Ungültige Kameraposition oder Blickrichtung."}
        if not isinstance(zoom, (int, float)) or isinstance(zoom, bool) or not math.isfinite(zoom) or zoom <= 0:
            return 400, {"error": "Ungültiger Zoom-Wert."}
        with self._lock:
            items, default_vp = self._read_unlocked()
            existing = next((v for v in items if v["name"].casefold() == name.casefold()), None)
            vp_id = existing["id"] if existing else uuid.uuid4().hex[:10]
            saved = {"id": vp_id, "name": name,
                     "pos": [float(c) for c in pos], "focus": [float(c) for c in focus], "zoom": float(zoom)}
            if existing is not None:
                items = [saved if v["id"] == vp_id else v for v in items]
            else:
                items.append(saved)
            self._write_unlocked(items, default_vp)
            return 200, {"ok": True, "viewpoint": saved, "viewpoints": items}

    def delete_viewpoint(self, vp_id: str) -> Tuple[int, Dict[str, Any]]:
        """Delete a viewpoint by id from the active HOME."""
        if not vp_id:
            return 400, {"error": "Standort-ID fehlt."}
        with self._lock:
            items, default_vp = self._read_unlocked()
            remaining = [v for v in items if v["id"] != vp_id]
            if len(remaining) == len(items):
                return 404, {"error": "Standort nicht gefunden."}
            self._write_unlocked(remaining, default_vp)
            return 200, {"ok": True, "viewpoints": remaining}

    def _read_unlocked(self) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
        path = self._file_path()
        if not os.path.isfile(path):
            return [], None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except Exception as exc:
            logger.warning("Could not read %s: %s", path, exc)
            return [], None
        if not isinstance(data, dict):
            return [], None
        raw_list = data.get("viewpoints")
        items = ([vp for vp in (_valid_viewpoint(item) for item in raw_list) if vp is not None]
                 if isinstance(raw_list, list) else [])
        default_vp = _valid_camera(data.get("default"))
        return items, default_vp

    def _write_unlocked(self, items: List[Dict[str, Any]],
                        default_vp: Optional[Dict[str, Any]] = None) -> None:
        path = self._file_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload: Dict[str, Any] = {"viewpoints": items}
        if default_vp is not None:
            payload["default"] = default_vp
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
