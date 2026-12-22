"""Persists non-sensitive Smart Home config and catalog mappings per active home."""
import json
import logging
import os
import threading
from typing import Any, Dict

from ..server_settings import ServerSettings

logger = logging.getLogger(__name__)

DEFAULT_HUE_HOST = "192.168.2.33"


class SmartHomeStore:
    """Thread-safe JSON store for `<home>/house/smarthome.json` (never stores secrets)."""

    def __init__(self, settings: ServerSettings) -> None:
        """Args:
            settings: web server settings providing the active home directory.
        """
        self._settings = settings
        self._lock = threading.Lock()

    def config_path(self) -> str:
        """Return the absolute path to `smarthome.json` of the active home."""
        return os.path.join(self._settings.resolved_home(), "house", "smarthome.json")

    def home_id(self) -> str:
        """Return the directory basename of the active home (used as Keystore namespace)."""
        return os.path.basename(os.path.normpath(self._settings.resolved_home())) or "original"

    @staticmethod
    def default_document() -> Dict[str, Any]:
        """Return a fresh default Smart Home configuration document."""
        return {
            "version": 1,
            "providers": {
                "hue": {
                    "enabled": True,
                    "host": DEFAULT_HUE_HOST,
                    "label": "Philips Hue Bridge",
                    "bridge_id": "",
                },
                "tuya": {
                    "enabled": True,
                    "host": "https://openapi.tuyaeu.com",
                    "label": "Tuya Cloud (Central Europe)",
                    "bridge_id": "",
                },
            },
            "catalog_links": {},
            "part_links": {},
        }

    def load(self) -> Dict[str, Any]:
        """Load the Smart Home config for the active home (or defaults if absent)."""
        with self._lock:
            path = self.config_path()
            if not os.path.isfile(path):
                return self.default_document()
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if not isinstance(data, dict):
                    return self.default_document()
                return self._normalize(data)
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("Failed to read %s: %s", path, exc)
                return self.default_document()

    def save(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Atomically persist the Smart Home config for the active home."""
        normalized = self._normalize(data)
        with self._lock:
            path = self.config_path()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp_path = path + ".tmp"
            with open(tmp_path, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(normalized, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(tmp_path, path)
            logger.info("Saved Smart Home config to %s", path)
        return normalized

    def _normalize(self, data: Dict[str, Any]) -> Dict[str, Any]:
        doc = self.default_document()
        raw_providers = data.get("providers")
        if isinstance(raw_providers, dict):
            for pid, cfg in raw_providers.items():
                if isinstance(pid, str) and isinstance(cfg, dict):
                    merged = dict(doc["providers"].get(pid, {}))
                    for key in ("enabled", "host", "label", "bridge_id", "last_sync"):
                        if key in cfg:
                            merged[key] = cfg[key]
                    doc["providers"][pid] = merged
        raw_links = data.get("catalog_links")
        if isinstance(raw_links, dict):
            clean_links: Dict[str, Dict[str, str]] = {}
            for key, entry in raw_links.items():
                if isinstance(key, str) and isinstance(entry, dict):
                    clean_links[key] = {
                        "material_ref": str(entry.get("material_ref") or ""),
                        "tga_ref": str(entry.get("tga_ref") or ""),
                    }
            doc["catalog_links"] = clean_links
        raw_part_links = data.get("part_links")
        if isinstance(raw_part_links, dict):
            clean_parts: Dict[str, str] = {}
            for part_id, dev_id in raw_part_links.items():
                pid_clean = str(part_id or "").strip()
                did_clean = str(dev_id or "").strip()
                if pid_clean and did_clean:
                    clean_parts[pid_clean] = did_clean
            doc["part_links"] = clean_parts
        return doc
