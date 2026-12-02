"""Isolated sandbox tests for IFC4 STEP export, import, completeness, versioning, backup/restore & fallback."""
import json
import os
import shutil
import sys
import tempfile

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT, "code"))


def _call(command: str, **kwargs):
    import weingaerten_core
    return json.loads(weingaerten_core.handle(json.dumps(dict(kwargs, command=command))))


def _build_external_ifc4() -> str:
    from weingaerten_core.ifc.step_writer import StepWriter
    from weingaerten_core.ifc.ifc_geometry import IfcGeometry
    from weingaerten_core.ifc.ifc_guid import IfcGuid

    w = StepWriter()
    p = w.add("IFCPERSON", None, "Ext", None, None, None, None, None, None)
    org = w.add("IFCORGANIZATION", None, "Ext", None, None, None)
    po = w.add("IFCPERSONANDORGANIZATION", w.ref(p), w.ref(org), None)
    app = w.add("IFCAPPLICATION", w.ref(org), "1.0", "ExtCAD", "EXT")
    oh = w.add("IFCOWNERHISTORY", w.ref(po), w.ref(app), None, w.enum("READWRITE"), None, None, None, 1700000000)
    origin = w.ref(w.placement3d((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)))
    ctx = w.add("IFCGEOMETRICREPRESENTATIONCONTEXT", None, "Model", 3, 1e-5, origin, None)
    u = w.add("IFCSIUNIT", w.derived(), w.enum("LENGTHUNIT"), None, w.enum("METRE"))
    units = w.add("IFCUNITASSIGNMENT", [w.ref(u)])
    proj = w.add("IFCPROJECT", IfcGuid.from_key("ext:proj"), w.ref(oh), "Fremdhaus", None, None, None, None, [w.ref(ctx)], w.ref(units))
    site = w.add("IFCSITE", IfcGuid.from_key("ext:site"), w.ref(oh), "Site", None, None, origin, None, None, w.enum("ELEMENT"), None, None, None, None, None)
    bldg = w.add("IFCBUILDING", IfcGuid.from_key("ext:bldg"), w.ref(oh), "Fremdhaus", None, None, origin, None, None, w.enum("ELEMENT"), None, None, None)
    st = w.add("IFCBUILDINGSTOREY", IfcGuid.from_key("ext:eg"), w.ref(oh), "EG", None, None, origin, None, None, w.enum("ELEMENT"), 0.0)
    w.add("IFCRELAGGREGATES", IfcGuid.from_key("ext:a1"), w.ref(oh), None, None, w.ref(proj), [w.ref(site)])
    w.add("IFCRELAGGREGATES", IfcGuid.from_key("ext:a2"), w.ref(oh), None, None, w.ref(site), [w.ref(bldg)])
    w.add("IFCRELAGGREGATES", IfcGuid.from_key("ext:a3"), w.ref(oh), None, None, w.ref(bldg), [w.ref(st)])

    g = IfcGeometry(w, ctx)
    slab_s = g.extruded_polygon([[0, 0], [8, 0], [8, 6], [0, 6]], -0.25, 0.0)
    slab = w.add("IFCSLAB", IfcGuid.from_key("ext:slab"), w.ref(oh), "Boden", None, None, origin, w.ref(slab_s), None, w.enum("BASESLAB"))
    wall_polys = [
        ("Nord", [[0, 0], [8, 0], [8, 0.3], [0, 0.3]]),
        ("Ost", [[7.7, 0.3], [8, 0.3], [8, 5.7], [7.7, 5.7]]),
        ("Sued", [[0, 5.7], [8, 5.7], [8, 6], [0, 6]]),
        ("West", [[0, 0.3], [0.3, 0.3], [0.3, 5.7], [0, 5.7]]),
    ]
    contained = [w.ref(slab)]
    for idx, (wname, poly) in enumerate(wall_polys):
        ws = g.extruded_polygon(poly, 0.0, 2.75)
        weid = w.add("IFCWALL", IfcGuid.from_key("ext:w" + wname), w.ref(oh), wname, None, None, origin, w.ref(ws), None, w.enum("STANDARD"))
        contained.append(w.ref(weid))
        if idx == 2:
            os = g.extruded_polygon([[2.0, 5.7], [3.2, 5.7], [3.2, 6.0], [2.0, 6.0]], 0.9, 2.25)
            oeid = w.add("IFCOPENINGELEMENT", IfcGuid.from_key("ext:o1"), w.ref(oh), "F1", None, None, origin, w.ref(os), None, w.enum("OPENING"))
            w.add("IFCRELVOIDSELEMENT", IfcGuid.from_key("ext:v1"), w.ref(oh), None, None, w.ref(weid), w.ref(oeid))
            feid = w.add("IFCWINDOW", IfcGuid.from_key("ext:f1"), w.ref(oh), "Fenster", None, None, origin, w.ref(os), None, w.enum("WINDOW"))
            w.add("IFCRELFILLSELEMENT", IfcGuid.from_key("ext:fl1"), w.ref(oh), None, None, w.ref(oeid), w.ref(feid))
            contained.append(w.ref(feid))
    sp_s = g.extruded_polygon([[0.3, 0.3], [7.7, 0.3], [7.7, 5.7], [0.3, 5.7]], 0.0, 2.75)
    sp = w.add("IFCSPACE", IfcGuid.from_key("ext:sp"), w.ref(oh), "1", "Wohnen", None, origin, w.ref(sp_s), "Wohnen", w.enum("ELEMENT"), w.enum("INTERNAL"), None)
    contained.append(w.ref(sp))
    w.add("IFCRELCONTAINEDINSPATIALSTRUCTURE", IfcGuid.from_key("ext:cont"), w.ref(oh), None, None, contained, w.ref(st))
    return w.render("External IFC4", "external.ifc")


