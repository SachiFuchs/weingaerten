"""Tuya / Smart Life Cloud OpenAPI provider for Wi-Fi sensors and devices."""
import logging
import re
from typing import Any, Dict, List, Optional

from .smart_home_provider import SmartHomeProvider
from .tuya_cloud_client import DEFAULT_TUYA_ENDPOINT, TuyaCloudClient

logger = logging.getLogger(__name__)

SENSOR_CATEGORIES = {
    "wsdcg": ("sensor", "temperature_humidity_sensor", "Temperatur-/Feuchtesensor"),
    "pir": ("sensor", "motion_sensor", "Bewegungsmelder"),
    "mcs": ("sensor", "contact_sensor", "Tür-/Fensterkontakt"),
    "sj": ("sensor", "water_leak_sensor", "Wassermelder"),
    "ywbj": ("sensor", "smoke_sensor", "Rauchmelder"),
    "rqbj": ("sensor", "gas_sensor", "Gasmelder"),
    "co2bj": ("sensor", "co2_sensor", "CO2-Sensor"),
    "cz": ("plug", "smart_plug", "WLAN-Steckdose"),
    "pc": ("plug", "power_strip", "Steckdosenleiste"),
    "dj": ("light", "light", "WLAN-Lampe"),
    "kg": ("switch", "switch", "WLAN-Schalter"),
}
BATTERY_STATE_LABELS = {"low": "niedrig", "middle": "mittel", "high": "hoch"}
ROOM_SUFFIX_RE = re.compile(r"\s+[-–]\s+([^\-–]+)$")


