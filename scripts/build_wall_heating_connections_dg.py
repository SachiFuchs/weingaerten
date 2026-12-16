"""Generate DG wall heating manifold, 11.6 mm panel links, 11.6/16 mm 90 deg adapters, and 16 mm skirting feeds."""
import json
import logging
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "scripts"))

from weingaerten_core.compute.model_computer import ModelComputer  # noqa: E402
from weingaerten_core.model.model_loader import ModelLoader  # noqa: E402
from wall_heating_dg_topology import (  # noqa: E402
    CIRCUIT_FEEDS_16,
    HKV_SPEC,
    PANEL_LINKS_11_6,
    SHAFT_Y_WP,
    Z_BASEMENT_END,
    Z_FLOOR,
    Z_WP_TURN,
)

logger = logging.getLogger(__name__)
PARTS_DIR = ROOT / "homes" / "original" / "house" / "tga" / "parts"
OFFSET_90 = 0.022


class DgWallHeatingConnectionBuilder:
    """Builds and writes all DG wall heating manifold, fitting, and pipe parts."""

    def __init__(self, home_dir: Path, write: bool = False) -> None:
        """Args:
            home_dir: path to the home directory (e.g. homes/original).
            write: whether to write/update JSON files on disk.
        """
        self._home_dir = home_dir
        self._parts_dir = home_dir / "house" / "tga" / "parts"
        self._write = write
        self._ports: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def run(self) -> int:
        """Compute current panel ports, generate all connection parts, and optionally write them."""
        self._load_computed_ports()
        generated: List[Dict[str, Any]] = [dict(HKV_SPEC)]
        generated.extend(self._build_wp_stubs())
        generated.extend(self._build_panel_links())
        generated.extend(self._build_circuit_feeds())
        self._save_parts(generated)
        self._clear_panel_open_ok()
        logger.info("Generated %d DG wall heating connection parts (write=%s)", len(generated), self._write)
        return len(generated)

    def _load_computed_ports(self) -> None:
        model = ModelLoader(str(self._home_dir)).load()
        ModelComputer(model).compute()
        for part in model["installation"]["parts"]:
            for port in part["ports"]:
                self._ports[(part["id"], port["id"])] = port

    def _elbow_90(self, part_id: str, component: str, system: str, panel_pos: List[float],
                  out_dir: List[float], note: str) -> Tuple[Dict[str, Any], List[float]]:
        """Create a 90 deg press elbow snapped to a downward panel port, returning (part, horizontal_port_pos)."""
        origin = [round(panel_pos[0], 4), round(panel_pos[1], 4), round(panel_pos[2] - OFFSET_90, 4)]
        b_pos = [round(origin[i] + out_dir[i] * OFFSET_90, 4) for i in range(3)]
        axes = {"x": [0.0, 0.0, -1.0], "y": out_dir, "w": self._cross([0.0, 0.0, -1.0], out_dir)}
        part = {
            "id": part_id, "component": component, "storey": "upper",
            "position": origin, "axes": axes, "system": system, "note": note,
        }
        return part, b_pos

    def _pipe_with_path(self, part_id: str, component: str, system: str, start: List[float],
                        end: List[float], waypoints: List[List[float]], medium: str, note: str,
                        open_ok: List[str] = None) -> Dict[str, Any]:
        """Create a continuous pipe part using world origin + local path."""
        pts = [waypoints[i] for i in range(len(waypoints))] + [end]
        rel_path = [[round(p[i] - start[i], 4) for i in range(3)] for p in pts]
        data: Dict[str, Any] = {
            "id": part_id, "component": component, "storey": "upper",
            "position": [round(v, 4) for v in start],
            "axes": {"x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0], "w": [0.0, 0.0, 1.0]},
            "path": rel_path, "system": system, "medium": medium, "note": note,
        }
        if open_ok:
            data["open_ok"] = open_ok
        return data

    def _build_wp_stubs(self) -> List[Dict[str, Any]]:
        hkv_ports = self._hkv_world_ports()
        stubs = []
        for pid, port_id, medium in (("wh-dg-wp-vl", "wpvl", "heating_supply"),
                                     ("wh-dg-wp-rl", "wprl", "heating_supply")):
            p0 = hkv_ports[port_id]
            # Drop straight down when port Y already aligns with the shaft line to avoid a zero-length jog
            waypoints = (
                []
                if abs(p0[1] - SHAFT_Y_WP) <= 1e-4
                else [[p0[0], p0[1], Z_WP_TURN], [p0[0], SHAFT_Y_WP, Z_WP_TURN]]
            )
            p_end = [p0[0], SHAFT_Y_WP, Z_BASEMENT_END]
            stubs.append(self._pipe_with_path(
                pid, "tga-component:naturbo-alu-verbundrohr-16", "heating-dg",
                p0, p_end, waypoints, medium,
                f"Primärleitung durch Schacht in den Keller ({port_id})", open_ok=["b"],
            ))
        return stubs

    def _build_panel_links(self) -> List[Dict[str, Any]]:
        parts: List[Dict[str, Any]] = []
        for link_id, system, (p1_id, p1_port), (p2_id, p2_port), corners in PANEL_LINKS_11_6:
            pos1 = self._ports[(p1_id, p1_port)]["position"]
            pos2 = self._ports[(p2_id, p2_port)]["position"]
            dir1, dir2 = self._horizontal_dirs(pos1, pos2, corners)
            f1, b1 = self._elbow_90(f"{link_id}-e1", "tga-component:naturbo-presskupplung-11-6-90",
                                    system, pos1, dir1, f"90°-Presskupplung {p1_id}")
            f2, b2 = self._elbow_90(f"{link_id}-e2", "tga-component:naturbo-presskupplung-11-6-90",
                                    system, pos2, dir2, f"90°-Presskupplung {p2_id}")
            pipe = self._pipe_with_path(link_id, "tga-component:naturbo-alu-verbundrohr-11-6",
                                        system, b1, b2, corners, "heating_supply",
                                        f"11,6-mm-Verbindung {p1_id} -> {p2_id}")
            parts.extend([f1, f2, pipe])
        return parts

    def _build_circuit_feeds(self) -> List[Dict[str, Any]]:
        hkv_ports = self._hkv_world_ports()
        parts: List[Dict[str, Any]] = []
        for ad_id, system, p_id, p_port, out_dir, hkv_port, medium, waypoints in CIRCUIT_FEEDS_16:
            p_pos = self._ports[(p_id, p_port)]["position"]
            ad, b_pos = self._elbow_90(ad_id, "tga-component:naturbo-presskupplung-11-6-16-90",
                                       system, p_pos, out_dir, f"90°-Übergang 11,6/16 mm {p_id}")
            hkv_pos = hkv_ports[hkv_port]
            pipe_pts = self._feed_waypoints(hkv_pos, waypoints, b_pos, out_dir)
            pipe_id = ad_id.replace("-ad-", "-")
            pipe = self._pipe_with_path(pipe_id, "tga-component:naturbo-alu-verbundrohr-16",
                                        system, hkv_pos, b_pos, pipe_pts, medium,
                                        f"16-mm-Sockelleiste {hkv_port} -> {p_id}")
            parts.extend([ad, pipe])
        return parts

    def _hkv_world_ports(self) -> Dict[str, List[float]]:
        # iw-dg-durchgang-schlaf face=left: origin at west start + u, w=-y, x=+x
        u_world = 0.185 + float(HKV_SPEC["u"])  # type: ignore[arg-type]
        y_face = 5.395 - 0.11 - float(HKV_SPEC["depth"])  # type: ignore[arg-type]
        z_center = Z_FLOOR + float(HKV_SPEC["z"])  # type: ignore[arg-type]
        comp = json.loads((self._home_dir / "catalog" / "tga-components" / "kermi-x-net-verteiler-4.json").read_text("utf-8"))
        out: Dict[str, List[float]] = {}
        for port in comp["install"]["ports"]:
            px, py, pw = port["pos"]
            out[port["id"]] = [round(u_world + px, 4), round(y_face - pw, 4), round(z_center + py, 4)]
        return out

    @staticmethod
    def _feed_waypoints(hkv_pos: List[float], waypoints: List[List[float]],
                        b_pos: List[float], out_dir: List[float]) -> List[List[float]]:
        pts = [[hkv_pos[0], hkv_pos[1], waypoints[0][2]]] + waypoints
        last = pts[-1]
        # Approach b_pos along out_dir in the skirting plane, then rise to b_pos[2] before entering horizontally
        approach_xy = [b_pos[0] + out_dir[0] * 0.05, b_pos[1] + out_dir[1] * 0.05]
        pts.append([round(approach_xy[0], 4), round(approach_xy[1], 4), last[2]])
        pts.append([round(approach_xy[0], 4), round(approach_xy[1], 4), round(b_pos[2], 4)])
        return pts

    @staticmethod
    def _horizontal_dirs(pos1: List[float], pos2: List[float],
                         corners: List[List[float]]) -> Tuple[List[float], List[float]]:
        target1 = corners[0] if corners else pos2
        target2 = corners[-1] if corners else pos1
        return DgWallHeatingConnectionBuilder._axis_dir(pos1, target1), DgWallHeatingConnectionBuilder._axis_dir(pos2, target2)

    @staticmethod
    def _axis_dir(src: List[float], dst: List[float]) -> List[float]:
        dx, dy = dst[0] - src[0], dst[1] - src[1]
        if abs(dx) >= abs(dy):
            return [1.0 if dx >= 0 else -1.0, 0.0, 0.0]
        return [0.0, 1.0 if dy >= 0 else -1.0, 0.0]

    @staticmethod
    def _cross(a: List[float], b: List[float]) -> List[float]:
        return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

    def _save_parts(self, parts: List[Dict[str, Any]]) -> None:
        for part in parts:
            path = self._parts_dir / f"{part['id']}.json"
            if self._write:
                path.write_text(json.dumps(part, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def _clear_panel_open_ok(self) -> None:
        panel_ids = {p_id for _, _, (p_id, _), _, _ in PANEL_LINKS_11_6}
        panel_ids |= {p_id for _, _, _, (p_id, _), _ in PANEL_LINKS_11_6}
        panel_ids |= {p_id for _, _, p_id, _, _, _, _, _ in CIRCUIT_FEEDS_16}
        for pid in sorted(panel_ids):
            path = self._parts_dir / f"{pid}.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            if "open_ok" in data and self._write:
                del data["open_ok"]
                path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    DgWallHeatingConnectionBuilder(ROOT / "homes" / "original", write="--write" in sys.argv).run()
