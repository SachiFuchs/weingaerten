// Admin-Verwaltung für Homes unter /homes (Wechseln, Umbenennen, Clonen, Neu anlegen, Löschen mit 10s-Timer)
(function(){
  let state = JSON.parse(document.getElementById("homesdata").textContent || "{}");
  const statusBox = document.getElementById("homes-status");
  const tableWrap = document.getElementById("homes-table-wrap");
  const busyBox = document.getElementById("homes-busy");
  const modal = document.getElementById("homes-modal");
  const modalBody = document.getElementById("homes-modal-body");
  let isBusy = false;
  let deleteTimer = null;

  function clearDeleteTimer(){
    if(deleteTimer !== null){
      clearInterval(deleteTimer);
      deleteTimer = null;
    }
  }
  modal.addEventListener("close", clearDeleteTimer);

  function el(tag, cls, text){
    const node = document.createElement(tag);
    if(cls) node.className = cls;
    if(text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function showStatus(msg, isError){
    statusBox.textContent = "";
    if(!msg) return;
    statusBox.appendChild(el("p", isError ? "bad" : "ok", msg));
  }

  function slugify(text){
    return String(text || "").toLowerCase()
      .replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
      .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  }

  async function api(url, body){
    const res = await fetch(url, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body || {})
    });
    const json = await res.json();
    if(!res.ok || json.error) throw new Error(json.error || ("HTTP " + res.status));
    return json;
  }

  function setBusy(busy, msg){
    isBusy = busy;
    document.querySelectorAll("#btn-home-create, #btn-home-refresh, #homes-table-wrap button")
      .forEach(b => { if(busy) b.disabled = true; });
    if(!busy) renderTable();
    busyBox.style.display = busy ? "block" : "none";
    busyBox.textContent = busy ? (msg || "in Bearbeitung …") : "";
  }

  async function withBusy(fn, msg){
    if(isBusy) return;
    setBusy(true, msg);
    try{
      return await fn();
    }finally{
      setBusy(false, "");
    }
  }

  function fieldRow(labelText, inputEl, hint){
    const row = el("div", "kf");
    const lbl = el("label", "", labelText);
    if(inputEl.id) lbl.setAttribute("for", inputEl.id);
    row.appendChild(lbl);
    row.appendChild(inputEl);
    if(hint) row.appendChild(el("small", "note", hint));
    return row;
  }

  function textInput(id, value, placeholder){
    const inp = el("input");
    inp.type = "text";
    inp.id = id;
    inp.value = value || "";
    if(placeholder) inp.placeholder = placeholder;
    return inp;
  }

  function numInput(id, value, min, max, step){
    const inp = el("input");
    inp.type = "number";
    inp.id = id;
    inp.value = String(value);
    inp.min = String(min);
    inp.max = String(max);
    inp.step = String(step);
    return inp;
  }

  function checkboxRow(id, labelText, checked){
    const lbl = el("label", "ifc-chk");
    const cb = el("input");
    cb.type = "checkbox";
    cb.id = id;
    cb.checked = !!checked;
    lbl.appendChild(cb);
    lbl.appendChild(document.createTextNode(" " + labelText));
    return {row: lbl, cb: cb};
  }

  function statusPills(h){
    const wrap = el("span", "homes-pills");
    if(h.is_active) wrap.appendChild(el("span", "pill homes-badge-active", "Aktiv"));
    if(h.is_original) wrap.appendChild(el("span", "pill ifc-badge-orig", "Original"));
    if(h.locked_port) wrap.appendChild(el("span", "pill homes-badge-locked", "Port " + h.locked_port));
    else if(!h.is_active) wrap.appendChild(el("span", "pill", "Verfügbar"));
    return wrap;
  }

  function renderTable(){
    tableWrap.textContent = "";
    const homes = state.homes || [];
    if(!homes.length){
      tableWrap.appendChild(el("p", "note", "Keine Homes unter homes/ gefunden."));
      return;
    }
    const tbl = el("table");
    const thead = el("thead");
    const hr = el("tr");
    ["Anzeigename", "Ordner-ID", "Hausname", "Geschosse", "Status", "Aktionen"].forEach(h => hr.appendChild(el("th", "", h)));
    thead.appendChild(hr);
    tbl.appendChild(thead);
    const tbody = el("tbody");
    homes.forEach(h => {
      const tr = el("tr");
      tr.appendChild(el("td", "", h.display_name || h.id));
      const idTd = el("td");
      idTd.appendChild(el("code", "", h.id));
      tr.appendChild(idTd);
      tr.appendChild(el("td", "", h.house_name || "–"));
      tr.appendChild(el("td", "n", String(h.storey_count || 0)));
      const stTd = el("td");
      stTd.appendChild(statusPills(h));
      tr.appendChild(stTd);

      const actTd = el("td");
      const actions = el("div", "ifc-actions");
      const btnSwitch = el("button", h.is_active ? "btn2" : "btn", h.is_active ? "Aktiv" : "Wechseln");
      btnSwitch.disabled = h.is_active || !!h.locked_port;
      btnSwitch.onclick = () => doSwitch(h);
      actions.appendChild(btnSwitch);

      const btnRename = el("button", "btn2", "Umbenennen");
      btnRename.disabled = !!h.locked_port;
      btnRename.onclick = () => openRenameModal(h);
      actions.appendChild(btnRename);

      const btnClone = el("button", "btn2", "Clonen");
      btnClone.onclick = () => openCloneModal(h);
      actions.appendChild(btnClone);

      const btnDelete = el("button", "btn2 btn-danger-outline", "Löschen");
      btnDelete.disabled = h.is_active || h.is_original || !!h.locked_port;
      if(h.is_original) btnDelete.title = "Das Original-Home ist vor dem Löschen geschützt.";
      else if(h.is_active) btnDelete.title = "Aktives Home kann nicht gelöscht werden – bitte zuerst wechseln.";
      else if(h.locked_port) btnDelete.title = "Läuft aktuell auf Port " + h.locked_port;
      btnDelete.onclick = () => openDeleteModal(h);
      actions.appendChild(btnDelete);

      actTd.appendChild(actions);
      tr.appendChild(actTd);
      tbody.appendChild(tr);
    });
    tbl.appendChild(tbody);
    tableWrap.appendChild(tbl);
  }

  async function doSwitch(h){
    showStatus("");
    await withBusy(async () => {
      try{
        await api("/api/homes/switch", {id: h.id});
        window.location.reload();
      }catch(err){
        showStatus("Wechsel fehlgeschlagen: " + err.message, true);
      }
    }, "Wechsle in Home „" + h.display_name + "“ …");
  }

  function openRenameModal(h){
    clearDeleteTimer();
    modalBody.textContent = "";
    modalBody.appendChild(el("h2", "", "Home umbenennen: " + h.display_name));
    const errBox = el("div");
    modalBody.appendChild(errBox);

    const inpDisplay = textInput("hm-ren-display", h.display_name, "z. B. KAUF");
    const inpHouse = textInput("hm-ren-house", h.house_name, "Hausname in house.json");
    const inpId = textInput("hm-ren-id", h.id, "z. B. mein-haus");
    if(h.is_original) inpId.disabled = true;

    modalBody.appendChild(fieldRow("Anzeigename (Badge)", inpDisplay));
    modalBody.appendChild(fieldRow("Hausname (optional)", inpHouse));
    modalBody.appendChild(fieldRow("Ordner-ID (Slug)", inpId,
      h.is_original ? "Der Ordnername von 'original' ist geschützt." : "Kleinbuchstaben, Ziffern und Bindestrich"));

    const btns = el("div", "ifc-modal-btns");
    const btnOk = el("button", "btn", "Speichern");
    const btnCancel = el("button", "btn2", "Abbrechen");
    btnCancel.onclick = () => modal.close();
    btnOk.onclick = async () => {
      errBox.textContent = "";
      btnOk.disabled = true;
      try{
        const res = await api("/api/homes/rename", {
          id: h.id,
          new_id: h.is_original ? h.id : inpId.value.trim(),
          display_name: inpDisplay.value.trim(),
          house_name: inpHouse.value.trim()
        });
        modal.close();
        if(h.is_active){
          window.location.reload();
          return;
        }
        state = res.homes;
        renderTable();
        showStatus("Home wurde umbenannt.", false);
      }catch(err){
        errBox.appendChild(el("p", "bad", err.message));
        btnOk.disabled = false;
      }
    };
    btns.appendChild(btnOk);
    btns.appendChild(btnCancel);
    modalBody.appendChild(btns);
    modal.showModal();
  }

  function openCloneModal(h){
    clearDeleteTimer();
    modalBody.textContent = "";
    modalBody.appendChild(el("h2", "", "Home clonen: " + h.display_name));
    modalBody.appendChild(el("p", "note", "Erstellt eine vollständige Kopie von „" + h.id + "“ (Hausdaten + Katalog)."));
    const errBox = el("div");
    modalBody.appendChild(errBox);

    const inpDisplay = textInput("hm-cl-display", h.display_name + " Kopie", "Anzeigename für den Klon");
    const inpId = textInput("hm-cl-id", slugify(h.id + "-kopie"), "z. B. kauf-variante");
    let idTouched = false;
    inpId.addEventListener("input", () => { idTouched = true; });
    inpDisplay.addEventListener("input", () => { if(!idTouched) inpId.value = slugify(inpDisplay.value); });
    const inpHouse = textInput("hm-cl-house", h.house_name, "Optional neuer Hausname");
    const sw = checkboxRow("hm-cl-switch", "Direkt in das geklonte Home wechseln", true);

    modalBody.appendChild(fieldRow("Neuer Anzeigename", inpDisplay));
    modalBody.appendChild(fieldRow("Neue Ordner-ID (Slug)", inpId, "Kleinbuchstaben, Ziffern und Bindestrich"));
    modalBody.appendChild(fieldRow("Hausname (optional)", inpHouse));
    modalBody.appendChild(sw.row);

    const btns = el("div", "ifc-modal-btns");
    const btnOk = el("button", "btn", "Home clonen");
    const btnCancel = el("button", "btn2", "Abbrechen");
    btnCancel.onclick = () => modal.close();
    btnOk.onclick = async () => {
      errBox.textContent = "";
      btnOk.disabled = true;
      btnOk.textContent = "Clone läuft …";
      try{
        const res = await api("/api/homes/clone", {
          source_id: h.id,
          target_id: inpId.value.trim(),
          display_name: inpDisplay.value.trim(),
          house_name: inpHouse.value.trim(),
          switch: sw.cb.checked
        });
        modal.close();
        if(res.switched){
          window.location.reload();
          return;
        }
        state = res.homes;
        renderTable();
        showStatus("Home „" + inpDisplay.value.trim() + "“ wurde geklont.", false);
      }catch(err){
        errBox.appendChild(el("p", "bad", err.message));
        btnOk.disabled = false;
        btnOk.textContent = "Home clonen";
      }
    };
    btns.appendChild(btnOk);
    btns.appendChild(btnCancel);
    modalBody.appendChild(btns);
    modal.showModal();
  }

  function openCreateModal(){
    clearDeleteTimer();
    modalBody.textContent = "";
    modalBody.appendChild(el("h2", "", "Neues Home anlegen"));
    modalBody.appendChild(el("p", "note", "Legt ein sofort gültiges Grundmodell mit Bodenplatte, Außenwänden und Katalog an."));
    const errBox = el("div");
    modalBody.appendChild(errBox);

    const inpDisplay = textInput("hm-cr-display", "", "z. B. Neubau 2026");
    const inpId = textInput("hm-cr-id", "", "z. B. neubau-2026");
    let idTouched = false;
    inpId.addEventListener("input", () => { idTouched = true; });
    inpDisplay.addEventListener("input", () => { if(!idTouched) inpId.value = slugify(inpDisplay.value); });

    const inpHouse = textInput("hm-cr-house", "", "z. B. Einfamilienhaus Musterstraße 1");
    const inpDesc = textInput("hm-cr-desc", "", "Optionale Kurzbeschreibung");
    const inpW = numInput("hm-cr-width", 10.0, 2, 100, 0.1);
    const inpD = numInput("hm-cr-depth", 8.0, 2, 100, 0.1);
    const inpEg = numInput("hm-cr-eg", 2.7, 1.8, 10, 0.05);

    const cbOg = checkboxRow("hm-cr-has-og", "Obergeschoss anlegen", false);
    const inpOg = numInput("hm-cr-og", 2.5, 1.8, 10, 0.05);
    const ogRow = fieldRow("Obergeschoss-Höhe (m)", inpOg);
    ogRow.style.display = "none";
    cbOg.cb.addEventListener("change", () => { ogRow.style.display = cbOg.cb.checked ? "" : "none"; });

    const cbKg = checkboxRow("hm-cr-has-kg", "Keller anlegen", false);
    const inpKg = numInput("hm-cr-kg", 2.3, 1.8, 10, 0.05);
    const kgRow = fieldRow("Keller-Höhe (m)", inpKg);
    kgRow.style.display = "none";
    cbKg.cb.addEventListener("change", () => { kgRow.style.display = cbKg.cb.checked ? "" : "none"; });

    const selCat = el("select");
    selCat.id = "hm-cr-cat";
    const optStd = el("option", "", "Standard-Katalog (ohne Dokumente & Fotos)");
    optStd.value = "standard";
    const optMin = el("option", "", "Minimal-Katalog (nur Schemas & Grundaufbauten)");
    optMin.value = "minimal";
    selCat.appendChild(optStd);
    selCat.appendChild(optMin);

    const sw = checkboxRow("hm-cr-switch", "Nach dem Anlegen direkt in das neue Home wechseln", true);

    modalBody.appendChild(fieldRow("Anzeigename (Badge) *", inpDisplay));
    modalBody.appendChild(fieldRow("Ordner-ID (Slug) *", inpId, "Kleinbuchstaben, Ziffern und Bindestrich"));
    modalBody.appendChild(fieldRow("Hausname", inpHouse, "Leer = Anzeigename"));
    modalBody.appendChild(fieldRow("Beschreibung", inpDesc));
    modalBody.appendChild(fieldRow("Außenmaß Breite X (m) *", inpW));
    modalBody.appendChild(fieldRow("Außenmaß Tiefe Y (m) *", inpD));
    modalBody.appendChild(fieldRow("Erdgeschoss-Höhe (m) *", inpEg));
    modalBody.appendChild(cbOg.row);
    modalBody.appendChild(ogRow);
    modalBody.appendChild(cbKg.row);
    modalBody.appendChild(kgRow);
    modalBody.appendChild(fieldRow("Katalog-Vorlage", selCat));
    modalBody.appendChild(sw.row);

    const btns = el("div", "ifc-modal-btns");
    const btnOk = el("button", "btn", "Neues Home anlegen");
    const btnCancel = el("button", "btn2", "Abbrechen");
    btnCancel.onclick = () => modal.close();
    btnOk.onclick = async () => {
      errBox.textContent = "";
      btnOk.disabled = true;
      btnOk.textContent = "Lege an …";
      try{
        const res = await api("/api/homes/create", {
          id: inpId.value.trim(),
          display_name: inpDisplay.value.trim(),
          house_name: inpHouse.value.trim(),
          description: inpDesc.value.trim(),
          width: parseFloat(inpW.value),
          depth: parseFloat(inpD.value),
          eg_height: parseFloat(inpEg.value),
          include_upper: cbOg.cb.checked,
          og_height: parseFloat(inpOg.value),
          include_basement: cbKg.cb.checked,
          kg_height: parseFloat(inpKg.value),
          catalog_mode: selCat.value,
          switch: sw.cb.checked
        });
        modal.close();
        if(res.switched){
          window.location.reload();
          return;
        }
        state = res.homes;
        renderTable();
        showStatus("Neues Home „" + inpDisplay.value.trim() + "“ wurde angelegt.", false);
      }catch(err){
        errBox.appendChild(el("p", "bad", err.message));
        btnOk.disabled = false;
        btnOk.textContent = "Neues Home anlegen";
      }
    };
    btns.appendChild(btnOk);
    btns.appendChild(btnCancel);
    modalBody.appendChild(btns);
    modal.showModal();
  }

  function openDeleteModal(h){
    clearDeleteTimer();
    modalBody.textContent = "";
    modalBody.appendChild(el("h2", "", "Home endgültig löschen?"));
    const warn = el("div", "bad");
    warn.appendChild(el("strong", "", "Achtung: Diese Aktion kann nicht rückgängig gemacht werden!"));
    const detail = el("p", "", "Das gesamte Verzeichnis einschließlich Hausdaten, Katalog und Fotos wird dauerhaft gelöscht.");
    warn.appendChild(detail);
    modalBody.appendChild(warn);

    const info = el("div", "homes-del-info");
    info.appendChild(el("p", "", "Anzeigename: " + h.display_name));
    const pId = el("p", "", "Ordner-ID: ");
    pId.appendChild(el("code", "", h.id));
    info.appendChild(pId);
    const pPath = el("p", "", "Pfad: ");
    pPath.appendChild(el("code", "", h.path));
    info.appendChild(pPath);
    info.appendChild(el("p", "", "Geschosse: " + (h.storey_count || 0)));
    modalBody.appendChild(info);

    const errBox = el("div");
    modalBody.appendChild(errBox);

    const TOTAL_SEC = 10;
    let remaining = TOTAL_SEC;
    const countWrap = el("div", "homes-countdown");
    const countText = el("div", "homes-countdown-text", "Sicherheits-Zeitschalter: Bestätigung in " + remaining + " s möglich …");
    const progOuter = el("div", "homes-progress");
    const progBar = el("div", "homes-progress-bar");
    progBar.style.width = "0%";
    progOuter.appendChild(progBar);
    countWrap.appendChild(countText);
    countWrap.appendChild(progOuter);
    modalBody.appendChild(countWrap);

    const btns = el("div", "ifc-modal-btns");
    const btnDel = el("button", "btn btn-danger", "Löschen in " + remaining + " s …");
    btnDel.disabled = true;
    const btnCancel = el("button", "btn2", "Abbrechen");
    btnCancel.onclick = () => modal.close();

    deleteTimer = setInterval(() => {
      remaining -= 1;
      const pct = Math.min(100, Math.round(((TOTAL_SEC - remaining) / TOTAL_SEC) * 100));
      progBar.style.width = pct + "%";
      if(remaining <= 0){
        clearDeleteTimer();
        countText.textContent = "Zeitschalter abgelaufen – Löschung kann jetzt bestätigt werden.";
        btnDel.textContent = "Endgültig löschen";
        btnDel.disabled = false;
      }else{
        countText.textContent = "Sicherheits-Zeitschalter: Bestätigung in " + remaining + " s möglich …";
        btnDel.textContent = "Löschen in " + remaining + " s …";
      }
    }, 1000);

    btnDel.onclick = async () => {
      if(remaining > 0) return;
      errBox.textContent = "";
      btnDel.disabled = true;
      btnDel.textContent = "Lösche …";
      try{
        const res = await api("/api/homes/delete", {id: h.id, confirm_id: h.id});
        modal.close();
        state = res.homes;
        renderTable();
        showStatus("Home „" + h.display_name + "“ (" + h.id + ") wurde gelöscht.", false);
      }catch(err){
        errBox.appendChild(el("p", "bad", err.message));
        btnDel.disabled = false;
        btnDel.textContent = "Endgültig löschen";
      }
    };

    btns.appendChild(btnDel);
    btns.appendChild(btnCancel);
    modalBody.appendChild(btns);
    modal.showModal();
  }

  document.getElementById("btn-home-create").onclick = openCreateModal;
  document.getElementById("btn-home-refresh").onclick = () => withBusy(async () => {
    try{
      state = await api("/api/homes/list", {});
      renderTable();
      showStatus("Homes-Liste aktualisiert.", false);
    }catch(err){
      showStatus("Aktualisierung fehlgeschlagen: " + err.message, true);
    }
  }, "Aktualisiere Liste …");

  renderTable();
})();
