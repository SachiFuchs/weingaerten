// Unified Smart Home UI (/katalog/smarthome): connections, Windows Keystore credentials,
// live inventory, extended controls (on/off, dim, color temp, color, identify, rooms/zones, scenes), catalog sync.
(() => {
  const dataEl = document.getElementById("shdata");
  if (!dataEl) return;
  const initData = JSON.parse(dataEl.textContent || "{}");
  const esc = s => String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  const state = {
    status: initData.status || {},
    materials: initData.materials || [],
    tga: initData.tga_components || [],
    tgaModels: initData.tga_models || {},
    tgaParts: initData.tga_parts || [],
    partLinks: (initData.status && initData.status.part_links) || {},
    devices: [],
    deviceTypes: [],
    rooms: [],
    zones: [],
    scenes: [],
    revealed: {},
    activeGroupId: new URLSearchParams(location.search).get("group") || null,
    selectedDeviceId: null,
    targetTga: new URLSearchParams(location.search).get("tga") || "",
  };

  let shChannel = null;
  if (typeof BroadcastChannel !== "undefined") {
    try { shChannel = new BroadcastChannel("weingaerten_smarthome"); } catch (_) { shChannel = null; }
  }
  function broadcastSmartHome(msg) {
    if (shChannel) { try { shChannel.postMessage(msg); } catch (_) {} }
    if (window.parent && window.parent !== window) {
      try { window.parent.postMessage(msg, location.origin); } catch (_) {}
    }
  }

  const els = {
    statusBar: document.getElementById("sh-status-bar"),
    connGrid: document.getElementById("sh-conn-grid"),
    groupsWrap: document.getElementById("sh-groups-wrap"),
    splitWrap: document.getElementById("sh-split-wrap"),
    devicesWrap: document.getElementById("sh-devices-wrap"),
    vsplit: document.getElementById("sh-vsplit"),
    detailPane: document.getElementById("sh-detail-pane"),
    catalogWrap: document.getElementById("sh-catalog-wrap"),
    counts: document.getElementById("sh-counts"),
    search: document.getElementById("sh-search"),
    fProv: document.getElementById("sh-filter-provider"),
    fCat: document.getElementById("sh-filter-cat"),
    fCatState: document.getElementById("sh-filter-catstate"),
    refreshBtn: document.getElementById("sh-refresh"),
    syncAllBtn: document.getElementById("sh-sync-all"),
    dlg: document.getElementById("sh-cfg-dlg"),
  };

  function setStatus(msg, isError) {
    els.statusBar.textContent = msg || "";
    els.statusBar.className = "sh-status" + (isError ? " sh-err" : (msg ? " sh-ok" : ""));
  }

  async function api(path, body) {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    const json = await res.json().catch(() => ({ error: "Ungültige Serverantwort" }));
    if (!res.ok) throw new Error(json.error || ("HTTP " + res.status));
    return json;
  }

  function renderConnections() {
    const conns = state.status.connections || [];
    const planned = state.status.planned_providers || [];
    const ksOk = state.status.keystore_available;
    const cards = conns.map(c => {
      const cred = c.credentials || {};
      const caps = c.capabilities || [];
      const isCloud = caps.includes("cloud_credentials");
      const rev = state.revealed[c.provider_id];
      const keyTxt = cred.stored ? (rev ? rev.app_key : cred.masked_key) : (isCloud ? "Nicht konfiguriert" : "Nicht gekoppelt");
      const badge = cred.stored
        ? '<span class="sh-badge sh-badge-ok">Keystore OK</span>'
        : '<span class="sh-badge sh-badge-miss">' + (isCloud ? "Zugangsdaten offen" : "Pairing offen") + "</span>";
      return '<div class="sh-conn-card" data-pid="' + esc(c.provider_id) + '">'
        + '<div class="sh-conn-top"><strong>' + esc(c.display_name) + "</strong>" + badge + "</div>"
        + '<div class="sh-conn-meta"><span>' + (isCloud ? "Endpoint" : "Host") + ": <code>" + esc(c.config.host || "-") + "</code></span>"
        + (c.config.bridge_id ? '<span>' + (isCloud ? "UID" : "Bridge-ID") + ': <code>' + esc(c.config.bridge_id) + "</code></span>" : "")
        + "<span>Keystore: <code>" + esc(c.keystore_target) + "</code>" + (ksOk ? "" : " (nicht verfügbar)") + "</span></div>"
        + '<div class="sh-cred-row"><span>' + (isCloud ? "Access ID" : "App-Key") + ': <code class="sh-keyval">' + esc(keyTxt) + "</code>"
        + (isCloud && cred.has_client_key ? ' · <span class="sh-muted">Secret OK</span>' : "") + "</span>"
        + (cred.stored
          ? '<button type="button" class="btn2 btn-sm sh-reveal" data-pid="' + esc(c.provider_id) + '">'
            + (rev ? "Verbergen" : "Anzeigen") + "</button>"
            + (rev ? '<button type="button" class="btn2 btn-sm sh-copy" data-pid="' + esc(c.provider_id) + '">Kopieren</button>' : "")
          : "")
        + "</div>"
        + '<div class="sh-conn-actions">'
        + (caps.includes("pair_link_button")
          ? '<button type="button" class="btn btn-sm sh-pair" data-pid="' + esc(c.provider_id) + '">Per Link-Button koppeln</button>' : "")
        + '<button type="button" class="btn2 btn-sm sh-cfg" data-pid="' + esc(c.provider_id) + '">Konfigurieren</button>'
        + (cred.stored ? '<button type="button" class="btn2 btn-sm sh-del-cred" data-pid="' + esc(c.provider_id) + '">Key löschen</button>' : "")
        + "</div></div>";
    });
    planned.forEach(p => {
      cards.push('<div class="sh-conn-card sh-conn-planned">'
        + '<div class="sh-conn-top"><strong>' + esc(p.display_name) + '</strong><span class="sh-badge">Geplant</span></div>'
        + '<p class="sh-muted">Provider-Schnittstelle vorbereitet – Geräte erscheinen später nahtlos in derselben Liste.</p></div>');
    });
    els.connGrid.innerHTML = cards.join("");
    bindConnectionEvents();
  }

  function bindConnectionEvents() {
    els.connGrid.querySelectorAll(".sh-pair").forEach(btn => btn.addEventListener("click", async () => {
      const pid = btn.dataset.pid;
      setStatus("Kopple mit Bridge – bitte Link-Button drücken…");
      try {
        const res = await api("/api/smarthome/pair", { provider_id: pid });
        state.status = res.status;
        delete state.revealed[pid];
        renderConnections();
        setStatus("Erfolgreich gekoppelt und im Windows Keystore gespeichert! Lade Geräte…");
        await refreshInventory();
      } catch (err) {
        setStatus(err.message, true);
      }
    }));
    els.connGrid.querySelectorAll(".sh-reveal").forEach(btn => btn.addEventListener("click", async () => {
      const pid = btn.dataset.pid;
      if (state.revealed[pid]) {
        delete state.revealed[pid];
        renderConnections();
        return;
      }
      try {
        state.revealed[pid] = await api("/api/smarthome/credentials/reveal", { provider_id: pid });
        renderConnections();
      } catch (err) {
        setStatus(err.message, true);
      }
    }));
    els.connGrid.querySelectorAll(".sh-copy").forEach(btn => btn.addEventListener("click", async () => {
      const rev = state.revealed[btn.dataset.pid];
      if (rev && rev.app_key && navigator.clipboard) {
        await navigator.clipboard.writeText(rev.app_key);
        setStatus("App-Key in die Zwischenablage kopiert.");
      }
    }));
    els.connGrid.querySelectorAll(".sh-del-cred").forEach(btn => btn.addEventListener("click", async () => {
      const pid = btn.dataset.pid;
      if (!confirm("Gespeicherte Zugangsdaten aus dem Windows Keystore entfernen?")) return;
      try {
        const res = await api("/api/smarthome/credentials/delete", { provider_id: pid });
        state.status = res.status;
        delete state.revealed[pid];
        renderConnections();
        setStatus("Zugangsdaten aus Windows Keystore entfernt.");
      } catch (err) {
        setStatus(err.message, true);
      }
    }));
    els.connGrid.querySelectorAll(".sh-cfg").forEach(btn => btn.addEventListener("click", () => openConfigDialog(btn.dataset.pid)));
  }

  function openConfigDialog(pid) {
    const conn = (state.status.connections || []).find(c => c.provider_id === pid);
    if (!conn) return;
    const isCloud = (conn.capabilities || []).includes("cloud_credentials");
    els.dlg.innerHTML = '<form method="dialog" id="sh-cfg-form">'
      + "<h3>" + esc(conn.display_name) + " konfigurieren</h3>"
      + "<label>" + (isCloud ? "API-Endpoint (z. B. https://openapi.tuyaeu.com)" : "Bridge-IP / Host")
      + '<input type="text" name="host" value="' + esc(conn.config.host || "") + '" required></label>'
      + '<label>Bezeichnung<input type="text" name="label" value="' + esc(conn.config.label || "") + '"></label>'
      + "<label>" + (isCloud ? "Access ID / Client ID (wird im Windows Keystore gespeichert)" : "App-Key manuell setzen (optional, wird im Windows Keystore gespeichert)")
      + '<input type="password" name="app_key" placeholder="Leer lassen zum Beibehalten"></label>'
      + (isCloud
        ? '<label>Access Secret / Client Secret (wird im Windows Keystore gespeichert)'
          + '<input type="password" name="client_key" placeholder="Leer lassen zum Beibehalten"></label>' : "")
      + '<div class="sh-dlg-actions"><button type="submit" class="btn">Speichern</button>'
      + '<button type="button" class="btn2" id="sh-cfg-cancel">Abbrechen</button></div></form>';
    els.dlg.showModal();
    document.getElementById("sh-cfg-cancel").addEventListener("click", () => els.dlg.close());
    document.getElementById("sh-cfg-form").addEventListener("submit", async ev => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      try {
        state.status = await api("/api/smarthome/config/save", {
          provider_id: pid, host: fd.get("host"), label: fd.get("label"),
          app_key: fd.get("app_key"), client_key: fd.get("client_key") || "",
        });
        els.dlg.close();
        renderConnections();
        setStatus("Konfiguration gespeichert.");
      } catch (err) {
        setStatus(err.message, true);
      }
    });
  }

  function renderGroups() {
    const groups = [...state.rooms, ...state.zones];
    if (!groups.length) {
      els.groupsWrap.innerHTML = "";
      return;
    }
    const cards = groups.map(g => {
      const gScenes = state.scenes.filter(s => s.group_id === g.id);
      const sceneHtml = gScenes.map(sc =>
        '<button type="button" class="sh-pill sh-scene-btn" data-prov="' + esc(sc.provider)
        + '" data-id="' + esc(sc.id) + '">' + esc(sc.name) + "</button>"
      ).join("");
      const isActive = state.activeGroupId === g.id;
      const hasMembers = (g.device_ids && g.device_ids.length) || (g.light_ids && g.light_ids.length);
      return '<div class="sh-group-card' + (isActive ? " sh-group-active" : "") + '">'
        + '<div class="sh-group-top"><strong>' + esc(g.name) + '</strong><span class="sh-muted">'
        + (g.kind === "zone" ? "Zone" : "Raum") + "</span>"
        + (hasMembers
          ? '<button type="button" class="sh-pill sh-grp-filter" data-gid="' + esc(g.id) + '">'
            + (isActive ? "Alle" : "Lampen") + "</button>" : "")
        + (g.grouped_light_id
          ? '<button type="button" class="btn2 btn-sm sh-grp-toggle ' + (g.on ? "sh-toggle-on" : "sh-toggle-off") + '" data-prov="' + esc(g.provider)
            + '" data-id="' + esc(g.grouped_light_id) + '" data-on="' + (g.on ? "1" : "0") + '">'
            + (g.on ? "Ein" : "Aus") + "</button>" : "")
        + "</div>"
        + (g.grouped_light_id
          ? '<input type="range" class="sh-grp-dim" min="1" max="100" value="' + esc(Math.round(g.brightness || 50))
            + '" data-prov="' + esc(g.provider) + '" data-id="' + esc(g.grouped_light_id) + '">' : "")
        + (sceneHtml ? '<div class="sh-scenes">' + sceneHtml + "</div>" : "")
        + "</div>";
    }).join("");
    els.groupsWrap.innerHTML = '<h3>Räume, Zonen &amp; Szenen (' + groups.length + ')</h3><div class="sh-group-grid">' + cards + "</div>";
    els.groupsWrap.querySelectorAll(".sh-grp-filter").forEach(btn => btn.addEventListener("click", () => {
      if ((initData.view || "geraete") === "raeume") {
        location.href = "/smarthome/geraete?group=" + encodeURIComponent(btn.dataset.gid);
        return;
      }
      state.activeGroupId = state.activeGroupId === btn.dataset.gid ? null : btn.dataset.gid;
      renderGroups();
      renderDevices();
      if (state.activeGroupId) els.devicesWrap.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }));
    els.groupsWrap.querySelectorAll(".sh-grp-toggle").forEach(btn => btn.addEventListener("click", () => {
      const next = btn.dataset.on !== "1";
      sendControl(btn.dataset.prov, "grouped_light", btn.dataset.id, { on: next });
    }));
    els.groupsWrap.querySelectorAll(".sh-grp-dim").forEach(inp => inp.addEventListener("change", () => {
      sendControl(inp.dataset.prov, "grouped_light", inp.dataset.id, { brightness: Number(inp.value) });
    }));
    els.groupsWrap.querySelectorAll(".sh-scene-btn").forEach(btn => btn.addEventListener("click", () => {
      sendControl(btn.dataset.prov, "scene", btn.dataset.id, {});
    }));
  }

  function filteredDevices() {
    const q = (els.search.value || "").trim().toLowerCase();
    const prov = els.fProv.value;
    const cat = els.fCat.value;
    const cstate = els.fCatState.value;
    const activeGroup = state.activeGroupId
      ? [...state.rooms, ...state.zones].find(g => g.id === state.activeGroupId) : null;
    return state.devices.filter(d => {
      if (activeGroup) {
        const inDev = (activeGroup.device_ids || []).includes(d.id);
        const inLight = d.light_id && (activeGroup.light_ids || []).includes(d.light_id);
        if (!inDev && !inLight) return false;
      }
      if (prov && d.provider !== prov) return false;
      if (cat && d.category !== cat) return false;
      if (cstate === "missing" && d.catalog && d.catalog.complete) return false;
      if (cstate === "complete" && !(d.catalog && d.catalog.complete)) return false;
      if (q) {
        const hay = [d.name, d.room_name, d.model_id, d.product_name, d.category].join(" ").toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderStateCell(d) {
    const st = d.state || {};
    const parts = [];
    if (st.reachable === true) parts.push('<span class="sh-badge sh-badge-ok">Online</span>');
    else if (st.reachable === false) parts.push('<span class="sh-badge sh-badge-miss">Offline</span>');
    if (st.on === true) parts.push("<span>Ein" + (st.brightness != null ? " (" + Math.round(st.brightness) + "%)" : "") + "</span>");
    else if (st.on === false) parts.push('<span class="sh-muted">Aus</span>');
    if (st.color_temp_k) parts.push("<span>" + esc(st.color_temp_k) + " K</span>");
    if (st.color_hex) parts.push('<span class="sh-swatch" style="background:' + esc(st.color_hex) + '"></span>');
    if (st.temperature_c != null) parts.push("<span>" + esc(String(st.temperature_c).replace(".", ",")) + " °C</span>");
    if (st.humidity_pct != null) parts.push("<span>" + esc(Math.round(st.humidity_pct)) + " % rF</span>");
    if (st.battery != null) parts.push("<span>Akku " + esc(st.battery) + "%</span>");
    else if (st.battery_state) parts.push("<span>Akku: " + esc(st.battery_state) + "</span>");
    if (st.contact) parts.push("<span>Kontakt: " + esc(st.contact === "contact" ? "zu" : "offen") + "</span>");
    if (st.motion != null) parts.push("<span>Bewegung: " + (st.motion ? "Ja" : "Nein") + "</span>");
    if (st.water_leak != null) parts.push("<span>Wasser: " + (st.water_leak ? "ALARM" : "Trocken") + "</span>");
    return parts.join(" ") || '<span class="sh-muted">–</span>';
  }

  function renderControlCell(d) {
    const caps = d.capabilities || [];
    if (!d.light_id || !caps.length) return '<span class="sh-muted">–</span>';
    const st = d.state || {};
    let html = '<div class="sh-ctrl">';
    html += '<button type="button" class="btn2 btn-sm sh-dev-toggle ' + (st.on ? "sh-toggle-on" : "sh-toggle-off") + '" data-prov="' + esc(d.provider)
      + '" data-id="' + esc(d.light_id) + '" data-on="' + (st.on ? "1" : "0") + '">'
      + (st.on ? "Ausschalten" : "Einschalten") + "</button>";
    if (caps.includes("dimming")) {
      html += '<input type="range" class="sh-dev-dim" title="Helligkeit" min="1" max="100" value="'
        + esc(Math.round(st.brightness || 50)) + '" data-prov="' + esc(d.provider) + '" data-id="' + esc(d.light_id) + '">';
    }
    if (caps.includes("color_temp")) {
      html += '<input type="range" class="sh-dev-ct" title="Farbtemperatur (K)" min="2000" max="6500" step="100" value="'
        + esc(st.color_temp_k || 3000) + '" data-prov="' + esc(d.provider) + '" data-id="' + esc(d.light_id) + '">';
    }
    if (caps.includes("color")) {
      html += '<input type="color" class="sh-dev-col" title="Farbe" value="' + esc(st.color_hex || "#FFD27D")
        + '" data-prov="' + esc(d.provider) + '" data-id="' + esc(d.light_id) + '">';
    }
    html += '<button type="button" class="btn2 btn-sm sh-dev-id" title="Kurz blinken" data-prov="' + esc(d.provider)
      + '" data-id="' + esc(d.light_id) + '">Blinken</button></div>';
    return html;
  }

  function renderDevices() {
    const list = filteredDevices();
    els.counts.textContent = list.length + " von " + state.devices.length + " Objekten";
    if (!list.length) {
      els.devicesWrap.innerHTML = '<p class="sh-empty">Keine Smart-Home-Objekte vorhanden oder Filter ohne Treffer.</p>';
      renderDeviceDetail();
      return;
    }
    if (!state.selectedDeviceId || !list.some(d => d.id === state.selectedDeviceId)) {
      state.selectedDeviceId = list[0].id;
    }
    const rows = list.map(d => {
      const sel = d.id === state.selectedDeviceId ? " sh-row-sel" : "";
      return '<tr class="sh-row' + sel + '" data-did="' + esc(d.id) + '">'
        + '<td><span class="sh-prov">' + esc(d.provider.toUpperCase()) + "</span></td>"
        + "<td><strong>" + esc(d.name) + '</strong><div class="sh-muted">' + esc(d.room_name || "Ohne Raum") + "</div></td>"
        + "<td>" + esc(d.product_name || "-") + '<div class="sh-muted">' + esc(d.model_id || "-")
        + (d.sw_version ? " · FW " + esc(d.sw_version) : "") + "</div></td>"
        + "<td>" + renderStateCell(d) + "</td>"
        + "<td>" + renderControlCell(d) + "</td>"
        + "</tr>";
    }).join("");
    els.devicesWrap.innerHTML = '<table class="sh-tbl"><thead><tr>'
      + "<th>Provider</th><th>Objekt / Raum</th><th>Modell / Firmware</th><th>Live-Zustand</th><th>Steuerung</th>"
      + "</tr></thead><tbody>" + rows + "</tbody></table>";
    bindDeviceControls();
    renderDeviceDetail();
  }

  function bindDeviceControls() {
    els.devicesWrap.querySelectorAll("tr.sh-row").forEach(tr => tr.addEventListener("click", ev => {
      if (ev.target.closest("button,input,select,a")) return;
      state.selectedDeviceId = tr.dataset.did;
      els.devicesWrap.querySelectorAll("tr.sh-row").forEach(r => r.classList.toggle("sh-row-sel", r.dataset.did === state.selectedDeviceId));
      renderDeviceDetail();
    }));
    els.devicesWrap.querySelectorAll(".sh-dev-toggle").forEach(btn => btn.addEventListener("click", () => {
      sendControl(btn.dataset.prov, "light", btn.dataset.id, { on: btn.dataset.on !== "1" });
    }));
    els.devicesWrap.querySelectorAll(".sh-dev-dim").forEach(inp => inp.addEventListener("change", () => {
      sendControl(inp.dataset.prov, "light", inp.dataset.id, { brightness: Number(inp.value) });
    }));
    els.devicesWrap.querySelectorAll(".sh-dev-ct").forEach(inp => inp.addEventListener("change", () => {
      sendControl(inp.dataset.prov, "light", inp.dataset.id, { color_temp_k: Number(inp.value) });
    }));
    els.devicesWrap.querySelectorAll(".sh-dev-col").forEach(inp => inp.addEventListener("change", () => {
      sendControl(inp.dataset.prov, "light", inp.dataset.id, { color_hex: inp.value });
    }));
    els.devicesWrap.querySelectorAll(".sh-dev-id").forEach(btn => btn.addEventListener("click", () => {
      sendControl(btn.dataset.prov, "light", btn.dataset.id, { identify: true });
    }));
  }

  function normTgaId(ref) {
    return String(ref || "").replace(/^tga-component:/, "");
  }

  function selectInitialDevice() {
    const hash = decodeURIComponent((location.hash || "").replace(/^#/, "")).trim();
    const target = state.targetTga || hash;
    if (target) {
      const byId = state.devices.find(d => d.id === target || d.light_id === target);
      if (byId) { state.selectedDeviceId = byId.id; return; }
      const tNorm = normTgaId(target);
      const byTga = state.devices.find(d => d.catalog && normTgaId(d.catalog.tga_ref) === tNorm);
      if (byTga) { state.selectedDeviceId = byTga.id; return; }
    }
    if (!state.selectedDeviceId && state.devices.length) {
      state.selectedDeviceId = state.devices[0].id;
    }
  }

  function renderDetailControls(d) {
    const caps = d.capabilities || [];
    if (!d.light_id || !caps.length) return "";
    const st = d.state || {};
    const bri = Math.round(st.brightness != null ? st.brightness : 50);
    const ct = st.color_temp_k || 3000;
    const col = st.color_hex || "#FFD27D";
    let html = '<div class="sh-det-card"><h4>Steuerung</h4>'
      + '<div class="sh-det-power-row">'
      + '<button type="button" class="sh-power-btn ' + (st.on ? "on" : "off") + '" id="sh-det-power" data-prov="' + esc(d.provider)
      + '" data-id="' + esc(d.light_id) + '" data-on="' + (st.on ? "1" : "0") + '">'
      + '<span class="sh-power-dot"></span>' + (st.on ? "Eingeschaltet" : "Ausgeschaltet") + "</button>"
      + '<button type="button" class="btn2 btn-sm" id="sh-det-identify" data-prov="' + esc(d.provider)
      + '" data-id="' + esc(d.light_id) + '">Blinken (Identifizieren)</button>'
      + "</div>";
    if (caps.includes("dimming")) {
      html += '<div class="sh-slider-row">'
        + '<div class="sh-slider-lbl"><span>Helligkeit</span><span class="sh-slider-val" id="sh-det-dim-val">' + bri + " %</span></div>"
        + '<input type="range" class="sh-range sh-range-dim" id="sh-det-dim" min="1" max="100" value="' + bri
        + '" data-prov="' + esc(d.provider) + '" data-id="' + esc(d.light_id) + '">'
        + "</div>";
    }
    if (caps.includes("color_temp")) {
      html += '<div class="sh-slider-row">'
        + '<div class="sh-slider-lbl"><span>Farbtemperatur</span><span class="sh-slider-val" id="sh-det-ct-val">' + ct + " K</span></div>"
        + '<input type="range" class="sh-range sh-range-ct" id="sh-det-ct" min="2000" max="6500" step="100" value="' + ct
        + '" data-prov="' + esc(d.provider) + '" data-id="' + esc(d.light_id) + '">'
        + '<div class="sh-presets">'
        + '<button type="button" class="sh-pill sh-ct-pre" data-k="2200">Kerze 2200K</button>'
        + '<button type="button" class="sh-pill sh-ct-pre" data-k="2700">Warm 2700K</button>'
        + '<button type="button" class="sh-pill sh-ct-pre" data-k="4000">Neutral 4000K</button>'
        + '<button type="button" class="sh-pill sh-ct-pre" data-k="6500">Tageslicht 6500K</button>'
        + "</div></div>";
    }
    if (caps.includes("color")) {
      const swatches = ["#FFD27D", "#FF7A45", "#EF4444", "#EC4899", "#8B5CF6", "#3B82F6", "#10B981"];
      html += '<div class="sh-slider-row">'
        + '<div class="sh-slider-lbl"><span>Farbe</span><span class="sh-slider-val" id="sh-det-col-val">' + esc(col.toUpperCase()) + "</span></div>"
        + '<div class="sh-col-row">'
        + '<input type="color" class="sh-col-pick" id="sh-det-col" value="' + esc(col)
        + '" data-prov="' + esc(d.provider) + '" data-id="' + esc(d.light_id) + '">'
        + swatches.map(hex => '<button type="button" class="sh-col-dot" style="background:' + hex + '" data-hex="' + hex + '" title="' + hex + '"></button>').join("")
        + "</div></div>";
    }
    const devRoom = state.rooms.find(r => (r.device_ids || []).includes(d.id));
    const roomScenes = devRoom ? state.scenes.filter(s => s.group_id === devRoom.id) : [];
    if (roomScenes.length) {
      html += '<div class="sh-slider-row"><div class="sh-slider-lbl"><span>Szenen (' + esc(devRoom.name) + ')</span></div>'
        + '<div class="sh-presets">' + roomScenes.map(sc =>
          '<button type="button" class="sh-pill sh-det-scene" data-prov="' + esc(sc.provider)
          + '" data-id="' + esc(sc.id) + '">' + esc(sc.name) + "</button>"
        ).join("") + "</div></div>";
    }
    html += "</div>";
    return html;
  }

  function renderDeviceDetail() {
    if (!els.detailPane) return;
    const d = state.devices.find(x => x.id === state.selectedDeviceId);
    if (!d) {
      els.detailPane.innerHTML = '<p class="sh-empty">Objekt in der Liste auswählen, um Details, Steuerung und TGA-Zuordnung anzuzeigen.</p>';
      return;
    }
    const st = d.state || {};
    const cat = d.catalog || {};
    const tgaNorm = normTgaId(cat.tga_ref);
    const siblings = tgaNorm ? state.devices.filter(x => x.catalog && normTgaId(x.catalog.tga_ref) === tgaNorm) : [];
    const sibHtml = siblings.length > 1
      ? '<div class="sh-siblings"><span>Geräte dieses Typs:</span>' + siblings.map(s =>
          '<button type="button" class="sh-pill sh-sib-btn' + (s.id === d.id ? " active" : "") + '" data-did="' + esc(s.id) + '">'
          + esc(s.name) + "</button>"
        ).join("") + "</div>"
      : "";
    const statusBadge = st.reachable === true
      ? '<span class="sh-badge sh-badge-ok">Online</span>'
      : (st.reachable === false ? '<span class="sh-badge sh-badge-miss">Offline</span>' : "");
    const infoRows = [
      ["Raum", d.room_name || "Ohne Raum"],
      ["Kategorie", d.category || "-"],
      ["Archetyp", d.archetype || "-"],
      ["Hersteller", d.manufacturer || "-"],
      ["Produktname", d.product_name || "-"],
      ["Modell-ID", d.model_id || "-"],
      ["Firmware", d.sw_version || "-"],
      ["Konnektivität", st.connectivity || "-"],
      ["Geräte-ID", "<code>" + esc(d.id) + "</code>"],
    ];
    if (d.light_id) infoRows.push(["Light-ID", "<code>" + esc(d.light_id) + "</code>"]);
    if (st.temperature_c != null) infoRows.push(["Temperatur", String(st.temperature_c).replace(".", ",") + " °C"]);
    if (st.humidity_pct != null) infoRows.push(["Luftfeuchtigkeit", Math.round(st.humidity_pct) + " %"]);
    if (st.battery != null) infoRows.push(["Akku", esc(st.battery) + " %" + (st.battery_state ? " (" + esc(st.battery_state) + ")" : "")]);
    else if (st.battery_state) infoRows.push(["Akku", st.battery_state]);
    if (st.contact) infoRows.push(["Kontakt", st.contact === "contact" ? "geschlossen" : "offen"]);
    if (st.motion != null) infoRows.push(["Bewegung", st.motion ? "erkannt" : "keine"]);
    if (st.water_leak != null) infoRows.push(["Wasserleck", st.water_leak ? "ALARM (Wasser erkannt)" : "trocken (normal)"]);
    if (st.button_count) infoRows.push(["Tasten", esc(st.button_count)]);
    const kvHtml = infoRows.map(([k, v]) => "<dt>" + esc(k) + "</dt><dd>" + (String(v).startsWith("<code>") ? v : esc(v)) + "</dd>").join("");
    const capsHtml = (d.capabilities || []).length
      ? '<div class="sh-cap-list">' + d.capabilities.map(c => '<span class="sh-badge">' + esc(c) + "</span>").join("") + "</div>"
      : '<span class="sh-muted">Keine Steuerfunktionen</span>';
    const dt = state.deviceTypes.find(x => x.type_key === d.type_key);
    const canSync = dt && !(dt.material_ref && dt.tga_ref);
    const tgaModel = cat.tga_ref ? state.tgaModels[cat.tga_ref] : null;
    const lightSt = deviceLightState(d);
    const previewHtml = tgaModel
      ? '<div class="sh-det-3d-wrap"><div id="sh-det-3d" class="sh-det-3d"></div>'
        + '<div class="sh-det-3d-bar" id="sh-det-3d-bar">' + previewBarHtml(lightSt) + "</div></div>"
      : "";
    const linkedPartId = Object.keys(state.partLinks || {}).find(pid => state.partLinks[pid] === d.id) || "";
    const matchingParts = state.tgaParts.filter(p => cat.tga_ref && p.component === cat.tga_ref);
    const otherParts = state.tgaParts.filter(p => !(cat.tga_ref && p.component === cat.tga_ref) && p.trade === "electrical");
    const partOpt = p => '<option value="' + esc(p.id) + '"' + (p.id === linkedPartId ? " selected" : "") + ">"
      + esc(p.id + (p.note ? " – " + p.note.slice(0, 42) : (p.storey ? " (" + p.storey + ")" : ""))) + "</option>";
    const partSelectHtml = '<select id="sh-det-part-sel" class="sh-part-sel">'
      + '<option value="">– Nicht im 3D-Haus zugeordnet –</option>'
      + (matchingParts.length ? '<optgroup label="Passende 3D-Bauteile">' + matchingParts.map(partOpt).join("") + "</optgroup>" : "")
      + (otherParts.length ? '<optgroup label="Weitere Elektro-Bauteile">' + otherParts.map(partOpt).join("") + "</optgroup>" : "")
      + "</select>";
    const maxLenAttr = d.provider === "hue" ? ' maxlength="32"' : "";
    els.detailPane.innerHTML = sibHtml
      + '<div class="sh-det-head"><div class="sh-det-title-wrap">'
      + '<form id="sh-det-rename-form" class="sh-rename-form">'
      + '<input type="text" id="sh-det-name-inp" class="sh-rename-inp" value="' + esc(d.name) + '"'
      + maxLenAttr + ' aria-label="Objektname" placeholder="Objektname" required>'
      + '<button type="submit" id="sh-det-name-save" class="btn btn-sm" disabled>Speichern</button>'
      + "</form>"
      + '<div class="sh-det-sub"><span class="sh-prov">' + esc(d.provider.toUpperCase()) + "</span>"
      + statusBadge + "<span>" + esc(d.room_name || "Ohne Raum") + "</span></div></div></div>"
      + previewHtml
      + renderDetailControls(d)
      + '<div class="sh-det-card"><h4>Katalog &amp; TGA</h4>'
      + '<dl class="sh-kv"><dt>Material</dt><dd>' + window.SmartHomeCatalog.refLink(cat.material_ref) + "</dd>"
      + '<dt>TGA-Komponente</dt><dd>' + window.SmartHomeCatalog.refLink(cat.tga_ref) + "</dd>"
      + '<dt>3D-Einbauort</dt><dd>' + partSelectHtml + "</dd></dl>"
      + (canSync ? '<div><button type="button" class="btn2 btn-sm" id="sh-det-sync">Fehlende Katalog-/TGA-Einträge anlegen</button></div>' : "")
      + "</div>"
      + '<div class="sh-det-card"><h4>Geräteinformationen</h4><dl class="sh-kv">' + kvHtml + "</dl></div>"
      + '<div class="sh-det-card"><h4>Fähigkeiten</h4>' + capsHtml + "</div>";
    mountDetail3dPreview(tgaModel, lightSt);
    bindDetailEvents(d, dt);
  }

  function deviceLightState(d) {
    const st = d.state || {};
    if (!d.light_id && d.category !== "light") return null;
    const colorHex = st.color_hex || (st.color_temp_k && window.TgaModel3dGeom ? window.TgaModel3dGeom.kelvinToHex(st.color_temp_k) : "#FFD27D");
    return {
      on: Boolean(st.on),
      brightness: st.brightness != null ? Number(st.brightness) : 100,
      color_temp_k: st.color_temp_k || null,
      color_hex: colorHex,
    };
  }

  function previewBarHtml(lightSt) {
    if (!lightSt) return '<span>3D-Vorschau (ziehen zum Drehen)</span><span>–</span>';
    const hex = window.TgaModel3dGeom ? window.TgaModel3dGeom.resolveLightHex(lightSt) : (lightSt.color_hex || "#FFD27D");
    const statusTxt = lightSt.on
      ? ('<span class="sh-det-3d-dot" style="background:' + esc(hex) + '"></span>Ein · ' + Math.round(lightSt.brightness || 100) + " %"
        + (lightSt.color_temp_k ? " · " + esc(lightSt.color_temp_k) + " K" : ""))
      : '<span class="sh-det-3d-dot" style="background:#64748B"></span>Aus';
    return "<span>" + statusTxt + '</span><span style="opacity:.7">3D ziehen zum Drehen</span>';
  }

  function mountDetail3dPreview(tgaModel, lightSt) {
    const host = document.getElementById("sh-det-3d");
    if (!host || !tgaModel || !window.TgaModel3dView) return;
    window.TgaModel3dView.mount(host, null);
    window.TgaModel3dView.update(tgaModel, null, 0, { cleanPreview: true, lightState: lightSt });
  }

  function applyLivePreview(d, patch) {
    const next = Object.assign(deviceLightState(d) || { on: true, brightness: 100 }, patch);
    if (window.TgaModel3dView) window.TgaModel3dView.setLightState(next);
    const bar = document.getElementById("sh-det-3d-bar");
    if (bar) bar.innerHTML = previewBarHtml(next);
    broadcastSmartHome({ type: "smarthome-light-preview", device_id: d.id, state: next });
  }

  function bindDetailEvents(d, dt) {
    els.detailPane.querySelectorAll(".sh-sib-btn").forEach(btn => btn.addEventListener("click", () => {
      state.selectedDeviceId = btn.dataset.did;
      renderDevices();
    }));
    const renameForm = document.getElementById("sh-det-rename-form");
    const nameInp = document.getElementById("sh-det-name-inp");
    const nameSave = document.getElementById("sh-det-name-save");
    if (renameForm && nameInp && nameSave) {
      const updateSaveState = () => {
        const val = nameInp.value.trim();
        nameSave.disabled = !val || val === d.name;
      };
      nameInp.addEventListener("input", updateSaveState);
      renameForm.addEventListener("submit", async ev => {
        ev.preventDefault();
        const nextName = nameInp.value.trim();
        if (!nextName || nextName === d.name) return;
        nameInp.disabled = true;
        nameSave.disabled = true;
        setStatus("Benenne Objekt beim Provider um…");
        try {
          await api("/api/smarthome/device/rename", {
            provider_id: d.provider, device_id: d.id, name: nextName,
          });
          d.name = nextName;
          setStatus("Objekt umbenannt in „" + nextName + "“.");
          renderDevices();
          setTimeout(() => refreshInventory(true), 300);
        } catch (err) {
          nameInp.disabled = false;
          updateSaveState();
          setStatus(err.message, true);
        }
      });
    }
    const pwr = document.getElementById("sh-det-power");
    if (pwr) pwr.addEventListener("click", () => {
      const nextOn = pwr.dataset.on !== "1";
      applyLivePreview(d, { on: nextOn });
      sendControl(pwr.dataset.prov, "light", pwr.dataset.id, { on: nextOn });
    });
    const idBtn = document.getElementById("sh-det-identify");
    if (idBtn) idBtn.addEventListener("click", () => sendControl(idBtn.dataset.prov, "light", idBtn.dataset.id, { identify: true }));
    const dim = document.getElementById("sh-det-dim");
    if (dim) {
      const val = document.getElementById("sh-det-dim-val");
      dim.addEventListener("input", () => {
        if (val) val.textContent = dim.value + " %";
        applyLivePreview(d, { on: true, brightness: Number(dim.value) });
      });
      dim.addEventListener("change", () => sendControl(dim.dataset.prov, "light", dim.dataset.id, { brightness: Number(dim.value) }));
    }
    const ct = document.getElementById("sh-det-ct");
    if (ct) {
      const val = document.getElementById("sh-det-ct-val");
      const updateCt = k => {
        if (val) val.textContent = k + " K";
        const hex = window.TgaModel3dGeom ? window.TgaModel3dGeom.kelvinToHex(k) : "#FFD27D";
        applyLivePreview(d, { on: true, color_temp_k: k, color_hex: hex });
      };
      ct.addEventListener("input", () => updateCt(Number(ct.value)));
      ct.addEventListener("change", () => sendControl(ct.dataset.prov, "light", ct.dataset.id, { color_temp_k: Number(ct.value) }));
      els.detailPane.querySelectorAll(".sh-ct-pre").forEach(btn => btn.addEventListener("click", () => {
        ct.value = btn.dataset.k;
        updateCt(Number(btn.dataset.k));
        sendControl(ct.dataset.prov, "light", ct.dataset.id, { color_temp_k: Number(btn.dataset.k) });
      }));
    }
    const col = document.getElementById("sh-det-col");
    if (col) {
      const val = document.getElementById("sh-det-col-val");
      const updateCol = hex => {
        if (val) val.textContent = hex.toUpperCase();
        applyLivePreview(d, { on: true, color_hex: hex, color_temp_k: null });
      };
      col.addEventListener("input", () => updateCol(col.value));
      col.addEventListener("change", () => sendControl(col.dataset.prov, "light", col.dataset.id, { color_hex: col.value }));
      els.detailPane.querySelectorAll(".sh-col-dot").forEach(btn => btn.addEventListener("click", () => {
        col.value = btn.dataset.hex;
        updateCol(btn.dataset.hex);
        sendControl(col.dataset.prov, "light", col.dataset.id, { color_hex: btn.dataset.hex });
      }));
    }
    const partSel = document.getElementById("sh-det-part-sel");
    if (partSel) partSel.addEventListener("change", async () => {
      try {
        const res = await api("/api/smarthome/part/link", { device_id: d.id, part_id: partSel.value });
        state.partLinks = res.part_links || {};
        broadcastSmartHome({ type: "smarthome-part-links", part_links: state.partLinks });
        setStatus(partSel.value ? ("3D-Einbauort „" + partSel.value + "“ zugeordnet.") : "3D-Zuordnung entfernt.");
      } catch (err) {
        setStatus(err.message, true);
      }
    });
    els.detailPane.querySelectorAll(".sh-det-scene").forEach(btn => btn.addEventListener("click", () => {
      sendControl(btn.dataset.prov, "scene", btn.dataset.id, {});
    }));
    const syncBtn = document.getElementById("sh-det-sync");
    if (syncBtn && dt) syncBtn.addEventListener("click", () => syncTypes([dt]));
  }

  function initSplitter() {
    if (!els.vsplit || !els.detailPane || !els.splitWrap) return;
    const key = "sh_detail_width";
    const saved = Number(localStorage.getItem(key));
    if (saved >= 280 && saved <= 900) els.detailPane.style.width = saved + "px";
    els.vsplit.addEventListener("pointerdown", e => {
      e.preventDefault();
      els.vsplit.classList.add("on");
      els.vsplit.setPointerCapture(e.pointerId);
      const move = ev => {
        const rect = els.splitWrap.getBoundingClientRect();
        const w = Math.max(280, Math.min(rect.right - ev.clientX, rect.width - 260));
        els.detailPane.style.width = Math.round(w) + "px";
      };
      const up = () => {
        els.vsplit.classList.remove("on");
        els.vsplit.removeEventListener("pointermove", move);
        els.vsplit.removeEventListener("pointerup", up);
        localStorage.setItem(key, String(Math.round(els.detailPane.getBoundingClientRect().width)));
      };
      els.vsplit.addEventListener("pointermove", move);
      els.vsplit.addEventListener("pointerup", up);
    });
  }

  async function sendControl(providerId, targetType, targetId, action) {
    try {
      await api("/api/smarthome/control", { provider_id: providerId, target_type: targetType, target_id: targetId, action });
      setStatus("Befehl an Bridge gesendet.");
      setTimeout(() => refreshInventory(true), 350);
    } catch (err) {
      setStatus(err.message, true);
    }
  }

  function renderCatalogSection() {
    const missing = state.deviceTypes.filter(dt => !(dt.material_ref && dt.tga_ref));
    els.syncAllBtn.disabled = missing.length === 0;
    window.SmartHomeCatalog.renderTable(els.catalogWrap, state.deviceTypes, state.materials, {
      onSyncTypes: syncTypes,
      onLinkMaterial: async (typeKey, matRef) => {
        const dt = state.deviceTypes.find(x => x.type_key === typeKey);
        try {
          await api("/api/smarthome/catalog/link", { type_key: typeKey, material_ref: matRef, tga_ref: dt ? dt.tga_ref : "" });
          setStatus("Material-Zuordnung gespeichert.");
          await refreshInventory(true);
        } catch (err) {
          setStatus(err.message, true);
        }
      },
    });
  }

  async function syncTypes(types) {
    if (!types.length) return;
    setStatus("Lege " + types.length + " Gerätetyp(en) inkl. 3D-Darstellung im Katalog an…");
    try {
      const items = types.map(dt => ({
        type_key: dt.type_key, provider: dt.provider, model_id: dt.model_id,
        product_name: dt.product_name, manufacturer: dt.manufacturer || "",
        category: dt.category, archetype: dt.archetype,
        create_material: !dt.material_ref, create_tga: !dt.tga_ref,
        existing_material_ref: dt.material_ref || "",
      }));
      const res = await api("/api/smarthome/catalog/sync", { items });
      const created = (res.results || []).reduce((acc, r) => acc + (r.created || []).length, 0);
      setStatus(created + " Katalog-/TGA-Eintrag/Einträge inkl. 3D-Darstellung angelegt.");
      await refreshInventory(true);
    } catch (err) {
      setStatus(err.message, true);
    }
  }

  async function refreshInventory(silent) {
    if (!silent) setStatus("Frage Smart-Home-Bridge ab…");
    try {
      const res = await api("/api/smarthome/inventory", {});
      state.status = res.status || state.status;
      if (state.status && state.status.part_links) state.partLinks = state.status.part_links;
      state.devices = res.devices || [];
      state.deviceTypes = res.device_types || [];
      state.rooms = res.rooms || [];
      state.zones = res.zones || [];
      state.scenes = res.scenes || [];
      selectInitialDevice();
      renderConnections();
      renderGroups();
      renderDevices();
      renderCatalogSection();
      if (res.errors && res.errors.length) {
        setStatus(res.errors.map(e => e.provider_id + ": " + e.error).join(" | "), true);
      } else if (!silent) {
        setStatus(state.devices.length + " Smart-Home-Objekte geladen.");
      }
    } catch (err) {
      setStatus(err.message, true);
    }
  }

  els.refreshBtn.addEventListener("click", () => refreshInventory(false));
  els.syncAllBtn.addEventListener("click", () => {
    syncTypes(state.deviceTypes.filter(dt => !(dt.material_ref && dt.tga_ref)));
  });
  [els.search, els.fProv, els.fCat, els.fCatState].forEach(el => el.addEventListener("input", renderDevices));

  window.addEventListener("tga-view-ready", () => {
    const d = state.devices.find(x => x.id === state.selectedDeviceId);
    if (d && d.catalog && d.catalog.tga_ref && state.tgaModels[d.catalog.tga_ref]) {
      mountDetail3dPreview(state.tgaModels[d.catalog.tga_ref], deviceLightState(d));
    }
  });

  initSplitter();
  renderConnections();
  renderCatalogSection();
  const activeView = initData.view || "geraete";
  const hasStoredCreds = (state.status.connections || []).some(c => c.credentials && c.credentials.stored);
  if (hasStoredCreds && activeView !== "verbindungen") refreshInventory(false);
})();