class TuyaProvider(SmartHomeProvider):
    """SmartHomeProvider implementation for Tuya / Smart Life Cloud OpenAPI."""

    provider_id = "tuya"
    display_name = "Tuya / Smart Life"
    description = "Tuya Cloud OpenAPI (WLAN-Sensoren & Geräte über Smart Life / Tuya Smart)"
    capabilities = ("cloud_credentials", "sensors")

    def __init__(self, client: Optional[TuyaCloudClient] = None) -> None:
        """Args:
            client: optional TuyaCloudClient (injectable for tests).
        """
        self._client = client or TuyaCloudClient()

    def default_config(self) -> Dict[str, Any]:
        """Return default non-sensitive Tuya Cloud configuration."""
        return {
            "enabled": True,
            "host": DEFAULT_TUYA_ENDPOINT,
            "label": "Tuya Cloud (Central Europe)",
            "bridge_id": "",
        }

    def pair(self, config: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        """Validate Tuya Cloud credentials against the token endpoint and return secrets.

        Args:
            config: non-sensitive provider config (``host`` = Tuya endpoint).
            payload: user input containing ``app_key`` (Access ID) and ``client_key`` (Access Secret).

        Returns:
            Dict containing ``secrets`` for Windows Credential Manager and ``meta``.
        """
        endpoint = self._client.validate_endpoint(str(payload.get("host") or config.get("host") or DEFAULT_TUYA_ENDPOINT))
        access_id = str(payload.get("app_key") or payload.get("access_id") or "").strip()
        access_secret = str(payload.get("client_key") or payload.get("access_secret") or "").strip()
        if not access_id or not access_secret:
            raise ValueError("Bitte Tuya Access ID und Access Secret angeben.")
        token_info = self._client.get_token(endpoint, access_id, access_secret)
        logger.info("Verified Tuya Cloud credentials against %s", endpoint)
        return {
            "secrets": {"app_key": access_id, "client_key": access_secret},
            "meta": {"host": endpoint, "uid": str(token_info.get("uid") or "")},
        }

    def fetch_inventory(self, config: Dict[str, Any], secrets: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch live Tuya devices and normalize sensor data points for the Smart Home UI."""
        endpoint = str(config.get("host") or DEFAULT_TUYA_ENDPOINT)
        access_id = str(secrets.get("app_key") or "").strip()
        access_secret = str(secrets.get("client_key") or "").strip()
        if not access_id or not access_secret:
            raise RuntimeError("Tuya Access ID oder Access Secret fehlt im Windows Keystore.")
        token_info = self._client.get_token(endpoint, access_id, access_secret)
        raw_devices = self._client.list_devices(endpoint, access_id, access_secret, str(token_info["access_token"]))
        devices = [self._norm_device(item) for item in raw_devices]
        devices.sort(key=lambda item: (item["room_name"] or "zzz", item["category"], item["name"].lower()))
        bridge = {"id": str(token_info.get("uid") or ""), "host": endpoint, "rid": "tuya-cloud"}
        return {"provider": self.provider_id, "bridge": bridge, "devices": devices, "rooms": [], "zones": [], "scenes": []}

    def control(self, config: Dict[str, Any], secrets: Dict[str, Any],
                target_type: str, target_id: str, action: Dict[str, Any]) -> Dict[str, Any]:
        """Reject unsupported control requests for read-only Tuya sensors."""
        raise ValueError("Direkte Steuerung wird für Tuya-Sensoren aktuell nicht unterstützt.")

    def rename_device(self, config: Dict[str, Any], secrets: Dict[str, Any],
                      device_id: str, new_name: str) -> Dict[str, Any]:
        """Rename a Tuya device directly in the Tuya Cloud."""
        clean_id, clean_name = str(device_id or "").strip(), str(new_name or "").strip()
        if not clean_id or not clean_name:
            raise ValueError("Geräte-ID und neuer Name sind erforderlich.")
        endpoint = str(config.get("host") or DEFAULT_TUYA_ENDPOINT)
        access_id = str(secrets.get("app_key") or "").strip()
        access_secret = str(secrets.get("client_key") or "").strip()
        if not access_id or not access_secret:
            raise RuntimeError("Tuya Access ID oder Access Secret fehlt im Windows Keystore.")
        token_info = self._client.get_token(endpoint, access_id, access_secret)
        result = self._client.rename_device(
            endpoint, access_id, access_secret, str(token_info["access_token"]), clean_id, clean_name,
        )
        return {"ok": True, "device_id": clean_id, "name": clean_name, "response": result}

    def _norm_device(self, dev: Dict[str, Any]) -> Dict[str, Any]:
        did = str(dev.get("id") or "")
        name = str(dev.get("name") or did).strip()
        tuya_cat = str(dev.get("category") or "").strip().lower()
        category, archetype, fallback_label = SENSOR_CATEGORIES.get(tuya_cat, ("other", tuya_cat or "unknown", "Tuya Gerät"))
        raw_model = str(dev.get("model") or "").strip()
        product_id = str(dev.get("product_id") or "").strip()
        model_id = raw_model or product_id or tuya_cat.upper()
        raw_product = str(dev.get("product_name") or "").strip()
        product_name = raw_product if raw_product and raw_product.isascii() else fallback_label
        return {
            "id": did,
            "provider": self.provider_id,
            "name": name,
            "model_id": model_id,
            "product_name": product_name,
            "manufacturer": "Tuya",
            "sw_version": "",
            "archetype": archetype,
            "category": category,
            "room_name": self._extract_room_name(name),
            "light_id": "",
            "state": self._extract_state(dev),
            "capabilities": [],
        }

    @staticmethod
    def _extract_room_name(name: str) -> str:
        match = ROOM_SUFFIX_RE.search(name)
        return match.group(1).strip() if match else ""

    @staticmethod
    def _extract_state(dev: Dict[str, Any]) -> Dict[str, Any]:
        online = dev.get("online")
        state: Dict[str, Any] = {
            "connectivity": "wifi",
            "reachable": bool(online) if online is not None else False,
        }
        status_list = dev.get("status")
        if not isinstance(status_list, list):
            return state
        dps = {str(item.get("code") or ""): item.get("value") for item in status_list if isinstance(item, dict)}
        if "va_temperature" in dps and isinstance(dps["va_temperature"], (int, float)):
            state["temperature_c"] = round(float(dps["va_temperature"]) / 10.0, 1)
        elif "temp_current" in dps and isinstance(dps["temp_current"], (int, float)):
            state["temperature_c"] = round(float(dps["temp_current"]) / 10.0, 1)
        if "va_humidity" in dps and isinstance(dps["va_humidity"], (int, float)):
            state["humidity_pct"] = round(float(dps["va_humidity"]), 1)
        elif "humidity_value" in dps and isinstance(dps["humidity_value"], (int, float)):
            state["humidity_pct"] = round(float(dps["humidity_value"]), 1)
        if "battery_percentage" in dps and isinstance(dps["battery_percentage"], (int, float)):
            state["battery"] = int(dps["battery_percentage"])
        if "battery_state" in dps and dps["battery_state"]:
            raw_bat = str(dps["battery_state"]).lower()
            state["battery_state"] = BATTERY_STATE_LABELS.get(raw_bat, raw_bat)
        if "doorcontact_state" in dps and isinstance(dps["doorcontact_state"], bool):
            state["contact"] = "no_contact" if dps["doorcontact_state"] else "contact"
        if "pir" in dps and dps["pir"] is not None:
            state["motion"] = str(dps["pir"]).lower() not in ("none", "false", "0", "")
        if "watersensor_state" in dps and dps["watersensor_state"] is not None:
            state["water_leak"] = str(dps["watersensor_state"]).lower() != "normal"
        return state
