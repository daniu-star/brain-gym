# -*- coding: utf-8 -*-
import io, re, glob, os

MAP = [
 (u'今天', '#/today'), (u'训练', '#/train'), (u'趋势', '#/trend'), (u'依据', '#/evidence'),
 (u'更多', '#/more'), (u'开始测量', '#/assess'), (u'先测一次', '#/assess'),
 (u'看趋势', '#/trend'), (u'回今天', '#/today'), (u'换一个模型', '#/ai'),
 (u'导出', '#/report'), (u'记录', '#/report'), (u'开始', '#/train'),
]
A_RE = re.compile(r'<a(\s[^>]*)?>(.*?)</a>', re.S)

def pick(text):
    for k,v in MAP:
        if k in text: return v
    return '#/today'

n=0; files=0
for f in sorted(glob.glob('src/pages/*.html')):
    s = io.open(f, encoding='utf-8').read()
    def sub(m):
        global n
        attrs = m.group(1) or ''
        body = m.group(2)
        if 'href=' in attrs:
            return m.group(0)
        n += 1
        return u'<a href="%s"%s>%s</a>' % (pick(re.sub(r'<[^>]+>','',body)), attrs, body)
    s2 = A_RE.sub(sub, s)
    if s2 != s:
        io.open(f,'w',encoding='utf-8').write(s2); files+=1
print('anchors given href:', n, 'files touched:', files)
