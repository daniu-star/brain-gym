# -*- coding: utf-8 -*-
"""字体子集化：只保留页面上真正用到的字。

IBM Plex Mono 只用于数字与拉丁短标（`57`、`P.01`、`W42`、`+6.4`），
完整拉丁子集每个字重 15KB，三个字重 45KB —— 首屏预算里这是最大的一笔浪费。
按实际字符集裁一遍，通常能降到 3–4KB/字重。

用法：`python tools/subset_fonts.py`（改过文案后要重跑）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "apps" / "web" / "assets" / "fonts"
CORE = ROOT / "apps" / "web" / "src" / "core"


def used_chars() -> str:
    chars: set[str] = set()
    for name in ("layout.js", "evidence-layout.js"):
        p = CORE / name
        if not p.exists():
            continue
        raw = p.read_text(encoding="utf-8")
        chars |= set(re.findall(r'"t"\s*:\s*"((?:[^"\\]|\\.)*)"', raw) and
                     [c for t in re.findall(r'"t"\s*:\s*"((?:[^"\\]|\\.)*)"', raw)
                      for c in t])
    # 等宽字体只用来排数字与几个拉丁短标（57 / P.01 / W42 / +6.4 / RESNAP），
    # 所以只补「数字 + 需要标点」，不补整套 ASCII —— 那会把文件撑大一倍。
    extra = " 0123456789+-./:%·—–…×→←"
    return "".join(sorted(chars | set(extra)))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        from fontTools import subset
    except ImportError:
        print("没有 fontTools，跳过（pip install fonttools brotli）")
        return 0

    text = used_chars()
    print(f"字符集 {len(text)} 个：{text[:40]}…")
    total_before = total_after = 0
    for src in sorted(SRC.glob("plex-mono-*.woff2")):
        before = src.stat().st_size
        total_before += before
        out = src.with_name(src.stem + "-sub.woff2")
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.desubroutinize = True
        opts.layout_features = ["*"]
        opts.notdef_outline = True
        font = subset.load_font(str(src), opts)
        subsetter = subset.Subsetter(options=opts)
        subsetter.populate(text=text)
        subsetter.subset(font)
        subset.save_font(font, str(out), opts)
        after = out.stat().st_size
        total_after += after
        print(f"  {src.name}: {before/1024:.1f}KB → {after/1024:.1f}KB")
        # 不覆盖原件：浏览器/开发服务器可能正持有句柄（Windows 会报 WinError 5）。
        # 生成 -sub.woff2，由 fonts.css 引用；原件保留作备份。
        if src.exists() and "-sub" not in src.name:
            pass
    print(f"合计 {total_before/1024:.1f}KB → {total_after/1024:.1f}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())