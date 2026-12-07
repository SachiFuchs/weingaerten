"""Runs all check_*/smoke_*/scen_* test scripts and writes scripts\\test_results.json (shown in /techdoku > Test > Ergebnisse).

scen_* = scenario tests on the Testhaus (tests/fixtures/testhaus) in their own sandbox; they define "fertig".
--home original (default) runs check_/smoke_ against the real house, --home testhaus runs only the scenarios.
"""
import argparse
import datetime
import json
import logging
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(SCRIPTS)
HOME = os.path.join(PROJECT, "homes", "original")
RESULT_FILE = os.path.join(SCRIPTS, "test_results.json")
HISTORY_DIR = os.path.join(SCRIPTS, "test_history")
HISTORY_DAYS = 31
SERVER = "http://localhost:8008/about"
TIMEOUT = 300
EXCLUDED = {"smoke_baseline.py", "check_connections.py"}
STRUCTURE = {"check_clean_code.py", "check_architecture.py"}
WEB = {"check_web.py", "check_kat_js.py", "check_haus3d_js.py", "check_documents.py"}
LEVELS = ("struktur", "daten", "web", "fachlich", "szenario")
PREFIXES = ("check_", "smoke_", "scen_")


class TestRunner:
    """Finds, runs and records the test scripts."""

    def __init__(
        self,
        level: str,
        only: str,
        home: str = "original",
        result_file: str = RESULT_FILE,
        history_dir: str = HISTORY_DIR,
        no_history: bool = False,
        server_url: str = "",
        fail_on_skip: bool = False,
        home_path: str = "",
    ) -> None:
        """Args:
            level: `struktur`, `daten`, `web`, `fachlich`, `szenario`, `check`, `smoke`, `scen` or empty for all.
            only: script name (with or without `.py`) or empty.
            home: `original` (all scripts) or `testhaus` (only the sandbox scenarios).
            result_file: path where the JSON run record is written.
            history_dir: folder for run history snapshots (ignored when no_history is True).
            no_history: when True, do not write or prune test_history.
            server_url: base URL of the web server for web tests (default: WEINGAERTEN_TEST_SERVER or http://localhost:8008).
            fail_on_skip: when True, return nonzero if any selected test is skipped.
            home_path: optional explicit WEINGAERTEN_HOME path for subprocesses (default: homes/original).
        """
        self._level = level
        self._only = only[:-3] if only.endswith(".py") else only
        self._home = home
        self._result_file = result_file
        self._history_dir = history_dir
        self._no_history = no_history
        self._server_url = (server_url or os.environ.get("WEINGAERTEN_TEST_SERVER") or "http://localhost:8008").rstrip("/")
        self._fail_on_skip = fail_on_skip
        self._home_path = home_path or HOME

    @staticmethod
    def level_of(name: str) -> str:
        """Return the test level of a script file name."""
        if name.startswith("scen_"):
            return "szenario"
        if name in STRUCTURE:
            return "struktur"
        if name in WEB:
            return "web"
        return "daten" if name.startswith("check_") else "fachlich"

    def selected(self) -> List[str]:
        """Return the script names to run, sorted by level and name."""
        names = [n for n in os.listdir(SCRIPTS)
                 if n.endswith(".py") and n.startswith(PREFIXES) and n not in EXCLUDED]
        if self._home == "testhaus":
            names = [n for n in names if n.startswith("scen_")]
        if self._only:
            names = [n for n in names if n[:-3] == self._only]
        if self._level in LEVELS:
            names = [n for n in names if self.level_of(n) == self._level]
        elif self._level in ("check", "smoke", "scen"):
            names = [n for n in names if n.startswith(self._level + "_")]
        return sorted(names, key=lambda n: (LEVELS.index(self.level_of(n)), n))

    def server_up(self) -> bool:
        """Return True when the configured web server answers on /about."""
        try:
            with urllib.request.urlopen(self._server_url + "/about", timeout=5) as response:
                return response.status == 200
        except (urllib.error.URLError, OSError):
            return False

    def run_one(self, name: str) -> Dict[str, Any]:
        """Run one script in its own process and return its result entry."""
        code_path = os.path.join(PROJECT, "code")
        existing_pp = os.environ.get("PYTHONPATH", "")
        pythonpath = code_path + (os.pathsep + existing_pp if existing_pp else "")
        env = dict(
            os.environ,
            WEINGAERTEN_HOME=self._home_path,
            WEINGAERTEN_TEST_SERVER=self._server_url,
            PYTHONPATH=pythonpath,
            PYTHONIOENCODING="utf-8",
        )
        start = time.time()
        try:
            done = subprocess.run([sys.executable, os.path.join(SCRIPTS, name)], cwd=PROJECT, env=env,
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT)
            lines = [line for line in (done.stdout + "\n" + done.stderr).splitlines() if line.strip()]
            status = "ok" if done.returncode == 0 else "fehler"
            message = lines[-1].strip() if lines else ""
        except subprocess.TimeoutExpired:
            status, message = "fehler", "Timeout nach %d s" % TIMEOUT
        return {"name": name, "level": TestRunner.level_of(name), "status": status,
                "seconds": round(time.time() - start, 1), "message": message[:300]}

    def run(self) -> int:
        """Run the selection, write the result file and return the process exit code."""
        names = self.selected()
        web_up = any(self.level_of(n) == "web" for n in names) and self.server_up()
        results = []
        for name in names:
            if self.level_of(name) == "web" and not web_up:
                result = {"name": name, "level": "web", "status": "übersprungen", "seconds": 0.0,
                          "message": "kein Server unter %s" % self._server_url}
            else:
                result = self.run_one(name)
            results.append(result)
            print("%-13s %-30s %6.1f s  %s" % (result["status"], name, result["seconds"], result["message"][:80]))
        record = {"time": datetime.datetime.now().isoformat(timespec="seconds"),
                  "selection": self._only or self._level or "alle", "results": results}
        result_parent = os.path.dirname(os.path.abspath(self._result_file))
        if result_parent:
            os.makedirs(result_parent, exist_ok=True)
        with open(self._result_file, "w", encoding="utf-8") as handle:
            json.dump(record, handle, ensure_ascii=False, indent=1)
        if not self._no_history:
            self.keep_history(record, self._history_dir)
        failed = sum(1 for r in results if r["status"] == "fehler")
        skipped = sum(1 for r in results if r["status"] == "übersprungen")
        print("%d Tests, %d fehlgeschlagen, %d übersprungen -> %s" % (len(results), failed, skipped, self._result_file))
        if failed or (self._fail_on_skip and skipped):
            return 1
        return 0

    @staticmethod
    def keep_history(record: Dict[str, Any], history_dir: str = HISTORY_DIR) -> None:
        """Store the run as test_history\\<YYYYMMDD-HHMMSS>.json and delete runs older than HISTORY_DAYS."""
        os.makedirs(history_dir, exist_ok=True)
        stamp = datetime.datetime.fromisoformat(record["time"])
        with open(os.path.join(history_dir, stamp.strftime("%Y%m%d-%H%M%S") + ".json"), "w", encoding="utf-8") as handle:
            json.dump(record, handle, ensure_ascii=False)
        limit = stamp - datetime.timedelta(days=HISTORY_DAYS)
        for name in os.listdir(history_dir):
            try:
                old = datetime.datetime.strptime(name, "%Y%m%d-%H%M%S.json")
            except ValueError:
                continue
            if old < limit:
                os.remove(os.path.join(history_dir, name))


def main() -> int:
    """Parse the arguments and run the tests."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--level", default="", choices=("",) + LEVELS + ("check", "smoke", "scen"))
    parser.add_argument("--only", default="")
    parser.add_argument("--home", default="original", choices=("original", "testhaus"))
    parser.add_argument("--result-file", default=RESULT_FILE)
    parser.add_argument("--history-dir", default=HISTORY_DIR)
    parser.add_argument("--no-history", action="store_true")
    parser.add_argument("--server-url", default="")
    parser.add_argument("--fail-on-skip", action="store_true")
    parser.add_argument("--home-path", default="")
    args = parser.parse_args()
    return TestRunner(
        args.level,
        args.only,
        args.home,
        result_file=args.result_file,
        history_dir=args.history_dir,
        no_history=args.no_history,
        server_url=args.server_url,
        fail_on_skip=args.fail_on_skip,
        home_path=args.home_path,
    ).run()


if __name__ == "__main__":
    sys.exit(main())
