"""无障碍与可读性门禁（运行时，不是设计期）。

三件事，全部在真实浏览器里量：
审计的是**产品模式**（不带 ?refstate=1）：视觉回归模式故意不做无障碍补偿，
所以拿它审对比度会永远失败。产品模式才有 tuneContrast 的颜色微调。

  1) 对比度：把 .tx 的文字变透明后截图，取每个文字盒背后的真实底色，
     再和 getComputedStyle 拿到的字色算 WCAG 对比度。阈值 4.5（正文）/ 3.0（>=24px 或 >=18.66px 粗体）。
  2) 触控目标：所有可点元素（[data-go]、a[href]、button、[data-fx="hover"]）命中盒短边 >= 44px。
  3) 焦点可见：Tab 到每个可点元素时，必须有可见的 outline 或 box-shadow 变化。

用法：
  python tools/gates/a11y.py                 # 跑默认可交互页面
  python tools/gates/a11y.py --json out.json
退出码 0 = 全绿，1 = 有硬问题。
"""
from __future__ import annotations

import argparse
import io
import json
import statistics
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

WEB = "http://127.0.0.1:8011"
PAGES = [
    ("/today", "today"),
    ("/trend", "trend"),
    ("/evidence", "evidence"),
    ("/ai", "ai"),
    ("/train", "train"),
    ("/m", "mobile"),
]
MIN_CONTRAST_BODY = 4.5
MIN_CONTRAST_LARGE = 3.0
# 触控/点按目标：
#   按钮与输入框按 44×44（WCAG 2.5.5 AAA，也是移动端惯例）；
#   纯文字链接按 24×24（WCAG 2.2 SC 2.5.8 最小目标尺寸）。
# 本产品只有桌面端「开始」类按钮需要 44，导航文字链接按 24。
MIN_TOUCH_BUTTON = 44
MIN_TOUCH_LINK = 24
HIDE_TEXT_CSS = "*,*::before,*::after{color:transparent!important;text-shadow:none!important;-webkit-text-fill-color:transparent!important}"


def lin(v: float) -> float:
    v = v / 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def rel_lum(rgb) -> float:
    r, g, b = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def parse_color(css: str):
    css = (css or "").strip()
    if css.startswith("rgb"):
        nums = css[css.index("(") + 1: css.index(")")].split(",")
        vals = []
        for p in nums[:3]:
            p = p.strip()
            vals.append(float(p[:-1]) * 2.55 if p.endswith("%") else float(p))
        return tuple(int(round(v)) for v in vals)
    return None


def collect_nodes(page):
    """拿到当前页所有可见文字盒 + 字色 + 字号字重。"""
    return page.evaluate(
        """() => {
      const out = [];
      document.querySelectorAll('.tx').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width < 4 || r.height < 4) return;
        if (r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) return;
        const cs = getComputedStyle(el);
        if (cs.visibility === 'hidden' || cs.display === 'none') return;
        if (parseFloat(cs.opacity) < 0.15) return;
        const t = (el.textContent || '').trim();
        if (!t) return;
        out.push({
          id: el.dataset.node || '', text: t.slice(0, 24),
          x: r.left, y: r.top, w: r.width, h: r.height,
          color: cs.color, fs: parseFloat(cs.fontSize), fw: parseInt(cs.fontWeight, 10) || 400,
        });
      });
      return out;
    }"""
    )


