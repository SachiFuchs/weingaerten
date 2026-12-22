"""Stdlib-only HTTPS client for the Tuya Cloud OpenAPI (HMAC-SHA256 signing)."""
import hashlib
import hmac
import json
import logging
import time
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger(__name__)

DEFAULT_TUYA_ENDPOINT = "https://openapi.tuyaeu.com"
ALLOWED_HOST_PREFIXES = ("openapi.tuya", "openapi-weaz.tuya")


class TuyaCloudClient:
    """Performs signed HTTPS requests against the Tuya IoT Cloud OpenAPI."""

    def __init__(self, timeout: float = 15.0) -> None:
        """Args:
            timeout: socket timeout in seconds for Tuya Cloud API calls.
        """
        self._timeout = timeout

    @staticmethod
    def validate_endpoint(endpoint: str) -> str:
        """Validate and normalize a Tuya Cloud OpenAPI base URL.

        Args:
            endpoint: Tuya OpenAPI base URL (e.g. ``https://openapi.tuyaeu.com``).

        Returns:
            Normalized base URL without trailing slash.

        Raises:
            ValueError: if the URL is not a valid Tuya HTTPS OpenAPI endpoint.
        """
        cleaned = str(endpoint or DEFAULT_TUYA_ENDPOINT).strip().rstrip("/")
        parsed = urllib.parse.urlparse(cleaned)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not host.endswith(".com"):
            raise ValueError("Ungültiger Tuya-Endpoint (HTTPS erwartet): %s" % cleaned)
        if not any(host.startswith(prefix) for prefix in ALLOWED_HOST_PREFIXES):
            raise ValueError("Ungültiger Tuya-API-Host: %s" % host)
        return "%s://%s" % (parsed.scheme, host)

    def get_token(self, endpoint: str, access_id: str, access_secret: str) -> Dict[str, Any]:
        """Request a short-lived Tuya Cloud access token.

        Args:
            endpoint: Tuya OpenAPI base URL.
            access_id: Tuya Cloud project Access ID / Client ID.
            access_secret: Tuya Cloud project Access Secret / Client Secret.

        Returns:
            Token payload dict containing ``access_token``, ``uid``, ``expire_time``.
        """
        resp = self._request("GET", endpoint, "/v1.0/token?grant_type=1", access_id, access_secret)
        result = resp.get("result")
        if not isinstance(result, dict) or not result.get("access_token"):
            raise RuntimeError("Tuya Cloud hat keinen Access-Token zurückgegeben.")
        return result

    def list_devices(self, endpoint: str, access_id: str, access_secret: str,
                     token: str, page_size: int = 50) -> List[Dict[str, Any]]:
        """Fetch all devices associated with linked Tuya/Smart-Life app accounts.

        Args:
            endpoint: Tuya OpenAPI base URL.
            access_id: Tuya Cloud Access ID.
            access_secret: Tuya Cloud Access Secret.
            token: active Tuya Cloud access token.
            page_size: number of devices requested per page (max 100).

        Returns:
            List of raw Tuya device dicts including ``status`` data points.
        """
        devices: List[Dict[str, Any]] = []
        last_row_key = ""
        for _ in range(20):
            query = urllib.parse.urlencode({"last_row_key": last_row_key, "size": page_size})
            path = "/v1.0/iot-01/associated-users/devices?%s" % query
            resp = self._request("GET", endpoint, path, access_id, access_secret, token=token)
            result = resp.get("result") or {}
            batch = result.get("devices") if isinstance(result, dict) else []
            if isinstance(batch, list):
                devices.extend(item for item in batch if isinstance(item, dict))
            if not isinstance(result, dict) or not result.get("has_more"):
                break
            next_key = str(result.get("last_row_key") or "")
            if not next_key or next_key == last_row_key:
                break
            last_row_key = next_key
        logger.info("Fetched %d Tuya devices from %s", len(devices), endpoint)
        return devices

    def rename_device(self, endpoint: str, access_id: str, access_secret: str,
                      token: str, device_id: str, new_name: str) -> Dict[str, Any]:
        """Rename a device in Tuya Cloud via ``PUT /v1.0/devices/{device_id}``.

        Args:
            endpoint: Tuya OpenAPI base URL.
            access_id: Tuya Cloud Access ID.
            access_secret: Tuya Cloud Access Secret.
            token: active Tuya Cloud access token.
            device_id: Tuya device identifier.
            new_name: new device name.

        Returns:
            Raw Tuya API response dict.
        """
        path = "/v1.0/devices/%s" % urllib.parse.quote(device_id, safe="")
        resp = self._request("PUT", endpoint, path, access_id, access_secret, token=token, body={"name": new_name})
        logger.info("Renamed Tuya device %s to %r", device_id, new_name)
        return resp

    def _request(self, method: str, endpoint: str, path: str, access_id: str,
                 access_secret: str, token: str = "",
                 body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        base = self.validate_endpoint(endpoint)
        payload = json.dumps(body, separators=(",", ":")).encode("utf-8") if body is not None else b""
        timestamp = str(int(time.time() * 1000))
        headers = self._build_headers(method, path, payload, access_id, access_secret, token, timestamp)
        req = urllib.request.Request(base + path, data=payload or None, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            logger.warning("Tuya HTTP %d for %s: %s", exc.code, path, exc.reason)
            raise RuntimeError("Tuya API HTTP-Fehler %d: %s" % (exc.code, exc.reason)) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            logger.warning("Tuya connection error for %s: %s", base, exc)
            raise RuntimeError("Tuya Cloud (%s) nicht erreichbar: %s" % (base, exc)) from exc
        if not isinstance(data, dict):
            raise RuntimeError("Unerwartete Antwort der Tuya Cloud API.")
        if not data.get("success"):
            raise RuntimeError(self._format_api_error(data))
        return data

    @staticmethod
    def _build_headers(method: str, path: str, payload: bytes, access_id: str,
                       access_secret: str, token: str, timestamp: str) -> Dict[str, str]:
        body_hash = hashlib.sha256(payload).hexdigest()
        string_to_sign = "%s\n%s\n\n%s" % (method, body_hash, path)
        sign_input = access_id + token + timestamp + string_to_sign
        signature = hmac.new(
            access_secret.encode("utf-8"),
            sign_input.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest().upper()
        headers = {
            "client_id": access_id,
            "sign": signature,
            "t": timestamp,
            "sign_method": "HMAC-SHA256",
            "Accept": "application/json",
        }
        if token:
            headers["access_token"] = token
        if payload:
            headers["Content-Type"] = "application/json"
        return headers

    @staticmethod
    def _format_api_error(data: Dict[str, Any]) -> str:
        code = data.get("code")
        msg = str(data.get("msg") or "Unbekannter Tuya-Fehler")
        if code == 28841002:
            return "Tuya IoT Core Trial abgelaufen (Code 28841002) – bitte auf eu.iot.tuya.com verlängern."
        return "Tuya API Fehler (%s): %s" % (code, msg)
