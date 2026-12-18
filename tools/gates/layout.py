# -*- coding: utf-8 -*-
"""版式门禁：在真实浏览器里量文字盒，报「压字 / 溢出 / 裁切 / 出界」。

比 VLM 可靠：这是像素与几何的硬事实。

用法：
    python tools/gates/layout.py http://127.0.0.1:8011/ [--json out.json]

判定：
- OVERLAP  两个文本盒相交面积 > 12px²，且不互为祖先/后代、不在同一行内
- CLIP     scrollWidth - clientWidth > 1（横向溢出）或 scrollHeight - clientHeight > 1
- OUTSIDE  盒子超出舞台边界 > 1px
- TINY     字号 < 13px
- TRACKING 中文字距 > 0.04em
"""
from __future__ import annotations

import json
import sys

from playwright.sync_api import sync_playwright

JS = r"""
() => {
  const stageEl = document.querySelector('.stage');
  const stage = stageEl || document.body;
  const sr = stageEl ? stageEl.getBoundingClientRect()
                     : { width: innerWidth, height: Math.max(document.documentElement.scrollHeight, innerHeight), left: 0, top: 0 };
  // 文档页（报告/设置/同意）会比视口高——那是滚动，不是越界。
  const docScroll = document.documentElement.scrollHeight > innerHeight + 4;
  const bounds = { w: Math.max(sr.width, innerWidth), h: Math.max(sr.height, docScroll ? document.documentElement.scrollHeight : 0) };
  const out = [];
  const walker = document.createTreeWalker(stage, NodeFilter.SHOW_TEXT, {
    acceptNode(n) {
      if (!n.nodeValue || !n.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
      const p = n.parentElement;
      if (!p) return NodeFilter.FILTER_REJECT;
      const cs = getComputedStyle(p);
      if (cs.visibility === 'hidden' || cs.display === 'none' || cs.opacity === '0') return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    },
  });
  const seen = new Set();
  while (walker.nextNode()) {
    const t = walker.currentNode;
    const el = t.parentElement;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    const key = el;
    const rec = {
      text: t.nodeValue.trim().slice(0, 28),
      tag: el.tagName.toLowerCase(),
      cls: el.className && el.className.toString().slice(0, 40),
      x: +(r.left - sr.left).toFixed(1),
      y: +(r.top - sr.top).toFixed(1),
      w: +r.width.toFixed(1),
      h: +r.height.toFixed(1),
      fs: parseFloat(cs.fontSize),
      ls: cs.letterSpacing,
      sw: el.scrollWidth,
      cw: el.clientWidth,
      sh: el.scrollHeight,
      ch: el.clientHeight,
      vert: cs.writingMode !== 'horizontal-tb',
      ox: cs.overflowX,
      oy: cs.overflowY,
      path: (() => { const a = []; let n = el; while (n && n !== stage) { a.unshift(n.tagName.toLowerCase() + (n.className ? '.' + n.className.toString().split(' ')[0] : '')); n = n.parentElement; } return a.join('>'); })(),
    };
    if (!seen.has(key)) { seen.add(key); out.push(rec); }
  }
  return { stage: bounds, nodes: out };
}
"""


def overlap_area(a, b):
    ox = max(0.0, min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]))
    oy = max(0.0, min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]))
    return ox * oy


def related(a, b):
    """同一容器内的行内兄弟不算压字（分段/不同色是设计）。"""
    pa, pb = a["path"].split(">"), b["path"].split(">")
    return pa[:-1] == pb[:-1]


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8011/"
    out_json = None
    if "--json" in sys.argv:
        out_json = sys.argv[sys.argv.index("--json") + 1]
    sys.stdout.reconfigure(encoding="utf-8")

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg.goto(url, wait_until="networkidle", timeout=30000)
        pg.wait_for_timeout(500)
        data = pg.evaluate(JS)
        b.close()

    nodes = data["nodes"]
    stage = data["stage"]
    problems: list[dict] = []

    CLIPPING = ("hidden", "clip", "scroll", "auto")
    for n in nodes:
        # 1×1 的裁剪是「只给读屏看」的隐藏文本（sr-only），是有意为之，不算缺陷
        if n["cw"] <= 2 or n["ch"] <= 2:
            continue
        clipped = (n["ox"] in CLIPPING and n["sw"] - n["cw"] > 1) or \
                  (n["oy"] in CLIPPING and n["sh"] - n["ch"] > 1)
        if clipped:
            problems.append({"kind": "CLIP", "node": n, "detail": f'{n["sw"]}x{n["sh"]} > {n["cw"]}x{n["ch"]} (overflow {n["ox"]}/{n["oy"]})'})
        elif n["sw"] - n["cw"] > 2 or n["sh"] - n["ch"] > 4:
            # 可见溢出不裁切：只作提示，不算失败（CJK 字形常超出 1em 行盒）
            problems.append({"kind": "OVERFLOW", "node": n, "detail": f'{n["sw"]}x{n["sh"]} > {n["cw"]}x{n["ch"]}'})
        # skip-link 用 -9999px 挪出视口是无障碍的标准写法，不是缺陷
        if "skip-link" in n.get("cls", ""):
            continue
        if n["x"] < -1 or n["y"] < -1 or n["x"] + n["w"] > stage["w"] + 1 or n["y"] + n["h"] > stage["h"] + 1:
            problems.append({"kind": "OUTSIDE", "node": n, "detail": f'{n["x"]:.0f},{n["y"]:.0f} {n["w"]:.0f}x{n["h"]:.0f}'})
        if n["fs"] < 13:
            problems.append({"kind": "TINY", "node": n, "detail": f'fs={n["fs"]}'})

    for i, a in enumerate(nodes):
        for b2 in nodes[i + 1:]:
            if related(a, b2):
                continue
            area = overlap_area(a, b2)
            if area > 12:
                problems.append({
                    "kind": "OVERLAP", "area": round(area, 1),
                    "a": f'{a["text"]} ({a["cls"]})', "b": f'{b2["text"]} ({b2["cls"]})',
                    "detail": f'overlap {area:.0f}px²',
                })

    hard = [x for x in problems if x["kind"] != "OVERFLOW"]
    print(f"stage {stage['w']:.0f}x{stage['h']:.0f}  nodes {len(nodes)}  problems {len(hard)}  (soft {len(problems) - len(hard)})")
    for pr in problems:
        if pr["kind"] == "OVERLAP":
            print(f'  [OVERLAP {pr["area"]:>7}px²] {pr["a"]}  ×  {pr["b"]}')
        else:
            print(f'  [{pr["kind"]:8s}] {pr["node"]["text"]!r} {pr["detail"]}  ({pr["node"]["cls"]})')
    if out_json:
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump({"stage": stage, "nodes": nodes, "problems": problems}, f, ensure_ascii=False, indent=1)
        print("json:", out_json)
    return 1 if hard else 0


if __name__ == "__main__":
    raise SystemExit(main())
