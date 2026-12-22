"""Color and color-temperature conversion helpers for Philips Hue CLIP API v2."""
import logging
import math
from typing import Tuple

logger = logging.getLogger(__name__)


class HueColorMath:
    """Converts between sRGB hex, CIE 1931 xy, and Kelvin/Mirek color temperatures."""

    @staticmethod
    def mirek_to_kelvin(mirek: int) -> int:
        """Convert Hue mirek (153..500) to Kelvin."""
        clamped = max(153, min(500, int(mirek)))
        return int(round(1_000_000 / clamped))

    @staticmethod
    def kelvin_to_mirek(kelvin: int) -> int:
        """Convert Kelvin (2000..6500) to Hue mirek (153..500)."""
        clamped = max(2000, min(6535, int(kelvin)))
        return max(153, min(500, int(round(1_000_000 / clamped))))

    @staticmethod
    def kelvin_to_hex(kelvin: int) -> str:
        """Approximate a correlated color temperature in Kelvin (1500..10000) as ``#RRGGBB``."""
        temp = max(1500.0, min(10000.0, float(kelvin))) / 100.0
        if temp <= 66.0:
            red = 255.0
            green = 99.4708025861 * math.log(max(1.0, temp)) - 161.1195681661
            blue = 0.0 if temp <= 19.0 else 138.5177312231 * math.log(max(1.0, temp - 10.0)) - 305.0447927307
        else:
            red = 329.698727446 * pow(temp - 60.0, -0.1332047592)
            green = 288.1221695283 * pow(temp - 60.0, -0.0755148492)
            blue = 255.0
        r_byte = max(0, min(255, int(round(red))))
        g_byte = max(0, min(255, int(round(green))))
        b_byte = max(0, min(255, int(round(blue))))
        return "#%02X%02X%02X" % (r_byte, g_byte, b_byte)

    @staticmethod
    def hex_to_xy(hex_color: str) -> Tuple[float, float]:
        """Convert ``#RRGGBB`` to CIE 1931 (x, y) using Hue Wide RGB D65 matrix."""
        cleaned = (hex_color or "").strip().lstrip("#")
        if len(cleaned) != 6:
            return (0.3127, 0.3290)
        red = HueColorMath._gamma_expand(int(cleaned[0:2], 16) / 255.0)
        green = HueColorMath._gamma_expand(int(cleaned[2:4], 16) / 255.0)
        blue = HueColorMath._gamma_expand(int(cleaned[4:6], 16) / 255.0)
        x_val = red * 0.664511 + green * 0.154324 + blue * 0.162028
        y_val = red * 0.283881 + green * 0.668433 + blue * 0.047685
        z_val = red * 0.000088 + green * 0.072310 + blue * 0.986039
        total = x_val + y_val + z_val
        if total <= 1e-9:
            return (0.3127, 0.3290)
        return (round(x_val / total, 4), round(y_val / total, 4))

    @staticmethod
    def xy_to_hex(x_coord: float, y_coord: float, brightness: float = 100.0) -> str:
        """Convert CIE 1931 (x, y) and brightness (0..100) to ``#RRGGBB``."""
        y_safe = max(0.0001, float(y_coord))
        z_coord = max(0.0, 1.0 - float(x_coord) - y_safe)
        lum = max(0.05, min(1.0, float(brightness) / 100.0))
        x_val = (lum / y_safe) * float(x_coord)
        z_val = (lum / y_safe) * z_coord
        red = x_val * 1.656492 - lum * 0.354851 - z_val * 0.255038
        green = -x_val * 0.707196 + lum * 1.655397 + z_val * 0.036152
        blue = x_val * 0.051713 - lum * 0.121364 + z_val * 1.011530
        peak = max(red, green, blue, 1.0)
        r_byte = HueColorMath._gamma_compress(max(0.0, red / peak))
        g_byte = HueColorMath._gamma_compress(max(0.0, green / peak))
        b_byte = HueColorMath._gamma_compress(max(0.0, blue / peak))
        return "#%02X%02X%02X" % (r_byte, g_byte, b_byte)

    @staticmethod
    def _gamma_expand(channel: float) -> float:
        return pow((channel + 0.055) / 1.055, 2.4) if channel > 0.04045 else channel / 12.92

    @staticmethod
    def _gamma_compress(channel: float) -> int:
        comp = 12.92 * channel if channel <= 0.0031308 else 1.055 * pow(channel, 1.0 / 2.4) - 0.055
        return max(0, min(255, int(round(comp * 255.0))))
