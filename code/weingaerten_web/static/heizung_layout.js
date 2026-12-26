"use strict";
/* Responsive HD layout, zoom slider, drawer splitter and auto-expanding/collapsing SVG boxes. */
(function (root) {
  var SVG_W = 1960;
  var SVG_H = 1666;

  function setBoxExpanded(box, expanded) {
    box.setAttribute("data-expanded", expanded ? "true" : "false");
    var frame = box.querySelector(".hz-exp-frame");
    if (frame) {
      var yVal = box.getAttribute(expanded ? "data-y-exp" : "data-y-col");
      var hVal = box.getAttribute(expanded ? "data-h-exp" : "data-h-col");
      if (yVal) frame.setAttribute("y", yVal);
      if (hVal) frame.setAttribute("height", hVal);
    }
  }

  function init(opts) {
    var svg = opts.svg;
    var pane = opts.pane;
    var split = document.getElementById("hz-split");
    var vsplit = document.getElementById("hz-vsplit");
    var drawer = document.getElementById("hz-drawer");
    var slider = document.getElementById("hz-zoom");
    var zoomVal = document.getElementById("hz-zoom-val");
    var detailSel = document.getElementById("hz-detail");
    var drawerToggle = document.getElementById("hz-drawer-toggle");

    var state = {
      zoom: 0.6,
      fitMode: "fit", // "fit" (entire diagram in HD viewport), "width", or "manual"
      detailMode: "auto", // "auto", "all", "none"
      boxOverrides: {},
      foldOverrides: {},
    };

    function syncBoxes() {
      if (!svg) return;
      // Thresholds: < 42% -> Tier 1 (all foldable boxes compact on small HD), 42..78% -> Tier 2 (WP Kältekreis & HKVs open, rooms compact), >= 78% -> Tier 3 (all open)
      var autoTier = state.zoom >= 0.78 ? 3 : (state.zoom >= 0.42 ? 2 : 1);
      svg.querySelectorAll(".hz-exp").forEach(function (box) {
        var id = box.getAttribute("data-exp-id");
        var tier = Number(box.getAttribute("data-exp-tier") || 2);
        var expanded;
        if (state.detailMode === "all") expanded = true;
        else if (state.detailMode === "none") expanded = false;
        else if (id && Object.prototype.hasOwnProperty.call(state.boxOverrides, id)) expanded = state.boxOverrides[id];
        else expanded = tier <= autoTier;
        setBoxExpanded(box, expanded);
      });
    }

    function applyZoom(scale, mode) {
      if (mode) state.fitMode = mode;
      state.zoom = Math.max(0.25, Math.min(1.6, scale));
      if (svg) {
        svg.style.width = Math.round(SVG_W * state.zoom) + "px";
        svg.style.height = Math.round(SVG_H * state.zoom) + "px";
      }
      var pct = Math.round(state.zoom * 100);
      if (slider) slider.value = String(pct);
      if (zoomVal) zoomVal.textContent = pct + " %";
      syncBoxes();
    }

    function fitEntire() {
      if (!pane) return;
      var availW = Math.max(260, pane.clientWidth - 16);
      var availH = Math.max(240, pane.clientHeight - 16);
      applyZoom(Math.min(1.0, availW / SVG_W, availH / SVG_H), "fit");
    }

    function fitWidth() {
      if (!pane) return;
      var availW = Math.max(260, pane.clientWidth - 20);
      applyZoom(Math.min(1.2, availW / SVG_W), "width");
    }

    function setFoldCollapsed(section, collapsed) {
      section.classList.toggle("is-collapsed", collapsed);
      var ico = section.querySelector(".hz-fold-ico");
      if (ico) ico.textContent = collapsed ? "▸" : "▾";
    }

    function syncAutoFolds() {
      document.querySelectorAll(".hz-fold[data-fold-auto]").forEach(function (sec) {
        var id = sec.id;
        if (Object.prototype.hasOwnProperty.call(state.foldOverrides, id)) return;
        var limitH = Number(sec.getAttribute("data-fold-auto") || 860);
        setFoldCollapsed(sec, window.innerHeight < limitH);
      });
    }

    function onViewportResize() {
      syncAutoFolds();
      if (state.fitMode === "fit") fitEntire();
      else if (state.fitMode === "width") fitWidth();
      else syncBoxes();
    }

    if (slider) {
      slider.addEventListener("input", function () {
        applyZoom(Number(slider.value) / 100, "manual");
      });
    }
    var zIn = document.getElementById("hz-z-in");
    var zOut = document.getElementById("hz-z-out");
    var zFit = document.getElementById("hz-z-fit");
    var zWidth = document.getElementById("hz-z-width");
    if (zIn) zIn.addEventListener("click", function () { applyZoom(state.zoom * 1.15, "manual"); });
    if (zOut) zOut.addEventListener("click", function () { applyZoom(state.zoom / 1.15, "manual"); });
    if (zFit) zFit.addEventListener("click", fitEntire);
    if (zWidth) zWidth.addEventListener("click", fitWidth);

    if (detailSel) {
      detailSel.addEventListener("change", function () {
        state.detailMode = detailSel.value;
        state.boxOverrides = {};
        syncBoxes();
      });
    }

    if (drawerToggle && split) {
      drawerToggle.addEventListener("click", function () {
        var hidden = split.classList.toggle("drawer-hidden");
        drawerToggle.textContent = hidden ? "Panel ⇤" : "Panel ⇥";
        setTimeout(onViewportResize, 20);
      });
    }

    document.querySelectorAll("[data-fold-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-fold-toggle");
        var sec = document.getElementById(id);
        if (!sec) return;
        var next = !sec.classList.contains("is-collapsed");
        state.foldOverrides[id] = next;
        setFoldCollapsed(sec, next);
        setTimeout(onViewportResize, 20);
      });
    });

    if (svg) {
      svg.addEventListener("click", function (ev) {
        var btn = ev.target.closest(".hz-exp-btn");
        if (!btn) return;
        ev.stopPropagation();
        var id = btn.getAttribute("data-exp-toggle");
        var box = svg.querySelector('.hz-exp[data-exp-id="' + id + '"]');
        if (!box) return;
        var next = box.getAttribute("data-expanded") !== "true";
        state.detailMode = "auto";
        if (detailSel) detailSel.value = "auto";
        state.boxOverrides[id] = next;
        setBoxExpanded(box, next);
      }, true);
    }

    if (pane) {
      pane.addEventListener("wheel", function (ev) {
        if (!ev.ctrlKey) return;
        ev.preventDefault();
        applyZoom(state.zoom * (ev.deltaY < 0 ? 1.1 : 0.9), "manual");
      }, { passive: false });
    }

    if (vsplit && drawer) {
      vsplit.addEventListener("mousedown", function (ev) {
        ev.preventDefault();
        var startX = ev.clientX;
        var startW = drawer.offsetWidth;
        vsplit.classList.add("on");
        function onMove(mv) {
          var next = Math.max(250, Math.min(620, startW + (startX - mv.clientX)));
          drawer.style.width = next + "px";
          if (state.fitMode === "fit") fitEntire();
          else if (state.fitMode === "width") fitWidth();
        }
        function onUp() {
          vsplit.classList.remove("on");
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
        }
        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    }

    syncAutoFolds();
    fitEntire();
    window.addEventListener("resize", onViewportResize);

    return {
      fitEntire: fitEntire,
      fitWidth: fitWidth,
      applyZoom: applyZoom,
      syncBoxes: syncBoxes,
    };
  }

  root.HzLayout = { init: init };
})(window);
