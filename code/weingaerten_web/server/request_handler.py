"""HTTP request handler: pages, assets, three.js files and the JSON API."""
import json
import logging
import os
from http.server import BaseHTTPRequestHandler
from typing import Any, Dict, Optional
from urllib.parse import parse_qs

from ..constants import ID_RE, LARGE_BODY_ROUTES, LIBRARY_FILES, MAX_BODY_BYTES, MAX_IFC_BODY_BYTES, REDIRECTS
from .house_photo_sender import HousePhotoSender
from .photo_sender import PhotoSender
from .post_request_reader import PostRequestReader

logger = logging.getLogger(__name__)

HTML = "text/html; charset=utf-8"
_CLIENT_DISCONNECT_ERRORS = (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)


def _loggable(text: str) -> str:
    """Escape CR/LF so a request path cannot forge extra log lines."""
    return text.replace("\r", "\\r").replace("\n", "\\n")


class RequestHandler(BaseHTTPRequestHandler):
    """Handles one request; the WebApplication is taken from `self.server.application`."""

    server_version = "Weingaerten"

    def log_message(self, format: str, *args: Any) -> None:
        """Silence the default access log of BaseHTTPRequestHandler."""

    def _send(self, status: int, body: Any, content_type: str = HTML, headers: Optional[Dict[str, str]] = None) -> None:
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, value: Any) -> None:
        self._send(status, json.dumps(value, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        """Serve redirects, the favicon, the three.js files and the pages; everything else is 404."""
        application = self.server.application
        path, _, query_text = self.path.partition("?")
        try:
            if path in REDIRECTS:
                self.send_response(302)
                self.send_header("Location", REDIRECTS[path])
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path in ("/favicon.svg", "/favicon.ico"):
                return self._send(200, application.assets.text("roundel.svg"), "image/svg+xml")
            if path.startswith("/lib/") and path[5:] in LIBRARY_FILES and self._send_library(path[5:]):
                return
            if PhotoSender.handles(path):
                photo = PhotoSender(application.settings.home()).read(path)
                if photo is not None:
                    return self._send(200, photo[0], photo[1], {"Cache-Control": "max-age=3600"})
                return self._send(404, application.pages.render_not_found())
            if HousePhotoSender.handles(path):
                hphoto = HousePhotoSender(application.photos).read(path)
                if hphoto is not None:
                    return self._send(200, hphoto[0], hphoto[1], {"Cache-Control": "max-age=3600"})
                return self._send(404, application.pages.render_not_found())
            if path.startswith("/api/ifc/download/"):
                return self._send_ifc_download(application, path[len("/api/ifc/download/"):])
            if path.startswith("/imported_documents/"):
                return self._send_imported_pdf(application, path[len("/imported_documents/"):])
            if application.pages.has(path):
                return self._send(200, application.pages.render(path, self._query(query_text)))
            self._send(404, application.pages.render_not_found())
        except _CLIENT_DISCONNECT_ERRORS:
            logger.debug("GET %s client disconnected", _loggable(path))
        except Exception:
            logger.exception("GET %s failed", _loggable(path))
            try:
                self._send(500, "internal error", "text/plain; charset=utf-8")
            except _CLIENT_DISCONNECT_ERRORS:
                pass

    def _send_imported_pdf(self, application, rel_path: str) -> None:
        """Serve a PDF from the active home's imported_documents directory."""
        from urllib.parse import unquote
        name = unquote(rel_path)
        if not name or "/" in name or "\\" in name or ".." in name or not name.lower().endswith(".pdf"):
            return self._send(404, application.pages.render_not_found())
        pdf_path = application.settings.home() / "imported_documents" / name
        if not pdf_path.is_file():
            return self._send(404, application.pages.render_not_found())
        return self._send(200, pdf_path.read_bytes(), "application/pdf", {"Cache-Control": "max-age=3600"})

    @staticmethod
    def _query(text: str) -> Dict[str, str]:
        # first value of every query parameter
        return {key: values[0] for key, values in parse_qs(text).items()}

    def _send_library(self, name: str) -> bool:
        # returns False if the file is unknown or missing, so the request ends as 404;
        # the file name is taken from LIBRARY_FILES, never from the request
        known = next((entry for entry in LIBRARY_FILES if entry == name), None)
        if known is None:
            return False
        path = os.path.join(self.server.application.settings.lib_dir, known)
        if not os.path.isfile(path):
            return False
        with open(path, "rb") as handle:
            self._send(200, handle.read(), "text/javascript; charset=utf-8", {"Cache-Control": "max-age=86400"})
        return True

    def _send_ifc_download(self, application: Any, version_id: str) -> None:
        if not ID_RE.match(version_id) or not application.core.available:
            return self._send(404, application.pages.render_not_found())
        answer = application.core.ask("IFC_DOWNLOAD", id=version_id)
        if not isinstance(answer, dict) or "error" in answer:
            return self._send(404, application.pages.render_not_found())
        headers = {"Content-Disposition": 'attachment; filename="%s"' % answer["filename"]}
        self._send(200, answer["content"], "application/x-step; charset=utf-8", headers)

    def do_POST(self) -> None:
        """Check the request (host, origin, type, size, JSON) and answer the API call."""
        application = self.server.application
        path = self.path.split("?", 1)[0]
        try:
            limit = MAX_IFC_BODY_BYTES if path in LARGE_BODY_ROUTES else MAX_BODY_BYTES
            request, rejection = PostRequestReader(application.settings.port).read(self.headers, self.rfile, limit)
            if rejection is not None:
                return self._send_json(*rejection)
            self._send_json(*application.api.answer(path, request))
        except _CLIENT_DISCONNECT_ERRORS:
            logger.debug("POST %s client disconnected", _loggable(path))
        except Exception:
            logger.exception("POST %s failed", _loggable(path))
            try:
                self._send_json(500, {"error": "internal error"})
            except _CLIENT_DISCONNECT_ERRORS:
                pass
