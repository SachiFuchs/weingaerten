"""Manages homes under `<project_root>/homes/`: list, switch, rename, clone, create and delete."""
import logging
import os
import shutil
import threading
from typing import Any, Dict, List, Optional, Tuple

from ..constants import ID_RE
from ..server_settings import ServerSettings
from .home_lock import HomeAlreadyRunningError, HomeLock
from .home_scaffolder import HomeScaffolder

logger = logging.getLogger(__name__)

PROTECTED_IDS = ("original",)


class HomeManager:
    """Thread-safe lifecycle manager for homes and the active server `HomeLock`."""

    def __init__(self, settings: ServerSettings, active_lock: Optional[HomeLock] = None) -> None:
        """Args:
            settings: server settings providing `project_root`, `port` and `resolved_home()`.
            active_lock: already acquired `HomeLock` of the running process, if any.
        """
        self._settings = settings
        self._lock = threading.Lock()
        self._home_lock = active_lock

    @property
    def homes_root(self) -> str:
        """Return the absolute `<project_root>/homes` directory."""
        return os.path.abspath(os.path.join(self._settings.project_root, "homes"))

    def release(self) -> None:
        """Release the currently held OS-level `HomeLock` (call on server shutdown)."""
        with self._lock:
            if self._home_lock is not None:
                self._home_lock.release()
                self._home_lock = None

    def handle_api(self, path: str, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Dispatch one `POST /api/homes/*` request and return `(http_status, json_body)`."""
        if path == "/api/homes/list":
            return 200, self.list_homes()
        if path == "/api/homes/switch":
            return self.switch(str(request.get("id") or ""))
        if path == "/api/homes/rename":
            return self.rename(request)
        if path == "/api/homes/clone":
            return self.clone(request)
        if path == "/api/homes/create":
            return self.create(request)
        if path == "/api/homes/delete":
            return self.delete(str(request.get("id") or ""), str(request.get("confirm_id") or ""))
        return 404, {"error": "not found"}

    def list_homes(self) -> Dict[str, Any]:
        """Return metadata of all homes in `homes/` plus the currently active home info."""
        with self._lock:
            return self._list_unlocked()

    def switch(self, home_id: str) -> Tuple[int, Dict[str, Any]]:
        """Switch `WEINGAERTEN_HOME` and the `HomeLock` to `homes/<home_id>`."""
        with self._lock:
            return self._switch_unlocked(home_id)

    def rename(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Rename a home's display name, optional house name, and optional folder slug."""
        home_id = str(request.get("id") or "").strip()
        new_id = str(request.get("new_id") or home_id).strip()
        display_name = str(request.get("display_name") or "").strip()
        house_name = str(request.get("house_name") or "").strip() if request.get("house_name") is not None else None
        if not ID_RE.match(home_id) or not ID_RE.match(new_id):
            return 400, {"error": "Ungültige Home-ID (nur Kleinbuchstaben, Ziffern und Bindestrich erlaubt)."}
        if not display_name:
            return 400, {"error": "Anzeigename darf nicht leer sein."}
        with self._lock:
            src = self._home_path(home_id)
            if not os.path.isdir(src):
                return 404, {"error": "Home unbekannt: " + home_id}
            is_active = self._is_active_path(src)
            if not is_active and HomeLock.check_running(src) is not None:
                return 409, {"error": "Home läuft aktuell auf einem anderen Server-Port."}
            target = src
            if new_id != home_id:
                if home_id in PROTECTED_IDS:
                    return 400, {"error": "Der Ordnername von 'original' ist geschützt."}
                target = self._home_path(new_id)
                if os.path.exists(target):
                    return 409, {"error": "Ziel-ID existiert bereits: " + new_id}
                err = self._rename_folder_unlocked(src, target, is_active)
                if err:
                    return 409, {"error": err}
            HomeScaffolder.write_json(os.path.join(target, "house", "instance.json"), {"display_name": display_name})
            if house_name:
                HomeScaffolder.update_house_name(target, house_name)
            return 200, {"ok": True, "id": new_id, "homes": self._list_unlocked()}

    def clone(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Clone an existing home into `homes/<target_id>` and optionally switch to it."""
        source_id = str(request.get("source_id") or "").strip()
        target_id = str(request.get("target_id") or "").strip()
        display_name = str(request.get("display_name") or "").strip()
        house_name = str(request.get("house_name") or "").strip()
        do_switch = bool(request.get("switch", False))
        if not ID_RE.match(source_id) or not ID_RE.match(target_id):
            return 400, {"error": "Ungültige Home-ID (nur Kleinbuchstaben, Ziffern und Bindestrich erlaubt)."}
        if not display_name:
            return 400, {"error": "Anzeigename für den Klon fehlt."}
        with self._lock:
            src, dst = self._home_path(source_id), self._home_path(target_id)
            if not os.path.isdir(src):
                return 404, {"error": "Quell-Home unbekannt: " + source_id}
            if os.path.exists(dst):
                return 409, {"error": "Ziel-ID existiert bereits: " + target_id}
            shutil.copytree(src, dst)
            HomeScaffolder.write_json(os.path.join(dst, "house", "instance.json"), {"display_name": display_name})
            if house_name:
                HomeScaffolder.update_house_name(dst, house_name)
            if do_switch:
                status, payload = self._switch_unlocked(target_id)
                if status != 200:
                    return status, payload
            return 200, {"ok": True, "id": target_id, "switched": do_switch, "homes": self._list_unlocked()}

    def create(self, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Create a new valid home from initial parameters and optionally switch to it."""
        params, error = HomeScaffolder.parse_params(request)
        if error:
            return 400, {"error": error}
        do_switch = bool(request.get("switch", False))
        with self._lock:
            target = self._home_path(params["id"])
            if os.path.exists(target):
                return 409, {"error": "Home-ID existiert bereits: " + params["id"]}
            template = self._template_home()
            if not template:
                return 500, {"error": "Kein Vorlagen-Home für Schemas/Katalog gefunden."}
            HomeScaffolder(template).create(target, params)
            if do_switch:
                status, payload = self._switch_unlocked(params["id"])
                if status != 200:
                    return status, payload
            return 200, {"ok": True, "id": params["id"], "switched": do_switch, "homes": self._list_unlocked()}

    def delete(self, home_id: str, confirm_id: str) -> Tuple[int, Dict[str, Any]]:
        """Delete an inactive, unlocked, non-protected home directory."""
        home_id = home_id.strip()
        if not ID_RE.match(home_id):
            return 400, {"error": "Ungültige Home-ID."}
        if confirm_id.strip() != home_id:
            return 400, {"error": "Bestätigungs-ID stimmt nicht überein."}
        if home_id in PROTECTED_IDS:
            return 400, {"error": "Das Original-Home ('original') ist vor dem Löschen geschützt."}
        with self._lock:
            target = self._home_path(home_id)
            if not os.path.isdir(target):
                return 404, {"error": "Home unbekannt: " + home_id}
            if self._is_active_path(target):
                return 400, {"error": "Das aktuell aktive Home kann nicht gelöscht werden. Bitte zuerst wechseln."}
            if HomeLock.check_running(target) is not None:
                return 409, {"error": "Home läuft aktuell auf einem anderen Server-Port und kann nicht gelöscht werden."}
            shutil.rmtree(target)
            logger.info("deleted home %s", target)
            return 200, {"ok": True, "deleted": home_id, "homes": self._list_unlocked()}

    def _switch_unlocked(self, home_id: str) -> Tuple[int, Dict[str, Any]]:
        home_id = home_id.strip()
        if not ID_RE.match(home_id):
            return 400, {"error": "Ungültige Home-ID."}
        target = self._home_path(home_id)
        if not os.path.isdir(target):
            return 404, {"error": "Home unbekannt: " + home_id}
        if self._is_active_path(target):
            return 200, {"ok": True, "id": home_id, "switched": False, "homes": self._list_unlocked()}
        new_lock = HomeLock(target, self._settings.port)
        try:
            new_lock.acquire()
        except HomeAlreadyRunningError as exc:
            return 409, {"error": str(exc)}
        old_lock = self._home_lock
        self._home_lock = new_lock
        os.environ["WEINGAERTEN_HOME"] = target
        if old_lock is not None:
            old_lock.release()
        logger.info("switched WEINGAERTEN_HOME to %s", target)
        return 200, {"ok": True, "id": home_id, "switched": True, "homes": self._list_unlocked()}

    def _rename_folder_unlocked(self, src: str, target: str, is_active: bool) -> Optional[str]:
        if not is_active:
            os.rename(src, target)
            return None
        new_lock = HomeLock(target, self._settings.port)
        try:
            new_lock.acquire()
        except HomeAlreadyRunningError as exc:
            return str(exc)
        try:
            os.rename(src, target)
        except OSError as exc:
            new_lock.release()
            return "Ordner konnte nicht umbenannt werden: %s" % exc
        old_lock = self._home_lock
        self._home_lock = new_lock
        os.environ["WEINGAERTEN_HOME"] = target
        if old_lock is not None:
            old_lock.release()
        return None

    def _list_unlocked(self) -> Dict[str, Any]:
        active_path = self._settings.resolved_home()
        items: List[Dict[str, Any]] = []
        root = self.homes_root
        if os.path.isdir(root):
            for entry in sorted(os.listdir(root)):
                full = os.path.join(root, entry)
                if not os.path.isdir(full) or not ID_RE.match(entry):
                    continue
                items.append(self._describe_entry(entry, full, active_path))
        items.sort(key=lambda x: (not x["is_active"], not x["is_original"], x["id"]))
        active_id = next((x["id"] for x in items if x["is_active"]), os.path.basename(active_path))
        return {"active_id": active_id, "active_path": active_path,
                "active_info": self._settings.instance_info(), "homes": items}

    def _describe_entry(self, home_id: str, path: str, active_path: str) -> Dict[str, Any]:
        is_active = os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(active_path))
        locked = None if is_active else HomeLock.check_running(path)
        house = HomeScaffolder.read_json(os.path.join(path, "house", "house.json"))
        inst = HomeScaffolder.read_json(os.path.join(path, "house", "instance.json"))
        default_name = "Original" if home_id == "original" else ("Training" if home_id == "training" else home_id)
        display_name = (inst.get("display_name") or "").strip() if isinstance(inst, dict) else ""
        storeys = house.get("storeys") if isinstance(house, dict) and isinstance(house.get("storeys"), list) else []
        return {
            "id": home_id, "path": path, "display_name": display_name or default_name,
            "house_name": str(house.get("name") or "") if isinstance(house, dict) else "",
            "description": str(house.get("description") or "") if isinstance(house, dict) else "",
            "storey_count": len(storeys), "is_active": is_active, "is_original": home_id in PROTECTED_IDS,
            "locked_port": locked.get("port") if isinstance(locked, dict) else None,
            "locked_pid": locked.get("pid") if isinstance(locked, dict) else None,
        }

    def _home_path(self, home_id: str) -> str:
        return os.path.abspath(os.path.join(self.homes_root, home_id))

    def _is_active_path(self, path: str) -> bool:
        return os.path.normcase(os.path.abspath(path)) == os.path.normcase(self._settings.resolved_home())

    def _template_home(self) -> Optional[str]:
        for candidate in (os.path.join(self.homes_root, "original"), self._settings.resolved_home()):
            if os.path.isdir(os.path.join(candidate, "catalog", "schema")):
                return candidate
        return None
