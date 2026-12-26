"""Hardened localhost HTTP API & static dashboard server for DocForge."""

from __future__ import annotations

import json
import mimetypes
import os
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional

from . import __version__
from .converter import CONVERSION_MATRIX, SUPPORTED_FORMATS, convert_document, detect_format

WEB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web"))

MIME_EXTRA = {
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".svg": "image/svg+xml",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
}


def _safe_static_path(url_path: str) -> Optional[str]:
    clean = url_path.split("?", 1)[0].split("#", 1)[0]
    if clean in ("/", ""):
        clean = "/index.html"
    rel = os.path.normpath(urllib.parse.unquote(clean).lstrip("/" + chr(92)))
    if rel.startswith("..") or os.path.isabs(rel):
        return None
    full = os.path.abspath(os.path.join(WEB_DIR, rel))
    if not (full == WEB_DIR or full.startswith(WEB_DIR + os.sep)):
        return None
    if not os.path.isfile(full):
        return None
    return full


class DocForgeHandler(BaseHTTPRequestHandler):
    server_version = f"DocForge/{__version__}"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self';",
        )

    def _send_bytes(self, status: int, body: bytes, ctype: str, extra: Optional[dict] = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._send_security_headers()
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        self._send_bytes(
            status,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0 or length > 2 * 1024 * 1024:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True, "service": "DocForge", "version": __version__})
            return
        if parsed.path == "/api/formats":
            self._send_json(HTTPStatus.OK, {"formats": SUPPORTED_FORMATS, "matrix": CONVERSION_MATRIX})
            return

        target = _safe_static_path(parsed.path)
        if target is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        ext = os.path.splitext(target)[1].lower()
        ctype = MIME_EXTRA.get(ext) or mimetypes.guess_type(target)[0] or "application/octet-stream"
        with open(target, "rb") as fh:
            data = fh.read()
        self._send_bytes(HTTPStatus.OK, data, ctype)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        try:
            body = self._read_json()
        except (ValueError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})
            return

        if parsed.path == "/api/convert":
            try:
                content = str(body.get("content") or "")
                filename = str(body.get("filename") or "document.txt")
                src = str(body.get("source_format") or "") or detect_format(filename=filename, content=content)
                dst = str(body.get("target_format") or "html")
                res = convert_document(content, target_format=dst, source_format=src, filename=filename)
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "source_format": res.source_format,
                    "target_format": res.target_format,
                    "filename": res.filename,
                    "mime_type": res.mime_type,
                    "bytes_in": res.bytes_in,
                    "bytes_out": res.bytes_out,
                    "content": res.content,
                })
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})


def create_server(host: str = "127.0.0.1", port: int = 8790) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, int(port)), DocForgeHandler)
