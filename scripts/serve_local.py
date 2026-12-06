#!/usr/bin/env python3
"""Local preview server mounting the workspace under /labels/ to match GitHub Pages subpath."""

import http.server
import posixpath
import socketserver
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 8765


class SubpathHandler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        parsed = urllib.parse.urlsplit(path).path
        if parsed == "/labels":
            parsed = "/labels/"
        if parsed.startswith("/labels/"):
            rel = parsed[len("/labels/") :]
        else:
            rel = parsed.lstrip("/")
        rel = posixpath.normpath(urllib.parse.unquote(rel))
        parts = [p for p in rel.split("/") if p and p not in (".", "..")]
        target = ROOT
        for p in parts:
            target = target / p
        return str(target)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path).path
        if parsed in ("", "/", "/labels"):
            self.send_response(302)
            self.send_header("Location", "/labels/")
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", PORT), SubpathHandler) as httpd:
        print(f"Serving {ROOT} at http://127.0.0.1:{PORT}/labels/", flush=True)
        httpd.serve_forever()
