"""Live sensor bridge connecting Smart Home providers (Tuya/Hue) and future Modbus/HmIP hooks."""
import datetime
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Planned Modbus TCP register reference for Weishaupt WWP-CPU COM (WSB 8-A-RME-AI)
WEISHAUPT_MODBUS_REGISTERS: List[Dict[str, str]] = [
    {"register": "IR 30001", "code": "B1", "name": "Außentemperatur", "unit": "°C"},
    {"register": "IR 30002", "code": "B2", "name": "Weichenfühler / Vorlauf Primär", "unit": "°C"},
    {"register": "IR 30003", "code": "B3", "name": "Trinkwassertemperatur WAS 200", "unit": "°C"},
    {"register": "IR 30006", "code": "B6.2", "name": "Vorlauftemperatur HK2 (EG)", "unit": "°C"},
    {"register": "IR 30010", "code": "B10", "name": "Volumenstrom Primärkreis", "unit": "m³/h"},
    {"register": "HR 40001", "code": "SG", "name": "SG Ready Betriebsmodus (1–4)", "unit": "Stufe"},
]


class HeatingLiveBridge:
    """Reads live room/climate readings from SmartHomeManager and exposes provider status."""

    def __init__(self, smarthome: Any = None) -> None:
        """Args:
            smarthome: optional SmartHomeManager instance from WebApplication.
        """
        self._smarthome = smarthome
        self._cached_snapshot: Optional[Dict[str, Any]] = None

    def snapshot(self, providers_cfg: Dict[str, Any], force_refresh: bool = False) -> Dict[str, Any]:
        """Return live sensor readings and integration status across all heating data sources.

        Args:
            providers_cfg: provider configuration dict from `heating_state.json`.
            force_refresh: when True, polls Tuya/Hue live via SmartHomeManager.

        Returns:
            Dict containing ``sensors``, ``room_readings``, ``providers``, ``fetched_at`` and ``errors``.
        """
        if not force_refresh and self._cached_snapshot is not None:
            return self._with_provider_status(self._cached_snapshot, providers_cfg)
        result = self._poll_smarthome(providers_cfg) if force_refresh else self._empty_snapshot()
        if force_refresh:
            self._cached_snapshot = result
        return self._with_provider_status(result, providers_cfg)

    def _empty_snapshot(self) -> Dict[str, Any]:
        return {
            "fetched_at": "",
            "sensors": [],
            "room_readings": {},
            "errors": [],
        }

    def _poll_smarthome(self, providers_cfg: Dict[str, Any]) -> Dict[str, Any]:
        now_iso = datetime.datetime.now().isoformat(timespec="seconds")
        out: Dict[str, Any] = {"fetched_at": now_iso, "sensors": [], "room_readings": {}, "errors": []}
        tuya_cfg = providers_cfg.get("tuya_bridge") or {}
        if not tuya_cfg.get("enabled", True):
            return out
        if self._smarthome is None:
            out["errors"].append("SmartHomeManager nicht initialisiert.")
            return out
        status_code, payload = self._smarthome.handle_api("/api/smarthome/inventory", {"provider_id": "tuya"})
        if status_code != 200 or not isinstance(payload, dict):
            err = payload.get("error") if isinstance(payload, dict) else "Tuya-Abfrage fehlgeschlagen"
            out["errors"].append(str(err))
            return out
        for err_item in payload.get("errors") or []:
            if isinstance(err_item, dict) and err_item.get("error"):
                out["errors"].append("%s: %s" % (err_item.get("provider_id", "smarthome"), err_item["error"]))
        part_links = ((payload.get("status") or {}).get("part_links")) or {}
        dev_to_part = {str(dev_id): str(part_id) for part_id, dev_id in part_links.items()}
        sensor_map = tuya_cfg.get("sensor_map") or {}
        for dev in payload.get("devices") or []:
            sensor = self._extract_climate_sensor(dev, dev_to_part, sensor_map)
            if sensor is None:
                continue
            out["sensors"].append(sensor)
            target_key = sensor.get("circuit_id") or sensor.get("room_key")
            if target_key:
                out["room_readings"][target_key] = sensor
        logger.info("HeatingLiveBridge polled %d climate sensor(s)", len(out["sensors"]))
        return out

    @staticmethod
    def _extract_climate_sensor(dev: Dict[str, Any], dev_to_part: Dict[str, str],
                                sensor_map: Dict[str, str]) -> Optional[Dict[str, Any]]:
        if not isinstance(dev, dict):
            return None
        state = dev.get("state") if isinstance(dev.get("state"), dict) else {}
        if "temperature_c" not in state and "humidity_pct" not in state:
            return None
        dev_id = str(dev.get("id") or "")
        part_id = dev_to_part.get(dev_id, "")
        circuit_id = str(sensor_map.get(part_id) or "")
        room_name = str(dev.get("room_name") or "").strip()
        if not circuit_id and ("schlaf" in room_name.lower() or "schlaf" in part_id.lower()):
            circuit_id = "dg-hk01"
        return {
            "device_id": dev_id,
            "part_id": part_id,
            "circuit_id": circuit_id,
            "room_key": room_name.lower() or part_id,
            "name": str(dev.get("name") or dev_id),
            "provider": str(dev.get("provider") or "tuya"),
            "reachable": bool(state.get("reachable", False)),
            "temperature_c": state.get("temperature_c"),
            "humidity_pct": state.get("humidity_pct"),
            "battery": state.get("battery"),
            "battery_state": str(state.get("battery_state") or ""),
        }

    def _with_provider_status(self, base: Dict[str, Any], providers_cfg: Dict[str, Any]) -> Dict[str, Any]:
        sh_summary = self._smarthome.status_summary() if self._smarthome is not None else {}
        tuya_conn = next(
            (c for c in sh_summary.get("connections", []) if c.get("provider_id") == "tuya"),
            None,
        )
        tuya_ready = bool(tuya_conn and (tuya_conn.get("credentials") or {}).get("stored"))
        modbus_cfg = providers_cfg.get("weishaupt_modbus") or {}
        hmip_cfg = providers_cfg.get("hmip_hcu1") or {}
        provider_list = [
            {
                "id": "tuya_bridge",
                "name": "Tuya / Smart Life (Raumsensoren)",
                "state": "active" if tuya_ready else "unconfigured",
                "detail": "Verknüpft mit Smart Home (%d Sensor(en) erkannt)" % len(base["sensors"])
                if tuya_ready else "Tuya-Zugangsdaten unter /smarthome/verbindungen hinterlegen",
            },
            {
                "id": "weishaupt_modbus",
                "name": "Weishaupt WSB 8 (Modbus TCP)",
                "state": "planned",
                "host": str(modbus_cfg.get("host") or ""),
                "port": int(modbus_cfg.get("port") or 502),
                "detail": "Schnittstelle vorbereitet (WWP-CPU COM LAN) – nach Inbetriebnahme aktivierbar",
                "registers": WEISHAUPT_MODBUS_REGISTERS,
            },
            {
                "id": "hmip_hcu1",
                "name": "Homematic IP (HmIP-HCU1 / FALMOT-C12)",
                "state": "planned",
                "host": str(hmip_cfg.get("host") or ""),
                "detail": "Schnittstelle vorbereitet für 11× Stellventile (V1–V4 DG, V1–V7 EG) + Raumthermostate",
            },
        ]
        return {**base, "providers": provider_list}
