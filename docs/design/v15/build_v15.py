#!/usr/bin/env python3
"""从 v13/demo/app.html 生成给 Ardot 用的四个静态帧（照片内联、固定高度、预置路由）。"""
import base64, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent
SRC = ROOT.parent / "v13" / "demo" / "app.html"
IMG = ROOT.parent / "v13" / "demo" / "app-room.jpg"

TRAIN = """if (window.__PRESET === 'train') {
    go('train');
    $('#hudN').textContent = '2'; $('#ruleN').textContent = '2';
    $('#tCount').textContent = '07 / 30';
    $('#trailBar').style.width = '23%';
    cells9[4].classList.add('on');
  }"""

SETTLE = """if (window.__PRESET === 'settle') {
    $('#dateLab').textContent = '12.07';
    $('#sAcc').innerHTML = '80<small>%</small>';
    $('#sD').textContent = '2.48';
    $('#sRt').innerHTML = '412<small>ms</small>';
    $('#sRtSd').textContent = '86';
    $('#sN').textContent = '3';
    $('#cHit').textContent = '9'; $('#cMiss').textContent = '2';
    $('#cFa').textContent = '1';  $('#cCr').textContent = '18';
    $('#comp').innerHTML = '<i class="h" style="width:30%"></i><i class="m" style="width:6.7%"></i><i class="f" style="width:3.3%"></i><i class="r" style="width:60%"></i>';
    $('#hist').innerHTML = [0,0,1,3,5,6,4,1].map((v,k) =>
      `<i class="${v===6?'hot':''}" style="height:${Math.max(2, v/6*96)}px"></i>`).join('');
    $('#histMeta').textContent = 'n=20';
    $('#sLine').textContent = '稳，但没抬高';
    $('#sSub').textContent = 'n 停在 3。80% 是目标，不是成绩。';
    $('#sBadge').className = 'badge dim';
    $('#sBadge').textContent = '光档不动 · 未达阈值或已到顶';
    go('settle');
  }"""


def build(fname, route, preset, h):
    src = SRC.read_text(encoding="utf-8")
    b64 = base64.b64encode(IMG.read_bytes()).decode()
    src = src.replace('url("app-room.jpg")', f'url("data:image/jpeg;base64,{b64}")')
    html = src.replace('data-route="today" data-lv="2"', f'data-route="{route}" data-lv="2"', 1)
    html = html.replace('<section class="scr on" id="scr-today"', '<section class="scr" id="scr-today"')
    if route == "today":
        html = html.replace('<section class="scr" id="scr-today"', '<section class="scr on" id="scr-today"')
    else:
        html = html.replace(f'<section class="scr {route}" id="scr-{route}"',
                            f'<section class="scr {route} on" id="scr-{route}"')
    if route == "train":
        # 让 stage 先绘制，HUD/页脚文字压在上面（导入器按 DOM 顺序叠放，stage 若是满幅帧会盖住文字）
        m = re.search(r'    <div class="t-stage">.*?</div>\n    </div>\n', html, re.S)
        if m:
            blk = m.group(0)
            html = html.replace(blk, "", 1)
            sec = re.search(r'<section class="scr train[^"]*" id="scr-train"[^>]*>\n', html)
            if sec:
                i = sec.end()
                html = html[:i] + blk.replace("    <div", "    <div", 1) + html[i:]
    if preset:
        html = html.replace("})();\n</script>", preset + "\n})();\n</script>")
    # 主脚本之前先定义预置，保证 IIFE 内读得到
    script_at = html.rfind("<script>")
    html = html[:script_at] + f"<script>window.__PRESET = '{route}';</script>\n" + html[script_at:]
    html = html.replace("</head>",
        (f"<style>html,body{{height:{h}px!important;overflow:hidden}}"
         f".app{{height:{h}px!important}}"
         f"#scr-{route}{{opacity:1!important;transition:none!important;pointer-events:auto!important}}"
         f".train{{background:#F2ECDE!important;color:#171512!important}}"
         f"</style></head>"), 1)
    p = ROOT / fname
    p.write_text(html, encoding="utf-8")
    print(p.name, p.stat().st_size)


build("v15-today.html", "today", "", 900)
build("v15-train.html", "train", TRAIN, 900)
build("v15-settle.html", "settle", SETTLE, 900)
build("v15-mobile.html", "today", "", 844)
