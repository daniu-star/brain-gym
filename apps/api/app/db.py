# -*- coding: utf-8 -*-
"""数据库连接与基类。开发用 SQLite，生产换 Postgres 只需改 RESNAP_DB。"""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .settings import DB_URL

_kwargs = {"future": True, "pool_pre_ping": True}
if DB_URL.startswith("sqlite"):
    _kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DB_URL, **_kwargs)

if DB_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _conn_record) -> None:
        cur = dbapi_conn.cursor()
        try:
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=5000")
        finally:
            cur.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """建表并执行轻量列迁移，保证老 SQLite 库平滑升级。"""
    from sqlalchemy import text
    from . import models  # noqa: F401  触发模型注册

    Base.metadata.create_all(bind=engine)
    if DB_URL.startswith("sqlite"):
        with engine.begin() as conn:
            u_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(user)")).fetchall()}
            if "nickname" not in u_cols:
                conn.execute(text("ALTER TABLE user ADD COLUMN nickname VARCHAR(32)"))
            g_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(game_score)")).fetchall()}
            if g_cols and "meta" not in g_cols:
                conn.execute(text("ALTER TABLE game_score ADD COLUMN meta JSON"))
