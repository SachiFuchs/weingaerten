"""Launcher: `python <project>\\code\\weingaerten_web [port]`.

Running the package folder puts the folder itself on sys.path; it is replaced by its parent (the
code folder with both packages) so the package is imported as `weingaerten_web` and its modules
never shadow standard modules.
"""
import logging
import os
import sys

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
if sys.path and os.path.abspath(sys.path[0]) == PACKAGE_DIR:
    sys.path.pop(0)
sys.path.insert(0, os.path.dirname(PACKAGE_DIR))
# Exception #4: the vendored Pygments, before site-packages so the hash-checked copy wins; vendor holds only
# `pygments`, so it cannot shadow a standard module
sys.path.insert(1, os.path.join(PACKAGE_DIR, "vendor"))

from weingaerten_web.server.dual_stack_server import DualStackServer  # noqa: E402
from weingaerten_web.server.home_lock import HomeAlreadyRunningError, HomeLock  # noqa: E402
from weingaerten_web.server.request_handler import RequestHandler  # noqa: E402
from weingaerten_web.web_application import ServerSettings, WebApplication  # noqa: E402

logger = logging.getLogger("weingaerten_web")


def main() -> None:
    """Configure console logging and serve until the process is stopped."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = sys.argv[1:]
    if "--check-lock" in args:
        clean_args = [a for a in args if a != "--check-lock"]
        settings = ServerSettings.from_arguments(clean_args)
        running = HomeLock.check_running(settings.resolved_home())
        if running is not None:
            pid = running.get("pid") if isinstance(running.get("pid"), int) else None
            port = running.get("port") if isinstance(running.get("port"), int) else None
            print(str(HomeAlreadyRunningError(settings.resolved_home(), pid=pid, port=port)), file=sys.stderr)
            sys.exit(1)
        return
    settings = ServerSettings.from_arguments(args)
    lock = HomeLock(settings.resolved_home(), settings.port)
    try:
        lock.acquire()
    except HomeAlreadyRunningError as exc:
        logger.error("%s", exc)
        sys.exit(1)
    application = None
    try:
        application = WebApplication(settings, lock)
        DualStackServer(settings.port, RequestHandler, application).serve_forever()
    finally:
        if application is not None:
            application.homes.release()
        else:
            lock.release()


if __name__ == "__main__":
    main()
