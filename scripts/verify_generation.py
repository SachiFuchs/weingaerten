"""Mandatory post-generation quality gate for Weingärten.

Runs all required verification stages in order and exits 0 only when every mandatory stage passes:
1. spec_markers  - Verify core and web spec-section SHA-256 markers and required package files.
2. compile       - Compile weingaerten_core and weingaerten_web with compileall.
3. architecture  - Run AST-based dependency and cycle checks (check_architecture.py).
4. geometry      - Run focused geometry unit and building-level regressions (smoke_geometry.py).
5. golden_master - Verify real-house Golden Master read-only (smoke_golden_master.py).
6. test_suite    - Start an isolated web server on an ephemeral port against a temporary copy of
                   homes/original, run scripts/run_tests.py (without mutating test_history or
                   scripts/test_results.json), and validate fresh, complete, all-passing results.
7. scenarios     - Run Testhaus scenario suite (scripts/run_tests.py --level szenario --home testhaus)
                   and validate fresh, complete, all-passing results.

Usage:
    python scripts/verify_generation.py
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPTS_DIR)
CODE_DIR = os.path.join(PROJECT_DIR, "code")
DEFAULT_HOME = os.path.join(PROJECT_DIR, "homes", "original")
DEFAULT_BASELINE_DIR = os.path.join(SCRIPTS_DIR, "golden_master")

SPEC_ITEMS: Tuple[Tuple[str, str, str], ...] = (
    ("weingaerten-core.md", "Core specification", "weingaerten_core"),
    ("weingaerten-web.md", "Server specification", "weingaerten_web"),
)

REQUIRED_PACKAGE_FILES: Tuple[str, ...] = (
    os.path.join("weingaerten_core", "__init__.py"),
    os.path.join("weingaerten_core", "command_handler.py"),
    os.path.join("weingaerten_web", "__main__.py"),
    os.path.join("weingaerten_web", "web_application.py"),
    os.path.join("weingaerten_web", "core_client.py"),
)

REQUIRED_SUITE_TESTS: Set[str] = {
    "check_architecture.py",
    "check_clean_code.py",
    "smoke_geometry.py",
    "smoke_golden_master.py",
    "check_web.py",
    "check_kat_js.py",
    "check_haus3d_js.py",
    "check_documents.py",
}

REQUIRED_SCENARIO_TESTS: Set[str] = {
    "scen_walls.py",
    "scen_rooms.py",
    "scen_roof.py",
}


@dataclass
class StageResult:
    """Outcome of one quality-gate stage."""

    name: str
    ok: bool
    seconds: float
    summary: str
    details: List[str]


def compute_spec_hash(md_path: str, section_heading: str) -> str:
    """Compute the SHA-256 digest of a Markdown spec section using the generator's exact algorithm."""
    with open(md_path, "r", encoding="utf-8", newline="") as handle:
        raw = handle.read()
    pattern = r"(?s)\n## " + re.escape(section_heading) + r".*?(?=\n## |\Z)"
    match = re.search(pattern, raw)
    if not match:
        raise ValueError(f"Section '## {section_heading}' not found in {md_path}")
    normalized = match.group(0).replace("\r\n", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def verify_spec_markers(project_dir: str = PROJECT_DIR, code_dir: str = CODE_DIR) -> StageResult:
    """Verify spec-section hashes against code/.hash/*.sha256 and confirm required package files exist."""
    start = time.time()
    errors: List[str] = []

    for rel_file in REQUIRED_PACKAGE_FILES:
        full = os.path.join(code_dir, rel_file)
        if not os.path.isfile(full):
            errors.append(f"Missing required generated file: {full}")

    for md_name, section, package in SPEC_ITEMS:
        md_path = os.path.join(project_dir, md_name)
        hash_path = os.path.join(code_dir, ".hash", f"{package}.sha256")
        if not os.path.isfile(md_path):
            errors.append(f"Missing specification file: {md_path}")
            continue
        if not os.path.isfile(hash_path):
            errors.append(f"Missing spec hash marker: {hash_path}")
            continue
        try:
            expected = compute_spec_hash(md_path, section)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        with open(hash_path, "r", encoding="utf-8") as handle:
            stored = handle.read().strip().lower()
        if stored != expected:
            errors.append(
                f"Stale spec marker for {package}: stored={stored[:16]} != spec={expected[:16]} "
                f"(regenerate {package} from {md_name} '## {section}' - do not mask by rewriting the hash)"
            )

    elapsed = round(time.time() - start, 2)
    if errors:
        return StageResult("spec_markers", False, elapsed, f"{len(errors)} marker/package error(s)", errors)
    return StageResult("spec_markers", True, elapsed, "Core & web spec markers and required files verified", [])


def run_compile_stage(code_dir: str = CODE_DIR) -> StageResult:
    """Compile weingaerten_core and weingaerten_web via compileall."""
    start = time.time()
    errors: List[str] = []
    for pkg in ("weingaerten_core", "weingaerten_web"):
        pkg_path = os.path.join(code_dir, pkg)
        if not os.path.isdir(pkg_path):
            errors.append(f"Missing package directory: {pkg_path}")
            continue
        proc = subprocess.run(
            [sys.executable, "-m", "compileall", "-q", pkg_path],
            cwd=PROJECT_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            out = (proc.stdout + "\n" + proc.stderr).strip()
            errors.append(f"compileall failed for {pkg}: {out[:400]}")
    elapsed = round(time.time() - start, 2)
    if errors:
        return StageResult("compile", False, elapsed, "Compilation failed", errors)
    return StageResult("compile", True, elapsed, "Compiled weingaerten_core and weingaerten_web", [])


def _run_script_stage(name: str, cmd: List[str], env: Optional[Dict[str, str]] = None, timeout: int = 300) -> StageResult:
    start = time.time()
    try:
        proc = subprocess.run(
            cmd,
            cwd=PROJECT_DIR,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return StageResult(name, False, round(time.time() - start, 2), f"Timeout after {timeout}s", [])

    lines = [line.rstrip() for line in (proc.stdout + "\n" + proc.stderr).splitlines() if line.strip()]
    elapsed = round(time.time() - start, 2)
    if proc.returncode != 0:
        return StageResult(name, False, elapsed, f"Exited with code {proc.returncode}", lines[-25:])
    summary = lines[-1] if lines else "OK"
    return StageResult(name, True, elapsed, summary[:200], [])


def verify_result_record(
    result_file: str,
    started_at: datetime.datetime,
    required_tests: Set[str],
) -> Tuple[bool, str, List[str]]:
    """Validate that a runner JSON result file is fresh, well-formed, complete, and 100% passing."""
    errors: List[str] = []
    if not os.path.isfile(result_file):
        return False, "Missing result file", [f"Expected result file not found: {result_file}"]
    try:
        with open(result_file, "r", encoding="utf-8") as handle:
            record = json.load(handle)
    except Exception as exc:
        return False, "Malformed result JSON", [f"Could not parse {result_file}: {exc}"]

    if not isinstance(record, dict) or not isinstance(record.get("results"), list):
        return False, "Malformed result structure", [f"Missing 'results' list in {result_file}"]

    ts_raw = record.get("time")
    if not isinstance(ts_raw, str):
        errors.append("Result record missing 'time' timestamp")
    else:
        try:
            ts = datetime.datetime.fromisoformat(ts_raw)
            if ts < started_at - datetime.timedelta(seconds=2):
                errors.append(f"Stale result record: {ts.isoformat()} < run start {started_at.isoformat()}")
        except ValueError:
            errors.append(f"Invalid timestamp in result record: {ts_raw!r}")

    results = record["results"]
    if not results:
        errors.append("Result record contains 0 tests")

    seen: Dict[str, Dict[str, Any]] = {}
    for entry in results:
        if not isinstance(entry, dict) or "name" not in entry or "status" not in entry:
            errors.append(f"Malformed test result entry: {entry!r}")
            continue
        tname = entry["name"]
        seen[tname] = entry
        if entry["status"] != "ok":
            errors.append(f"{tname} [{entry.get('level', '?')}]: {entry['status']} - {entry.get('message', '')}")

    missing = sorted(required_tests - set(seen.keys()))
    if missing:
        errors.append(f"Required tests were not discovered/run: {', '.join(missing)}")

    if errors:
        return False, f"{len(errors)} suite verification issue(s) across {len(results)} test(s)", errors
    return True, f"All {len(results)} discovered tests passed (0 failed, 0 skipped)", []


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _copy_isolated_home(source_home: str, dest_home: str) -> None:
    def _ignore(dirpath: str, names: List[str]) -> List[str]:
        ignored: List[str] = []
        for n in names:
            if n == ".weingaerten.lock" or n.startswith("imported_"):
                ignored.append(n)
        return ignored

    shutil.copytree(source_home, dest_home, ignore=_ignore)


def _start_isolated_server(code_dir: str, isolated_home: str, port: int, log_path: str) -> Tuple[subprocess.Popen, str]:
    env = dict(os.environ, WEINGAERTEN_HOME=isolated_home, PYTHONIOENCODING="utf-8")
    web_pkg = os.path.join(code_dir, "weingaerten_web")
    log_handle = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, web_pkg, str(port)],
        cwd=PROJECT_DIR,
        env=env,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
    )
    log_handle.close()
    base_url = f"http://localhost:{port}"
    deadline = time.time() + 30.0
    while time.time() < deadline:
        if proc.poll() is not None:
            out = open(log_path, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(log_path) else ""
            raise RuntimeError(f"Isolated web server exited early (code {proc.returncode}): {out[:400]}")
        try:
            with urllib.request.urlopen(base_url + "/about", timeout=2) as resp:
                if resp.status == 200:
                    return proc, base_url
        except (urllib.error.URLError, OSError):
            time.sleep(0.3)
    proc.terminate()
    raise RuntimeError(f"Isolated web server did not become ready on {base_url} within 30s")


def run_isolated_suite_stages(
    code_dir: str = CODE_DIR,
    source_home: str = DEFAULT_HOME,
    run_scenarios: bool = True,
) -> List[StageResult]:
    """Run the full test suite and Testhaus scenarios against an isolated test server and temp outputs."""
    results: List[StageResult] = []
    tmp_root = tempfile.mkdtemp(prefix="wg-gate-")
    isolated_home = os.path.join(tmp_root, "home")
    suite_result_file = os.path.join(tmp_root, "suite_results.json")
    scen_result_file = os.path.join(tmp_root, "scen_results.json")
    server_proc: Optional[subprocess.Popen] = None

    try:
        t0 = time.time()
        _copy_isolated_home(source_home, isolated_home)
        port = _find_free_port()
        server_log = os.path.join(tmp_root, "server.log")
        server_proc, base_url = _start_isolated_server(code_dir, isolated_home, port, server_log)

        # Stage 6: Full suite against isolated server and isolated home copy
        suite_started = datetime.datetime.now()
        suite_cmd = [
            sys.executable,
            os.path.join(SCRIPTS_DIR, "run_tests.py"),
            "--home",
            "original",
            "--home-path",
            isolated_home,
            "--server-url",
            base_url,
            "--result-file",
            suite_result_file,
            "--no-history",
            "--fail-on-skip",
        ]
        try:
            suite_proc = subprocess.run(
                suite_cmd,
                cwd=PROJECT_DIR,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=1800,
            )
            ok, summary, details = verify_result_record(suite_result_file, suite_started, REQUIRED_SUITE_TESTS)
            if suite_proc.returncode != 0 and ok:
                ok = False
                summary = f"Runner exited {suite_proc.returncode}"
                details.append((suite_proc.stdout + "\n" + suite_proc.stderr).strip()[-400:])
            results.append(StageResult("test_suite", ok, round(time.time() - t0, 2), summary, details))
        except subprocess.TimeoutExpired:
            results.append(
                StageResult(
                    "test_suite",
                    False,
                    round(time.time() - t0, 2),
                    "Suite timed out after 1800s",
                    ["Check slow tests such as check_catalog_bulk.py"],
                )
            )

        # Stage 7: Isolated Testhaus scenarios
        if run_scenarios:
            t1 = time.time()
            scen_started = datetime.datetime.now()
            scen_cmd = [
                sys.executable,
                os.path.join(SCRIPTS_DIR, "run_tests.py"),
                "--level",
                "szenario",
                "--home",
                "testhaus",
                "--server-url",
                base_url,
                "--result-file",
                scen_result_file,
                "--no-history",
                "--fail-on-skip",
            ]
            scen_proc = subprocess.run(
                scen_cmd,
                cwd=PROJECT_DIR,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=600,
            )
            ok_s, sum_s, det_s = verify_result_record(scen_result_file, scen_started, REQUIRED_SCENARIO_TESTS)
            if scen_proc.returncode != 0 and ok_s:
                ok_s = False
                sum_s = f"Scenario runner exited {scen_proc.returncode}"
                det_s.append((scen_proc.stdout + "\n" + scen_proc.stderr).strip()[-400:])
            results.append(StageResult("scenarios", ok_s, round(time.time() - t1, 2), sum_s, det_s))
    except Exception as exc:
        results.append(StageResult("test_suite", False, 0.0, f"Isolated test infrastructure failed: {exc}", []))
    finally:
        if server_proc is not None and server_proc.poll() is None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server_proc.kill()
        shutil.rmtree(tmp_root, ignore_errors=True)

    return results


def run_gate(
    project_dir: str = PROJECT_DIR,
    code_dir: str = CODE_DIR,
    home_dir: str = DEFAULT_HOME,
    baseline_dir: str = DEFAULT_BASELINE_DIR,
    fail_fast: bool = False,
) -> Tuple[bool, List[StageResult]]:
    """Run all mandatory generation quality-gate stages."""
    stages: List[StageResult] = []

    def _record(stage: StageResult) -> bool:
        stages.append(stage)
        status = "PASS" if stage.ok else "FAIL"
        print(f"[{status}] {stage.name:<15} ({stage.seconds:5.2f}s)  {stage.summary}", flush=True)
        if not stage.ok and stage.details:
            for line in stage.details[:25]:
                print(f"       {line}", flush=True)
        return stage.ok

    # 1. Spec markers & required files
    if not _record(verify_spec_markers(project_dir, code_dir)) and fail_fast:
        return False, stages

    # 2. Compile both packages
    if not _record(run_compile_stage(code_dir)) and fail_fast:
        return False, stages

    # 3. Architecture dependency check
    arch_env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if not _record(
        _run_script_stage(
            "architecture",
            [sys.executable, os.path.join(SCRIPTS_DIR, "check_architecture.py"), "--code-dir", code_dir],
            env=arch_env,
        )
    ) and fail_fast:
        return False, stages

    # 4. Geometry regression suite
    if not _record(
        _run_script_stage(
            "geometry",
            [sys.executable, os.path.join(SCRIPTS_DIR, "smoke_geometry.py")],
            env=arch_env,
        )
    ) and fail_fast:
        return False, stages

    # 5. Real-house Golden Master (read-only)
    gm_env = dict(os.environ, PYTHONIOENCODING="utf-8")
    gm_env.pop("WEINGAERTEN_HOME", None)
    if not _record(
        _run_script_stage(
            "golden_master",
            [
                sys.executable,
                os.path.join(SCRIPTS_DIR, "smoke_golden_master.py"),
                "--home",
                home_dir,
                "--baseline-dir",
                baseline_dir,
            ],
            env=gm_env,
        )
    ) and fail_fast:
        return False, stages

    # 6 & 7. Isolated web server + full test suite + scenarios
    for stage in run_isolated_suite_stages(code_dir=code_dir, source_home=home_dir, run_scenarios=True):
        if not _record(stage) and fail_fast:
            return False, stages

    all_ok = all(s.ok for s in stages)
    return all_ok, stages


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Mandatory post-generation quality gate for Weingärten.")
    parser.add_argument("--code-dir", default=CODE_DIR, help="Directory holding generated packages and .hash/.")
    parser.add_argument("--home", default=DEFAULT_HOME, help="Reference house home for Golden Master and isolated server copy.")
    parser.add_argument("--baseline-dir", default=DEFAULT_BASELINE_DIR, help="Golden Master baseline directory.")
    parser.add_argument("--fail-fast", action="store_true", help="Stop immediately on the first failing stage.")
    args = parser.parse_args(argv)

    ok, stages = run_gate(
        project_dir=PROJECT_DIR,
        code_dir=args.code_dir,
        home_dir=args.home,
        baseline_dir=args.baseline_dir,
        fail_fast=args.fail_fast,
    )
    passed = sum(1 for s in stages if s.ok)
    failed = len(stages) - passed
    print("-" * 72)
    if ok:
        print(f"GENERATION GATE PASSED ({passed}/{len(stages)} stages ok)")
        return 0
    failed_names = ", ".join(s.name for s in stages if not s.ok)
    print(f"GENERATION GATE FAILED ({passed}/{len(stages)} passed, {failed} failed: {failed_names})")
    return 1


if __name__ == "__main__":
    sys.exit(main())
