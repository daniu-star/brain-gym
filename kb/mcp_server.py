# -*- coding: utf-8 -*-
"""知识库 MCP server（stdio）。

只暴露**只读**能力：检索、事实包、台账核对、文案审计。
写操作一个也不给 —— MCP 是给 agent 用的，越权写入的代价太大。

启动：`python -m kb.mcp_server`（在仓库根目录），或写进 .mcp.json。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PROTOCOL = "2024-11-05"

TOOLS = [
    {
        "name": "kb_search",
        "description": "在知识库里检索段落。返回 chunk 与出处，不生成任何自然语言。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索词，中文优先"},
                "k": {"type": "integer", "minimum": 1, "maximum": 20, "default": 6},
            },
            "required": ["query"],
        },
    },
    {
        "name": "kb_facts",
        "description": "取产品事实包：可核对的数值与台账条目，不含模型生成的话。",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "kb_claims",
        "description": "列出对外表述台账（哪些话有据、哪些待证、哪些不说）。",
        "inputSchema": {
            "type": "object",
            "properties": {"only": {"type": "string", "enum": ["all", "supported", "assumed", "unsupported"]}},
        },
    },
    {
        "name": "copy_audit",
        "description": "审一段文案：禁用词、绝对化表述、医疗话术、连续天数暗示。",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
]

BANNED = ["诊断", "治疗", "治愈", "变聪明", "提升智力", "智力提升", "全脑开发",
          "排名", "排行榜", "连续天数", "打卡", "坚持第", "关卡", "经验值", "连击",
          "概率", "保底", "解锁", "成就"]


def _db(path: Path):
    import sqlite3
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def tool_kb_search(args: dict) -> dict:
    q = (args.get("query") or "").strip()
    k = int(args.get("k") or 6)
    if not q:
        return {"error": "query 不能为空"}
    try:
        from kb import answer as ans  # kb/answer.py
    except Exception as exc:  # noqa: BLE001
        return {"error": f"知识库未就绪: {exc}"}
    res = ans.answer(q, k=k)
    return {
        "query": q,
        "refused": bool(res.get("refusal")),
        "segments": [{"text": s["text"], "eids": s.get("eids", [])}
                     for s in res.get("answer_segments", []) if s.get("kind") == "extract"],
        "citations": [{"eid": e["eid"], "title": e.get("title"), "year": e.get("year"),
                       "quote": e.get("quote")} for e in res.get("evidence", [])],
    }


def tool_kb_facts(args: dict) -> dict:
    try:
        from kb import serve  # kb/serve.py
        return serve.facts((args.get("query") or "").strip(), k=6)
    except Exception as exc:  # noqa: BLE001
        return {"error": f"事实包不可用: {exc}"}


def tool_kb_claims(args: dict) -> dict:
    only = (args.get("only") or "all").lower()
    db = ROOT / "kb" / "db" / "kb_meta.sqlite3"
    if not db.exists():
        return {"error": "台账不存在"}
    con = _db(db)
    try:
        sql = "SELECT claim_id, statement, forbidden, scope, status, strength FROM claims WHERE layer='public'"
        params: tuple = ()
        if only != "all":
            sql += " AND status = ?"
            params = (only,)
        rows = con.execute(sql + " ORDER BY claim_id", params).fetchall()
        return {"count": len(rows), "items": [dict(r) for r in rows]}
    finally:
        con.close()


def tool_copy_audit(args: dict) -> dict:
    text = args.get("text") or ""
    hits = [w for w in BANNED if w in text]
    sentences = [s for s in text.replace("！", "。").replace("？", "。").split("。") if s.strip()]
    return {
        "hits": hits,
        "ok": not hits,
        "sentences": len(sentences),
        "note": "命中即需改写；产品红线不允许出现这些词。" if hits else "没有命中禁用词。",
    }


HANDLERS = {
    "kb_search": tool_kb_search,
    "kb_facts": tool_kb_facts,
    "kb_claims": tool_kb_claims,
    "copy_audit": tool_copy_audit,
}


def handle(req: dict) -> dict | None:
    method = req.get("method")
    rid = req.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "resnap-kb", "version": "1.0.0"},
        }}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        name = params.get("name")
        handler = HANDLERS.get(name)
        if handler is None:
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32601, "message": f"没有这个工具: {name}"}}
        try:
            data = handler(params.get("arguments") or {})
        except Exception as exc:  # noqa: BLE001
            return {"jsonrpc": "2.0", "id": rid,
                    "result": {"isError": True,
                               "content": [{"type": "text", "text": str(exc)}]}}
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
            "isError": False,
        }}
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": f"未知方法: {method}"}}


def main() -> int:
    sys.stderr.write("resnap-kb MCP server ready\n")
    sys.stderr.flush()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None,
                                         "error": {"code": -32700, "message": "parse error"}}) + "\n")
            sys.stdout.flush()
            continue
        resp = handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())