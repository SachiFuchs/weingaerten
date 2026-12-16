"""Ensure every concrete non-assembly tga-component links a catalog_material (single source of product data)."""
import argparse
import glob
import json
import logging
import os
import shutil
from typing import Any, Dict, Optional, Tuple

from tga_material_helpers import build_material_from_tga, merge_tga_into_material

logger = logging.getLogger(__name__)


class TgaMaterialLinker:
    """Links every concrete tga-component to a catalog/materials/<id>.json and removes duplicate product blocks."""

    def __init__(self, home_dir: str, write: bool = False) -> None:
        """Args:
            home_dir: path to a home directory (e.g. homes/original).
            write: when False, performs a dry run without modifying files.
        """
        self._home = home_dir
        self._write = write
        self._tga_dir = os.path.join(home_dir, "catalog", "tga-components")
        self._mat_dir = os.path.join(home_dir, "catalog", "materials")
        self._photo_dir = os.path.join(home_dir, "catalog", "photos")
        self._ean_index, self._art_index = self._build_indexes()

    def run(self) -> Dict[str, int]:
        """Link all concrete non-assembly TGA components to materials."""
        stats = {"already_linked": 0, "linked_existing": 0, "created_material": 0, "stripped_product": 0}
        for path in sorted(glob.glob(os.path.join(self._tga_dir, "*.json"))):
            tga = self._read_json(path)
            if not isinstance(tga, dict) or tga.get("abstract") or tga.get("assembly"):
                continue
            tga_id = tga.get("id", os.path.basename(path)[:-5])
            changed_tga = False
            cm = tga.get("catalog_material")
            if isinstance(cm, str) and cm.startswith("material:"):
                mat_id = cm.split(":", 1)[1]
                mat_path = os.path.join(self._mat_dir, mat_id + ".json")
                if os.path.isfile(mat_path):
                    stats["already_linked"] += 1
                    if isinstance(tga.get("product"), dict):
                        mat = self._read_json(mat_path)
                        if merge_tga_into_material(mat, tga) and self._write:
                            self._write_json(mat_path, mat)
                        del tga["product"]
                        changed_tga = True
                        stats["stripped_product"] += 1
                    if changed_tga and self._write:
                        self._write_json(path, tga)
                    continue
            mat_id, created = self._find_or_create_material(tga_id, tga)
            stats["created_material" if created else "linked_existing"] += 1
            tga["catalog_material"] = "material:" + mat_id
            if "product" in tga:
                del tga["product"]
                stats["stripped_product"] += 1
            if self._write:
                self._write_json(path, tga)
        logger.info("TGA material link (%s): %s", "WRITE" if self._write else "DRY-RUN", stats)
        return stats

    def _build_indexes(self) -> Tuple[Dict[str, str], Dict[Tuple[str, str], str]]:
        ean_idx: Dict[str, str] = {}
        art_idx: Dict[Tuple[str, str], str] = {}
        for path in glob.glob(os.path.join(self._mat_dir, "*.json")):
            mat = self._read_json(path)
            if not isinstance(mat, dict):
                continue
            mid = mat["id"]
            prod = mat.get("product") or {}
            if isinstance(prod.get("ean"), str) and prod["ean"]:
                ean_idx[prod["ean"]] = mid
            if isinstance(prod.get("manufacturer"), str) and isinstance(prod.get("article_no"), str) and prod["article_no"]:
                art_idx[(prod["manufacturer"], prod["article_no"])] = mid
        return ean_idx, art_idx

    def _find_or_create_material(self, tga_id: str, tga: Dict[str, Any]) -> Tuple[str, bool]:
        prod = tga.get("product") if isinstance(tga.get("product"), dict) else {}
        existing_id: Optional[str] = None
        if isinstance(prod.get("ean"), str) and prod["ean"] in self._ean_index:
            existing_id = self._ean_index[prod["ean"]]
        elif isinstance(prod.get("manufacturer"), str) and isinstance(prod.get("article_no"), str):
            existing_id = self._art_index.get((prod["manufacturer"], prod["article_no"]))
        if not existing_id and os.path.isfile(os.path.join(self._mat_dir, tga_id + ".json")):
            existing_id = tga_id
        if existing_id:
            mat_path = os.path.join(self._mat_dir, existing_id + ".json")
            mat = self._read_json(mat_path)
            if merge_tga_into_material(mat, tga) and self._write:
                self._write_json(mat_path, mat)
            self._copy_photos(tga_id, existing_id)
            return existing_id, False
        mat_id = tga_id
        mat = build_material_from_tga(mat_id, tga)
        if self._write:
            self._write_json(os.path.join(self._mat_dir, mat_id + ".json"), mat)
        if isinstance(prod.get("ean"), str) and prod["ean"]:
            self._ean_index[prod["ean"]] = mat_id
        if isinstance(prod.get("manufacturer"), str) and isinstance(prod.get("article_no"), str) and prod["article_no"]:
            self._art_index[(prod["manufacturer"], prod["article_no"])] = mat_id
        return mat_id, True

    def _copy_photos(self, src_id: str, dst_id: str) -> None:
        if src_id == dst_id or not self._write:
            return
        src = os.path.join(self._photo_dir, src_id)
        dst = os.path.join(self._photo_dir, dst_id)
        if not os.path.isdir(src):
            return
        os.makedirs(dst, exist_ok=True)
        for fname in os.listdir(src):
            dst_file = os.path.join(dst, fname)
            if not os.path.exists(dst_file):
                shutil.copy2(os.path.join(src, fname), dst_file)

    @staticmethod
    def _read_json(path: str) -> Any:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    @staticmethod
    def _write_json(path: str, data: Dict[str, Any]) -> None:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main() -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description="Ensure every concrete TGA component links a material.")
    parser.add_argument("--home", default="homes/original", help="Home directory path.")
    parser.add_argument("--write", action="store_true", help="Apply changes (default is dry-run).")
    args = parser.parse_args()
    stats = TgaMaterialLinker(args.home, write=args.write).run()
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
