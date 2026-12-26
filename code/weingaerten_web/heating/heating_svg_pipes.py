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
        h = HeatingSvgHelpers
        out: List[str] = []
        for idx, ((hk_num, tx_vl, tx_rl), mx) in enumerate(zip(eg_ports, EG_COLS)):
            y_vl = 736 + idx * 12
            y_rl = 741 + idx * 12
            pid = "eg-hk%d" % hk_num
            out.append("  " + h.flow_pts([(mx, 968), (mx, y_vl), (tx_vl, y_vl), (tx_vl, 726)],
                                         "pipe-vl-hk", "arr-vl-sm", [1], pid))
            out.append("  " + h.flow_pts([(tx_rl, 726), (tx_rl, y_rl), (mx + 12, y_rl), (mx + 12, 1024)],
                                         "pipe-rl-hk", "arr-rl-sm", [1], pid))
        out.append('  <text x="1690" y="866" text-anchor="start" class="lbl-xs">← 7× Einzel-VL (T1–T7) &amp; 7× Einzel-RL (V1–V7) · PE-RT 14×2</text>')
        return "\n".join(out)

    @staticmethod
    def _hydraulic_pipes() -> str:
        h = HeatingSvgHelpers
        return "\n".join([
            # Refrigerant km2 (HD hot gas 5/8") & km1 (HD liquid 1/4") between (1), HRD 150 and (2)
            "  " + h.flow_pts([(318, 1266), (318, 1318)], "pipe-km-hd", "arr-km-hd", [0], "km"),
            "  " + h.flow_pts([(400, 1344), (452, 1344), (452, 1346)], "pipe-km-hd", "arr-km-hd", [0], "km"),
            '  <text x="324" y="1290" class="hd-txt">5/8&quot; Gas</text>',
            '  <text x="324" y="1302" class="lbl-xs">km2 HD ✓</text>',
            "  " + h.flow_pts([(478, 1346), (478, 1374), (400, 1374)], "pipe-km-liq", "arr-kml", [1], "km"),
            "  " + h.flow_pts([(296, 1318), (296, 1266)], "pipe-km-liq", "arr-kml", [0], "km"),
            '  <text x="290" y="1290" text-anchor="end" class="plan-txt">1/4&quot; flüssig</text>',
            '  <text x="290" y="1302" text-anchor="end" class="lbl-xs">km1 HD Δ1 ✓</text>',
            # Primary (2) <-> (4)
            "  " + h.flow_pts([(656, 1248), (902, 1248)], "pipe-vl", "arr-vl", [0], "primary"),
            '  <text x="779" y="1240" text-anchor="middle" class="vl-txt" data-val="prim_vl_lbl">Primär-VL · Cu 28</text>',
            "  " + h.flow_pts([(902, 1274), (656, 1274)], "pipe-rl", "arr-rl", [0], "primary"),
            '  <text x="779" y="1288" text-anchor="middle" class="rl-txt" data-val="prim_rl_lbl">Primär-RL · Cu 28</text>',
            # VE & KW
            "  " + h.flow_pts([(868, 1352), (886, 1352), (886, 1292), (902, 1292)], "pipe-kw", "arr-kw", [1], "ve"),
            "  " + h.flow_pts([(1374, 1404), (868, 1404)], "pipe-kw", "arr-kw", [0], "ve"),
            '  <text x="1150" y="1400" text-anchor="middle" class="kw-txt">VE-Zulauf Cu 18 ← VE-T-Abzweig (Δ6 ✓)</text>',
            # DHW coil (2) <-> (3)
            "  " + h.flow_pts([(562, 1346), (562, 1482), (1672, 1482), (1672, 1204), (1694, 1204)], "pipe-vl", "arr-vl", [1, 2], "dhw"),
            '  <text x="1120" y="1475" text-anchor="middle" class="vl-txt">Speicherladekreis VL (wtvl) · Cu 28×1,5 ✓</text>',
            "  " + h.flow_pts([(1694, 1284), (1654, 1284), (1654, 1508), (534, 1508), (534, 1346)], "pipe-rl", "arr-rl", [2, 1], "dhw"),
            '  <text x="1120" y="1523" text-anchor="middle" class="rl-txt">Speicherladekreis RL (wtrl) · Cu 28×1,5 ✓</text>',
            # Balken (4) <-> (5) & (6)
            "  " + h.flow_pts([(972, 1226), (972, 1186)], "pipe-vl", "arr-vl", [0], "hk2"),
            "  " + h.flow_pts([(1028, 1186), (1028, 1226)], "pipe-rl", "arr-rl", [0], "hk2"),
            "  " + h.flow_pts([(1198, 1226), (1198, 1186)], "pipe-vl", "arr-vl", [0], "hk1"),
            "  " + h.flow_pts([(1254, 1186), (1254, 1226)], "pipe-rl", "arr-rl", [0], "hk1"),
            # HK2 (5) -> HKV EG
            "  " + h.flow_pts([(986, 1044), (986, 1012), (1362, 1012), (1362, 977), (1392, 977)], "pipe-vl", "arr-vl", [1], "hk2"),
            "  " + h.flow_pts([(1392, 1031), (1046, 1031), (1046, 1044)], "pipe-rl", "arr-rl", [0], "hk2"),
            '  <text x="1205" y="1007" text-anchor="middle" class="vl-txt" data-val="hk2_pipe_lbl">HK2 VL/RL → HKV EG</text>',
            # HK1 (6) -> HKV DG
            "  " + h.flow_pts([(1336, 1064), (1346, 1064), (1346, 842), (64, 842), (64, 345), (128, 345)], "pipe-vl", "arr-vl", [2, 3], "hk1"),
            "  " + h.flow_pts([(128, 275), (46, 275), (46, 858), (1356, 858), (1356, 1078), (1336, 1078)], "pipe-rl", "arr-rl", [1, 2], "hk1"),
            '  <text x="690" y="837" text-anchor="middle" class="vl-txt" data-val="hk1_pipe_vl">HK1 (DG) VL: Cu 22 → Alu-VBR 16 mm → HKV DG</text>',
            '  <text x="690" y="872" text-anchor="middle" class="rl-txt" data-val="hk1_pipe_rl">HK1 (DG) RL: HKV DG → Alu-VBR 16 mm → Pumpengruppe (6)</text>',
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
            "  " + h.flow_pts([(86, 1266), (86, 1408), (278, 1408)], "cable-bus", "arr-bus", [1]),
            '  <path d="M 400,1408 L 504,1408 L 504,1346" class="cable-bus"/>',
            '  <text x="182" y="1421" text-anchor="middle" class="bus-txt">LIYCY 2×0,75 (Δ5 ✓)</text>',
            "  " + h.flow_pts([(56, 1266), (56, 1438), (402, 1438), (402, 1044), (420, 1044)], "cable-el", "arr-el", [1]),
            '  <text x="220" y="1452" text-anchor="middle" class="el-txt">230 V Außengerät (NYM 3×2,5 ab EV · Δ5 ✓)</text>',
            "  " + h.flow_pts([(936, 1328), (936, 1316), (656, 1316)], "cable-bus", "arr-bus", [1]),
            "  " + h.flow_pts([(488, 1054), (488, 1098)], "cable-el", "arr-el", [0]),
            "  " + h.flow_pts([(596, 990), (632, 990)], "cable-el", "arr-el", [0]),
            "  " + h.flow_pts([(626, 1098), (626, 1072), (738, 1072), (738, 1054)], "cable-bus", "arr-bus", [1]),
            '  <path d="M 420,1018 L 410,1018 L 410,1456 L 1636,1456 L 1636,1334 L 1750,1334" class="cable-el" marker-end="url(#arr-el)"/>',
            '  <text x="1020" y="1450" text-anchor="middle" class="el-txt">EV → E9: NYM-J 5×2,5 (400 V) ✓ · Fühler B3 → (2).b3 ✓</text>',
            '  <path d="M 844,960 L 862,960 M 844,1048 L 902,1048" class="cable-bus"/>',
            '  <path d="M 402,590 L 414,590 L 414,1112 L 426,1112" class="cable-bus"/>',
            '  <path d="M 1142,992 L 1126,992 L 1126,1000 L 854,1000 L 854,1104 L 656,1104" class="cable-red"/>',
            '  <text x="774" y="1096" text-anchor="middle" class="warn-txt">F51 (NACHRÜSTEN) + M1 → (2)</text>',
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
