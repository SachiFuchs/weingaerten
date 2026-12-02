"""Port, code paths and start time of the web server."""
import datetime
import json
import logging
import os
from typing import Dict, List

logger = logging.getLogger(__name__)

DEFAULT_PORT = 8008
PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))


class ServerSettings:
    """Settings derived from the command line and the environment."""

    def __init__(self, port: int, code_dir: str) -> None:
        """Args:
            port: TCP port on localhost.
            code_dir: the `code` folder of the project (contains `weingaerten_core` and `weingaerten_web`).
        """
        self.port = port
        self.code_dir = code_dir
        self.started = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @classmethod
    def from_arguments(cls, arguments: List[str]) -> "ServerSettings":
        """Build the settings; the optional first argument is the port (1–65535), else 8008."""
        port = DEFAULT_PORT
        if arguments:
            try:
                candidate = int(arguments[0])
                if 1 <= candidate <= 65535:
                    port = candidate
            except ValueError:
                logger.warning("invalid port %r, using %d", arguments[0], DEFAULT_PORT)
        # the package lives in <code>\weingaerten_web
        code_dir = os.path.dirname(PACKAGE_DIR)
        return cls(port, code_dir)

    @property
    def core_dir(self) -> str:
        """Folder that contains the core package (the code folder)."""
        return self.code_dir

    @property
    def lib_dir(self) -> str:
        """Folder of the vendored three.js files (`lib` in the web package)."""
        return os.path.join(PACKAGE_DIR, "lib")

    @property
    def static_dir(self) -> str:
        """The `static` folder of the web package."""
        return os.path.join(PACKAGE_DIR, "static")

    @property
    def project_root(self) -> str:
        """Root folder of the project (parent of `code`)."""
        return os.path.dirname(self.code_dir)

    @staticmethod
    def home(default: str = "") -> str:
        """WEINGAERTEN_HOME of the running process (default if unset)."""
        return os.environ.get("WEINGAERTEN_HOME", default)

    def resolved_home(self) -> str:
        """Absolute path of the active `WEINGAERTEN_HOME` (`homes/original` if unset)."""
        default_home = os.path.join(self.project_root, "homes", "original")
        return os.path.abspath(self.home() or default_home)

    def instance_info(self) -> Dict[str, str]:
        """Return `{display_name, kind}` for the active `WEINGAERTEN_HOME`."""
        home = self.resolved_home()
        norm_home = os.path.normcase(home)
        original_root = os.path.join(self.project_root, "homes", "original")
        training_root = os.path.join(self.project_root, "homes", "training")
        if norm_home == os.path.normcase(os.path.abspath(original_root)):
            kind, default_name = "original", "Original"
        elif norm_home == os.path.normcase(os.path.abspath(training_root)):
            kind, default_name = "training", "Training"
        else:
            kind, default_name = "external", os.path.basename(home)
        custom = ""
        inst_path = os.path.join(home, "house", "instance.json")
        if os.path.isfile(inst_path):
            try:
                with open(inst_path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict) and isinstance(data.get("display_name"), str):
                    custom = data["display_name"].strip()
            except Exception:
                custom = ""
        return {"display_name": custom or default_name, "kind": kind}
