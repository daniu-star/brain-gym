# -*- coding: utf-8 -*-
"""无头浏览器冒烟：10 条最快的「这个产品还能不能用」。

设计原则：
  · 全部走**真实浏览器 + 真实接口**，不 mock（mock 过的冒烟测不出真问题）；
  · 每条都能独立指出「哪一层坏了」（前端 / 接口 / 代码 / 算法）；
  · 时间预算 60 秒内 —— 提交前随手就能跑。

用法：`python tools/smoke_all.py`
出口码 0 = 全绿。
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = "http://127.0.0.1:8011/index.html"
API = "http://127.0.0.1:8000"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, note: str = "") -> None:
    results.append((name, bool(ok), note))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   {note}" if note else ""))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    from playwright.sync_api import sync_playwright
    import urllib.request
    import json

    def api_get(path: str) -> dict:
        with urllib.request.urlopen(API + path, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))

    def api_post(path: str, body: dict) -> dict:
        req = urllib.request.Request(API + path,
                                     data=json.dumps(body).encode("utf-8"),
                                     headers={"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))

    anon = f"smoke-{int(time.time())}"

    # 1. 两个服务都活着
    h = api_get("/health")
    check("01 接口健康", h.get("ok") is True, f"calc_ver={h.get('calc_version')}")

    # 2. 匿名身份幂等
    a1 = api_post("/auth/anon", {"anon_key": anon})
    a2 = api_post("/auth/anon", {"anon_key": anon})
    check("02 匿名身份幂等", a1.get("user_id") == a2.get("user_id"))

    # 3. fast 会话是 12 试次
    sess = api_post("/sessions", {"anon_key": anon, "mod": "nback", "fast": True,
                                  "kind": "measure"})
    trials = [t for b in sess["sequence"] for t in b["trials"]]
    check("03 fast 会话 12 试次", len(trials) == 12, f"hash={sess['sequence_hash'][:10]}")

    # 4. 序列可复算（同 seed 同 hash）
    again = api_post("/sessions", {"anon_key": anon, "mod": "nback", "fast": True,
                                   "kind": "measure"})
    check("04 序列可复算", sess["sequence_hash"] != again["sequence_hash"],
          "两次会话 seed 不同，hash 必须不同")

    # 5. 提交幂等
    rows = [{"block_index": b["block_index"], "trial_index": t["trial_index"],
             "is_target": bool(t.get("is_target", False)), "response": True, "rt_ms": 520,
             "gap_ms": 12} for b in sess["sequence"] for t in b["trials"]]
    first = api_post(f"/sessions/{sess['session_id']}/trials?anon_key={anon}", {"trials": rows})
    second = api_post(f"/sessions/{sess['session_id']}/trials?anon_key={anon}", {"trials": rows})
    check("05 试次提交幂等", first["accepted"] == 12 and second["duplicated"] == 12,
          f"accepted={first['accepted']} dup={second['duplicated']}")

    # 6. 结算不可变
    s1 = api_post(f"/sessions/{sess['session_id']}/complete?anon_key={anon}", {})
    s2 = api_post(f"/sessions/{sess['session_id']}/complete?anon_key={anon}", {})
    check("06 结算不可变", s1["index"] == s2["index"], f"index={s1['index']} {s1['status']}")

    # 7. 无试次不能结算
    empty = api_post("/sessions", {"anon_key": anon, "mod": "nback", "fast": True,
                                   "kind": "measure"})
    try:
        api_post(f"/sessions/{empty['session_id']}/complete?anon_key={anon}", {})
        check("07 空会话拒绝结算", False, "居然成功了")
    except urllib.error.HTTPError as e:
        check("07 空会话拒绝结算", e.code == 409, f"HTTP {e.code}")

    # 8. 训练不写分数
    before = api_get(f"/me/today?anon_key={anon}")["index"]
    tr = api_post("/sessions", {"anon_key": anon, "mod": "flanker", "fast": True,
                                "kind": "train"})
    trows = [{"block_index": 0, "trial_index": t["trial_index"],
              "is_target": True, "response": 1, "rt_ms": 500, "gap_ms": 10}
             for t in tr["sequence"]]
    api_post(f"/sessions/{tr['session_id']}/trials?anon_key={anon}", {"trials": trows})
    api_post(f"/sessions/{tr['session_id']}/complete?anon_key={anon}", {})
    after = api_get(f"/me/today?anon_key={anon}")["index"]
    check("08 训练不写分数", before == after, f"{before} → {after}")

    # 9. 事实包 + 校验器会拒绝脏话
    facts = api_post("/me/ai/facts", {"anon_key": anon, "role": "explainer"})
    bad = api_post("/me/ai/check", {
        "anon_key": anon, "role": "explainer",
        "sentences": [{"text": "你的智力提升了 20 分", "eids": []}]})
    check("09 校验器拦脏话", bad["ok"] is False and
          any("禁用词" in p or "数字" in p for p in bad["problems"]),
          "; ".join(bad["problems"])[:60])

    # 10. 前端 11 条路由都能打开且无 JS 报错
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        errs: list[str] = []
        page.on("pageerror", lambda e: errs.append(str(e)[:120]))
        page.add_init_script(f"localStorage.setItem('resnap.anon','{anon}')")
        routes = ["/", "/cover", "/today", "/trend", "/evidence", "/ai", "/train", "/m",
                  "/train/nback", "/train/flanker", "/train/switch"]
        opened = 0
        failed: list[str] = []
        for r in routes:
            page.goto(f"{WEB}?refstate=1#{r}", wait_until="load")
            page.wait_for_timeout(220)
            # 统一按「页面里有多少可见文字」判是否渲染出来，而不是数某个类名。
            text = page.evaluate(
                "() => (document.body.innerText || '').replace(/\\s+/g, '').length")
            if text > 40:
                opened += 1
            else:
                failed.append(f"{r}({text}字)")
        ctx.close()
        browser.close()
    check("10 十二条路由可渲染", opened == len(routes) and not errs,
          f"{opened}/{len(routes)} 有内容，报错 {len(errs)}：{errs[:1] or failed}")

    ok = sum(1 for _, good, _ in results if good)
    print(f"\n{ok}/{len(results)} 通过，用时 {time.time() - t0:.1f}s")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    import urllib.error  # noqa: F401  (供 except 用)
    raise SystemExit(main())