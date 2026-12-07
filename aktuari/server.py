"""`aktuari layan`: serve the built site and `/api/bukti/<id>` from one ThreadingHTTPServer (PRD K4).

Static files come from the site folder only (no directory listings). Every reply carries `no-transform` in
`Cache-Control` (config `server.*_cache_control`), so Cloudflare neither rewrites HTML nor injects scripts; Traefik
compresses. Rate limits use the visitor address from `aktuari.clientip`.
"""

from __future__ import annotations

import json
import logging
import posixpath
import re
import urllib.parse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from aktuari import config as cfgmod
from aktuari.clientip import ClientAddress
from aktuari.proof import Proof
from aktuari.site.context import NOT_FOUND, PATHS

log = logging.getLogger("aktuari.server")

API_PREFIX = "/api/bukti/"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
}


TEXT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".svg": "image/svg+xml",
}


class Handler(SimpleHTTPRequestHandler):
    server_version = "aktuari"
    sys_version = ""
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, **TEXT_TYPES}

    def __init__(self, *args, app: App, **kwargs):
        self.app = app
        super().__init__(*args, directory=str(app.site_dir), **kwargs)

    def do_GET(self):  # noqa: N802 (http.server API)
        self._api_reply = False
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith(API_PREFIX) or path.rstrip("/") == API_PREFIX.rstrip("/"):
            self._proof(path[len(API_PREFIX) :])
            return
        if self._redirect_unbuilt_asset():
            return
        self._serve_folder_in_place()
        super().do_GET()

    def do_HEAD(self):  # noqa: N802 (http.server API)
        if urllib.parse.urlsplit(self.path).path.startswith(API_PREFIX):
            self.send_error(405)
            return
        if self._redirect_unbuilt_asset():
            return
        self._serve_folder_in_place()
        super().do_HEAD()

    def _redirect_unbuilt_asset(self) -> bool:
        """`/aset/<id>/` with no static page: 302 to the client page `/aset/?id=<id>`, which answers for every id in
        the catalogue (ADR 0015). Static pages exist only for some statuses, so a guessed or shared id link still
        works."""
        path = urllib.parse.urlsplit(self.path).path
        match = self.app.asset_path.fullmatch(path)
        if not match or not self.app.id_pattern.fullmatch(match["id"]):
            return False
        if Path(self.translate_path(path.rstrip("/") + "/"), "index.html").is_file():
            return False
        self.send_response(302)
        self.send_header("Location", f"/{match['lang'] or ''}{PATHS['asset_client']}?id={int(match['id'])}")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def send_error(self, code, message=None, explain=None):
        """A missing file gets the site's own not-found page (in the address's language) with status 404, not the
        stock "Error response" page. Other errors, and a site built without that page, keep the stock reply."""
        page = self.app.not_found_page(urllib.parse.urlsplit(self.path).path) if code == 404 else None
        if page is None:
            super().send_error(code, message, explain)
            return
        body = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _serve_folder_in_place(self) -> None:
        """Answer `/cari` with `/cari/index.html` directly instead of the stock 301 to `/cari/` (PRD H4).

        Every link in the built pages is root-relative, so serving a page without its trailing slash is safe.
        """
        parts = urllib.parse.urlsplit(self.path)
        if parts.path.endswith("/"):
            return
        folder = Path(self.translate_path(parts.path))
        if folder.is_dir() and (folder / "index.html").is_file():
            self.path = urllib.parse.urlunsplit(parts._replace(path=parts.path + "/"))

    def list_directory(self, path):
        self.send_error(404)
        return None

    def send_response(self, code, message=None):
        self._status = code
        super().send_response(code, message)

    def end_headers(self):
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        if not getattr(self, "_api_reply", False):
            self.send_header("Cache-Control", self._cache_control())
        super().end_headers()

    def _cache_control(self) -> str:
        """Errors are never cached: a CDN that keeps a 404 hides a file added later (an icon, a new page)."""
        if getattr(self, "_status", 200) >= 400:
            return self.app.error_cache
        html = posixpath.splitext(urllib.parse.urlsplit(self.path).path)[1] in ("", ".html")
        return self.app.html_cache if html else self.app.asset_cache

    def _proof(self, rest: str) -> None:
        asset_id = rest.strip("/")
        if not self.app.id_pattern.fullmatch(asset_id):
            self._json(404, {"id": asset_id[:32], "reason": "bad_id"})
            return
        asset_id = str(int(asset_id))
        bucket = self.app.addresses.bucket(
            self.client_address[0], self.headers.get("X-Real-Ip"), self.headers.get("CF-Connecting-IP")
        )
        status, document = self.app.proof.lookup(asset_id, bucket)
        extra = {}
        if "retry_after_seconds" in document:
            extra["Retry-After"] = str(document["retry_after_seconds"])
        self._json(status, document, extra)

    def _json(self, status: int, document: dict, extra: dict | None = None) -> None:
        body = json.dumps(document, ensure_ascii=False, indent=2).encode("utf-8")
        self._api_reply = True
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", self.app.api_cache)
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):  # noqa: A002 (http.server API)
        log.info("%s %s", self.command, format % args)


class App:
    def __init__(self, cfg: dict, site_dir: Path, proof: Proof):
        self.site_dir = Path(site_dir)
        self.proof = proof
        self.addresses = ClientAddress(cfg)
        self.id_pattern = re.compile(rf"[0-9]{{1,{cfgmod.get(cfg, 'proof.max_id_digits')}}}")
        self.html_cache = cfgmod.get(cfg, "server.html_cache_control")
        self.asset_cache = cfgmod.get(cfg, "server.asset_cache_control")
        self.error_cache = cfgmod.get(cfg, "server.error_cache_control")
        self.api_cache = cfgmod.get(cfg, "server.api_cache_control")
        default = cfgmod.get(cfg, "site.default_locale")
        self.prefixes = tuple(c for c in cfgmod.get(cfg, "site.locales") if c != default)
        langs = "|".join(re.escape(c) for c in self.prefixes) or "(?!)"
        self.asset_path = re.compile(rf"/(?:(?P<lang>(?:{langs})/))?{re.escape(PATHS['asset_client'])}(?P<id>[0-9]+)/?")

    def not_found_page(self, path: str) -> Path | None:
        first = path.lstrip("/").split("/", 1)[0]
        prefix = first if first in self.prefixes else ""
        page = self.site_dir / prefix / PATHS[NOT_FOUND] / "index.html"
        return page if page.is_file() else None


def make_server(cfg: dict, site_dir: Path, proof: Proof, host: str, port: int) -> ThreadingHTTPServer:
    app = App(cfg, site_dir, proof)
    server = ThreadingHTTPServer((host, port), partial(Handler, app=app))
    server.daemon_threads = True
    return server
