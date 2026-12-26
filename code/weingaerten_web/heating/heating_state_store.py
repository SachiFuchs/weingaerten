"""Thread-safe JSON persistence for `<home>/house/heating_state.json`."""
import datetime
import json
import logging
import os
import threading
from typing import Any, Dict, List

from ..server_settings import ServerSettings
from .heating_defaults import HeatingDefaults

logger = logging.getLogger(__name__)

VALID_MODES = ("live", "manual", "simulation")
MAX_LOG_ENTRIES = 30


class HeatingStateStore:
    """Loads, validates and atomically persists heating controls and manual readings."""

    def __init__(self, settings: ServerSettings) -> None:
        """Args:
            settings: active server settings providing the home directory.
        """
        self._settings = settings
        self._lock = threading.Lock()

    def state_path(self) -> str:
        """Return the absolute path to `heating_state.json` of the active home."""
        return os.path.join(self._settings.resolved_home(), "house", "heating_state.json")

    def load(self) -> Dict[str, Any]:
        """Load the persisted heating state, or defaults when the file is missing."""
        with self._lock:
            path = self.state_path()
            if not os.path.isfile(path):
                return HeatingDefaults.default_document()
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    raw = json.load(handle)
                if not isinstance(raw, dict):
                    return HeatingDefaults.default_document()
                return self._normalize(raw)
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("Failed to read heating state %s: %s", path, exc)
                return HeatingDefaults.default_document()

    def save(self, data: Dict[str, Any], append_log: bool = False) -> Dict[str, Any]:
        """Atomically persist the normalized heating state document.

        Args:
            data: incoming heating state dictionary.
            append_log: when True, appends a timestamped Betriebstagebuch snapshot.

        Returns:
            The normalized and persisted dictionary.
        """
        normalized = self._normalize(data)
        now_iso = datetime.datetime.now().isoformat(timespec="seconds")
        if append_log:
            normalized["manual_readings"]["updated_at"] = now_iso
            normalized["log"] = self._prepend_log(normalized["log"], normalized["manual_readings"], now_iso)
        with self._lock:
            path = self.state_path()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp_path = path + ".tmp"
            with open(tmp_path, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(normalized, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(tmp_path, path)
            logger.info("Saved heating state to %s (mode=%s)", path, normalized["mode"])
        return normalized

    @staticmethod
    def _prepend_log(existing: List[Dict[str, Any]], readings: Dict[str, Any], timestamp: str) -> List[Dict[str, Any]]:
        entry = {
            "timestamp": timestamp,
            "system_pressure_bar": readings.get("system_pressure_bar"),
            "kw_pressure_bar": readings.get("kw_pressure_bar"),
            "ve_conductivity_us": readings.get("ve_conductivity_us"),
            "ve_resin_ok": readings.get("ve_resin_ok"),
            "water_meter_m3": readings.get("water_meter_m3"),
            "notes": readings.get("notes", ""),
        }
        return [entry] + list(existing)[: MAX_LOG_ENTRIES - 1]

    @classmethod
    def _normalize(cls, raw: Dict[str, Any]) -> Dict[str, Any]:
        doc = HeatingDefaults.default_document()
        mode = str(raw.get("mode") or doc["mode"]).strip().lower()
        doc["mode"] = mode if mode in VALID_MODES else "simulation"
        doc["active_preset"] = str(raw.get("active_preset") or "")[:64]
        if isinstance(raw.get("controls"), dict):
            doc["controls"] = cls._merge_typed(doc["controls"], raw["controls"])
        if isinstance(raw.get("manual_readings"), dict):
            doc["manual_readings"] = cls._merge_manual(doc["manual_readings"], raw["manual_readings"])
        if isinstance(raw.get("providers"), dict):
            doc["providers"] = cls._merge_providers(doc["providers"], raw["providers"])
        if isinstance(raw.get("log"), list):
            doc["log"] = [item for item in raw["log"] if isinstance(item, dict)][:MAX_LOG_ENTRIES]
        return doc

    @staticmethod
    def _merge_typed(defaults: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
        merged = dict(defaults)
        for key, default_val in defaults.items():
            if key not in incoming or incoming[key] is None:
                continue
            val = incoming[key]
            if isinstance(default_val, bool):
                merged[key] = bool(val)
            elif isinstance(default_val, int):
                try:
                    merged[key] = int(round(float(val)))
                except (TypeError, ValueError):
                    pass
            elif isinstance(default_val, float):
                try:
                    merged[key] = round(float(val), 4)
                except (TypeError, ValueError):
                    pass
            elif isinstance(default_val, str):
                merged[key] = str(val).strip()[:64]
        return merged

    @classmethod
    def _merge_manual(cls, defaults: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
        merged = dict(defaults)
        for key in ("system_pressure_bar", "kw_pressure_bar", "water_meter_m3"):
            if key in incoming and incoming[key] is not None:
                try:
                    merged[key] = round(float(incoming[key]), 2)
                except (TypeError, ValueError):
                    pass
        if "ve_conductivity_us" in incoming and incoming["ve_conductivity_us"] is not None:
            try:
                merged["ve_conductivity_us"] = max(0, int(round(float(incoming["ve_conductivity_us"]))))
            except (TypeError, ValueError):
                pass
        if "ve_resin_ok" in incoming:
            merged["ve_resin_ok"] = bool(incoming["ve_resin_ok"])
        if "notes" in incoming:
            merged["notes"] = str(incoming.get("notes") or "")[:500]
        if "updated_at" in incoming:
            merged["updated_at"] = str(incoming.get("updated_at") or "")[:40]
        for map_key in ("dg_topmeters", "eg_topmeters"):
            if isinstance(incoming.get(map_key), dict):
                merged[map_key] = cls._merge_typed(defaults[map_key], incoming[map_key])
        return merged

    @staticmethod
    def _merge_providers(defaults: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
        merged = dict(defaults)
        for pid, default_cfg in defaults.items():
            raw_cfg = incoming.get(pid)
            if not isinstance(raw_cfg, dict):
                continue
            item = dict(default_cfg)
            if "enabled" in raw_cfg:
                item["enabled"] = bool(raw_cfg["enabled"])
            if "host" in raw_cfg:
                item["host"] = str(raw_cfg.get("host") or "").strip()[:128]
            for int_key in ("port", "unit_id"):
                if int_key in raw_cfg and int_key in default_cfg:
                    try:
                        item[int_key] = max(1, int(raw_cfg[int_key]))
                    except (TypeError, ValueError):
                        pass
            merged[pid] = item
        return merged
