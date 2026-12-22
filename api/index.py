# -*- coding: utf-8 -*-
"""Vercel Python Serverless 统一入口：原生 FastAPI 实例承载 /api/*、/s/*、/og/*。"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

from fastapi import FastAPI

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "packages", ROOT / "apps" / "api"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

# Vercel 无服务器环境默认将可写 SQLite 落到 /tmp（若配置了 DATABASE_URL / RESNAP_DB 则优先外部库）
if os.environ.get("VERCEL") and not os.environ.get("RESNAP_DATA"):
    os.environ["RESNAP_DATA"] = "/tmp/braingym_data"

from app.db import init_db  # noqa: E402
from app.main import app as _core_api  # noqa: E402
from app.routers import share as share_router  # noqa: E402
from app.settings import DB_URL, validate_runtime_config  # noqa: E402

try:
    if os.environ.get("VERCEL") and DB_URL.startswith("sqlite"):
        print("[braingym] WARNING: running with ephemeral /tmp SQLite on Vercel; set POSTGRES_URL/DATABASE_URL for persistence.", flush=True)
    validate_runtime_config()
except Exception as _cfg_exc:  # noqa: BLE001
    print(f"[braingym] runtime config warning: {type(_cfg_exc).__name__}: {_cfg_exc}", flush=True)

try:
    init_db()
except Exception as _db_exc:  # noqa: BLE001
    print(f"[braingym] init_db deferred: {type(_db_exc).__name__}: {_db_exc}", flush=True)


class _VercelPathRestoreMiddleware:
    """Restore original request path after Vercel rewrites to /api/index.py?__p=..."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http" and scope.get("path") in ("/api/index.py", "/api/index"):
            raw_qs = scope.get("query_string", b"").decode("latin-1")
            pairs = parse_qsl(raw_qs, keep_blank_values=True)
            restored = None
            kept = []
            for k, v in pairs:
                if k == "__p" and restored is None:
                    restored = v
                else:
                    kept.append((k, v))
            if restored:
                if not restored.startswith("/"):
                    restored = "/" + restored
                scope = dict(scope)
                scope["path"] = restored
                scope["raw_path"] = restored.encode("utf-8")
                scope["query_string"] = urlencode(kept, doseq=True).encode("latin-1")
        await self.inner(scope, receive, send)


app = FastAPI(title="Brain Gym Gateway")
app.add_middleware(_VercelPathRestoreMiddleware)
app.include_router(share_router.router)
app.mount("/api", _core_api)
