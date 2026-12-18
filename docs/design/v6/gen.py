"""回神 Resnap · v6 图像生成管线
用法:
  python docs/design/v6/gen.py --spec docs/design/v6/jobs.json --out docs/design/v6/art
说明:
  - spec 里每个 job: {id, model, prompt, ratio, w, h, note}
  - 并行 6 路，单张 200s 超时，失败重试 2 次
  - 输出 PNG + 归一化 JPEG（按 w/h 裁切缩放，q=88）
  - 产出 manifest.json：尺寸/亮度/色相/违禁色占比，供自动筛查
"""
import argparse, base64, concurrent.futures as cf, json, os, re, time, urllib.request
from PIL import Image
import numpy as np

KEY = re.search(r'ZHINAO_API_KEY:\s*(\S+)', open(r'C:\Users\13067\.dsh\.credentials.yaml', encoding='utf-8').read()).group(1)
API = "https://api.360.cn/v1/images/generations"

def call(job, outdir):
    body = {"model": job["model"], "prompt": job["prompt"], "n": 1}
    if job.get("size"): body["size"] = job["size"]
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(API, data=json.dumps(body).encode(),
                headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
            d = json.load(urllib.request.urlopen(req, timeout=200))
            it = d["data"][0]
            raw = urllib.request.urlopen(it["url"], timeout=150).read() if it.get("url") else base64.b64decode(it["b64_json"])
            rawp = os.path.join(outdir, "raw", job["id"] + ".png")
            os.makedirs(os.path.dirname(rawp), exist_ok=True)
            open(rawp, "wb").write(raw)
            return job, rawp, None
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:160]}"
            time.sleep(2 + attempt * 3)
    return job, None, last

def stats(im):
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    lum = 0.2126*a[:,:,0]+0.7152*a[:,:,1]+0.0722*a[:,:,2]
    mx, mn = a.max(2), a.min(2)
    sat = np.where(mx > 0, (mx-mn)/np.maximum(mx, 1), 0)
    delta = mx-mn; hue = np.zeros_like(mx)
    r,g,b = a[:,:,0],a[:,:,1],a[:,:,2]
    m=(delta>1e-3)&(mx==r); hue[m]=((g[m]-b[m])/delta[m])%6
    m=(delta>1e-3)&(mx==g)&(mx!=r); hue[m]=((b[m]-r[m])/delta[m])+2
    m=(delta>1e-3)&(mx==b)&(mx!=r)&(mx!=g); hue[m]=((r[m]-g[m])/delta[m])+4
    hue*=60
    return {
        "lum_mean": round(float(lum.mean()),1),
        "lum_p05": round(float(np.percentile(lum,5)),1),
        "lum_p95": round(float(np.percentile(lum,95)),1),
        "sat_mean": round(float(sat.mean()*100),1),
        "banned_violet_pct": round(float(((hue>250)&(hue<330)&(sat>0.25)).mean()*100),2),
        "neon_pct": round(float(((sat>0.75)&(lum>170)).mean()*100),2),
        "left38_lum": round(float(lum[:, :int(a.shape[1]*0.38)].mean()),1),
        "top40_lum": round(float(lum[:int(a.shape[0]*0.40)].mean()),1),
    }

def normalize(rawp, job, outdir):
    im = Image.open(rawp).convert("RGB")
    W, H = job.get("w"), job.get("h")
    if not (W and H):
        return None
    tr = W / H; sr = im.width / im.height
    if sr > tr:   # 源更宽 -> 裁左右
        nw = int(im.height * tr); im = im.crop(((im.width-nw)//2, 0, (im.width-nw)//2+nw, im.height))
    else:         # 源更高 -> 裁上下（重心略偏上，保住光）
        nh = int(im.width / tr); top = int((im.height-nh)*0.42); im = im.crop((0, top, im.width, top+nh))
    im = im.resize((W, H), Image.LANCZOS)
    p = os.path.join(outdir, job["id"] + ".jpg")
    im.save(p, quality=88, optimize=True, progressive=True)
    return p

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--only", default=""); ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    jobs = json.load(open(a.spec, encoding="utf-8"))
    if a.only: jobs = [j for j in jobs if j["id"] in a.only.split(",")]
    t0 = time.time(); manifest = []
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for job, rawp, err in ex.map(lambda j: call(j, a.out), jobs):
            if err: print(f"[FAIL] {job['id']} {err}"); manifest.append({"id":job["id"],"error":err,"note":job.get("note")}); continue
            norm = normalize(rawp, job, a.out)
            im = Image.open(norm) if norm else Image.open(rawp)
            st = stats(im)
            kb = os.path.getsize(norm)//1024 if norm else os.path.getsize(rawp)//1024
            manifest.append({"id":job["id"], "file":os.path.basename(norm or rawp), "kb":kb,
                             "w":im.width, "h":im.height, "model":job["model"], "note":job.get("note"), **st})
            flag = "" if (st["banned_violet_pct"] < 3 and st["neon_pct"] < 2) else "  <-- 违禁色超标"
            print(f"[ok] {job['id']:10s} {im.width}x{im.height} {kb:5d}KB lum{st['lum_mean']:5.1f} violet{st['banned_violet_pct']:5.2f}%{flag}")
    json.dump(manifest, open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"done {len(manifest)} jobs in {time.time()-t0:.0f}s -> {a.out}/manifest.json")

if __name__ == "__main__":
    main()
