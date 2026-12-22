"""Philips Hue CLIP API v2 provider (pairing, inventory, extended control)."""
import logging
from typing import Any, Dict, List, Optional

from .hue_color_math import HueColorMath
from .hue_http_client import HueHttpClient
from .smart_home_provider import SmartHomeProvider

logger = logging.getLogger(__name__)

DEFAULT_HUE_HOST = "192.168.2.33"
CLIP_RESOURCES = (
    "bridge", "device", "light", "grouped_light", "room", "zone",
    "scene", "zigbee_connectivity", "device_power", "button", "motion", "contact",
)


class HueProvider(SmartHomeProvider):
    """SmartHomeProvider implementation for local Philips Hue Bridges (CLIP v2)."""

    provider_id = "hue"
    display_name = "Philips Hue"
    description = "Lokale Philips Hue Bridge über CLIP API v2 (HTTPS)"
    capabilities = ("pair_link_button", "on_off", "dimming", "color_temp", "color", "identify", "groups", "scenes")

    def __init__(self, http_client: Optional[HueHttpClient] = None) -> None:
        """Args:
            http_client: optional HueHttpClient (injectable for tests).
        """
        self._http = http_client or HueHttpClient()

    def default_config(self) -> Dict[str, Any]:
        """Return default Hue Bridge configuration."""
        return {"enabled": True, "host": DEFAULT_HUE_HOST, "label": "Philips Hue Bridge", "bridge_id": ""}

    def pair(self, config: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        """Pair with the Hue Bridge after the user pressed the physical Link Button."""
        host = str(payload.get("host") or config.get("host") or DEFAULT_HUE_HOST)
        resp = self._http.post_pairing(host, device_type="weingaerten#smarthome")
        if not isinstance(resp, list) or not resp:
            raise RuntimeError("Unerwartete Pairing-Antwort von der Hue Bridge.")
        entry = resp[0] if isinstance(resp[0], dict) else {}
        if "error" in entry:
            err = entry["error"]
            if err.get("type") == 101:
                raise RuntimeError("Bitte zuerst den blauen Link-Button auf der Hue Bridge drücken und sofort erneut auf „Koppeln“ klicken.")
            raise RuntimeError("Bridge-Pairing fehlgeschlagen: %s" % err.get("description", "unbekannter Fehler"))
        success = entry.get("success") or {}
        app_key = str(success.get("username") or "").strip()
        if not app_key:
            raise RuntimeError("Bridge hat keinen App-Key zurückgegeben.")
        secrets: Dict[str, Any] = {"app_key": app_key}
        if success.get("clientkey"):
            secrets["client_key"] = str(success["clientkey"])
        return {"secrets": secrets, "meta": {"host": self._http.validate_host(host)}}

    def _require_connection(self, config: Dict[str, Any], secrets: Dict[str, Any]) -> tuple:
        host = str(config.get("host") or DEFAULT_HUE_HOST)
        app_key = str(secrets.get("app_key") or "").strip()
        if not app_key:
            raise RuntimeError("Kein Hue App-Key im Windows Keystore hinterlegt – bitte koppeln.")
        return host, app_key

    def fetch_inventory(self, config: Dict[str, Any], secrets: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch all Hue CLIP v2 resources and normalize them for the Smart Home UI."""
        host, app_key = self._require_connection(config, secrets)
        raw: Dict[str, List[Dict[str, Any]]] = {}
        for resource in CLIP_RESOURCES:
            try:
                raw[resource] = self._http.get_clip(host, app_key, resource).get("data", [])
            except RuntimeError as exc:
                if resource in ("device", "light", "bridge"):
                    raise
                logger.debug("Optional Hue resource %s unavailable: %s", resource, exc)
                raw[resource] = []
        return self._normalize_inventory(host, raw)

    def control(self, config: Dict[str, Any], secrets: Dict[str, Any],
                target_type: str, target_id: str, action: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a control action on a Hue light, grouped_light, or scene."""
        host, app_key = self._require_connection(config, secrets)
        if target_type not in ("light", "grouped_light", "scene"):
            raise ValueError("Ungültiger Zieltyp: %s" % target_type)
        body = self._build_control_body(target_type, action)
        if not body:
            raise ValueError("Keine gültige Steueraktion angegeben.")
        result = self._http.put_clip(host, app_key, "%s/%s" % (target_type, target_id), body)
        return {"ok": True, "target_type": target_type, "target_id": target_id, "response": result}

    def rename_device(self, config: Dict[str, Any], secrets: Dict[str, Any],
                      device_id: str, new_name: str) -> Dict[str, Any]:
        """Rename a Hue device directly on the Bridge via CLIP API v2."""
        host, app_key = self._require_connection(config, secrets)
        clean_id, clean_name = str(device_id or "").strip(), str(new_name or "").strip()
        if not clean_id or not clean_name:
            raise ValueError("Geräte-ID und neuer Name sind erforderlich.")
        if len(clean_name) > 32:
            raise ValueError("Hue-Gerätename darf maximal 32 Zeichen lang sein.")
        result = self._http.put_clip(host, app_key, "device/%s" % clean_id, {"metadata": {"name": clean_name}})
        logger.info("Renamed Hue device %s to %r", clean_id, clean_name)
        return {"ok": True, "device_id": clean_id, "name": clean_name, "response": result}

    @staticmethod
    def _build_control_body(target_type: str, action: Dict[str, Any]) -> Dict[str, Any]:
        if target_type == "scene":
            return {"recall": {"action": "active"}}
        if action.get("identify") is True:
            return {"identify": {"action": "identify"}}
        body: Dict[str, Any] = {}
        if "on" in action and isinstance(action["on"], bool):
            body["on"] = {"on": action["on"]}
        if "brightness" in action and action["brightness"] is not None:
            level = max(1.0, min(100.0, float(action["brightness"])))
            body["dimming"] = {"brightness": round(level, 1)}
            body.setdefault("on", {"on": True})
        if target_type == "light" and action.get("color_temp_k") is not None:
            body["color_temperature"] = {"mirek": HueColorMath.kelvin_to_mirek(int(action["color_temp_k"]))}
            body.setdefault("on", {"on": True})
        if target_type == "light" and action.get("color_hex"):
            x_val, y_val = HueColorMath.hex_to_xy(str(action["color_hex"]))
            body["color"] = {"xy": {"x": x_val, "y": y_val}}
            body.setdefault("on", {"on": True})
        return body

    def _normalize_inventory(self, host: str, raw: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
        by_owner = self._index_by_owner(raw)
        grouped_map = {item["id"]: item for item in raw["grouped_light"] if "id" in item}
        device_room: Dict[str, str] = {}
        rooms = [self._norm_group(item, "room", grouped_map, device_room) for item in raw["room"]]
        zones = [self._norm_group(item, "zone", grouped_map, None) for item in raw["zone"]]
        group_names = {g["id"]: g["name"] for g in rooms + zones}
        scenes = [self._norm_scene(item, group_names) for item in raw["scene"]]
        devices = [self._norm_device(dev, by_owner, device_room) for dev in raw["device"]]
        devices.sort(key=lambda item: (item["room_name"] or "zzz", item["category"], item["name"].lower()))
        bridge_raw = raw["bridge"][0] if raw["bridge"] else {}
        bridge = {"id": bridge_raw.get("bridge_id", ""), "host": host, "rid": bridge_raw.get("id", "")}
        return {"provider": self.provider_id, "bridge": bridge, "devices": devices, "rooms": rooms, "zones": zones, "scenes": scenes}

    @staticmethod
    def _index_by_owner(raw: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Dict[str, List[Dict[str, Any]]]]:
        indexed: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
        for kind in ("light", "zigbee_connectivity", "device_power", "button", "motion", "contact"):
            for item in raw[kind]:
                owner = (item.get("owner") or {}).get("rid")
                if owner:
                    indexed.setdefault(owner, {}).setdefault(kind, []).append(item)
        return indexed

    @staticmethod
    def _norm_group(item: Dict[str, Any], kind: str, grouped_map: Dict[str, Dict[str, Any]],
                    device_room: Optional[Dict[str, str]]) -> Dict[str, Any]:
        name = (item.get("metadata") or {}).get("name") or item.get("id", "")
        gl_id = next((s["rid"] for s in item.get("services", []) if s.get("rtype") == "grouped_light"), "")
        gl = grouped_map.get(gl_id, {})
        child_ids = [c["rid"] for c in item.get("children", []) if c.get("rtype") == "device"]
        light_ids = [c["rid"] for c in item.get("children", []) if c.get("rtype") == "light"]
        if device_room is not None:
            for cid in child_ids:
                device_room[cid] = name
        return {
            "id": item.get("id", ""), "provider": "hue", "kind": kind, "name": name,
            "grouped_light_id": gl_id, "on": bool((gl.get("on") or {}).get("on", False)),
            "brightness": round(float((gl.get("dimming") or {}).get("brightness", 0.0)), 1),
            "device_ids": child_ids, "light_ids": light_ids,
        }

    @staticmethod
    def _norm_scene(item: Dict[str, Any], group_names: Dict[str, str]) -> Dict[str, Any]:
        gid = (item.get("group") or {}).get("rid", "")
        return {
            "id": item.get("id", ""), "provider": "hue",
            "name": (item.get("metadata") or {}).get("name") or item.get("id", ""),
            "group_id": gid, "group_name": group_names.get(gid, ""),
        }

    def _norm_device(self, dev: Dict[str, Any], by_owner: Dict[str, Dict[str, List[Dict[str, Any]]]],
                     device_room: Dict[str, str]) -> Dict[str, Any]:
        did = dev.get("id", "")
        svcs = by_owner.get(did, {})
        pdata = dev.get("product_data") or {}
        meta = dev.get("metadata") or {}
        archetype = str(pdata.get("product_archetype") or meta.get("archetype") or "unknown")
        state, caps, light_id = self._extract_state(svcs)
        category = self._classify_device(
            svcs, archetype, str(pdata.get("model_id") or ""), str(pdata.get("product_name") or ""),
        )
        return {
            "id": did, "provider": "hue", "name": meta.get("name") or pdata.get("product_name") or did,
            "model_id": str(pdata.get("model_id") or ""), "product_name": str(pdata.get("product_name") or ""),
            "manufacturer": str(pdata.get("manufacturer_name") or "Signify Netherlands B.V."),
            "sw_version": str(pdata.get("software_version") or ""), "archetype": archetype,
            "category": category, "room_name": device_room.get(did, ""),
            "light_id": light_id, "state": state, "capabilities": caps,
        }

    @staticmethod
    def _extract_state(svcs: Dict[str, List[Dict[str, Any]]]) -> tuple:
        state: Dict[str, Any] = {}
        caps: List[str] = []
        light_id = ""
        zigbee = svcs.get("zigbee_connectivity", [])
        if zigbee:
            state["connectivity"] = zigbee[0].get("status", "unknown")
            state["reachable"] = state["connectivity"] == "connected"
        power = svcs.get("device_power", [])
        if power:
            pstate = power[0].get("power_state") or {}
            if pstate.get("battery_level") is not None:
                state["battery"] = int(pstate["battery_level"])
                state["battery_state"] = pstate.get("battery_state", "")
        if svcs.get("light"):
            lt = svcs["light"][0]
            light_id = lt.get("id", "")
            state["on"] = bool((lt.get("on") or {}).get("on", False))
            caps.extend(["on_off", "identify"])
            if "dimming" in lt:
                state["brightness"] = round(float(lt["dimming"].get("brightness", 0.0)), 1)
                caps.append("dimming")
            ct = lt.get("color_temperature") or {}
            if ct.get("mirek_schema") or ct.get("mirek") is not None:
                caps.append("color_temp")
                if ct.get("mirek"):
                    state["color_temp_k"] = HueColorMath.mirek_to_kelvin(ct["mirek"])
            if "color" in lt and (lt["color"].get("xy")):
                xy = lt["color"]["xy"]
                caps.append("color")
                state["color_hex"] = HueColorMath.xy_to_hex(xy["x"], xy["y"], state.get("brightness", 100.0))
        if svcs.get("contact"):
            creport = (svcs["contact"][0].get("contact_report") or {})
            state["contact"] = creport.get("state", "unknown")
        if svcs.get("motion"):
            mreport = (svcs["motion"][0].get("motion") or {}).get("motion_report") or {}
            state["motion"] = bool(mreport.get("motion", False))
        if svcs.get("button"):
            state["button_count"] = len(svcs["button"])
        return state, caps, light_id

    @staticmethod
    def _classify_device(svcs: Dict[str, List[Dict[str, Any]]], archetype: str,
                         model_id: str, product_name: str = "") -> str:
        low_arch = archetype.lower()
        low_model = model_id.lower()
        low_name = product_name.lower()
        if "bridge" in low_arch or low_model.startswith("bsb"):
            return "bridge"
        if "plug" in low_arch or "plug" in low_name or "plug" in low_model or "outlet" in low_model or low_model.startswith("lom"):
            return "plug"
        if "camera" in low_arch or "camera" in low_name or low_model.startswith(("cam", "cmw", "cmb")):
            return "camera"
        if svcs.get("light"):
            return "light"
        if svcs.get("contact") or svcs.get("motion"):
            return "sensor"
        if svcs.get("button") or "switch" in low_arch or "dimmer" in low_arch:
            return "switch"
        return "other"
