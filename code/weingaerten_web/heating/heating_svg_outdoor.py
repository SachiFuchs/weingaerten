"""Outdoor unit (Außengerät WSB 8-A-RME-A) with sketched R32 refrigeration cycle."""
import logging
from typing import List

from .heating_svg_helpers import HeatingSvgHelpers

logger = logging.getLogger(__name__)


class HeatingSvgOutdoor:
    """Builds the Außen band: expandable outdoor unit with evaporator, compressor, 4WV and EEV."""

    @classmethod
    def render(cls) -> str:
        """Return SVG markup for the Außen band including the refrigeration cycle sketch."""
        h = HeatingSvgHelpers
        out: List[str] = [
            '  <rect x="28" y="882" width="332" height="656" rx="10" fill="#F0FDF4" stroke="#16A34A" stroke-width="1.4"/>',
            '  <rect x="28" y="882" width="332" height="30" rx="10" fill="#DCFCE7"/>',
            '  <rect x="28" y="902" width="332" height="10" fill="#DCFCE7"/>',
            '  <text x="44" y="902" class="band-title">AUSSENBEREICH (Ostseite)</text>',
            '  <g class="hz-node hz-exp" data-node="wp-aussengeraet" data-exp-id="wp-aussengeraet" data-exp-tier="2" data-y-exp="932" data-h-exp="334" data-y-col="1104" data-h-col="162" data-expanded="true">',
            '    <rect x="46" y="932" width="296" height="334" rx="9" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <circle cx="68" cy="954" r="13" fill="#0F172A"/>',
            '      <text x="68" y="959" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">1</text>',
            '      <text x="88" y="951" class="box-title">Außengerät WWP · R32 Kältekreis</text>',
            '      <text x="88" y="966" class="box-sub">WSB 8-A-RME-A · 1,30 kg R32 · Inverter</text>',
            '      ' + h.exp_btn(316, 938, "wp-aussengeraet", "▾"),
            cls._zones(),
            cls._evaporator_and_fan(),
            cls._compressor_and_valves(),
            cls._cycle_pipes(),
            cls._chips(),
            '    </g>',
            cls._compact_body(),
            '  </g>',
        ]
        logger.debug("Rendered outdoor unit with expandable R32 refrigeration cycle sketch")
        return "\n".join(out)

    @staticmethod
    def _compact_body() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '    <g class="hz-col-body">',
            '      <circle cx="68" cy="1126" r="13" fill="#0F172A"/>',
            '      <text x="68" y="1131" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">1</text>',
            '      <text x="88" y="1130" class="hz-col-title">WP Außen (R32)</text>',
            '      ' + h.exp_btn(316, 1112, "wp-aussengeraet", "▸"),
            '      ' + h.live_chip(56, 1148, 134, "cyc_nd_chip", "ND 6,9 bar / -6 °C", large=True),
            '      ' + h.live_chip(198, 1148, 134, "cyc_hd_chip", "HD 24,1 bar / 42 °C", large=True),
            '      ' + h.live_chip(56, 1180, 276, "wp_out_chip", "Mod: 58% · COP 3,8 · 3,4 kW", large=True),
            '      ' + h.live_chip(56, 1212, 276, "cyc_comp_chip", "Verdichter 64 Hz · EEV 60%", large=True),
            '      <text x="194" y="1256" text-anchor="middle" class="hz-col-sub">Verdampfer → Verdichter → Verflüssiger → EEV</text>',
            '    </g>',
        ])

    @staticmethod
    def _zones() -> str:
        return "\n".join([
            '      <rect x="54" y="978" width="150" height="200" rx="6" class="hz-nd-zone"/>',
            '      <text x="129" y="991" text-anchor="middle" class="nd-txt">NIEDERDRUCK (ND)</text>',
            '      <rect x="208" y="978" width="126" height="200" rx="6" class="hz-hd-zone"/>',
            '      <text x="271" y="991" text-anchor="middle" class="hd-txt">HOCHDRUCK (HD)</text>',
        ])

    @staticmethod
    def _evaporator_and_fan() -> str:
        fins = "".join(
            '<line x1="64" y1="%d" x2="90" y2="%d" stroke="#7DD3FC" stroke-width="1"/>' % (y, y)
            for y in range(1008, 1150, 7)
        )
        return "\n".join([
            '      <rect x="62" y="1002" width="30" height="150" rx="3" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.4"/>',
            '      ' + fins,
            '      <text x="0" y="0" transform="translate(104 1077) rotate(-90)" text-anchor="middle" class="nd-txt">Verdampfer (Lamellen-WT)</text>',
            '      <circle cx="152" cy="1060" r="32" fill="#FFFFFF" stroke="#64748B" stroke-width="1.8"/>',
            '      <g id="hz-fan-blades" class="hz-spin">',
            '        <circle cx="152" cy="1060" r="31" fill="transparent"/>',
            '        <ellipse cx="152" cy="1043" rx="6.5" ry="13" fill="#CBD5E1" stroke="#64748B"/>',
            '        <ellipse cx="152" cy="1043" rx="6.5" ry="13" transform="rotate(120 152 1060)" fill="#CBD5E1" stroke="#64748B"/>',
            '        <ellipse cx="152" cy="1043" rx="6.5" ry="13" transform="rotate(240 152 1060)" fill="#CBD5E1" stroke="#64748B"/>',
            '        <circle cx="152" cy="1060" r="7" fill="#475569"/>',
            '      </g>',
            '      <text x="152" y="1106" text-anchor="middle" class="lbl-xs">Ventilator (Außenluft)</text>',
        ])

    @staticmethod
    def _compressor_and_valves() -> str:
        return "\n".join([
            '      <rect x="222" y="1000" width="60" height="26" rx="4" fill="#FFFFFF" stroke="#334155" stroke-width="1.4"/>',
            '      <text x="252" y="1011" text-anchor="middle" class="lbl-b">4WV</text>',
            '      <text x="252" y="1022" text-anchor="middle" font-size="7.5" fill="#475569">Umschaltventil</text>',
            '      <circle cx="262" cy="1112" r="22" fill="#FFFFFF" stroke="#B91C1C" stroke-width="2"/>',
            '      <g id="hz-comp-rotor" class="hz-spin">',
            '        <path d="M 262,1112 m -12,0 a 12,12 0 1,1 24,0 a 9,9 0 1,1 -18,0 a 6,6 0 1,1 12,0 a 3,3 0 1,1 -6,0" fill="none" stroke="#B91C1C" stroke-width="1.6"/>',
            '      </g>',
            '      <text x="262" y="1148" text-anchor="middle" class="hd-txt">Kompressor</text>',
            '      <g class="hz-eev">',
            '        <polygon points="160,1155 160,1169 174,1162" fill="#FEF3C7" stroke="#B45309" stroke-width="1.3"/>',
            '        <polygon points="188,1155 188,1169 174,1162" fill="#FEF3C7" stroke="#B45309" stroke-width="1.3"/>',
            '        <line x1="166" y1="1172" x2="182" y2="1152" stroke="#B45309" stroke-width="1.3"/>',
            '        <text x="174" y="1149" text-anchor="middle" class="plan-txt">EEV</text>',
            '      </g>',
            '      <text x="120" y="1175" text-anchor="middle" class="lbl-xs">Expander (Drossel)</text>',
        ])

    @staticmethod
    def _cycle_pipes() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            "      " + h.flow_pts([(296, 1266), (296, 1162), (188, 1162)], "pipe-km-liq", "arr-kml", [0, 1], "km"),
            "      " + h.flow_pts([(160, 1162), (77, 1162), (77, 1152)], "pipe-km-nd", "arr-km-nd", [0], "km"),
            "      " + h.flow_pts([(77, 1002), (77, 996), (232, 996), (232, 1000)], "pipe-km-nd", "arr-km-nd", [1], "km"),
            "      " + h.flow_pts([(232, 1026), (232, 1112), (240, 1112)], "pipe-km-nd", "arr-km-nd", [0], "km"),
            "      " + h.flow_pts([(262, 1090), (262, 1026)], "pipe-km-hd", "arr-km-hd", [0], "km"),
            "      " + h.flow_pts([(282, 1013), (318, 1013), (318, 1266)], "pipe-km-hd", "arr-km-hd", [1], "km"),
        ])

    @staticmethod
    def _chips() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '      ' + h.live_chip(54, 1184, 116, "cyc_nd_chip", "ND 6,9 bar / -6 °C"),
            '      ' + h.live_chip(174, 1184, 112, "cyc_hd_chip", "HD 24,1 bar / 42 °C"),
            '      ' + h.live_chip(54, 1206, 232, "wp_out_chip", "Mod: 58% · COP 3,8 · 3,4 kW"),
            '      ' + h.live_chip(54, 1228, 232, "cyc_comp_chip", "Verdichter 64 Hz · EEV 60%"),
            '      <text x="170" y="1258" text-anchor="middle" class="lbl-xs" data-val="cyc_extra_lbl">Heißgas 68 °C · Sauggas -2 °C · Überh. 4,5 K</text>',
        ])
