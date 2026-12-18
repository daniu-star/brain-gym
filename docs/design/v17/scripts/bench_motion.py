# -*- coding: utf-8 -*-
"""六个动效的每帧开销实测（Chromium 1440x900，CPU 降速 x4 模拟中端笔电）。

方法：
  · 帧间隔 = 页面内 rAF 时间戳差；统计 中位/p95/超 16.7ms 帧比例
  · 主线程 = CDP Performance.getMetrics 的 TaskDuration / ScriptDuration /
    LayoutDuration / RecalcStyleDuration 增量，按秒归一
  · 长动画帧 = window PerformanceObserver('long-animation-frame')
每个场景的 CSS/JS 都照抄 docs/design/v16 与 docs/web 的真实写法，
只在“修复方案”场景里换成建议写法，用来量化收益。

用法: python docs/design/v17/scripts/bench_motion.py [--json out.json]
"""
import argparse
import json
import os
import statistics
import sys
import tempfile

from playwright.sync_api import sync_playwright

W, H = 1440, 900
DUR = 2500          # 每场景采样时长 ms
THROTTLE = 4        # CPU 降速倍数

# 采样器：注入到每个场景页
SAMPLER = r"""
window.__bench = {frames: [], loaf: [], stop: false};
(function(){
  let last = performance.now();
  const tick = t => {
    if (window.__bench.stop) return;
    window.__bench.frames.push(+(t - last).toFixed(2)); last = t;
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  try {
    new PerformanceObserver(l => {
      for (const e of l.getEntries()) window.__bench.loaf.push({d: +e.duration.toFixed(1), b: +(e.blockingDuration||0).toFixed(1)});
    }).observe({type: 'long-animation-frame', buffered: true});
  } catch (e) { window.__bench.loafUnsupported = true; }
})();
"""

BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#F6F2E9;color:#171512;font:16px/1.7 "Microsoft YaHei",sans-serif}
.wrap{width:1200px;margin:0 auto;padding:40px 0}
.card{background:#FCFAF4;border:1px solid rgba(31,29,24,.12);border-radius:16px;padding:20px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:24px}
h1{font-size:48px;line-height:1.08}
.mono{font-family:"Consolas",monospace}
"""

# 场景定义：name -> (html, css, js, 事件驱动脚本)
SCENES = {}

# ---------------- 0 基线 ----------------
SCENES["0-baseline"] = ("""
<div class="wrap"><h1>基线</h1>
<div class="grid" id="g">%s</div></div>
""" % "".join(f'<div class="card"><b>卡片 {i}</b><p>纸世界的静态内容。</p></div>' for i in range(12)),
BASE_CSS, "", None)

# ---------------- 1 光标：常亮 rAF（照抄 motion.js:20-29） ----------------
SCENES["1-cursor-idle-rAF"] = ("""
<div class="wrap"><h1>光标</h1><div class="grid">%s</div></div>
""" % "".join(f'<div class="card"><b>卡片 {i}</b><p>内容</p></div>' for i in range(12)),
BASE_CSS + """
#cur-ring,#cur-dot{position:fixed;left:0;top:0;z-index:9999;pointer-events:none;opacity:1;
  will-change:transform,opacity;transform:translate3d(-100px,-100px,0)}
#cur-ring{width:26px;height:26px;margin:-13px 0 0 -13px;border:1px solid rgba(23,21,18,.42);border-radius:50%;
  transition:width .18s cubic-bezier(.22,.61,.36,1),height .18s cubic-bezier(.22,.61,.36,1),margin .18s cubic-bezier(.22,.61,.36,1)}
#cur-dot{width:4px;height:4px;margin:-2px 0 0 -2px;background:#171512;border-radius:50%}
""", r"""
(() => {
  const ring = document.createElement('div'); ring.id = 'cur-ring';
  const dot = document.createElement('div'); dot.id = 'cur-dot';
  document.body.append(ring, dot);
  let px = 720, py = 450, rx = px, ry = py, lastT = 0;
  function cursorLoop(t) {
    const dt = Math.min(48, t - (lastT || t) || 16.7); lastT = t;
    const k = 1 - Math.exp(-dt / 85);
    rx += (px - rx) * k; ry += (py - ry) * k;
    ring.style.transform = `translate3d(${rx}px,${ry}px,0)`;
    dot.style.transform = `translate3d(${px}px,${py}px,0)`;
    requestAnimationFrame(cursorLoop);
  }
  requestAnimationFrame(cursorLoop);   // 真实实现：不判空闲，永不停止
})();
""", None)

# ---------------- 2 聚光灯：全屏 radial-gradient + elementFromPoint（照抄 motion.js:132-146） ----------------
SPOT_HTML = """
<div class="wrap"><h1>聚光灯</h1>
<div class="grid">%s</div></div>
""" % "".join(f'<div class="card spoti"><b>卡片 {i}</b><p>纸世界的静态内容。</p></div>' for i in range(12))

SCENES["2-spot-gradient"] = (SPOT_HTML, BASE_CSS + """
#spot{position:fixed;inset:0;z-index:2;pointer-events:none;opacity:1;
  background:radial-gradient(circle var(--spot-r,360px) at var(--spot-x,50%) var(--spot-y,50%),
    rgba(23,21,18,0) 0%,rgba(23,21,18,0) 22%,rgba(23,21,18,.045) 58%,rgba(23,21,18,.07) 100%)}
