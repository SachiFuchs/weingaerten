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

    @classmethod
    def _indoor_unit(cls) -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <g class="hz-node hz-exp" data-node="wp-innengeraet" data-exp-id="wp-innengeraet" data-exp-tier="2" data-y-exp="1098" data-h-exp="332" data-y-col="1240" data-h-col="190" data-expanded="true">',
            '    <rect x="426" y="1098" width="286" height="332" rx="8" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-col-stubs">',
            '      <line x1="488" y1="1098" x2="488" y2="1240" class="cable-el"/>',
            '      <line x1="626" y1="1098" x2="626" y2="1240" class="cable-bus"/>',
            '      <line x1="426" y1="1112" x2="426" y2="1240" class="cable-bus"/>',
            '      <line x1="712" y1="1104" x2="712" y2="1240" class="cable-red"/>',
            '    </g>',
            '    <g class="hz-exp-body">',
            '      <circle cx="448" cy="1120" r="13" fill="#0F172A"/>',
            '      <text x="448" y="1125" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">2</text>',
            '      <text x="468" y="1118" class="box-title">Innengerät WWP-HE</text>',
            '      <text x="468" y="1132" class="box-sub">Weishaupt WSB 8-A-RME-I · Hydraulik</text>',
            '      ' + h.exp_btn(686, 1104, "wp-innengeraet", "▾"),
            cls._indoor_zones(),
            cls._indoor_pipes(),
            cls._indoor_components(),
            cls._indoor_chips(),
            '    </g>',
            cls._indoor_compact_body(),
            '  </g>',
        ])

    @staticmethod
    def _indoor_zones() -> str:
        return "\n".join([
            '      <rect x="434" y="1142" width="80" height="170" rx="6" class="hz-hd-zone"/>',
            '      <text x="474" y="1154" text-anchor="middle" class="hd-txt">R32 HD</text>',
            '      <rect x="518" y="1142" width="186" height="170" rx="6" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.2"/>',
            '      <text x="611" y="1154" text-anchor="middle" font-size="9" font-weight="700" fill="#334155">HYDRAULIK · HEIZWASSER</text>',
        ])

    @staticmethod
    def _indoor_pipes() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            # R32 HD hot gas in (top of Verflüssiger) & HD liquid out (bottom of Verflüssiger)
            "      " + h.flow_pts([(426, 1338), (438, 1338), (438, 1180), (464, 1180)], "pipe-km-hd", "arr-km-hd", [1], "km"),
            "      " + h.flow_pts([(464, 1256), (450, 1256), (450, 1372), (426, 1372)], "pipe-km-liq", "arr-kml", [1], "km"),
            # Internal Vorlauf: Verflüssiger -> E-Stab -> 3-Wege-Ventil
            "      " + h.flow_pts([(506, 1180), (530, 1180)], "pipe-vl", "arr-vl-sm", [0], "wp-int"),
            "      " + h.flow_pts([(574, 1180), (626, 1180)], "pipe-vl", "arr-vl-sm", [0], "wp-int"),
            # 3-Wege -> Primär-VL (HZ) & Speicher-VL (WW with bridge hop over Primär-RL)
            "      " + h.flow_pts([(650, 1180), (698, 1180), (698, 1248), (712, 1248)], "pipe-vl", "arr-vl-sm", [0, 1], "primary"),
            # Primär-RL & Speicher-RL -> T-junction -> PWM-Pumpe -> Verflüssiger bottom
            "      " + h.flow_pts([(712, 1274), (684, 1274)], "pipe-rl", "arr-rl-sm", [0], "primary"),
            "      " + h.flow_pts([(684, 1430), (684, 1274)], "pipe-rl", "arr-rl-sm", [0], "dhw"),
            '      <circle cx="684" cy="1274" r="3.2" fill="#2563EB"/>',
            "      " + h.flow_pts([(684, 1274), (614, 1274)], "pipe-rl", "arr-rl-sm", [0], "wp-int"),
            "      " + h.flow_pts([(591, 1274), (526, 1274), (526, 1256), (506, 1256)], "pipe-rl", "arr-rl-sm", [0], "wp-int"),
            # DHW-VL drawn after Primär-RL with a clean semicircular bridge hop at (698, 1274)
            '      <path d="M 638,1192 L 638,1258 L 698,1258 L 698,1268 A 6,6 0 0,1 698,1280 L 698,1430" stroke="#F8FAFC" stroke-width="6.5" fill="none"/>',
            '      <path d="M 638,1192 L 638,1258 L 698,1258 L 698,1268 A 6,6 0 0,1 698,1280 L 698,1430" class="pipe-vl" data-pipe="dhw"/>',
            '      <line x1="638" y1="1220" x2="638" y2="1228" class="pipe-vl" marker-end="url(#arr-vl-sm)" data-pipe="dhw"/>',
            '      <line x1="664" y1="1258" x2="672" y2="1258" class="pipe-vl" marker-end="url(#arr-vl-sm)" data-pipe="dhw"/>',
            '      <line x1="698" y1="1352" x2="698" y2="1360" class="pipe-vl" marker-end="url(#arr-vl-sm)" data-pipe="dhw"/>',
            # MAG 18 l / SV 3 bar static expansion branch on internal RL
            '      <line x1="544" y1="1246" x2="544" y2="1274" stroke="#0284C7" stroke-width="1.8"/>',
            '      <circle cx="544" cy="1274" r="2.8" fill="#0284C7"/>',
        ])

    @staticmethod
    def _indoor_components() -> str:
        plates = "".join(
            '<line x1="%d" y1="1174" x2="%d" y2="1262" stroke="#F87171" stroke-width="1.1"/>' % (x, x)
            for x in range(470, 504, 6)
        )
        return "\n".join([
            # Verflüssiger (Platten-WT)
            '      <rect x="464" y="1168" width="42" height="100" rx="4" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.4"/>',
            '      ' + plates,
            '      <text x="485" y="1281" text-anchor="middle" class="hd-txt">Verflüssiger</text>',
            '      <text x="485" y="1292" text-anchor="middle" class="lbl-xs">(Platten-WT)</text>',
            # E-Heizstab (2x3,5 kW) in Vorlauf
            '      <rect x="530" y="1170" width="44" height="20" rx="4" fill="#FFFBEB" stroke="#D97706" stroke-width="1.1"/>',
            '      <path d="M 534,1180 L 539,1173 L 545,1187 L 551,1173 L 557,1187 L 563,1173 L 569,1180" stroke="#94A3B8" stroke-width="1.6" fill="none" id="hz-eheater-coil"/>',
            '      <text x="552" y="1201" text-anchor="middle" class="lbl-xs">E-Stab</text>',
            # 3-Wege-Umschaltventil (HZ / WW)
            '      <polygon points="626,1173 626,1187 638,1180" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.2"/>',
            '      <polygon id="hz-3way-hz" points="650,1173 650,1187 638,1180" fill="#DC2626" stroke="#991B1B" stroke-width="1.2"/>',
            '      <polygon id="hz-3way-ww" points="631,1192 645,1192 638,1180" fill="#F1F5F9" stroke="#94A3B8" stroke-width="1.2"/>',
            '      <text x="638" y="1168" text-anchor="middle" class="lbl-xs">3-Wege</text>',
            '      <text x="672" y="1173" text-anchor="middle" font-size="7.5" font-weight="700" fill="#B91C1C">HZ</text>',
            '      <text x="651" y="1204" text-anchor="middle" font-size="7.5" font-weight="700" fill="#C2410C">WW</text>',
            # MAG 18 l + SV 3 bar
            '      <rect x="532" y="1214" width="24" height="32" rx="9" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.3"/>',
            '      <line x1="532" y1="1230" x2="556" y2="1230" stroke="#0284C7" stroke-width="1" stroke-dasharray="2 2"/>',
            '      <text x="562" y="1227" class="lbl-xs">MAG 18 l</text>',
            '      <text x="562" y="1239" class="lbl-xs">SV 3 bar</text>',
            # PWM-Umwälzpumpe + B10 in Rücklauf
            '      <g id="hz-pump-wp" class="hz-spin">',
            '        <circle cx="602" cy="1274" r="11" fill="#FFFFFF" stroke="#2563EB" stroke-width="1.6"/>',
            '        <polygon points="594,1274 607,1267 607,1281" fill="#2563EB"/>',
            '      </g>',
            '      <text x="602" y="1299" text-anchor="middle" class="lbl-xs">PWM + B10</text>',
        ])

    @staticmethod
    def _indoor_chips() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '      ' + h.live_chip(462, 1322, 212, "wp_mode_chip", "3-Wege: Heizen · SG 2"),
            '      ' + h.live_chip(462, 1343, 212, "wp_b10_chip", "B10: 0,62 m³/h · VL 38 °C"),
            '      <text x="462" y="1374" class="lbl-sm" data-val="e_heater_lbl">• E-Heizstab: 0,0 kW (2×3,5 kW)</text>',
            '      ' + h.badge(462, 1382, 212, "14/14 Ports connected ✓", "ok"),
            '      ' + h.badge(462, 1404, 212, "F51-Eingang für DG-Schutz", "red"),
        ])

    @staticmethod
    def _indoor_compact_body() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '    <g class="hz-col-body">',
            '      <circle cx="448" cy="1262" r="13" fill="#0F172A"/>',
            '      <text x="448" y="1267" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">2</text>',
            '      <text x="468" y="1266" class="hz-col-title">WP Innen</text>',
            '      ' + h.exp_btn(686, 1248, "wp-innengeraet", "▸"),
            '      ' + h.live_chip(438, 1286, 262, "wp_mode_chip", "3-Wege: Heizen · SG 2", large=True),
            '      ' + h.live_chip(438, 1318, 262, "wp_b10_chip", "B10: 0,62 m³/h · VL 38 °C", large=True),
            '      <text x="569" y="1364" text-anchor="middle" class="hz-col-sub">RL → PWM+B10 → Verflüssiger → E-Stab → 3-Wege</text>',
            '      ' + h.badge(462, 1380, 212, "F51-Eingang (Nachrüsten)", "red"),
            '    </g>',
        ])
