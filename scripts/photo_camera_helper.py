"""CLI helper for external AI camera estimation and batch thumbnail generation of house photos.

Subcommands:
    context      Export JSON context (photos + room/wall/opening geometry) for AI camera estimation.
    set-camera   Validate and persist a computed 3D camera pose (`pos`, `focus`, `zoom`) into `photos.json`.
    build-thumbs Batch-generate EXIF-transposed JPEG thumbnails in `house/photos/_thumbs/` using Pillow.
"""
import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CODE_DIR = PROJECT_ROOT / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import weingaerten_core  # noqa: E402
from weingaerten_web.server.house_photo_fs import HousePhotoFs, THUMBS_DIR  # noqa: E402
from weingaerten_web.server.house_photo_store import HousePhotoStore  # noqa: E402
from weingaerten_web.server_settings import ServerSettings  # noqa: E402

logger = logging.getLogger(__name__)


def resolve_home(home_arg: str) -> str:
    """Resolve a home slug (`original`, `training`, ...) or explicit directory path."""
    if os.path.isdir(home_arg):
        return os.path.abspath(home_arg)
    candidate = PROJECT_ROOT / "homes" / home_arg
    if candidate.is_dir():
        return str(candidate.resolve())
    raise SystemExit(f"Home nicht gefunden: {home_arg}")


def load_store(home_dir: str) -> HousePhotoStore:
    """Configure `WEINGAERTEN_HOME` and return a `HousePhotoStore` bound to `home_dir`."""
    os.environ["WEINGAERTEN_HOME"] = home_dir
    settings = ServerSettings(8008, str(CODE_DIR))
    return HousePhotoStore(settings)


def summarize_house(house: Dict[str, Any]) -> Dict[str, Any]:
    """Extract compact storey/room/wall/opening geometry needed to estimate 3D camera poses."""
    storeys_out: List[Dict[str, Any]] = []
    for st in house.get("storeys") or []:
        sid = st.get("id")
        elev = float(st.get("elevation") or 0.0)
        height = float(st.get("height") or 2.5)
        rooms = []
        for rm in st.get("rooms") or []:
            rects = rm.get("rects") or ([rm["rect"]] if rm.get("rect") else [])
            xs = [r[0] for r in rects] + [r[0] + r[2] for r in rects]
            ys = [r[1] for r in rects] + [r[1] + r[3] for r in rects]
            bbox = [round(min(xs), 3), round(min(ys), 3), round(max(xs), 3), round(max(ys), 3)] if xs else None
            rooms.append({
                "key": f"storey:{sid}/{rm.get('id')}",
                "name": rm.get("name"),
                "number": rm.get("number"),
                "bbox_plan_xy": bbox,
                "z_floor": round(float(rm.get("floor_top") if rm.get("floor_top") is not None else elev), 3),
                "z_ceiling": round(elev + height, 3),
            })
        walls = []
        for w in st.get("walls") or []:
            ops = [{"id": o.get("id"), "name": o.get("name"), "geometry": o.get("geometry"),
                    "offset": o.get("offset"), "sill": o.get("sill")} for o in w.get("openings") or []]
            walls.append({"id": w.get("id"), "name": w.get("name"), "start": w.get("start"),
                          "end": w.get("end"), "openings": ops})
        storeys_out.append({"id": sid, "name": st.get("name"), "elevation": elev, "height": height,
                            "rooms": rooms, "walls": walls})
    return {"bbox_plan_xy": house.get("bbox"), "storeys": storeys_out}


