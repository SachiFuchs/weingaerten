"""API manager for `/api/heating/*` combining persisted state, live Smart-Home data and simulation."""
import copy
import logging
from typing import Any, Dict, Tuple

from ..server_settings import ServerSettings
from .heating_defaults import HeatingDefaults
from .heating_live_bridge import HeatingLiveBridge
from .heating_simulator import HeatingSimulator
from .heating_state_store import HeatingStateStore

logger = logging.getLogger(__name__)


class HeatingManager:
    """Orchestrates `/api/heating/*` endpoints and initial page payloads for `/heizung`."""

    def __init__(self, settings: ServerSettings, smarthome: Any = None) -> None:
        """Args:
            settings: active server settings.
            smarthome: optional SmartHomeManager for live Tuya/Hue climate sensor readings.
        """
        self._store = HeatingStateStore(settings)
        self._live = HeatingLiveBridge(smarthome)
        self._sim = HeatingSimulator()

    def build_snapshot(self, refresh_live: bool = False) -> Dict[str, Any]:
        """Return the full heating digital-twin snapshot (state + live + simulation + presets)."""
        doc = self._store.load()
        live = self._live.snapshot(doc.get("providers") or {}, force_refresh=refresh_live)
        telemetry = self._sim.simulate(doc["controls"], doc["manual_readings"], live)
        return {
            "state": doc,
            "live": live,
            "telemetry": telemetry,
            "presets": HeatingDefaults.presets(),
            "dg_specs": HeatingDefaults.dg_circuits(),
            "eg_specs": HeatingDefaults.eg_circuits(),
        }

    def handle_api(self, path: str, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Dispatch a POST `/api/heating/*` request and return ``(http_status, json_body)``."""
        handlers = {
            "/api/heating/state": self._handle_state,
            "/api/heating/save": self._handle_save,
            "/api/heating/simulate": self._handle_simulate,
            "/api/heating/live": self._handle_live,
        }
        handler = handlers.get(path)
        if handler is None:
            return 404, {"error": "Unbekannter Heizungs-Endpunkt."}
        try:
            return 200, handler(request if isinstance(request, dict) else {})
        except (ValueError, RuntimeError) as exc:
            logger.warning("Heating API %s error: %s", path, exc)
            return 400, {"error": str(exc)}

    def _handle_state(self, request: Dict[str, Any]) -> Dict[str, Any]:
        return self.build_snapshot(refresh_live=bool(request.get("refresh_live", False)))

    def _handle_live(self, _request: Dict[str, Any]) -> Dict[str, Any]:
        return self.build_snapshot(refresh_live=True)

    def _handle_save(self, request: Dict[str, Any]) -> Dict[str, Any]:
        doc = self._store.load()
        if "mode" in request:
            doc["mode"] = request["mode"]
        if "active_preset" in request:
            doc["active_preset"] = request["active_preset"]
        if isinstance(request.get("controls"), dict):
            merged_controls = dict(doc["controls"])
            merged_controls.update(request["controls"])
            doc["controls"] = merged_controls
        if isinstance(request.get("manual_readings"), dict):
            merged_manual = copy.deepcopy(doc["manual_readings"])
            merged_manual.update(request["manual_readings"])
            doc["manual_readings"] = merged_manual
        if isinstance(request.get("providers"), dict):
            merged_prov = copy.deepcopy(doc["providers"])
            for pid, cfg in request["providers"].items():
                if isinstance(cfg, dict) and pid in merged_prov:
                    merged_prov[pid].update(cfg)
            doc["providers"] = merged_prov
        append_log = bool(request.get("append_log", False))
        saved = self._store.save(doc, append_log=append_log)
        live = self._live.snapshot(saved.get("providers") or {}, force_refresh=False)
        telemetry = self._sim.simulate(saved["controls"], saved["manual_readings"], live)
        return {
            "ok": True,
            "state": saved,
            "live": live,
            "telemetry": telemetry,
            "presets": HeatingDefaults.presets(),
        }

    def _handle_simulate(self, request: Dict[str, Any]) -> Dict[str, Any]:
        doc = self._store.load()
        controls = dict(doc["controls"])
        preset_id = str(request.get("preset_id") or "").strip()
        if preset_id:
            preset = next((p for p in HeatingDefaults.presets() if p["id"] == preset_id), None)
            if preset is None:
                raise ValueError("Unbekanntes Szenario: %s" % preset_id)
            controls.update(preset["overrides"])
        if isinstance(request.get("controls"), dict):
            controls.update(request["controls"])
        manual = copy.deepcopy(doc["manual_readings"])
        if isinstance(request.get("manual_readings"), dict):
            manual.update(request["manual_readings"])
        live = self._live.snapshot(doc.get("providers") or {}, force_refresh=False)
        telemetry = self._sim.simulate(controls, manual, live)
        return {
            "ok": True,
            "active_preset": preset_id,
            "controls": controls,
            "telemetry": telemetry,
            "live": live,
        }
