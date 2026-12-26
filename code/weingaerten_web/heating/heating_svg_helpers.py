"""Shared SVG defs, badges, flow polylines, valve/topmeter symbols and expandable-box helpers."""
import logging
from typing import List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape

logger = logging.getLogger(__name__)

SVG_DEFS = """  <defs>
    <style>
      .title { font-size: 19px; font-weight: 700; fill: #0F172A; }
      .subtitle { font-size: 11.5px; fill: #475569; }
      .band-title { font-size: 13.5px; font-weight: 700; fill: #0F172A; }
      .box-title { font-size: 12px; font-weight: 700; fill: #0F172A; }
      .box-sub { font-size: 10px; fill: #334155; }
      .lbl { font-size: 10px; fill: #1E293B; }
      .lbl-b { font-size: 10.5px; font-weight: 700; fill: #0F172A; }
      .lbl-sm { font-size: 9.5px; fill: #475569; }
      .lbl-xs { font-size: 8.8px; fill: #64748B; }
      .vl-txt { font-size: 9px; font-weight: 700; fill: #B91C1C; }
      .rl-txt { font-size: 9px; font-weight: 700; fill: #1D4ED8; }
      .km-txt { font-size: 9.2px; font-weight: 700; fill: #15803D; }
      .hd-txt { font-size: 9px; font-weight: 700; fill: #B91C1C; }
      .nd-txt { font-size: 9px; font-weight: 700; fill: #0369A1; }
      .ww-txt { font-size: 9.5px; font-weight: 700; fill: #C2410C; }
      .kw-txt { font-size: 9.5px; font-weight: 700; fill: #0E7490; }
      .el-txt { font-size: 9.5px; font-weight: 700; fill: #334155; }
      .bus-txt { font-size: 9.2px; font-weight: 700; fill: #6D28D9; }
      .warn-txt { font-size: 9.5px; font-weight: 700; fill: #991B1B; }
      .red-white { font-size: 9.8px; font-weight: 700; fill: #FFFFFF; }
      .ok-txt { font-size: 9.5px; font-weight: 700; fill: #166534; }
      .plan-txt { font-size: 9.5px; font-weight: 700; fill: #92400E; }
      .pipe-vl { stroke: #DC2626; stroke-width: 3.1; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .pipe-rl { stroke: #2563EB; stroke-width: 3.1; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .pipe-vl-hk { stroke: #DC2626; stroke-width: 1.9; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .pipe-rl-hk { stroke: #2563EB; stroke-width: 1.9; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .pipe-km-hd { stroke: #EA580C; stroke-width: 3.1; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .pipe-km-liq { stroke: #D97706; stroke-width: 2.5; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .pipe-km-nd { stroke: #0284C7; stroke-width: 2.5; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .pipe-ww { stroke: #EA580C; stroke-width: 3; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .pipe-kw { stroke: #0891B2; stroke-width: 2.8; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .cable-el { stroke: #334155; stroke-width: 2.1; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .cable-bus { stroke: #7C3AED; stroke-width: 1.8; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .cable-red { stroke: #DC2626; stroke-width: 2.2; stroke-dasharray: 5 3; fill: none; stroke-linecap: round; stroke-linejoin: round; }
      .retrofit-box { fill: #DC2626; stroke: #7F1D1D; stroke-width: 2.2; }
      .badge-warn { fill: #FEE2E2; stroke: #DC2626; stroke-width: 1.05; }
      .badge-red { fill: #DC2626; stroke: #7F1D1D; stroke-width: 1.1; }
      .badge-ok { fill: #DCFCE7; stroke: #16A34A; stroke-width: 1.05; }
      .badge-plan { fill: #FEF3C7; stroke: #D97706; stroke-width: 1.05; }
      .dev-plan { fill: #FFFBEB; stroke: #B45309; stroke-width: 1.5; }
      .dev-ist { fill: #F0FDF4; stroke: #15803D; stroke-width: 1.5; }
      .room-box { fill: #FFFFFF; stroke: #94A3B8; stroke-width: 1.3; }
      .hz-nd-zone { fill: #EFF6FF; stroke: #38BDF8; stroke-width: 1.2; }
      .hz-hd-zone { fill: #FEF2F2; stroke: #F87171; stroke-width: 1.2; }
      .live-chip-bg { fill: #0F172A; fill-opacity: 0.92; rx: 4; }
      .live-chip-txt { font-size: 9.5px; font-weight: 700; fill: #F8FAFC; font-variant-numeric: tabular-nums; }
      .live-chip-lg { font-size: 13.5px; font-weight: 700; fill: #F8FAFC; font-variant-numeric: tabular-nums; }
      .hz-col-title { font-size: 16px; font-weight: 700; fill: #0F172A; }
      .hz-col-sub { font-size: 10.5px; fill: #475569; }
      .hz-node { cursor: pointer; }
      .hz-node:hover > rect.hz-exp-frame, .hz-node:hover > rect:first-of-type { stroke: #1C69D4 !important; stroke-width: 2.6 !important; }
      .hz-node.hz-sel > rect.hz-exp-frame, .hz-node.hz-sel > rect:first-of-type { stroke: #1C69D4 !important; stroke-width: 3.2 !important; filter: url(#hz-sel-glow); }
      .hz-exp[data-expanded="true"] .hz-col-body, .hz-exp[data-expanded="true"] .hz-col-stubs { display: none; }
      .hz-exp[data-expanded="false"] .hz-exp-body { display: none; }
      .hz-exp-btn { cursor: pointer; }
      .hz-exp-btn-bg { fill: #E2E8F0; stroke: #94A3B8; stroke-width: 1; }
      .hz-exp-btn:hover .hz-exp-btn-bg { fill: #1C69D4; stroke: #1C69D4; }
      .hz-exp-btn-ico { font-size: 11px; font-weight: 700; fill: #334155; pointer-events: none; }
      .hz-exp-btn:hover .hz-exp-btn-ico { fill: #FFFFFF; }
      .hz-pipe-off { opacity: 0.25 !important; stroke-dasharray: none !important; }
      .hz-pipe-flow { stroke-dasharray: 10 6; animation: hzDash 1.4s linear infinite; }
      .hz-pipe-flow-fast { stroke-dasharray: 10 6; animation: hzDash 0.7s linear infinite; }
      @keyframes hzDash { to { stroke-dashoffset: -32; } }
      @keyframes hzSpin { to { transform: rotate(360deg); } }
      @keyframes hzPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.55; } }
      .hz-spin { transform-box: fill-box; transform-origin: center; animation: hzSpin 2.6s linear infinite; }
      .hz-spin-fast { transform-box: fill-box; transform-origin: center; animation: hzSpin 1.1s linear infinite; }
      .hz-alarm-pulse { animation: hzPulse 0.9s ease-in-out infinite; }
    </style>
    <filter id="hz-sel-glow" x="-6%" y="-6%" width="112%" height="112%">
      <feDropShadow dx="0" dy="0" stdDeviation="4" flood-color="#1C69D4" flood-opacity="0.45"/>
    </filter>
    <linearGradient id="hz-tank-grad" x1="0" y1="0" x2="0" y2="1">
      <stop id="hz-tank-top" offset="0%" stop-color="#EA580C" stop-opacity="0.32"/>
      <stop id="hz-tank-mid" offset="52%" stop-color="#F59E0B" stop-opacity="0.22"/>
      <stop id="hz-tank-bot" offset="100%" stop-color="#38BDF8" stop-opacity="0.25"/>
    </linearGradient>
    <marker id="arr-vl" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#DC2626"/></marker>
    <marker id="arr-vl-sm" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4.2" markerHeight="4.2" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#DC2626"/></marker>
    <marker id="arr-rl" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#2563EB"/></marker>
    <marker id="arr-rl-sm" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4.2" markerHeight="4.2" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#2563EB"/></marker>
    <marker id="arr-km-hd" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#EA580C"/></marker>
    <marker id="arr-kml" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#D97706"/></marker>
    <marker id="arr-km-nd" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4.5" markerHeight="4.5" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#0284C7"/></marker>
    <marker id="arr-ww" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#EA580C"/></marker>
    <marker id="arr-kw" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#0891B2"/></marker>
    <marker id="arr-el" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4.6" markerHeight="4.6" orient="auto"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#334155"/></marker>
    <marker id="arr-bus" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4.5" markerHeight="4.5" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#7C3AED"/></marker>
  </defs>"""


