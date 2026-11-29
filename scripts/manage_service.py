"""Manage the WeingaertenWeb Windows service (register, start, stop, auto/manual, status)."""
import argparse
import base64
import ctypes
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

SERVICE_NAME = "WeingaertenWeb"
DISPLAY_NAME = "Weingaerten Web Server"
DEFAULT_PORT = 8008
CSC_CANDIDATES = (
    r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
    r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe",
)


class OutputSink:
    """Writes messages to stdout and optionally mirrors them to a file for UAC runs."""

    def __init__(self, output_file: Optional[str]) -> None:
        self._path = Path(output_file) if output_file else None
        if self._path is not None:
            self._path.write_text("", encoding="utf-8")

    def log(self, text: str = "") -> None:
        print(text, flush=True)
        if self._path is not None:
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(text + "\n")


def is_admin() -> bool:
    """Return True if the current process has Administrator privileges."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def resolve_python(home: Path) -> Path:
    """Return the project venv Python if present, otherwise the current interpreter."""
    venv_python = home / ".env" / "Scripts" / "python.exe"
    if venv_python.is_file():
        return venv_python
    return Path(sys.executable)


def find_csc() -> str:
    """Locate the .NET Framework C# compiler."""
    for candidate in CSC_CANDIDATES:
        if os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError("csc.exe (.NET Framework 4) wurde nicht gefunden.")


