"""Keller hydraulic groups (6) WHP, (5) WHM and Verteilerbalken (4) with internal flow schematics."""
import logging

from .heating_svg_helpers import HeatingSvgHelpers

logger = logging.getLogger(__name__)


class HeatingSvgHydraulics:
    """Builds expandable Pumpengruppe (6) left, Mischermodul (5) right, Verteilerbalken (4), B2 and VE."""

    @classmethod
    def render(cls) -> str:
        """Return SVG markup for groups (6), (5), manifold (4), Weichenfühler B2 and easyfil VE."""
        logger.debug("Rendered hydraulic groups (6)/(5) and Verteilerbalken (4) with flow schematics")
        return "\n".join([
            cls._pump_group(),
            cls._mixer_group(),
            cls._manifold_weiche(),
            cls._b2_and_ve(),
        ])

    @staticmethod
    def _pump_group() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node hz-exp" data-node="wp-pumpengruppe" data-exp-id="wp-pumpengruppe" data-exp-tier="2" data-y-exp="1044" data-h-exp="142" data-y-col="1044" data-h-col="104" data-expanded="true">',
            '    <g class="hz-col-stubs">',
            '      <line x1="972" y1="1148" x2="972" y2="1186" class="pipe-vl"/>',
            '      <line x1="1028" y1="1148" x2="1028" y2="1186" class="pipe-rl"/>',
            '    </g>',
            '    <rect x="902" y="1044" width="208" height="142" rx="8" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <circle cx="922" cy="1065" r="13" fill="#0F172A"/>',
            '      <text x="922" y="1070" text-anchor="middle" font-size="12" font-weight="700" fill="#FFFFFF">6</text>',
            '      <text x="942" y="1063" class="box-title">Pumpengruppe WHP</text>',
            '      <text x="942" y="1077" class="lbl-sm">WHI pump 25-6 (HK 1 DG)</text>',
            '      ' + h.exp_btn(1086, 1048, "wp-pumpengruppe", "▾"),
            '      ' + h.live_chip(910, 1084, 192, "m1_chip", "M1: EIN · 4,2 l/min"),
            '      <rect x="910" y="1105" width="192" height="75" rx="6" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.1"/>',
            # VL path straight vertical: Balken (972,1186) -> Pumpe M1 -> RSK -> HK1 VL top (972,1105)
            "      " + h.flow_pts([(972, 1186), (972, 1164)], "pipe-vl", "arr-vl-sm", [0], "hk1"),
            "      " + h.flow_pts([(972, 1144), (972, 1105)], "pipe-vl", "arr-vl-sm", [0], "hk1"),
            # RL path straight vertical: HK1 RL top (1028,1105) -> Balken (1028,1186)
            "      " + h.flow_pts([(1028, 1105), (1028, 1186)], "pipe-rl", "arr-rl-sm", [0], "hk1"),
            # Pumpe M1
            '      <g id="hz-pump-m1" class="hz-spin">',
            '        <circle cx="972" cy="1154" r="10" fill="#FFFFFF" stroke="#DC2626" stroke-width="1.6"/>',
            '        <polygon points="972,1146 978,1159 966,1159" fill="#DC2626"/>',
            '      </g>',
            # Rückschlagklappe (RSK) on VL pointing up
            '      <polygon points="967,1127 977,1127 972,1119" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.1"/>',
            '      <line x1="966" y1="1119" x2="978" y2="1119" stroke="#DC2626" stroke-width="1.3"/>',
            '      <text x="938" y="1153" text-anchor="middle" class="vl-txt">M1</text>',
            '      <text x="938" y="1163" text-anchor="middle" class="lbl-xs">Alpha2.2</text>',
            '      <text x="938" y="1125" text-anchor="middle" class="lbl-xs">RSK</text>',
            '      <text x="986" y="1114" class="vl-txt" style="font-size:7.5px">VL ↑</text>',
            '      <text x="1034" y="1114" class="rl-txt" style="font-size:7.5px">RL ↓</text>',
            '      <text x="1068" y="1134" text-anchor="middle" class="lbl-xs">Ungemischt</text>',
            '      <text x="1068" y="1148" text-anchor="middle" class="ok-txt" style="font-size:8.2px">m1 → (2) ✓</text>',
            '      <text x="1068" y="1168" text-anchor="middle" class="ok-txt" style="font-size:8.2px">Δ2: ok ✓</text>',
            '    </g>',
            '    <g class="hz-col-body">',
            '      <circle cx="922" cy="1065" r="13" fill="#0F172A"/>',
            '      <text x="922" y="1070" text-anchor="middle" font-size="12" font-weight="700" fill="#FFFFFF">6</text>',
            '      <text x="942" y="1069" class="hz-col-title">Pumpe HK1</text>',
            '      ' + h.exp_btn(1086, 1048, "wp-pumpengruppe", "▸"),
            '      ' + h.live_chip(910, 1088, 192, "m1_chip", "M1: EIN · 4,2 l/min", large=True),
            '      <text x="1006" y="1134" text-anchor="middle" class="hz-col-sub">VL → M1 (ungemischt) → DG</text>',
            '    </g>',
            '  </g>',
        ])

    @staticmethod
    def _mixer_group() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node hz-exp" data-node="wp-mischergruppe" data-exp-id="wp-mischergruppe" data-exp-tier="2" data-y-exp="1044" data-h-exp="142" data-y-col="1044" data-h-col="104" data-expanded="true">',
            '    <g class="hz-col-stubs">',
            '      <line x1="1198" y1="1148" x2="1198" y2="1186" class="pipe-vl"/>',
            '      <line x1="1254" y1="1148" x2="1254" y2="1186" class="pipe-rl"/>',
            '    </g>',
            '    <rect x="1128" y="1044" width="208" height="142" rx="8" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <circle cx="1148" cy="1065" r="13" fill="#0F172A"/>',
            '      <text x="1148" y="1070" text-anchor="middle" font-size="12" font-weight="700" fill="#FFFFFF">5</text>',
            '      <text x="1168" y="1063" class="box-title">Mischermodul WHM</text>',
            '      <text x="1168" y="1077" class="lbl-sm">WHI mix 25-6-2,5 (HK 2 EG)</text>',
            '      ' + h.exp_btn(1312, 1048, "wp-mischergruppe", "▾"),
            '      ' + h.live_chip(1136, 1084, 192, "mm2_chip", "MM2: 62% · M2.2 EIN"),
            '      <rect x="1136" y="1105" width="192" height="75" rx="6" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.1"/>',
            # VL path: Balken (1198,1186) -> MM2 -> Pumpe M2.2 -> HK2 VL top (1198,1105)
            "      " + h.flow_pts([(1198, 1186), (1198, 1166)], "pipe-vl", "arr-vl-sm", [0], "hk2"),
            "      " + h.flow_pts([(1198, 1142), (1198, 1132)], "pipe-vl", "arr-vl-sm", [], "hk2"),
            "      " + h.flow_pts([(1198, 1112), (1198, 1105)], "pipe-vl", "arr-vl-sm", [], "hk2"),
            # RL path: HK2 RL top (1254,1105) -> T-junction -> Balken + Bypass to MM2
            "      " + h.flow_pts([(1254, 1105), (1254, 1154), (1254, 1186)], "pipe-rl", "arr-rl-sm", [0, 1], "hk2"),
            "      " + h.flow_pts([(1254, 1154), (1210, 1154)], "pipe-rl", "arr-rl-sm", [0], "hk2"),
            '      <circle cx="1254" cy="1154" r="2.8" fill="#2563EB"/>',
            # 3-Wege-Mischer MM2
            '      <polygon points="1191,1166 1205,1166 1198,1154" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.1"/>',
            '      <polygon points="1191,1142 1205,1142 1198,1154" fill="#DC2626" stroke="#991B1B" stroke-width="1.1"/>',
            '      <polygon id="hz-mm2-bypass" points="1210,1147 1210,1161 1198,1154" fill="#DBEAFE" stroke="#2563EB" stroke-width="1.1"/>',
            '      <text x="1164" y="1154" text-anchor="middle" class="lbl-b" style="font-size:8.5px">MM2</text>',
            '      <text x="1164" y="1164" text-anchor="middle" class="lbl-xs">Kvs 2,5</text>',
            '      <text x="1232" y="1148" text-anchor="middle" font-size="7.5" font-weight="700" fill="#1D4ED8">Bypass</text>',
            # Pumpe M2.2
            '      <g id="hz-pump-m22" class="hz-spin">',
            '        <circle cx="1198" cy="1122" r="10" fill="#FFFFFF" stroke="#DC2626" stroke-width="1.6"/>',
            '        <polygon points="1198,1114 1204,1127 1192,1127" fill="#DC2626"/>',
            '      </g>',
            '      <text x="1164" y="1121" text-anchor="middle" class="vl-txt">M2.2</text>',
            '      <text x="1164" y="1131" text-anchor="middle" class="lbl-xs">Alpha2.2</text>',
            '      <text x="1212" y="1114" class="vl-txt" style="font-size:7.5px">VL ↑</text>',
            '      <text x="1260" y="1114" class="rl-txt" style="font-size:7.5px">RL ↓</text>',
            '      <text x="1294" y="1134" text-anchor="middle" class="ok-txt" style="font-size:8.2px">EM-HK ✓</text>',
            '      <text x="1294" y="1148" text-anchor="middle" class="lbl-xs">Gemischt</text>',
            '      <text x="1294" y="1168" text-anchor="middle" class="ok-txt" style="font-size:8.2px">Δ2: ok ✓</text>',
            '    </g>',
            '    <g class="hz-col-body">',
            '      <circle cx="1148" cy="1065" r="13" fill="#0F172A"/>',
            '      <text x="1148" y="1070" text-anchor="middle" font-size="12" font-weight="700" fill="#FFFFFF">5</text>',
            '      <text x="1168" y="1069" class="hz-col-title">Mischer HK2</text>',
            '      ' + h.exp_btn(1312, 1048, "wp-mischergruppe", "▸"),
            '      ' + h.live_chip(1136, 1088, 192, "mm2_chip", "MM2: 62% · M2.2 EIN", large=True),
            '      <text x="1232" y="1134" text-anchor="middle" class="hz-col-sub">VL → MM2 (Bypass) → M2.2 → EG</text>',
            '    </g>',
            '  </g>',
        ])

    @staticmethod
    def _manifold_weiche() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node" data-node="wp-verteilerbalken">',
            '    <rect x="902" y="1212" width="434" height="104" rx="8" class="dev-plan"/>',
            '    <circle cx="920" cy="1226" r="11" fill="#0F172A"/>',
            '    <text x="920" y="1230" text-anchor="middle" font-size="11.5" font-weight="700" fill="#FFFFFF">4</text>',
            '    <text x="938" y="1226" class="box-title">Verteilerbalken WHI distri-comp 25-2 (Weiche)</text>',
            '    <text x="938" y="1237" class="lbl-xs">Primär Cu 28 · Sek. HK1 (6) / HK2 (5) · Hydr. Weiche · VE-Fill</text>',
            '    <rect x="910" y="1241" width="418" height="48" rx="6" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.1"/>',
            # Hydraulische Weiche chamber (left)
            '    <rect x="916" y="1244" width="28" height="21" rx="3" fill="#FEE2E2"/>',
            '    <rect x="916" y="1265" width="28" height="21" rx="3" fill="#DBEAFE"/>',
            '    <rect x="916" y="1244" width="28" height="42" rx="4" fill="none" stroke="#64748B" stroke-width="1.3"/>',
            '    <line x1="930" y1="1249" x2="930" y2="1281" stroke="#64748B" stroke-width="1" stroke-dasharray="2 2"/>',
            '    <circle cx="930" cy="1265" r="3" fill="#7C3AED"/>',
            '    <text x="930" y="1259" text-anchor="middle" font-size="7" font-weight="700" fill="#6D28D9">B2</text>',
            # Primary VL/RL into/out of Weiche
            "    " + h.flow_pts([(902, 1248), (916, 1248)], "pipe-vl", "arr-vl-sm", [], "primary"),
            "    " + h.flow_pts([(916, 1274), (902, 1274)], "pipe-rl", "arr-rl-sm", [], "primary"),
            # VL manifold chamber (top, red) -> HK1 (972) & HK2 (1198)
            "    " + h.flow_pts([(944, 1252), (972, 1252)], "pipe-vl", "arr-vl-sm", [0], "primary"),
            "    " + h.flow_pts([(972, 1252), (972, 1212)], "pipe-vl", "arr-vl-sm", [0], "hk1"),
            "    " + h.flow_pts([(972, 1252), (1198, 1252), (1198, 1212)], "pipe-vl", "arr-vl-sm", [0, 1], "hk2"),
            '    <circle cx="972" cy="1252" r="2.8" fill="#DC2626"/>',
            '    <text x="1085" y="1249" text-anchor="middle" font-size="7.5" font-weight="700" fill="#B91C1C">VL-Kammer</text>',
            # RL manifold chamber (bottom, blue) <- HK2 (1254) & HK1 (1028 with bridge hop over VL) & VE (985)
            "    " + h.flow_pts([(1254, 1212), (1254, 1274), (1028, 1274)], "pipe-rl", "arr-rl-sm", [0, 1], "hk2"),
            '    <path d="M 1028,1212 L 1028,1246 A 6,6 0 0,1 1028,1258 L 1028,1274" stroke="#F8FAFC" stroke-width="6.5" fill="none"/>',
            '    <path d="M 1028,1212 L 1028,1246 A 6,6 0 0,1 1028,1258 L 1028,1274" class="pipe-rl" data-pipe="hk1"/>',
            '    <line x1="1028" y1="1225" x2="1028" y2="1233" class="pipe-rl" marker-end="url(#arr-rl-sm)" data-pipe="hk1"/>',
            "    " + h.flow_pts([(1028, 1274), (944, 1274)], "pipe-rl", "arr-rl-sm", [0], "primary"),
            '    <circle cx="1028" cy="1274" r="2.8" fill="#2563EB"/>',
            '    <text x="1142" y="1285" text-anchor="middle" font-size="7.5" font-weight="700" fill="#1D4ED8">RL-Kammer</text>',
            # VE-Nachfüll-Abzweig on RL
            "    " + h.flow_pts([(985, 1316), (985, 1274)], "pipe-kw", "arr-kw", [0], "ve"),
            '    <circle cx="985" cy="1274" r="2.8" fill="#0891B2"/>',
            '    <text x="974" y="1285" text-anchor="end" font-size="7.2" font-weight="700" fill="#0E7490">VE</text>',
            # Manometer (right)
            '    <path d="M 1254,1274 L 1286,1274 L 1286,1265" stroke="#64748B" stroke-width="1.4" fill="none"/>',
            '    <circle cx="1298" cy="1265" r="10" fill="#FFFFFF" stroke="#334155" stroke-width="1.4"/>',
            '    <line x1="1298" y1="1265" x2="1304" y2="1259" stroke="#DC2626" stroke-width="1.5"/>',
            '    <circle cx="1298" cy="1265" r="1.5" fill="#334155"/>',
            '    <text x="1298" y="1284" text-anchor="middle" font-size="7.2" fill="#475569">bar</text>',
            # Live chips below schematic (right of VE pipe x=985)
            '    ' + h.live_chip(1000, 1293, 158, "b2_chip", "Weiche B2: 37,2 °C"),
            '    ' + h.live_chip(1166, 1293, 162, "press_chip", "Anlagendruck: 1,6 bar"),
            '  </g>',
        ])

    @staticmethod
    def _b2_and_ve() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node" data-node="wp-fuehler-b2">',
            '    <rect x="730" y="1328" width="158" height="56" rx="6" class="dev-plan"/>',
            '    <text x="809" y="1345" text-anchor="middle" class="lbl-b">Weichenfühler B2</text>',
            '    <text x="809" y="1358" text-anchor="middle" class="lbl-xs">wp-fuehler-b2 (NTC 5k)</text>',
            '    ' + h.badge(738, 1363, 142, "Δ5: → (2).b2 ✓", "ok"),
            '  </g>',
            '  <g class="hz-node" data-node="wp-easyfil-ve">',
            '    <rect x="902" y="1334" width="166" height="82" rx="6" class="dev-plan"/>',
            '    <text x="985" y="1352" text-anchor="middle" class="lbl-b">BESTE easyfil VE</text>',
            '    <text x="985" y="1365" text-anchor="middle" class="lbl-xs">VDI 2035 Nachfüllung</text>',
            '    ' + h.live_chip(910, 1372, 150, "ve_chip", "42 µS/cm · Harz OK"),
            '    <text x="985" y="1406" text-anchor="middle" class="ok-txt">Δ6: VE-T-Abzweig ✓</text>',
            '  </g>',
        ])