#spot::after{content:"";position:absolute;inset:0;
  background:radial-gradient(circle var(--spot-r,360px) at var(--spot-x,50%) var(--spot-y,50%),
    rgba(255,143,90,.045) 0%,rgba(255,143,90,.02) 40%,transparent 72%)}
""", r"""
(() => {
  const spot = document.createElement('div'); spot.id = 'spot'; document.body.append(spot);
  let lastSpot = 0, litEl = null;
  addEventListener('pointermove', e => {
    const t = performance.now(); if (t - lastSpot < 24) return; lastSpot = t;
    spot.style.setProperty('--spot-x', e.clientX + 'px');
    spot.style.setProperty('--spot-y', e.clientY + 'px');
    const hit = document.elementFromPoint(e.clientX, e.clientY)?.closest('.spoti') || null;
    if (hit !== litEl) { if (litEl) litEl.classList.remove('lit'); litEl = hit; if (litEl) litEl.classList.add('lit'); }
  }, {passive:true});
  addEventListener('pointerleave', () => { spot.classList.remove('on'); });
})();
""", "sweep")

# ---------------- 3 聚光灯修复：预渲染位图 + transform（建议写法） ----------------
SCENES["3-spot-transform"] = (SPOT_HTML, BASE_CSS + """
#spot{position:fixed;left:0;top:0;width:1440px;height:900px;z-index:2;pointer-events:none;
  will-change:transform;background-size:100% 100%}
.lit{box-shadow:0 18px 44px rgba(23,21,18,.16),inset 0 0 0 1px rgba(255,255,255,.85)}
""", r"""
(() => {
  const spot = document.createElement('div'); spot.id = 'spot'; document.body.append(spot);
  // 一次生成 720px 遮罩，作为位图拉伸，之后只改 transform
  const c = document.createElement('canvas'); c.width = c.height = 720;
  const g = c.getContext('2d');
  const rg = g.createRadialGradient(360,360,0,360,360,360);
  rg.addColorStop(0,'rgba(23,21,18,0)'); rg.addColorStop(.22,'rgba(23,21,18,0)');
  rg.addColorStop(.58,'rgba(23,21,18,.045)'); rg.addColorStop(1,'rgba(23,21,18,.07)');
  g.fillStyle = rg; g.fillRect(0,0,720,720);
  spot.style.backgroundImage = `url(${c.toDataURL()})`;
  spot.style.width = '720px'; spot.style.height = '720px';
  let lastSpot = 0, litEl = null;
  addEventListener('pointermove', e => {
    const t = performance.now(); if (t - lastSpot < 24) return; lastSpot = t;
    spot.style.transform = `translate3d(${e.clientX-360}px,${e.clientY-360}px,0)`;
    const hit = document.elementFromPoint(e.clientX, e.clientY)?.closest('.spoti') || null;
    if (hit !== litEl) { if (litEl) litEl.classList.remove('lit'); litEl = hit; if (litEl) litEl.classList.add('lit'); }
  }, {passive:true});
})();
""", "sweep")

# ---------------- 4 倾斜：12 张卡 pointermove + getBoundingClientRect（照抄 motion.js:158-176） ----------------
SCENES["4-tilt"] = ("""
<div class="wrap"><h1>倾斜</h1>
<div class="grid">%s</div></div>
""" % "".join(f'<div class="card tiltc"><b>卡片 {i}</b><p>纸世界的静态内容，含中文正文以触发重新栅格化。</p></div>' for i in range(12)),
BASE_CSS + """
.tiltc{transform-style:preserve-3d;will-change:transform;
  transition:transform .4s cubic-bezier(.22,.61,.36,1),box-shadow .3s cubic-bezier(.22,.61,.36,1)}
