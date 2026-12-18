# -*- coding: utf-8 -*-
"""测试夹具：把 DB 指到临时文件、把 packages 与 apps/api 放进 sys.path。

必须在 import app.* 之前完成，所以放在 conftest 而不是各测试文件里。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # D:\健脑
sys.path.insert(0, str(ROOT / "packages"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

_TMP = Path(tempfile.mkdtemp(prefix="resnap-test-"))
os.environ["RESNAP_DB"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["RESNAP_SECRET"] = "test-secret"
os.environ["RESNAP_ENV"] = "test"
# 管理员接口（/admin/*、/ab/analyze）要求 token；测试用固定值，避免写 .run/admin_token
os.environ["RESNAP_ADMIN_TOKEN"] = "pytest-admin-token"