"""CLI generator for the planned Weishaupt WSB 8-A-RME-AI heat pump 3D TGA parts."""
import json
import logging
from pathlib import Path
from typing import List

from waermepumpe_install import EquipmentLayout, LineLayout

logger = logging.getLogger(__name__)

PARTS_DIR = Path(__file__).resolve().parents[1] / "homes" / "original" / "house" / "tga" / "parts"


class WaermepumpeInstallBuilder:
    """Writes all planned (`planned: true`) heat pump TGA part JSON files."""

    def __init__(self, output_dir: Path = PARTS_DIR) -> None:
        """Args:
            output_dir: target directory for `wp-*.json` files.
        """
        self._output_dir = output_dir

    def build_all(self) -> List[Path]:
        """Generate all planned heat pump part files and return their paths."""
        parts = EquipmentLayout().parts() + LineLayout().parts()
        self._output_dir.mkdir(parents=True, exist_ok=True)
        written: List[Path] = []
        for part in parts:
            path = self._output_dir / f"{part['id']}.json"
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                json.dump(part, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            written.append(path)
        logger.info("Generated %d planned heat pump TGA parts in %s", len(written), self._output_dir)
        return written


def main() -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    WaermepumpeInstallBuilder().build_all()


if __name__ == "__main__":
    main()
