"""Deterministic revision digest derived from the loaded model data."""
import hashlib
import json
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


class ModelRevision:
    """Computes a stable SHA-256 revision string from the raw loaded model."""

    @staticmethod
    def compute(model: Dict[str, Any]) -> str:
        """Return a deterministic hex digest for the house, storeys and catalog elements.

        Args:
            model: the loaded model dictionary.

        Returns:
            Hexadecimal SHA-256 revision token.
        """
        payload = {
            "house": model.get("house"),
            "storeys": model.get("storeys") or {},
            "elements": model.get("elements") or {},
        }
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        logger.debug("computed model revision %s", digest[:12])
        return digest
