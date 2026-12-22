// Smart Home catalog & TGA matching UI (used by smarthome.js on /katalog/smarthome).
window.SmartHomeCatalog = (() => {
  const esc = s => String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  function refLink(ref) {
    if (!ref) return '<span class="sh-badge sh-badge-miss">Fehlt</span>';
    const id = ref.split(":", 2)[1] || ref;
    const href = ref.startsWith("tga-component:")
      ? "/katalog/tga#" + encodeURIComponent(id)
      : "/katalog/materialien#" + encodeURIComponent(id);
    return '<a class="sh-badge sh-badge-ok" href="' + href + '" target="_blank" rel="noopener">' + esc(id) + "</a>";
  }

  function renderTable(container, deviceTypes, materials, handlers) {
    if (!deviceTypes || !deviceTypes.length) {
      container.innerHTML = '<p class="sh-empty">Noch keine Gerätetypen geladen. Klicke auf „Aktualisieren“, um die Bridge abzufragen.</p>';
      return;
    }
    const matOpts = materials.map(m =>
      '<option value="' + esc(m.ref) + '">' + esc(m.name) + "</option>"
    ).join("");
    const rows = deviceTypes.map(dt => {
      const complete = Boolean(dt.material_ref && dt.tga_ref);
      const needsMat = !dt.material_ref;
      const needsTga = !dt.tga_ref;
      const btnLabel = complete ? "Vorhanden"
        : (needsMat && needsTga ? "Material + TGA (3D) anlegen"
          : (needsTga ? "TGA (3D) anlegen" : "Material anlegen"));
      return '<tr data-tkey="' + esc(dt.type_key) + '">'
        + '<td><span class="sh-prov">' + esc(dt.provider.toUpperCase()) + "</span></td>"
        + "<td><strong>" + esc(dt.product_name || dt.model_id) + "</strong>"
        + '<div class="sh-muted">' + esc(dt.model_id || "-") + " · " + esc(dt.category) + "</div></td>"
        + "<td>" + esc(dt.count) + "×"
        + '<div class="sh-muted">' + esc((dt.device_names || []).slice(0, 3).join(", ")) + "</div></td>"
        + "<td>" + refLink(dt.material_ref)
        + '<div class="sh-mat-assign"><select class="sh-mat-sel" data-tkey="' + esc(dt.type_key) + '">'
        + '<option value="">Material zuordnen…</option>' + matOpts + "</select></div></td>"
        + "<td>" + refLink(dt.tga_ref) + "</td>"
        + '<td><button type="button" class="btn2 btn-sm sh-sync-one" data-tkey="' + esc(dt.type_key) + '"'
        + (complete ? " disabled" : "") + ">" + esc(btnLabel) + "</button></td>"
        + "</tr>";
    }).join("");
    container.innerHTML = '<table class="sh-tbl"><thead><tr>'
      + "<th>Provider</th><th>Gerätetyp / Modell-ID</th><th>Anzahl</th><th>Material</th><th>TGA (3D)</th><th>Aktion</th>"
      + "</tr></thead><tbody>" + rows + "</tbody></table>";
    container.querySelectorAll(".sh-mat-sel").forEach(sel => {
      const dt = deviceTypes.find(x => x.type_key === sel.dataset.tkey);
      if (dt && dt.material_ref) sel.value = dt.material_ref;
      sel.addEventListener("change", () => handlers.onLinkMaterial(sel.dataset.tkey, sel.value));
    });
    container.querySelectorAll(".sh-sync-one").forEach(btn => {
      btn.addEventListener("click", () => {
        const dt = deviceTypes.find(x => x.type_key === btn.dataset.tkey);
        if (dt) handlers.onSyncTypes([dt]);
      });
    });
  }

  return { renderTable, refLink };
})();
