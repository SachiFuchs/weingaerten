"""Connecting pipes, electrical/bus cables and legend footer of the interactive heating SVG."""
import logging
from typing import List, Tuple

from .heating_svg_helpers import HeatingSvgHelpers
from .heating_svg_lower import EG_COLS

logger = logging.getLogger(__name__)


class HeatingSvgPipes:
    """Builds all orthogonal pipe/cable connections and the bottom legend bar."""

    @classmethod
    def render(cls, eg_ports: List[Tuple[int, int, int]]) -> str:
        """Return SVG markup for EG fan-out pipes, Keller/Außen lines and legend."""
        return "\n".join([
            cls._eg_fanout(eg_ports),
            cls._hydraulic_pipes(),
            cls._cables_and_bus(),
            cls._legend(),
        ])

    @staticmethod
    def _eg_fanout(eg_ports: List[Tuple[int, int, int]]) -> str:
        """Route all 14 EG VL/RL circuit lines without crossings via monotonic river routing."""
        h = HeatingSvgHelpers
        # Right-going lines (x_top <= x_bot) nest rightmost-on-top; left-going nest leftmost-on-top.
        right_lines: List[Tuple[int, int, str, str, str]] = []
        left_lines: List[Tuple[int, int, str, str, str]] = []
        for (hk_num, tx_vl, tx_rl), mx in zip(eg_ports, EG_COLS):
            pid = "eg-hk%d" % hk_num
            vl_entry = (tx_vl, mx, "pipe-vl-hk", "arr-vl-sm", pid)
            rl_entry = (tx_rl, mx + 12, "pipe-rl-hk", "arr-rl-sm", pid)
            (right_lines if tx_vl <= mx else left_lines).append(vl_entry)
            (right_lines if tx_rl <= mx + 12 else left_lines).append(rl_entry)

        right_lines.sort(key=lambda item: item[0], reverse=True)
        left_lines.sort(key=lambda item: item[0])

        out: List[str] = []
        for rank, (x_top, x_bot, cls_name, marker, pid) in enumerate(right_lines):
            y_track = 735 + rank * 7
            pts = (
                [(x_bot, 968), (x_bot, y_track), (x_top, y_track), (x_top, 726)]
                if cls_name == "pipe-vl-hk"
                else [(x_top, 726), (x_top, y_track), (x_bot, y_track), (x_bot, 1024)]
            )
            out.append("  " + h.flow_pts(pts, cls_name, marker, [1], pid))
        for rank, (x_top, x_bot, cls_name, marker, pid) in enumerate(left_lines):
            y_track = 742 + rank * 7
            pts = (
                [(x_bot, 968), (x_bot, y_track), (x_top, y_track), (x_top, 726)]
                if cls_name == "pipe-vl-hk"
                else [(x_top, 726), (x_top, y_track), (x_bot, y_track), (x_bot, 1024)]
            )
            out.append("  " + h.flow_pts(pts, cls_name, marker, [1], pid))
        out.append('  <text x="1690" y="866" text-anchor="start" class="lbl-xs">← 7× Einzel-VL (T1–T7) &amp; 7× Einzel-RL (V1–V7) · PE-RT 14×2</text>')
        return "\n".join(out)

    @staticmethod
    def _hydraulic_pipes() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            # Refrigerant km2 (HD hot gas 5/8") & km1 (HD liquid 1/4") between (1), HRD 150 and (2)
            "  " + h.flow_pts([(318, 1266), (318, 1318)], "pipe-km-hd", "arr-km-hd", [0], "km"),
            "  " + h.flow_pts([(400, 1338), (426, 1338)], "pipe-km-hd", "arr-km-hd", [0], "km"),
            '  <text x="324" y="1290" class="hd-txt">5/8&quot; Gas</text>',
            '  <text x="324" y="1302" class="lbl-xs">km2 HD ✓</text>',
            "  " + h.flow_pts([(426, 1372), (400, 1372)], "pipe-km-liq", "arr-kml", [0], "km"),
            "  " + h.flow_pts([(296, 1318), (296, 1266)], "pipe-km-liq", "arr-kml", [0], "km"),
            '  <text x="290" y="1290" text-anchor="end" class="plan-txt">1/4&quot; flüssig</text>',
            '  <text x="290" y="1302" text-anchor="end" class="lbl-xs">km1 HD Δ1 ✓</text>',
            # Primary (2) <-> (4)
            "  " + h.flow_pts([(712, 1248), (902, 1248)], "pipe-vl", "arr-vl", [0], "primary"),
            '  <text x="807" y="1240" text-anchor="middle" class="vl-txt" data-val="prim_vl_lbl">Primär-VL · Cu 28</text>',
            "  " + h.flow_pts([(902, 1274), (712, 1274)], "pipe-rl", "arr-rl", [0], "primary"),
            '  <text x="807" y="1288" text-anchor="middle" class="rl-txt" data-val="prim_rl_lbl">Primär-RL · Cu 28</text>',
            # VE & KW (easyfil sits directly beneath Verteilerbalken (4))
            "  " + h.flow_pts([(985, 1334), (985, 1316)], "pipe-kw", "arr-kw", [0], "ve"),
            "  " + h.flow_pts([(1374, 1404), (1068, 1404)], "pipe-kw", "arr-kw", [0], "ve"),
            '  <text x="1221" y="1398" text-anchor="middle" class="kw-txt">VE-Zulauf Cu 18 ← VE-T-Abzweig (Δ6 ✓)</text>',
            # DHW coil (2) <-> (3): VL nested inside RL for zero self-crossings
            "  " + h.flow_pts([(698, 1430), (698, 1482), (1654, 1482), (1654, 1204), (1694, 1204)], "pipe-vl", "arr-vl", [1, 2], "dhw"),
            '  <text x="1176" y="1475" text-anchor="middle" class="vl-txt">Speicherladekreis VL (wtvl) · Cu 28×1,5 ✓</text>',
            "  " + h.flow_pts([(1694, 1284), (1672, 1284), (1672, 1506), (684, 1506), (684, 1430)], "pipe-rl", "arr-rl", [2, 1], "dhw"),
            '  <text x="1176" y="1501" text-anchor="middle" class="rl-txt">Speicherladekreis RL (wtrl) · Cu 28×1,5 ✓</text>',
            # Balken (4) <-> (6) HK1 left & (5) HK2 right
            "  " + h.flow_pts([(972, 1212), (972, 1186)], "pipe-vl", "arr-vl", [0], "hk1"),
            "  " + h.flow_pts([(1028, 1186), (1028, 1212)], "pipe-rl", "arr-rl", [0], "hk1"),
            "  " + h.flow_pts([(1198, 1212), (1198, 1186)], "pipe-vl", "arr-vl", [0], "hk2"),
            "  " + h.flow_pts([(1254, 1186), (1254, 1212)], "pipe-rl", "arr-rl", [0], "hk2"),
            # HK2 (5, right) -> HKV EG: zero crossings with HK1!
            "  " + h.flow_pts([(1198, 1044), (1198, 1012), (1362, 1012), (1362, 977), (1392, 977)], "pipe-vl", "arr-vl", [1], "hk2"),
            "  " + h.flow_pts([(1392, 1031), (1254, 1031), (1254, 1044)], "pipe-rl", "arr-rl", [0], "hk2"),
            '  <text x="1280" y="1007" text-anchor="middle" class="vl-txt" data-val="hk2_pipe_lbl">HK2 VL/RL → HKV EG</text>',
            # HK1 (6, left) -> HKV DG: routes left of F51/groups, zero crossings with HK2!
            "  " + h.flow_pts([(972, 1044), (972, 1016), (882, 1016), (882, 842), (64, 842), (64, 345), (128, 345)], "pipe-vl", "arr-vl", [3, 4], "hk1"),
            '  <path d="M 128,275 L 46,275 L 46,858 L 868,858 L 868,1030 L 966,1030 A 6,6 0 0,1 978,1030 L 1028,1030 L 1028,1044" stroke="#F8FAFC" stroke-width="6.5" fill="none"/>',
            '  <path d="M 128,275 L 46,275 L 46,858 L 868,858 L 868,1030 L 966,1030 A 6,6 0 0,1 978,1030 L 1028,1030 L 1028,1044" class="pipe-rl" data-pipe="hk1"/>',
            '  <line x1="46" y1="560" x2="46" y2="572" class="pipe-rl" marker-end="url(#arr-rl)" data-pipe="hk1"/>',
            '  <line x1="460" y1="858" x2="472" y2="858" class="pipe-rl" marker-end="url(#arr-rl)" data-pipe="hk1"/>',
            '  <text x="460" y="837" text-anchor="middle" class="vl-txt" data-val="hk1_pipe_vl">HK1 (DG) VL: Cu 22 → Alu-VBR 16 mm → HKV DG</text>',
            '  <text x="460" y="872" text-anchor="middle" class="rl-txt" data-val="hk1_pipe_rl">HK1 (DG) RL: HKV DG → Alu-VBR 16 mm → Pumpengruppe (6)</text>',
            # TW WW & KW
            "  " + h.flow_pts([(1805, 1110), (1805, 950), (1910, 950)], "pipe-ww", "arr-ww", [0], "ww"),
            '  <text x="1858" y="942" text-anchor="middle" class="ww-txt">WW → Schacht</text>',
            "  " + h.flow_pts([(1618, 1384), (1694, 1384)], "pipe-kw", "arr-kw", [0], "kw"),
            '  <text x="1656" y="1377" text-anchor="middle" class="kw-txt">KW ✓</text>',
        ])

    @staticmethod
    def _cables_and_bus() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            "  " + h.flow_pts([(86, 1266), (86, 1404), (278, 1404)], "cable-bus", "arr-bus", [1]),
            '  <path d="M 400,1404 L 426,1404" class="cable-bus"/>',
            '  <text x="182" y="1418" text-anchor="middle" class="bus-txt">LIYCY 2×0,75 (Δ5 ✓)</text>',
            # 230 V Außengerät directly from EV to (1) without crossing HRD 150 bundle
            "  " + h.flow_pts([(420, 996), (342, 996)], "cable-el", "arr-el", [0]),
            '  <text x="381" y="989" text-anchor="middle" class="el-txt">230 V (Δ5 ✓)</text>',
            # Weichenfühler B2 sits directly right of (2)
            "  " + h.flow_pts([(730, 1356), (712, 1356)], "cable-bus", "arr-bus", [0]),
            "  " + h.flow_pts([(488, 1054), (488, 1098)], "cable-el", "arr-el", [0]),
            "  " + h.flow_pts([(596, 990), (632, 990)], "cable-el", "arr-el", [0]),
            "  " + h.flow_pts([(626, 1098), (626, 1072), (738, 1072), (738, 1054)], "cable-bus", "arr-bus", [1]),
            # EV -> E9 runs below DHW RL (y=1524) and enters WAS 200 from bottom
            '  <path d="M 420,1036 L 408,1036 L 408,1524 L 1827,1524 L 1827,1430" class="cable-el" marker-end="url(#arr-el)"/>',
            '  <text x="1120" y="1535" text-anchor="middle" class="el-txt">EV → E9: NYM-J 5×2,5 (400 V) ✓ · Fühler B3 → (2).b3 ✓</text>',
            # WP-EM HK -> F52, B6.2 & Mischermodul (5) along y=1002 (between F51/F52 and HK1/HK2 pipes)
            '  <path d="M 844,1002 L 1298,1002 M 1170,1002 L 1170,990 M 1298,1002 L 1298,990 M 1120,1002 L 1120,1054 L 1128,1054" class="cable-bus"/>',
            '  <path d="M 402,590 L 414,590 L 414,1112 L 426,1112" class="cable-bus"/>',
            # F51 (above 6) + M1 (6) -> Innengerät (2)
            '  <path d="M 902,960 L 854,960 L 854,1104 L 712,1104 M 854,1104 L 902,1104" class="cable-red"/>',
            '  <text x="783" y="1096" text-anchor="middle" class="warn-txt">F51 (NACHRÜSTEN) + M1 → (2)</text>',
        ])

    @staticmethod
    def _legend() -> str:
        return "\n".join([
            '  <rect x="28" y="1552" width="1904" height="96" rx="8" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.3"/>',
            '  <text x="44" y="1572" class="box-title">Legende &amp; Interaktion (Klick auf beliebige Komponente, Ventil V1–V7, Fühler oder Heizkreis öffnet den Inspektor):</text>',
            '  <line x1="44" y1="1596" x2="88" y2="1596" class="pipe-vl" marker-end="url(#arr-vl)"/>',
            '  <text x="96" y="1600" class="lbl-sm">Vorlauf (VL) · animiert bei Durchfluss</text>',
            '  <line x1="310" y1="1596" x2="354" y2="1596" class="pipe-rl" marker-end="url(#arr-rl)"/>',
            '  <text x="362" y="1600" class="lbl-sm">Rücklauf (RL)</text>',
            '  <line x1="440" y1="1596" x2="466" y2="1596" class="pipe-km-hd"/>',
            '  <line x1="470" y1="1596" x2="496" y2="1596" class="pipe-km-nd"/>',
            '  <text x="504" y="1600" class="lbl-sm">R32 Hochdruck / Niederdruck</text>',
            '  <line x1="704" y1="1596" x2="748" y2="1596" class="pipe-ww"/>',
            '  <text x="756" y="1600" class="lbl-sm">Warmwasser / Kaltwasser</text>',
            '  <line x1="910" y1="1596" x2="954" y2="1596" class="cable-bus"/>',
            '  <text x="962" y="1600" class="lbl-sm">Fühler / CAN / LIYCY</text>',
            '  <rect x="1110" y="1586" width="24" height="16" rx="3" class="retrofit-box"/>',
            '  <text x="1142" y="1598" class="warn-txt">ROT = F51 Nachrüstung (Δ3) / Alarm bei Übertemperatur</text>',
            '  <text x="44" y="1628" class="lbl-xs">TGA-Status: 0 Fehler · 0 Heizungs-Warnungen · Δ1, Δ4, Δ5, Δ6, Δ8 korrigiert · Δ2 ok · Δ7 belassen · Δ3 F51 ROT nachzurüsten</text>',
        ])
