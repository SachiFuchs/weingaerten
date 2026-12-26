"""Band 1 (Dachgeschoss / Naturbo wall heating) with expandable/collapsible SVG boxes."""
import logging
from typing import List, Tuple
from xml.sax.saxutils import escape

from .heating_svg_helpers import HeatingSvgHelpers

logger = logging.getLogger(__name__)

# Ordered right-to-left (4..1) so U-channels to DG rooms (1..4) nest without crossings.
DG_COLS = (166, 224, 282, 340)
DG_CIRCUIT_ORDER = (4, 3, 2, 1)


class HeatingSvgDg:
    """Builds the Dachgeschoss band with anchor-edge collapsible HKV and room boxes."""

    @classmethod
    def render(cls) -> str:
        """Return SVG markup for Band 1 (DG HKV, 3 room boxes, and individual HK1–4 pipes)."""
        h = HeatingSvgHelpers
        out: List[str] = [
            '  <rect x="28" y="88" width="1904" height="390" rx="10" fill="#FFFBF5" stroke="#D97706" stroke-width="1.4"/>',
            '  <rect x="28" y="88" width="1904" height="30" rx="10" fill="#FEF3C7"/>',
            '  <rect x="28" y="108" width="1904" height="10" fill="#FEF3C7"/>',
            '  <text x="44" y="108" class="band-title">DACHGESCHOSS (+2,70 m OKFF) · Heizkreis 1 (ungemischt) · Naturbo Lehm-Wandheizung (32 Platten · 21,0 m² · 1.823 W)</text>',
            '  ' + h.live_chip(1590, 94, 326, "hk1_summary", "VL 36,0 °C · RL 31,2 °C · 4,2 l/min · 1.380 W"),
            cls._dg_hkv(),
            cls._dg_schlafzimmer(),
            cls._dg_bad_and_treppe(),
            cls._dg_pipes(),
        ]
        logger.debug("Rendered DG SVG band with 4 expandable boxes")
        return "\n".join(out)

    @staticmethod
    def _dg_hkv() -> str:
        h = HeatingSvgHelpers
        out: List[str] = [
            '  <g class="hz-node hz-exp" data-node="wh-dg-hkv" data-exp-id="wh-dg-hkv" data-exp-tier="2" data-y-exp="132" data-h-exp="258" data-y-col="226" data-h-col="164" data-expanded="true">',
            '    <rect x="86" y="132" width="320" height="258" rx="8" class="dev-ist hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <text x="98" y="151" class="box-title">HKV DG (wh-dg-hkv) – 4× Stellventile</text>',
            '      ' + h.exp_btn(380, 137, "wh-dg-hkv", "▾"),
            '      <text x="98" y="165" class="box-sub">Kermi x-net 4-fach · Bad DG · 4× M30×1,5</text>',
            '      ' + h.badge(98, 172, 144, "Bau: 4 HK @ 2,2 bar ✓", "ok"),
            '      ' + h.badge(248, 172, 146, "Smart: HmIP-FALMOT", "plan"),
            '      <text x="98" y="205" class="ok-txt">• TGA: 10/10 Hydraulik-Ports connected ✓</text>',
            '      <text x="98" y="219" class="lbl-xs">• Klick auf V1–V4 oder HKV öffnet Steuerung</text>',
            '      <line x1="98" y1="227" x2="394" y2="227" stroke="#BBF7D0" stroke-width="1"/>',
            '      <text x="128" y="242" class="rl-txt">OBEN: Rücklauf (RL · 4× Stellventil V1–V4)</text>',
            '      <text x="128" y="318" class="vl-txt">UNTEN: Vorlauf (VL · 4× Topmeter T1–T4)</text>',
            '    </g>',
            '    <g class="hz-col-body">',
            '      <text x="98" y="245" class="hz-col-title">HKV DG · 4× V1–V4</text>',
            '      ' + h.exp_btn(380, 231, "wh-dg-hkv", "▸"),
            '    </g>',
            '    <rect x="128" y="268" width="260" height="14" rx="4" fill="#DBEAFE" stroke="#2563EB" stroke-width="1.6"/>',
            '    <rect x="128" y="338" width="260" height="14" rx="4" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.6"/>',
            '    <circle cx="128" cy="275" r="4.5" fill="#2563EB"/><text x="94" y="268" class="rl-txt">wprl</text>',
            '    <circle cx="128" cy="345" r="4.5" fill="#DC2626"/><text x="94" y="338" class="vl-txt">wpvl</text>',
            '  </g>',
        ]
        for cx, hk_num in zip(DG_COLS, DG_CIRCUIT_ORDER):
            node_id = "dg-hk0%d" % hk_num
            vkey = "dg_v%d" % hk_num
            out.append("  " + h.valve_icon(cx, 282, "V%d" % hk_num, vkey, node_id, is_top=True))
            out.append("  " + h.topmeter_icon(cx + 18, 345, "T%d" % hk_num, vkey, node_id))
            out.append('  <text x="%d" y="384" text-anchor="end" class="rl-txt">rl%d</text>' % (cx - 6, hk_num))
            out.append('  <text x="%d" y="384" text-anchor="start" class="vl-txt">vl%d</text>' % (cx + 25, hk_num))
        return "\n".join(out)

    @classmethod
    def _dg_schlafzimmer(cls) -> str:
        h = HeatingSvgHelpers
        out: List[str] = [
            '  <g class="hz-exp" data-exp-id="dg-schlaf" data-exp-tier="3" data-y-exp="132" data-h-exp="258" data-y-col="276" data-h-col="114" data-expanded="true">',
            '    <rect x="436" y="132" width="744" height="258" rx="8" class="room-box hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <rect x="436" y="132" width="744" height="24" rx="8" fill="#F8FAFC"/>',
            '      <text x="450" y="148" class="box-title">Schlafzimmer (27,86 m²) · HK 01 &amp; HK 02 · 19 Naturbo-Platten · 1.082 W</text>',
            '      ' + h.live_chip(926, 136, 222, "tuya_dg_schlaf", "Tuya Raum: -- °C · -- % rF"),
            '      ' + h.exp_btn(1154, 135, "dg-schlaf", "▾"),
            cls._dg_panel_card(
                "dg-hk01", 448, 164, "HK 01 – Schlafzimmer West (10 Pl. · 6,56 m² · 570 W)",
                "dg_hk01_chip", "85% · 1,4 l/min · 440 W",
                [(482, 191, 196, "W01 Süd-West", ["L", "G", "K", "I"]),
                 (710, 191, 196, "W02 Kniestock G1", ["D", "K", "I"]),
                 (938, 191, 196, "W02 Kniestock G2", ["D", "K", "I"])],
                "Rohr: 62,5 m (11,6 mm) + 34,3 m (16 mm) = 96,8 m · ~7,5 l", "VL1→", "→RL1",
            ),
            cls._dg_panel_card(
                "dg-hk02", 448, 276, "HK 02 – Schlafzimmer Ost (9 Pl. · 5,90 m² · 513 W)",
                "dg_hk02_chip", "80% · 1,2 l/min · 380 W",
                [(482, 303, 196, "W01 Süd-Ost", ["D", "F", "E"]),
                 (710, 303, 196, "W03 Kniestock G2", ["I", "K", "D"]),
                 (938, 303, 196, "W03 Kniestock G1", ["I", "K", "D"])],
                "Rohr: 55,6 m (11,6 mm) + 10,1 m (16 mm) = 65,7 m · ~4,4 l", "VL2→", "→RL2",
            ),
            '    </g>',
            '    <g class="hz-col-body">',
            '      <rect x="436" y="276" width="744" height="28" rx="8" fill="#F8FAFC"/>',
            '      <text x="450" y="295" class="hz-col-title">Schlafzimmer (27,9 m²) · HK 01 &amp; HK 02 (19 Pl.)</text>',
            '      ' + h.live_chip(918, 280, 228, "tuya_dg_schlaf", "Tuya Raum: -- °C · -- % rF"),
            '      ' + h.exp_btn(1154, 281, "dg-schlaf", "▸"),
            '      <g class="hz-node" data-node="dg-hk01">',
            '        <rect x="452" y="314" width="348" height="62" rx="6" fill="#FFFDF9" stroke="#CBD5E1"/>',
            '        <text x="464" y="332" class="box-title">HK 01 West (10 Pl.)</text>',
            '        ' + h.live_chip(464, 342, 324, "dg_hk01_chip", "85% · 1,4 l/min · 440 W", large=True),
            '      </g>',
            '      <g class="hz-node" data-node="dg-hk02">',
            '        <rect x="816" y="314" width="348" height="62" rx="6" fill="#FFFDF9" stroke="#CBD5E1"/>',
            '        <text x="828" y="332" class="box-title">HK 02 Ost (9 Pl.)</text>',
            '        ' + h.live_chip(828, 342, 324, "dg_hk02_chip", "80% · 1,2 l/min · 380 W", large=True),
            '      </g>',
            '    </g>',
            '  </g>',
        ]
        return "\n".join(out)

    @staticmethod
    def _dg_panel_card(node_id: str, x: int, y: int, title: str, chip_key: str, chip_init: str,
                       groups: List[Tuple[int, int, int, str, List[str]]], footer: str,
                       vl_lbl: str, rl_lbl: str) -> str:
        h = HeatingSvgHelpers
        out: List[str] = [
            '      <g class="hz-node" data-node="%s">' % node_id,
            '        <rect x="%d" y="%d" width="720" height="104" rx="6" fill="#FFFDF9" stroke="#CBD5E1" stroke-width="1.1"/>' % (x, y),
            '        <text x="%d" y="%d" class="lbl-b">%s</text>' % (x + 10, y + 16, escape(title)),
            '        ' + h.live_chip(x + 506, y + 4, 206, chip_key, chip_init),
            '        <text x="%d" y="%d" class="lbl-sm">%s</text>' % (x + 10, y + 90, escape(footer)),
            '        <text x="%d" y="%d" text-anchor="middle" class="vl-txt">%s</text>' % (x + 18, y + 46, escape(vl_lbl)),
            '        <text x="%d" y="%d" text-anchor="middle" class="rl-txt">%s</text>' % (x + 702, y + 46, escape(rl_lbl)),
        ]
        for gx, gy, gw, gtitle, ptypes in groups:
            out.append('        <rect x="%d" y="%d" width="%d" height="44" rx="4" fill="#FEF3C7" stroke="#D97706" stroke-width="1"/>' % (gx, gy, gw))
            out.append('        <text x="%.1f" y="%d" text-anchor="middle" class="lbl-xs">%s</text>' % (gx + gw / 2.0, gy + 12, escape(gtitle)))
            pw = 34 if len(ptypes) == 4 else 38
            gap = (gw - len(ptypes) * pw) / (len(ptypes) + 1)
            for idx, pt in enumerate(ptypes):
                px = gx + gap + idx * (pw + gap)
                out.append('        <rect x="%.1f" y="%d" width="%d" height="22" rx="3" fill="#FFFBEB" stroke="#B45309" stroke-width="1"/>' % (px, gy + 16, pw))
                out.append('        <text x="%.1f" y="%d" text-anchor="middle" class="lbl-b">%s</text>' % (px + pw / 2.0, gy + 31, pt))
        out.append('      </g>')
        return "\n".join(out)

    @staticmethod
    def _dg_bad_and_treppe() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node hz-exp" data-node="dg-hk03" data-exp-id="dg-hk03" data-exp-tier="3" data-y-exp="132" data-h-exp="258" data-y-col="276" data-h-col="114" data-expanded="true">',
            '    <rect x="1194" y="132" width="354" height="258" rx="8" class="room-box hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <rect x="1194" y="132" width="354" height="24" rx="8" fill="#F8FAFC"/>',
            '      <text x="1208" y="148" class="box-title">Bad DG (6,19 m²) · HK 03 · 7 Platten</text>',
            '      ' + h.exp_btn(1522, 135, "dg-hk03", "▾"),
            '      ' + h.live_chip(1208, 162, 324, "dg_hk03_chip", "95% · 1,1 l/min · 350 W"),
            '      <rect x="1210" y="188" width="322" height="48" rx="4" fill="#FEF3C7" stroke="#D97706" stroke-width="1"/>',
            '      <text x="1371" y="201" text-anchor="middle" class="lbl-xs">W04 Nordwand Bad · Platten D → K → I</text>',
            '      <text x="1371" y="224" text-anchor="middle" class="lbl-b">[ D ]  →  [ K ]  →  [ I ]</text>',
            '      <rect x="1210" y="256" width="322" height="48" rx="4" fill="#FEF3C7" stroke="#D97706" stroke-width="1"/>',
            '      <text x="1371" y="269" text-anchor="middle" class="lbl-xs">W05 Kniestock Ost Bad · Platten L → G → K → I</text>',
            '      <text x="1371" y="292" text-anchor="middle" class="lbl-b">[ L ]  →  [ G ]  →  [ K ]  →  [ I ]</text>',
            '      <text x="1208" y="328" class="lbl-sm">4,59 m² · 399 W Nenn · 51,5 m Rohr · ~3,4 l</text>',
            '      <text x="1208" y="346" class="lbl-xs">Anschluss über Topmeter T3 / Stellventil V3</text>',
            '    </g>',
            '    <g class="hz-col-body">',
            '      <rect x="1194" y="276" width="354" height="28" rx="8" fill="#F8FAFC"/>',
            '      <text x="1208" y="295" class="hz-col-title">Bad DG · HK 03 (7 Pl.)</text>',
            '      ' + h.exp_btn(1522, 281, "dg-hk03", "▸"),
            '      ' + h.live_chip(1210, 316, 322, "dg_hk03_chip", "95% · 1,1 l/min · 350 W", large=True),
            '      <text x="1371" y="362" text-anchor="middle" class="hz-col-sub">4,59 m² · 399 W Nenn · V3 / T3</text>',
            '    </g>',
            '  </g>',
            '  <g class="hz-node hz-exp" data-node="dg-hk04" data-exp-id="dg-hk04" data-exp-tier="3" data-y-exp="132" data-h-exp="258" data-y-col="276" data-h-col="114" data-expanded="true">',
            '    <rect x="1562" y="132" width="354" height="258" rx="8" class="room-box hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <rect x="1562" y="132" width="354" height="24" rx="8" fill="#F8FAFC"/>',
            '      <text x="1576" y="148" class="box-title">Treppenzimmer (13,83 m²) · HK 04 · 6 Pl.</text>',
            '      ' + h.exp_btn(1890, 135, "dg-hk04", "▾"),
            '      ' + h.live_chip(1576, 162, 324, "dg_hk04_chip", "70% · 0,7 l/min · 210 W"),
            '      <rect x="1578" y="188" width="322" height="48" rx="4" fill="#FEF3C7" stroke="#D97706" stroke-width="1"/>',
            '      <text x="1739" y="201" text-anchor="middle" class="lbl-xs">W07 Kniestock West · Platten L → G → K → I</text>',
            '      <text x="1739" y="224" text-anchor="middle" class="lbl-b">[ L ]  →  [ G ]  →  [ K ]  →  [ I ]</text>',
            '      <rect x="1578" y="256" width="322" height="48" rx="4" fill="#FEF3C7" stroke="#D97706" stroke-width="1"/>',
            '      <text x="1739" y="269" text-anchor="middle" class="lbl-xs">W08 Nordwand · Platten D → E</text>',
            '      <text x="1739" y="292" text-anchor="middle" class="lbl-b">[ D ]  →  [ E ]</text>',
            '      <text x="1576" y="328" class="lbl-sm">3,94 m² · 342 W Nenn · 58,6 m Rohr · ~4,6 l</text>',
            '      <rect x="1576" y="352" width="324" height="24" rx="4" fill="#F1F5F9" stroke="#CBD5E1"/>',
            '      <text x="1738" y="368" text-anchor="middle" class="lbl-xs">Balkonzimmer (7,05 m²): unbeheizt</text>',
            '    </g>',
            '    <g class="hz-col-body">',
            '      <rect x="1562" y="276" width="354" height="28" rx="8" fill="#F8FAFC"/>',
            '      <text x="1576" y="295" class="hz-col-title">Treppenzimmer · HK 04 (6 Pl.)</text>',
            '      ' + h.exp_btn(1890, 281, "dg-hk04", "▸"),
            '      ' + h.live_chip(1578, 316, 322, "dg_hk04_chip", "70% · 0,7 l/min · 210 W", large=True),
            '      <text x="1739" y="362" text-anchor="middle" class="hz-col-sub">3,94 m² · 342 W Nenn · V4 / T4</text>',
            '    </g>',
            '  </g>',
        ])

    @staticmethod
    def _dg_pipes() -> str:
        """Route HK 1–4 U-channels nested from inner (HK 1) to outer (HK 4) without crossings."""
        h = HeatingSvgHelpers
        col_by_hk = dict(zip(DG_CIRCUIT_ORDER, DG_COLS))
        targets = [
            (1, 560, 620, 404, 412, "dg-hk01"),
            (2, 860, 920, 420, 428, "dg-hk02"),
            (3, 1330, 1410, 436, 444, "dg-hk03"),
            (4, 1700, 1780, 452, 460, "dg-hk04"),
        ]
        out: List[str] = []
        for hk_num, x_vl, x_rl, y_vl, y_rl, pid in targets:
            cx = col_by_hk[hk_num]
            out.append("  " + h.flow_pts([(cx + 18, 354), (cx + 18, y_vl), (x_vl, y_vl), (x_vl, 390)],
                                         "pipe-vl-hk", "arr-vl-sm", [1], pid))
            out.append("  " + h.flow_pts([(x_rl, 390), (x_rl, y_rl), (cx, y_rl), (cx, 287)],
                                         "pipe-rl-hk", "arr-rl-sm", [1], pid))
            out.append('  <text x="%d" y="400" text-anchor="end" class="vl-txt">VL%d</text>' % (x_vl - 4, hk_num))
            out.append('  <text x="%d" y="400" text-anchor="start" class="rl-txt">RL%d</text>' % (x_rl + 4, hk_num))
        return "\n".join(out)