def run_sc(*args: str) -> subprocess.CompletedProcess:
    """Execute sc.exe and decode output safely on Windows."""
    return subprocess.run(
        ["sc.exe", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def query_service() -> Dict[str, object]:
    """Query current service installation, running state, startup type, and port."""
    q = run_sc("query", SERVICE_NAME)
    if q.returncode != 0:
        combined = (q.stdout or "") + (q.stderr or "")
        if "1060" in combined:
            return {"exists": False, "state": "NOT_INSTALLED", "start_type": "", "bin_path": "", "port": DEFAULT_PORT}
        raise RuntimeError(f"sc.exe query fehlgeschlagen ({q.returncode}): {combined.strip()}")

    state_match = re.search(
        r"\b(RUNNING|STOPPED|START_PENDING|STOP_PENDING|PAUSED|PAUSE_PENDING|CONTINUE_PENDING)\b",
        q.stdout or "",
    )
    state = state_match.group(1) if state_match else "UNKNOWN"

    qc = run_sc("qc", SERVICE_NAME)
    qc_text = qc.stdout or ""
    start_match = re.search(r"\b(AUTO_START|DEMAND_START|DISABLED|BOOT_START|SYSTEM_START)\b", qc_text)
    start_type = start_match.group(1) if start_match else ""

    bin_path = ""
    bin_match = re.search(r"(?im)^\s*(?:BINARY_PATH_NAME|BIN[^\s:]*PFADNAME)\s*:\s*(.+)$", qc_text)
    if bin_match:
        bin_path = bin_match.group(1).strip()
    else:
        for line in qc_text.splitlines():
            if "weingaerten_service.exe" in line.lower() and ":" in line:
                bin_path = line.split(":", 1)[1].strip()
                break

    port = DEFAULT_PORT
    if bin_path:
        port_match = re.search(r"\s(\d{1,5})\s*$", bin_path)
        if port_match:
            candidate = int(port_match.group(1))
            if 1 <= candidate <= 65535:
                port = candidate

    return {
        "exists": True,
        "state": state,
        "start_type": start_type,
        "bin_path": bin_path,
        "port": port,
    }


def wait_for_state(target: str, timeout: float = 20.0) -> bool:
    """Poll service state until it reaches target or times out."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        info = query_service()
        if not info["exists"]:
            return target == "NOT_INSTALLED"
        if info["state"] == target:
            return True
        time.sleep(0.3)
    return False


def stop_service_internal(sink: OutputSink) -> None:
    """Stop the Windows service if it is currently running or pending."""
    info = query_service()
    if not info["exists"] or info["state"] == "STOPPED":
        return
    if info["state"] != "STOP_PENDING":
        res = run_sc("stop", SERVICE_NAME)
        if res.returncode != 0 and "1062" not in ((res.stdout or "") + (res.stderr or "")):
            raise RuntimeError(((res.stdout or "") + (res.stderr or "")).strip())
    if not wait_for_state("STOPPED", timeout=20.0):
        raise RuntimeError(f"Service {SERVICE_NAME} konnte nicht rechtzeitig gestoppt werden.")
    sink.log(f"Windows-Service '{SERVICE_NAME}' gestoppt.")


def ensure_compiled(home: Path, sink: OutputSink, stop_running: Callable[[], None]) -> Path:
    """Compile weingaerten_service.exe when missing or older than the C# source."""
    cs_path = home / "scripts" / "weingaerten_service.cs"
    exe_path = home / "scripts" / "weingaerten_service.exe"
    if not cs_path.is_file():
        raise FileNotFoundError(f"Service-Quellcode fehlt: {cs_path}")

    needs_build = not exe_path.is_file() or cs_path.stat().st_mtime > exe_path.stat().st_mtime
    if not needs_build:
        return exe_path

    info = query_service()
    if info["exists"] and info["state"] != "STOPPED":
        stop_running()

    csc = find_csc()
    sink.log("Kompiliere Service-Host...")
    res = subprocess.run(
        [
            csc,
            "/nologo",
            "/optimize+",
            "/platform:x64",
            "/target:exe",
            "/reference:System.ServiceProcess.dll",
            f"/out:{exe_path}",
            str(cs_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        msg = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
        raise RuntimeError(f"Kompilierung fehlgeschlagen:\n{msg}")
    return exe_path


def stop_standalone_on_port(port: int, sink: OutputSink) -> None:
    """Stop any non-service weingaerten_web process bound to the target port."""
    ps_script = (
        f"$port = {port}; "
        "$procs = @(Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" "
        "-ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -match 'weingaerten_web' }); "
        "$byId = @{}; foreach ($p in $procs) { $byId[[int]$p.ProcessId] = $p }; "
        "$targets = New-Object 'System.Collections.Generic.HashSet[int]'; "
        "$conns = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue); "
        "foreach ($c in $conns) { $own = [int]$c.OwningProcess; if ($byId.ContainsKey($own)) { "
        "[void]$targets.Add($own); $ppid = [int]$byId[$own].ParentProcessId; "
        "if ($byId.ContainsKey($ppid)) { [void]$targets.Add($ppid) } } }; "
        "foreach ($p in $procs) { if ($p.CommandLine -match ('(^|\\s)' + $port + '(\\s|$)')) { "
        "[void]$targets.Add([int]$p.ProcessId) } }; "
        "if ($targets.Count -eq 0) { exit 0 }; "
        "foreach ($id in $targets) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }; "
        "Start-Sleep -Milliseconds 300; Write-Output $targets.Count"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode == 0 and (res.stdout or "").strip():
        sink.log(f"Vorherigen Standalone-Server auf Port {port} beendet.")


def ensure_registered(
    home: Path,
    port: int,
    port_explicit: bool,
    start_mode: Optional[str],
    sink: OutputSink,
) -> Tuple[int, bool]:
    """Create or update the WeingaertenWeb Windows service registration."""
    entry = home / "code" / "weingaerten_web" / "__main__.py"
    if not entry.is_file():
        raise FileNotFoundError(f"Server-Code fehlt: {entry}")

    exe_path = ensure_compiled(home, sink, lambda: stop_service_internal(sink))
    python_exe = resolve_python(home)
    info = query_service()

    effective_port = port if (port_explicit or not info["exists"]) else int(info["port"])
    bin_path = f'"{exe_path}" "{home}" "{python_exe}" {effective_port}'
    description = (
        f"Weingaerten Web-Server (Hausdaten, 3D-Ansicht und Katalog) auf http://localhost:{effective_port}/haus3d"
    )

    if not info["exists"]:
        mode = start_mode or "demand"
        res = run_sc(
            "create",
            SERVICE_NAME,
            "binPath=",
            bin_path,
            "start=",
            mode,
            "DisplayName=",
            DISPLAY_NAME,
        )
        if res.returncode != 0:
            raise RuntimeError(((res.stdout or "") + (res.stderr or "")).strip())
        run_sc("description", SERVICE_NAME, description)
        run_sc("failure", SERVICE_NAME, "reset=", "86400", "actions=", "restart/5000/restart/10000/restart/30000")
        sink.log(f"Windows-Service '{SERVICE_NAME}' registriert (Port {effective_port}, Starttyp: {mode}).")
        return effective_port, True

    bin_changed = info["bin_path"] != bin_path
    if bin_changed or start_mode is not None:
        cmd = ["config", SERVICE_NAME, "binPath=", bin_path]
        if start_mode is not None:
            cmd.extend(["start=", start_mode])
        res = run_sc(*cmd)
        if res.returncode != 0:
            raise RuntimeError(((res.stdout or "") + (res.stderr or "")).strip())
        if bin_changed:
            run_sc("description", SERVICE_NAME, description)
    return effective_port, bin_changed


def format_start_type(start_type: str) -> str:
    """Human-readable German label for sc.exe start type."""
    mapping = {
        "AUTO_START": "Automatisch (beim Systemstart)",
        "DEMAND_START": "Manuell",
        "DISABLED": "Deaktiviert",
    }
    return mapping.get(start_type, start_type or "Unbekannt")


def handle_status(home: Path, sink: OutputSink) -> int:
    """Print current service registration and runtime status."""
    info = query_service()
    if not info["exists"]:
        sink.log(f"Windows-Service '{SERVICE_NAME}' ist nicht registriert.")
        sink.log("Einrichten mit: start.cmd -service auto   oder   start.cmd -service start")
        return 0
    port = info["port"]
    sink.log(f"Service:   {SERVICE_NAME} ({DISPLAY_NAME})")
    sink.log(f"Status:    {info['state']}")
    sink.log(f"Starttyp:  {format_start_type(str(info['start_type']))}")
    sink.log(f"Port:      {port} (http://localhost:{port}/haus3d)")
    sink.log(f"Logdatei:  {home / 'server-service.log'}")
    return 0


def handle_start(home: Path, port: int, port_explicit: bool, sink: OutputSink) -> int:
    """Ensure service is registered and running."""
    effective_port, bin_changed = ensure_registered(home, port, port_explicit, None, sink)
    info = query_service()
    if info["state"] == "RUNNING":
        if bin_changed:
            stop_service_internal(sink)
        else:
            sink.log(f"Windows-Service '{SERVICE_NAME}' laeuft bereits auf http://localhost:{effective_port}/haus3d")
            return 0

    stop_standalone_on_port(effective_port, sink)
    res = run_sc("start", SERVICE_NAME)
    if res.returncode != 0:
        msg = ((res.stdout or "") + (res.stderr or "")).strip()
        raise RuntimeError(f"Service-Start fehlgeschlagen: {msg}\nSiehe Log: {home / 'server-service.log'}")
    if not wait_for_state("RUNNING", timeout=20.0):
        raise RuntimeError(f"Service '{SERVICE_NAME}' hat RUNNING nicht erreicht. Siehe {home / 'server-service.log'}")
    sink.log(f"Windows-Service '{SERVICE_NAME}' gestartet: http://localhost:{effective_port}/haus3d")
    return 0


def handle_stop(sink: OutputSink) -> int:
    """Stop the Windows service."""
    info = query_service()
    if not info["exists"]:
        sink.log(f"Windows-Service '{SERVICE_NAME}' ist nicht registriert.")
        return 0
    if info["state"] == "STOPPED":
        sink.log(f"Windows-Service '{SERVICE_NAME}' ist bereits gestoppt.")
        return 0
    stop_service_internal(sink)
    return 0


def handle_restart(home: Path, port: int, port_explicit: bool, sink: OutputSink) -> int:
    """Stop (if running) and start the Windows service."""
    effective_port, _ = ensure_registered(home, port, port_explicit, None, sink)
    info = query_service()
    if info["state"] != "STOPPED":
        stop_service_internal(sink)
    stop_standalone_on_port(effective_port, sink)
    res = run_sc("start", SERVICE_NAME)
    if res.returncode != 0:
        msg = ((res.stdout or "") + (res.stderr or "")).strip()
        raise RuntimeError(f"Service-Start fehlgeschlagen: {msg}\nSiehe Log: {home / 'server-service.log'}")
    if not wait_for_state("RUNNING", timeout=20.0):
        raise RuntimeError(f"Service '{SERVICE_NAME}' hat RUNNING nicht erreicht. Siehe {home / 'server-service.log'}")
    sink.log(f"Windows-Service '{SERVICE_NAME}' neu gestartet: http://localhost:{effective_port}/haus3d")
    return 0


def handle_auto(home: Path, port: int, port_explicit: bool, sink: OutputSink) -> int:
    """Register (if needed) and configure automatic startup on Windows boot."""
    effective_port, _ = ensure_registered(home, port, port_explicit, "auto", sink)
    run_sc("failure", SERVICE_NAME, "reset=", "86400", "actions=", "restart/5000/restart/10000/restart/30000")
    info = query_service()
    sink.log(
        f"Windows-Service '{SERVICE_NAME}' auf automatischen Start beim Systemstart gesetzt "
        f"(Port {effective_port}, aktueller Zustand: {info['state']})."
    )
    return 0


def handle_manual(home: Path, port: int, port_explicit: bool, sink: OutputSink) -> int:
    """Set the Windows service startup type to manual."""
    effective_port, _ = ensure_registered(home, port, port_explicit, "demand", sink)
    info = query_service()
    sink.log(
        f"Windows-Service '{SERVICE_NAME}' auf manuellen Start gesetzt "
        f"(Port {effective_port}, aktueller Zustand: {info['state']})."
    )
    return 0


def handle_uninstall(sink: OutputSink) -> int:
    """Stop and unregister the Windows service."""
    info = query_service()
    if not info["exists"]:
        sink.log(f"Windows-Service '{SERVICE_NAME}' ist nicht registriert.")
        return 0
    if info["state"] != "STOPPED":
        stop_service_internal(sink)
    res = run_sc("delete", SERVICE_NAME)
    if res.returncode != 0:
        raise RuntimeError(((res.stdout or "") + (res.stderr or "")).strip())
    wait_for_state("NOT_INSTALLED", timeout=15.0)
    sink.log(f"Windows-Service '{SERVICE_NAME}' entfernt.")
    return 0


def ps_quote(value: str) -> str:
    """Single-quote a literal string for PowerShell."""
    return "'" + value.replace("'", "''") + "'"


def run_elevated(args: argparse.Namespace) -> int:
    """Re-launch this script with UAC elevation and relay its output and exit code."""
    fd, tmp_path = tempfile.mkstemp(prefix="weingaerten_svc_", suffix=".log")
    os.close(fd)
    try:
        child_args = [
            str(Path(__file__).resolve()),
            args.action,
            "--port",
            str(args.port),
            "--home",
            str(Path(args.home).resolve()),
            "--output-file",
            tmp_path,
        ]
        if args.port_explicit:
            child_args.append("--port-explicit")

        ps_arg_list = ", ".join(ps_quote(a) for a in child_args)
        ps_cmd = (
            "$ProgressPreference = 'SilentlyContinue'; "
            "$ErrorActionPreference = 'Stop'; "
            "try { "
            f"$p = Start-Process -FilePath {ps_quote(sys.executable)} "
            f"-ArgumentList @({ps_arg_list}) -Verb RunAs -WindowStyle Hidden -Wait -PassThru; "
            "if ($null -eq $p) { exit 1 }; "
            "if ($null -eq $p.ExitCode) { exit 0 } else { exit $p.ExitCode } "
            "} catch { "
            "[Console]::Error.WriteLine($_.Exception.Message); "
            "exit 1 "
            "}"
        )
        encoded = base64.b64encode(ps_cmd.encode("utf-16-le")).decode("ascii")
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        output = Path(tmp_path).read_text(encoding="utf-8", errors="replace")
        if output.strip():
            print(output.rstrip(), flush=True)
        if proc.returncode != 0 and not output.strip():
            err = (proc.stderr or proc.stdout or "").strip()
            print(
                "Administratorrechte erforderlich (UAC abgebrochen oder in dieser Sitzung nicht moeglich)."
                + (f"\nDetails: {err}" if err else "")
                + "\nBitte Konsole als Administrator oeffnen und Befehl dort ausfuehren.",
                file=sys.stderr,
                flush=True,
            )
        return proc.returncode
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    default_home = str(Path(__file__).resolve().parent.parent)
    parser = argparse.ArgumentParser(description="Manage WeingaertenWeb Windows service.")
    parser.add_argument(
        "action",
        choices=("start", "stop", "restart", "auto", "manual", "status", "uninstall", "remove"),
        help="Service action",
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Web server port (default 8008)")
    parser.add_argument("--port-explicit", action="store_true", help="Port was explicitly passed by caller")
    parser.add_argument("--home", default=default_home, help="Project root (WEINGAERTEN_HOME)")
    parser.add_argument("--output-file", default=None, help=argparse.SUPPRESS)
    ns = parser.parse_args()
    if ns.action == "remove":
        ns.action = "uninstall"
    return ns


def main() -> int:
    """Dispatch the requested service action."""
    args = parse_args()
    home = Path(args.home).resolve()
    sink = OutputSink(args.output_file)

    if args.action == "status":
        return handle_status(home, sink)

    if not is_admin():
        return run_elevated(args)

    try:
        if args.action == "start":
            return handle_start(home, args.port, args.port_explicit, sink)
        if args.action == "stop":
            return handle_stop(sink)
        if args.action == "restart":
            return handle_restart(home, args.port, args.port_explicit, sink)
        if args.action == "auto":
            return handle_auto(home, args.port, args.port_explicit, sink)
        if args.action == "manual":
            return handle_manual(home, args.port, args.port_explicit, sink)
        if args.action == "uninstall":
            return handle_uninstall(sink)
        return 1
    except Exception as exc:
        sink.log(f"FEHLER: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
