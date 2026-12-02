// IFC4 Export, Upload, zentrale Versionsliste, Import-Vorschau und Vollständigkeitsprüfung für /ifc
(function(){
  const data = JSON.parse(document.getElementById("ifcdata").textContent || "{}");
  let versions = data.versions || [];
  let active = data.active_instance || {};
  let currentFilter = "all";

  const statusBox = document.getElementById("ifc-status");
  const busyBox = document.getElementById("ifc-busy");
  const filterBar = document.getElementById("ifc-filters");
  const tableWrap = document.getElementById("ifc-table-wrap");
  const checkBox = document.getElementById("ifc-check-box");
  const modal = document.getElementById("ifc-modal");
  const modalBody = document.getElementById("ifc-modal-body");
  let isBusy = false;
  let busyMessage = "";

  function applyBusyState(){
    const selectors = ["#btn-export", "#btn-upload", "#ifc-filters button", "#ifc-table-wrap button", "#ifc-modal button"];
    selectors.forEach(sel => {
      document.querySelectorAll(sel).forEach(btn => { btn.disabled = isBusy; });
    });
    document.querySelectorAll("#ifc-table-wrap a.btn2").forEach(lnk => {
      lnk.classList.toggle("is-disabled", isBusy);
      if(isBusy) lnk.setAttribute("aria-disabled", "true");
      else lnk.removeAttribute("aria-disabled");
    });
    if(busyBox){
      if(isBusy){
        busyBox.textContent = busyMessage || "in Bearbeitung..";
        busyBox.style.display = "block";
      }else{
        busyBox.style.display = "none";
        busyBox.textContent = "";
      }
    }
  }

  async function withBusy(fn, msg){
    if(isBusy) return;
    isBusy = true;
    busyMessage = msg || "in Bearbeitung..";
    applyBusyState();
    try{
      return await fn();
    }finally{
      isBusy = false;
      busyMessage = "";
      applyBusyState();
    }
  }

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

  function formatBytes(bytes){
    if(!bytes) return "0 B";
    if(bytes >= 1048576) return (bytes / 1048576).toFixed(2).replace(".", ",") + " MB";
    if(bytes >= 1024) return (bytes / 1024).toFixed(1).replace(".", ",") + " KB";
    return bytes + " B";
  }

  function badgeClass(entry){
    if(entry.kind === "backup") return "pill ifc-badge-backup";
    if(entry.source_label === "Original") return "pill ifc-badge-orig";
    if(entry.source_label === "Trainingshaus") return "pill ifc-badge-train";
    return "pill ifc-badge-up";
  }

  function renderFilters(){
    filterBar.textContent = "";
    const opts = [["all", "Alle"], ["Original", "Original"], ["Trainingshaus", "Trainingshaus"],
                  ["Upload", "Upload"], ["backup", "Backups"]];
    opts.forEach(([key, label]) => {
      const btn = el("button", key === currentFilter ? "btn" : "btn2", label);
      btn.onclick = () => { currentFilter = key; renderFilters(); renderTable(); };
      filterBar.appendChild(btn);
    });
  }

  function filteredVersions(){
    if(currentFilter === "all") return versions;
    if(currentFilter === "backup") return versions.filter(v => v.kind === "backup");
    return versions.filter(v => v.source_label === currentFilter && v.kind !== "backup");
  }

  function countsSummary(v){
    const c = v.counts || {};
    if(!Object.keys(c).length) return (v.entity_count || 0) + " STEP-Entitäten";
    return (c.storeys || 0) + " Gesch., " + (c.walls || 0) + " Wände, " +
           (c.openings || 0) + " Öffn., " + (c.rooms || 0) + " Räume";
  }

  function renderTable(){
    tableWrap.textContent = "";
    const list = filteredVersions();
    if(!list.length){
      tableWrap.appendChild(el("p", "note", "Keine IFC-Versionen für diesen Filter vorhanden."));
      return;
    }
    const table = el("table");
    const thead = el("thead");
    const hr = el("tr");
    ["Version", "Quelle", "Name & Notiz", "Haus / Umfang", "Zeitstempel", "Größe / SHA-256", "Aktionen"].forEach(h => hr.appendChild(el("th", "", h)));
    thead.appendChild(hr);
    table.appendChild(thead);
    const tbody = el("tbody");
    list.forEach(v => {
      const tr = el("tr");
      const vCell = el("td");
      vCell.appendChild(el("strong", "", v.version || ""));
      vCell.appendChild(el("div", "note", v.catalog_scope === "full" ? "Vollkatalog" : v.catalog_scope));
      tr.appendChild(vCell);

      const sCell = el("td");
      const srcText = v.kind === "backup" ? ("Backup (" + v.source_label + ")") : v.source_label;
      sCell.appendChild(el("span", badgeClass(v), srcText));
      tr.appendChild(sCell);

      const nCell = el("td");
      nCell.appendChild(el("div", "", v.name || v.id));
      if(v.note) nCell.appendChild(el("small", "note", v.note));
      tr.appendChild(nCell);

      const uCell = el("td");
      uCell.appendChild(el("div", "", v.source_house_name || v.source_house_id || "–"));
      uCell.appendChild(el("small", "note", countsSummary(v)));
      tr.appendChild(uCell);

      tr.appendChild(el("td", "", (v.created_at || "").replace("T", " ")));

      const fCell = el("td");
      fCell.appendChild(el("div", "", formatBytes(v.size_bytes)));
      fCell.appendChild(el("code", "", (v.sha256 || "").slice(0, 12) + "…"));
      tr.appendChild(fCell);

      const act = el("td", "ifc-actions");
      const bImp = el("button", "btn", "In aktive Instanz importieren");
      bImp.onclick = () => withBusy(() => openPreview(v.id), "in Bearbeitung.. (Import-Vorschau wird erstellt)");
      const bChk = el("button", "btn2", "Vollständigkeit prüfen");
      bChk.onclick = () => withBusy(() => runCheck(v.id, v.name), "in Bearbeitung.. (Vollständigkeit wird geprüft)");
      const bDl = el("a", "btn2", "Download");
      bDl.href = "/api/ifc/download/" + encodeURIComponent(v.id);
      const bDel = el("button", "btn2", "Löschen");
      bDel.onclick = () => deleteVersion(v.id);
      [bImp, bChk, bDl, bDel].forEach(b => act.appendChild(b));
      tr.appendChild(act);
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    tableWrap.appendChild(table);
    if(isBusy) applyBusyState();
  }

  async function refreshList(){
    const res = await api("/api/ifc/list", {});
    versions = res.versions || [];
    active = res.active_instance || active;
    renderTable();
  }

  async function openPreview(versionId){
    try{
      showStatus("Berechne Dry-Run-Vorschau…", false);
      const p = await api("/api/ifc/preview", {id: versionId});
      showStatus("", false);
      modalBody.textContent = "";
      modalBody.appendChild(el("h2", "", "Import-Vorschau (" + (active.display_name || active.label) + ")"));
      modalBody.appendChild(el("p", "", "Modus: " + (p.mode === "weingaerten_lossless" ? "Verlustfreier Weingärten-Roundtrip" : "Best-Effort Fremd-IFC4")));
      modalBody.appendChild(el("p", "", "Quellhaus: " + (p.source_house.name || p.source_house.id) +
        " | Katalog neu: " + p.catalog_additions + ", aktualisiert: " + p.catalog_updates +
        " | Validierung: " + (p.validation.ok ? "OK (0 Fehler)" : p.validation.error_count + " Fehler")));
      if(p.warnings && p.warnings.length){
        const ul = el("ul");
        p.warnings.forEach(w => ul.appendChild(el("li", "", w)));
        modalBody.appendChild(ul);
      }
      const nameRow = el("div", "kf");
      const nameLbl = el("label", "", "Angezeigter Instanzname (Header)");
      nameLbl.htmlFor = "imp-display-name";
      const nameInput = el("input");
      nameInput.type = "text";
      nameInput.id = "imp-display-name";
      nameInput.value = active.display_name || active.default_display_name || "";
      nameInput.placeholder = "Standard: " + (active.default_display_name || active.label || "");
      nameRow.appendChild(nameLbl);
      nameRow.appendChild(nameInput);
      modalBody.appendChild(nameRow);
      const mkChk = (id, text, checked) => {
        const lbl = el("label", "ifc-chk");
        const cb = el("input"); cb.type = "checkbox"; cb.id = id; cb.checked = checked;
        lbl.appendChild(cb); lbl.appendChild(document.createTextNode(" " + text));
        modalBody.appendChild(lbl);
        return cb;
      };
      const cbBak = mkChk("imp-bak", "Vorher automatisches Backup der aktiven Instanz anlegen", true);
      const cbCat = mkChk("imp-cat", "Bestehende Katalog-Elemente bei Abweichung aktualisieren", true);
      let cbOrig = null;
      if(active.is_original){
        cbOrig = mkChk("imp-orig", "BESTÄTIGUNG: Ich überschreibe bewusst das Originalhaus (" + active.home + ")", false);
      }
      const btns = el("div", "ifc-modal-btns");
      const okBtn = el("button", "btn", "Jetzt in " + (active.display_name || active.label) + " importieren");
      okBtn.onclick = () => withBusy(async () => {
        if(cbOrig && !cbOrig.checked){
          alert("Bitte bestätige zuerst das Überschreiben des Originalhauses.");
          return;
        }
        try{
          const res = await api("/api/ifc/import", {
            id: versionId,
            create_backup: cbBak.checked,
            overwrite_catalog: cbCat.checked,
            confirm_original: cbOrig ? cbOrig.checked : false,
            display_name: nameInput.value.trim()
          });
          modal.close();
          if(res.active_instance){
            active = res.active_instance;
            const hdrInst = document.querySelector("header .hdr-inst");
            if(hdrInst) hdrInst.textContent = active.display_name || active.label;
            const bannerStrong = document.querySelector("#ifc-active-banner strong");
            if(bannerStrong) bannerStrong.textContent = "Aktive Instanz: " + (active.display_name || active.label);
            document.title = "IFC4 Export & Import \u2013 " + (active.display_name || active.label) + " \u2013 Digital Twin 4 Private Homes";
          }
          showStatus("Import erfolgreich (" + res.written_files + " Dateien geschrieben). Aktive Instanz aktualisiert.", false);
          await refreshList();
        }catch(err){
          alert("Import fehlgeschlagen: " + err.message);
        }
      }, "in Bearbeitung.. (Import läuft)");
      const cancelBtn = el("button", "btn2", "Abbrechen");
      cancelBtn.onclick = () => modal.close();
      btns.appendChild(okBtn); btns.appendChild(cancelBtn);
      modalBody.appendChild(btns);
      modal.showModal();
    }catch(err){
      showStatus("Vorschau fehlgeschlagen: " + err.message, true);
    }
  }

  async function runCheck(versionId, title){
    try{
      showStatus("Führe Sandbox-Vollständigkeitsprüfung aus…", false);
      const r = await api("/api/ifc/check", {id: versionId});
      showStatus("", false);
      checkBox.style.display = "block";
      checkBox.textContent = "";
      checkBox.appendChild(el("h2", "", "Vollständigkeitsprüfung: " + (title || versionId)));
      checkBox.appendChild(el("p", r.ok ? "ok" : "bad",
        "Ergebnis: " + r.score_pct + " % (" + r.summary.passed + " / " + r.summary.total + " Prüfungen bestanden)"));
      const tbl = el("table");
      const thr = el("tr");
      ["Kategorie", "Prüfung", "Referenz (" + active.label + ")", "IFC-Import", "Status"].forEach(h => thr.appendChild(el("th", "", h)));
      const thead = el("thead"); thead.appendChild(thr); tbl.appendChild(thead);
      const tbody = el("tbody");
      (r.checks || []).forEach(c => {
        const tr = el("tr");
        tr.appendChild(el("td", "", c.category));
        tr.appendChild(el("td", "", c.name));
        tr.appendChild(el("td", "", JSON.stringify(c.expected)));
        tr.appendChild(el("td", "", JSON.stringify(c.actual)));
        tr.appendChild(el("td", c.ok ? "" : "bad", c.ok ? "OK" : "ABWEICHUNG"));
        tbody.appendChild(tr);
      });
      tbl.appendChild(tbody);
      checkBox.appendChild(tbl);
    }catch(err){
      showStatus("Prüfung fehlgeschlagen: " + err.message, true);
    }
  }

  async function deleteVersion(versionId){
    if(isBusy) return;
    if(!confirm("Version " + versionId + " wirklich löschen?")) return;
    await withBusy(async () => {
      try{
        await api("/api/ifc/delete", {id: versionId});
        showStatus("Version gelöscht.", false);
        await refreshList();
      }catch(err){
        showStatus("Löschen fehlgeschlagen: " + err.message, true);
      }
    }, "in Bearbeitung.. (Version wird gelöscht)");
  }

  document.getElementById("btn-export").onclick = () => withBusy(async () => {
    try{
      const res = await api("/api/ifc/export", {
        name: document.getElementById("exp-name").value,
        note: document.getElementById("exp-note").value,
        catalog_scope: document.getElementById("exp-scope").value
      });
      showStatus("Export gespeichert: " + res.version.version + " (" + res.version.entity_count + " Entitäten).", false);
      await refreshList();
    }catch(err){
      showStatus("Export fehlgeschlagen: " + err.message, true);
    }
  }, "in Bearbeitung.. (Export läuft)");

  document.getElementById("btn-upload").onclick = () => {
    if(isBusy) return;
    const fileInput = document.getElementById("up-file");
    const file = fileInput.files && fileInput.files[0];
    if(!file){ showStatus("Bitte zuerst eine .ifc-Datei auswählen.", true); return; }
    withBusy(() => new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = async () => {
        try{
          const res = await api("/api/ifc/upload", {
            filename: file.name,
            content: String(reader.result || ""),
            name: document.getElementById("up-name").value,
            note: document.getElementById("up-note").value
          });
          showStatus("Hochgeladen: " + res.version.version + ".", false);
          await refreshList();
        }catch(err){
          showStatus("Upload fehlgeschlagen: " + err.message, true);
        }finally{
          resolve();
        }
      };
      reader.onerror = () => {
        showStatus("Datei konnte nicht gelesen werden.", true);
        resolve();
      };
      reader.readAsText(file, "utf-8");
    }), "in Bearbeitung.. (Upload läuft)");
  };

  renderFilters();
  renderTable();
})();
