"""CLI tool for IFC4 export, central version listing, import (active home only) and completeness checks."""
import argparse
import json
import os
import sys
from typing import Any, Dict

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT, "code"))


def _resolve_home(value: str) -> str:
    candidate = os.path.join(PROJECT, "homes", value)
    if value in ("original", "training", "kauf") or os.path.isdir(candidate):
        return candidate
    return os.path.abspath(value)


def _call(command: str, **kwargs: Any) -> Dict[str, Any]:
    import weingaerten_core
    payload = dict(kwargs, command=command)
    return json.loads(weingaerten_core.handle(json.dumps(payload)))


def main() -> int:
    """Run an IFC CLI subcommand against the chosen WEINGAERTEN_HOME."""
    parser = argparse.ArgumentParser(description="Weingärten IFC4 Export/Import CLI")
    parser.add_argument("--home", default=os.environ.get("WEINGAERTEN_HOME") or "original",
                        help="original | training | <Pfad>")
    sub = parser.add_subparsers(dest="action", required=True)

    p_exp = sub.add_parser("export", help="Aktive Instanz als neue IFC4-Version exportieren")
    p_exp.add_argument("--name", default="")
    p_exp.add_argument("--note", default="")
    p_exp.add_argument("--scope", choices=("used", "full"), default="used")

    sub.add_parser("list", help="Alle gespeicherten IFC-Versionen anzeigen")

    p_imp = sub.add_parser("import", help="Gespeicherte IFC-Version in aktive Instanz importieren")
    p_imp.add_argument("id", help="Versions-ID (z. B. v001-...)")
    p_imp.add_argument("--no-backup", action="store_true")
    p_imp.add_argument("--confirm-original", action="store_true")
    p_imp.add_argument("--display-name", default=None, help="Angezeigter Instanzname im Web-Header")

    p_chk = sub.add_parser("check", help="IFC-Version gegen aktive Instanz auf Vollständigkeit prüfen")
    p_chk.add_argument("id", help="Versions-ID")

    p_del = sub.add_parser("delete", help="Gespeicherte IFC-Version löschen")
    p_del.add_argument("id", help="Versions-ID")

    args = parser.parse_args()
    os.environ["WEINGAERTEN_HOME"] = _resolve_home(args.home)

    if args.action == "export":
        res = _call("IFC_EXPORT", name=args.name, note=args.note, catalog_scope=args.scope)
    elif args.action == "list":
        res = _call("IFC_LIST")
    elif args.action == "import":
        kw = {"id": args.id, "create_backup": not args.no_backup,
              "confirm_original": args.confirm_original}
        if args.display_name is not None:
            kw["display_name"] = args.display_name
        res = _call("IFC_IMPORT", **kw)
    elif args.action == "check":
        res = _call("IFC_CHECK", id=args.id)
    else:
        res = _call("IFC_DELETE", id=args.id)

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 1 if "error" in res or (args.action == "check" and not res.get("ok")) else 0


if __name__ == "__main__":
    sys.exit(main())