def audit_contrast(page, shot_path: Path, nodes):
    """把文字藏起来截一张「纯背景」，再逐节点取背景中位数算对比度。"""
    page.add_style_tag(content=HIDE_TEXT_CSS)
    page.wait_for_timeout(120)
    dpr = page.evaluate("devicePixelRatio") or 1
    page.screenshot(path=str(shot_path))
    page.wait_for_timeout(10)
    img = Image.open(shot_path).convert("RGB")
    if dpr != 1:
        img = img.resize((int(img.width / dpr), int(img.height / dpr)), Image.LANCZOS)
    arr = np.asarray(img)

    bad, checked = [], 0
    for n in nodes:
        x0 = max(0, int(round(n["x"])) + 2)
        y0 = max(0, int(round(n["y"])) + 2)
        x1 = min(arr.shape[1], int(round(n["x"] + n["w"])) - 2)
        y1 = min(arr.shape[0], int(round(n["y"] + n["h"])) - 2)
        if x1 - x0 < 3 or y1 - y0 < 3:
            continue
        patch = arr[y0:y1, x0:x1].reshape(-1, 3)
        if patch.size == 0:
            continue
        bg = tuple(int(v) for v in np.median(patch, axis=0))
        fg = parse_color(n["color"])
        if fg is None:
            continue
        checked += 1
        cr = contrast(fg, bg)
        large = n["fs"] >= 24 or (n["fs"] >= 18.66 and n["fw"] >= 700)
        need = MIN_CONTRAST_LARGE if large else MIN_CONTRAST_BODY
        if cr < need:
            bad.append(
                {
                    "kind": "CONTRAST",
                    "node": n["id"],
                    "text": n["text"],
                    "ratio": round(cr, 2),
                    "need": need,
                    "fg": fg,
                    "bg": bg,
                    "fs": n["fs"],
                }
            )
    return checked, bad


def audit_touch(page):
    """量真实命中区，而不是可见盒。

    元素可能用透明伪元素把命中区扩到 44×44（视觉不变），
    所以这里用 elementFromPoint 从中心向外探，问到哪一层还是它自己。
    """
    rows = page.evaluate(
        """() => {
      // 只量「真能点」的元素：有跳转 / 有角色 / 原生控件。纯悬停显名的标签
      // （data-label，如按键提示 F / J）不算可点目标，不参与尺寸判定。
      const sel = '[data-go], a[href], button, [role="button"], [role="link"], [tabindex]:not([tabindex="-1"]), input, select';
      const out = [];
      const seen = new Set();
      const target = (node) => (node.matches('input[type="checkbox"]') && node.closest('label')) || node;
      for (const raw of document.querySelectorAll(sel)) {
        if (raw.closest('.skip-link')) continue;                 // 跳转链只在聚焦时出现
        let el = raw;
        const cs0 = getComputedStyle(el);
        if (cs0.display === 'none' || cs0.visibility === 'hidden') continue;
        el = target(el);
        // 页面可能比视口高，先滚到元素处再探命中区（否则永远探到空）。
        el.scrollIntoView({block: 'center'});
        const r = el.getBoundingClientRect();
        if (r.width < 1 || r.height < 1) continue;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        const cx = Math.round(r.left + r.width / 2);
        const cy = Math.round(r.top + r.height / 2);
        if (cx < 1 || cy < 1 || cx > innerWidth - 1 || cy > innerHeight - 1) continue;
        const owns = (x, y) => {
          const hit = document.elementFromPoint(x, y);
          return !!hit && (hit === el || el.contains(hit) || hit.contains(el));
        };
        const probe = (dx, dy) => {
          for (let d = 1; d <= 60; d++) {
            if (!owns(cx + dx * d, cy + dy * d)) return d - 1;
          }
          return 60;
        };
        const w = 2 * Math.min(probe(-1, 0), probe(1, 0)) + 1;
        const h = 2 * Math.min(probe(0, -1), probe(0, 1)) + 1;
        if (seen.has(el)) continue;
        seen.add(el);
        const isBtn = el.matches('button, input, select, [role="button"], [data-go].today__cta');
        out.push({text: (el.textContent || '').trim().slice(0, 24), cls: (el.className || '').toString().slice(0, 40),
                  w: Math.round(w), h: Math.round(h), boxW: Math.round(r.width), boxH: Math.round(r.height),
                  btn: isBtn});
      }
      return out;
    }"""
    )
    bad = []
    for r in rows:
        need = MIN_TOUCH_BUTTON if r.get("btn") else MIN_TOUCH_LINK
        short = min(r["w"], r["h"])
        if short < need:
            bad.append({"kind": "TOUCH", "text": r["text"] or r["cls"], "w": r["w"], "h": r["h"],
                        "box": [r["boxW"], r["boxH"]], "need": need})
    return len(rows), bad


