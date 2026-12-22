"""Stdlib-only HTTPS/HTTP client for local Philips Hue Bridges (CLIP API v2)."""
import ipaddress
import json
import logging
import socket
import ssl
from typing import Any, Dict, Optional
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 5.0


class HueHttpClient:
    """Performs validated local network requests against a Philips Hue Bridge."""

    def __init__(self, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> None:
        """Args:
            timeout: socket timeout in seconds for Bridge requests.
        """
        self._timeout = timeout
        # Hue Bridges use a local self-signed TLS certificate on the LAN IP.
        self._ssl_ctx = ssl.create_default_context()
        self._ssl_ctx.check_hostname = False
        self._ssl_ctx.verify_mode = ssl.CERT_NONE

    @staticmethod
    def validate_host(raw_host: str) -> str:
        """Validate and normalize a local Hue Bridge host or IP address.

        Args:
            raw_host: IP address, hostname, or URL like ``http://192.168.2.33/``.

        Returns:
            Cleaned host string (e.g. ``192.168.2.33``).

        Raises:
            ValueError: if the host is empty, malformed, or not a local/private address.
        """
        host = (raw_host or "").strip()
        for prefix in ("https://", "http://"):
            if host.lower().startswith(prefix):
                host = host[len(prefix):]
        host = host.split("/", 1)[0].strip()
        if not host or any(ch in host for ch in (" ", "@", "?", "#")):
            raise ValueError("Ungültige Bridge-Adresse.")
        host_only = host.split(":", 1)[0] if host.count(":") == 1 else host
        try:
            addr = ipaddress.ip_address(host_only)
        except ValueError:
            if not (host_only.endswith(".local") or host_only == "localhost"):
                raise ValueError("Nur lokale IP-Adressen oder .local-Hostnamen sind erlaubt.")
            return host
        if not (addr.is_private or addr.is_loopback or addr.is_link_local):
            raise ValueError("Bridge-IP muss im lokalen Netzwerk liegen.")
        return host

    def get_clip(self, host: str, app_key: str, resource: str) -> Dict[str, Any]:
        """Perform a GET request against ``/clip/v2/resource/<resource>``."""
        clean_host = self.validate_host(host)
        url = "https://%s/clip/v2/resource/%s" % (clean_host, resource.lstrip("/"))
        headers = {"hue-application-key": app_key, "Accept": "application/json"}
        return self._request_json("GET", url, headers=headers)

    def put_clip(self, host: str, app_key: str, resource: str, body: Dict[str, Any]) -> Dict[str, Any]:
        """Perform a PUT request against ``/clip/v2/resource/<resource>``."""
        clean_host = self.validate_host(host)
        url = "https://%s/clip/v2/resource/%s" % (clean_host, resource.lstrip("/"))
        headers = {
            "hue-application-key": app_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        return self._request_json("PUT", url, headers=headers, body=body)

    def post_pairing(self, host: str, device_type: str = "weingaerten#smarthome") -> Any:
        """Send a Hue Link-Button pairing request to ``POST https://<host>/api``."""
        clean_host = self.validate_host(host)
        url = "https://%s/api" % clean_host
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        payload = {"devicetype": device_type, "generateclientkey": True}
        return self._request_json("POST", url, headers=headers, body=payload)

    def _request_json(self, method: str, url: str, headers: Dict[str, str],
                      body: Optional[Dict[str, Any]] = None) -> Any:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self._timeout, context=self._ssl_ctx) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            raise self._map_http_error(exc) from exc
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
            logger.warning("Hue Bridge network error for %s: %s", url, exc)
            raise RuntimeError("Hue Bridge nicht erreichbar (%s)." % exc) from exc
        except json.JSONDecodeError as exc:
            logger.warning("Invalid JSON from Hue Bridge for %s", url)
            raise RuntimeError("Ungültige JSON-Antwort von der Hue Bridge.") from exc

    @staticmethod
    def _map_http_error(exc: urllib.error.HTTPError) -> RuntimeError:
        status = exc.code
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
        except OSError:
            detail = ""
        if status in (401, 403):
            return RuntimeError("Hue Bridge lehnt den App-Key ab (HTTP %d) – bitte neu koppeln." % status)
        if status == 404:
            return RuntimeError("Hue Ressource nicht gefunden (HTTP 404).")
        logger.warning("Hue Bridge HTTP %d: %s", status, detail)
        return RuntimeError("Hue Bridge Fehler (HTTP %d): %s" % (status, detail or exc.reason))
