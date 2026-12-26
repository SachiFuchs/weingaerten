"""Indoor unit (2), HRD 150, EV and WP-EM HK with internal condenser/valve sketch."""
import logging

from .heating_svg_helpers import HeatingSvgHelpers

logger = logging.getLogger(__name__)


class HeatingSvgIndoor:
    """Builds the left Keller section: HRD 150, EV, WP-EM HK and expandable indoor unit (2)."""

    @classmethod
    def render(cls) -> str:
        """Return SVG markup for Keller frame, HRD 150, EV, WP-EM HK and Innengerät (2)."""
        logger.debug("Rendered indoor unit with condenser, 3-way valve and pump schematic")
        return "\n".join([
            cls._frame_and_hrd(),
            cls._ev_and_em_hk(),
            cls._indoor_unit(),
        ])

    @staticmethod
    def _frame_and_hrd() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <rect x="378" y="882" width="1554" height="656" rx="10" fill="#F8FAFC" stroke="#475569" stroke-width="1.5"/>',
            '  <rect x="378" y="882" width="1554" height="30" rx="10" fill="#E2E8F0"/>',
            '  <rect x="378" y="902" width="1554" height="10" fill="#E2E8F0"/>',
            '  <text x="410" y="902" class="band-title">KELLER / TECHNIKRAUM (-2,25 m OKFF · 14,11 m²) · Wärmeerzeugung, Hydraulik, WW &amp; HKV EG</text>',
            '  ' + h.live_chip(1584, 888, 332, "keller_summary", "B10: 0,62 m³/h · Druck: 1,6 bar · Heizbetrieb"),
            '  <rect x="278" y="1318" width="122" height="96" rx="6" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.8"/>',
            '  <text x="339" y="1338" text-anchor="middle" class="lbl-b">Wanddurchf.</text>',
            '  <text x="339" y="1352" text-anchor="middle" class="lbl-b">HRD 150 (8/8 ✓)</text>',
            '  <text x="339" y="1366" text-anchor="middle" class="lbl-xs">wp-hrd-150 (SO-Eck)</text>',
            '  <text x="339" y="1380" text-anchor="middle" class="ok-txt">5/8&quot; + 1/4&quot; ✓</text>',
            '  <text x="339" y="1394" text-anchor="middle" class="ok-txt">LIYCY + 230 V ✓</text>',
        ])

    @staticmethod
    def _ev_and_em_hk() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-exp" data-exp-id="el-ev" data-exp-tier="3" data-y-exp="932" data-h-exp="122" data-y-col="984" data-h-col="70" data-expanded="true">',
            '    <rect x="420" y="932" width="176" height="122" rx="7" class="dev-ist hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <text x="498" y="952" text-anchor="middle" class="box-title">EV – Sicherung</text>',
            '      ' + h.exp_btn(572, 936, "el-ev", "▾"),
            '      <text x="508" y="967" text-anchor="middle" class="lbl-sm">el-sicherungskasten-kg</text>',
            '      <text x="430" y="994" class="lbl-xs">• nym52 → (2) 400 V ✓</text>',
            '      <text x="430" y="1008" class="lbl-xs">• nym54 → E9 400 V ✓</text>',
            '      <text x="430" y="1022" class="lbl-xs">• nym304 → EM-HK 230 V ✓</text>',
            '      <text x="430" y="1036" class="ok-txt">• nym311 → (1) 230 V ✓</text>',
            '    </g>',
            '    <g class="hz-col-body">',
            '      <text x="496" y="1007" text-anchor="middle" class="hz-col-title">EV Strom</text>',
            '      ' + h.exp_btn(572, 990, "el-ev", "▸"),
            '      <text x="508" y="1032" text-anchor="middle" class="hz-col-sub">400 V / 230 V ✓</text>',
            '    </g>',
            '  </g>',
            '  <g class="hz-node hz-exp" data-node="wp-em-hk" data-exp-id="wp-em-hk" data-exp-tier="3" data-y-exp="932" data-h-exp="122" data-y-col="984" data-h-col="70" data-expanded="true">',
            '    <rect x="632" y="932" width="212" height="122" rx="7" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <text x="728" y="952" text-anchor="middle" class="box-title">WP-EM HK (Erw.-Modul)</text>',
            '      ' + h.exp_btn(820, 936, "wp-em-hk", "▾"),
            '      <text x="738" y="967" text-anchor="middle" class="lbl-sm">wp-em-hk · CAN-Bus ↔ (2)</text>',
            '      <text x="642" y="988" class="lbl-xs">• Regelt HK 2 (EG): M2.2 &amp; MM2</text>',
            '      <text x="642" y="1002" class="ok-txt">• Eingänge: B6.2 &amp; F52 connected ✓</text>',
            '      ' + h.badge(642, 1020, 192, "Δ4/Δ5 ✓ (6/6 Ports)", "ok"),
            '    </g>',
            '    <g class="hz-col-body">',
            '      <text x="728" y="1007" text-anchor="middle" class="hz-col-title">WP-EM HK</text>',
            '      ' + h.exp_btn(820, 990, "wp-em-hk", "▸"),
            '      <text x="738" y="1032" text-anchor="middle" class="hz-col-sub">HK2 CAN · B6.2 / F52 ✓</text>',
            '    </g>',
            '  </g>',
        ])

    @staticmethod
    def _indoor_unit() -> str:
        h = HeatingSvgHelpers
        plates = "".join(
            '<line x1="%d" y1="1150" x2="%d" y2="1200" stroke="#F87171" stroke-width="1.2"/>' % (x, x)
            for x in range(446, 488, 7)
        )
        return "\n".join([
            '  <g class="hz-node hz-exp" data-node="wp-innengeraet" data-exp-id="wp-innengeraet" data-exp-tier="2" data-y-exp="1098" data-h-exp="248" data-y-col="1174" data-h-col="172" data-expanded="true">',
            '    <rect x="426" y="1098" width="230" height="248" rx="8" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-col-stubs">',
            '      <line x1="488" y1="1098" x2="488" y2="1174" class="cable-el"/>',
            '      <line x1="626" y1="1098" x2="626" y2="1174" class="cable-bus"/>',
            '    </g>',
            '    <g class="hz-exp-body">',
            '      <circle cx="448" cy="1120" r="13" fill="#0F172A"/>',
            '      <text x="448" y="1125" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">2</text>',
            '      <text x="468" y="1118" class="box-title">Innengerät WWP-HE</text>',
            '      <text x="468" y="1132" class="box-sub">Weishaupt WSB 8-A-RME-I</text>',
            '      ' + h.exp_btn(630, 1104, "wp-innengeraet", "▾"),
            # Internal schematic box: Verflüssiger (HD) + E-Heizstab + PWM-Pumpe + 3-Wege + MAG
            '      <rect x="436" y="1142" width="210" height="82" rx="6" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.1"/>',
            '      <rect x="442" y="1146" width="48" height="58" rx="4" class="hz-hd-zone"/>',
            '      ' + plates,
            '      <text x="466" y="1217" text-anchor="middle" class="hd-txt">Verflüssiger</text>',
            '      <path d="M 498,1160 L 506,1152 L 514,1168 L 522,1152 L 530,1168 L 538,1160" stroke="#D97706" stroke-width="1.8" fill="none" id="hz-eheater-coil"/>',
            '      <text x="518" y="1179" text-anchor="middle" class="lbl-xs">E-Stab</text>',
            '      <g id="hz-pump-wp" class="hz-spin">',
            '        <circle cx="518" cy="1202" r="10" fill="#FFFFFF" stroke="#DC2626" stroke-width="1.6"/>',
            '        <polygon points="518,1194 525,1207 511,1207" fill="#DC2626"/>',
            '      </g>',
            '      <text x="546" y="1205" class="lbl-xs">PWM+B10</text>',
            '      <polygon points="560,1153 560,1167 572,1160" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.2"/>',
            '      <polygon points="584,1153 584,1167 572,1160" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.2"/>',
            '      <polygon points="565,1173 579,1173 572,1161" fill="#FEF3C7" stroke="#D97706" stroke-width="1.2"/>',
            '      <text x="572" y="1186" text-anchor="middle" class="lbl-xs">3-Wege</text>',
            '      <rect x="610" y="1152" width="26" height="36" rx="10" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.3"/>',
            '      <line x1="610" y1="1170" x2="636" y2="1170" stroke="#0284C7" stroke-width="1" stroke-dasharray="2 2"/>',
            '      <text x="623" y="1200" text-anchor="middle" class="lbl-xs">MAG 18 l</text>',
            '      <text x="623" y="1212" text-anchor="middle" class="lbl-xs">SV 3 bar</text>',
            '      ' + h.live_chip(438, 1230, 206, "wp_mode_chip", "3-Wege: Heizen · SG 2"),
            '      ' + h.live_chip(438, 1252, 206, "wp_b10_chip", "B10: 0,62 m³/h · VL 38 °C"),
            '      <text x="438" y="1282" class="lbl-sm" data-val="e_heater_lbl">• E-Heizstab: 0,0 kW (2×3,5 kW)</text>',
            '      ' + h.badge(438, 1292, 206, "14/14 Ports connected ✓", "ok"),
            '      ' + h.badge(438, 1316, 206, "F51-Eingang für DG-Schutz", "red"),
            '    </g>',
            '    <g class="hz-col-body">',
            '      <circle cx="448" cy="1196" r="13" fill="#0F172A"/>',
            '      <text x="448" y="1201" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">2</text>',
            '      <text x="468" y="1200" class="hz-col-title">WP Innen</text>',
            '      ' + h.exp_btn(630, 1182, "wp-innengeraet", "▸"),
            '      ' + h.live_chip(436, 1218, 210, "wp_mode_chip", "3-Wege: Heizen · SG 2", large=True),
            '      ' + h.live_chip(436, 1250, 210, "wp_b10_chip", "B10: 0,62 m³/h · VL 38 °C", large=True),
            '      <text x="541" y="1296" text-anchor="middle" class="hz-col-sub">Verflüssiger (HD) · PWM · 3-Wege</text>',
            '      ' + h.badge(438, 1312, 206, "F51-Eingang (Nachrüsten)", "red"),
            '    </g>',
            '  </g>',
        ])
