"""Patch C2: raise small-type size/opacity, and fix the muddy left frame on page 3."""
import re, sys

P = "D:/健脑/docs/design/pdf/mk_c2.py"
s = open(P, encoding="utf-8").read()

PAIRS = [
    # palette
    ('TEAL = "rgba(196,232,226,.62)"', 'TEAL = "rgba(202,236,229,.86)"'),
    # glass label
    ('font-size:10px;letter-spacing:3.4px;color:rgba(226,241,238,.52)',
     'font-size:11px;letter-spacing:3.2px;color:rgba(226,241,238,.70)'),
    # fact label + value
    ('font-size:10px;letter-spacing:2.4px;\n  color:{TEAL};font-weight:400;margin-bottom:9px',
     'font-size:11px;letter-spacing:2.2px;\n  color:{TEAL};font-weight:400;margin-bottom:10px'),
    ('.fact span{{font-size:16px;color:{CREAM_3};font-weight:300}}',
     '.fact span{{font-size:16px;color:rgba(242,236,222,.82);font-weight:300}}'),
    # page1 meta
    ('font-size:11px;letter-spacing:2.6px;color:rgba(226,241,238,.46)',
     'font-size:12px;letter-spacing:2.3px;color:rgba(226,241,238,.78)'),
    # range labels (page1 x3, page2 band x3, page4) -- generic
    ('font-size:10px;letter-spacing:2.6px;color:rgba(226,241,238,.42)',
     'font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.68)'),
    # "更细的看"
    ('margin-top:auto;font-size:13px;color:rgba(242,236,222,.66)',
     'margin-top:auto;font-size:13px;color:rgba(242,236,222,.86)'),
    # page2 day label
    ('font-size:11px;letter-spacing:2.4px;color:rgba(226,241,238,.5)',
     'font-size:12px;letter-spacing:2.2px;color:rgba(226,241,238,.72)'),
    # page2 covariate row
    ('font-size:12px;color:rgba(236,231,219,.42)',
     'font-size:13px;color:rgba(236,231,219,.68)'),
    # page2 total
    ('font-size:11px;color:rgba(226,241,238,.38)',
     'font-size:12px;color:rgba(226,241,238,.58)'),
    # page2 换一批
    ('font-size:13px;color:rgba(242,236,222,.66)">换一批 →',
     'font-size:13px;color:rgba(242,236,222,.88)">换一批 →'),
    # page2 趋势
    ('font-size:13px;color:rgba(242,236,222,.62)">趋势 →',
     'font-size:13px;color:rgba(242,236,222,.86)">趋势 →'),
    # page2 item index + time
    ('font-size:10px;letter-spacing:2.6px;color:rgba(226,241,238,.42)">01',
     'font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.66)">01'),
    ('font-size:10px;letter-spacing:2.6px;color:rgba(226,241,238,.42)">02',
     'font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.66)">02'),
    ('font-size:10px;letter-spacing:2.6px;color:rgba(226,241,238,.42)">03',
     'font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.66)">03'),
    ('font-size:11px;color:rgba(226,241,238,.44)">4 分钟',
     'font-size:12px;color:rgba(226,241,238,.64)">4 分钟'),
    ('font-size:11px;color:rgba(226,241,238,.44)">5 分钟',
     'font-size:12px;color:rgba(226,241,238,.64)">5 分钟'),
    ('font-size:11px;color:rgba(226,241,238,.44)">3 分钟',
     'font-size:12px;color:rgba(226,241,238,.64)">3 分钟'),
    # frame: lift the dark veil so the left-most frame is readable
    ('background:rgba(9,8,11,{0.62 - glow * 0.34:.2f})',
     'background:rgba(9,8,11,{0.44 - glow * 0.26:.2f})'),
    # frame: text / panel opacity per beat
    ('frame(84, "0 ms", 0.0, 0.26, 0.97, 0.18, "未开灯"',
     'frame(84, "0 ms", 0.0, 0.68, 0.98, 0.62, "未开灯 · 准备中"'),
    ('frame(522, "300 ms", 0.55, 0.72, 1.00, 0.72, "光在扩"',
     'frame(522, "300 ms", 0.55, 0.88, 1.00, 0.88, "光在扩"'),
    # frame inner labels
    ('font-family:{MONO};font-size:8px;letter-spacing:2px;color:rgba(226,241,238,.5)">此刻',
     'font-family:{MONO};font-size:10px;letter-spacing:1.8px;color:rgba(226,241,238,.68)">此刻'),
    ('font-family:{MONO};font-size:8px;letter-spacing:1.8px;color:rgba(226,241,238,.42)">记忆',
     'font-family:{MONO};font-size:10px;letter-spacing:1.6px;color:rgba(226,241,238,.62)">记忆'),
    ('font-family:{MONO};font-size:8px;letter-spacing:1.8px;color:rgba(226,241,238,.42)">注意',
     'font-family:{MONO};font-size:10px;letter-spacing:1.6px;color:rgba(226,241,238,.62)">注意'),
    ('font-size:10px;letter-spacing:2px;color:rgba(226,241,238,.5)">{label}',
     'font-size:11px;letter-spacing:1.9px;color:rgba(226,241,238,.72)">{label}'),
    # page3 beat label + caption
    ('font-size:10px;letter-spacing:2.2px;color:rgba(226,241,238,.4)">{t}',
     'font-size:11px;letter-spacing:2.0px;color:rgba(226,241,238,.68)">{t}'),
    ('font-size:13px;color:{CREAM_3};margin-top:8px;font-weight:300;line-height:1.6">{cap}',
     'font-size:13px;color:rgba(242,236,222,.80);margin-top:8px;font-weight:300;line-height:1.6">{cap}'),
    # page3 notes
    ('letter-spacing:3px;color:rgba(226,241,238,.34);text-align:right',
     'letter-spacing:2.6px;color:rgba(226,241,238,.54);text-align:right'),
    ('font-size:10px;letter-spacing:2.4px;color:rgba(226,241,238,.28)',
     'font-size:11px;letter-spacing:2.2px;color:rgba(226,241,238,.50)'),
    # page4 annotations
    ('font-size:9px;letter-spacing:1.6px;color:rgba(255,214,180,.85)',
     'font-size:11px;letter-spacing:1.4px;color:rgba(255,220,190,.96)'),
    ('font-size:9px;letter-spacing:1.6px;color:rgba(160,214,204,.8)',
     'font-size:11px;letter-spacing:1.4px;color:rgba(178,226,217,.94)'),
    # page4 section heads
    ('font-size:10px;letter-spacing:3px;color:rgba(226,241,238,.42)',
     'font-size:11px;letter-spacing:2.6px;color:rgba(226,241,238,.66)'),
    # page4 body copy
    ('font-size:15px;color:{CREAM_2};font-weight:300">同行之间',
     'font-size:15px;color:rgba(242,236,222,.86);font-weight:300">同行之间'),
    ('font-size:15px;color:{CREAM_2};font-weight:300">段落之间',
     'font-size:15px;color:rgba(242,236,222,.86);font-weight:300">段落之间'),
    ('font-size:15px;color:{CREAM_2};font-weight:300">区块之间',
     'font-size:15px;color:rgba(242,236,222,.86);font-weight:300">区块之间'),
    ('font-size:15px;color:{CREAM_2};font-weight:300">换气：内容与呼吸带之间',
     'font-size:15px;color:rgba(242,236,222,.86);font-weight:300">换气：内容与呼吸带之间'),
    ('font-size:15px;line-height:2.1;color:{CREAM_3};font-weight:300',
     'font-size:15px;line-height:2.1;color:rgba(242,236,222,.82);font-weight:300'),
    ('font-size:16px;color:{CREAM_3};font-weight:300">\n    盒子的边界画在四周',
     'font-size:16px;color:rgba(242,236,222,.82);font-weight:300">\n    盒子的边界画在四周'),
]

miss = []
for old, new in PAIRS:
    n = s.count(old)
    if n == 0:
        miss.append(old[:60])
    s = s.replace(old, new)

open(P, "w", encoding="utf-8").write(s)
print("applied", len(PAIRS) - len(miss), "/", len(PAIRS))
for m in miss:
    print("MISS:", m)