.tiltc.tilting{transition:transform .08s linear,box-shadow .3s cubic-bezier(.22,.61,.36,1);
  box-shadow:0 26px 56px rgba(23,21,18,.14)}
""", r"""
(() => {
  const max = 2.4;
  document.querySelectorAll('.tiltc').forEach(el => {
    el.addEventListener('pointermove', e => {
      const r = el.getBoundingClientRect();
      const nx = (e.clientX - r.left) / r.width - .5, ny = (e.clientY - r.top) / r.height - .5;
      el.classList.add('tilting');
      el.style.transform = `perspective(1100px) rotateX(${(-ny*max).toFixed(2)}deg) rotateY(${(nx*max).toFixed(2)}deg) translateZ(0) scale(1.012)`;
    });
    el.addEventListener('pointerleave', () => {
      el.classList.remove('tilting');
      el.style.transform = 'perspective(1100px) rotateX(0deg) rotateY(0deg) scale(1)';
    });
  });
})();
""", "sweep")

# ---------------- 5 磁吸：按钮 translate3d（照抄 motion.js:178-196） ----------------
SCENES["5-magnet"] = ("""
<div class="wrap"><h1>磁吸</h1><p style="margin:24px 0">%s</p>
<div style="display:flex;gap:24px">%s</div></div>
""" % ("按钮周围的留白区域，用来检验命中框位移。" * 3,
       "".join(f'<button class="mag" style="height:52px;padding:0 30px;border-radius:8px;border:0;background:#171512;color:#FCFAF4;font-size:16px">开始 {i}</button>' for i in range(4))),
BASE_CSS + """
.mag{transition:transform .5s cubic-bezier(.16,1,.3,1);cursor:pointer}
.mag.magnet-on{transition:transform .12s linear}
""", r"""
(() => {
  const clamp = (v,a,b) => Math.min(b, Math.max(a, v));
  document.querySelectorAll('.mag').forEach(el => {
    const R = 64, MAX = 5;
    el.addEventListener('pointermove', e => {
      const r = el.getBoundingClientRect();
      const cx = r.left + r.width/2, cy = r.top + r.height/2;
      const dx = e.clientX - cx, dy = e.clientY - cy, d = Math.hypot(dx, dy);
      if (d > R) return;
      const u0 = 1 - d/R; const u2 = u0*u0*(3-2*u0)*.42;
      el.classList.add('magnet-on');
      el.style.transform = `translate3d(${clamp(dx*u2,-MAX,MAX).toFixed(2)}px,${clamp(dy*u2,-MAX,MAX).toFixed(2)}px,0)`;
    });
    el.addEventListener('pointerleave', () => {
      el.classList.remove('magnet-on'); el.style.transform = 'translate3d(0,0,0)';
    });
  });
})();
""", "sweep")

# ---------------- 6 玻璃：backdrop-filter blur(26px) 压在动态底上 ----------------
GLASS_HTML = """
<div class="wrap"><h1>玻璃</h1>
<div class="stage"><div class="bgm"></div>
  <div class="strip"><span>恢复 82</span><span>专注 74</span><span>睡眠 68</span><span>负荷 41</span></div>
