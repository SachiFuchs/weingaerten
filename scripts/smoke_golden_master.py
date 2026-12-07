"""Real-house Golden Master verification for Weingärten (VALIDATE, HOUSE, BOM).

Compares canonical JSON outputs of the read-only core commands VALIDATE, HOUSE, and BOM
against a reviewed, reproducible baseline tied to an exact SHA-256 input snapshot.

Baseline files are stored under scripts/golden_master/ by default (ignored by git so
private house data is not accidentally committed).

Usage:
    python scripts/smoke_golden_master.py                  # read-only check
    python scripts/smoke_golden_master.py --accept         # create first baseline after review
    python scripts/smoke_golden_master.py --replace        # replace existing baseline after review
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPTS_DIR)
CODE_DIR = os.path.join(PROJECT_DIR, "code")
DEFAULT_HOME = os.path.join(PROJECT_DIR, "homes", "original")
DEFAULT_BASELINE_DIR = os.path.join(SCRIPTS_DIR, "golden_master")

BASELINE_VERSION = 1
COMMANDS: Tuple[str, ...] = ("VALIDATE", "HOUSE", "BOM")
EXCLUDED_DIR_PREFIXES: Tuple[str, ...] = ("imported_",)


def _norm_path(path: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def resolve_home(cli_home: Optional[str], env: Optional[Dict[str, str]] = None) -> str:
    """Resolve and validate the home directory, rejecting conflicting WEINGAERTEN_HOME vs --home."""
    env_map = os.environ if env is None else env
    env_home = env_map.get("WEINGAERTEN_HOME")

    if cli_home and env_home:
        if _norm_path(cli_home) != _norm_path(env_home):
            raise ValueError(
                f"Conflicting home paths: --home={os.path.abspath(cli_home)} vs WEINGAERTEN_HOME={os.path.abspath(env_home)}"
            )
        chosen = os.path.realpath(os.path.abspath(cli_home))
    elif cli_home:
        chosen = os.path.realpath(os.path.abspath(cli_home))
    elif env_home:
        chosen = os.path.realpath(os.path.abspath(env_home))
    else:
        chosen = os.path.realpath(os.path.abspath(DEFAULT_HOME))

    if not os.path.isdir(chosen):
        raise ValueError(f"Home directory does not exist: {chosen}")
    for sub in ("catalog", "house"):
        if not os.path.isdir(os.path.join(chosen, sub)):
            raise ValueError(f"Home directory missing '{sub}' subfolder: {chosen}")
    return chosen


def canonical_json(obj: Any) -> str:
    """Serialize obj to canonical UTF-8 JSON (sorted keys, stable encoding, no NaN)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def sha256_text(text: str) -> str:
    """Return hex SHA-256 digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_input_fingerprint(home: str) -> Dict[str, Any]:
    """Compute sorted relative JSON file digests under catalog/ and house/ (excluding imported_*)."""
    files: Dict[str, str] = {}
    for sub in ("catalog", "house"):
        sub_dir = os.path.join(home, sub)
        if not os.path.isdir(sub_dir):
            continue
        for root, dirs, names in os.walk(sub_dir):
            dirs[:] = sorted(d for d in dirs if not any(d.startswith(p) for p in EXCLUDED_DIR_PREFIXES))
            for name in sorted(names):
                if not name.endswith(".json"):
                    continue
                full = os.path.join(root, name)
                rel = os.path.relpath(full, home).replace("\\", "/")
                with open(full, "rb") as handle:
                    files[rel] = hashlib.sha256(handle.read()).hexdigest()

    sorted_items = sorted(files.items())
    aggregate = sha256_text(canonical_json(sorted_items))
    return {
        "home": home,
        "file_count": len(sorted_items),
        "excluded_prefixes": ["catalog/imported_"],
        "input_fingerprint": aggregate,
        "files": dict(sorted_items),
    }


def run_core_commands(home: str, code_dir: str = CODE_DIR) -> Dict[str, Any]:
    """Set WEINGAERTEN_HOME before importing weingaerten_core and execute VALIDATE, HOUSE, BOM."""
    os.environ["WEINGAERTEN_HOME"] = home
    if code_dir not in sys.path:
        sys.path.insert(0, code_dir)
    import weingaerten_core  # noqa: E402

    outputs: Dict[str, Any] = {}
    for cmd in COMMANDS:
        raw = weingaerten_core.handle(json.dumps({"command": cmd}))
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise RuntimeError(f"Core command {cmd} returned non-object JSON")
        if "error" in parsed and parsed["error"]:
            raise RuntimeError(f"Core command {cmd} returned error: {parsed['error']}")
        outputs[cmd] = parsed
    return outputs


def summarize_outputs(outputs: Dict[str, Any]) -> Dict[str, Any]:
    """Build a human-readable summary of VALIDATE, HOUSE, and BOM outputs."""
    val = outputs.get("VALIDATE", {})
    house = outputs.get("HOUSE", {})
    bom = outputs.get("BOM", {})

    storeys = house.get("storeys") or []
    wall_count = sum(len(s.get("walls") or []) for s in storeys if isinstance(s, dict))
    room_count = sum(len(s.get("rooms") or []) for s in storeys if isinstance(s, dict))
    opening_count = sum(
        len(w.get("openings") or [])
        for s in storeys
        if isinstance(s, dict)
        for w in (s.get("walls") or [])
        if isinstance(w, dict)
    )
    bom_section_counts = {
        k: (len(v) if isinstance(v, (list, dict)) else 1)
        for k, v in sorted(bom.items())
        if not k.startswith("_")
    }
    return {
        "validate_ok": bool(val.get("ok")),
        "validate_errors": len(val.get("errors") or []),
        "validate_warnings": len(val.get("warnings") or []),
        "validate_counts": val.get("counts") or {},
        "house_id": house.get("id"),
        "storeys": len(storeys),
        "walls": wall_count,
        "rooms": room_count,
        "openings": opening_count,
        "bom_sections": bom_section_counts,
    }


def diff_json(expected: Any, actual: Any, path: str = "$", max_diffs: int = 30) -> List[str]:
    """Return human-readable field-level differences between two JSON structures."""
    diffs: List[str] = []

    def _walk(exp: Any, act: Any, cur: str) -> None:
        if len(diffs) >= max_diffs:
            return
        if type(exp) is not type(act):
            diffs.append(f"{cur}: type {type(exp).__name__} ({exp!r}) != {type(act).__name__} ({act!r})")
            return
        if isinstance(exp, dict):
            all_keys = sorted(set(exp.keys()) | set(act.keys()))
            for k in all_keys:
                if len(diffs) >= max_diffs:
                    return
                child = f"{cur}.{k}"
                if k not in act:
                    diffs.append(f"{child}: removed (was {exp[k]!r})")
                elif k not in exp:
                    diffs.append(f"{child}: added ({act[k]!r})")
                else:
                    _walk(exp[k], act[k], child)
        elif isinstance(exp, list):
            if len(exp) != len(act):
                diffs.append(f"{cur}: list length {len(exp)} != {len(act)}")
            for idx in range(min(len(exp), len(act))):
                if len(diffs) >= max_diffs:
                    return
                _walk(exp[idx], act[idx], f"{cur}[{idx}]")
        else:
            if exp != act:
                diffs.append(f"{cur}: {exp!r} != {act!r}")

    _walk(expected, actual, path)
    return diffs


def _atomic_write_text(path: str, content: str) -> None:
    parent = os.path.dirname(path)
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".gm-", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def _baseline_paths(baseline_dir: str) -> Tuple[str, Dict[str, str]]:
    meta_path = os.path.join(baseline_dir, "baseline.json")
    out_dir = os.path.join(baseline_dir, "outputs")
    cmd_paths = {cmd: os.path.join(out_dir, f"{cmd.lower()}.json") for cmd in COMMANDS}
    return meta_path, cmd_paths


def load_baseline(baseline_dir: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Load and validate baseline metadata and canonical outputs from baseline_dir."""
    meta_path, cmd_paths = _baseline_paths(baseline_dir)
    if not os.path.isfile(meta_path):
        raise FileNotFoundError(f"Baseline metadata missing: {meta_path}")
    with open(meta_path, "r", encoding="utf-8") as handle:
        meta = json.load(handle)
    if not isinstance(meta, dict) or meta.get("version") != BASELINE_VERSION:
        raise ValueError(f"Malformed or unsupported baseline metadata in {meta_path}")
    for key in ("snapshot", "outputs", "summary"):
        if key not in meta or not isinstance(meta[key], dict):
            raise ValueError(f"Baseline metadata missing '{key}' object")
    if "input_fingerprint" not in meta["snapshot"] or "files" not in meta["snapshot"]:
        raise ValueError("Baseline snapshot missing input_fingerprint or files")

    stored_outputs: Dict[str, Any] = {}
    for cmd in COMMANDS:
        expected_digest = meta["outputs"].get(cmd)
        if not isinstance(expected_digest, str) or len(expected_digest) != 64:
            raise ValueError(f"Baseline missing valid SHA-256 digest for {cmd}")
        path = cmd_paths[cmd]
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Baseline canonical output missing for {cmd}: {path}")
        with open(path, "r", encoding="utf-8") as handle:
            raw = handle.read()
        parsed = json.loads(raw)
        if sha256_text(canonical_json(parsed)) != expected_digest:
            raise ValueError(f"Baseline output file for {cmd} does not match stored digest in baseline.json")
        stored_outputs[cmd] = parsed
    return meta, stored_outputs


