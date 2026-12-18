# -*- coding: utf-8 -*-
"""玻璃方案 A/B 对照：同一 DOM、同一动画底，只切换 backdrop-filter。

为什么单独测：bench_motion.py 里两个玻璃场景 DOM 不完全相同，任务时长不可直接相减。
本脚本在同一个页面上先测「开 backdrop-filter」再测「关掉」，DOM 与动画完全一致，
差值就是 backdrop-filter 的净代价。

用法: python docs/design/v17/scripts/glass_ab.py
"""
import json
import statistics

from playwright.sync_api import sync_playwright

PAGE = """
<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#F6F2E9;font:16px/1.7 "Microsoft YaHei",sans-serif}
.stage{position:relative;width:1200px;height:420px;margin:40px auto;overflow:hidden;border-radius:16px;
  isolation:isolate;background:#191820}
.bgm{position:absolute;left:-20%;top:0;width:160%;height:100%;
  background:linear-gradient(100deg,#2b2536,#6b4030,#c08050,#2b2536);will-change:transform}
.strip{position:absolute;left:0;right:0;bottom:0;display:flex;justify-content:space-between;
  padding:18px 34px;color:#F6F0E4;font-size:15px;
  background:linear-gradient(180deg,rgba(255,252,246,.10),rgba(255,252,246,.16));
  border-top:1px solid rgba(255,255,255,.42)}
.bf{backdrop-filter:blur(26px) saturate(1.6);-webkit-backdrop-filter:blur(26px) saturate(1.6)}
.baked{background-image:linear-gradient(180deg,rgba(255,252,246,.34),rgba(255,252,246,.5));
  box-shadow:inset 0 1px 0 rgba(255,255,255,.5),inset 0 -1px 0 rgba(0,0,0,.07)}
</style></head><body>
<div class="stage"><div class="bgm" id="bgm"></div>
  <div class="strip bf" id="strip"><span>恢复 82</span><span>专注 74</span><span>睡眠 68</span><span>负荷 41</span></div>
</div>
<script>
window.__f = []; window.__stop = false; window.__last = 0;
(function tick(t){ if(window.__stop) return;
  if(window.__last) window.__f.push(+(t-window.__last).toFixed(2));
  window.__last = t; requestAnimationFrame(tick); })(0);
const bg = document.getElementById('bgm'); let x = 0;
(function anim(){ x = (x + 0.6) % 240; bg.style.transform = `translate3d(${x}px,0,0)`; requestAnimationFrame(anim); })();
</script></body></html>
"""


def phase(pg, client, label):
    pg.evaluate("()=>{window.__f.length=0;}")
    client.send("Performance.enable")
    m0 = {m["name"]: m["value"] for m in client.send("Performance.getMetrics")["metrics"]}
    pg.wait_for_timeout(1600)
    m1 = {m["name"]: m["value"] for m in client.send("Performance.getMetrics")["metrics"]}
    f = pg.evaluate("()=>window.__f.slice(2)") or []
    span = m1["Timestamp"] - m0["Timestamp"]
    over = [x for x in f if x > 16.7]
    return {
        "phase": label, "frames": len(f),
        "med_ms": round(statistics.median(f), 2) if f else 0,
        "p95_ms": round(sorted(f)[int(len(f) * .95)], 2) if f else 0,
        "max_ms": round(max(f), 2) if f else 0,
        "over16.7_pct": round(100 * len(over) / len(f), 1) if f else 0,
        "task_ms_s": round(1000 * (m1["TaskDuration"] - m0["TaskDuration"]) / span, 1),
        "gpu_ish": None,
    }


def main():
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for dpr in (1, 2):
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=dpr)
            pg = ctx.new_page()
            c = ctx.new_cdp_session(pg)
            c.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            pg.set_content(PAGE)
            pg.wait_for_timeout(500)
            # A: backdrop-filter 开
            a = phase(pg, c, "A-backdrop-filter(blur26)")
            # B: 同 DOM 关掉 backdrop-filter，改用烘焙式渐变+内高光
            pg.evaluate("""()=>{const s=document.getElementById('strip');
              s.classList.remove('bf'); s.classList.add('baked');}""")
            pg.wait_for_timeout(300)
            bb = phase(pg, c, "B-baked(no backdrop-filter)")
            for r in (a, bb):
                r["dpr"] = dpr
                out.append(r)
                print("DPR%d %-28s med=%6.2f p95=%6.2f max=%6.1f >16.7=%5.1f%% task=%6.1fms/s"
                      % (dpr, r["phase"], r["med_ms"], r["p95_ms"], r["max_ms"],
                         r["over16.7_pct"], r["task_ms_s"]))
            pg.close()
            ctx.close()
        b.close()
    with open("docs/design/v17/scripts/glass_ab.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("json -> docs/design/v17/scripts/glass_ab.json")


if __name__ == "__main__":
    main()