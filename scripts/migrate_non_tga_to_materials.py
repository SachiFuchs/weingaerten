"""Migrate approved non-TGA tga-components to pure catalog/materials/ and rewrite references."""
import argparse
import glob
import json
import logging
import os
import shutil
from typing import Any, Dict, List, Tuple

from classify_non_tga import NonTgaClassifier
from tga_material_helpers import build_material_from_tga, merge_tga_into_material

logger = logging.getLogger(__name__)


class NonTgaMigrator:
    """Migrates classified non-TGA tga-components to pure materials and rewrites references."""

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
        self._ean_index = self._build_ean_index()

    def run(self) -> Dict[str, int]:
        """Run the migration for all classified non-TGA items."""
        candidates = NonTgaClassifier(self._home).classify()
        stats = {"created_materials": 0, "merged_materials": 0, "deleted_tga": 0, "rewritten_files": 0}
        ref_map: Dict[str, str] = {}
        for row in candidates:
            old_id = row["id"]
            tga_path = os.path.join(self._tga_dir, old_id + ".json")
            tga = self._read_json(tga_path)
            if not isinstance(tga, dict):
                continue
            mat_id, created = self._ensure_material(old_id, tga)
            stats["created_materials" if created else "merged_materials"] += 1
            ref_map["tga-component:" + old_id] = "material:" + mat_id
            if self._write:
                os.remove(tga_path)
            stats["deleted_tga"] += 1
        stats["rewritten_files"] = self._rewrite_references(ref_map) + self._prune_trees(set(ref_map.keys()))
        logger.info("Non-TGA migration (%s): %s", "WRITE" if self._write else "DRY-RUN", stats)
        return stats

    def _prune_trees(self, removed_refs: set) -> int:
        changed = 0
        for path in glob.glob(os.path.join(self._home, "catalog", "tga-trees", "*.json")):
            tree = self._read_json(path)
            if not isinstance(tree, dict) or not isinstance(tree.get("nodes"), list):
                continue
            pruned, did_change = self._prune_nodes(tree["nodes"], removed_refs)
            if did_change:
                tree["nodes"] = pruned
                changed += 1
                if self._write:
                    self._write_json(path, tree)
        return changed

    def _prune_nodes(self, nodes: List[Dict[str, Any]], removed_refs: set) -> Tuple[List[Dict[str, Any]], bool]:
        out, changed = [], False
        for node in nodes:
            if node.get("ref") in removed_refs:
                changed = True
                continue
            if isinstance(node.get("nodes"), list):
                children, sub_changed = self._prune_nodes(node["nodes"], removed_refs)
                if sub_changed:
                    changed = True
                    node = dict(node, nodes=children)
            out.append(node)
        return out, changed

    def _build_ean_index(self) -> Dict[str, str]:
        index: Dict[str, str] = {}
        for path in glob.glob(os.path.join(self._mat_dir, "*.json")):
            mat = self._read_json(path)
            ean = ((mat or {}).get("product") or {}).get("ean")
            if isinstance(ean, str) and ean:
                index[ean] = mat["id"]
        return index

    def _ensure_material(self, old_id: str, tga: Dict[str, Any]) -> Tuple[str, bool]:
        cm = tga.get("catalog_material")
        target_id = cm.split(":", 1)[1] if isinstance(cm, str) and cm.startswith("material:") else None
        if not target_id:
            ean = ((tga.get("product") or {}).get("ean"))
            if isinstance(ean, str) and ean in self._ean_index:
                target_id = self._ean_index[ean]
            elif os.path.isfile(os.path.join(self._mat_dir, old_id + ".json")):
                target_id = old_id
        if target_id and os.path.isfile(os.path.join(self._mat_dir, target_id + ".json")):
            mat_path = os.path.join(self._mat_dir, target_id + ".json")
            mat = self._read_json(mat_path)
            if merge_tga_into_material(mat, tga) and self._write:
                self._write_json(mat_path, mat)
            self._copy_photos(old_id, target_id)
            return target_id, False
        mat_id = old_id
        mat = build_material_from_tga(mat_id, tga)
        if self._write:
            self._write_json(os.path.join(self._mat_dir, mat_id + ".json"), mat)
        ean = ((mat.get("product") or {}).get("ean"))
        if isinstance(ean, str) and ean:
            self._ean_index[ean] = mat_id
        return mat_id, True

    def _copy_photos(self, old_id: str, target_id: str) -> None:
        if old_id == target_id or not self._write:
            return
        src = os.path.join(self._photo_dir, old_id)
        dst = os.path.join(self._photo_dir, target_id)
        if not os.path.isdir(src):
            return
        os.makedirs(dst, exist_ok=True)
        for fname in os.listdir(src):
            dst_file = os.path.join(dst, fname)
            if not os.path.exists(dst_file):
                shutil.copy2(os.path.join(src, fname), dst_file)

    def _rewrite_references(self, ref_map: Dict[str, str]) -> int:
        if not ref_map:
            return 0
        changed_files = 0
        targets = (
            glob.glob(os.path.join(self._home, "catalog", "documents", "*.json"))
            + glob.glob(os.path.join(self._tga_dir, "*.json"))
        )
        for path in targets:
            raw = open(path, encoding="utf-8").read()
            updated = raw
            for old_ref, new_ref in ref_map.items():
                updated = updated.replace(f'"{old_ref}"', f'"{new_ref}"')
            if updated != raw:
                changed_files += 1
                if self._write:
                    with open(path, "w", encoding="utf-8", newline="\n") as handle:
                        handle.write(updated)
        return changed_files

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
    parser = argparse.ArgumentParser(description="Migrate non-TGA items to catalog/materials.")
    parser.add_argument("--home", default="homes/original", help="Home directory path.")
    parser.add_argument("--write", action="store_true", help="Apply changes (default is dry-run).")
    args = parser.parse_args()
    stats = NonTgaMigrator(args.home, write=args.write).run()
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
