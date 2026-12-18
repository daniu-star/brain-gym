"""知识库服务：把「检索 + 抽句 + 引用 + 拒答」包成一个本地 HTTP 服务。

为什么要它（而不是每次 python -m kb.answer）：
- 冷启动 129s 全部耗在加载 bge-m3 / reranker / NLI 三个模型上；服务只在启动时加载一次。
- 产品（前端 / 未来的 Node 后端）需要稳定契约，而不是解析 CLI 的 stdout。
- 「AI 只能说事实包」需要一个只读、无副作用、字段固定的出口。

接口（全部 GET，返回 application/json; charset=utf-8）：
    /health                        服务与索引状态
    /search?q=...&k=6              原始命中块（调试用）
    /answer?q=...                  完整回答（含 checks，内部用）
    /facts?q=...                   产品事实包（前端只准读这个）

用法：
    python -m kb.serve --port 8770
    python -m kb.serve --port 8770 --no-warm     # 省内存测试用，第一次请求才加载

契约原则：
- 事实包里的每个数字都必须能在 citations[*].quote 里逐字找到（见 _number_check）。
- 不返回「AI 生成的句子」；answer_segments 全部是原文抽取。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import answer as ans
from . import nli, rerank, search
from .common import META_DB, PUBLIC_DB, connect

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LOCK = threading.Lock()          # 三个模型都不是线程安全的，串行化推理
STATE: dict = {"warm": False, "warm_ms": None, "snapshot": None,
               "model": None, "dim": None, "n_chunks": 0}


def warm(*, preload: str = "all") -> None:
    """启动时预热：模型 + 索引元数据。失败不退出，让 /health 报告原因。

    **串行加载，按需跳过 NLI**。实测单个耗时：bge-m3 20.9s（2.2GB 权重）、
    reranker 3.3s、nli 2.1s。试过三线程并行（`threading.Thread` 各自 `_load()`），
    结果是 **49.3s，比串行 30s 还慢一倍**——三个模型都在抢同一批 CPU 核，
    PyTorch 在加载期间还会各自开满线程做权重反序列化，并行等于互相踩。
    所以这里**不要改成并行**，省时间只能靠「不载」（`preload=core` 23.0s）。

    `preload` 控制预载范围：
    - `all`（默认）：三个都载，第一次提问就是全速；
    - `core`：只载 bge-m3 + reranker，NLI 等到第一次真正需要（跨文献冲突检测）再载，
      代价是该次请求多 2.1s，收益是启动早 2.1s 且省 ~580MB 常驻内存；
    - `none`：一个都不载（`--no-warm` 的等价物）。
    """
    t0 = time.time()
    snap = search.active_snapshot()
    STATE["snapshot"] = snap
    STATE["preload"] = preload
    if preload == "none":
        STATE["warm_ms"] = 0
        return
    try:
        model = search.index_model(snap) or search.DEFAULT_MODEL
        STATE["model"] = model
        meta = search._index_meta(snap) if snap else {}
        STATE["dim"] = meta.get("dim")
        STATE["n_chunks"] = meta.get("n") or 0

        jobs: list[tuple[str, object]] = [("dense", lambda: search.load_model(model))]
        if rerank.available():
            jobs.append(("rerank", rerank._load))
        if preload == "all" and nli.available():
            jobs.append(("nli", nli._load))

        errors: dict[str, str] = {}
        STATE.setdefault("loaded", [])
        for name, fn in jobs:          # 串行：并行实测更慢，原因见 docstring
            try:
                fn()
                STATE["loaded"].append(name)
            except Exception as e:      # noqa: BLE001 — 单个模型失败不该拖垮服务
                errors[name] = f"{type(e).__name__}: {e}"
        if errors:
            STATE["warm_error"] = "; ".join(f"{k}: {v}" for k, v in errors.items())
            if "dense" in errors:
                raise RuntimeError(STATE["warm_error"])
        STATE["warm"] = True
    except Exception as e:      # noqa: BLE001 — 预热失败要能看见，不要吞
        STATE["warm_error"] = f"{type(e).__name__}: {e}"
        print("[warm] FAILED:", STATE["warm_error"], file=sys.stderr)
    finally:
        STATE["warm_ms"] = int((time.time() - t0) * 1000)
        print(f"[warm] {STATE['warm_ms']}ms warm={STATE['warm']} preload={preload} "
              f"loaded={STATE.get('loaded')} snapshot={STATE['snapshot']} "
              f"model={STATE['model']}", file=sys.stderr)


def _ctx() -> dict:
    con = connect(PUBLIC_DB)
    try:
        docs = con.execute("SELECT COUNT(*) c FROM doc").fetchone()["c"]
        chunks = con.execute(
            "SELECT COUNT(*) c FROM chunk WHERE retired_at IS NULL").fetchone()["c"]
        full = con.execute(
            "SELECT COUNT(*) c FROM doc WHERE fulltext_status='full'").fetchone()["c"]
    finally:
        con.close()
    con = connect(META_DB)
    try:
        cons = con.execute("SELECT COUNT(*) c FROM constants").fetchone()["c"]
        claims = con.execute("SELECT COUNT(*) c FROM claims").fetchone()["c"]
    finally:
        con.close()
    return {"docs": docs, "chunks": chunks, "fulltext": full,
            "constants": cons, "claims": claims}


def _numbers_ok(payload: dict) -> bool:
    """事实包自检：回答句里的每个数字都要能在某条 citation.quote 里找到。"""
    quotes = " ".join(c.get("quote", "") for c in payload.get("citations", []))
    got = set(ans.numbers_in(" ".join(s["text"] for s in payload["answer"])))
    return got <= set(ans.numbers_in(quotes))


def facts(q: str, k: int = 6) -> dict:
    """产品事实包：只含可核对字段，不含任何模型生成的自然语言。"""
    res = ans.answer(q, k=k)
    refusal = res.get("refusal")
    eid2cite = []
    for e in res.get("evidence", []):
        eid2cite.append({
            "eid": e["eid"], "title": e["title"], "year": e["year"],
            "doi": e["doi"], "journal": e["journal"], "sec_path": e["sec_path"],
            "page": e["page"], "quote": e["quote"],
            "support": e["support"], "level": e["level"],
        })
    payload = {
        "query": q,
        "refused": bool(refusal),
        "refusal": refusal,
        "answer": [{"text": s["text"], "eids": s["eids"],
                    "verify": s.get("verify")}
                   for s in res.get("answer_segments", []) if s.get("kind") == "extract"],
        "citations": eid2cite,
        "conflict": bool(res.get("conflict_flag")),
        "checks": {
            "all_verbatim": all((s.get("verify") or {}).get("verbatim")
                                for s in res.get("answer_segments", [])
                                if s.get("kind") == "extract"),
            "numeric_grounded": bool(res.get("checks", {}).get("numeric_hit", False)),
            "nli_conflict": res.get("checks", {}).get("nli_conflict"),
            "degraded": res.get("degraded", []),
        },
        "took_ms": res.get("took_ms"),
    }
    payload["checks"]["numbers_in_quotes"] = _numbers_ok(payload)
    return payload


class Handler(BaseHTTPRequestHandler):
    server_version = "resnap-kb/1.0"

    def log_message(self, fmt, *args):   # 默认日志太吵，自己打一行
        pass

    def _send(self, code: int, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False, indent=None).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):        # noqa: N802
        t0 = time.time()
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        q = (qs.get("q") or [""])[0].strip()
        k = int((qs.get("k") or ["6"])[0])
        try:
            if u.path == "/health":
                return self._send(200, {
                    "ok": STATE["warm"], "snapshot": STATE["snapshot"],
                    "model": STATE["model"], "dim": STATE["dim"],
                    "indexed_chunks": STATE["n_chunks"],
                    "warm_ms": STATE["warm_ms"], "warm_error": STATE.get("warm_error"),
                    "preload": STATE.get("preload"), "loaded": STATE.get("loaded"),
                    "rerank": rerank.status(), "nli": nli.status(),
                    "corpus": _ctx(),
                })
            if not q:
                return self._send(400, {"error": "missing q"})
            if not STATE["warm"]:
                return self._send(503, {"error": "warming", "detail": STATE.get("warm_error")})
            with LOCK:
                if u.path == "/search":
                    r = search.search(q, k=k)
                    return self._send(200, {
                        "query": q, "degraded": r["degraded"],
                        "variants": r["variants"], "took_ms": r["took_ms"],
                        "hits": [{kk: h[kk] for kk in
                                  ("chunk_uid", "title", "year", "doi", "sec_path",
                                   "page", "score", "text")} for h in r["hits"]],
                    })
                if u.path == "/answer":
                    return self._send(200, ans.answer(q, k=k))
                if u.path == "/facts":
                    return self._send(200, facts(q, k=k))
            return self._send(404, {"error": "not found",
                                    "paths": ["/health", "/search", "/answer", "/facts"]})
        except Exception as e:      # noqa: BLE001 — 服务不能因为一次请求挂掉
            traceback.print_exc()
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})
        finally:
            print(f"[{u.path}] {int((time.time()-t0)*1000)}ms q={q[:40]!r}", file=sys.stderr)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8770)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-warm", action="store_true")
    ap.add_argument("--preload", choices=["all", "core", "none"], default="all",
                    help="all=三个模型都预载；core=跳过 NLI（省 580MB，首次冲突检测慢 2s）")
    a = ap.parse_args()
    if not a.no_warm:
        warm(preload=a.preload)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    srv.daemon_threads = True
    print(f"kb serving on http://{a.host}:{a.port}  "
          f"snapshot={STATE['snapshot']} warm={STATE['warm']}", file=sys.stderr)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
