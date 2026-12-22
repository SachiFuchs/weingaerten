"""Native Windows Credential Manager storage for Smart Home secrets (stdlib ctypes only)."""
import ctypes
from ctypes import wintypes
import json
import logging
import sys
from typing import Any, Dict, Optional

from .win32_credential import Win32Credential

logger = logging.getLogger(__name__)

CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168
TARGET_PREFIX = "weingaerten:smarthome"


class CredentialStore:
    """Stores and retrieves Smart Home secrets in the Windows Credential Manager.

    Each secret payload is stored as a UTF-8 JSON blob under a generic Windows
    credential named ``weingaerten:smarthome:<home_id>:<provider_id>``.
    """

    def __init__(self, advapi: Any = None, platform: Optional[str] = None) -> None:
        """Args:
            advapi: optional Win32 advapi32 library handle (injectable for tests).
            platform: optional platform override (defaults to ``sys.platform``).
        """
        self._platform = platform if platform is not None else sys.platform
        self._advapi = advapi
        if self._advapi is None and self._platform == "win32":
            self._advapi = self._load_advapi()

    @staticmethod
    def _load_advapi() -> Any:
        lib = ctypes.WinDLL("advapi32", use_last_error=True)
        lib.CredWriteW.argtypes = [ctypes.POINTER(Win32Credential), wintypes.DWORD]
        lib.CredWriteW.restype = wintypes.BOOL
        lib.CredReadW.argtypes = [wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(Win32Credential))]
        lib.CredReadW.restype = wintypes.BOOL
        lib.CredDeleteW.argtypes = [wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
        lib.CredDeleteW.restype = wintypes.BOOL
        lib.CredFree.argtypes = [ctypes.c_void_p]
        lib.CredFree.restype = None
        return lib

    @property
    def available(self) -> bool:
        """Return True when the Windows Credential Manager backend is available."""
        return self._platform == "win32" and self._advapi is not None

    @staticmethod
    def target_name(home_id: str, provider_id: str) -> str:
        """Return the Windows Credential Manager target identifier."""
        return "%s:%s:%s" % (TARGET_PREFIX, home_id, provider_id)

    @staticmethod
    def mask_value(value: str) -> str:
        """Return a masked display representation of a secret string."""
        if not value:
            return ""
        if len(value) <= 6:
            return "*" * len(value)
        return "••••••••" + value[-4:]

    def get_secret(self, home_id: str, provider_id: str) -> Optional[Dict[str, Any]]:
        """Read a secret JSON dict from the Windows Credential Manager.

        Args:
            home_id: active home identifier.
            provider_id: provider slug (e.g. ``hue``, ``tuya``).

        Returns:
            Decoded secret dict, or None when no entry exists.

        Raises:
            RuntimeError: if the Windows Keystore is unavailable or returns an OS error.
        """
        if not self.available:
            raise RuntimeError("Windows Credential Manager ist auf diesem System nicht verfügbar.")
        target = self.target_name(home_id, provider_id)
        cred_ptr = ctypes.POINTER(Win32Credential)()
        ok = self._advapi.CredReadW(target, CRED_TYPE_GENERIC, 0, ctypes.byref(cred_ptr))
        if not ok:
            err = ctypes.get_last_error()
            if err == ERROR_NOT_FOUND:
                return None
            logger.warning("CredReadW failed for %s with Win32 error %d", target, err)
            raise RuntimeError("Windows Keystore Lesefehler (Code %d)." % err)
        try:
            cred = cred_ptr.contents
            raw = ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
            return self._decode_blob(raw)
        finally:
            self._advapi.CredFree(cred_ptr)

    @staticmethod
    def _decode_blob(raw: bytes) -> Dict[str, Any]:
        text = raw.decode("utf-8", errors="strict")
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"value": parsed}

    def set_secret(self, home_id: str, provider_id: str, data: Dict[str, Any],
                   username: str = "weingaerten") -> None:
        """Write a secret JSON dict into the Windows Credential Manager.

        Args:
            home_id: active home identifier.
            provider_id: provider slug.
            data: dict of secret fields (e.g. ``{"app_key": "..."}``).
            username: optional display username stored on the Windows credential.

        Raises:
            RuntimeError: if the Windows Keystore is unavailable or writing fails.
        """
        if not self.available:
            raise RuntimeError("Windows Credential Manager ist auf diesem System nicht verfügbar.")
        target = self.target_name(home_id, provider_id)
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        buf = (ctypes.c_ubyte * len(payload)).from_buffer_copy(payload)
        cred = Win32Credential()
        cred.Flags = 0
        cred.Type = CRED_TYPE_GENERIC
        cred.TargetName = target
        cred.Comment = "Weingärten Smart Home (%s)" % provider_id
        cred.CredentialBlobSize = len(payload)
        cred.CredentialBlob = buf
        cred.Persist = CRED_PERSIST_LOCAL_MACHINE
        cred.UserName = username
        ok = self._advapi.CredWriteW(ctypes.byref(cred), 0)
        if not ok:
            err = ctypes.get_last_error()
            logger.error("CredWriteW failed for %s with Win32 error %d", target, err)
            raise RuntimeError("Windows Keystore Schreibfehler (Code %d)." % err)
        logger.info("Stored Smart Home credentials in Windows Keystore for %s", target)

    def delete_secret(self, home_id: str, provider_id: str) -> bool:
        """Remove a stored secret from the Windows Credential Manager.

        Args:
            home_id: active home identifier.
            provider_id: provider slug.

        Returns:
            True if an entry was deleted, False if none existed.
        """
        if not self.available:
            raise RuntimeError("Windows Credential Manager ist auf diesem System nicht verfügbar.")
        target = self.target_name(home_id, provider_id)
        ok = self._advapi.CredDeleteW(target, CRED_TYPE_GENERIC, 0)
        if not ok:
            err = ctypes.get_last_error()
            if err == ERROR_NOT_FOUND:
                return False
            logger.error("CredDeleteW failed for %s with Win32 error %d", target, err)
            raise RuntimeError("Windows Keystore Löschfehler (Code %d)." % err)
        logger.info("Deleted Smart Home credentials from Windows Keystore for %s", target)
        return True