def main() -> int:
    tmp_root = tempfile.mkdtemp(prefix="wg-ifc-smoke-")
    ifc_dir = os.path.join(tmp_root, "ifc-versions")
    orig_copy = os.path.join(tmp_root, "orig")
    train_copy = os.path.join(tmp_root, "train")
    fails = []

    def check(label: str, cond: bool, detail: str = "") -> None:
        print(("OK   " if cond else "FAIL ") + label + ((" (" + detail + ")") if detail and not cond else ""))
        if not cond:
            fails.append(label)

    try:
        orig_root = os.path.join(PROJECT, "homes", "original")
        for sub in ("catalog", "house"):
            shutil.copytree(os.path.join(orig_root, sub), os.path.join(orig_copy, sub),
                            ignore=lambda d, names: [n for n in names if n.startswith("imported_")])
            shutil.copytree(os.path.join(PROJECT, "homes", "training", sub), os.path.join(train_copy, sub))
        os.environ["WEINGAERTEN_IFC_DIR"] = ifc_dir

        # 1. Export Original ("used" and "full")
        os.environ["WEINGAERTEN_HOME"] = orig_copy
        exp_used = _call("IFC_EXPORT", name="Orig Used", note="Sandbox v1", catalog_scope="used")
        check("Export Original (used)", exp_used.get("ok") and exp_used["version"]["sha256"])
        v1_id = exp_used["version"]["id"]

        exp_full = _call("IFC_EXPORT", name="Orig Full", note="Sandbox v2", catalog_scope="full")
        check("Export Original (full)", exp_full.get("ok") and exp_full["version"]["version"] == "v2")

        # 2. Original overwrite guard
        os.environ["WEINGAERTEN_HOME"] = orig_root
        guard_real = _call("IFC_IMPORT", id=v1_id, confirm_original=False)
        check("Original overwrite guard rejects unconfirmed import", "error" in guard_real and "Sicherheitsabfrage" in guard_real["error"])

        # 3. Completeness check of v1 against Original
        os.environ["WEINGAERTEN_HOME"] = orig_copy
        chk_used = _call("IFC_CHECK", id=v1_id)
        check("Completeness check v1 (used) == 100%", chk_used.get("ok") and chk_used.get("score_pct") == 100.0,
              str([c for c in chk_used.get("checks", []) if not c["ok"]]))

        chk_full = _call("IFC_CHECK", id=exp_full["version"]["id"])
        check("Completeness check v2 (full) == 100%", chk_full.get("ok") and chk_full.get("score_pct") == 100.0,
              str([c for c in chk_full.get("checks", []) if not c["ok"]]))

        # 4. Import Original v1 into Trainingshaus sandbox
        os.environ["WEINGAERTEN_HOME"] = train_copy
        pre_train_val = _call("VALIDATE")
        prev = _call("IFC_PREVIEW", id=v1_id)
        check("Preview v1 in Trainingshaus", prev.get("ok") and prev.get("mode") == "weingaerten_lossless")

        imp = _call("IFC_IMPORT", id=v1_id, create_backup=True)
        check("Import v1 into Trainingshaus + auto-backup", imp.get("ok") and imp.get("backup_version") is not None)
        backup_id = imp["backup_version"]["id"]

        val_after = _call("VALIDATE")
        check("Trainingshaus VALIDATE ok after import", val_after.get("ok") and not val_after.get("errors"))

        chk_train = _call("IFC_CHECK", id=v1_id)
        check("Trainingshaus completeness vs v1 == 100%", chk_train.get("ok") and chk_train.get("score_pct") == 100.0,
              str([c for c in chk_train.get("checks", []) if not c["ok"]]))

        # 5. Restore backup of old Testhaus
        restored = _call("IFC_IMPORT", id=backup_id, create_backup=False)
        val_restored = _call("VALIDATE")
        check("Backup restore recovers old Testhaus counts",
              restored.get("ok") and val_restored.get("counts", {}).get("walls") == pre_train_val["counts"]["walls"])

        # 6. Upload & Best-effort fallback import of external IFC4
        ext_ifc = _build_external_ifc4()
        up = _call("IFC_UPLOAD", filename="fremd.ifc", content=ext_ifc, name="Fremd IFC4")
        check("Upload external IFC4", up.get("ok") and up["version"]["source_label"] == "Upload")
        ext_imp = _call("IFC_IMPORT", id=up["version"]["id"], create_backup=False)
        check("Fallback import external IFC4",
              ext_imp.get("ok") and ext_imp.get("mode") == "external_best_effort" and len(ext_imp.get("warnings") or []) >= 1)

        # 7. Version list & delete
        listed = _call("IFC_LIST")
        check("Version list contains all sources", len(listed.get("versions") or []) >= 4)
        deleted = _call("IFC_DELETE", id=up["version"]["id"])
        check("Delete version works", deleted.get("deleted") is True)

        print("FAILS:", fails if fails else "none")
        return 1 if fails else 0
    finally:
        os.environ.pop("WEINGAERTEN_IFC_DIR", None)
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