class HeatingSvgHelpers:
    """Reusable SVG primitives for badges, pipes, valves, topmeters, chips and expand buttons."""

    @staticmethod
    def defs() -> str:
        """Return the SVG `<defs>` block with styles, gradients, animations and markers."""
        return SVG_DEFS

    @staticmethod
    def exp_btn(x: float, y: float, exp_id: str, icon: str = "▾") -> str:
        """Render a clickable expand/collapse corner toggle button for an SVG box."""
        return (
            '<g class="hz-exp-btn" data-exp-toggle="%s">'
            '<rect x="%.1f" y="%.1f" width="20" height="18" rx="4" class="hz-exp-btn-bg"/>'
            '<text x="%.1f" y="%.1f" text-anchor="middle" class="hz-exp-btn-ico">%s</text>'
            '</g>'
            % (escape(exp_id), x, y, x + 10.0, y + 13.0, icon)
        )

    @staticmethod
    def badge(x: float, y: float, w: float, text: str, kind: str = "warn",
              val_key: str = "") -> str:
        """Render a compact status badge rectangle with centered text."""
        cls_r = {"warn": "badge-warn", "ok": "badge-ok", "plan": "badge-plan", "red": "badge-red"}[kind]
        cls_t = {"warn": "warn-txt", "ok": "ok-txt", "plan": "plan-txt", "red": "red-white"}[kind]
        attr = ' data-val="%s"' % escape(val_key) if val_key else ""
        return (
            '<rect x="%.1f" y="%.1f" width="%.1f" height="18" rx="4" class="%s"/>'
            '<text x="%.1f" y="%.1f" text-anchor="middle" class="%s"%s>%s</text>'
            % (x, y, w, cls_r, x + w / 2.0, y + 12.5, cls_t, attr, escape(text))
        )

    @staticmethod
    def live_chip(x: float, y: float, w: float, val_key: str, initial: str,
                  large: bool = False) -> str:
        """Render a dark high-contrast live telemetry chip updated by `heizung_svg.js`."""
        h = 24 if large else 17
        dy = 16.5 if large else 12.0
        cls = "live-chip-lg" if large else "live-chip-txt"
        return (
            '<g class="hz-chip" data-chip="%s">'
            '<rect x="%.1f" y="%.1f" width="%.1f" height="%d" rx="4" class="live-chip-bg"/>'
            '<text x="%.1f" y="%.1f" text-anchor="middle" class="%s" data-val="%s">%s</text>'
            '</g>'
            % (escape(val_key), x, y, w, h, x + w / 2.0, y + dy, cls, escape(val_key), escape(initial))
        )

    @staticmethod
    def flow_pts(pts: Sequence[Tuple[float, float]], cls: str, marker: str,
                 arrow_segs: Optional[Sequence[int]] = None, pipe_group: str = "") -> str:
        """Render an orthogonal polyline with mid-segment directional arrow markers."""
        d = "M " + " L ".join("%.1f,%.1f" % (x, y) for x, y in pts)
        p_attr = ' data-pipe="%s"' % escape(pipe_group) if pipe_group else ""
        out: List[str] = ['<path d="%s" class="%s"%s/>' % (d, cls, p_attr)]
        segs = []
        for idx in range(len(pts) - 1):
            x1, y1 = pts[idx]
            x2, y2 = pts[idx + 1]
            length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
            segs.append((idx, length, x1, y1, x2, y2))
        chosen = [s for s in segs if s[0] in arrow_segs] if arrow_segs is not None else [max(segs, key=lambda s: s[1])]
        for _, length, x1, y1, x2, y2 in chosen:
            if length < 16:
                continue
            sx, sy = x1 + (x2 - x1) * 0.44, y1 + (y2 - y1) * 0.44
            mx, my = x1 + (x2 - x1) * 0.56, y1 + (y2 - y1) * 0.56
            out.append(
                '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="%s" marker-end="url(#%s)"%s/>'
                % (sx, sy, mx, my, cls, marker, p_attr)
            )
        return "\n  ".join(out)

    @staticmethod
    def valve_icon(cx: float, cy: float, label: str, valve_key: str, node_id: str,
                   is_top: bool = True) -> str:
        """Render a clickable actuator valve symbol with live opening percentage readout."""
        dy_stem = -9 if is_top else 9
        y_cap = cy - 18 if is_top else cy + 9
        y_txt = cy - 11 if is_top else cy + 16
        y_pct = cy - 22 if is_top else cy + 27
        return (
            '<g class="hz-node" data-node="%s" data-valve="%s">'
            '<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="#DBEAFE" stroke="#1D4ED8" stroke-width="1.2"/>'
            '<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="#DBEAFE" stroke="#1D4ED8" stroke-width="1.2"/>'
            '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#1E3A8A" stroke-width="1.3"/>'
            '<rect x="%.1f" y="%.1f" width="16" height="10" rx="2" fill="#FFFFFF" stroke="#1E3A8A" stroke-width="1.2" data-valve-box="%s"/>'
            '<text x="%.1f" y="%.1f" text-anchor="middle" font-size="7.5" font-weight="700" fill="#1E3A8A">%s</text>'
            '<text x="%.1f" y="%.1f" text-anchor="middle" font-size="7.2" font-weight="700" fill="#0F172A" data-val="pct_%s">80%%</text>'
            '</g>'
            % (
                escape(node_id), escape(valve_key),
                cx - 7, cy - 5, cx, cy, cx - 7, cy + 5,
                cx + 7, cy - 5, cx, cy, cx + 7, cy + 5,
                cx, cy, cx, cy + dy_stem,
                cx - 8, y_cap, escape(valve_key),
                cx, y_txt, escape(label),
                cx, y_pct, escape(valve_key),
            )
        )

    @staticmethod
    def topmeter_icon(cx: float, cy: float, label: str, valve_key: str, node_id: str) -> str:
        """Render a clickable topmeter flow indicator with live float bar and `l/min` value."""
        return (
            '<g class="hz-node" data-node="%s">'
            '<rect x="%.1f" y="%.1f" width="10" height="18" rx="2" fill="#FFFFFF" stroke="#DC2626" stroke-width="1.2"/>'
            '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#DC2626" stroke-width="2.2" data-tm-bar="%s"/>'
            '<text x="%.1f" y="%.1f" text-anchor="middle" font-size="7.5" font-weight="700" fill="#991B1B">%s</text>'
            '<text x="%.1f" y="%.1f" text-anchor="middle" font-size="7" font-weight="700" fill="#B91C1C" data-val="flow_%s">1.0</text>'
            '</g>'
            % (
                escape(node_id),
                cx - 5, cy - 9,
                cx - 3, cy, cx + 3, cy, escape(valve_key),
                cx, cy - 12, escape(label),
                cx, cy + 18, escape(valve_key),
            )
        )

    @staticmethod
    def fbh_coil(x: float, y: float, w: float, h: float, pattern: str = "spiral") -> str:
        """Render a compact spiral or meander underfloor heating loop glyph."""
        cx = x + w / 2.0
        if pattern == "spiral":
            return (
                '<path d="M %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f" '
                'stroke="#DC2626" stroke-width="1.8" fill="none" stroke-linecap="round"/>'
                '<path d="M %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f" '
                'stroke="#2563EB" stroke-width="1.8" fill="none" stroke-linecap="round"/>'
                % (
                    x + 10, y + h - 4, x + 10, y + 6, x + w - 10, y + 6, x + w - 10, y + h - 10,
                    x + 20, y + h - 10, x + 20, y + 13, x + w - 20, y + 13, x + w - 20, y + h - 17, cx, y + h - 17,
                    cx, y + h - 17, cx, y + 20, x + w - 28, y + 20, x + w - 28, y + h - 4,
                )
            )
        return (
            '<path d="M %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f" '
            'stroke="#DC2626" stroke-width="1.8" fill="none" stroke-linecap="round"/>'
            '<path d="M %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f L %.1f,%.1f" '
            'stroke="#2563EB" stroke-width="1.8" fill="none" stroke-linecap="round"/>'
            % (
                x + 10, y + h - 4, x + 10, y + 7, x + 25, y + 7, x + 25, y + h - 10,
                x + 42, y + h - 10, x + 42, y + 7, cx, y + 7,
                cx, y + 7, cx, y + h - 10, x + w - 25, y + h - 10, x + w - 25, y + 7,
                x + w - 10, y + 7, x + w - 10, y + h - 4,
            )
        )
