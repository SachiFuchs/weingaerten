"""OS-level lock per `WEINGAERTEN_HOME` so the same home cannot run on multiple ports."""
import hashlib
import json
import os
import tempfile
from typing import Any, Dict, Optional

_LOCK_OFFSET = 4096


class HomeAlreadyRunningError(RuntimeError):
    """Raised when another server process already holds the lock for the same `WEINGAERTEN_HOME`."""

    def __init__(self, home: str, pid: Optional[int] = None, port: Optional[int] = None) -> None:
        self.home = home
        self.pid = pid
        self.port = port
        details = []
        if pid is not None:
            details.append("PID %d" % pid)
        if port is not None:
            details.append("Port %d" % port)
        suffix = " (%s)" % ", ".join(details) if details else ""
        super().__init__(
            "Für WEINGAERTEN_HOME '%s' läuft bereits ein Server%s. "
            "Dasselbe HOME darf nicht mehrfach gestartet werden." % (home, suffix)
        )


def _lock_fd(fd: int, unlock: bool = False) -> None:
    """Acquire or release a non-blocking exclusive lock at `_LOCK_OFFSET`."""
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, _LOCK_OFFSET, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK if unlock else msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_UN if unlock else (fcntl.LOCK_EX | fcntl.LOCK_NB))


def _read_lock_info(fd: int) -> Dict[str, Any]:
    """Read the JSON metadata stored at the beginning of the lock file."""
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        raw = os.read(fd, _LOCK_OFFSET).decode("utf-8", errors="replace").strip("\x00 \r\n\t")
        if raw:
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


class HomeLock:
    """Holds an OS-level file lock for one normalized `WEINGAERTEN_HOME` path."""

    def __init__(self, home: str, port: int) -> None:
        self._home = os.path.abspath(home)
        self._port = port
        self._path = self.lock_path(self._home)
        self._fd: Optional[int] = None

    @staticmethod
    def lock_path(home: str) -> str:
        """Return the deterministic lock-file path in temp for `home`."""
        norm = os.path.normcase(os.path.abspath(home))
        digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
        return os.path.join(tempfile.gettempdir(), "weingaerten_web_%s.lock" % digest)

    @classmethod
    def check_running(cls, home: str) -> Optional[Dict[str, Any]]:
        """Return `{pid, port, home}` if another process holds the lock, else `None`."""
        path = cls.lock_path(home)
        if not os.path.isfile(path):
            return None
        fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            try:
                _lock_fd(fd, unlock=False)
            except OSError:
                info = _read_lock_info(fd)
                info.setdefault("home", os.path.abspath(home))
                return info
            _lock_fd(fd, unlock=True)
            return None
        finally:
            os.close(fd)

    def acquire(self) -> None:
        """Acquire the lock or raise `HomeAlreadyRunningError` if already held."""
        if self._fd is not None:
            return
        fd = os.open(self._path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            _lock_fd(fd, unlock=False)
        except OSError as exc:
            info = _read_lock_info(fd)
            os.close(fd)
            raise HomeAlreadyRunningError(
                self._home,
                pid=info.get("pid") if isinstance(info.get("pid"), int) else None,
                port=info.get("port") if isinstance(info.get("port"), int) else None,
            ) from exc
        payload = json.dumps({"pid": os.getpid(), "port": self._port, "home": self._home}).encode("utf-8")
        os.lseek(fd, 0, os.SEEK_SET)
        os.ftruncate(fd, 0)
        os.write(fd, payload[:_LOCK_OFFSET])
        self._fd = fd

    def release(self) -> None:
        """Release the lock and close the underlying file descriptor."""
        if self._fd is None:
            return
        try:
            _lock_fd(self._fd, unlock=True)
        except OSError:
            pass
        try:
            os.close(self._fd)
        finally:
            self._fd = None
