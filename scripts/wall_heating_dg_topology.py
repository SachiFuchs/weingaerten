"""Topology and skirting-board routing definitions for DG wall heating circuits HK01-HK04."""
import logging
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

# Wall inner faces (m) and skirting-board pipe offsets in upper storey (elevation 2.70 m)
Z_FLOOR = 2.70
# Primary supply/return routing through the installation shaft (cutout x=[6.462, 6.812], y=[4.985, 5.285])
SHAFT_Y_WP = 5.23
Z_WP_TURN = 2.78  # Above skirting-board circuit feeds (z=2.720..2.742 m) for collision-free turn into shaft
Z_BASEMENT_END = -0.75  # 50 cm below basement ceiling underside (-0.25 m)

# HKV placement on iw-dg-durchgang-schlaf (face: left -> Bad DG, next to w-dg-east)
HKV_SPEC: Dict[str, object] = {
    "id": "wh-dg-hkv",
    "component": "tga-component:kermi-x-net-verteiler-4",
    "storey": "upper",
    "host": {"wall": "iw-dg-durchgang-schlaf", "face": "left"},
    "u": 6.3975,
    "z": 0.72,
    "depth": 0.11,
    "open_ok": ["pwr"],
    "system": "heating-dg",
    "note": "Heizkreisverteiler DG Aufputz Bad DG (Fotos 20260809_182655.jpg / 20260809_182642.jpg)",
}

# Panel-to-panel 11.6 mm interconnections: (part_id, system, port_a_spec, port_b_spec, corner_waypoints)
PANEL_LINKS_11_6: List[Tuple[str, str, Tuple[str, str], Tuple[str, str], List[List[float]]]] = [
    ("wh-dg-hk01-l1", "heating-dg-hk01", ("wh-dg-w01-hk01-i", "b"), ("wh-dg-w02-g1-d", "b"),
     [[0.245, 9.572, 2.756]]),
    ("wh-dg-hk01-l2", "heating-dg-hk01", ("wh-dg-w02-g1-i", "b"), ("wh-dg-w02-g2-d", "b"), []),
    ("wh-dg-hk02-l1", "heating-dg-hk02", ("wh-dg-w01-hk02-e", "a"), ("wh-dg-w03-g2-i", "b"),
     [[6.875, 9.572, 2.756]]),
    ("wh-dg-hk02-l2", "heating-dg-hk02", ("wh-dg-w03-g1-i", "b"), ("wh-dg-w03-g2-d", "b"), []),
    ("wh-dg-hk03-l1", "heating-dg-hk03", ("wh-dg-w04-i", "b"), ("wh-dg-w05-l", "a"),
     [[6.875, 2.325, 2.756]]),
    ("wh-dg-hk04-l1", "heating-dg-hk04", ("wh-dg-w07-i", "b"), ("wh-dg-w08-d", "b"),
     [[0.245, 2.325, 2.756]]),
]

# All 8 16 mm lines run strictly along the exterior walls (w-dg-east, w-dg-north, w-dg-west, w-dg-south-balkon)
# on distinct parallel skirting tracks (no overlaps, no branches, all orange via heating_supply).
CIRCUIT_FEEDS_16: List[Tuple[str, str, str, str, List[float], str, str, List[List[float]]]] = [
    ("wh-dg-hk01-ad-vl", "heating-dg-hk01", "wh-dg-w01-hk01-l", "a", [-1.0, 0.0, 0.0],
     "vl1", "heating_supply",
     [[6.6325, 5.210, 2.742], [6.922, 5.210, 2.742], [6.922, 2.280, 2.742],
      [0.200, 2.280, 2.742], [0.200, 9.612, 2.742], [1.673, 9.612, 2.742]]),
    ("wh-dg-hk01-ad-rl", "heating-dg-hk01", "wh-dg-w02-g2-i", "b", [0.0, -1.0, 0.0],
     "rl1", "heating_return",
     [[6.5975, 5.190, 2.720], [6.900, 5.190, 2.720], [6.900, 2.300, 2.720],
      [0.222, 2.300, 2.720], [0.222, 6.878, 2.720]]),
    ("wh-dg-hk02-ad-vl", "heating-dg-hk02", "wh-dg-w01-hk02-d", "a", [1.0, 0.0, 0.0],
     "vl2", "heating_supply",
     [[6.5625, 5.260, 2.742], [6.922, 5.260, 2.742], [6.922, 9.612, 2.742], [3.725, 9.612, 2.742]]),
    ("wh-dg-hk02-ad-rl", "heating-dg-hk02", "wh-dg-w03-g1-d", "b", [0.0, -1.0, 0.0],
     "rl2", "heating_return",
     [[6.5275, 5.240, 2.720], [6.875, 5.240, 2.720]]),
    ("wh-dg-hk03-ad-vl", "heating-dg-hk03", "wh-dg-w04-d", "b", [-1.0, 0.0, 0.0],
     "vl3", "heating_supply",
     [[6.4925, 5.170, 2.742], [6.878, 5.170, 2.742], [6.878, 2.320, 2.742], [5.341, 2.320, 2.742]]),
    ("wh-dg-hk03-ad-rl", "heating-dg-hk03", "wh-dg-w05-i", "b", [0.0, 1.0, 0.0],
     "rl3", "heating_return",
     [[6.4575, 5.150, 2.720], [6.856, 5.150, 2.720], [6.856, 3.880, 2.720]]),
    ("wh-dg-hk04-ad-vl", "heating-dg-hk04", "wh-dg-w07-l", "a", [0.0, -1.0, 0.0],
     "vl4", "heating_supply",
     [[6.4225, 5.130, 2.742], [6.856, 5.130, 2.742], [6.856, 2.340, 2.742], [0.245, 2.340, 2.742]]),
    ("wh-dg-hk04-ad-rl", "heating-dg-hk04", "wh-dg-w08-e", "b", [1.0, 0.0, 0.0],
     "rl4", "heating_return",
     [[6.3875, 5.110, 2.720], [6.834, 5.110, 2.720], [6.834, 2.360, 2.720], [1.180, 2.360, 2.720]]),
]
