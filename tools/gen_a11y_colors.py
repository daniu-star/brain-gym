"""为对比度不达标的文字生成「补偿色」，写到 apps/web/src/core/a11y-colors.js。

为什么在线下算、不在运行时算（试过，撤了）：
  运行时要等底图解码、要在每次重绘后重算，而 router.render() 会重建 DOM，
  补偿色要么闪一下、要么被覆盖；同一屏反复跑还会在已补偿的色上再补偿。

为什么采样要「渲染后再截图」，而不是直接读底图文件：
  底图只是背景的一层——屏幕还有遮罩、渐隐、缩放。早先直接读 bg/*.webp 采样，
  「依据」「更多」这些导航的字判定达标，而真实页面上不达标（门禁量到 3.5）。
  这里改成和 tools/gates/a11y.py 完全相同的做法：先把文字藏起来截一张，
  再在文字盒内取背景中位数。两个脚本因此永远同口径。

口径：
  - 底线 = 4.5（正文）/ 3.0（>=24px，或 >=18.66px 且 700 字重）。
  - 只挪明度：底亮就按比例压暗（保色相），底暗就朝白混（暖色不发灰）。
  - 目标多留 0.15 余量，避免插值/抗锯齿造成的边界抖动。
  - 达标的节点不写入（表里只有真正需要改的那些）。

用法：python tools/gen_a11y_colors.py
"""
from __future__ import annotations

import io
import json
import re
import sys

import numpy as np
from PIL import Image
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = "D:/健脑"
WEB_URL = "http://127.0.0.1:8011/index.html"
OUT = f"{ROOT}/apps/web/src/core/a11y-colors.js"
SHOT = "C:/tmp/v20/a11y_shot.png"

PAGES = ["/today", "/trend", "/evidence", "/ai", "/train", "/m"]
HIDE = "*,*::before,*::after{color:transparent!important;text-shadow:none!important;-webkit-text-fill-color:transparent!important}"
TARGET_BODY, TARGET_LARGE = 4.5, 3.0
MARGIN = 0.45  # 门禁实测比这里采样略低（导航有 hover 底衬），多留一档余量


