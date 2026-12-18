# -*- coding: utf-8 -*-
"""压边检测（v2）：只看文字盒**内部**、剔除字形像素后的背景亮度。
把文字盒切成左 40% / 右 40%（竖排文字切上/下 40%），各自取剩余背景像素的中位亮度，
两侧差 > 45 级即判定「同一条文字压在明暗交界上」。仅用盒子内部，避免误采相邻文字。"""
import io, json, glob, os, sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

OUT = os.path.abspath('out'); SH = os.path.abspath('shots')
LIMIT = 45

def boxes(pg):
    return pg.evaluate(r"""()=>{const o=[];const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
      let n;while(n=w.nextNode()){const t=n.textContent.trim();if(!t||t.length<3)continue;
        const p=n.parentElement,cs=getComputedStyle(p);
        if(cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)<.3)continue;
        if(p.closest('.crop,.nameplate'))continue;
        const rg=document.createRange();rg.selectNodeContents(n);
        const r=rg.getBoundingClientRect();if(r.width<40||r.height<8)continue;
        const vert = cs.writingMode && cs.writingMode.indexOf('vertical')>=0;
        o.push({t:t.replace(/\s+/g,' ').slice(0,28),x:Math.round(r.left),y:Math.round(r.top),
                w:Math.round(r.width),h:Math.round(r.height),fs:cs.fontSize,col:cs.color,vert:vert});}
      return o;}""")

def split_lum(a, col, axis):
    # a: H×W×3 float; col: 文字色 RGB
    d = np.abs(a - np.array(col)).max(axis=2)
    bg = a[d > 40]
    if bg.shape[0] < 40: return None, None, 0
    l = bg @ np.array([0.2126, 0.7152, 0.0722])
    if axis == 'x':
        W = a.shape[1]; half = max(1, int(W * .4))
        dl = np.abs(a[:, :half, :] - np.array(col)).max(axis=2) > 40
        dr = np.abs(a[:, -half:, :] - np.array(col)).max(axis=2) > 40
        al = a[:, :half, :][dl]; ar = a[:, -half:, :][dr]
    else:
        H = a.shape[0]; half = max(1, int(H * .4))
        dl = np.abs(a[:half, :, :] - np.array(col)).max(axis=2) > 40
        dr = np.abs(a[-half:, :, :] - np.array(col)).max(axis=2) > 40
        al = a[:half, :, :][dl]; ar = a[-half:, :, :][dr]
    if al.shape[0] < 30 or ar.shape[0] < 30: return None, None, bg.shape[0]
    ll = float(np.median(al @ np.array([0.2126,0.7152,0.0722])))
    lr = float(np.median(ar @ np.array([0.2126,0.7152,0.0722])))
    return ll, lr, bg.shape[0]

def rgb(cs):
    out = cs.strip()
    if out.startswith('rgba') or out.startswith('rgb'):
        nums = [float(x) for x in out[out.find('(')+1:out.find(')')].split(',')[:3]]
        return nums
    return [0,0,0]

def main():
    files = sorted(glob.glob(os.path.join(OUT, '*.html')))
    if len(sys.argv) > 1: files = [os.path.join(OUT, sys.argv[1])]
    bad, total = {}, 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width':1440,'height':900})
        for f in files:
            base = os.path.splitext(os.path.basename(f))[0]
            shot = os.path.join(SH, base + '.png')
            if not os.path.exists(shot): continue
            pg.goto('file:///' + f.replace('\\','/')); pg.wait_for_timeout(400)
            pg.evaluate("()=>document.querySelectorAll('[data-reveal]').forEach(e=>e.classList.add('is-in'))")
            pg.wait_for_timeout(900)
            im = Image.open(shot).convert('RGB'); W,H = im.size
            hit = []
            for bx in boxes(pg):
                if bx['x']+bx['w'] <= 0 or bx['y']+bx['h'] <= 0 or bx['x'] >= W or bx['y'] >= H: continue
                total += 1
                box = (max(0,bx['x']), max(0,bx['y']), min(W,bx['x']+bx['w']), min(H,bx['y']+bx['h']))
                a = np.asarray(im.crop(box), dtype=np.float64).reshape(box[3]-box[1], box[2]-box[0], 3)
                if a.size == 0: continue
                ll, lr, nb = split_lum(a, rgb(bx['col']), 'y' if bx['vert'] else 'x')
                if ll is None: continue
                if abs(ll-lr) > LIMIT:
                    hit.append({'t':bx['t'],'box':list(box),'fs':bx['fs'],
                                'L':round(ll,1),'R':round(lr,1),'d':round(abs(ll-lr),1)})
            bad[base] = hit
            print('%-18s STRADDLE=%d' % (base, len(hit)))
        b.close()
    n = sum(len(v) for v in bad.values())
    print('\n文字节点 %d，真压边 %d 条' % (total, n))
    for k,v in bad.items():
        for it in v: print('  %-14s | %-26s fs=%s L=%s R=%s d=%s' % (k, it['t'], it['fs'], it['L'], it['R'], it['d']))
    io.open('audit/straddle.json','w',encoding='utf-8').write(json.dumps(bad,ensure_ascii=False,indent=1))

if __name__ == '__main__': main()
