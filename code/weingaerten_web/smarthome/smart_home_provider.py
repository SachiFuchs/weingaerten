"""Abstract provider interface for Smart Home backends (Philips Hue, future Tuya, etc.)."""
from abc import ABC, abstractmethod
import logging
from typing import Any, Dict, Tuple

logger = logging.getLogger(__name__)


class SmartHomeProvider(ABC):
    """Base contract for every Smart Home integration in Weingärten."""

    provider_id: str = ""
    display_name: str = ""
    description: str = ""
    capabilities: Tuple[str, ...] = ()

    @abstractmethod
    def default_config(self) -> Dict[str, Any]:
        """Return default non-sensitive provider configuration."""

    @abstractmethod
    def pair(self, config: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        """Pair with the device/bridge and return newly generated secrets.

        Args:
            config: non-sensitive provider config (e.g. host IP).
            payload: optional user input from the pairing request.

        Returns:
            Dict containing ``secrets`` (to store in CredentialStore) and optional ``meta``.
        """

    @abstractmethod
    def fetch_inventory(self, config: Dict[str, Any], secrets: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch live devices, rooms, zones, scenes and bridge metadata.

        Args:
            config: non-sensitive provider config.
            secrets: secret credentials retrieved from CredentialStore.

        Returns:
            Normalized inventory dict with keys ``provider``, ``bridge``, ``devices``,
            ``rooms``, ``zones`` and ``scenes``.
        """

    @abstractmethod
    def control(self, config: Dict[str, Any], secrets: Dict[str, Any],
                target_type: str, target_id: str, action: Dict[str, Any]) -> Dict[str, Any]:
        """Send a control command to a device, group or scene.

        Args:
            config: non-sensitive provider config.
            secrets: secret credentials retrieved from CredentialStore.
            target_type: one of ``light``, ``grouped_light``, ``scene``.
            target_id: provider-specific resource identifier.
            action: normalized action payload (e.g. ``on``, ``brightness``, ``color_hex``).

        Returns:
            Status dict confirming execution.
        """

    def rename_device(self, config: Dict[str, Any], secrets: Dict[str, Any],
                      device_id: str, new_name: str) -> Dict[str, Any]:
        """Rename a device directly at the Smart Home provider.

        Args:
            config: non-sensitive provider config.
            secrets: secret credentials retrieved from CredentialStore.
            device_id: provider-specific device identifier.
            new_name: new display name to store on the bridge or cloud.

        Returns:
            Status dict confirming the rename.
        """
        raise ValueError("Umbenennen wird für Provider %s nicht unterstützt." % (self.display_name or self.provider_id))
