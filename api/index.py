# -*- coding: utf-8 -*-
"""Vercel Python Serverless 统一入口：原生 FastAPI 实例承载 /api/*、/s/*、/og/*。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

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

init_db()

app = FastAPI(title="Brain Gym Gateway")
app.include_router(share_router.router)
app.mount("/api", _core_api)
