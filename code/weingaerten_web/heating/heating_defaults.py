"""Default heating system controls, manual readings, circuit specs and simulation presets."""
import copy
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

DG_CIRCUITS: List[Dict[str, Any]] = [
    {"id": "dg-hk01", "valve": "dg_v1", "label": "HK 01 – Schlafzimmer West", "room": "Schlafzimmer",
     "panels": 10, "area_m2": 6.56, "nominal_w": 570, "nominal_lpm": 1.63, "pipe_m": 96.82, "vol_l": 7.53},
    {"id": "dg-hk02", "valve": "dg_v2", "label": "HK 02 – Schlafzimmer Ost", "room": "Schlafzimmer",
     "panels": 9, "area_m2": 5.90, "nominal_w": 513, "nominal_lpm": 1.47, "pipe_m": 65.72, "vol_l": 4.40},
    {"id": "dg-hk03", "valve": "dg_v3", "label": "HK 03 – Bad DG", "room": "Bad DG",
     "panels": 7, "area_m2": 4.59, "nominal_w": 399, "nominal_lpm": 1.14, "pipe_m": 51.47, "vol_l": 3.42},
    {"id": "dg-hk04", "valve": "dg_v4", "label": "HK 04 – Treppenzimmer", "room": "Treppenzimmer",
     "panels": 6, "area_m2": 3.94, "nominal_w": 342, "nominal_lpm": 0.98, "pipe_m": 58.58, "vol_l": 4.59},
]

EG_CIRCUITS: List[Dict[str, Any]] = [
    {"id": "eg-hk1", "valve": "eg_v1", "label": "HK 1 – WZ Nord", "room": "Wohnzimmer",
     "va_cm": 15, "area_m2": 6.76, "nominal_w": 430, "nominal_lpm": 1.23, "pipe_m": 52.59, "vol_l": 4.13},
    {"id": "eg-hk2", "valve": "eg_v2", "label": "HK 2 – WZ Süd-West", "room": "Wohnzimmer",
     "va_cm": 15, "area_m2": 5.65, "nominal_w": 360, "nominal_lpm": 1.03, "pipe_m": 46.17, "vol_l": 3.63},
    {"id": "eg-hk3", "valve": "eg_v3", "label": "HK 3 – WZ Süd", "room": "Wohnzimmer",
     "va_cm": 15, "area_m2": 5.65, "nominal_w": 360, "nominal_lpm": 1.03, "pipe_m": 44.67, "vol_l": 3.51},
    {"id": "eg-hk4", "valve": "eg_v4", "label": "HK 4 – WZ Ost", "room": "Wohnzimmer",
     "va_cm": 15, "area_m2": 5.48, "nominal_w": 350, "nominal_lpm": 1.00, "pipe_m": 46.64, "vol_l": 3.66},
    {"id": "eg-hk5", "valve": "eg_v5", "label": "HK 5 – Küche", "room": "Küche",
     "va_cm": 15, "area_m2": 6.59, "nominal_w": 410, "nominal_lpm": 1.18, "pipe_m": 42.68, "vol_l": 3.35},
    {"id": "eg-hk6", "valve": "eg_v6", "label": "HK 6 – Bad EG", "room": "Bad EG",
     "va_cm": 10, "area_m2": 3.09, "nominal_w": 270, "nominal_lpm": 0.77, "pipe_m": 30.94, "vol_l": 2.43},
    {"id": "eg-hk7", "valve": "eg_v7", "label": "HK 7 – Flur", "room": "Flur",
     "va_cm": 15, "area_m2": 4.51, "nominal_w": 270, "nominal_lpm": 0.77, "pipe_m": 26.68, "vol_l": 2.10},
]

DEFAULT_CONTROLS: Dict[str, Any] = {
    "b1_outside_c": 2.0,
    "wp_mode": "heating",
    "three_way": "heating",
    "sg_ready": 2,
    "wp_modulation_pct": 58,
    "e_heater_kw": 0.0,
    "e9_kw": 0.0,
    "electricity_price_eur_kwh": 0.35,
    "dhw_target_c": 48.0,
    "dhw_current_c": 46.5,
    "hk1_curve_slope": 0.55,
    "hk1_offset_k": 0.0,
    "hk2_curve_slope": 0.35,
    "hk2_offset_k": 0.0,
    "mm2_auto": True,
    "mm2_pct": 62,
    "m1_enabled": True,
    "m22_enabled": True,
    "hk1_ball_valve": True,
    "hk2_ball_valve": True,
    "ve_ball_valve": False,
    "f51_limit_c": 45.0,
    "f52_limit_c": 50.0,
    "f51_force_trip": False,
    "f52_force_trip": False,
    "dg_v1": 85, "dg_v2": 80, "dg_v3": 95, "dg_v4": 70,
    "eg_v1": 85, "eg_v2": 80, "eg_v3": 80, "eg_v4": 75, "eg_v5": 70, "eg_v6": 95, "eg_v7": 60,
}

DEFAULT_MANUAL_READINGS: Dict[str, Any] = {
    "system_pressure_bar": 1.6,
    "kw_pressure_bar": 3.8,
    "ve_conductivity_us": 42,
    "ve_resin_ok": True,
    "water_meter_m3": 124.5,
    "dg_topmeters": {"dg_v1": 1.4, "dg_v2": 1.2, "dg_v3": 1.1, "dg_v4": 0.8},
    "eg_topmeters": {"eg_v1": 1.1, "eg_v2": 0.9, "eg_v3": 0.9, "eg_v4": 0.8, "eg_v5": 0.8, "eg_v6": 0.7, "eg_v7": 0.5},
    "notes": "Erstbefüllung / Soll-Werte nach Hydraulikplan 15 00 0 4 01 03 0 0 0",
    "updated_at": "",
}

