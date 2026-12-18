# -*- coding: utf-8 -*-
"""按「文字体检 + VLM」实测修 P0；读入时统一 LF，写回 LF；每处替换 assert 命中。"""
import io
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(ROOT, "src", "pages")


def rd(fn):
    return io.open(os.path.join(P, fn), encoding="utf-8").read().replace("\r\n", "\n")


def wr(fn, s):
    io.open(os.path.join(P, fn), "w", encoding="utf-8", newline="\n").write(s)


def patch(fn, pairs):
    s = rd(fn)
    for old, new in pairs:
        if old not in s:
            raise SystemExit("MISS in %s: %r" % (fn, old[:80]))
        s = s.replace(old, new, 1)
    wr(fn, s)
    print("patched %-14s %d" % (fn, len(pairs)))


# 13-nback：竖排「一二三」被 rotate(180) 弄成倒字
s = rd("13-nback.html")
n = s.count("transform:rotate(180deg)")
s = s.replace("transform:rotate(180deg);", "")
wr("13-nback.html", s)
print("patched 13-nback      %d rotate(180) removed" % n)

# 11-train：三张牌整体旋转，卡里所有字都跟着歪 → 只留位移
patch("11-train.html", [
    (".card:nth-child(1){ transform:rotate(-1.15deg) translateY(6px); }",
     ".card:nth-child(1){ transform:translateY(6px); }"),
    (".card:nth-child(2){ transform:rotate(.55deg) translateY(-2px); }",
     ".card:nth-child(2){ transform:translateY(-2px); }"),
    (".card:nth-child(3){ transform:rotate(-.4deg) translateY(10px); }",
     ".card:nth-child(3){ transform:translateY(10px); }"),
])

# 04-evidence：印章居中骑缝压住左页「有据」→ 下移缩到 88px，只压缝不压字
patch("04-evidence.html", [
    ("  position:absolute; left:50%; top:50%; transform:translate(-50%,-50%) rotate(-4deg); z-index:6;\n  width:112px; height:112px;",
     "  position:absolute; left:50%; top:auto; bottom:150px; transform:translate(-50%,0) rotate(-4deg); z-index:6;\n  width:88px; height:88px;"),
])

# 03-trend：「回今天」按钮压住第一条批注 → 收宽度到批注列内
patch("03-trend.html", [(
    "  margin-top:34px; min-width:198px; height:52px; padding:0 26px;",
    "  margin-top:34px; min-width:198px; max-width:206px; height:52px; padding:0 26px; box-sizing:border-box;")])

# 07-mobile：主按钮被推到状态栏位置 → 固定它在内容流底部
patch("07-mobile.html", [(
    "  margin:18px 0 0; height:52px; border-radius:var(--r1);",
    "  margin:16px 0 0; height:56px; border-radius:var(--r1); flex:0 0 auto;")])

print("stage-1 done")
