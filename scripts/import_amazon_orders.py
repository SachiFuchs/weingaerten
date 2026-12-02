"""CLI tool to inspect, filter, and import scraped Amazon.de orders into catalog/."""
import argparse
import json
import logging
import sys
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from amazon_import import (  # noqa: E402
    AmazonCatalogImporter,
    AmazonOrder,
    AmazonOrderScope,
    AmazonRelevanceFilter,
)

logger = logging.getLogger(__name__)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Import Amazon.de orders into catalog/.")
    parser.add_argument("--input", type=Path, help="Path to JSON file with scraped orders.")
    parser.add_argument("--catalog-dir", type=Path, default=ROOT / "homes" / "original" / "catalog", help="Target catalog directory.")
    parser.add_argument("--order", action="append", default=[], help="Filter to specific order number(s).")
    parser.add_argument("--relevant-only", action="store_true", help="Apply Weingärten relevance filter.")
    parser.add_argument("--list", action="store_true", help="List orders with relevance status and exit.")
    parser.add_argument("--show-hwm", action="store_true", help="Print current High Water Mark and target years.")
    parser.add_argument("--dry-run", action="store_true", help="Simulate import without writing files.")
    parser.add_argument("--write", action="store_true", help="Write materials, documents, and photos.")
    parser.add_argument("--no-images", action="store_true", help="Skip downloading product images.")
    parser.add_argument("--validate", action="store_true", help="Run weingaerten_core VALIDATE after import.")

    scope_group = parser.add_mutually_exclusive_group()
    scope_group.add_argument("--since-last", action="store_true", help="Orders since last imported Amazon order (default).")
    scope_group.add_argument("--since-year", type=int, help="Orders from start year YYYY onward.")
    scope_group.add_argument("--year", type=int, help="Orders from exact calendar year YYYY.")
    scope_group.add_argument("--date", type=str, help="Orders from exact date (YYYY-MM-DD or German date).")
    scope_group.add_argument("--all", action="store_true", help="Disable High Water Mark time filtering.")
    return parser


def _resolve_scope(args: argparse.Namespace, catalog_dir: Path) -> AmazonOrderScope:
    if args.since_year is not None:
        return AmazonOrderScope.for_since_year(args.since_year)
    if args.year is not None:
        return AmazonOrderScope.for_year(args.year)
    if args.date is not None:
        return AmazonOrderScope.for_date(args.date)
    if args.all:
        return AmazonOrderScope.all_orders()
    if args.order and not args.since_last:
        return AmazonOrderScope.all_orders()
    return AmazonOrderScope.from_catalog_hwm(catalog_dir / "documents")


def _load_orders(input_path: Path, selected_numbers: List[str]) -> List[AmazonOrder]:
    raw_data = json.loads(input_path.read_text(encoding="utf-8"))
    raw_orders = raw_data.get("orders", raw_data) if isinstance(raw_data, dict) else raw_data
    orders = [AmazonOrder.from_dict(entry) for entry in raw_orders]
    if selected_numbers:
        wanted = set(selected_numbers)
        orders = [order for order in orders if order.order_number in wanted]
    return orders


def _print_listing(orders: List[AmazonOrder], scope: AmazonOrderScope, relevant_only: bool) -> None:
    relevance_filter = AmazonRelevanceFilter()
    print(f"Scope: {json.dumps(scope.to_dict(), ensure_ascii=False)}")
    for order in orders:
        if not scope.matches(order):
            continue
        decision = relevance_filter.evaluate_order(order)
        if relevant_only and not decision.relevant:
            continue
        status = "RELEVANT" if decision.relevant else "SKIP"
        items_text = "; ".join(f"{item.quantity:g}x {item.name}" for item in order.items)
        print(f"{order.date_iso} | {order.total_gross:7.2f} EUR | {order.order_number} | {status} ({decision.reason}) | {items_text}")


def main(argv: Optional[List[str]] = None) -> int:
    """Execute the Amazon order import CLI.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Exit code (0 on success, 1 on errors).
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = _build_parser()
    args = parser.parse_args(argv)
    scope = _resolve_scope(args, args.catalog_dir)

    if args.show_hwm:
        print(json.dumps(scope.to_dict(), ensure_ascii=False, indent=2))
        return 0
    if args.input is None:
        parser.error("--input ist erforderlich (außer bei --show-hwm).")

    orders = _load_orders(args.input, args.order)
    if args.list:
        _print_listing(orders, scope, args.relevant_only)
        return 0

    write_mode = bool(args.write and not args.dry_run)
    importer = AmazonCatalogImporter(args.catalog_dir)
    summary = importer.import_orders(
        orders=orders,
        write=write_mode,
        download_images=not args.no_images,
        only_relevant=args.relevant_only,
        scope=scope,
    )
    print(json.dumps({"scope": scope.to_dict(), **summary}, ensure_ascii=False, indent=2))

    if args.validate and write_mode:
        validation = importer.validate_catalog()
        print(json.dumps({"validation": validation}, ensure_ascii=False, indent=2))
        if not validation.get("ok") or validation.get("errors") or validation.get("sum_warnings"):
            return 1

    return 1 if summary.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
