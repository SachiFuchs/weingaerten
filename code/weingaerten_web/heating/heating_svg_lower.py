"""Lower band right/center Keller components (groups 4/5/6, F51/F52, HKV EG, TW, WAS 200)."""
import logging
from typing import List

from .heating_svg_helpers import HeatingSvgHelpers

logger = logging.getLogger(__name__)

EG_COLS = tuple(1412 + i * 36 for i in range(7))


class HeatingSvgLower:
    """Builds Keller hydraulic distribution: F51/F52, groups (4)/(5)/(6), HKV EG, TW and WAS 200."""

    @classmethod
    def render(cls) -> str:
        """Return SVG markup for center and right Keller components with expandable boxes."""
        logger.debug("Rendered center/right Keller SVG components")
        return "\n".join([
            cls._safety_sensors(),
            cls._hydraulic_groups(),
            cls._manifold_and_ve(),
            cls._hkv_eg_and_water(),
            cls._tank_was200(),
        ])

    @staticmethod
    def _safety_sensors() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node" data-node="wp-waechter-f52" id="hz-node-f52">',
            '    <rect x="862" y="932" width="124" height="58" rx="6" class="dev-plan"/>',
            '    <text x="924" y="948" text-anchor="middle" class="lbl-b">Wächter F52</text>',
            '    ' + h.live_chip(868, 956, 112, "f52_chip", "OK (< 50 °C)"),
            '  </g>',
            '  <g class="hz-node" data-node="wp-fuehler-b6-2">',
            '    <rect x="994" y="932" width="132" height="58" rx="6" class="dev-plan"/>',
            '    <text x="1060" y="948" text-anchor="middle" class="lbl-b">Fühler B6.2</text>',
            '    ' + h.live_chip(1000, 956, 120, "b62_chip", "VL EG: 30,5 °C"),
            '  </g>',
            '  <g class="hz-node" data-node="wp-waechter-f51" id="hz-node-f51">',
            '    <rect x="1142" y="928" width="194" height="64" rx="7" class="retrofit-box"/>',
            '    <text x="1239" y="945" text-anchor="middle" class="red-white">NACHRÜSTEN: Wächter F51</text>',
            '    <text x="1239" y="959" text-anchor="middle" font-size="8.8" fill="#FEE2E2">HK 1 DG-Lehmwand (Δ3!)</text>',
            '    ' + h.live_chip(1152, 966, 174, "f51_chip", "Limit 45 °C · OK (Nachrüsten!)"),
            '  </g>',
        ])

    @staticmethod
    def _hydraulic_groups() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node hz-exp" data-node="wp-mischergruppe" data-exp-id="wp-mischergruppe" data-exp-tier="2" data-y-exp="1044" data-h-exp="142" data-y-col="1044" data-h-col="104" data-expanded="true">',
            '    <g class="hz-col-stubs">',
            '      <line x1="972" y1="1140" x2="972" y2="1186" class="pipe-vl"/>',
            '      <line x1="1028" y1="1140" x2="1028" y2="1186" class="pipe-rl"/>',
            '    </g>',
            '    <rect x="902" y="1044" width="208" height="142" rx="8" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <circle cx="922" cy="1065" r="13" fill="#0F172A"/>',
            '      <text x="922" y="1070" text-anchor="middle" font-size="12" font-weight="700" fill="#FFFFFF">5</text>',
            '      <text x="942" y="1063" class="box-title">Mischermodul WHM</text>',
            '      <text x="942" y="1077" class="lbl-sm">WHI mix 25-6-2,5 (HK 2 EG)</text>',
            '      ' + h.exp_btn(1086, 1048, "wp-mischergruppe", "▾"),
            '      ' + h.live_chip(912, 1086, 152, "mm2_chip", "MM2: 62% · M2.2 EIN"),
            '      <text x="912" y="1118" class="lbl-xs">• Pumpe M2.2: Alpha2.2 25-60</text>',
            '      <text x="912" y="1132" class="lbl-xs">• 3-Wege-Mischer MM2 (Kvs 2,5)</text>',
            '      <text x="912" y="1146" class="ok-txt">• m22 &amp; mm2 → WP-EM HK ✓</text>',
            '      ' + h.badge(910, 1160, 192, "Links auf Balken (Δ2: ok ✓)", "ok"),
            '    </g>',
            '    <g class="hz-col-body">',
            '      <circle cx="922" cy="1065" r="13" fill="#0F172A"/>',
            '      <text x="922" y="1070" text-anchor="middle" font-size="12" font-weight="700" fill="#FFFFFF">5</text>',
            '      <text x="942" y="1069" class="hz-col-title">Mischer HK2</text>',
            '      ' + h.exp_btn(1086, 1048, "wp-mischergruppe", "▸"),
            '      ' + h.live_chip(910, 1088, 156, "mm2_chip", "MM2: 62% · M2.2 EIN", large=True),
            '    </g>',
            '    <g id="hz-pump-m22" class="hz-spin">',
            '      <circle cx="1084" cy="1116" r="12" fill="#FFFFFF" stroke="#DC2626" stroke-width="1.8"/>',
            '      <polygon points="1084,1106 1092,1122 1076,1122" fill="#DC2626"/>',
            '    </g>',
            '  </g>',
            '  <g class="hz-node hz-exp" data-node="wp-pumpengruppe" data-exp-id="wp-pumpengruppe" data-exp-tier="2" data-y-exp="1044" data-h-exp="142" data-y-col="1044" data-h-col="104" data-expanded="true">',
            '    <g class="hz-col-stubs">',
            '      <line x1="1198" y1="1140" x2="1198" y2="1186" class="pipe-vl"/>',
            '      <line x1="1254" y1="1140" x2="1254" y2="1186" class="pipe-rl"/>',
            '    </g>',
            '    <rect x="1128" y="1044" width="208" height="142" rx="8" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <circle cx="1148" cy="1065" r="13" fill="#0F172A"/>',
            '      <text x="1148" y="1070" text-anchor="middle" font-size="12" font-weight="700" fill="#FFFFFF">6</text>',
            '      <text x="1168" y="1063" class="box-title">Pumpengruppe WHP</text>',
            '      <text x="1168" y="1077" class="lbl-sm">WHI pump 25-6 (HK 1 DG)</text>',
            '      ' + h.exp_btn(1312, 1048, "wp-pumpengruppe", "▾"),
            '      ' + h.live_chip(1138, 1086, 152, "m1_chip", "M1: EIN · 4,2 l/min"),
            '      <text x="1138" y="1118" class="lbl-xs">• Pumpe M1: Alpha2.2 25-60</text>',
            '      <text x="1138" y="1132" class="lbl-xs">• Ungemischt (max. 1,7 m³/h)</text>',
            '      <text x="1138" y="1146" class="ok-txt">• m1 → Innengerät (2).m1 ✓</text>',
            '      ' + h.badge(1136, 1160, 192, "Rechts auf Balken (Δ2: ok ✓)", "ok"),
            '    </g>',
            '    <g class="hz-col-body">',
            '      <circle cx="1148" cy="1065" r="13" fill="#0F172A"/>',
            '      <text x="1148" y="1070" text-anchor="middle" font-size="12" font-weight="700" fill="#FFFFFF">6</text>',
            '      <text x="1168" y="1069" class="hz-col-title">Pumpe HK1</text>',
            '      ' + h.exp_btn(1312, 1048, "wp-pumpengruppe", "▸"),
            '      ' + h.live_chip(1136, 1088, 156, "m1_chip", "M1: EIN · 4,2 l/min", large=True),
            '    </g>',
            '    <g id="hz-pump-m1" class="hz-spin">',
            '      <circle cx="1310" cy="1116" r="12" fill="#FFFFFF" stroke="#DC2626" stroke-width="1.8"/>',
            '      <polygon points="1310,1106 1318,1122 1302,1122" fill="#DC2626"/>',
            '    </g>',
            '  </g>',
        ])

    @staticmethod
    def _manifold_and_ve() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node" data-node="wp-verteilerbalken">',
            '    <rect x="902" y="1226" width="434" height="82" rx="8" class="dev-plan"/>',
            '    <circle cx="924" cy="1250" r="14" fill="#0F172A"/>',
            '    <text x="924" y="1255" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">4</text>',
            '    <text x="946" y="1248" class="box-title">Verteilerbalken WHI distri-comp 25-2 (Weiche)</text>',
            '    <text x="946" y="1263" class="lbl-sm">Primär Cu 28 · Sek. HK2 (5) / HK1 (6) · VE-Fill</text>',
            '    ' + h.live_chip(946, 1276, 185, "b2_chip", "Weiche B2: 37,2 °C"),
            '    ' + h.live_chip(1140, 1276, 184, "press_chip", "Anlagendruck: 1,6 bar"),
            '  </g>',
            '  <g class="hz-node" data-node="wp-fuehler-b2">',
            '    <rect x="902" y="1328" width="174" height="56" rx="6" class="dev-plan"/>',
            '    <text x="989" y="1345" text-anchor="middle" class="lbl-b">Weichenfühler B2</text>',
            '    <text x="989" y="1358" text-anchor="middle" class="lbl-xs">wp-fuehler-b2 (NTC 5k)</text>',
            '    ' + h.badge(914, 1363, 150, "Δ5: → (2).b2 ✓", "ok"),
            '  </g>',
            '  <g class="hz-node" data-node="wp-easyfil-ve">',
            '    <rect x="702" y="1334" width="166" height="82" rx="6" class="dev-plan"/>',
            '    <text x="785" y="1352" text-anchor="middle" class="lbl-b">BESTE easyfil VE</text>',
            '    <text x="785" y="1365" text-anchor="middle" class="lbl-xs">VDI 2035 Nachfüllung</text>',
            '    ' + h.live_chip(710, 1372, 150, "ve_chip", "42 µS/cm · Harz OK"),
            '    <text x="785" y="1406" text-anchor="middle" class="ok-txt">Δ6: VE-T-Abzweig ✓</text>',
            '  </g>',
        ])

    @staticmethod
    def _hkv_eg_and_water() -> str:
        h = HeatingSvgHelpers
        out: List[str] = [
            '  <g class="hz-node hz-exp" data-node="hk-eg-hkv" data-exp-id="hk-eg-hkv" data-exp-tier="2" data-y-exp="932" data-h-exp="260" data-y-col="932" data-h-col="192" data-expanded="true">',
            '    <rect x="1374" y="932" width="300" height="260" rx="8" class="dev-ist hz-exp-frame"/>',
            '    <rect x="1392" y="970" width="264" height="14" rx="4" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.6"/>',
            '    <rect x="1392" y="1024" width="264" height="14" rx="4" fill="#DBEAFE" stroke="#2563EB" stroke-width="1.6"/>',
            '    <line x1="1386" y1="1066" x2="1662" y2="1066" stroke="#BBF7D0" stroke-width="1"/>',
            '    <g class="hz-exp-body">',
            '      <text x="1386" y="1084" class="box-title">HKV EG (hk-eg-hkv) – 7× Stellventile</text>',
            '      ' + h.exp_btn(1648, 1070, "hk-eg-hkv", "▾"),
            '      <text x="1386" y="1098" class="lbl-xs">7-fach Edelstahl · VL oben (T1–T7) / RL unten (V1–V7)</text>',
            '      ' + h.badge(1386, 1106, 132, "Bau: 7 HK dran ✓", "ok"),
            '      ' + h.badge(1524, 1106, 138, "Smart: FALMOT-C12", "plan"),
            '      <text x="1386" y="1140" class="ok-txt">• TGA: hk1–hk7 ↔ ground.hk1–hk7 ✓</text>',
            '      <text x="1386" y="1156" class="lbl-xs">• Klick auf V1–V7 / T1–T7 für Einzelsteuerung</text>',
            '      ' + h.live_chip(1386, 1166, 276, "hkv_eg_chip", "Gesamt EG: 5,2 l/min · 1.650 W"),
            '    </g>',
            '    <g class="hz-col-body">',
            '      <text x="1386" y="1084" class="hz-col-title">HKV EG · 7× V1–V7</text>',
            '      ' + h.exp_btn(1648, 1070, "hk-eg-hkv", "▸"),
            '      ' + h.live_chip(1386, 1090, 276, "hkv_eg_chip", "Gesamt EG: 5,2 l/min · 1.650 W", large=True),
            '    </g>',
            '  </g>',
        ]
        for idx, cx in enumerate(EG_COLS, 1):
            node_id = "eg-hk%d" % idx
            vkey = "eg_v%d" % idx
            out.append("  " + h.topmeter_icon(cx, 977, "T%d" % idx, vkey, node_id))
            out.append("  " + h.valve_icon(cx + 12, 1031, "V%d" % idx, vkey, node_id, is_top=False))
        out.extend([
            '  <g class="hz-node hz-exp" data-node="wp-aqua-gruppe" data-exp-id="wp-aqua-gruppe" data-exp-tier="3" data-y-exp="1260" data-h-exp="154" data-y-col="1332" data-h-col="82" data-expanded="true">',
            '    <rect x="1374" y="1260" width="244" height="154" rx="8" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <text x="1484" y="1280" text-anchor="middle" class="box-title">TW-Zulauf &amp; Aqua (Δ6 ✓)</text>',
            '      ' + h.exp_btn(1594, 1265, "wp-aqua-gruppe", "▾"),
            '      ' + h.live_chip(1386, 1288, 220, "tw_chip", "KW: 3,8 bar · Zähler: 124,5 m³"),
            '      <text x="1386" y="1322" class="ok-txt">• tw-kg-schlauchhahn → T-Abzweig ✓</text>',
            '      <text x="1386" y="1338" class="ok-txt">• wp-aqua-gruppe (SV 6 bar) → WAS 200 ✓</text>',
            '      <text x="1386" y="1354" class="ok-txt">• VE-T-Abzweig (Cu 22/18/22) → easyfil ✓</text>',
            '      <text x="1386" y="1370" class="lbl-xs">• KW/WW Steigleitungen → Schacht EG/DG ✓</text>',
            '      <text x="1386" y="1386" class="lbl-xs">• Zirkulation: nicht verbaut (open_ok)</text>',
            '    </g>',
            '    <g class="hz-col-body">',
            '      <text x="1484" y="1355" text-anchor="middle" class="hz-col-title">TW / Aqua</text>',
            '      ' + h.exp_btn(1594, 1338, "wp-aqua-gruppe", "▸"),
            '      ' + h.live_chip(1386, 1368, 220, "tw_chip", "KW: 3,8 bar · 124,5 m³", large=True),
            '    </g>',
            '  </g>',
        ])
        return "\n".join(out)

    @staticmethod
    def _tank_was200() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node hz-exp" data-node="wp-speicher-was200" data-exp-id="wp-speicher-was200" data-exp-tier="2" data-y-exp="1110" data-h-exp="320" data-y-col="1110" data-h-col="320" data-expanded="true">',
            '    <rect x="1694" y="1110" width="222" height="320" rx="18" fill="url(#hz-tank-grad)" stroke="#B45309" stroke-width="1.6" class="hz-exp-frame"/>',
            '    <circle cx="1716" cy="1134" r="14" fill="#0F172A"/>',
            '    <text x="1716" y="1139" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">3</text>',
            '    <g class="hz-exp-body">',
            '      <text x="1738" y="1132" class="box-title">Speicher WAS 200</text>',
            '      <text x="1738" y="1147" class="lbl-sm">202 l (190 l TW) · Kl. A</text>',
            '      ' + h.exp_btn(1888, 1118, "wp-speicher-was200", "▾"),
            '      ' + h.live_chip(1706, 1158, 198, "tank_top_chip", "Oben: 49,7 °C · Soll: 48 °C"),
            '      <path d="M 1718,1204 L 1838,1204 C 1856,1204 1856,1220 1838,1220 L 1744,1220 C 1726,1220 1726,1236 1744,1236 L 1838,1236 C 1856,1236 1856,1252 1838,1252 L 1744,1252 C 1726,1252 1726,1268 1744,1268 L 1838,1268 C 1856,1268 1856,1284 1838,1284 L 1718,1284" stroke="#64748B" stroke-width="3.2" fill="none" data-pipe="dhw"/>',
            '      <text x="1805" y="1194" text-anchor="middle" class="lbl-xs">Glattrohr-WT 1,9 m² · 10 bar</text>',
            '      <rect x="1750" y="1306" width="154" height="48" rx="5" fill="#FEF3C7" stroke="#D97706" stroke-width="1.3"/>',
            '      <text x="1827" y="1323" text-anchor="middle" class="lbl-b">Flanschheizung E9</text>',
            '      ' + h.live_chip(1758, 1330, 138, "e9_chip", "E9: AUS (0,0 kW)"),
            '      <rect x="1704" y="1364" width="202" height="52" rx="5" fill="#DCFCE7" stroke="#16A34A"/>',
            '      <text x="1805" y="1380" text-anchor="middle" class="lbl-b">Trinkwasserfühler B3</text>',
            '      ' + h.live_chip(1716, 1387, 178, "b3_chip", "B3: 46,5 °C · Unten 37 °C"),
            '    </g>',
            '    <g class="hz-col-body">',
            '      <text x="1738" y="1138" class="hz-col-title">WAS 200 LE</text>',
            '      ' + h.exp_btn(1888, 1118, "wp-speicher-was200", "▸"),
            '      ' + h.live_chip(1704, 1172, 202, "tank_top_chip", "Oben: 49,7 °C · Soll: 48 °C", large=True),
            '      ' + h.live_chip(1704, 1244, 202, "e9_chip", "E9: AUS (0,0 kW)", large=True),
            '      ' + h.live_chip(1704, 1316, 202, "b3_chip", "B3: 46,5 °C · Unten 37 °C", large=True),
            '    </g>',
            '  </g>',
        ])
