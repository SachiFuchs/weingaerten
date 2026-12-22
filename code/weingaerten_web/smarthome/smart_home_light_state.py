"""Builds compact live light states mapped to placed 3D TGA part IDs."""
import logging
from typing import Any, Dict, List

from .hue_color_math import HueColorMath

logger = logging.getLogger(__name__)

DEFAULT_WARM_HEX = "#FFD27D"


class SmartHomeLightState:
    """Resolves Smart Home devices and ``part_links`` into 3D-ready light state payloads."""

    @classmethod
    def build_map(cls, devices: List[Dict[str, Any]],
                  part_links: Dict[str, str]) -> Dict[str, Any]:
        """Return ``{"by_part": ..., "by_device": ..., "part_links": ...}`` for 3D views.

        Args:
            devices: normalized Smart Home devices returned by providers.
            part_links: mapping of ``tga_part_id -> device_id``.

        Returns:
            Dict containing normalized light state entries keyed by device ID and TGA part ID.
        """
        by_device: Dict[str, Dict[str, Any]] = {}
        for dev in devices:
            if not dev.get("light_id") and dev.get("category") != "light":
                continue
            entry = cls._summarize_device(dev)
            by_device[str(dev.get("id") or "")] = entry

        by_part: Dict[str, Dict[str, Any]] = {}
        for part_id, device_id in (part_links or {}).items():
            if device_id in by_device:
                by_part[part_id] = by_device[device_id]

        logger.debug("Built light state map: %d devices, %d linked parts", len(by_device), len(by_part))
        return {
            "by_part": by_part,
            "by_device": by_device,
            "part_links": dict(part_links or {}),
        }

    @classmethod
    def _summarize_device(cls, dev: Dict[str, Any]) -> Dict[str, Any]:
        state = dev.get("state") or {}
        color_hex = cls._resolve_color_hex(state)
        return {
            "device_id": str(dev.get("id") or ""),
            "light_id": str(dev.get("light_id") or ""),
            "provider": str(dev.get("provider") or "hue"),
            "name": str(dev.get("name") or ""),
            "on": bool(state.get("on", False)),
            "brightness": float(state["brightness"]) if state.get("brightness") is not None else 100.0,
            "color_temp_k": int(state["color_temp_k"]) if state.get("color_temp_k") else None,
            "color_hex": color_hex,
            "reachable": state.get("reachable", True),
            "capabilities": list(dev.get("capabilities") or []),
        }

    @staticmethod
    def _resolve_color_hex(state: Dict[str, Any]) -> str:
        raw_hex = str(state.get("color_hex") or "").strip()
        if raw_hex.startswith("#") and len(raw_hex) == 7:
            return raw_hex
        if state.get("color_temp_k"):
            return HueColorMath.kelvin_to_hex(int(state["color_temp_k"]))
        return DEFAULT_WARM_HEX