def save_baseline(baseline_dir: str, snapshot: Dict[str, Any], outputs: Dict[str, Any]) -> Dict[str, Any]:
    """Atomically write baseline.json and full canonical outputs for VALIDATE, HOUSE, BOM."""
    meta_path, cmd_paths = _baseline_paths(baseline_dir)
    out_digests: Dict[str, str] = {}
    for cmd in COMMANDS:
        canon = canonical_json(outputs[cmd])
        out_digests[cmd] = sha256_text(canon)
        _atomic_write_text(cmd_paths[cmd], canon)

    meta = {
        "version": BASELINE_VERSION,
        "snapshot": snapshot,
        "outputs": out_digests,
        "summary": summarize_outputs(outputs),
    }
    _atomic_write_text(meta_path, json.dumps(meta, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return meta


def _diff_file_maps(expected: Dict[str, str], actual: Dict[str, str], limit: int = 20) -> List[str]:
    changes: List[str] = []
    for rel in sorted(set(expected.keys()) | set(actual.keys())):
        if rel not in actual:
            changes.append(f"  - removed: {rel}")
        elif rel not in expected:
            changes.append(f"  + added:   {rel}")
        elif expected[rel] != actual[rel]:
            changes.append(f"  ~ changed: {rel} ({expected[rel][:12]} -> {actual[rel][:12]})")
        if len(changes) >= limit:
            changes.append("  ... (more file changes truncated)")
            break
    return changes


def execute_golden_master(
    cli_home: Optional[str] = None,
    baseline_dir: str = DEFAULT_BASELINE_DIR,
    mode: str = "check",
    code_dir: str = CODE_DIR,
) -> int:
    """Execute check / accept / replace and return process exit code (0 = ok, 1 = fail)."""
    try:
        home = resolve_home(cli_home)
    except ValueError as exc:
        print(f"ERROR: {exc}")
        return 1

    meta_path, _ = _baseline_paths(baseline_dir)
    if mode == "accept" and os.path.exists(meta_path):
        print(f"ERROR: Baseline already exists at {meta_path}. Use --replace after reviewing the diff.")
        return 1
    if mode == "replace" and not os.path.isfile(meta_path):
        print(f"ERROR: No existing baseline at {meta_path} to replace. Use --accept for the first baseline.")
        return 1

    before = compute_input_fingerprint(home)
    try:
        outputs = run_core_commands(home, code_dir=code_dir)
    except Exception as exc:
        print(f"ERROR: Core command execution failed: {exc}")
        return 1
    after = compute_input_fingerprint(home)

    if before["input_fingerprint"] != after["input_fingerprint"]:
        print("ERROR: Input files changed during Golden Master execution!")
        for line in _diff_file_maps(before["files"], after["files"]):
            print(line)
        return 1

    summary = summarize_outputs(outputs)
    if not summary["validate_ok"]:
        print(
            f"ERROR: VALIDATE returned ok=False ({summary['validate_errors']} errors, "
            f"{summary['validate_warnings']} warnings). Unhealthy state cannot be accepted or pass."
        )
        return 1

    if mode == "accept":
        meta = save_baseline(baseline_dir, before, outputs)
        print(f"ACCEPTED initial Golden Master baseline -> {meta_path}")
        print(f"  Home:        {home}")
        print(f"  Input hash:  {before['input_fingerprint'][:16]} ({before['file_count']} files)")
        print(f"  Summary:     {json.dumps(meta['summary'], ensure_ascii=False)}")
        return 0

    try:
        old_meta, old_outputs = load_baseline(baseline_dir)
    except Exception as exc:
        print(f"ERROR: Failed to load baseline from {baseline_dir}: {exc}")
        return 1

    input_changed = old_meta["snapshot"]["input_fingerprint"] != before["input_fingerprint"]
    output_diffs: Dict[str, List[str]] = {}
    for cmd in COMMANDS:
        new_digest = sha256_text(canonical_json(outputs[cmd]))
        if new_digest != old_meta["outputs"][cmd]:
            output_diffs[cmd] = diff_json(old_outputs[cmd], outputs[cmd])

    if mode == "replace":
        print(f"Replacing Golden Master baseline at {meta_path}")
        print(f"  Home:       {home}")
        print(
            f"  Input hash: {old_meta['snapshot']['input_fingerprint'][:16]} -> {before['input_fingerprint'][:16]}"
        )
        if input_changed:
            print("  Input changes:")
            for line in _diff_file_maps(old_meta["snapshot"]["files"], before["files"]):
                print(line)
        if output_diffs:
            print("  Output diffs:")
            for cmd, diffs in output_diffs.items():
                print(f"    [{cmd}] {len(diffs)} diff(s):")
                for d in diffs[:15]:
                    print(f"      {d}")
        else:
            print("  Output diffs: none")
        save_baseline(baseline_dir, before, outputs)
        print("REPLACED Golden Master baseline successfully.")
        return 0

    # Ordinary read-only check
    failed = False
    if input_changed:
        failed = True
        print(
            f"FAIL: Input fingerprint mismatch: expected {old_meta['snapshot']['input_fingerprint'][:16]}, "
            f"got {before['input_fingerprint'][:16]}"
        )
        for line in _diff_file_maps(old_meta["snapshot"]["files"], before["files"]):
            print(line)

    if output_diffs:
        failed = True
        for cmd, diffs in output_diffs.items():
            print(f"FAIL: {cmd} output differs from baseline ({len(diffs)} diff(s) shown):")
            for d in diffs:
                print(f"  {d}")

    if failed:
        print("FAILED: Golden Master check did not match baseline (baseline was NOT modified).")
        return 1

    print(
        f"OK: Golden Master matches ({before['file_count']} input files, "
        f"input={before['input_fingerprint'][:12]}, "
        f"storeys={summary['storeys']}, walls={summary['walls']}, "
        f"rooms={summary['rooms']}, openings={summary['openings']}, "
        f"warnings={summary['validate_warnings']})"
    )
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Real-house Golden Master check for Weingärten.")
    parser.add_argument("--home", default=None, help="Path to house snapshot (must match WEINGAERTEN_HOME if set).")
    parser.add_argument("--baseline-dir", default=DEFAULT_BASELINE_DIR, help="Directory holding baseline.json and outputs/.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--accept", action="store_true", help="Create initial baseline after review.")
    group.add_argument("--replace", action="store_true", help="Replace existing baseline after review.")
    args = parser.parse_args(argv)

    mode = "accept" if args.accept else ("replace" if args.replace else "check")
    return execute_golden_master(cli_home=args.home, baseline_dir=args.baseline_dir, mode=mode)


if __name__ == "__main__":
    sys.exit(main())