SCENARIO_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "winter_design",
        "label": "Winter -7 °C (Auslegung)",
        "description": "Auslegungsfall: HK1 DG ~38/33 °C, HK2 EG ~32/27 °C, hohe WP-Last.",
        "overrides": {
            "b1_outside_c": -7.0, "wp_mode": "heating", "three_way": "heating", "sg_ready": 2,
            "wp_modulation_pct": 85, "e_heater_kw": 0.0, "e9_kw": 0.0, "mm2_auto": True,
            "m1_enabled": True, "m22_enabled": True, "f51_force_trip": False, "f52_force_trip": False,
            "dg_v1": 100, "dg_v2": 100, "dg_v3": 100, "dg_v4": 90,
            "eg_v1": 100, "eg_v2": 95, "eg_v3": 95, "eg_v4": 90, "eg_v5": 85, "eg_v6": 100, "eg_v7": 80,
        },
    },
    {
        "id": "transition",
        "label": "Übergangszeit +7 °C",
        "description": "Milder Herbst/Frühling: niedrige VL-Temperatur, hoher COP (~4,8).",
        "overrides": {
            "b1_outside_c": 7.0, "wp_mode": "heating", "three_way": "heating", "sg_ready": 2,
            "wp_modulation_pct": 38, "e_heater_kw": 0.0, "e9_kw": 0.0, "mm2_auto": True,
            "m1_enabled": True, "m22_enabled": True, "f51_force_trip": False, "f52_force_trip": False,
            "dg_v1": 70, "dg_v2": 65, "dg_v3": 85, "dg_v4": 50,
            "eg_v1": 70, "eg_v2": 60, "eg_v3": 60, "eg_v4": 55, "eg_v5": 50, "eg_v6": 85, "eg_v7": 40,
        },
    },
    {
        "id": "dhw_charge",
        "label": "Warmwasser-Ladung 52 °C",
        "description": "3-Wege-Ventil auf Speicher (3), Primär-VL 57 °C lädt WAS 200 LE.",
        "overrides": {
            "b1_outside_c": 5.0, "wp_mode": "dhw", "three_way": "dhw", "sg_ready": 2,
            "wp_modulation_pct": 78, "e_heater_kw": 0.0, "e9_kw": 0.0, "dhw_target_c": 52.0,
            "dhw_current_c": 44.0, "f51_force_trip": False, "f52_force_trip": False,
        },
    },
    {
        "id": "pv_surplus",
        "label": "PV-Überschuss (SG Ready + E9)",
        "description": "SG Ready Stufe 3 (Überhöhung) + Flanschheizung E9 mit 2,0 kW.",
        "overrides": {
            "b1_outside_c": 6.0, "wp_mode": "heating", "three_way": "heating", "sg_ready": 3,
            "wp_modulation_pct": 72, "e_heater_kw": 0.0, "e9_kw": 2.0, "dhw_target_c": 58.0,
            "dhw_current_c": 55.0, "mm2_auto": True, "f51_force_trip": False, "f52_force_trip": False,
        },
    },
    {
        "id": "fault_f51",
        "label": "Störung: F51 Not-Aus DG",
        "description": "Übertemperatur HK1 (>45 °C): Wächter F51 stoppt Pumpe M1 zum Schutz der Lehmwände!",
        "overrides": {
            "b1_outside_c": -5.0, "wp_mode": "heating", "three_way": "heating", "sg_ready": 3,
            "hk1_curve_slope": 0.85, "hk1_offset_k": 5.0, "f51_limit_c": 45.0,
            "f51_force_trip": True, "f52_force_trip": False, "m1_enabled": True, "m22_enabled": True,
        },
    },
]

DEFAULT_PROVIDERS: Dict[str, Any] = {
    "tuya_bridge": {
        "enabled": True,
        "label": "Tuya / Smart Life (über Smart Home)",
        "sensor_map": {"sh-dg-schlaf-th-sensor-2": "dg-hk01"},
    },
    "weishaupt_modbus": {
        "enabled": False,
        "host": "",
        "port": 502,
        "unit_id": 1,
        "label": "Weishaupt WWP-CPU COM (Modbus TCP)",
    },
    "hmip_hcu1": {
        "enabled": False,
        "host": "",
        "label": "Homematic IP HCU1 / FALMOT-C12",
    },
}


class HeatingDefaults:
    """Provides deep-copied defaults, circuit definitions and simulation presets."""

    @staticmethod
    def dg_circuits() -> List[Dict[str, Any]]:
        """Return nominal specifications of the 4 DG Naturbo wall-heating circuits."""
        return copy.deepcopy(DG_CIRCUITS)

    @staticmethod
    def eg_circuits() -> List[Dict[str, Any]]:
        """Return nominal specifications of the 7 EG floor-heating circuits."""
        return copy.deepcopy(EG_CIRCUITS)

    @staticmethod
    def presets() -> List[Dict[str, Any]]:
        """Return all simulation scenario presets."""
        return copy.deepcopy(SCENARIO_PRESETS)

    @staticmethod
    def default_document() -> Dict[str, Any]:
        """Return a fresh persisted `heating_state.json` document."""
        return {
            "version": 1,
            "mode": "simulation",
            "active_preset": "",
            "controls": copy.deepcopy(DEFAULT_CONTROLS),
            "manual_readings": copy.deepcopy(DEFAULT_MANUAL_READINGS),
            "providers": copy.deepcopy(DEFAULT_PROVIDERS),
            "log": [],
        }
