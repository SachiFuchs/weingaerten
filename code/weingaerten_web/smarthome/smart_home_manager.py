"""Central Smart Home manager: provider registry, credentials, inventory, control & catalog sync."""
import datetime
import logging
from typing import Any, Dict, Optional, Tuple

from ..core_client import CoreClient
from ..server_settings import ServerSettings
from .credential_store import CredentialStore
from .hue_provider import HueProvider
from .smart_home_catalog_sync import SmartHomeCatalogSync
from .smart_home_light_state import SmartHomeLightState
from .smart_home_provider import SmartHomeProvider
from .smart_home_store import SmartHomeStore
from .tuya_provider import TuyaProvider

logger = logging.getLogger(__name__)


class SmartHomeManager:
    """Handles all `/api/smarthome/*` requests across registered Smart Home providers."""

    def __init__(self, settings: ServerSettings, core: CoreClient,
                 credentials: Optional[CredentialStore] = None,
                 providers: Optional[Dict[str, SmartHomeProvider]] = None) -> None:
        """Args:
            settings: active server settings.
            core: CoreClient for catalog matching and saving.
            credentials: optional CredentialStore (defaults to Windows Credential Manager).
            providers: optional mapping of provider_id -> SmartHomeProvider.
        """
        self._store = SmartHomeStore(settings)
        self._credentials = credentials or CredentialStore()
        self._sync = SmartHomeCatalogSync(core)
        self._providers: Dict[str, SmartHomeProvider] = providers or {"hue": HueProvider(), "tuya": TuyaProvider()}

    def status_summary(self) -> Dict[str, Any]:
        """Return configured providers, Keystore status and masked credentials for initial page load."""
        doc = self._store.load()
        home_id = self._store.home_id()
        connections = []
        for pid, provider in self._providers.items():
            cfg = self._provider_config(doc, provider)
            secret_state = self._secret_status(home_id, pid)
            connections.append({
                "provider_id": pid, "display_name": provider.display_name,
                "description": provider.description, "capabilities": list(provider.capabilities),
                "config": cfg, "credentials": secret_state,
                "keystore_target": self._credentials.target_name(home_id, pid),
            })
        return {
            "home_id": home_id, "keystore_available": self._credentials.available,
            "connections": connections, "catalog_links": doc.get("catalog_links", {}),
            "part_links": doc.get("part_links", {}), "planned_providers": [],
        }

    def handle_api(self, path: str, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Dispatch a POST `/api/smarthome/*` request and return ``(http_status, json_body)``."""
        handlers = {
            "/api/smarthome/status": lambda _: self.status_summary(),
            "/api/smarthome/config/save": self._save_config,
            "/api/smarthome/credentials/reveal": self._reveal_credentials,
            "/api/smarthome/credentials/delete": self._delete_credentials,
            "/api/smarthome/pair": self._pair,
            "/api/smarthome/inventory": self._inventory,
            "/api/smarthome/control": self._control,
            "/api/smarthome/device/rename": self._rename_device,
            "/api/smarthome/catalog/sync": self._catalog_sync,
            "/api/smarthome/catalog/link": self._catalog_link,
            "/api/smarthome/part/link": self._part_link,
            "/api/smarthome/lights/state": self._lights_state,
        }
        handler = handlers.get(path)
        if handler is None:
            return 404, {"error": "Unbekannter Smart-Home-Endpunkt."}
        try:
            return 200, handler(request)
        except (ValueError, RuntimeError) as exc:
            logger.warning("Smart Home API %s error: %s", path, exc)
            return 400, {"error": str(exc)}

    def _get_provider(self, provider_id: str) -> SmartHomeProvider:
        pid = str(provider_id or "hue").strip().lower()
        if pid not in self._providers:
            raise ValueError("Unbekannter Smart-Home-Provider: %s" % pid)
        return self._providers[pid]

    @staticmethod
    def _provider_config(doc: Dict[str, Any], provider: SmartHomeProvider) -> Dict[str, Any]:
        cfg = dict(provider.default_config())
        cfg.update(doc.get("providers", {}).get(provider.provider_id, {}))
        return cfg

    def _secret_status(self, home_id: str, provider_id: str) -> Dict[str, Any]:
        if not self._credentials.available:
            return {"stored": False, "masked_key": "", "has_client_key": False}
        try:
            secret = self._credentials.get_secret(home_id, provider_id)
        except RuntimeError as exc:
            logger.warning("Keystore check failed for %s: %s", provider_id, exc)
            return {"stored": False, "masked_key": "", "has_client_key": False, "error": str(exc)}
        if not secret or not secret.get("app_key"):
            return {"stored": False, "masked_key": "", "has_client_key": False}
        return {"stored": True, "masked_key": self._credentials.mask_value(str(secret.get("app_key") or "")),
                "has_client_key": bool(secret.get("client_key"))}

    def _save_config(self, request: Dict[str, Any]) -> Dict[str, Any]:
        pid = self._get_provider(request.get("provider_id", "hue")).provider_id
        doc = self._store.load()
        entry = dict(doc["providers"].get(pid, {}))
        for key in ("host", "label"):
            if key in request:
                entry[key] = str(request[key] or "").strip()
        if "enabled" in request:
            entry["enabled"] = bool(request["enabled"])
        doc["providers"][pid] = entry
        self._store.save(doc)
        secret_updates = {k: str(request.get(k) or "").strip() for k in ("app_key", "client_key") if str(request.get(k) or "").strip()}
        if secret_updates:
            secret_data: Dict[str, Any] = dict(self._credentials.get_secret(self._store.home_id(), pid) or {})
            secret_data.update(secret_updates)
            self._credentials.set_secret(self._store.home_id(), pid, secret_data)
        return self.status_summary()

    def _reveal_credentials(self, request: Dict[str, Any]) -> Dict[str, Any]:
        pid = self._get_provider(request.get("provider_id", "hue")).provider_id
        secret = self._credentials.get_secret(self._store.home_id(), pid) or {}
        return {"provider_id": pid, "app_key": secret.get("app_key", ""), "client_key": secret.get("client_key", "")}

    def _delete_credentials(self, request: Dict[str, Any]) -> Dict[str, Any]:
        pid = self._get_provider(request.get("provider_id", "hue")).provider_id
        deleted = self._credentials.delete_secret(self._store.home_id(), pid)
        return {"ok": True, "deleted": deleted, "status": self.status_summary()}

    def _pair(self, request: Dict[str, Any]) -> Dict[str, Any]:
        provider = self._get_provider(request.get("provider_id", "hue"))
        doc = self._store.load()
        cfg = self._provider_config(doc, provider)
        result = provider.pair(cfg, request)
        self._credentials.set_secret(self._store.home_id(), provider.provider_id, result["secrets"])
        meta = result.get("meta") or {}
        if meta.get("host"):
            cfg["host"] = meta["host"]
        doc["providers"][provider.provider_id] = cfg
        self._store.save(doc)
        return {"ok": True, "status": self.status_summary()}

    def _inventory(self, request: Dict[str, Any]) -> Dict[str, Any]:
        doc = self._store.load()
        raw = self._collect_inventory(doc, str(request.get("provider_id") or "").strip().lower(), persist=True)
        devices, device_types = self._sync.enrich_devices(raw["devices"], doc.get("catalog_links", {}))
        return {"status": self.status_summary(), "bridges": raw["bridges"], "devices": devices,
                "device_types": device_types, "rooms": raw["rooms"], "zones": raw["zones"],
                "scenes": raw["scenes"], "errors": raw["errors"]}

    def _collect_inventory(self, doc: Dict[str, Any], filter_pid: str, persist: bool) -> Dict[str, Any]:
        home_id = self._store.home_id()
        out: Dict[str, Any] = {"devices": [], "rooms": [], "zones": [], "scenes": [], "bridges": [], "errors": []}
        for pid, provider in self._providers.items():
            if filter_pid and pid != filter_pid:
                continue
            cfg = self._provider_config(doc, provider)
            if not cfg.get("enabled", True):
                continue
            secrets = self._credentials.get_secret(home_id, pid) if self._credentials.available else None
            if not secrets:
                out["errors"].append({"provider_id": pid, "error": "Keine Zugangsdaten im Windows Keystore gespeichert."})
                continue
            try:
                inv = provider.fetch_inventory(cfg, secrets)
                for key in ("devices", "rooms", "zones", "scenes"):
                    out[key].extend(inv.get(key, []))
                if inv.get("bridge"):
                    out["bridges"].append({"provider_id": pid, **inv["bridge"]})
                    if inv["bridge"].get("id"):
                        cfg["bridge_id"] = inv["bridge"]["id"]
                cfg["last_sync"] = datetime.datetime.now().isoformat(timespec="seconds")
                doc["providers"][pid] = cfg
            except RuntimeError as exc:
                out["errors"].append({"provider_id": pid, "error": str(exc)})
        if persist:
            self._store.save(doc)
        return out

    def _provider_context(self, request: Dict[str, Any]) -> Tuple[SmartHomeProvider, Dict[str, Any], Dict[str, Any]]:
        provider = self._get_provider(request.get("provider_id", "hue"))
        cfg = self._provider_config(self._store.load(), provider)
        secrets = self._credentials.get_secret(self._store.home_id(), provider.provider_id) or {}
        return provider, cfg, secrets

    def _control(self, request: Dict[str, Any]) -> Dict[str, Any]:
        provider, cfg, secrets = self._provider_context(request)
        action = request.get("action") if isinstance(request.get("action"), dict) else {}
        return provider.control(cfg, secrets, str(request.get("target_type") or ""), str(request.get("target_id") or ""), action)

    def _rename_device(self, request: Dict[str, Any]) -> Dict[str, Any]:
        provider, cfg, secrets = self._provider_context(request)
        return provider.rename_device(cfg, secrets, str(request.get("device_id") or ""), str(request.get("name") or ""))

    def _catalog_sync(self, request: Dict[str, Any]) -> Dict[str, Any]:
        items = request.get("items")
        if not isinstance(items, list) or not items:
            raise ValueError("Keine Gerätetypen zum Anlegen übergeben.")
        doc = self._store.load()
        links = dict(doc.get("catalog_links", {}))
        results = []
        for item in items:
            if not isinstance(item, dict):
                continue
            res = self._sync.sync_device_type(
                item, create_material=bool(item.get("create_material", True)),
                create_tga=bool(item.get("create_tga", True)),
                existing_material_ref=str(item.get("existing_material_ref") or ""),
            )
            tkey = str(item.get("type_key") or self._sync.type_key(
                str(item.get("provider") or "hue"), str(item.get("model_id") or ""), str(item.get("product_name") or ""),
            ))
            links[tkey] = {"material_ref": res["material_ref"], "tga_ref": res["tga_ref"]}
            results.append({"type_key": tkey, **res})
        doc["catalog_links"] = links
        self._store.save(doc)
        return {"ok": True, "results": results}

    def _catalog_link(self, request: Dict[str, Any]) -> Dict[str, Any]:
        tkey = str(request.get("type_key") or "").strip()
        if not tkey:
            raise ValueError("type_key fehlt.")
        doc = self._store.load()
        doc.setdefault("catalog_links", {})[tkey] = {
            "material_ref": str(request.get("material_ref") or "").strip(),
            "tga_ref": str(request.get("tga_ref") or "").strip(),
        }
        self._store.save(doc)
        return {"ok": True, "catalog_links": doc["catalog_links"]}

    def _part_link(self, request: Dict[str, Any]) -> Dict[str, Any]:
        device_id = str(request.get("device_id") or "").strip()
        part_id = str(request.get("part_id") or "").strip()
        if not device_id and not part_id:
            raise ValueError("device_id oder part_id erforderlich.")
        doc = self._store.load()
        links = {k: v for k, v in (doc.get("part_links") or {}).items()
                 if k != part_id and (not device_id or v != device_id)}
        if part_id and device_id:
            links[part_id] = device_id
        doc["part_links"] = links
        self._store.save(doc)
        return {"ok": True, "part_links": links}

    def _lights_state(self, request: Dict[str, Any]) -> Dict[str, Any]:
        doc = self._store.load()
        raw = self._collect_inventory(doc, str(request.get("provider_id") or "").strip().lower(), persist=False)
        payload = SmartHomeLightState.build_map(raw["devices"], doc.get("part_links", {}))
        payload["errors"] = raw["errors"]
        return payload
