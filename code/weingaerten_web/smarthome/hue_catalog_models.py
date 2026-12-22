"""3D TGA geometry templates (install.layout.model3d) for Philips Hue device types."""
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


class HueCatalogModels:
    """Builds schema-compliant 3D TGA `model3d` representations for Smart Home device types."""

    @classmethod
    def build_template(cls, category: str, archetype: str, product_name: str) -> Dict[str, Any]:
        """Return size, terminal_type, mounting, color and model3d primitives for a device type.

        Args:
            category: normalized category (``light``, ``switch``, ``sensor``, ``plug``, ``bridge``, ``camera``).
            archetype: Hue product archetype string (e.g. ``classic_bulb``, ``spot_bulb``).
            product_name: human-readable product name.

        Returns:
            Dict with keys ``terminal_type``, ``mounting``, ``size``, ``color``, ``primitives``.
        """
        arch = (archetype or "").lower()
        name_low = (product_name or "").lower()
        if category == "bridge":
            return cls._bridge_template()
        if category == "switch":
            return cls._button_template() if "button" in name_low else cls._dimmer_template()
        if category == "sensor":
            return cls._contact_template() if "contact" in name_low or "kontakt" in name_low else cls._motion_template()
        if category == "plug":
            return cls._plug_template()
        if category == "camera":
            return cls._camera_template()
        if "strip" in arch or "strip" in name_low:
            return cls._strip_template()
        if "spot" in arch or "gu10" in name_low:
            return cls._spot_template()
        return cls._bulb_template()

    @staticmethod
    def _bulb_template() -> Dict[str, Any]:
        prims: List[Dict[str, Any]] = [
            {"id": "socket", "name": "E27-Sockel", "kind": "cylinder", "axis": "y",
             "pos": [0.0, 0.04, 0.0], "r": 0.014, "h": 0.026, "color": "#B8BEC6", "material": "metal"},
            {"id": "neck", "name": "Lampenkörper", "kind": "cone", "axis": "y",
             "pos": [0.0, 0.012, 0.0], "r_bottom": 0.028, "r_top": 0.015, "h": 0.032, "color": "#F5F5F5", "material": "plastic"},
            {"id": "globe", "name": "Diffusor-Kolben", "kind": "sphere",
             "pos": [0.0, -0.018, 0.0], "r": 0.030, "color": "#FFF6DF", "material": "glass", "opacity": 0.9},
        ]
        return {"terminal_type": "light", "mounting": "free", "size": [0.06, 0.11, 0.06], "color": "#FFF6DF", "primitives": prims}

    @staticmethod
    def _spot_template() -> Dict[str, Any]:
        prims = [
            {"id": "housing", "name": "Spot-Gehäuse", "kind": "cylinder", "axis": "w",
             "pos": [0.0, 0.0, -0.024], "r": 0.025, "h": 0.048, "color": "#E6E8EC", "material": "plastic"},
            {"id": "bezel", "name": "Blende", "kind": "ring", "axis": "w",
             "pos": [0.0, 0.0, 0.002], "r_outer": 0.032, "r_inner": 0.022, "h": 0.006, "color": "#F8F9FA", "material": "metal"},
            {"id": "lens", "name": "Lichtaustritt", "kind": "cylinder", "axis": "w",
             "pos": [0.0, 0.0, 0.001], "r": 0.022, "h": 0.004, "color": "#FFF5D6", "material": "glass", "opacity": 0.85},
        ]
        return {"terminal_type": "light", "mounting": "flush", "size": [0.064, 0.064, 0.055], "color": "#E6E8EC", "primitives": prims}

    @staticmethod
    def _strip_template() -> Dict[str, Any]:
        prims = [
            {"id": "strip-base", "name": "LED-Band", "kind": "box",
             "pos": [0.0, 0.0, 0.003], "size": [0.30, 0.015, 0.005], "color": "#F2F4F7", "material": "plastic"},
            {"id": "strip-glow", "name": "Diffusor", "kind": "box",
             "pos": [0.0, 0.0, 0.006], "size": [0.29, 0.011, 0.003], "color": "#FFE082", "material": "glass", "opacity": 0.9},
        ]
        return {"terminal_type": "light", "mounting": "surface", "size": [0.30, 0.015, 0.008], "color": "#FFE082", "primitives": prims}

    @staticmethod
    def _dimmer_template() -> Dict[str, Any]:
        prims = [
            {"id": "plate", "name": "Wandplatte", "kind": "box",
             "pos": [0.0, 0.0, 0.004], "size": [0.080, 0.125, 0.008], "color": "#F5F6F7", "material": "plastic"},
            {"id": "remote", "name": "Dimmer-Bedienteil", "kind": "box",
             "pos": [0.0, 0.0, 0.012], "size": [0.036, 0.092, 0.010], "color": "#FFFFFF", "material": "plastic"},
            {"id": "btn-top", "name": "Ein/Aus-Taste", "kind": "box",
             "pos": [0.0, 0.028, 0.018], "size": [0.028, 0.018, 0.002], "color": "#E0E4E8", "material": "plastic"},
            {"id": "btn-bot", "name": "Hue-Taste", "kind": "box",
             "pos": [0.0, -0.028, 0.018], "size": [0.028, 0.018, 0.002], "color": "#D0D7DE", "material": "plastic"},
        ]
        return {"terminal_type": "switch", "mounting": "surface", "size": [0.08, 0.125, 0.02], "color": "#F5F6F7", "primitives": prims}

    @staticmethod
    def _button_template() -> Dict[str, Any]:
        prims = [
            {"id": "base", "name": "Wandplatte", "kind": "box",
             "pos": [0.0, 0.0, 0.003], "size": [0.076, 0.076, 0.006], "color": "#F4F5F7", "material": "plastic"},
            {"id": "btn", "name": "Smart Button", "kind": "cylinder", "axis": "w",
             "pos": [0.0, 0.0, 0.011], "r": 0.016, "h": 0.012, "color": "#FFFFFF", "material": "plastic"},
        ]
        return {"terminal_type": "switch", "mounting": "surface", "size": [0.076, 0.076, 0.018], "color": "#FFFFFF", "primitives": prims}

    @staticmethod
    def _motion_template() -> Dict[str, Any]:
        prims = [
            {"id": "body", "name": "Sensorgehäuse", "kind": "box",
             "pos": [0.0, 0.0, 0.012], "size": [0.055, 0.055, 0.024], "color": "#F5F6F8", "material": "plastic"},
            {"id": "dome", "name": "PIR-Linse", "kind": "sphere",
             "pos": [0.0, 0.0, 0.024], "r": 0.016, "color": "#E9ECEF", "material": "matte"},
        ]
        return {"terminal_type": "switch", "mounting": "surface", "size": [0.055, 0.055, 0.036], "color": "#F5F6F8", "primitives": prims}

    @staticmethod
    def _contact_template() -> Dict[str, Any]:
        prims = [
            {"id": "sensor", "name": "Kontaktsensor", "kind": "box",
             "pos": [-0.012, 0.0, 0.010], "size": [0.022, 0.070, 0.020], "color": "#FFFFFF", "material": "plastic"},
            {"id": "magnet", "name": "Magnet", "kind": "box",
             "pos": [0.016, 0.0, 0.008], "size": [0.012, 0.040, 0.014], "color": "#ECEFF2", "material": "plastic"},
        ]
        return {"terminal_type": "switch", "mounting": "surface", "size": [0.048, 0.070, 0.020], "color": "#FFFFFF", "primitives": prims}

    @staticmethod
    def _plug_template() -> Dict[str, Any]:
        prims = [
            {"id": "body", "name": "Smart Plug Gehäuse", "kind": "box",
             "pos": [0.0, 0.0, 0.025], "size": [0.052, 0.084, 0.050], "color": "#FFFFFF", "material": "plastic"},
            {"id": "outlet", "name": "Steckdose", "kind": "cylinder", "axis": "w",
             "pos": [0.0, 0.0, 0.048], "r": 0.019, "h": 0.008, "color": "#D8DDE3", "material": "plastic"},
        ]
        return {"terminal_type": "socket", "mounting": "surface", "size": [0.052, 0.084, 0.052], "color": "#FFFFFF", "primitives": prims}

    @staticmethod
    def _bridge_template() -> Dict[str, Any]:
        prims = [
            {"id": "chassis", "name": "Hue Bridge Gehäuse", "kind": "box",
             "pos": [0.0, 0.0, 0.013], "size": [0.091, 0.091, 0.026], "color": "#F7F8FA", "material": "plastic"},
            {"id": "link-ring", "name": "Link-Button Ring", "kind": "ring", "axis": "w",
             "pos": [0.0, 0.0, 0.027], "r_outer": 0.018, "r_inner": 0.013, "h": 0.003, "color": "#1C69D4", "material": "plastic"},
        ]
        return {"terminal_type": "distribution_board", "mounting": "surface", "size": [0.091, 0.091, 0.028], "color": "#F7F8FA", "primitives": prims}

    @staticmethod
    def _camera_template() -> Dict[str, Any]:
        prims = [
            {"id": "stand", "name": "Halterung", "kind": "cylinder", "axis": "w",
             "pos": [0.0, 0.0, 0.015], "r": 0.024, "h": 0.030, "color": "#2C3036", "material": "plastic"},
            {"id": "head", "name": "Kamerakopf", "kind": "sphere",
             "pos": [0.0, 0.0, 0.048], "r": 0.032, "color": "#1F2328", "material": "plastic"},
            {"id": "lens", "name": "Objektiv", "kind": "cylinder", "axis": "w",
             "pos": [0.0, 0.0, 0.076], "r": 0.014, "h": 0.008, "color": "#111418", "material": "glass", "opacity": 0.7},
        ]
        return {"terminal_type": "switch", "mounting": "surface", "size": [0.064, 0.064, 0.082], "color": "#1F2328", "primitives": prims}
