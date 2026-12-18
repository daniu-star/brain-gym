# -*- coding: utf-8 -*-
"""冒烟：换挡训练屏能起会话、cue 与刺激按规则出现、按键不报错、退出不污染分数。"""
from __future__ import annotations

import json
import sys
import urllib.request

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8011"
API = "http://127.0.0.1:8000"
fails: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")
    if not ok:
        fails.append(name)


def today_index(anon: str):
    with urllib.request.urlopen(f"{API}/me/today?anon_key={anon}", timeout=10) as r:
        return json.loads(r.read().decode())["index"]


def main() -> int:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        errs: list[str] = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"{BASE}/index.html?debug=1", wait_until="load")
        pg.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=20000)
        anon = pg.evaluate("localStorage.getItem('resnap.anon')")
        before = today_index(anon)

        pg.evaluate("location.hash = '#/train/switch'")
        pg.wait_for_selector(".sw-stim", timeout=10000)
        check("换挡屏起会话", True)

        pg.wait_for_timeout(600)
        cue = pg.evaluate("() => document.querySelector('[data-node=\"66:182\"]')?.textContent")
        check("规则 cue 已渲染", cue in ("按颜色", "按形状"), str(cue))

        on = pg.evaluate("() => document.querySelector('.sw-stim')?.dataset.on")
        check("刺激已出现", on == "1", f"data-on={on}")

        pg.keyboard.press("f")
        pg.wait_for_timeout(2500)
        pg.keyboard.press("j")
        pg.wait_for_timeout(1200)

        fb = pg.evaluate("() => window.__resnap?.get().counters.trainingFeedbackEvents")
        check("零正反馈", fb == 0, f"trainingFeedbackEvents={fb}")

        pg.evaluate("() => { location.hash = '#/train'; }")
        pg.wait_for_timeout(800)
        after = today_index(anon)
        check("不污染分数", after == before, f"before={before} after={after}")
        check("无 JS 报错", not errs, "; ".join(errs[:3]))
        b.close()

    print("\n结果：" + ("全绿" if not fails else f"失败 {len(fails)} 项 → {fails}"))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())