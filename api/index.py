# -*- coding: utf-8 -*-
"""Vercel Python Serverless 统一入口：承载 /api/*、/s/*、/og/* 路由。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "packages", ROOT / "apps" / "api"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

# Vercel 无服务器环境默认将可写 SQLite 落到 /tmp（若配置了 DATABASE_URL / RESNAP_DB 则优先外部库）
if os.environ.get("VERCEL") and not os.environ.get("RESNAP_DATA"):
    os.environ["RESNAP_DATA"] = "/tmp/braingym_data"

from app.db import init_db  # noqa: E402
from app.main import app as _fastapi_app  # noqa: E402

init_db()


class _StripApiPrefix:
    """将 Vercel 转发的 /api/... 路径剥离前缀后交由 FastAPI 路由处理。"""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope.get("type") in ("http", "websocket"):
            path = scope.get("path") or ""
            if path == "/api":
                scope = dict(scope, path="/")
            elif path.startswith("/api/"):
                scope = dict(scope, path=path[4:])
        await self.asgi_app(scope, receive, send)


app = _StripApiPrefix(_fastapi_app)
