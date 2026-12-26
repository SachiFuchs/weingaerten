"""Rule-based plausibility checks for foundation planning (KG 320, no structural replacement)."""
import logging
from typing import Any, Dict, List, Optional

from ..geometry.polygon import Polygon

logger = logging.getLogger(__name__)

AREA_TOL = 0.05
GEG_U_MAX = 0.30


class FoundationChecks:
    """Computes practical building-physics and geometry checks on `model["foundation"]`."""

    @classmethod
    def attach(cls, model: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Evaluate all checks, attach them to `model["foundation"]["checks"]` and return the list."""
        foundation = model.get("foundation")
        if not isinstance(foundation, dict):
            return []
        checks = cls.evaluate(model)
        foundation["checks"] = checks
        return checks

    @classmethod
    def evaluate(cls, model: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Run all 7 plausibility rules without mutating model data."""
        foundation = model.get("foundation")
        if not isinstance(foundation, dict):
            return []
        site = foundation.get("site") or {}
        zones = foundation.get("zones") or []
        footings = foundation.get("footings") or []
        storeys = model.get("storeys_out") or []
        checks: List[Dict[str, Any]] = []
        checks.extend(cls._check_basement_overlap(foundation, zones, storeys))
        checks.extend(cls._check_frost_depth(site, zones, footings))
        checks.extend(cls._check_plinth_height(site, storeys))
        checks.extend(cls._check_fbh_over_earth(model, zones, storeys))
        checks.extend(cls._check_depth_steps(zones))
        checks.extend(cls._check_below_gok_items(site, storeys, model))
        checks.append(cls._check_uncertainty(site, zones, footings))
        logger.debug("foundation checks evaluated: %d entries", len(checks))
        return checks

    @staticmethod
    def _entry(code: str, severity: str, title: str, message: str, where: str) -> Dict[str, Any]:
        return {"code": code, "severity": severity, "title": title, "message": message, "where": where}

    @classmethod
    def _check_basement_overlap(
        cls, foundation: Dict[str, Any], zones: List[Dict[str, Any]], storeys: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        basements = [s for s in storeys if float(s.get("elevation", 0.0)) < -0.5]
        if not basements:
            return []
        results: List[Dict[str, Any]] = []
        for kg in basements:
            kg_poly = cls._storey_poly(kg)
            if not kg_poly:
                continue
            if not zones and foundation.get("polygon"):
                ov = abs(Polygon.signed_area(Polygon.clip(foundation["polygon"], kg_poly)))
                if ov > AREA_TOL:
                    results.append(cls._entry(
                        "basement_ceiling_overlap", "warning", "Kellerdecke als Bodenplatte modelliert",
                        "Die pauschale Bodenplatte überdeckt das Kellergeschoss (%.1f m²). "
                        "Die Platte über dem Keller ist fachlich eine Kellerdecke (KG 350 → /decken)." % ov,
                        "house.foundation",
                    ))
                continue
            for z in zones:
                if z["kind"] == "basement_slab" or float(z["z_top"]) < -0.5:
                    continue
                ov = abs(Polygon.signed_area(Polygon.clip(z["polygon"], kg_poly)))
                if ov > AREA_TOL:
                    results.append(cls._entry(
                        "basement_ceiling_overlap", "warning", "Zone überdeckt Kellergeschoss",
                        "Zone '%s' (OK %.2f m) überlappt den Teilkeller (%.1f m²). Kellerdecke gehört zu /decken."
                        % (z["name"], z["z_top"], ov),
                        "house.foundation.zones.%s" % z["id"],
                    ))
        if not results:
            results.append(cls._entry(
                "basement_ceiling_overlap", "ok", "Kellerdecke sauber getrennt",
                "Keine erdberührte EG-Gründungszone überdeckt den Teilkeller.", "house.foundation",
            ))
        return results

    @classmethod
    def _check_frost_depth(
        cls, site: Dict[str, Any], zones: List[Dict[str, Any]], footings: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        gok = float(site.get("gok", -0.15))
        frost = float(site.get("frost_depth", 1.0))
        issues: List[Dict[str, Any]] = []
        for f in footings:
            depth = gok - float(f["z_bottom"])
            if depth + 1e-4 < frost:
                issues.append(cls._entry(
                    "frost_depth", "warning", "Frosttiefe unterschritten (%s)" % f["name"],
                    "Gründungstiefe %.2f m unter GOK < lokale Frosttiefe %.2f m (UK %.2f m)."
                    % (depth, frost, f["z_bottom"]),
                    "house.foundation.footings.%s" % f["id"],
                ))
        if not footings:
            for z in zones:
                if z["kind"] == "basement_slab":
                    continue
                depth = gok - float(z["z_bottom"])
                if depth + 1e-4 < frost:
                    issues.append(cls._entry(
                        "frost_depth", "warning", "Frostschürze / Frosttiefe prüfen (%s)" % z["name"],
                        "Zone reicht nur %.2f m unter GOK (Frosttiefe %.2f m) – Streifenfundament "
                        "oder Frostschürze dokumentieren." % (depth, frost),
                        "house.foundation.zones.%s" % z["id"],
                    ))
        if not issues:
            issues.append(cls._entry(
                "frost_depth", "ok", "Frosttiefe eingehalten",
                "Alle erfassten Fundamente erreichen die lokale Frosttiefe von %.2f m unter GOK." % frost,
                "house.foundation",
            ))
        return issues

    @classmethod
    def _check_plinth_height(cls, site: Dict[str, Any], storeys: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        ground = next((s for s in storeys if abs(float(s.get("elevation", 0.0))) < 0.05), None)
        eg_z = float(ground["elevation"]) if ground else 0.0
        sides = site.get("gok_sides") or {}
        vals = [float(v) for v in sides.values()] if sides else [float(site.get("gok", -0.15))]
        min_plinth = eg_z - max(vals)
        if min_plinth < 0.15 + 1e-4:
            return [cls._entry(
                "plinth_height", "error", "Sockelhöhe kritisch (%.0f cm, DIN 18533 W4-E)" % (min_plinth * 100),
                "Abstand GOK zu OK Rohboden EG beträgt nur %.2f m (Regelhöhe 30 cm, Minimum 15 cm "
                "mit Sondermaßnahmen). Spritzwasser- und Schwellenabdichtung zwingend planen." % min_plinth,
                "house.foundation.site",
            )]
        if min_plinth < 0.30 - 1e-4:
            return [cls._entry(
                "plinth_height", "warning", "Sockelhöhe unter Regelmaß (%.0f cm)" % (min_plinth * 100),
                "Regelhöhe nach DIN 18533 W4-E ist 30 cm; unter 30 cm sind Sondermaßnahmen "
                "(Kiesstreifen/Rinne, geschützte Lage) erforderlich.",
                "house.foundation.site",
            )]
        return [cls._entry(
            "plinth_height", "ok", "Sockelhöhe im Regelbereich (%.0f cm)" % (min_plinth * 100),
            "Mindestabstand zwischen GOK und EG-Rohboden erfüllt das 30-cm-Regelmaß.", "house.foundation.site",
        )]

    @classmethod
    def _check_fbh_over_earth(
        cls, model: Dict[str, Any], zones: List[Dict[str, Any]], storeys: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        ground = next((s for s in storeys if abs(float(s.get("elevation", 0.0))) < 0.05), None)
        if not ground or not ground.get("heating"):
            return []
        has_wood = any((model["elements"].get(l["material"]) or {}).get("category") == "Holz"
                       for fl in (ground.get("floors") or []) for l in (fl.get("layers") or []))
        issues: List[Dict[str, Any]] = []
        for z in zones:
            if z["kind"] in ("basement_slab", "terrace_slab", "transition"):
                continue
            reasons: List[str] = []
            if not (z.get("waterproofing") or {}).get("present"):
                reasons.append("keine Feuchteabdichtung dokumentiert")
            if has_wood:
                reasons.append("organischer Bestandsboden (Holz/Dielen) im EG-Aufbau")
            u_val = z.get("u_value")
            if u_val is None or u_val > GEG_U_MAX:
                reasons.append("U-Wert %s > GEG 0,30 W/(m²·K)" % ("offen" if u_val is None else "%.2f" % u_val))
            if reasons:
                issues.append(cls._entry(
                    "fbh_over_earth", "error", "Bauphysik-Risiko FBH über Erdreich (%s)" % z["name"],
                    "Im EG ist Fußbodenheizung geplant, aber in dieser nicht unterkellerten Zone: "
                    + "; ".join(reasons) + ". Vor Ausführung Sondieröffnung & Energieberater prüfen!",
                    "house.foundation.zones.%s" % z["id"],
                ))
        return issues

    @classmethod
    def _check_depth_steps(cls, zones: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if len(zones) < 2:
            return []
        zs = [float(z["z_bottom"]) for z in zones]
        diff = max(zs) - min(zs)
        if diff <= 0.50:
            return []
        return [cls._entry(
            "depth_step", "warning", "Sohlensprung / Abtreppungszone (%.2f m)" % diff,
            "Zwischen Teilkeller und nicht unterkellerten Zonen besteht ein Sohlensprung von %.2f m. "
            "Vor Ausschachtungen oder Dränagearbeiten zwingend Statiker hinzuziehen (Grundbruchgefahr)!" % diff,
            "house.foundation",
        )]

    @classmethod
    def _check_below_gok_items(
        cls, site: Dict[str, Any], storeys: List[Dict[str, Any]], model: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        gok = float(site.get("gok", -0.15))
        wells = [w for s in storeys for w in (s.get("light_wells") or [])]
        raw_pens = (model.get("tga") or {}).get("penetrations") or []
        cnt = len(wells) + len([p for p in raw_pens if p.get("storey") == "basement"])
        if cnt == 0:
            return []
        water_cls = site.get("water_class", "unknown")
        sev = "warning" if water_cls in ("unknown", "W2.1-E", "W2.2-E") else "info"
        return [cls._entry(
            "below_gok_openings", sev, "%d erdberührte Öffnungen / Durchdringungen unter GOK" % cnt,
            "%d Lichtschächte und erdberührte Hauseinführungen liegen unter GOK (%.2f m). "
            "Ringraumdichtung, Lichtschacht-Entwässerung und Rückstausicherung passend zu %s prüfen."
            % (len(wells), gok, water_cls),
            "house.foundation",
        )]

    @classmethod
    def _check_uncertainty(
        cls, site: Dict[str, Any], zones: List[Dict[str, Any]], footings: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        items = list(zones) + list(footings)
        total = len(items)
        assumed = sum(1 for x in items if x.get("verification", "assumed") == "assumed")
        pct = int(round((assumed / total) * 100)) if total else 100
        has_geo = bool(site.get("geotechnical_report"))
        sev = "warning" if pct > 50 or not has_geo else ("info" if pct > 0 else "ok")
        geo_txt = "Baugrundgutachten vorhanden" if has_geo else "kein Baugrundgutachten hinterlegt"
        return cls._entry(
            "uncertainty_ratio", sev, "Datenstand: %d %% geschätzt (%d/%d Bauteile)" % (pct, assumed, total),
            "%s; Wassereinwirkungsklasse: %s. Geschätzte Bestandsdaten vor Vergabe/Eigenleistung "
            "durch Bauakte, Sondieröffnung oder Fachplaner verifizieren."
            % (geo_txt, site.get("water_class", "unknown")),
            "house.foundation",
        )

    @staticmethod
    def _storey_poly(storey: Dict[str, Any]) -> Optional[List[tuple]]:
        rings = storey.get("outline") or []
        if rings and rings[0].get("points"):
            return [tuple(p) for p in rings[0]["points"]]
        pts = [p for w in (storey.get("walls") or []) for p in (w.get("footprint") or [])]
        if not pts:
            return None
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