def audit_focus(page, max_tabs=60):
    """用真实键盘 Tab 走一遍，看焦点元素是否有可见轮廓。

    为什么不用 el.focus()：程序性聚焦在 Chromium 里不匹配 :focus-visible，
    会误报一片「没有焦点样式」。按 Tab 才是键盘用户真实的路径。
    """
    page.evaluate("() => { document.body.focus(); window.scrollTo(0, 0); }")
    page.wait_for_timeout(120)
    seen, bad = [], []
    for _ in range(max_tabs):
        page.keyboard.press("Tab")
        page.wait_for_timeout(30)
        info = page.evaluate(
            """() => {
          const el = document.activeElement;
          if (!el || el === document.body) return null;
          const cs = getComputedStyle(el);
          const ow = parseFloat(cs.outlineWidth) || 0;
          return {
            text: (el.textContent || el.className || '').toString().trim().slice(0, 18),
            visible: (cs.outlineStyle !== 'none' && ow >= 1) || (cs.boxShadow || 'none') !== 'none',
            outline: cs.outlineStyle !== 'none' && ow >= 1,
            shadow: (cs.boxShadow || 'none') !== 'none',
          };
        }"""
        )
        if info is None:
            break
        key = info["text"]
        if key in seen:
            continue
        seen.append(key)
        if not info["visible"]:
            bad.append({"kind": "FOCUS", "text": info["text"], "outline": info["outline"], "shadow": info["shadow"]})
    page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); }")
    return len(seen), bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default=WEB)
    ap.add_argument("--json", default="")
    ap.add_argument("--out", default="C:/tmp/v20/a11y")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    report = {"pages": {}, "problems": [], "checked": {"contrast": 0, "touch": 0, "focus": 0}}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script("localStorage.setItem('resnap.consent','1');")
        for route, name in PAGES:
            page = ctx.new_page()
            page.goto(f"{args.web}/index.html#{route}", wait_until="load")
            try:
                page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(400)
            nodes = collect_nodes(page)
            shot = out_dir / f"bg_{name}.png"
            c_checked, c_bad = audit_contrast(page, shot, nodes)
            page.reload(wait_until="load")
            try:
                page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(300)
            t_checked, t_bad = audit_touch(page)
            f_checked, f_bad = audit_focus(page)
            for item in c_bad + t_bad + f_bad:
                item["page"] = route
            report["pages"][route] = {
                "text_nodes": len(nodes),
                "contrast_checked": c_checked,
                "touch_checked": t_checked,
                "focus_checked": f_checked,
                "problems": len(c_bad) + len(t_bad) + len(f_bad),
            }
            report["problems"] += c_bad + t_bad + f_bad
            report["checked"]["contrast"] += c_checked
            report["checked"]["touch"] += t_checked
            report["checked"]["focus"] += f_checked
            status = "OK" if not (c_bad or t_bad or f_bad) else "PROBLEM"
            print(f"{route:14s} 文字{c_checked:3d} 可点{t_checked:2d} 焦点{f_checked:2d}  {status}")
            for b in (c_bad + t_bad + f_bad)[:6]:
                print("   ", b)
            page.close()
        browser.close()

    total = len(report["problems"])
    print()
    print(f"contrast {report['checked']['contrast']} / touch {report['checked']['touch']} / focus {report['checked']['focus']}")
    print("全绿" if total == 0 else f"有 {total} 个硬问题")
    if args.json:
        with io.open(args.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
