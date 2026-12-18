# -*- coding: utf-8 -*-
"""依据（claim 台账）接口。

数据源是知识库自己的 `kb/db/kb_meta.sqlite3` —— **不复制、不改写**，
产品里「我们敢说的话」只有这一个真源（`claims` + `claim_sources`）。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi import APIRouter, HTTPException

from ..settings import ROOT

router = APIRouter(tags=["evidence"])

DB = ROOT / "kb" / "db" / "kb_meta.sqlite3"

# 对外只暴露 public 层；internal 层（C-WEIGHTS / C-LAMBDA）不出现
PUBLIC_LAYER = "public"


def _con() -> sqlite3.Connection:
    if not DB.exists():
        raise HTTPException(status_code=503, detail="知识库未就绪")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def _sources(con: sqlite3.Connection, claim_id: str) -> list[dict]:
    rows = con.execute(
        "SELECT relation, quote FROM claim_sources WHERE claim_id = ? ORDER BY relation DESC",
        (claim_id,),
    ).fetchall()
    return [{"relation": r["relation"], "quote": r["quote"]} for r in rows]


@router.get("/evidence/claims")
def list_claims() -> dict:
    con = _con()
    try:
        rows = con.execute(
            """SELECT claim_id, statement, forbidden, scope, status, strength
               FROM claims WHERE layer = ? ORDER BY claim_id""",
            (PUBLIC_LAYER,),
        ).fetchall()
        items = [
            {
                "id": r["claim_id"],
                "statement": r["statement"],
                "forbidden": r["forbidden"],
                "scope": r["scope"],
                "status": r["status"],
                "strength": r["strength"],
                "sources": _sources(con, r["claim_id"]),
            }
            for r in rows
        ]
    finally:
        con.close()
    supported = sum(1 for i in items if i["status"] == "supported")
    return {"total": len(items), "supported": supported, "items": items}


@router.get("/evidence/claims/{claim_id}")
def get_claim(claim_id: str) -> dict:
    con = _con()
    try:
        r = con.execute(
            """SELECT claim_id, statement, forbidden, scope, status, strength
               FROM claims WHERE claim_id = ? AND layer = ?""",
            (claim_id, PUBLIC_LAYER),
        ).fetchone()
        if r is None:
            raise HTTPException(status_code=404, detail="没有这条依据")
        return {
            "id": r["claim_id"],
            "statement": r["statement"],
            "forbidden": r["forbidden"],
            "scope": r["scope"],
            "status": r["status"],
            "strength": r["strength"],
            "sources": _sources(con, r["claim_id"]),
        }
    finally:
        con.close()