"use strict";
/* Interactive SVG updater & zoom controller for /heizung. */
(function (root) {
  function fmt(num, digits) {
    if (num === null || num === undefined || Number.isNaN(Number(num))) return "--";
    return Number(num).toFixed(digits === undefined ? 1 : digits).replace(".", ",");
  }

  function setText(svg, key, text) {
    svg.querySelectorAll('[data-val="' + key + '"]').forEach(function (el) {
      el.textContent = text;
    });
  }

  function setPipeFlow(svg, group, active, fast) {
    svg.querySelectorAll('[data-pipe="' + group + '"]').forEach(function (el) {
      el.classList.remove("hz-pipe-off", "hz-pipe-flow", "hz-pipe-flow-fast");
      if (!active) {
        el.classList.add("hz-pipe-off");
      } else {
        el.classList.add(fast ? "hz-pipe-flow-fast" : "hz-pipe-flow");
      }
    });
  }

  function setSpin(svg, id, active, fast) {
    var el = svg.getElementById(id);
    if (!el) return;
    el.classList.remove("hz-spin", "hz-spin-fast");
    if (active) el.classList.add(fast ? "hz-spin-fast" : "hz-spin");
  }

  function updateValveAndTopmeter(svg, row, manualVal, isManualMode) {
    var vkey = row.valve;
    var pct = row.valve_pct;
    var flow = isManualMode && manualVal !== undefined ? manualVal : row.flow_lpm;
    setText(svg, "pct_" + vkey, pct + "%");
    setText(svg, "flow_" + vkey, fmt(flow, 1));
    var vbox = svg.querySelector('[data-valve-box="' + vkey + '"]');
    if (vbox) {
      vbox.setAttribute("fill", pct === 0 ? "#E2E8F0" : pct >= 80 ? "#BBF7D0" : "#FEF3C7");
    }
    var tmBar = svg.querySelector('[data-tm-bar="' + vkey + '"]');
    if (tmBar) {
      var baseY = Number(tmBar.getAttribute("data-base-y") || tmBar.getAttribute("y1"));
      tmBar.setAttribute("data-base-y", String(baseY));
      var dy = Math.max(-7, Math.min(7, 7 - (flow / 2.2) * 14));
      tmBar.setAttribute("y1", (baseY + dy).toFixed(1));
      tmBar.setAttribute("y2", (baseY + dy).toFixed(1));
    }
  }

  function updateTankGradient(svg, topC, midC, botC) {
    var tStop = svg.getElementById("hz-tank-top");
    var mStop = svg.getElementById("hz-tank-mid");
    var bStop = svg.getElementById("hz-tank-bot");
    if (!tStop || !mStop || !bStop) return;
    tStop.setAttribute("stop-color", topC >= 52 ? "#DC2626" : "#EA580C");
    tStop.setAttribute("stop-opacity", topC >= 52 ? "0.45" : "0.30");
    mStop.setAttribute("stop-color", midC >= 48 ? "#F97316" : "#F59E0B");
    bStop.setAttribute("stop-color", botC >= 40 ? "#FBBF24" : "#38BDF8");
  }

  function updateSvg(svg, state, telemetry, live) {
    if (!svg || !telemetry) return;
    var ctrl = state.controls || {};
    var manual = state.manual_readings || {};
    var mode = state.mode || "simulation";
    var isManual = mode === "manual";
    var hk1 = telemetry.hk1_dg || {};
    var hk2 = telemetry.hk2_eg || {};
    var wp = telemetry.wp || {};
    var cyc = wp.cycle || {};
    var isDhw = wp.three_way === "dhw";

    setText(svg, "b1_temp", "AT: " + (telemetry.outside_b1_c >= 0 ? "+" : "") + fmt(telemetry.outside_b1_c, 1) + " °C");
    setText(svg, "b2_chip", "Weiche B2: " + fmt(telemetry.weiche_b2_c, 1) + " °C");
    setText(svg, "b62_chip", "VL EG: " + fmt(hk2.b62_c, 1) + " °C");
    setText(svg, "press_chip", "Anlagendruck: " + fmt(manual.system_pressure_bar, 1) + " bar");
    setText(svg, "ve_chip", String(manual.ve_conductivity_us || 0) + " µS/cm · " + (manual.ve_resin_ok ? "Harz OK" : "Harz TAUSCH"));
    setText(svg, "tw_chip", "KW: " + fmt(manual.kw_pressure_bar, 1) + " bar · " + fmt(manual.water_meter_m3, 1) + " m³");

    setText(svg, "wp_out_chip", "Mod: " + wp.modulation_pct + "% · COP " + fmt(wp.cop, 2) + " · " + fmt(wp.thermal_kw, 1) + " kW");
    setText(svg, "cyc_nd_chip", "ND " + fmt(cyc.p_nd_bar, 1) + " bar / " + fmt(cyc.t_evap_c, 0) + " °C");
    setText(svg, "cyc_hd_chip", "HD " + fmt(cyc.p_hd_bar, 1) + " bar / " + fmt(cyc.t_cond_c, 0) + " °C");
    setText(svg, "cyc_comp_chip", cyc.running ? ("Verdichter " + cyc.comp_hz + " Hz · EEV " + cyc.eev_pct + "%") : "Verdichter AUS · Druckausgleich");
    setText(svg, "cyc_extra_lbl", "Heißgas " + fmt(cyc.t_hotgas_c, 0) + " °C · Flüssig " + fmt(cyc.t_liquid_c, 0) + " °C · π=" + fmt(cyc.pressure_ratio, 1));
    setText(svg, "wp_mode_chip", "3-Wege: " + (isDhw ? "Warmwasser" : "Heizen") + " · SG " + wp.sg_ready);
    setText(svg, "wp_b10_chip", "B10: " + fmt(wp.b10_m3h, 2) + " m³/h · VL " + fmt(telemetry.primary_vl_c, 1) + " °C");
    setText(svg, "e_heater_lbl", "• E-Heizstab: " + fmt(wp.e_heater_kw, 1) + " kW (2×3,5 kW)");
    setText(svg, "keller_summary", "B10: " + fmt(wp.b10_m3h, 2) + " m³/h · " + fmt(manual.system_pressure_bar, 1) + " bar · " + wp.mode);

    setText(svg, "prim_vl_lbl", "Primär-VL " + fmt(telemetry.primary_vl_c, 1) + " °C · Cu 28");
    setText(svg, "prim_rl_lbl", "Primär-RL " + fmt(telemetry.primary_rl_c, 1) + " °C · Cu 28");

    setText(svg, "hk1_summary", "VL " + fmt(hk1.vl_c, 1) + " °C · RL " + fmt(hk1.rl_c, 1) + " °C · " + fmt(hk1.flow_lpm, 1) + " l/min · " + hk1.power_w + " W");
    setText(svg, "hk2_summary", "VL " + fmt(hk2.vl_c, 1) + " °C · RL " + fmt(hk2.rl_c, 1) + " °C · " + fmt(hk2.flow_lpm, 1) + " l/min · " + hk2.power_w + " W");
    setText(svg, "hkv_eg_chip", "Gesamt EG: " + fmt(hk2.flow_lpm, 1) + " l/min · " + hk2.power_w + " W");
    setText(svg, "hk2_pipe_lbl", "HK2 VL " + fmt(hk2.vl_c, 1) + " °C / RL " + fmt(hk2.rl_c, 1) + " °C → HKV EG");
    setText(svg, "hk1_pipe_vl", "HK1 (DG) VL " + fmt(hk1.vl_c, 1) + " °C (" + fmt(hk1.flow_lpm, 1) + " l/min) → HKV DG");
    setText(svg, "hk1_pipe_rl", "HK1 (DG) RL " + fmt(hk1.rl_c, 1) + " °C ← HKV DG");

    setText(svg, "mm2_chip", "MM2: " + hk2.mm2_pct + "% · M2.2 " + (hk2.pump_running ? "EIN" : "AUS"));
    setText(svg, "m1_chip", "M1: " + (hk1.pump_running ? "EIN" : "AUS") + " · " + fmt(hk1.flow_lpm, 1) + " l/min");
    setText(svg, "f51_chip", hk1.f51_alarm ? "ALARM! M1 GESTOPPT!" : "Limit " + fmt(ctrl.f51_limit_c, 0) + " °C · OK (Nachrüsten!)");
    setText(svg, "f52_chip", hk2.f52_alarm ? "ALARM! M2.2 AUS" : "OK (< " + fmt(ctrl.f52_limit_c, 0) + " °C)");

    setText(svg, "tank_top_chip", "Oben: " + fmt(telemetry.dhw_top_c, 1) + " °C · Soll: " + fmt(telemetry.dhw_target_c, 0) + " °C");
    setText(svg, "b3_chip", "B3: " + fmt(telemetry.dhw_b3_c, 1) + " °C · Unten " + fmt(telemetry.dhw_bot_c, 1) + " °C");
    setText(svg, "e9_chip", Number(ctrl.e9_kw || 0) > 0 ? ("E9: EIN (" + fmt(ctrl.e9_kw, 1) + " kW)") : "E9: AUS (0,0 kW)");

    var f51Node = svg.getElementById("hz-node-f51");
    if (f51Node) f51Node.classList.toggle("hz-alarm-pulse", Boolean(hk1.f51_alarm));
    var f52Node = svg.getElementById("hz-node-f52");
    if (f52Node) f52Node.classList.toggle("hz-alarm-pulse", Boolean(hk2.f52_alarm));

    var tuyaSensor = (live && live.room_readings) ? live.room_readings["dg-hk01"] : null;
    if (tuyaSensor && tuyaSensor.temperature_c !== null && tuyaSensor.temperature_c !== undefined) {
      var rh = tuyaSensor.humidity_pct !== null && tuyaSensor.humidity_pct !== undefined ? (" · " + fmt(tuyaSensor.humidity_pct, 0) + "% rF") : "";
      setText(svg, "tuya_dg_schlaf", "Tuya LIVE: " + fmt(tuyaSensor.temperature_c, 1) + " °C" + rh);
    } else {
      setText(svg, "tuya_dg_schlaf", "Tuya Raum: Klick 'Live aktualisieren'");
    }

    var dgManual = manual.dg_topmeters || {};
    (telemetry.dg_circuits || []).forEach(function (row) {
      updateValveAndTopmeter(svg, row, dgManual[row.valve], isManual);
      setText(svg, row.id.replace("-", "_") + "_chip", row.valve_pct + "% · " + fmt(row.flow_lpm, 1) + " l/min · " + row.power_w + " W");
      setPipeFlow(svg, row.id, hk1.pump_running && row.flow_lpm > 0.05, row.flow_lpm >= 1.3);
    });

    var egManual = manual.eg_topmeters || {};
    (telemetry.eg_circuits || []).forEach(function (row) {
      updateValveAndTopmeter(svg, row, egManual[row.valve], isManual);
      setText(svg, row.id.replace("-", "_") + "_chip", row.valve_pct + "% · " + fmt(row.flow_lpm, 1) + " l/m · " + row.power_w + " W");
      setPipeFlow(svg, row.id, hk2.pump_running && row.flow_lpm > 0.05, row.flow_lpm >= 1.0);
    });

    setPipeFlow(svg, "km", wp.modulation_pct > 0, wp.modulation_pct >= 70);
    setPipeFlow(svg, "wp-int", wp.b10_m3h > 0.15, wp.b10_m3h >= 0.8);
    setPipeFlow(svg, "primary", !isDhw && wp.b10_m3h > 0.15, wp.b10_m3h >= 0.8);
    setPipeFlow(svg, "dhw", isDhw, true);
    setPipeFlow(svg, "hk1", hk1.pump_running && hk1.flow_lpm > 0.05, hk1.flow_lpm >= 3.5);
    setPipeFlow(svg, "hk2", hk2.pump_running && hk2.flow_lpm > 0.05, hk2.flow_lpm >= 4.5);
    setPipeFlow(svg, "ve", Boolean(ctrl.ve_ball_valve), false);
    setPipeFlow(svg, "ww", true, isDhw);
    setPipeFlow(svg, "kw", true, false);

    var vHz = svg.getElementById("hz-3way-hz");
    var vWw = svg.getElementById("hz-3way-ww");
    if (vHz && vWw) {
      vHz.setAttribute("fill", isDhw ? "#F1F5F9" : "#DC2626");
      vHz.setAttribute("stroke", isDhw ? "#94A3B8" : "#991B1B");
      vWw.setAttribute("fill", isDhw ? "#EA580C" : "#F1F5F9");
      vWw.setAttribute("stroke", isDhw ? "#9A3412" : "#94A3B8");
    }
    var mm2Byp = svg.getElementById("hz-mm2-bypass");
    if (mm2Byp) {
      var mixing = Number(hk2.mm2_pct || 0) < 95;
      mm2Byp.setAttribute("fill", mixing ? "#2563EB" : "#F1F5F9");
      mm2Byp.setAttribute("stroke", mixing ? "#1D4ED8" : "#94A3B8");
    }

    setSpin(svg, "hz-fan-blades", wp.modulation_pct > 0, wp.modulation_pct >= 70);
    setSpin(svg, "hz-comp-rotor", Boolean(cyc.running), wp.modulation_pct >= 70);
    setSpin(svg, "hz-pump-wp", wp.b10_m3h > 0.15, wp.b10_m3h >= 0.8);
    var eCoil = svg.getElementById("hz-eheater-coil");
    if (eCoil) {
      eCoil.setAttribute("stroke", Number(wp.e_heater_kw || 0) > 0 ? "#DC2626" : "#94A3B8");
      eCoil.setAttribute("stroke-width", Number(wp.e_heater_kw || 0) > 0 ? "2.6" : "1.6");
    }
    setSpin(svg, "hz-pump-m1", hk1.pump_running && hk1.flow_lpm > 0.05, hk1.flow_lpm >= 3.5);
    setSpin(svg, "hz-pump-m22", hk2.pump_running && hk2.flow_lpm > 0.05, hk2.flow_lpm >= 4.5);
    updateTankGradient(svg, telemetry.dhw_top_c, telemetry.dhw_b3_c, telemetry.dhw_bot_c);
  }

  function highlightNode(svg, nodeId) {
    if (!svg) return;
    svg.querySelectorAll(".hz-node.hz-sel").forEach(function (el) { el.classList.remove("hz-sel"); });
    if (!nodeId) return;
    svg.querySelectorAll('.hz-node[data-node="' + nodeId + '"]').forEach(function (el) {
      el.classList.add("hz-sel");
    });
  }

  root.HzSvg = { fmt: fmt, updateSvg: updateSvg, highlightNode: highlightNode };
})(window);
