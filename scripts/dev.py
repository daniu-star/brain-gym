# -*- coding: utf-8 -*-
"""回神 Resnap —— 本地开发服务器。

零依赖：用标准库 http.server 起静态服务，按需反代到 FastAPI。

用法（仓库根 `D:\\健脑`）：
    python scripts/dev.py                 # 只起前端 :8011
    python scripts/dev.py --api 8000      # 前端 + 反代 /api → :8000
"""
from __future__ import annotations

import argparse
import http.server
import os
import socketserver
import sys
import urllib.error
import gzip
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "apps", "web")
API_TARGET = ""


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WEB, **kw)

    def log_message(self, fmt, *args):  # 安静一点
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _proxy(self):
        if not API_TARGET:
            self.send_error(404)
            return
        url = API_TARGET.rstrip("/") + self.path
        length = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(length) if length else None
        req = urllib.request.Request(url, data=body, method=self.command)
        for k in ("content-type", "idempotency-key", "accept", "x-anon-key", "x-admin-token", "x-user-api-key", "cookie", "authorization", "user-agent"):
            if self.headers.get(k):
                req.add_header(k, self.headers[k])
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                payload = r.read()
                self.send_response(r.status)
                self.send_header("content-type", r.headers.get("content-type", "application/json"))
                for sc in (r.headers.get_all("Set-Cookie") or []):
                    self.send_header("set-cookie", sc)
                self.send_header("content-length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
        except urllib.error.HTTPError as e:
            payload = e.read()
            self.send_response(e.code)
            self.send_header("content-type", e.headers.get("content-type", "application/json"))
            for sc in (e.headers.get_all("Set-Cookie") or []):
                self.send_header("set-cookie", sc)
            self.send_header("content-length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except Exception as e:  # noqa: BLE001
            self.send_error(502, str(e))

    # 静态资源发 gzip：生产环境（nginx / CDN）本来就会压缩，
    # 开发服务器不压缩会让「首屏传输」这类预算测出一个虚高的数。
    GZIP_TYPES = ("text/", "application/javascript", "application/json",
                  "application/xml", "image/svg+xml")

    def guess_type(self, path):
        return super().guess_type(path) or "application/octet-stream"

    # 这两个前缀由服务端出 HTML/SVG（分享落地页与 OG 图），不能当静态文件找：
    #   /s/{slug}      爬虫可见的分享页（meta 里有 og:image）
    #   /og/share/{slug}  预览图
    API_PATHS = ("/s/", "/og/")

    def do_GET(self):
        if self.path.startswith("/api/"):
            self.path = self.path[4:]
            return self._proxy()
        if self.path.startswith(self.API_PATHS):
            return self._proxy()
        if "gzip" not in (self.headers.get("accept-encoding") or ""):
            return super().do_GET()
        rel = self.path.split("?")[0].lstrip("/") or "index.html"
        full = os.path.normpath(os.path.join(WEB, rel))
        try:
            inside_web = os.path.commonpath([full, WEB]) == WEB
        except ValueError:
            inside_web = False
        if not inside_web or not os.path.isfile(full):
            return super().do_GET()
        ctype = self.guess_type(full)
        if not any(ctype.startswith(t) for t in self.GZIP_TYPES):
            return super().do_GET()
        try:
            with open(full, "rb") as fh:
                raw = fh.read()
            payload = gzip.compress(raw, 6)
            self.send_response(200)
            self.send_header("content-type", ctype)
            self.send_header("content-encoding", "gzip")
            self.send_header("content-length", str(len(payload)))
            self._cc_sent = True
            self.send_header("cache-control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
        except Exception:  # noqa: BLE001
            return super().do_GET()

    def _proxy_method(self):
        if self.path.startswith("/api/"):
            self.path = self.path[4:]
            return self._proxy()
        self.send_error(405)

    def do_POST(self):
        return self._proxy_method()

    def do_PUT(self):
        return self._proxy_method()

    def do_DELETE(self):
        return self._proxy_method()

    def do_OPTIONS(self):
        return self._proxy_method()

    def end_headers(self):
        # 开发期不缓存，避免改了看不到
        if not getattr(self, "_cc_sent", False):
            self.send_header("cache-control", "no-store")
        super().end_headers()


class Threaded(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    global API_TARGET
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8011)
    p.add_argument("--api", type=int, default=0, help="FastAPI 端口，0 表示不反代")
    a = p.parse_args()
    if a.api:
        API_TARGET = f"http://127.0.0.1:{a.api}"
    with Threaded(("127.0.0.1", a.port), Handler) as httpd:
        sys.stdout.reconfigure(encoding="utf-8")
        print(f"web  → http://127.0.0.1:{a.port}/  (root={WEB})")
        if API_TARGET:
            print(f"api  → {API_TARGET}  (经由 /api/*)")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