def cmd_context(args: argparse.Namespace) -> int:
    """Export JSON context for AI camera estimation."""
    home_dir = resolve_home(args.home)
    store = load_store(home_dir)
    photos = store.list_photos()
    if args.photo:
        photos = [p for p in photos if p["id"] == args.photo]
    elif args.missing:
        photos = [p for p in photos if not p.get("camera")]
    house = json.loads(weingaerten_core.handle(json.dumps({"command": "HOUSE"})))
    photos_root = store.photos_dir()
    enriched_photos = [
        dict(p, abs_path=os.path.join(photos_root, *p["file"].split("/")))
        for p in photos
    ]
    payload = {
        "home": home_dir,
        "coordinate_system": {
            "threejs_vec3": "[plan_x, plan_z_up, plan_y]",
            "units": "meters",
            "hint": "plan_x grows east (+X), plan_y grows south (+Z in three.js), plan_z grows up (+Y in three.js). Typical eye height is z_floor + 1.4..1.65 m.",
        },
        "house": summarize_house(house),
        "photos": enriched_photos,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_set_camera(args: argparse.Namespace) -> int:
    """Validate and save a 3D camera pose into `photos.json`."""
    home_dir = resolve_home(args.home)
    store = load_store(home_dir)
    layers: Optional[Dict[str, Any]] = None
    if args.layers_json:
        layers = json.loads(args.layers_json)
    camera: Dict[str, Any] = {
        "pos": [float(v) for v in args.pos],
        "focus": [float(v) for v in args.focus],
        "zoom": float(args.zoom),
        "source": args.source,
        "confidence": float(args.confidence) if args.confidence is not None else None,
        "note": args.note or "",
    }
    if layers is not None:
        camera["layers"] = layers
    status, body = store.set_camera({"id": args.id, "camera": camera, "force": bool(args.force)})
    print(json.dumps({"status": status, "result": body.get("photo") or body}, ensure_ascii=False, indent=2))
    return 0 if status == 200 else 1


def cmd_build_thumbs(args: argparse.Namespace) -> int:
    """Batch-generate EXIF-transposed JPEG thumbnails via Pillow."""
    from PIL import Image, ImageOps

    home_dir = resolve_home(args.home)
    store = load_store(home_dir)
    photos = store.list_photos()
    root = store.photos_dir()
    thumbs_dir = os.path.join(root, THUMBS_DIR)
    os.makedirs(thumbs_dir, exist_ok=True)
    created, skipped = 0, 0
    for photo in photos:
        if photo.get("missing"):
            continue
        dst = os.path.join(thumbs_dir, f"{photo['id']}.jpg")
        if os.path.isfile(dst) and not args.force:
            skipped += 1
            continue
        src = os.path.join(root, *photo["file"].split("/"))
        with Image.open(src) as img:
            fixed = ImageOps.exif_transpose(img).convert("RGB")
            fixed.thumbnail((args.max_size, args.max_size))
            fixed.save(dst, format="JPEG", quality=82, optimize=True)
            created += 1
    print(json.dumps({"created": created, "skipped": skipped, "total": len(photos)}, ensure_ascii=False))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Helper for AI photo camera estimation and thumbnails.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ctx = sub.add_parser("context", help="Export photo + room/wall geometry context as JSON.")
    p_ctx.add_argument("--home", default="original", help="Home slug under homes/ or absolute path.")
    p_ctx.add_argument("--photo", default="", help="Only export one specific photo id.")
    p_ctx.add_argument("--missing", action="store_true", help="Only export photos without a saved 3D camera.")

    p_cam = sub.add_parser("set-camera", help="Write a validated 3D camera pose to photos.json.")
    p_cam.add_argument("--home", default="original")
    p_cam.add_argument("--id", required=True, help="Photo id (e.g. p-a1b2c3d4e5).")
    p_cam.add_argument("--pos", nargs=3, type=float, required=True, metavar=("X", "Y_UP", "Z"))
    p_cam.add_argument("--focus", nargs=3, type=float, required=True, metavar=("X", "Y_UP", "Z"))
    p_cam.add_argument("--zoom", type=float, default=1.0)
    p_cam.add_argument("--source", choices=("ai", "manual"), default="ai")
    p_cam.add_argument("--confidence", type=float, default=None)
    p_cam.add_argument("--note", default="")
    p_cam.add_argument("--layers-json", default="")
    p_cam.add_argument("--force", action="store_true", help="Overwrite an existing manual 3D camera.")

    p_th = sub.add_parser("build-thumbs", help="Batch-generate JPEG thumbnails via Pillow.")
    p_th.add_argument("--home", default="original")
    p_th.add_argument("--max-size", type=int, default=480)
    p_th.add_argument("--force", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "context":
        return cmd_context(args)
    if args.cmd == "set-camera":
        return cmd_set_camera(args)
    return cmd_build_thumbs(args)


if __name__ == "__main__":
    raise SystemExit(main())
