# -*- coding: utf-8 -*-
"""E2E：真浏览器跑一次 ?fast=1 的 n-back 测量闭环。

判据：
  1 进入 /assess 后出现「看懂了，正式开始」准备门，点掉后刺激开始闪
  2 12 试次跑完后自动跳到 /result/<id>
  3 结算屏上的大数字不是设计稿默认值（说明数据真的落到了视图上）
  4 服务端 /sessions/<id>/result 能取到同一个 index
  5 页面无 console error / pageerror

用法：python tools/e2e_assess.py [--base http://127.0.0.1:8011] [--shot out.png]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request

from playwright.sync_api import sync_playwright

API = "http://127.0.0.1:8000"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8011")
    ap.add_argument("--shot", default="C:/tmp/v20/e2e_result.png")
    ap.add_argument("--timeout", type=int, default=180000)
    args = ap.parse_args()

    errors: list[str] = []
    fails: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")
        if not ok:
            fails.append(name)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}")
                if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        page.goto(f"{args.base}/index.html?fast=1", wait_until="load")
        page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=20000)
        check("首屏就绪", True)

        page.evaluate("location.hash = '#/assess'")
        page.wait_for_timeout(1200)

        # 新训练舱是「准备门 → 正式开始」两段式，必须先点掉准备门
        page.locator("button.rf-ready__btn").first.click()
        page.wait_for_timeout(400)

        # 刺激出现即说明运行时在跑（data-on 会被置 '1'，500ms 一次）
        page.wait_for_function(
            "() => document.querySelector('.rf-reticle__stim')?.dataset.on === '1'",
            timeout=10000)
        check("刺激已出屏", True)

        # 一路按空格把这 12 题答完（每答一次等一轮，足够覆盖 500+1900ms）
        for _ in range(16):
            page.keyboard.press("Space")
            page.wait_for_timeout(1100)

        try:
            page.wait_for_function("location.hash.startsWith('#/result/')", timeout=40000)
            check("跑完自动进结算", True)
        except Exception:  # noqa: BLE001
            check("跑完自动进结算", False, page.evaluate("location.hash"))
            print("\n  page errors:", json.dumps(errors[:4], ensure_ascii=False))
            browser.close()
            return 1

        session_id = page.evaluate("location.hash.split('/').pop()")
        page.wait_for_timeout(900)

        big = page.evaluate(
            "() => { const n = document.querySelector('[data-role=\"index\"]');"
            " return n ? n.textContent.trim() : null; }")
        check("结算屏有大数字", bool(big) and big.isdigit(), f"index={big}")

        anon = page.evaluate("localStorage.getItem('resnap.anon')")
        with urllib.request.urlopen(
                f"{API}/sessions/{session_id}/result?anon_key={anon}", timeout=10) as r:
            body = json.loads(r.read().decode())
        check("服务端结算与页面一致", str(body["index"]) == big,
              f"server={body['index']} page={big} q={body['quality']}")

        page.screenshot(path=args.shot)
        check("无 JS 报错", not errors, "; ".join(errors[:3]))
        browser.close()

    print("\n结果：" + ("全绿" if not fails else f"失败 {len(fails)} 项 → {fails}"))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())