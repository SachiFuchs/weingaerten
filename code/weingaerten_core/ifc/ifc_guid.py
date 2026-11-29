"""Deterministic 22-character IFC4 GloballyUniqueId generator."""
import logging
import uuid

logger = logging.getLogger(__name__)

IFC_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
NAMESPACE = uuid.UUID("6b3f0e4a-8c91-4d2e-9a40-1b2c3d4e5f60")


class IfcGuid:
    """Generates IFC4-compliant 22-character compressed Base64 GUIDs."""

    @staticmethod
    def from_key(key: str) -> str:
        """Return a deterministic 22-char IFC4 GlobalId derived from a semantic key.

        Args:
            key: unique semantic identifier (e.g. `wall:ground:w-south`).

        Returns:
            22-character string using the IFC Base64 alphabet.
        """
        raw = uuid.uuid5(NAMESPACE, key).bytes
        number = int.from_bytes(raw, "big")
        # IFC encodes 128 bits as 2 + 21*6 = 128 bits (most significant 2-bit group first)
        groups = [(number >> (6 * i)) & 0x3F for i in range(21, -1, -1)]
        groups[0] &= 0x03
        return "".join(IFC_CHARS[value] for value in groups)
