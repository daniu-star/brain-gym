# -*- coding: utf-8 -*-
"""E2E：训练台一条链路 —— 从 11-train 点卡进 Flanker 训练，跑完 24 题回到训练台。

另外断言两条产品红线：
  A 训练会话不进任何指标：跑完训练后 /me/today 的 index 与跑前完全一致；
  B 训练屏零正反馈：跑的过程中没有出现过 0–100 的数字结算、没有倒计时。

用法：python tools/e2e_train.py [--base http://127.0.0.1:8011]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request

from playwright.sync_api import sync_playwright

API = "http://127.0.0.1:8000"


def today_index(anon: str) -> object:
    with urllib.request.urlopen(f"{API}/me/today?anon_key={anon}", timeout=10) as r:
        return json.loads(r.read().decode())["index"]


def trend_points(anon: str) -> int:
    with urllib.request.urlopen(f"{API}/me/trend?anon_key={anon}&days=7", timeout=10) as r:
        return len(json.loads(r.read().decode()).get("points") or [])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8011")
    ap.add_argument("--shot", default="C:/tmp/v20/e2e_train.png")
    args = ap.parse_args()
    fails: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")
        if not ok:
            fails.append(name)

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        errs: list[str] = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        pg.goto(f"{args.base}/index.html?debug=1", wait_until="load")
        pg.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=20000)
        anon = pg.evaluate("localStorage.getItem('resnap.anon')")
        before = today_index(anon)
        check("训练前读取基线", True, f"index={before}")

        pg.evaluate("location.hash = '#/train'")
        pg.wait_for_timeout(700)
        cards = pg.evaluate("() => [...document.querySelectorAll('[data-go]')].map(e => e.dataset.go)")
        check("训练台卡片已接线", "/train/flanker" in cards, str(cards))

        pg.evaluate("location.hash = '#/train/flanker'")
        pg.wait_for_timeout(1200)
        # 新训练舱：先点掉准备门
        pg.locator("button.rf-ready__btn").first.click()
        pg.wait_for_timeout(600)
        arrows = pg.evaluate("() => document.querySelectorAll('.rf-arrow').length")
        check("Flanker 屏就绪", arrows >= 5, f"箭头条目 {arrows}")

        # 24 试次 × (420 + 420) ≈ 20s；按 F 一路答完
        for _ in range(26):
            pg.keyboard.press("f")
            pg.wait_for_timeout(900)
        pg.wait_for_timeout(1500)

        # 新版是「收束页 + 回练习台链接」，不自动跳；点它再断言路由
        closure = pg.evaluate(
            "() => !!document.querySelector('.rf-ready')"
            " && /练习完成|不计入每日读数/.test(document.querySelector('.rf-ready').textContent)")
        check("跑完出现收束页", closure)
        if pg.locator("a.rf-ready__btn").count():
            pg.locator("a.rf-ready__btn").first.click()
            pg.wait_for_timeout(800)

        check("跑完回到训练台", pg.evaluate("location.hash") == "#/train",
              pg.evaluate("location.hash"))

        after = today_index(anon)
        check("训练不改分数（红线 A）", after == before, f"before={before} after={after}")

        fb = pg.evaluate("() => window.__resnap?.get().counters.trainingFeedbackEvents")
        check("训练零正反馈（红线 B）", fb == 0, f"trainingFeedbackEvents={fb}")

        trend = trend_points(anon)
        check("训练不进趋势（红线 C）", trend == 0, f"trend 点数={trend}")

        pg.screenshot(path=args.shot)
        check("无 JS 报错", not errs, "; ".join(errs[:3]))
        b.close()

    print("\n结果：" + ("全绿" if not fails else f"失败 {len(fails)} 项 → {fails}"))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())