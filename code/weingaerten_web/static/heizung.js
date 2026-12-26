"use strict";
/* Main controller for /heizung: live monitoring, simulation scenarios, inspector & manual log. */
(function () {
  var rawEl = document.getElementById("hzdata");
  if (!rawEl) return;
  var initial = JSON.parse(rawEl.textContent || "{}");
  var svg = document.getElementById("hz-svg");
  var stage = document.getElementById("hz-svg-stage");
  var pane = document.getElementById("hz-canvas-pane");
  var fmt = window.HzSvg.fmt;

  var app = {
    state: initial.state || { mode: "simulation", controls: {}, manual_readings: {}, providers: {}, log: [] },
    live: initial.live || { sensors: [], room_readings: {}, providers: [], errors: [] },
    telemetry: initial.telemetry || {},
    presets: initial.presets || [],
    selectedNode: "wp-innengeraet",
    activeTab: "inspector",
    zoom: 1,
    simTimer: null,
  };

  function esc(val) {
    return String(val === null || val === undefined ? "" : val)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function setStatus(msg, cls) {
    var el = document.getElementById("hz-status");
    if (!el) return;
    el.textContent = msg || "";
    el.className = "hz-status" + (cls ? " " + cls : "");
  }

  function apiPost(url, body) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    }).then(function (resp) {
      return resp.json().then(function (data) {
        if (!resp.ok) throw new Error(data.error || ("HTTP " + resp.status));
        return data;
      });
    });
  }

  function scheduleSimulate() {
    clearTimeout(app.simTimer);
    app.simTimer = setTimeout(function () {
      apiPost("/api/heating/simulate", {
        controls: app.state.controls,
        manual_readings: app.state.manual_readings,
      }).then(function (res) {
        app.telemetry = res.telemetry;
        renderAll(false);
      }).catch(function (err) {
        setStatus("Simulationsfehler: " + err.message, "err");
      });
    }, 60);
  }

  function applyPreset(presetId) {
    app.state.mode = "simulation";
    app.state.active_preset = presetId;
    apiPost("/api/heating/simulate", {
      preset_id: presetId,
      controls: { electricity_price_eur_kwh: currentElectricityPrice() },
    }).then(function (res) {
      app.state.controls = res.controls;
      app.telemetry = res.telemetry;
      renderAll(true);
      setStatus("Szenario geladen – Änderungen können oben dauerhaft gespeichert werden.", "ok");
    }).catch(function (err) {
      setStatus("Fehler: " + err.message, "err");
    });
  }

  function saveState(appendLog) {
    setStatus("Speichere Zustand…", "");
    apiPost("/api/heating/save", {
      mode: app.state.mode,
      active_preset: app.state.active_preset || "",
      controls: app.state.controls,
      manual_readings: app.state.manual_readings,
      providers: app.state.providers,
      append_log: Boolean(appendLog),
    }).then(function (res) {
      app.state = res.state;
      app.telemetry = res.telemetry;
      app.live = res.live || app.live;
      renderAll(true);
      setStatus(appendLog ? "Betriebstagebuch-Eintrag gespeichert (heating_state.json)." : "Heizungszustand gespeichert.", "ok");
    }).catch(function (err) {
      setStatus("Speichern fehlgeschlagen: " + err.message, "err");
    });
  }

  function refreshLive() {
    setStatus("Frage Smart-Home-Sensoren (Tuya) live ab…", "");
    apiPost("/api/heating/live", {}).then(function (res) {
      app.live = res.live || app.live;
      app.telemetry = res.telemetry || app.telemetry;
      renderAll(true);
      var cnt = (app.live.sensors || []).length;
      if (app.live.errors && app.live.errors.length) {
        setStatus("Live-Abruf mit Hinweis: " + app.live.errors.join(" | "), "err");
      } else {
        setStatus("Live-Daten aktualisiert (" + cnt + " Klimasensor(en) gelesen).", "ok");
      }
    }).catch(function (err) {
      setStatus("Live-Abruf fehlgeschlagen: " + err.message, "err");
    });
  }

  function formatPowerPct(pe) {
    if (!pe) return "±15 %";
    if (pe.is_symmetric) return "±" + pe.symmetric_pct + " %";
    return "−" + pe.minus_pct + "/+" + pe.plus_pct + " %";
  }

  function currentElectricityPrice() {
    var ctrl = app.state.controls || {};
    var raw = ctrl.electricity_price_eur_kwh;
    if (raw === undefined || raw === null || Number.isNaN(Number(raw))) {
      var pe = (app.telemetry && app.telemetry.wp && app.telemetry.wp.power_estimate) || {};
      return pe.price_eur_kwh !== undefined ? Number(pe.price_eur_kwh) : 0.35;
    }
    return Number(raw);
  }

  function bindKpiPriceInput() {
    var inp = document.getElementById("hz-el-price");
    if (!inp) return;
    inp.addEventListener("input", function () {
      var parsed = Number(String(inp.value || "").replace(",", "."));
      if (Number.isNaN(parsed) || parsed < 0) return;
      var clamped = Math.min(5, parsed);
      app.state.controls.electricity_price_eur_kwh = clamped;
      scheduleSimulate();
    });
  }

  function renderKpis() {
    var t = app.telemetry || {};
    var hk1 = t.hk1_dg || {};
    var hk2 = t.hk2_eg || {};
    var wp = t.wp || {};
    var pe = wp.power_estimate || {};
    var brk = pe.breakdown || {};
    var pctTxt = formatPowerPct(pe);
    var elVal = "~" + fmt(pe.nominal_kw !== undefined ? pe.nominal_kw : wp.electric_kw, 2) + " kW";
    var elSub = (pe.min_kw !== undefined && pe.max_kw !== undefined)
      ? (fmt(pe.min_kw, 2) + "–" + fmt(pe.max_kw, 2) + " kW (" + pctTxt + ") · ~" + fmt(pe.kwh_24h, 1) + " kWh/24h")
      : (fmt(wp.electric_kw, 2) + " kW el");
    var elTitle = pe.basis_label
      ? (pe.basis_label + " · WP ~" + fmt(brk.hp_kw, 2) + " kW, Pumpen/Steuerung ~" + (brk.aux_w || 0) +
        " W, E-Heizstab/E9 " + fmt(brk.direct_el_kw, 2) + " kW" +
        ((pe.factors && pe.factors.length) ? (" | " + pe.factors.join(", ")) : ""))
      : "";
    var priceVal = currentElectricityPrice();
    var costVal = "~" + fmt(pe.eur_24h !== undefined ? pe.eur_24h : 0, 2) + " €/24h";
    var costSub = (pe.eur_24h_min !== undefined && pe.eur_24h_max !== undefined)
      ? (fmt(pe.eur_24h_min, 2) + "–" + fmt(pe.eur_24h_max, 2) + " € (" + pctTxt + ") · ~" + fmt(pe.eur_h, 2) + " €/h")
      : ("~" + fmt(pe.eur_h, 2) + " €/h");
    var costTitle = "Geschätzte Stromkosten bei konstanter aktueller Last und " + fmt(priceVal, 3) + " €/kWh";
    var b10Warn = wp.b10_low_warning ? " hz-kpi-alarm" : "";
    var f51Warn = hk1.f51_alarm ? " hz-kpi-alarm" : "";
    var cards = [
      { id: "b1", lbl: "Außen B1", val: fmt(t.outside_b1_c, 1) + " °C", sub: "SG Ready: Stufe " + (wp.sg_ready || 2) },
      { id: "b2", lbl: "Weiche B2", val: fmt(t.weiche_b2_c, 1) + " °C", sub: "Primär " + fmt(t.primary_vl_c, 1) + " / " + fmt(t.primary_rl_c, 1) + " °C" },
      { id: "hk1", lbl: "HK 1 DG (Naturbo)", val: fmt(hk1.vl_c, 1) + " °C", sub: fmt(hk1.flow_lpm, 1) + " l/min · " + (hk1.power_w || 0) + " W", cls: f51Warn },
      { id: "hk2", lbl: "HK 2 EG (FBH)", val: fmt(hk2.vl_c, 1) + " °C", sub: "MM2 " + (hk2.mm2_pct || 0) + "% · " + fmt(hk2.flow_lpm, 1) + " l/min · " + (hk2.power_w || 0) + " W" },
      { id: "b3", lbl: "Speicher B3", val: fmt(t.dhw_b3_c, 1) + " °C", sub: "Soll " + fmt(t.dhw_target_c, 0) + " °C · E9 " + fmt(wp.e9_kw, 1) + " kW" },
      { id: "b10", lbl: "Durchfluss B10", val: fmt(wp.b10_m3h, 2) + " m³/h", sub: wp.b10_low_warning ? "UNTER 0,50 m³/h!" : "Min. 0,50 m³/h OK", cls: b10Warn },
      { id: "cop", lbl: "Effizienz / Leistung", val: "COP " + fmt(wp.cop, 2), sub: fmt(wp.thermal_kw, 2) + " kW th / " + fmt(wp.electric_kw, 2) + " kW el" },
      { id: "power", lbl: "Stromverbrauch (Schätzung)", val: elVal, sub: elSub, title: elTitle },
      {
        id: "cost",
        lbl: "Stromkosten (Schätzung)",
        val: costVal,
        sub: costSub,
        title: costTitle,
        extra: '<label class="hz-kpi-inp">Tarif <input type="number" id="hz-el-price" step="0.01" min="0" max="5" value="' +
          esc(priceVal) + '" aria-label="Strompreis in EUR pro kWh"> €/kWh</label>',
      },
    ];
    var wrap = document.getElementById("hz-kpis");
    var priceInputActive = document.activeElement && document.activeElement.id === "hz-el-price";
    if (priceInputActive && wrap.querySelector('[data-kpi="cost"]')) {
      cards.forEach(function (c) {
        var el = wrap.querySelector('[data-kpi="' + c.id + '"]');
        if (!el) return;
        var vEl = el.querySelector(".hz-kpi-val");
        var sEl = el.querySelector(".hz-kpi-sub");
        if (vEl) vEl.textContent = c.val;
        if (sEl) sEl.textContent = c.sub;
        if (c.title) el.setAttribute("title", c.title);
      });
    } else {
      wrap.innerHTML = cards.map(function (c) {
        var ttl = c.title ? (' title="' + esc(c.title) + '"') : "";
        return '<div class="hz-kpi' + (c.cls || "") + '" data-kpi="' + esc(c.id) + '"' + ttl + '><span class="hz-kpi-lbl">' + esc(c.lbl) +
          '</span><strong class="hz-kpi-val">' + esc(c.val) + '</strong><span class="hz-kpi-sub">' + esc(c.sub) + '</span>' +
          (c.extra || "") + '</div>';
      }).join("");
      bindKpiPriceInput();
    }
    var inspCost = document.querySelector("[data-pe-cost]");
    if (inspCost && pe.eur_24h !== undefined) {
      inspCost.innerHTML = '<b>~' + fmt(pe.eur_24h, 2) + ' €</b> (' + fmt(pe.eur_24h_min, 2) + '–' +
        fmt(pe.eur_24h_max, 2) + ' € · ~' + fmt(pe.eur_h, 2) + ' €/h bei ' + fmt(pe.price_eur_kwh, 3) + ' €/kWh)';
    }
    var mini = document.getElementById("hz-kpi-mini");
    if (mini) {
      var alerts = t.alerts || [];
      var alarmCnt = alerts.filter(function (a) { return a.level === "alarm"; }).length;
      mini.textContent = "AT " + fmt(t.outside_b1_c, 1) + " °C · B2 " + fmt(t.weiche_b2_c, 1) +
        " °C · DG " + fmt(hk1.vl_c, 1) + " °C · EG " + fmt(hk2.vl_c, 1) + " °C · COP " + fmt(wp.cop, 2) +
        " · " + elVal + " (" + pctTxt + ") · " + costVal +
        (alarmCnt ? (" · ⚠ " + alarmCnt + " ALARM") : (" · " + alerts.length + " Hinweis(e)"));
    }
  }

  function renderAlerts() {
    var alerts = (app.telemetry && app.telemetry.alerts) || [];
    document.getElementById("hz-alerts").innerHTML = alerts.map(function (a) {
      return '<div class="hz-alert hz-alert-' + esc(a.level) + '"><b>' + esc(a.code) + ':</b> ' + esc(a.message) + '</div>';
    }).join("");
  }

  function renderPresetsAndModes() {
    document.querySelectorAll(".hz-mode-btn").forEach(function (btn) {
      btn.classList.toggle("on", btn.getAttribute("data-mode") === app.state.mode);
    });
    var wrap = document.getElementById("hz-preset-btns");
    if (!wrap) return;
    wrap.innerHTML = app.presets.map(function (p) {
      var on = app.state.active_preset === p.id ? " on" : "";
      var danger = p.id === "fault_f51" ? " hz-btn-warn" : "";
      return '<button type="button" class="btn2 btn-sm' + on + danger + '" data-preset="' + esc(p.id) + '" title="' + esc(p.description) + '">' + esc(p.label) + '</button>';
    }).join("");
    wrap.querySelectorAll("[data-preset]").forEach(function (btn) {
      btn.addEventListener("click", function () { applyPreset(btn.getAttribute("data-preset")); });
    });
  }

  function sliderRow(key, label, min, max, step, unit, val) {
    return '<label class="hz-field"><span>' + esc(label) + ' <b class="hz-fval" data-fval="' + esc(key) + '">' +
      esc(fmt(val, step < 1 ? 1 : 0)) + ' ' + esc(unit) + '</b></span>' +
      '<input type="range" class="sh-range" data-ctrl="' + esc(key) + '" min="' + min + '" max="' + max +
      '" step="' + step + '" value="' + esc(val) + '"></label>';
  }

  function toggleRow(key, label, checked, help) {
    return '<label class="hz-chk"><input type="checkbox" data-ctrl-bool="' + esc(key) + '"' + (checked ? " checked" : "") +
      '> <span><b>' + esc(label) + '</b>' + (help ? ' <small class="sh-muted">(' + esc(help) + ')</small>' : '') + '</span></label>';
  }

  function selectRow(key, label, options, current) {
    var opts = options.map(function (o) {
      return '<option value="' + esc(o[0]) + '"' + (String(current) === String(o[0]) ? " selected" : "") + '>' + esc(o[1]) + '</option>';
    }).join("");
    return '<label class="hz-field"><span>' + esc(label) + '</span><select data-ctrl-sel="' + esc(key) + '">' + opts + '</select></label>';
  }

  function findCircuit(nodeId) {
    var all = (app.telemetry.dg_circuits || []).concat(app.telemetry.eg_circuits || []);
    return all.find(function (c) { return c.id === nodeId; }) || null;
  }

  function renderInspector() {
    var id = app.selectedNode || "wp-innengeraet";
    var c = app.state.controls;
    var t = app.telemetry;
    var hk1 = t.hk1_dg || {};
    var hk2 = t.hk2_eg || {};
    var html = [];

    var circuit = findCircuit(id);
    if (circuit) {
      var isDg = id.indexOf("dg-") === 0;
      html.push('<div class="hz-card"><h3>' + esc(circuit.label) + '</h3>');
      html.push('<p class="sh-muted">' + (isDg ? "DG Naturbo Lehm-Wandheizung (HK 1)" : "EG Schlüter Bekotec FBH (HK 2)") + ' · Raum: ' + esc(circuit.room) + '</p>');
      html.push('<dl class="sh-kv"><dt>Vorlauf / Rücklauf</dt><dd>' + fmt(circuit.vl_c, 1) + ' °C / ' + fmt(circuit.rl_c, 1) + ' °C</dd>');
      html.push('<dt>Durchfluss</dt><dd><b>' + fmt(circuit.flow_lpm, 2) + ' l/min</b></dd>');
      html.push('<dt>Wärmeabgabe</dt><dd><b>' + circuit.power_w + ' W</b></dd>');
      html.push('<dt>Raumtemperatur</dt><dd>' + fmt(circuit.room_c, 1) + ' °C ' + (circuit.live_temp ? '<span class="sh-badge sh-badge-ok">Tuya LIVE</span>' : '<span class="sh-badge">Annahme</span>') + '</dd></dl>');
      html.push(sliderRow(circuit.valve, "Stellventil-Öffnung (" + circuit.valve.toUpperCase() + ")", 0, 100, 5, "%", c[circuit.valve]));
      html.push('</div>');
    } else if (id === "wp-waechter-f51") {
      html.push('<div class="hz-card hz-card-danger"><h3>NACHRÜSTEN: Temperaturwächter F51 (Δ3)</h3>');
      html.push('<p>Schützt die Naturbo-Lehmwände im DG (HK 1) vor Übertemperatur (&gt; 45 °C) durch sofortige Abschaltung der Pumpe M1. Im TGA-Modell ROT angelegt &amp; an <code>(2).f51</code> verdrahtet – physisch bei Fa. Böhringer nachbestellen!</p>');
      html.push(sliderRow("f51_limit_c", "Schaltschwelle F51", 35, 55, 1, "°C", c.f51_limit_c));
      html.push(toggleRow("f51_force_trip", "Test-Auslösung F51 erzwingen (Not-Aus M1)", c.f51_force_trip, "simuliert Störung"));
      html.push('</div>');
    } else if (id === "wp-waechter-f52") {
      html.push('<div class="hz-card"><h3>Temperaturwächter F52 (HK 2 EG)</h3>');
      html.push('<p class="sh-muted">Begrenzt Vorlauf der Fußbodenheizung (Bekotec) und schaltet bei Überschreitung Pumpe M2.2 über WP-EM HK ab.</p>');
      html.push(sliderRow("f52_limit_c", "Schaltschwelle F52", 38, 55, 1, "°C", c.f52_limit_c));
      html.push(toggleRow("f52_force_trip", "Test-Auslösung F52 erzwingen (Not-Aus M2.2)", c.f52_force_trip, "simuliert Störung"));
      html.push('</div>');
    } else if (id === "wp-mischergruppe" || id === "wp-em-hk" || id === "wp-fuehler-b6-2") {
      html.push('<div class="hz-card"><h3>Mischergruppe (5) WHI mix &amp; HK 2 EG</h3>');
      html.push('<p class="sh-muted">Pumpe M2.2 (Alpha2.2 25-60) + 3-Wege-Mischer MM2 (Kvs 2,5) · Vorlauf B6.2 = <b>' + fmt(hk2.b62_c, 1) + ' °C</b></p>');
      html.push(toggleRow("m22_enabled", "Pumpe M2.2 (EG) aktiviert", c.m22_enabled, hk2.pump_running ? "läuft" : "gestoppt"));
      html.push(toggleRow("hk2_ball_valve", "Kugelhähne HK 2 (VL/RL) offen", c.hk2_ball_valve, "manuell"));
      html.push(toggleRow("mm2_auto", "Mischer MM2 Automatik (Heizkurve)", c.mm2_auto, "sonst manueller %"));
      if (!c.mm2_auto) html.push(sliderRow("mm2_pct", "3-Wege-Mischer MM2 Öffnung", 0, 100, 5, "%", c.mm2_pct));
      html.push(sliderRow("hk2_curve_slope", "Heizkurve HK 2 Steilheit", 0.2, 0.8, 0.05, "", c.hk2_curve_slope));
      html.push(sliderRow("hk2_offset_k", "Heizkurve HK 2 Parallelverschiebung", -5, 8, 0.5, "K", c.hk2_offset_k));
      html.push('</div>');
    } else if (id === "wp-pumpengruppe") {
      html.push('<div class="hz-card"><h3>Pumpengruppe (6) WHI pump &amp; HK 1 DG</h3>');
      html.push('<p class="sh-muted">Pumpe M1 (Alpha2.2 25-60, ungemischt) · VL DG = <b>' + fmt(hk1.vl_c, 1) + ' °C</b> · Fluss = <b>' + fmt(hk1.flow_lpm, 2) + ' l/min</b></p>');
      html.push(toggleRow("m1_enabled", "Pumpe M1 (DG) aktiviert", c.m1_enabled, hk1.pump_running ? "läuft" : "gestoppt"));
      html.push(toggleRow("hk1_ball_valve", "Kugelhähne HK 1 (VL/RL) offen", c.hk1_ball_valve, "manuell"));
      html.push(sliderRow("hk1_curve_slope", "Heizkurve HK 1 Steilheit", 0.3, 1.0, 0.05, "", c.hk1_curve_slope));
      html.push(sliderRow("hk1_offset_k", "Heizkurve HK 1 Parallelverschiebung", -5, 8, 0.5, "K", c.hk1_offset_k));
      html.push('</div>');
    } else if (id === "wp-speicher-was200") {
      html.push('<div class="hz-card"><h3>Speicher (3) WAS 200 LE &amp; E9</h3>');
      html.push('<p class="sh-muted">202 l (190 l TW) · Fühler B3 = <b>' + fmt(t.dhw_b3_c, 1) + ' °C</b> (Oben ' + fmt(t.dhw_top_c, 1) + ' °C / Unten ' + fmt(t.dhw_bot_c, 1) + ' °C)</p>');
      html.push(sliderRow("dhw_target_c", "Warmwasser-Solltemperatur", 40, 60, 1, "°C", c.dhw_target_c));
      html.push(sliderRow("dhw_current_c", "Speicher-Basis B3 (Simulation)", 30, 60, 0.5, "°C", c.dhw_current_c));
      html.push(selectRow("e9_kw", "Flanschheizung E9 (WEH F180)", [["0", "AUS (0,0 kW)"], ["0.5", "0,5 kW"], ["1", "1,0 kW"], ["2", "2,0 kW"], ["3.5", "3,5 kW (Max)"]], c.e9_kw));
      html.push(selectRow("three_way", "3-Wege-Umschaltventil", [["heating", "Heizbetrieb (Balken 4)"], ["dhw", "Speicherladung (WAS 200)"]], c.three_way));
      html.push('</div>');
    } else if (id === "wp-easyfil-ve" || id === "wp-aqua-gruppe") {
      html.push('<div class="hz-card"><h3>Wasseraufbereitung &amp; Trinkwasser-Zulauf</h3>');
      html.push('<p class="sh-muted">Analoge Ablesewerte können direkt im Tab <b>Tagebuch</b> erfasst und gespeichert werden.</p>');
      html.push(toggleRow("ve_ball_valve", "VE-Nachfüll-Kugelhahn geöffnet", c.ve_ball_valve, "animiert Nachfüllleitung"));
      html.push('<button type="button" class="btn2 btn-sm" id="hz-goto-log">Zum Betriebstagebuch wechseln</button>');
      html.push('</div>');
    } else if (id === "wh-dg-hkv" || id === "hk-eg-hkv") {
      html.push('<div class="hz-card"><h3>' + (id === "wh-dg-hkv" ? "HKV DG (4× Stellventile V1–V4)" : "HKV EG (7× Stellventile V1–V7)") + '</h3>');
      html.push('<p class="sh-muted">Klicke im Plan auf ein einzelnes Ventil (V1–V7) oder wechsle in die Ventil-Matrix für alle 11 Kreise gleichzeitig.</p>');
      html.push('<button type="button" class="btn btn-sm" id="hz-goto-valves">Alle 11 Ventile steuern</button>');
      html.push('</div>');
    } else {
      var wp = t.wp || {};
      var cyc = wp.cycle || {};
      html.push('<div class="hz-card"><h3>Wärmepumpe WSB 8-A-RME-AI (1 &amp; 2)</h3>');
      html.push('<p class="sh-muted">Zentrale Steuerung: Außentemperatur B1, 3-Wege-Umschaltventil, SG Ready &amp; E-Heizstab.</p>');
      html.push(sliderRow("b1_outside_c", "Außentemperatur B1", -15, 22, 0.5, "°C", c.b1_outside_c));
      html.push(selectRow("three_way", "3-Wege-Umschaltventil", [["heating", "Heizbetrieb → Balken (4)"], ["dhw", "Warmwasser → Speicher (3)"]], c.three_way));
      html.push(selectRow("sg_ready", "SG Ready Betriebsmodus (PV)", [["1", "Stufe 1 – Sperrbetrieb (-3 K)"], ["2", "Stufe 2 – Normalbetrieb"], ["3", "Stufe 3 – PV-Überschuss (+4 K)"], ["4", "Stufe 4 – Zwangsabnahme (+4 K)"]], c.sg_ready));
      html.push(selectRow("e_heater_kw", "Integrierter E-Heizstab (2×3,5 kW)", [["0", "AUS (0,0 kW)"], ["3.5", "Stufe 1 (3,5 kW)"], ["7", "Stufe 2 (7,0 kW)"]], c.e_heater_kw));
      html.push('</div>');
      html.push('<div class="hz-card"><h4>Kältekreis R32 (HD / ND / Kompressor / EEV)</h4>');
      html.push('<dl class="sh-kv">' +
        '<dt>Niederdruck (ND)</dt><dd><b>' + fmt(cyc.p_nd_bar, 1) + ' bar</b> · Verdampfung ' + fmt(cyc.t_evap_c, 1) + ' °C (Sauggas ' + fmt(cyc.t_suction_c, 1) + ' °C)</dd>' +
        '<dt>Hochdruck (HD)</dt><dd><b>' + fmt(cyc.p_hd_bar, 1) + ' bar</b> · Kondensation ' + fmt(cyc.t_cond_c, 1) + ' °C (Heißgas ' + fmt(cyc.t_hotgas_c, 1) + ' °C)</dd>' +
        '<dt>Kompressor (Inverter)</dt><dd>' + (cyc.running ? (wp.modulation_pct + '% · ' + cyc.comp_hz + ' Hz · π = ' + fmt(cyc.pressure_ratio, 2)) : 'Standby (0 Hz)') + '</dd>' +
        '<dt>Expander (EEV)</dt><dd>' + (cyc.running ? (cyc.eev_pct + '% offen · Flüssig ' + fmt(cyc.t_liquid_c, 1) + ' °C') : 'Geschlossen (0%)') + '</dd>' +
        '<dt>4-Wege-Ventil</dt><dd>' + esc(cyc.four_way_mode || "Heizen") + (cyc.defrost_risk ? ' · <span class="sh-badge">Vereisungsbereich</span>' : '') + '</dd>' +
        '</dl></div>');
      var pe = wp.power_estimate || {};
      var brk = pe.breakdown || {};
      if (pe.nominal_kw !== undefined) {
        html.push('<div class="hz-card"><h4>Stromverbrauch &amp; Kosten (Intervall)</h4>');
        html.push('<dl class="sh-kv">' +
          '<dt>Aktuelle Leistung</dt><dd><b>~' + fmt(pe.nominal_kw, 2) + ' kW</b> (' + fmt(pe.min_kw, 2) + '–' + fmt(pe.max_kw, 2) + ' kW · ' + esc(formatPowerPct(pe)) + ')</dd>' +
          '<dt>Aufschlüsselung</dt><dd>WP ~' + fmt(brk.hp_kw, 2) + ' kW · Pumpen/Steuerung ~' + (brk.aux_w || 0) + ' W (M1 ' + (brk.m1_w || 0) + ' W, M2.2 ' + (brk.m22_w || 0) + ' W) · Heizstab/E9 ' + fmt(brk.direct_el_kw, 2) + ' kW</dd>' +
          '<dt>Hochrechnung (24 h)</dt><dd>~' + fmt(pe.kwh_24h, 1) + ' kWh (' + fmt(pe.kwh_24h_min, 1) + '–' + fmt(pe.kwh_24h_max, 1) + ' kWh bei konstanter Last)</dd>' +
          '<dt>Stromkosten (24 h)</dt><dd data-pe-cost="1"><b>~' + fmt(pe.eur_24h, 2) + ' €</b> (' + fmt(pe.eur_24h_min, 2) + '–' + fmt(pe.eur_24h_max, 2) + ' € · ~' + fmt(pe.eur_h, 2) + ' €/h bei ' + fmt(pe.price_eur_kwh, 3) + ' €/kWh)</dd>' +
          '<dt>Basis &amp; Faktoren</dt><dd>' + esc(pe.basis_label || "Simulation") + ((pe.factors && pe.factors.length) ? (' · ' + esc(pe.factors.join(", "))) : '') + '</dd>' +
          '</dl></div>');
      }
    }
    html.push('<div class="hz-card hz-card-links"><a href="/katalog/tga">TGA-Katalog öffnen</a> · <a href="/smarthome/geraete">Smart Home Geräte</a> · <a href="/haus3d">Haus 3D</a></div>');
    return html.join("");
  }

  function renderValvesTab() {
    var c = app.state.controls;
    function groupHtml(title, rows) {
      return '<div class="hz-card"><h4>' + esc(title) + '</h4>' + rows.map(function (r) {
        return '<div class="hz-vrow"><div class="hz-vhead"><b>' + esc(r.label) + '</b><span data-valve-info="' + esc(r.valve) + '">' +
          r.valve_pct + '% · ' + fmt(r.flow_lpm, 2) + ' l/min · ' + r.power_w + ' W</span></div>' +
          '<input type="range" class="sh-range" data-ctrl="' + esc(r.valve) + '" min="0" max="100" step="5" value="' + c[r.valve] + '"></div>';
      }).join("") + '</div>';
    }
    return '<div class="hz-bulk-bar">' +
      '<button type="button" class="btn2 btn-sm" data-bulk-valves="100">Alle 100 % Auf</button>' +
      '<button type="button" class="btn2 btn-sm" data-bulk-valves="80">Standard (80 %)</button>' +
      '<button type="button" class="btn2 btn-sm" data-bulk-valves="0">Alle Zu (0 %)</button>' +
      '</div>' +
      groupHtml("DG – Naturbo Wandheizung (HK 1 · V1–V4)", app.telemetry.dg_circuits || []) +
      groupHtml("EG – Schlüter Bekotec FBH (HK 2 · V1–V7)", app.telemetry.eg_circuits || []);
  }

  function renderLogTab() {
    var m = app.state.manual_readings || {};
    var logs = app.state.log || [];
    var rows = logs.length ? logs.map(function (e) {
      return '<tr><td>' + esc((e.timestamp || "").replace("T", " ")) + '</td><td class="n">' +
        fmt(e.system_pressure_bar, 1) + '</td><td class="n">' + esc(e.ve_conductivity_us) +
        '</td><td class="n">' + fmt(e.water_meter_m3, 1) + '</td><td>' + esc(e.notes) + '</td></tr>';
    }).join("") : '<tr><td colspan="5" class="sh-muted">Noch keine gespeicherten Ablesungen.</td></tr>';
    return '<div class="hz-card"><h3>Manuelle Ablesungen (Analoge Messwerte)</h3>' +
      '<p class="sh-muted">Letzte Speicherung: ' + esc(m.updated_at ? m.updated_at.replace("T", " ") : "noch nicht gespeichert") + '</p>' +
      '<div class="hz-form-grid">' +
      '<label>Anlagendruck (bar)<input type="number" step="0.1" data-man="system_pressure_bar" value="' + esc(m.system_pressure_bar) + '"></label>' +
      '<label>Kaltwasser-Druck (bar)<input type="number" step="0.1" data-man="kw_pressure_bar" value="' + esc(m.kw_pressure_bar) + '"></label>' +
      '<label>VE-Leitwert (µS/cm)<input type="number" step="1" data-man="ve_conductivity_us" value="' + esc(m.ve_conductivity_us) + '"></label>' +
      '<label>Wasserzähler (m³)<input type="number" step="0.1" data-man="water_meter_m3" value="' + esc(m.water_meter_m3) + '"></label>' +
      '</div>' +
      '<label class="hz-chk"><input type="checkbox" data-man-bool="ve_resin_ok"' + (m.ve_resin_ok ? " checked" : "") + '> <span>BESTE easyfil VE Harz-Indikator OK (&lt; 100 µS/cm)</span></label>' +
      '<label class="hz-field"><span>Notiz / Wartungsvermerk</span><textarea rows="2" data-man="notes">' + esc(m.notes || "") + '</textarea></label>' +
      '<button type="button" class="btn" id="hz-save-log-btn">Ablesung ins Tagebuch speichern</button>' +
      '</div>' +
      '<div class="hz-card"><h4>Verlauf (letzte Ablesungen)</h4><table class="sh-tbl"><thead><tr><th>Zeit</th><th class="n">bar</th><th class="n">µS</th><th class="n">m³</th><th>Notiz</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
  }

  function renderSourcesTab() {
    var provs = (app.live && app.live.providers) || [];
    var sensors = (app.live && app.live.sensors) || [];
    var provHtml = provs.map(function (p) {
      var badge = p.state === "active" ? '<span class="sh-badge sh-badge-ok">Aktiv</span>'
        : p.state === "planned" ? '<span class="sh-badge">Vorbereitet</span>'
        : '<span class="sh-badge sh-badge-miss">Nicht konfiguriert</span>';
      var regTable = "";
      if (p.registers && p.registers.length) {
        regTable = '<details class="hz-regs"><summary>Modbus-Register-Mapping (' + p.registers.length + ')</summary><table class="sh-tbl"><tbody>' +
          p.registers.map(function (r) {
            return '<tr><td><code>' + esc(r.register) + '</code></td><td><b>' + esc(r.code) + '</b></td><td>' + esc(r.name) + ' (' + esc(r.unit) + ')</td></tr>';
          }).join("") + '</tbody></table></details>';
      }
      return '<div class="hz-card"><div class="hz-vhead"><b>' + esc(p.name) + '</b>' + badge + '</div>' +
        '<p class="sh-muted">' + esc(p.detail) + '</p>' + regTable + '</div>';
    }).join("");
    var sensHtml = sensors.length ? sensors.map(function (s) {
      return '<div class="hz-vhead"><span>' + esc(s.name) + ' (<code>' + esc(s.part_id || s.device_id) + '</code>)</span><b>' +
        fmt(s.temperature_c, 1) + ' °C · ' + fmt(s.humidity_pct, 0) + '% rF</b></div>';
    }).join("") : '<p class="sh-muted">Noch keine Live-Werte geladen – klicke oben auf „Live aktualisieren“.</p>';
    return '<div class="hz-card"><div class="hz-vhead"><h4>Erkannte Live-Sensoren</h4><button type="button" class="btn2 btn-sm" id="hz-poll-now">Jetzt abrufen</button></div>' + sensHtml + '</div>' + provHtml;
  }

  function renderDrawer() {
    document.querySelectorAll(".hz-tab").forEach(function (t) {
      t.classList.toggle("on", t.getAttribute("data-tab") === app.activeTab);
    });
    var body = document.getElementById("hz-drawer-body");
    if (app.activeTab === "inspector") body.innerHTML = renderInspector();
    else if (app.activeTab === "valves") body.innerHTML = renderValvesTab();
    else if (app.activeTab === "log") body.innerHTML = renderLogTab();
    else body.innerHTML = renderSourcesTab();
    bindDrawerEvents(body);
  }

  function bindDrawerEvents(body) {
    body.querySelectorAll("[data-ctrl]").forEach(function (inp) {
      inp.addEventListener("input", function () {
        var key = inp.getAttribute("data-ctrl");
        app.state.controls[key] = Number(inp.value);
        app.state.active_preset = "";
        var lbl = body.querySelector('[data-fval="' + key + '"]');
        if (lbl) lbl.textContent = fmt(inp.value, Number(inp.step) < 1 ? 1 : 0) + " " + (lbl.textContent.split(" ").slice(1).join(" "));
        scheduleSimulate();
      });
    });
    body.querySelectorAll("[data-ctrl-bool]").forEach(function (chk) {
      chk.addEventListener("change", function () {
        app.state.controls[chk.getAttribute("data-ctrl-bool")] = chk.checked;
        app.state.active_preset = "";
        scheduleSimulate();
        if (chk.getAttribute("data-ctrl-bool") === "mm2_auto") renderDrawer();
      });
    });
    body.querySelectorAll("[data-ctrl-sel]").forEach(function (sel) {
      sel.addEventListener("change", function () {
        var key = sel.getAttribute("data-ctrl-sel");
        var v = sel.value;
        app.state.controls[key] = (key === "three_way" || key === "wp_mode") ? v : Number(v);
        if (key === "three_way") app.state.controls.wp_mode = v;
        app.state.active_preset = "";
        scheduleSimulate();
      });
    });
    body.querySelectorAll("[data-bulk-valves]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = Number(btn.getAttribute("data-bulk-valves"));
        ["dg_v1", "dg_v2", "dg_v3", "dg_v4", "eg_v1", "eg_v2", "eg_v3", "eg_v4", "eg_v5", "eg_v6", "eg_v7"].forEach(function (k) {
          app.state.controls[k] = val;
        });
        app.state.active_preset = "";
        renderDrawer();
        scheduleSimulate();
      });
    });
    body.querySelectorAll("[data-man]").forEach(function (inp) {
      inp.addEventListener("input", function () {
        var key = inp.getAttribute("data-man");
        app.state.manual_readings[key] = inp.type === "number" ? Number(inp.value) : inp.value;
        scheduleSimulate();
      });
    });
    body.querySelectorAll("[data-man-bool]").forEach(function (chk) {
      chk.addEventListener("change", function () {
        app.state.manual_readings[chk.getAttribute("data-man-bool")] = chk.checked;
        scheduleSimulate();
      });
    });
    var saveLogBtn = body.querySelector("#hz-save-log-btn");
    if (saveLogBtn) saveLogBtn.addEventListener("click", function () { saveState(true); });
    var pollBtn = body.querySelector("#hz-poll-now");
    if (pollBtn) pollBtn.addEventListener("click", refreshLive);
    var gotoLog = body.querySelector("#hz-goto-log");
    if (gotoLog) gotoLog.addEventListener("click", function () { app.activeTab = "log"; renderDrawer(); });
    var gotoValves = body.querySelector("#hz-goto-valves");
    if (gotoValves) gotoValves.addEventListener("click", function () { app.activeTab = "valves"; renderDrawer(); });
  }

  function updateValvesTabValues() {
    var body = document.getElementById("hz-drawer-body");
    if (!body) return;
    var all = (app.telemetry.dg_circuits || []).concat(app.telemetry.eg_circuits || []);
    all.forEach(function (r) {
      var span = body.querySelector('[data-valve-info="' + r.valve + '"]');
      if (span) {
        span.textContent = r.valve_pct + '% · ' + fmt(r.flow_lpm, 2) + ' l/min · ' + r.power_w + ' W';
      }
    });
  }

  function renderAll(rebuildDrawer) {
    renderPresetsAndModes();
    renderKpis();
    renderAlerts();
    window.HzSvg.updateSvg(svg, app.state, app.telemetry, app.live);
    window.HzSvg.highlightNode(svg, app.selectedNode);
    if (rebuildDrawer) renderDrawer();
    else if (app.activeTab === "valves") updateValvesTabValues();
  }

  if (svg) {
    svg.addEventListener("click", function (ev) {
      if (ev.target.closest(".hz-exp-btn")) return;
      var node = ev.target.closest(".hz-node");
      if (!node) return;
      app.selectedNode = node.getAttribute("data-node");
      app.activeTab = "inspector";
      window.HzSvg.highlightNode(svg, app.selectedNode);
      renderDrawer();
    });
  }

  document.querySelectorAll(".hz-mode-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      app.state.mode = btn.getAttribute("data-mode");
      if (app.state.mode === "manual") app.activeTab = "log";
      else if (app.state.mode === "live") { app.activeTab = "sources"; refreshLive(); }
      renderAll(true);
    });
  });

  document.querySelectorAll(".hz-tab").forEach(function (tab) {
    tab.addEventListener("click", function () {
      app.activeTab = tab.getAttribute("data-tab");
      renderDrawer();
    });
  });

  document.getElementById("hz-save-btn").addEventListener("click", function () { saveState(false); });
  document.getElementById("hz-live-btn").addEventListener("click", refreshLive);

  renderAll(true);
  if (window.HzLayout) {
    window.HzLayout.init({ svg: svg, pane: pane });
  }
})();