def lin(v: float) -> float:
    v = v / 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def rel(rgb) -> float:
    r, g, b = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def cr(a, b) -> float:
    la, lb = rel(a), rel(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def parse(css: str):
    css = (css or "").strip()
    if css.startswith("rgb"):
        parts = css[css.index("(") + 1:css.index(")")].split(",")
        vals = [p.strip() for p in parts[:3]]
        out = []
        for v in vals:
            out.append(float(v[:-1]) * 2.55 if v.endswith("%") else float(v))
        return tuple(int(round(x)) for x in out)
    if css.startswith("#"):
        h = css[1:]
        if len(h) in (6, 8):
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return None


def solve(fg, bg, want):
    """只挪明度：返回满足 want 的颜色；做不到返回 None。"""
    if cr(fg, bg) >= want:
        return None
    base = rel(bg)
    darker = base < 0.18
    best = None
    for step in range(1, 101):
        t = step / 100.0
        if darker:  # 底暗 → 朝白混
            cand = tuple(int(round(c + (255 - c) * t)) for c in fg)
        else:       # 底亮 → 按比例压暗
            cand = tuple(max(0, int(round(c * (1 - t)))) for c in fg)
        if cr(cand, bg) >= want:
            best = cand
            break
    if best is None:  # 纯黑/纯白都够不着
        best = (0, 0, 0) if not darker else (255, 255, 255)
        if cr(best, bg) < want:
            return None
    return best


def main() -> int:
    table: dict[str, dict] = {}
    checked = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script("localStorage.setItem('resnap.consent','1')")
        page = ctx.new_page()
        for route in PAGES:
            # refstate=1：不套既有补偿色，量到的是设计稿原色，生成的表才是幂等的
            page.goto(f"{WEB_URL}?refstate=1#{route}", wait_until="load")
            page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=8000)
            page.wait_for_timeout(320)
            nodes = page.evaluate(
                """() => {
              const out = [];
              document.querySelectorAll('.tx[data-node]').forEach(el => {
                const r = el.getBoundingClientRect();
                if (r.width < 4 || r.height < 4) return;
                if (r.bottom < 0 || r.top > innerHeight) return;
                const cs = getComputedStyle(el);
                if (cs.visibility === 'hidden' || cs.display === 'none') return;
                const t = (el.textContent || '').trim();
                if (!t) return;
                out.push({id: el.dataset.node, x: r.left, y: r.top, w: r.width, h: r.height,
                          color: cs.color, fs: parseFloat(cs.fontSize), fw: parseInt(cs.fontWeight, 10) || 400});
              });
              return out;
            }"""
            )
            page.add_style_tag(content=HIDE)
            page.wait_for_timeout(120)
            dpr = page.evaluate("devicePixelRatio") or 1
            page.screenshot(path=SHOT)
            img = Image.open(SHOT).convert("RGB")
            if dpr != 1:
                img = img.resize((int(img.width / dpr), int(img.height / dpr)), Image.LANCZOS)
            arr = np.asarray(img)
            for n in nodes:
                x0 = max(0, int(round(n["x"])) + 2)
                y0 = max(0, int(round(n["y"])) + 2)
                x1 = min(arr.shape[1], int(round(n["x"] + n["w"])) - 2)
                y1 = min(arr.shape[0], int(round(n["y"] + n["h"])) - 2)
                if x1 - x0 < 3 or y1 - y0 < 3:
                    continue
                patch = arr[y0:y1, x0:x1].reshape(-1, 3)
                bg = tuple(int(v) for v in np.median(patch, axis=0))
                fg = parse(n["color"])
                if fg is None:
                    continue
                checked += 1
                large = n["fs"] >= 24 or (n["fs"] >= 18.66 and n["fw"] >= 700)
                want = (TARGET_LARGE if large else TARGET_BODY) + MARGIN
                cand = solve(fg, bg, want)
                if cand is None or cand == fg:
                    continue
                table[n["id"]] = {
                    "c": f"rgb({cand[0]}, {cand[1]}, {cand[2]})",
                    "was": f"rgb({fg[0]}, {fg[1]}, {fg[2]})",
                    "cr": round(cr(cand, bg), 2),
                }
            # 清掉 HIDE 样式，进下一页
            page.reload(wait_until="load")
        browser.close()

    def _hex(rgb_text: str) -> str:
        parts = [int(v) for v in re.findall(r"\d+", rgb_text)[:3]]
        return "#%02X%02X%02X" % tuple(parts)

    # 明细写 JSON（给人看：原色/新色/实测对比度），运行时只带十六进制，省一半体积
    report = Path(OUT).parent.parent.parent.parent / "docs" / "a11y-colors.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")
    compact = {k: _hex(v["c"]) for k, v in table.items()}

    src = (
        "// 由 tools/gen_a11y_colors.py 生成，请勿手改；逐条明细见 docs/a11y-colors.json。\n"
        "// 键是 layout.js / evidence-layout.js 里的节点 id，值是「为了达到 4.5 而调到的最浅色」。\n"
        "// 只动明度不动色相；?refstate=1（视觉回归）下不生效。\n"
        "export const A11Y_COLORS = "
        + json.dumps(compact, ensure_ascii=False, separators=(",", ":"))
        + ";\n\n"
        "export function a11yColor(id) {\n"
        "  return Object.prototype.hasOwnProperty.call(A11Y_COLORS, id) ? A11Y_COLORS[id] : null;\n"
        "}\n"
    )
    io.open(OUT, "w", encoding="utf-8").write(src)
    print(f"检查 {checked} 个节点，补偿 {len(table)} 个 → {OUT}（{len(src)} 字节）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