</div></div>
"""
SCENES["6-glass-backdrop-filter"] = (GLASS_HTML, BASE_CSS + """
.stage{position:relative;width:1200px;height:420px;overflow:hidden;border-radius:16px;isolation:isolate;background:#191820}
.bgm{position:absolute;left:-20%;top:0;width:160%;height:100%;
  background:linear-gradient(100deg,#2b2536,#6b4030,#c08050,#2b2536);will-change:transform}
.strip{position:absolute;left:0;right:0;bottom:0;display:flex;justify-content:space-between;padding:18px 34px;
  background:linear-gradient(180deg,rgba(255,252,246,.10),rgba(255,252,246,.16));
  backdrop-filter:blur(26px) saturate(1.6);-webkit-backdrop-filter:blur(26px) saturate(1.6);
  border-top:1px solid rgba(255,255,255,.42);color:#F6F0E4;font-size:15px}
""", r"""
(() => {
  const b = document.querySelector('.bgm'); let x = 0;
  const tick = () => { x = (x + 0.6) % 240; b.style.transform = `translate3d(${x}px,0,0)`; requestAnimationFrame(tick); };
  requestAnimationFrame(tick);   // 模拟 hero 视频/动态底
})();
""", None)

# ---------------- 7 玻璃：烘焙位图（无 backdrop-filter） ----------------
SCENES["7-glass-baked"] = (GLASS_HTML.replace('class="bgm"', 'class="bgm baked"'),
BASE_CSS + """
.stage{position:relative;width:1200px;height:420px;overflow:hidden;border-radius:16px;isolation:isolate;background:#191820}
.bgm{position:absolute;left:-20%;top:0;width:160%;height:100%;
  background:linear-gradient(100deg,#2b2536,#6b4030,#c08050,#2b2536);will-change:transform}
.bgm.baked{background-image:none}
.baked::after{content:"";position:absolute;left:0;right:0;bottom:0;height:96px;
  background:linear-gradient(180deg,rgba(255,252,246,.16),rgba(255,252,246,.22));
  box-shadow:inset 0 1px 0 rgba(255,255,255,.42),inset 0 -1px 0 rgba(0,0,0,.06);
  border-top:1px solid rgba(255,255,255,.42)}
.strip{position:absolute;left:0;right:0;bottom:0;display:flex;justify-content:space-between;padding:18px 34px;
  color:#F6F0E4;font-size:15px;text-shadow:0 1px 10px rgba(0,0,0,.35)}
""", r"""
(() => {
  const b = document.querySelector('.bgm'); let x = 0;
  const tick = () => { x = (x + 0.6) % 240; b.style.transform = `translate3d(${x}px,0,0)`; requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
})();
""", None)

# ---------------- 8 滚动渐显：60 个元素 IntersectionObserver ----------------
SCENES["8-reveal-60"] = ("""
<div class="wrap" style="height:5200px">%s</div>
""" % "".join(f'<section style="height:420px;padding-top:40px"><h1>节 {i}</h1>'
               + "".join(f'<div class="card reveal" style="margin:12px 0"><b>条目 {i}-{j}</b><p>纸世界的静态内容。</p></div>' for j in range(5))
               + '</section>' for i in range(12)),
BASE_CSS + """
.reveal{opacity:0;transform:translate3d(0,12px,0);
  transition:opacity .48s cubic-bezier(.16,1,.3,1),transform .48s cubic-bezier(.16,1,.3,1)}
.reveal.in{opacity:1;transform:none}
""", r"""
(() => {
  const io = new IntersectionObserver(es => {
    es.forEach(en => { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
  }, {rootMargin:'0px 0px -10% 0px', threshold:0.12});
  document.querySelectorAll('.reveal').forEach(el => io.observe(el));
})();
""", "scroll")


MICRO_JS = r"""
() => {
  const pt = (x, y) => document.elementFromPoint(x, y);
  const cards = [...document.querySelectorAll('.spoti,.card')];
  // 预热
  for (let i = 0; i < 200; i++) { pt(200 + i % 800, 200 + i % 400); cards[0]?.getBoundingClientRect(); }
  const t0 = performance.now();
  for (let i = 0; i < 2000; i++) pt(200 + i % 800, 200 + i % 400);
  const efp = (performance.now() - t0) / 2000 * 1000;  // µs/call
  const t1 = performance.now();
  for (let i = 0; i < 2000; i++) cards[i % cards.length].getBoundingClientRect();
  const gbcr = (performance.now() - t1) / 2000 * 1000;
  // 写 transform 后立刻读 rect（同一帧内）= 强制样式/布局刷新
  const t2 = performance.now();
  for (let i = 0; i < 500; i++) {
    const el = cards[i % cards.length];
    el.style.transform = `translate3d(${i % 5}px,0,0)`;
    el.getBoundingClientRect();
  }
  const thrash = (performance.now() - t2) / 500 * 1000;
  return {elementFromPoint_us: +efp.toFixed(2), getBoundingClientRect_us: +gbcr.toFixed(2),
          write_then_read_us: +thrash.toFixed(2), cards: cards.length};
}
"""


def micro(pg):
    pg.set_content(f"<!DOCTYPE html><html><head><meta charset=utf-8><style>{BASE_CSS}</style></head>"
                   f"<body><div class='wrap'><div class='grid'>"
                   + "".join(f'<div class="card spoti"><b>卡片 {i}</b><p>纸世界</p></div>' for i in range(12))
                   + "</div></div></body></html>")
    pg.wait_for_timeout(300)
    return pg.evaluate(MICRO_JS)


def run(pg, client, name):
    html, css, js, drive = SCENES[name]
    pg.set_content(f"<!DOCTYPE html><html lang=zh-CN><head><meta charset=utf-8><style>{BASE_CSS}{css}</style></head>"
                   f"<body>{html}<script>{SAMPLER}{js}</script></body></html>")
    pg.wait_for_timeout(350)
    client.send("Performance.enable")
    m0 = {m["name"]: m["value"] for m in client.send("Performance.getMetrics")["metrics"]}
    pg.evaluate("()=>{window.__bench.frames.length=0; window.__bench.loaf.length=0;}")

    if drive == "sweep":
        # 以 120Hz 名义扫过卡片区（8ms 一步，约 300 步），真实 playload 由 CDP Input 合成
        steps = 300
        for i in range(steps):
            x = 120 + (i * 11) % 1200
            y = 200 + (i * 7) % 600
            pg.mouse.move(x, y)
            pg.wait_for_timeout(8)
    elif drive == "scroll":
        for i in range(40):
            pg.mouse.wheel(0, 130)
            pg.wait_for_timeout(60)
    else:
        pg.wait_for_timeout(DUR)

    pg.wait_for_timeout(max(0, DUR - 40))
    m1 = {m["name"]: m["value"] for m in client.send("Performance.getMetrics")["metrics"]}
    bench = pg.evaluate("()=>({f:window.__bench.frames.slice(),l:window.__bench.loaf.slice(),u:!!window.__bench.loafUnsupported})")
    span = m1["Timestamp"] - m0["Timestamp"]
    f = [x for x in bench["f"] if x > 0]
    over = [x for x in f if x > 16.7]
    res = {
        "scene": name,
        "span_s": round(span, 2),
        "frames": len(f),
        "fps": round(len(f) / span, 1) if span else 0,
        "med_ms": round(statistics.median(f), 2) if f else 0,
        "p95_ms": round(sorted(f)[int(len(f) * .95)] if f else 0, 2),
        "over16.7_pct": round(100 * len(over) / len(f), 1) if f else 0,
        "max_ms": round(max(f), 2) if f else 0,
        "task_ms_s": round(1000 * (m1["TaskDuration"] - m0["TaskDuration"]) / span, 1),
        "script_ms_s": round(1000 * (m1["ScriptDuration"] - m0["ScriptDuration"]) / span, 1),
        "layout_ms_s": round(1000 * (m1["LayoutDuration"] - m0["LayoutDuration"]) / span, 1),
        "style_ms_s": round(1000 * (m1["RecalcStyleDuration"] - m0["RecalcStyleDuration"]) / span, 1),
        "loaf_n": len(bench["l"]),
        "loaf_block_ms": round(sum(x["b"] for x in bench["l"]), 1),
        "loaf_unsupported": bench["u"],
    }
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    ap.add_argument("--dpr", type=float, default=1.0)
    args = ap.parse_args()
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--force-device-scale-factor=%s" % args.dpr])
        ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=args.dpr)
        # 每场景一个新 page：set_content 不会取消上一页 rAF，复用会串味
        pg0 = ctx.new_page()
        c0 = ctx.new_cdp_session(pg0)
        c0.send("Emulation.setCPUThrottlingRate", {"rate": THROTTLE})
        mi = micro(pg0)
        pg0.close()
        print("MICRO elementFromPoint=%.2fµs getBoundingClientRect=%.2fµs write+read=%.2fµs (cards=%d)"
              % (mi["elementFromPoint_us"], mi["getBoundingClientRect_us"],
                 mi["write_then_read_us"], mi["cards"]))
        micro_out = mi
        for name in SCENES:
            pg = ctx.new_page()
            client = ctx.new_cdp_session(pg)
            client.send("Emulation.setCPUThrottlingRate", {"rate": THROTTLE})
            r = run(pg, client, name)
            r["dpr"] = args.dpr
            out.append(r)
            pg.close()
            print("%-24s fps=%5.1f med=%6.2fms p95=%6.2fms >16.7=%5.1f%% max=%6.1fms task=%6.1fms/s "
                  "script=%6.1f layout=%5.1f style=%5.1f loaf=%d/%6.1fms"
                  % (name, r["fps"], r["med_ms"], r["p95_ms"], r["over16.7_pct"], r["max_ms"],
                     r["task_ms_s"], r["script_ms_s"], r["layout_ms_s"], r["style_ms_s"],
                     r["loaf_n"], r["loaf_block_ms"]))
        b.close()
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"micro": micro_out, "scenes": out}, fh, ensure_ascii=False, indent=1)
        print("json ->", args.json)


if __name__ == "__main__":
    main()