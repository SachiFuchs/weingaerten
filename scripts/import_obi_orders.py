"""CLI tool to inspect and import scraped OBI (Online & heyOBI Markt) orders into catalog/."""
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from shop_import import ShopCli  # noqa: E402

logger = logging.getLogger(__name__)


def main() -> int:
    """Entry point for OBI order import CLI."""
    return ShopCli(default_shop="obi").run()


if __name__ == "__main__":
    raise SystemExit(main())
