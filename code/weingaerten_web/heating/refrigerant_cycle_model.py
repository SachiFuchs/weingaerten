"""R32 split heat pump refrigeration cycle telemetry model (WSB 8-A-RME-AI)."""
import logging
import math
from typing import Any, Dict

logger = logging.getLogger(__name__)


class RefrigerantCycleModel:
    """Computes realistic R32 high-pressure (HD) and low-pressure (ND) cycle states."""

    @classmethod
    def compute(cls, outside_c: float, primary_vl_c: float, modulation_pct: int,
                is_dhw: bool) -> Dict[str, Any]:
        """Compute evaporator, condenser, compressor and EEV telemetry for R32.

        Args:
            outside_c: ambient outdoor air temperature `B1` in °C.
            primary_vl_c: condenser water outlet temperature in °C.
            modulation_pct: inverter compressor modulation (0..100 %).
            is_dhw: whether the 3-way valve is currently charging domestic hot water.

        Returns:
            Dict containing ND/HD pressures (bar), temperatures (°C), EEV opening (%),
            compressor frequency (Hz), pressure ratio and defrost indicator.
        """
        running = modulation_pct > 0
        if not running:
            p_eq = round(cls._r32_sat_pressure_bar(outside_c), 1)
            return {
                "running": False,
                "t_evap_c": round(outside_c, 1),
                "t_suction_c": round(outside_c, 1),
                "t_cond_c": round(primary_vl_c, 1),
                "t_hotgas_c": round(primary_vl_c, 1),
                "t_liquid_c": round(outside_c, 1),
                "p_nd_bar": p_eq,
                "p_hd_bar": p_eq,
                "pressure_ratio": 1.0,
                "comp_hz": 0,
                "eev_pct": 0,
                "defrost_risk": False,
                "four_way_mode": "Standby",
            }

        evap_dt = 5.0 + 0.03 * modulation_pct
        cond_dt = 3.5 + 0.025 * modulation_pct
        t_evap = outside_c - evap_dt
        t_suction = t_evap + 4.5  # superheat (Überhitzung) protecting compressor
        t_cond = primary_vl_c + cond_dt
        t_hotgas = t_cond + 18.0 + 0.14 * modulation_pct + (4.0 if is_dhw else 0.0)
        t_liquid = max(outside_c + 2.0, t_cond - 5.2)  # subcooling (Unterkühlung)

        p_nd = cls._r32_sat_pressure_bar(t_evap)
        p_hd = cls._r32_sat_pressure_bar(t_cond)
        ratio = round(p_hd / max(0.5, p_nd), 2)
        comp_hz = int(round(20 + 0.75 * modulation_pct))
        eev_pct = int(max(12, min(96, round(18 + 0.72 * modulation_pct))))
        defrost_risk = outside_c <= 3.0 and t_evap <= -2.5

        logger.debug(
            "R32 cycle: ND=%.1f bar (%.1f C), HD=%.1f bar (%.1f C), EEV=%d%%",
            p_nd, t_evap, p_hd, t_cond, eev_pct,
        )
        return {
            "running": True,
            "t_evap_c": round(t_evap, 1),
            "t_suction_c": round(t_suction, 1),
            "t_cond_c": round(t_cond, 1),
            "t_hotgas_c": round(t_hotgas, 1),
            "t_liquid_c": round(t_liquid, 1),
            "p_nd_bar": round(p_nd, 1),
            "p_hd_bar": round(p_hd, 1),
            "pressure_ratio": ratio,
            "comp_hz": comp_hz,
            "eev_pct": eev_pct,
            "defrost_risk": defrost_risk,
            "four_way_mode": "Heizen (4-Wege A→B)",
        }

    @staticmethod
    def _r32_sat_pressure_bar(temp_c: float) -> float:
        """Approximate R32 saturation vapor pressure (bar abs) for -30..+65 °C."""
        clamped = max(-30.0, min(65.0, temp_c))
        return 8.13 * math.exp(0.0315 * clamped - 0.000095 * clamped * clamped)
