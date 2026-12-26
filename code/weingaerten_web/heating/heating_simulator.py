"""Hydraulic and thermal simulation model for Weingärten 8 (WSB 8 + Naturbo DG + Bekotec EG)."""
import logging
from typing import Any, Dict, List, Tuple

from .heating_defaults import HeatingDefaults
from .heating_power_estimator import HeatingPowerEstimator
from .refrigerant_cycle_model import RefrigerantCycleModel

logger = logging.getLogger(__name__)

MIN_PRIMARY_FLOW_M3H = 0.50
WATER_HEAT_CAP_W_PER_LPM_K = 69.77  # 1 l/min * 4186 J/(kg*K) / 60 s


class HeatingSimulator:
    """Computes flow temperatures, circuit flow rates, heat output, COP and safety alarms."""

    def simulate(self, controls: Dict[str, Any], manual_readings: Dict[str, Any],
                 live_snapshot: Dict[str, Any]) -> Dict[str, Any]:
        """Run a full steady-state thermal/hydraulic simulation step.

        Args:
            controls: current actuator, valve and setpoint parameters.
            manual_readings: analog measurements (system pressure, VE conductivity, etc.).
            live_snapshot: latest live sensor readings from `HeatingLiveBridge`.

        Returns:
            Structured telemetry dict with temperatures, flows, powers, circuits and alerts.
        """
        t_out = float(controls.get("b1_outside_c", 2.0))
        sg_ready = int(controls.get("sg_ready", 2))
        sg_boost = 4.0 if sg_ready >= 3 else (-3.0 if sg_ready == 1 else 0.0)
        is_dhw = str(controls.get("three_way", "heating")) == "dhw" or str(controls.get("wp_mode", "heating")) == "dhw"

        hk1_target = self._curve_temp(t_out, float(controls.get("hk1_curve_slope", 0.55)),
                                      22.0 + float(controls.get("hk1_offset_k", 0.0)) + sg_boost, 22.0, 52.0)
        hk2_target = self._curve_temp(t_out, float(controls.get("hk2_curve_slope", 0.35)),
                                      22.0 + float(controls.get("hk2_offset_k", 0.0)) + sg_boost * 0.7, 21.0, 46.0)
        dhw_target = float(controls.get("dhw_target_c", 48.0)) + (6.0 if sg_ready >= 3 else 0.0)
        primary_vl = max(dhw_target + 5.0, 54.0) if is_dhw else max(hk1_target + 1.5, hk2_target + 2.5)
        # During DHW charging the 3-way valve diverts primary flow to WAS 200, not to hydraulic separator (4)
        weiche_b2 = round(max(24.0, max(hk1_target, hk2_target) - 2.0 if is_dhw else primary_vl - 0.8), 1)

        f51_limit = float(controls.get("f51_limit_c", 45.0))
        f52_limit = float(controls.get("f52_limit_c", 50.0))
        f51_alarm = bool(controls.get("f51_force_trip", False)) or (weiche_b2 >= f51_limit)
        m1_running = bool(controls.get("m1_enabled", True)) and not f51_alarm and bool(controls.get("hk1_ball_valve", True))

        vl_hk1 = round(weiche_b2 if m1_running else max(21.0, weiche_b2 - 11.0), 1)
        dg_rows, dg_flow, dg_power, rl_hk1 = self._simulate_circuits(
            HeatingDefaults.dg_circuits(), controls, vl_hk1, m1_running, 38.0, 21.0, live_snapshot,
        )

        mm2_pct, vl_hk2_raw = self._compute_mixer(controls, weiche_b2, hk2_target, 26.0)
        f52_alarm = bool(controls.get("f52_force_trip", False)) or (vl_hk2_raw >= f52_limit)
        m22_running = bool(controls.get("m22_enabled", True)) and not f52_alarm and bool(controls.get("hk2_ball_valve", True))
        vl_hk2 = round(vl_hk2_raw if m22_running else max(20.5, vl_hk2_raw - 8.0), 1)
        eg_rows, eg_flow, eg_power, rl_hk2 = self._simulate_circuits(
            HeatingDefaults.eg_circuits(), controls, vl_hk2, m22_running, 32.0, 20.5, live_snapshot,
        )

        dhw_state = self._simulate_dhw(controls, is_dhw, dhw_target, primary_vl)
        live_room_sensors, modbus_live = self._live_telemetry_flags(live_snapshot)
        hyd = self._compute_primary_and_cop(
            t_out, primary_vl, dg_flow, eg_flow, dg_power, eg_power,
            dhw_state["charge_w"], is_dhw, controls, m1_running, m22_running,
            live_room_sensors, modbus_live,
        )
        alerts = self._build_alerts(
            f51_alarm, f52_alarm, f51_limit, f52_limit, hyd["b10_m3h"],
            controls, manual_readings, is_dhw,
        )
        return {
            "outside_b1_c": round(t_out, 1),
            "primary_vl_c": round(primary_vl, 1),
            "primary_rl_c": hyd["primary_rl_c"],
            "weiche_b2_c": weiche_b2,
            "dhw_b3_c": dhw_state["b3_c"],
            "dhw_top_c": dhw_state["top_c"],
            "dhw_bot_c": dhw_state["bot_c"],
            "dhw_target_c": round(dhw_target, 1),
            "hk1_dg": {
                "target_vl_c": round(hk1_target, 1), "vl_c": vl_hk1, "rl_c": rl_hk1,
                "flow_lpm": round(dg_flow, 2), "power_w": int(round(dg_power)),
                "pump_running": m1_running, "f51_alarm": f51_alarm,
            },
            "hk2_eg": {
                "target_vl_c": round(hk2_target, 1), "vl_c": vl_hk2, "rl_c": rl_hk2,
                "b62_c": vl_hk2, "mm2_pct": mm2_pct, "flow_lpm": round(eg_flow, 2),
                "power_w": int(round(eg_power)), "pump_running": m22_running, "f52_alarm": f52_alarm,
            },
            "wp": hyd,
            "dg_circuits": dg_rows,
            "eg_circuits": eg_rows,
            "alerts": alerts,
        }

    @staticmethod
    def _live_telemetry_flags(live_snapshot: Dict[str, Any]) -> Tuple[int, bool]:
        """Count active live room sensors and detect whether Weishaupt Modbus is active."""
        room_sensors = sum(
            1 for s in (live_snapshot.get("room_readings") or {}).values()
            if isinstance(s, dict) and s.get("temperature_c") is not None
        )
        modbus_live = any(
            isinstance(p, dict) and p.get("id") == "weishaupt_modbus" and p.get("state") == "active"
            for p in (live_snapshot.get("providers") or [])
        )
        return room_sensors, modbus_live

    @staticmethod
    def _curve_temp(t_out: float, slope: float, base_c: float, low_c: float, high_c: float) -> float:
        delta = max(0.0, 20.0 - t_out)
        val = base_c + slope * delta
        return max(low_c, min(high_c, val))

    @staticmethod
    def _compute_mixer(controls: Dict[str, Any], weiche_c: float, target_c: float,
                       est_rl_c: float) -> Tuple[int, float]:
        if bool(controls.get("mm2_auto", True)):
            denom = max(1.0, weiche_c - est_rl_c)
            ratio = max(0.0, min(1.0, (target_c - est_rl_c) / denom))
            pct = int(round(ratio * 100.0))
            vl = min(weiche_c, est_rl_c + ratio * denom)
            return pct, vl
        pct = max(0, min(100, int(controls.get("mm2_pct", 60))))
        vl = est_rl_c + (pct / 100.0) * max(0.0, weiche_c - est_rl_c)
        return pct, vl

    @staticmethod
    def _simulate_circuits(specs: List[Dict[str, Any]], controls: Dict[str, Any], vl_c: float,
                           pump_running: bool, design_vl_c: float, room_base_c: float,
                           live_snapshot: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], float, float, float]:
        rows: List[Dict[str, Any]] = []
        total_flow = 0.0
        total_power = 0.0
        room_readings = live_snapshot.get("room_readings") or {}
        for spec in specs:
            valve_key = spec["valve"]
            valve_pct = max(0, min(100, int(controls.get(valve_key, 80))))
            live_sensor = room_readings.get(spec["id"])
            room_temp = float(live_sensor["temperature_c"]) if (
                isinstance(live_sensor, dict) and live_sensor.get("temperature_c") is not None
            ) else room_base_c
            flow = spec["nominal_lpm"] * (valve_pct / 100.0) if pump_running else 0.0
            temp_factor = max(0.0, (vl_c - room_temp) / max(1.0, design_vl_c - room_base_c))
            power = spec["nominal_w"] * (valve_pct / 100.0) * temp_factor if pump_running else 0.0
            delta_t = min(9.0, power / (flow * WATER_HEAT_CAP_W_PER_LPM_K)) if flow > 0.05 else 0.0
            rl_c = round(max(room_temp, vl_c - delta_t), 1)
            total_flow += flow
            total_power += power
            rows.append({
                "id": spec["id"], "valve": valve_key, "label": spec["label"], "room": spec["room"],
                "valve_pct": valve_pct, "flow_lpm": round(flow, 2), "power_w": int(round(power)),
                "vl_c": round(vl_c, 1), "rl_c": rl_c, "room_c": round(room_temp, 1),
                "live_temp": live_sensor is not None and live_sensor.get("temperature_c") is not None,
                "humidity_pct": live_sensor.get("humidity_pct") if isinstance(live_sensor, dict) else None,
            })
        if total_flow > 0.05:
            weighted_rl = sum(r["rl_c"] * r["flow_lpm"] for r in rows) / total_flow
        else:
            weighted_rl = max(room_base_c, vl_c - 2.0)
        return rows, total_flow, total_power, round(weighted_rl, 1)

    @staticmethod
    def _simulate_dhw(controls: Dict[str, Any], is_dhw: bool, dhw_target: float,
                      primary_vl: float) -> Dict[str, Any]:
        e9_kw = float(controls.get("e9_kw", 0.0))
        base_b3 = float(controls.get("dhw_current_c", 46.5))
        if is_dhw:
            b3 = min(dhw_target, max(base_b3, dhw_target - 1.5))
            charge_w = max(1200.0, min(5500.0, (primary_vl - b3) * 420.0))
        else:
            b3 = min(62.0, base_b3 + e9_kw * 2.4)
            charge_w = 0.0
        return {
            "b3_c": round(b3, 1),
            "top_c": round(min(65.0, b3 + 3.2), 1),
            "bot_c": round(max(14.0, b3 - 9.5), 1),
            "charge_w": charge_w,
        }

    @staticmethod
    def _compute_primary_and_cop(t_out: float, primary_vl: float, dg_flow: float, eg_flow: float,
                                 dg_power: float, eg_power: float, dhw_charge_w: float,
                                 is_dhw: bool, controls: Dict[str, Any], m1_running: bool,
                                 m22_running: bool, live_room_sensors: int,
                                 modbus_live: bool) -> Dict[str, Any]:
        sec_flow_m3h = (dg_flow + eg_flow) * 0.06
        b10_m3h = round(max(0.85 if is_dhw else sec_flow_m3h * 1.08, 0.12), 2)
        e_heater_kw = float(controls.get("e_heater_kw", 0.0))
        e9_kw = float(controls.get("e9_kw", 0.0))
        total_th_kw = (dhw_charge_w if is_dhw else (dg_power + eg_power)) / 1000.0 + e_heater_kw + e9_kw
        # Piecewise interpolation of WSB 8 datasheet COP (A-7/W35=3.03, A2/W35=3.76, A7/W35=4.69)
        if t_out <= 2.0:
            cop_w35 = 3.76 + (t_out - 2.0) * (3.76 - 3.03) / 9.0
        else:
            cop_w35 = 3.76 + (t_out - 2.0) * (4.69 - 3.76) / 5.0
        wp_cop = max(1.6, min(5.6, cop_w35 - (primary_vl - 35.0) * 0.055))
        hp_th_kw = max(0.0, total_th_kw - e_heater_kw - e9_kw)
        hp_el_kw = hp_th_kw / wp_cop if hp_th_kw > 0.05 else 0.04
        mod_pct = min(100, max(0, int(round((hp_th_kw / 7.7) * 100.0)))) if hp_th_kw > 0.1 else 0
        cycle = RefrigerantCycleModel.compute(t_out, primary_vl, mod_pct, is_dhw)
        price_eur_kwh = float(controls.get("electricity_price_eur_kwh", 0.35))
        power_est = HeatingPowerEstimator.estimate(
            hp_el_kw=hp_el_kw, e_heater_kw=e_heater_kw, e9_kw=e9_kw,
            modulation_pct=mod_pct, defrost_risk=bool(cycle.get("defrost_risk", False)),
            m1_running=m1_running, dg_flow_lpm=dg_flow, m22_running=m22_running,
            eg_flow_lpm=eg_flow, live_room_sensors=live_room_sensors, modbus_live=modbus_live,
            electricity_price_eur_kwh=price_eur_kwh,
        )
        total_el_kw = float(power_est["nominal_kw"])
        sys_cop = round(total_th_kw / total_el_kw, 2) if total_el_kw > 0.05 else 0.0
        delta_p = (total_th_kw * 1000.0) / max(1.0, (b10_m3h / 0.06) * WATER_HEAT_CAP_W_PER_LPM_K)
        return {
            "mode": "Warmwasser-Ladung" if is_dhw else "Heizbetrieb",
            "three_way": "dhw" if is_dhw else "heating",
            "b10_m3h": b10_m3h,
            "b10_low_warning": b10_m3h < MIN_PRIMARY_FLOW_M3H,
            "modulation_pct": mod_pct,
            "thermal_kw": round(total_th_kw, 2),
            "electric_kw": round(total_el_kw, 2),
            "power_estimate": power_est,
            "cop": sys_cop,
            "primary_rl_c": round(max(18.0, primary_vl - min(8.0, delta_p)), 1),
            "e_heater_kw": e_heater_kw,
            "e9_kw": e9_kw,
            "sg_ready": int(controls.get("sg_ready", 2)),
            "cycle": cycle,
        }

    @staticmethod
    def _build_alerts(f51_alarm: bool, f52_alarm: bool, f51_limit: float, f52_limit: float,
                      b10_m3h: float, controls: Dict[str, Any], manual: Dict[str, Any],
                      is_dhw: bool) -> List[Dict[str, str]]:
        alerts: List[Dict[str, str]] = [
            {"level": "warn", "code": "Δ3-F51", "message": "Hardware-Nachrüstung offen: Temperaturwächter F51 für HK1 DG (Naturbo-Lehmwand) bei Fa. Böhringer nachbestellen."},
        ]
        if f51_alarm:
            alerts.insert(0, {"level": "alarm", "code": "F51-TRIP", "message": "ALARM F51 ausgelöst (Limit %.0f °C): Pumpe M1 gestoppt – Lehmwände im DG geschützt!" % f51_limit})
        if f52_alarm:
            alerts.insert(0, {"level": "alarm", "code": "F52-TRIP", "message": "ALARM F52 ausgelöst (Limit %.0f °C): Pumpe M2.2 gestoppt – Estrich im EG geschützt!" % f52_limit})
        if b10_m3h < MIN_PRIMARY_FLOW_M3H:
            alerts.insert(0, {"level": "alarm", "code": "B10-LOW", "message": "Mindestdurchfluss unterschritten: B10 = %.2f m³/h (< 0,50 m³/h) – Ventile öffnen!" % b10_m3h})
        if not bool(manual.get("ve_resin_ok", True)) or int(manual.get("ve_conductivity_us", 40)) > 100:
            alerts.append({"level": "warn", "code": "VE-VDI2035", "message": "BESTE easyfil VE prüfen: Leitwert %s µS/cm (VDI 2035 Grenzwert < 100 µS/cm)." % manual.get("ve_conductivity_us")})
        if float(manual.get("system_pressure_bar", 1.6)) < 1.0:
            alerts.append({"level": "warn", "code": "PRESS-LOW", "message": "Anlagendruck niedrig (%.2f bar) – über easyfil VE nachfüllen." % float(manual.get("system_pressure_bar", 0.0))})
        if is_dhw:
            alerts.append({"level": "info", "code": "WW-AKTIV", "message": "3-Wege-Umschaltventil auf Speicherladung (WAS 200 LE) gestellt."})
        if int(controls.get("sg_ready", 2)) >= 3:
            alerts.append({"level": "info", "code": "SG-READY", "message": "PV-Überschuss aktiv (SG Ready Stufe %d): Sollwerte angehoben." % int(controls.get("sg_ready", 2))})
        return alerts
