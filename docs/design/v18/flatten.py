# -*- coding: utf-8 -*-
"""把 out/*.html 压平成「图片全部内联为 data URI」的单文件，供 Ardot 的 html_to_ardot 导入。
- 只处理 ../assets/ 下的相对引用（url(...) 与 <img src=...>）
- 位图按版位实际像素 ×2 上限缩放，JPEG q78；纹理类（tex-*）用 q82 且不放大
- 输出 flat/<name>.html，并打印每个文件的体积与替换次数
"""
import io, os, re, base64, glob, sys
from PIL import Image

SRC = os.path.abspath('out')
DST = os.path.abspath('flat')
ASSETS = os.path.abspath('../assets')
os.makedirs(DST, exist_ok=True)

def enc(path, maxpx, q):
    p = path.replace('/', os.sep)
    if not os.path.exists(p):
        for ext in ('.jpg', '.jpeg', '.png', '.webp'):
            alt = os.path.splitext(p)[0] + ext
            if os.path.exists(alt): p = alt; break
    if not os.path.exists(p): return None
    im = Image.open(p)
    if max(im.size) > maxpx:
        r = maxpx / max(im.size)
        im = im.resize((max(1, int(im.width*r)), max(1, int(im.height*r))), Image.LANCZOS)
    buf = io.BytesIO()
    im.convert('RGB').save(buf, 'JPEG', quality=q, optimize=True, progressive=True, subsampling=2)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')

def resolve(rel):
    # rel 形如 ../assets/plate/xxx.jpg
    rel = rel.strip('\'"')
    return os.path.normpath(os.path.join(SRC, rel))

def flatten(f, maxpx=1800, q=78):
    s = io.open(f, encoding='utf-8', newline='').read()
    hits = []

    def rep_url(m):
        rel = m.group(1)
        if rel.startswith('data:'): return m.group(0)
        low = rel.lower()
        mp = 700 if ('tex/' in low or 'tex-' in low or 'grain' in low) else maxpx
        d = enc(resolve(rel), mp, 82 if mp == 700 else q)
        if not d: return m.group(0)
        hits.append(rel)
        return 'url("%s")' % d

    s = re.sub(r'url\(([^)]+)\)', rep_url, s)

    def rep_img(m):
        rel = m.group(1)
        if rel.startswith('data:'): return m.group(0)
        d = enc(resolve(rel), maxpx, q)
        if not d: return m.group(0)
        hits.append(rel)
        return 'src="%s"' % d

    s = re.sub(r'src="([^"]+)"', rep_img, s)
    return s, hits

def main():
    tot = 0
    for f in sorted(glob.glob(os.path.join(SRC, '*.html'))):
        base = os.path.basename(f)
        s, hits = flatten(f)
        out = os.path.join(DST, base)
        io.open(out, 'w', encoding='utf-8').write(s)
        kb = os.path.getsize(out) / 1024.0
        tot += kb
        miss = [h for h in set(hits) if not any(os.path.exists(os.path.splitext(resolve(h))[0] + e)
                                                for e in ('.jpg', '.png', '.webp', '.jpeg'))]
        print('%-18s %7.1f KB  refs=%d  unresolved=%d %s' % (base, kb, len(hits), len(miss), miss[:2]))
    print('total %.1f MB' % (tot / 1024.0))

if __name__ == '__main__':
    main()
