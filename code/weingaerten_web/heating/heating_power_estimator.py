"""Electrical power consumption estimator with dynamic uncertainty intervals for /heizung."""
import logging
from typing import Any, Dict, List, Tuple

logger = logging.getLogger(__name__)

CONTROLS_BASE_W = 15.0
PUMP_MIN_W = 5.0
PUMP_VAR_W = 29.0  # Grundfos Alpha2.2 25-60: 5..34 W depending on flow
DG_MAX_FLOW_LPM = 5.5
EG_MAX_FLOW_LPM = 7.2
AUX_UNCERTAINTY = 0.20
DIRECT_EL_UNCERTAINTY = 0.03
STANDBY_UNCERTAINTY = 0.20
DEFAULT_ELECTRICITY_PRICE_EUR_KWH = 0.35
MAX_ELECTRICITY_PRICE_EUR_KWH = 5.0


class HeatingPowerEstimator:
    """Estimates current electrical power draw (kW), component breakdown and min/max bounds."""

    @classmethod
    def estimate(
        cls,
        hp_el_kw: float,
        e_heater_kw: float,
        e9_kw: float,
        modulation_pct: int,
        defrost_risk: bool,
        m1_running: bool,
        dg_flow_lpm: float,
        m22_running: bool,
        eg_flow_lpm: float,
        live_room_sensors: int = 0,
        modbus_live: bool = False,
        electricity_price_eur_kwh: float = DEFAULT_ELECTRICITY_PRICE_EUR_KWH,
    ) -> Dict[str, Any]:
        """Compute nominal electrical power, component breakdown and realistic min/max interval.

        Args:
            hp_el_kw: estimated heat pump electrical input (compressor + outdoor unit) in kW.
            e_heater_kw: active integrated electric backup heater power in kW.
            e9_kw: active DHW flange heater E9 power in kW.
            modulation_pct: inverter compressor modulation in percent (0..100).
            defrost_risk: True when evaporator conditions indicate icing / defrost losses.
            m1_running: True when HK1 (DG) circulation pump M1 is running.
            dg_flow_lpm: HK1 total volumetric flow in l/min.
            m22_running: True when HK2 (EG) circulation pump M2.2 is running.
            eg_flow_lpm: HK2 total volumetric flow in l/min.
            live_room_sensors: number of live room climate sensors feeding the simulation.
            modbus_live: True when live heat pump readings come via Weishaupt Modbus TCP.
            electricity_price_eur_kwh: electricity tariff in EUR/kWh (clamped to 0..5).

        Returns:
            Structured power estimation dict with nominal/min/max kW, percentages, 24h energy
            and cost projections, component breakdown and human-readable uncertainty factors.
        """
        m1_w = cls._pump_power_w(m1_running, dg_flow_lpm, DG_MAX_FLOW_LPM)
        m22_w = cls._pump_power_w(m22_running, eg_flow_lpm, EG_MAX_FLOW_LPM)
        aux_w = m1_w + m22_w + CONTROLS_BASE_W
        direct_kw = max(0.0, e_heater_kw) + max(0.0, e9_kw)
        hp_kw = max(0.0, hp_el_kw)

        hp_low, hp_high, factors = cls._hp_uncertainty_bounds(
            modulation_pct, defrost_risk, live_room_sensors, modbus_live,
        )
        nominal_kw, min_kw, max_kw = cls._combine_bounds_kw(
            hp_kw, aux_w / 1000.0, direct_kw, hp_low, hp_high,
        )
        price = max(0.0, min(MAX_ELECTRICITY_PRICE_EUR_KWH, float(electricity_price_eur_kwh)))
        basis = (
            "Live (Modbus)" if modbus_live
            else ("Simulation + Live-Sensoren" if live_room_sensors > 0 else "Simulation")
        )
        breakdown = {
            "hp_kw": round(hp_kw, 2),
            "aux_w": int(round(aux_w)),
            "m1_w": int(round(m1_w)),
            "m22_w": int(round(m22_w)),
            "controls_w": int(round(CONTROLS_BASE_W)),
            "direct_el_kw": round(direct_kw, 2),
        }
        return cls._build_result(nominal_kw, min_kw, max_kw, price, basis, factors, breakdown)

    @staticmethod
    def _combine_bounds_kw(
        hp_kw: float, aux_kw: float, direct_kw: float, hp_low: float, hp_high: float,
    ) -> Tuple[float, float, float]:
        """Combine component electrical powers and their individual tolerances into (nom, min, max)."""
        nominal_kw = hp_kw + aux_kw + direct_kw
        min_kw = max(
            0.01,
            hp_kw * (1.0 - hp_low)
            + aux_kw * (1.0 - AUX_UNCERTAINTY)
            + direct_kw * (1.0 - DIRECT_EL_UNCERTAINTY),
        )
        max_kw = (
            hp_kw * (1.0 + hp_high)
            + aux_kw * (1.0 + AUX_UNCERTAINTY)
            + direct_kw * (1.0 + DIRECT_EL_UNCERTAINTY)
        )
        return nominal_kw, min_kw, max_kw

    @staticmethod
    def _build_result(
        nominal_kw: float,
        min_kw: float,
        max_kw: float,
        price_eur_kwh: float,
        basis_label: str,
        factors: List[str],
        breakdown: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Format power, 24h energy and electricity cost intervals into the API payload dict."""
        minus_pct = int(round(((nominal_kw - min_kw) / nominal_kw) * 100.0)) if nominal_kw > 0.0 else 0
        plus_pct = int(round(((max_kw - nominal_kw) / nominal_kw) * 100.0)) if nominal_kw > 0.0 else 0
        logger.debug(
            "Power estimate: %.2f kW [%.2f..%.2f kW] (-%d/+%d%%), price=%.4f EUR/kWh",
            nominal_kw, min_kw, max_kw, minus_pct, plus_pct, price_eur_kwh,
        )
        return {
            "nominal_kw": round(nominal_kw, 2),
            "min_kw": round(min_kw, 2),
            "max_kw": round(max_kw, 2),
            "minus_pct": minus_pct,
            "plus_pct": plus_pct,
            "is_symmetric": abs(minus_pct - plus_pct) <= 1,
            "symmetric_pct": int(round((minus_pct + plus_pct) / 2.0)),
            "kwh_24h": round(nominal_kw * 24.0, 1),
            "kwh_24h_min": round(min_kw * 24.0, 1),
            "kwh_24h_max": round(max_kw * 24.0, 1),
            "price_eur_kwh": round(price_eur_kwh, 4),
            "eur_h": round(nominal_kw * price_eur_kwh, 2),
            "eur_24h": round(nominal_kw * 24.0 * price_eur_kwh, 2),
            "eur_24h_min": round(min_kw * 24.0 * price_eur_kwh, 2),
            "eur_24h_max": round(max_kw * 24.0 * price_eur_kwh, 2),
            "basis_label": basis_label,
            "factors": factors,
            "breakdown": breakdown,
        }

    @staticmethod
    def _pump_power_w(running: bool, flow_lpm: float, ref_flow_lpm: float) -> float:
        """Approximate Alpha2.2 circulation pump electrical power (W) from volumetric flow."""
        if not running:
            return 0.0
        load_ratio = max(0.0, min(1.0, flow_lpm / max(0.5, ref_flow_lpm)))
        return PUMP_MIN_W + PUMP_VAR_W * (load_ratio ** 1.5)

    @staticmethod
    def _hp_uncertainty_bounds(
        modulation_pct: int,
        defrost_risk: bool,
        live_room_sensors: int,
        modbus_live: bool,
    ) -> Tuple[float, float, List[str]]:
        """Return fractional (low, high) uncertainty for the heat pump share and reasons."""
        if modulation_pct <= 0:
            return STANDBY_UNCERTAINTY, STANDBY_UNCERTAINTY, ["Standby-Grundlast (±20 %)"]

        if modbus_live:
            low_frac, high_frac = 0.06, 0.06
            factors: List[str] = ["Modbus-Live-Basis (±6 %)"]
        elif live_room_sensors > 0:
            low_frac, high_frac = 0.12, 0.12
            factors = ["Datenblatt- & Hydraulik-Toleranz (±12 %)"]
        else:
            low_frac, high_frac = 0.14, 0.14
            factors = ["Datenblatt- & Raumtemp.-Toleranz (±14 %)"]

        if defrost_risk:
            # Icing / defrost cycles increase real electricity consumption asymmetrically
            high_frac += 0.12
            factors.append("Abtau-Risiko (+12 %)")

        if modulation_pct < 25:
            high_frac += 0.05
            factors.append("Taktungs-Zuschlag (<25 % Last)")
        elif modulation_pct > 85:
            high_frac += 0.05
            factors.append("Volllast-Zuschlag (>85 % Last)")
        elif 35 <= modulation_pct <= 65:
            low_frac += 0.03
            factors.append("Teillast-Optimum (−3 %)")

        return low_frac, high_frac, factors
