# -*- coding: utf-8 -*-
"""本地管理员鉴权：运维接口（内容开关 / AI 看板 / A-B 分析）的最低门槛。

两条既定事实决定了这里的做法：
1. 这个产品没有账号体系，端上只有一个 `anon_key`；把它当成管理员凭据等于没有鉴权
   （任何人凭自己那 8 位 key 就能关掉「依据页」）。
2. 运维接口只在本机用。所以凭据也不该进前端 bundle，只能来自运维侧的进程环境。

来源优先级（第一个非空即用）：
    · 环境变量 `RESNAP_ADMIN_TOKEN`
    · 文件 `.run/admin_token`（启动时若无 env，会自动生成随机 token 写到这里）

**缺失即拒绝**：两处都没有 → 403 admin_token_not_configured，绝不「没配就放开」。
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from fastapi import Header, HTTPException

from .settings import APP_ENV

ROOT = Path(__file__).resolve().parents[3]
TOKEN_FILE = ROOT / ".run" / "admin_token"
ENV_NAME = "RESNAP_ADMIN_TOKEN"

_TOKEN_CACHE: dict[str, str] = {}


def _read_file() -> str:
    try:
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def ensure_token() -> str:
    """确保有一个可用的管理员 token；生产环境必须显式配置 env，禁止静默内存随机回退。"""
    token = os.environ.get(ENV_NAME, "").strip() or ("" if APP_ENV == "prod" else _read_file())
    if token:
        _TOKEN_CACHE["token"] = token
        return token
    if APP_ENV == "prod":
        return ""
    token = secrets.token_urlsafe(24)
    try:
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(token + "\n", encoding="utf-8")
    except OSError:
        pass
    _TOKEN_CACHE["token"] = token
    return token


def current_token() -> str:
    token = os.environ.get(ENV_NAME, "").strip() or ("" if APP_ENV == "prod" else _read_file())
    if token:
        _TOKEN_CACHE["token"] = token
        return token
    if APP_ENV == "prod":
        return ""
    return _TOKEN_CACHE.get("token") or ensure_token()


def require_admin(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> None:
    """依赖：校验管理员 token（仅接受 Header，禁止 URL query 传密钥）。不匹配或未配置一律 403。"""
    expected = current_token()
    if not expected:
        raise HTTPException(status_code=403, detail="admin_token_not_configured")
    got = (x_admin_token or "").strip()
    if not got or not secrets.compare_digest(got, expected):
        raise HTTPException(status_code=403, detail="admin_forbidden")
