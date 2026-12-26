"""Band 2 (Erdgeschoss / Schlüter Bekotec FBH) with expandable/collapsible SVG boxes."""
import logging
from typing import List, Tuple
from xml.sax.saxutils import escape

from .heating_svg_helpers import HeatingSvgHelpers

logger = logging.getLogger(__name__)


class HeatingSvgEg:
    """Builds the Erdgeschoss band with anchor-edge collapsible room and sensor boxes."""

    @classmethod
    def render(cls) -> Tuple[str, List[Tuple[int, int, int]]]:
        """Return ``(svg_markup, eg_circuit_ports)`` for Band 2 (EG)."""
        h = HeatingSvgHelpers
        ports: List[Tuple[int, int, int]] = []
        out: List[str] = [
            '  <rect x="28" y="492" width="1904" height="334" rx="10" fill="#F8FAFC" stroke="#0284C7" stroke-width="1.4"/>',
            '  <rect x="28" y="492" width="1904" height="30" rx="10" fill="#E0F2FE"/>',
            '  <rect x="28" y="512" width="1904" height="10" fill="#E0F2FE"/>',
            '  <text x="86" y="512" class="band-title">ERDGESCHOSS (±0,00 m OKFF) · Heizkreis 2 (gemischt) · Schlüter Bekotec EN 23F FBH (7 HK · 37,74 m²)</text>',
            '  ' + h.live_chip(1590, 498, 326, "hk2_summary", "VL 30,5 °C · RL 26,2 °C · 5,2 l/min · 1.650 W"),
            cls._shaft_and_b1(),
        ]
        wz_svg, wz_ports = cls._wohnzimmer()
        out.append(wz_svg)
        ports.extend(wz_ports)
        other_svg, other_ports = cls._other_rooms()
        out.append(other_svg)
        ports.extend(other_ports)
        logger.debug("Rendered EG SVG band with %d circuit ports", len(ports))
        return "\n".join(out), ports

    @staticmethod
    def _shaft_and_b1() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            '  <rect x="86" y="534" width="148" height="206" rx="8" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.3" stroke-dasharray="5 3"/>',
            '  <text x="160" y="554" text-anchor="middle" class="box-title">SO-Schacht (EG)</text>',
            '  <text x="160" y="569" text-anchor="middle" class="lbl-xs">Durchgang Keller ↔ DG</text>',
            '  <text x="160" y="595" text-anchor="middle" class="vl-txt">← HK1 VL (16 mm)</text>',
            '  <text x="160" y="609" text-anchor="middle" class="rl-txt">← HK1 RL (16 mm)</text>',
            '  <text x="160" y="646" text-anchor="middle" class="kw-txt">TW: PP-R DN 20 KW ✓</text>',
            '  <text x="160" y="660" text-anchor="middle" class="ww-txt">TW: PP-R DN 20 WW ✓</text>',
            '  <rect x="94" y="678" width="132" height="48" rx="5" fill="#F1F5F9" stroke="#94A3B8"/>',
            '  <text x="160" y="694" text-anchor="middle" class="lbl-b">Übergang Keller:</text>',
            '  <text x="160" y="708" text-anchor="middle" class="lbl-xs">Cu 22 → Alu-VBR 16</text>',
            '  <g class="hz-node hz-exp" data-node="wp-fuehler-b1" data-exp-id="wp-fuehler-b1" data-exp-tier="3" data-y-exp="534" data-h-exp="118" data-y-col="552" data-h-col="72" data-expanded="true">',
            '    <rect x="246" y="534" width="156" height="118" rx="8" class="dev-plan hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <text x="314" y="553" text-anchor="middle" class="box-title">Außenfühler B1</text>',
            '      ' + h.exp_btn(378, 538, "wp-fuehler-b1", "▾"),
            '      <text x="324" y="567" text-anchor="middle" class="lbl-xs">wp-fuehler-b1 (NTC 2k)</text>',
            '      ' + h.live_chip(260, 576, 128, "b1_temp", "AT: +2,0 °C"),
            '      ' + h.badge(254, 602, 140, "Δ5: Kabel → (2).b1 ✓", "ok"),
            '      <text x="324" y="636" text-anchor="middle" class="lbl-xs">Nordwand EG · Klick = ändern</text>',
            '    </g>',
            '    <g class="hz-col-body">',
            '      <text x="310" y="572" text-anchor="middle" class="hz-col-title">B1 Außen</text>',
            '      ' + h.exp_btn(378, 557, "wp-fuehler-b1", "▸"),
            '      ' + h.live_chip(256, 586, 136, "b1_temp", "AT: +2,0 °C", large=True),
            '    </g>',
            '  </g>',
            '  <rect x="246" y="662" width="156" height="78" rx="6" fill="#F1F5F9" stroke="#CBD5E1"/>',
            '  <text x="324" y="679" text-anchor="middle" class="lbl-b">Ohne FBH im EG:</text>',
            '  <text x="324" y="694" text-anchor="middle" class="lbl-xs">• Winterraum (7,96 m²)</text>',
            '  <text x="324" y="708" text-anchor="middle" class="lbl-xs">• Treppe · Kammer</text>',
        ])

    @staticmethod
    def _wohnzimmer() -> Tuple[str, List[Tuple[int, int, int]]]:
        h = HeatingSvgHelpers
        ports: List[Tuple[int, int, int]] = []
        wz_specs = [
            (1, "HK 1 – WZ Nord", "6,76 m² · 52,6 m", "spiral"),
            (2, "HK 2 – WZ SW", "5,65 m² · 46,2 m", "meander"),
            (3, "HK 3 – WZ Süd", "5,65 m² · 44,7 m", "meander"),
            (4, "HK 4 – WZ Ost", "5,48 m² · 46,6 m", "spiral"),
        ]
        exp_cards: List[str] = []
        col_cards: List[str] = []
        for idx, (num, title, stat, pat) in enumerate(wz_specs):
            bx = 448 + idx * 182
            exp_cards.extend([
                '      <g class="hz-node" data-node="eg-hk%d">' % num,
                '        <rect x="%d" y="564" width="172" height="154" rx="6" fill="#FFFFFF" stroke="#BAE6FD" stroke-width="1.2"/>' % bx,
                '        <text x="%d" y="580" text-anchor="middle" class="lbl-b">%s</text>' % (bx + 86, escape(title)),
                '        ' + h.live_chip(bx + 10, 586, 152, "eg_hk%d_chip" % num, "80% · 0,9 l/m · 300 W"),
                '        ' + h.fbh_coil(bx + 26, 608, 120, 50, pat),
                '        <text x="%d" y="674" text-anchor="middle" class="lbl-sm">%s</text>' % (bx + 86, stat),
                '        <text x="%d" y="711" text-anchor="middle" class="vl-txt">↑VL%d</text>' % (bx + 56, num),
                '        <text x="%d" y="711" text-anchor="middle" class="rl-txt">↓RL%d</text>' % (bx + 116, num),
                '      </g>',
            ])
            col_cards.extend([
                '      <g class="hz-node" data-node="eg-hk%d">' % num,
                '        <rect x="%d" y="654" width="172" height="62" rx="5" fill="#FFFFFF" stroke="#BAE6FD" stroke-width="1.2"/>' % bx,
                '        <text x="%d" y="670" text-anchor="middle" class="box-title">HK %d</text>' % (bx + 86, num),
                '        ' + h.live_chip(bx + 8, 678, 156, "eg_hk%d_chip" % num, "80% · 0,9 l/m · 300 W"),
                '        <text x="%d" y="711" text-anchor="middle" class="vl-txt">↑VL%d</text>' % (bx + 56, num),
                '        <text x="%d" y="711" text-anchor="middle" class="rl-txt">↓RL%d</text>' % (bx + 116, num),
                '      </g>',
            ])
            ports.append((num, bx + 56, bx + 116))
        out = [
            '  <g class="hz-exp" data-exp-id="eg-wz" data-exp-tier="3" data-y-exp="534" data-h-exp="192" data-y-col="616" data-h-col="110" data-expanded="true">',
            '    <rect x="436" y="534" width="744" height="192" rx="8" class="room-box hz-exp-frame"/>',
            '    <g class="hz-exp-body">',
            '      <rect x="436" y="534" width="744" height="24" rx="8" fill="#F0F9FF"/>',
            '      <text x="450" y="550" class="box-title">Wohnzimmer (29,95 m²) · HK 1–HK 4 · 23,55 m² beheizt · 190,1 m PE-RT 14×2</text>',
            '      ' + h.exp_btn(1154, 537, "eg-wz", "▾"),
            *exp_cards,
            '    </g>',
            '    <g class="hz-col-body">',
            '      <rect x="436" y="616" width="744" height="28" rx="8" fill="#F0F9FF"/>',
            '      <text x="450" y="635" class="hz-col-title">Wohnzimmer (29,95 m²) · HK 1–4</text>',
            '      ' + h.exp_btn(1154, 621, "eg-wz", "▸"),
            *col_cards,
            '    </g>',
            '  </g>',
        ]
        return "\n".join(out), ports

    @staticmethod
    def _other_rooms() -> Tuple[str, List[Tuple[int, int, int]]]:
        h = HeatingSvgHelpers
        ports: List[Tuple[int, int, int]] = []
        other_eg = [
            (5, 1194, 232, "Küche (7,08 m²)", "HK 5 · 6,59 m² · 42,7 m"),
            (6, 1440, 232, "Bad EG (4,11 m²)", "HK 6 · 3,09 m² · VA 10"),
            (7, 1686, 230, "Flur (8,34 m²)", "HK 7 · 4,51 m² · 26,7 m"),
        ]
        out: List[str] = []
        for num, rx, rw, rtitle, stat in other_eg:
            exp_id = "eg-hk%d" % num
            out.extend([
                '  <g class="hz-node hz-exp" data-node="%s" data-exp-id="%s" data-exp-tier="3" data-y-exp="534" data-h-exp="192" data-y-col="616" data-h-col="110" data-expanded="true">' % (exp_id, exp_id),
                '    <rect x="%d" y="534" width="%d" height="192" rx="8" class="room-box hz-exp-frame"/>' % (rx, rw),
                '    <g class="hz-exp-body">',
                '      <rect x="%d" y="534" width="%d" height="24" rx="8" fill="#F0F9FF"/>' % (rx, rw),
                '      <text x="%.1f" y="550" text-anchor="middle" class="box-title">%s</text>' % (rx + rw / 2.0 - 8, escape(rtitle)),
                '      ' + h.exp_btn(rx + rw - 24, 537, exp_id, "▾"),
                '      ' + h.live_chip(rx + 14, 566, rw - 28, "eg_hk%d_chip" % num, "75% · 0,8 l/m · 240 W"),
                '      ' + h.fbh_coil(rx + 48, 594, rw - 96, 56, "spiral"),
                '      <text x="%.1f" y="672" text-anchor="middle" class="lbl-sm">%s</text>' % (rx + rw / 2.0, escape(stat)),
                '      <text x="%d" y="715" text-anchor="middle" class="vl-txt">↑VL%d</text>' % (rx + 76, num),
                '      <text x="%d" y="715" text-anchor="middle" class="rl-txt">↓RL%d</text>' % (rx + rw - 76, num),
                '    </g>',
                '    <g class="hz-col-body">',
                '      <rect x="%d" y="616" width="%d" height="28" rx="8" fill="#F0F9FF"/>' % (rx, rw),
                '      <text x="%.1f" y="635" text-anchor="middle" class="hz-col-title">%s</text>' % (rx + rw / 2.0 - 8, escape(rtitle.split(" ")[0] + " · HK " + str(num))),
                '      ' + h.exp_btn(rx + rw - 24, 621, exp_id, "▸"),
                '      ' + h.live_chip(rx + 12, 656, rw - 24, "eg_hk%d_chip" % num, "75% · 0,8 l/m · 240 W", large=True),
                '      <text x="%d" y="714" text-anchor="middle" class="vl-txt">↑VL%d</text>' % (rx + 76, num),
                '      <text x="%d" y="714" text-anchor="middle" class="rl-txt">↓RL%d</text>' % (rx + rw - 76, num),
                '    </g>',
                '  </g>',
            ])
            ports.append((num, rx + 76, rx + rw - 76))
        return "\n".join(out), ports
