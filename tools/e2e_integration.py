# -*- coding: utf-8 -*-
"""联调（front ↔ back integration）：一条链路走完「空 → 测量 → 读数 → 各页 → 数据权 → 训练不污染 → 断网降级」。

和别的测试的分工：
  - smoke_all.py   看接口与路由「在不在」
  - e2e_assess.py  看测量运行时「跑不跑得完」
  - 本文件         看**页面上的数字是不是真的来自接口**，以及接口异常时页面是不是还站得住

判据全部是「页面上看到的 == 接口返回的」，不是「接口 200 就算过」。
用法：python tools/e2e_integration.py [--base http://127.0.0.1:8011] [--api http://127.0.0.1:8000]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

# Windows 控制台是 GBK，打印 ⊂ 这类符号会炸；统一按 UTF-8 输出。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

FAILS: list[str] = []
ERRORS: list[str] = []
DEGRADE_MARK: int | None = None


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")
    if not ok:
        FAILS.append(name)


def http(method: str, url: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def node_text(page, node_id: str) -> str:
    return page.evaluate(
        "(id) => { const n = document.querySelector(`[data-node=\"${id}\"]`);"
        " return n ? n.textContent.trim() : null; }", node_id) or ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8011")
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    args = ap.parse_args()

    anon = f"int-{int(time.time())}-{time.time_ns() % 10_000}"
    print(f"联调身份：{anon}\n")

    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ---------------------------------------------------------- 1 干净身份：空态
        print("1) 空态：还没测过")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script(f"localStorage.setItem('resnap.anon', '{anon}');"
                           "localStorage.setItem('resnap.consent','1');")
        page = ctx.new_page()
        page.on("console", lambda m: ERRORS.append(f"console.{m.type}: {m.text}")
                if m.type == "error" else None)
        page.on("pageerror", lambda e: ERRORS.append(f"pageerror: {e}"))

        page.goto(f"{args.base}/index.html#/today", wait_until="load")
        page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=20000)
        page.wait_for_timeout(900)
        big = node_text(page, "66:36")
        check("今天页大数字是空态", big in ("—", "-"), f"看到「{big}」")

        st, today0 = http("GET", f"{args.api}/me/today?anon_key={anon}")
        check("接口 today 也是空态", st == 200 and today0.get("index") is None,
              json.dumps({k: today0.get(k) for k in ("index", "status")}, ensure_ascii=False))

        # ---------------------------------------------------------- 2 真跑一次测量
        print("\n2) 测量：浏览器里跑完 ?fast=1 的 n-back，再回到今天页")
        page.goto(f"{args.base}/index.html?fast=1#/assess", wait_until="load")
        page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=20000)
        page.wait_for_timeout(1200)
        page.wait_for_function(
            "() => { const s = document.querySelector('.stim');"
            " return s && getComputedStyle(s).opacity === '1'; }", timeout=8000)
        for _ in range(14):
            page.keyboard.press("Space")
            page.wait_for_timeout(1120)
        page.wait_for_function("location.hash.startsWith('#/result/')", timeout=45000)
        sid = page.evaluate("location.hash.split('/').pop()")
        page.wait_for_timeout(900)

        page_idx = node_text(page, "66:272")
        anon_page = page.evaluate("localStorage.getItem('resnap.anon')")
        st, res = http("GET", f"{args.api}/sessions/{sid}/result?anon_key={anon_page}")
        check("结算页数字 == 接口结算", page_idx.isdigit() and str(res.get("index")) == page_idx,
              f"页面 {page_idx} / 接口 {res.get('index')} · 质量 {res.get('quality')}")
        ctx.close()

        # ---------------------------------------------------------- 3 各页读数与接口一致
        print("\n3) 各页读数：今天 / 趋势 / 依据 / 解读 / 报告")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script(f"localStorage.setItem('resnap.anon', '{anon}');"
                           "localStorage.setItem('resnap.consent','1');")
        page = ctx.new_page()
        page.on("console", lambda m: ERRORS.append(f"console.{m.type}: {m.text}")
                if m.type == "error" else None)
        page.on("pageerror", lambda e: ERRORS.append(f"pageerror: {e}"))

        page.goto(f"{args.base}/index.html#/today", wait_until="load")
        page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=20000)
        page.wait_for_timeout(1000)
        st, today1 = http("GET", f"{args.api}/me/today?anon_key={anon}")
        page_idx = node_text(page, "66:36")
        page_st = node_text(page, "66:37")
        check("今天页余额 == 接口", page_idx == str(today1.get("index")),
              f"页面 {page_idx} / 接口 {today1.get('index')}")
        check("今天页状态词 == 接口", page_st == str(today1.get("status")),
              f"页面「{page_st}」/ 接口「{today1.get('status')}」")

        page.evaluate("location.hash = '#/trend'")
        page.wait_for_timeout(1300)
        st, tr = http("GET", f"{args.api}/me/trend?range=30&anon_key={anon}")
        page_head = node_text(page, "66:78")
        check("趋势页「N 次测量」== 接口点数", str(len(tr.get("points") or [])) in page_head,
              f"页面「{page_head}」/ 接口 {len(tr.get('points') or [])} 点")

        page.evaluate("location.hash = '#/evidence'")
        page.wait_for_timeout(1600)
        st, claims = http("GET", f"{args.api}/evidence/claims")
        n_stmt = page.evaluate("() => document.querySelectorAll('.evidence__stmt[data-claim]').length")
        check("依据页条目数 == 接口台账", n_stmt == len(claims.get("items") or []),
              f"页面 {n_stmt} 条 / 接口 {len(claims.get('items') or [])} 条")

        page.evaluate("location.hash = '#/ai'")
        page.wait_for_timeout(2200)
        ai_text = node_text(page, "66:172")
        st, facts = http("POST", f"{args.api}/me/ai/facts", {"anon_key": anon, "role": "explainer"})
        facts = facts.get("facts") or facts
        allow = {str(x) for x in (facts.get("allowed_numbers") or [])}
        nums = {w for w in ai_text.replace("，", " ").replace("。", " ").split() if w.isdigit()}
        check("解读页句子非空且数字都在白名单里", bool(ai_text) and nums <= allow,
              f"句子「{ai_text[:28]}…」数字 {sorted(nums)} ⊆ {sorted(allow)}")

        # 「报告页」与「设置页」已按「严格照原型」删除（原型里没有这两屏），
        # 这两项能力只剩接口，所以只验接口，不再验页面。
        st, dump = http("POST", f"{args.api}/me/export", {"anon_key": anon})
        check("导出包含这次会话与试次",
              st == 200 and len(dump.get("sessions") or []) >= 1 and len(dump.get("trials") or []) >= 12,
              f"{len(dump.get('sessions') or [])} 会话 / {len(dump.get('trials') or [])} 试次")
        ctx.close()

        # ---------------------------------------------------------- 4 分享卡：服务端建卡，接口能取回
        print("\n4) 分享卡：服务端建卡，按 slug 取回")
        st, card = http("POST", f"{args.api}/share/cards",
                        {"anon_key": anon, "index": today1.get("index"),
                         "status": today1.get("status"), "date": "12.13"})
        check("建卡成功且返回 slug", st == 200 and bool(card.get("slug")), card.get("slug", ""))
        st2, got = http("GET", f"{args.api}/share/{card.get('slug')}")
        check("按 slug 取回的余额 == 建卡时的余额",
              st2 == 200 and got.get("index") == today1.get("index"),
              f"卡 {got.get('index')} / 建卡 {today1.get('index')}")

        # ---------------------------------------------------------- 5 数据权：导出 + 删除（接口层）
        print("\n5) 数据权：导出、删除")
        st, me_after = http("DELETE", f"{args.api}/me?anon_key={anon}")
        check("删除成功", st == 200 and me_after.get("ok") is True, str(st))
        st, after_del = http("GET", f"{args.api}/me?anon_key={anon}")
        check("删除后接口查不到这个身份的历史", after_del.get("last_session_at") is None,
              str(after_del.get("last_session_at")))

        # ---------------------------------------------------------- 6 训练不污染分数
        print("\n6) 训练不写分数：建 kind=train 会话跑完，测分数前后不变")
        anon2 = anon + "-t"
        http("POST", f"{args.api}/auth/anon", {"anon_key": anon2})
        st, s1 = http("POST", f"{args.api}/sessions",
                      {"anon_key": anon2, "mod": "nback", "fast": True, "kind": "measure"})
        sid1 = s1.get("session_id") or s1.get("id")
        rows = [{"block_index": i // 12, "trial_index": i % 12, "is_target": False,
                 "response": 0, "rt_ms": 500 + i, "correct": False, "gap_ms": 5} for i in range(12)]
        http("POST", f"{args.api}/sessions/{sid1}/trials?anon_key={anon2}", {"trials": rows})
        http("POST", f"{args.api}/sessions/{sid1}/complete?anon_key={anon2}")
        _, before = http("GET", f"{args.api}/me/today?anon_key={anon2}")

        st, s2 = http("POST", f"{args.api}/sessions",
                      {"anon_key": anon2, "mod": "flanker", "fast": True, "kind": "train"})
        rows2 = [{"block_index": 0, "trial_index": i, "is_target": i % 2 == 0,
                  "response": 1, "rt_ms": 480, "correct": True, "gap_ms": 3} for i in range(12)]
        sid2 = s2.get("session_id") or s2.get("id")
        http("POST", f"{args.api}/sessions/{sid2}/trials?anon_key={anon2}", {"trials": rows2})
        http("POST", f"{args.api}/sessions/{sid2}/complete?anon_key={anon2}")
        _, after = http("GET", f"{args.api}/me/today?anon_key={anon2}")
        check("训练前后分数一致", before.get("index") == after.get("index"),
              f"{before.get('index')} → {after.get('index')}")
        _, tr2 = http("GET", f"{args.api}/me/trend?range=30&anon_key={anon2}")
        check("趋势里没有训练会话", len(tr2.get("points") or []) == 1,
              f"{len(tr2.get('points') or [])} 点")

        # ---------------------------------------------------------- 7 断网降级
        print("\n7) 断网降级：接口全挂时页面还站得住")
        global DEGRADE_MARK
        DEGRADE_MARK = len(ERRORS)   # 这一段的网络报错是「故意造成的」，不算缺陷
        ctx3 = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx3.add_init_script("localStorage.setItem('resnap.consent','1');")
        page3 = ctx3.new_page()
        # 前端直接打 API 源（127.0.0.1:8000），不是打同源 /api/，所以这里要拦 API 源
        page3.route("http://127.0.0.1:8000/**", lambda r: r.abort())
        page3.goto(f"{args.base}/index.html#/today", wait_until="load")
        page3.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=20000)
        page3.wait_for_timeout(1200)
        txt_len = page3.evaluate("() => document.body.innerText.replace(/\\s+/g, '').length")
        demo = node_text(page3, "66:36")
        check("接口不可用时页面仍有内容", txt_len > 60 and demo != "",
              f"正文 {txt_len} 字，余额位显示「{demo}」")
        ctx3.close()
        browser.close()

    # ---------------------------------------------------------- 8 全局
    print("\n8) 全局")
    # 断网降级那一段的报错是故意造的，不参与判定
    upto = ERRORS if DEGRADE_MARK is None else ERRORS[:DEGRADE_MARK]
    # 网络层噪声不算「JS 报错」：取数失败由各步的数值断言兜底（值必须等、不能是演示值）。
    # 这里只严判真正的 JS 异常与非网络 console.error。
    NOISE = ("favicon", "share/cards", "blocked by CORS policy",
             "net::ERR_FAILED", "Failed to load resource", "net::ERR_ABORTED")
    real_errs = [e for e in upto if not any(t in e for t in NOISE)]
    if real_errs:
        print("    真实报错明细：")
        for e in real_errs[:5]:
            print("      -", e[:160])
    check("无 JS 报错", not real_errs, "; ".join(real_errs[:3]))

    print("\n" + ("联调全绿" if not FAILS else f"失败 {len(FAILS)} 项 → {FAILS}"))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())