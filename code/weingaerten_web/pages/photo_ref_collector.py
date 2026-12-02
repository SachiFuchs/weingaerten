"""Collects rooms, house areas, catalog items and installed TGA objects for photo tagging and display."""
import logging
from typing import Any, Dict, List

from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)

SHORT_STOREY = {"Erdgeschoss": "EG", "Dachgeschoss": "DG", "Obergeschoss": "OG", "Kellergeschoss": "KG"}
AREAS = [
    {"id": "roof", "label": "Dach"},
    {"id": "facade", "label": "Fassade / Außen"},
    {"id": "outdoor", "label": "Außenbereich / Grundstück"},
    {"id": "general", "label": "Technik / Allgemein"},
]
TGA_TRADES = [
    {"id": "heating", "label": "Fußbodenheizung"},
    {"id": "wall_heating", "label": "Wandheizung"},
    {"id": "waste_water", "label": "Abwasser"},
    {"id": "water_supply", "label": "Zuwasser"},
    {"id": "electrical", "label": "Elektrik"},
]


class PhotoRefCollector:
    """Builds compact, JSON-serializable lookup tables for `/fotos` and `/haus3d`."""

    @classmethod
    def collect(cls, context: PageContext, house: Dict[str, Any]) -> Dict[str, Any]:
        """Return `{rooms, areas, tga_trades, catalog, tga_instances}` for the active HOME."""
        return {
            "rooms": cls._rooms(house),
            "areas": list(AREAS),
            "tga_trades": list(TGA_TRADES),
            "catalog": cls._catalog(context),
            "tga_instances": cls._tga_instances(house),
        }

    @staticmethod
    def _rooms(house: Dict[str, Any]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        storeys = sorted(house.get("storeys") or [], key=lambda s: s.get("elevation") or 0)
        for storey in storeys:
            sid = str(storey.get("id") or "")
            sname = str(storey.get("name") or sid)
            short = SHORT_STOREY.get(sname, sname)
            for room in storey.get("rooms") or []:
                rid = str(room.get("id") or "")
                num = str(room.get("number") or "").strip()
                rname = str(room.get("name") or rid)
                label = f"{short} · {(num + ' ') if num else ''}{rname}"
                out.append({"key": f"storey:{sid}/{rid}", "storey_id": sid, "storey_short": short,
                            "storey_name": sname, "room_id": rid, "number": num, "name": rname, "label": label})
        return out

    @staticmethod
    def _catalog(context: PageContext) -> Dict[str, List[Dict[str, str]]]:
        result: Dict[str, List[Dict[str, str]]] = {
            "materials": [], "companies": [], "components": [], "tga_components": [], "documents": []
        }
        if not context.core.available:
            return result
        type_map = {"material": "materials", "company": "companies", "component": "components", "document": "documents"}
        cat = context.core.ask("CATALOG") or {}
        for entry in cat.get("elements") or []:
            bucket = type_map.get(entry.get("type") or "")
            if bucket:
                result[bucket].append({
                    "ref": str(entry.get("ref") or ""),
                    "name": str(entry.get("name") or entry.get("id") or ""),
                    "category": str(entry.get("category") or ""),
                })
        tga = context.core.ask("TGA_CATALOG") or {}
        for ref, elem in sorted((tga.get("elements") or {}).items()):
            if elem.get("type") == "tga-component":
                result["tga_components"].append({
                    "ref": str(ref),
                    "name": str(elem.get("name") or elem.get("id") or ref),
                    "category": str(elem.get("class") or ""),
                })
        for key in result:
            result[key].sort(key=lambda x: x["name"].casefold())
        return result

    @staticmethod
    def _tga_instances(house: Dict[str, Any]) -> List[Dict[str, str]]:
        out: List[Dict[str, str]] = []
        seen = set()

        def add(ref: str, name: str, group: str) -> None:
            if ref and ref not in seen:
                seen.add(ref)
                out.append({"ref": ref, "name": name, "category": group})

        for part in (house.get("installation") or {}).get("parts") or []:
            pid = str(part.get("id") or "")
            label = str(part.get("name") or part.get("component") or pid)
            add(f"part:{pid}", f"{label} ({pid})", str(part.get("trade") or "Einbauteil"))
        for trade_key, title in (("waste_water", "Abwasser"), ("water_supply", "Zuwasser"), ("electrical", "Elektrik")):
            block = house.get(trade_key) or {}
            for run in block.get("runs") or []:
                rid = str(run.get("id") or "")
                add(f"run:{rid}", f"{run.get('name') or rid} ({rid})", title)
            for term in block.get("terminals") or []:
                tid = str(term.get("id") or "")
                add(f"term:{tid}", f"{term.get('name') or tid} ({tid})", title)
        for storey in house.get("storeys") or []:
            sid = str(storey.get("id") or "")
            for circ in (storey.get("heating") or {}).get("circuits") or []:
                cid = str(circ.get("id") or "")
                add(f"heating:{sid}/{cid}", f"FBH {circ.get('name') or cid} ({circ.get('room') or sid})", "Fußbodenheizung")
            for circ in (storey.get("wall_heating") or {}).get("circuits") or []:
                cid = str(circ.get("id") or "")
                add(f"wall_heating:{sid}/{cid}", f"WH {circ.get('name') or cid}", "Wandheizung")
        out.sort(key=lambda x: (x["category"], x["name"].casefold()))
        return out
