# -*- coding: utf-8 -*-
"""Bands-only re-measure (fresh browser per scenario, no cursor contamination):
grad+mask vs grad-no-mask vs svg-filter vs baked png; transform vs geometry anim.
ASCII console; JSON -> res/bands2.json
"""
import io, os, json, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import part3 as P
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.path.join(HERE, 'tmp'); RES = os.path.join(HERE, 'res')

def build():
    base = P.BANDS_PAGE.replace('__BANDS__', P.BANDS).replace('__LOOP__', P.LOOP)
    # mask variant
    with open(os.path.join(TMP, 'b_mask.html'), 'w', encoding='utf-8') as f: f.write(base)
    # no-mask variant: strip the mask declarations
    no = base.replace("""  -webkit-mask-image:linear-gradient(18deg, rgba(0,0,0,.95) 0 20%, rgba(0,0,0,0) 64%);
  mask-image:linear-gradient(18deg, rgba(0,0,0,.95) 0 20%, rgba(0,0,0,0) 64%);
""", '')
    assert 'mask-image' not in no, 'strip failed'
    with open(os.path.join(TMP, 'b_nomask.html'), 'w', encoding='utf-8') as f: f.write(no)

SC = [('grad_mask_transform', 'b_mask.html', 'css', P.BANIM_T),
      ('grad_mask_maskanim', 'b_mask.html', 'css', P.BANIM_MASK),
      ('grad_nomask_transform', 'b_nomask.html', 'css', P.BANIM_T),
      ('svg_transform', 'b_mask.html', 'svg', P.BANIM_T),
      ('svg_geoanim', 'b_mask.html', 'svg', P.BANIM_GEO),
      ('bake_transform', 'b_mask.html', 'bake', P.BANIM_T)]

def run(headed):
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=headed)
        for name, f, which, js in SC:
            ctx = br.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
            pg = ctx.new_page(); pg.goto('file:///' + os.path.join(TMP, f).replace('\\', '/')); pg.wait_for_timeout(520)
            pg.evaluate(P.SHOW, which); pg.wait_for_timeout(160)
            arg = [120, which] if js is P.BANIM_T else 120
            r = pg.evaluate(js, arg)
            out[name] = P.fstats(r['frames']); ctx.close()
        br.close()
    return out

def main():
    build()
    out = {'headed': run(False), 'headless': run(True)}
    json.dump(out, open(os.path.join(RES, 'bands2.json'), 'w'), ensure_ascii=True, indent=1)
    for mode in ('headed', 'headless'):
        print('==== ' + mode)
        for k, v in out[mode].items():
            print('%-24s p50=%6s p95=%6s max=%6s fps=%5s over17=%3s' % (k, v.get('p50'), v.get('p95'), v.get('max'), v.get('fps'), v.get('over17')))

if __name__ == '__main__':
    main()
