# -*- coding: utf-8 -*-
"""运行期配置：全部来自环境变量，缺省即本机开发配置。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]        # D:\健脑
API_DIR = ROOT / "apps" / "api"
DATA_DIR = Path(os.environ.get("RESNAP_DATA", API_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# packages/core 是判分与序列的单一真源（Python），后端直接引用，不另写一份
if str(ROOT / "packages") not in sys.path:
    sys.path.insert(0, str(ROOT / "packages"))

DB_URL = os.environ.get("RESNAP_DB", f"sqlite:///{(DATA_DIR / 'resnap.db').as_posix()}")
SERVER_SECRET = os.environ.get("RESNAP_SECRET", "dev-only-not-a-secret")
APP_ENV = os.environ.get("RESNAP_ENV", "dev").strip().lower()
API_VERSION = "0.2.0"
PUBLIC_ORIGIN = os.environ.get("RESNAP_PUBLIC_ORIGIN", "http://127.0.0.1:8011").rstrip("/")


def validate_runtime_config() -> None:
    """生产环境启动熔断：禁止使用默认开发密钥或缺失管理员凭据。"""
    if APP_ENV == "prod":
        if not SERVER_SECRET or SERVER_SECRET == "dev-only-not-a-secret" or len(SERVER_SECRET) < 16:
            raise RuntimeError("RESNAP_SECRET must be set to a strong secret (>=16 chars) in prod")
        if not os.environ.get("RESNAP_ADMIN_TOKEN", "").strip():
            raise RuntimeError("RESNAP_ADMIN_TOKEN must be set in prod")

# 允许的来源。开发期是本机静态站；上线时用 RESNAP_CORS 覆盖（逗号分隔），
# 例如 RESNAP_CORS="https://huishen.app,https://www.huishen.app"。
_DEV_ORIGINS = [
    "http://127.0.0.1:8011",
    "http://localhost:8011",
    "http://127.0.0.1:3080",
]
CORS_ORIGINS = [o.strip() for o in os.environ.get("RESNAP_CORS", "").split(",") if o.strip()] or _DEV_ORIGINS

# 会话在服务端可续跑的窗口（超过就按中断处理）
SESSION_TTL_MINUTES = int(os.environ.get("RESNAP_SESSION_TTL", "30"))
