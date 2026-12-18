#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""copy_scan.py — 「回神 Resnap」v18 可见文案扫描器（纯标准库）

扫描 docs/design/v18/out/*.html，剥掉 <style>/<script>/标签/装饰元素，
输出：
  1) 每屏 可见汉字数 / 句数 / 最长单句字数 / 平均句长 / 句号收尾的标题数
  2) 12 条 AI 味「句法签名」正则 + 全稿命中 + 每屏命中 + 文件:行号
  3) 数字清单（按屏列出行号与上下文，供人工分组核对一致性）
  4) copy_scan.json + copy_scan_report.txt（UTF-8）

控制台是 GBK：print 只输出 ASCII，中文一律写文件。

口径（写死，避免口径漂移）：
  · 句 = 以 。！？ 结尾的片段；未完句尾（标签、数字、词组）记为「片段」，不计入平均句长。
  · 标题 = 解析后 font-size >= 30px 且含 >=2 汉字，或 <h1>..<h4>。
  · 字号解析优先级：inline style > class 规则（取选择器末段）> 继承父级 > 0。
  · 装饰元素（aria-hidden="true"）与脚注序号（class="ref"）不计入可见文案。

用法：
    python copy_scan.py
    python copy_scan.py --src <html 目录> --outdir <输出目录>
"""

import io
import os
import re
import sys
import json
import glob
import argparse
from html.parser import HTMLParser

HANZI = re.compile(r'[\u4e00-\u9fff]')
TERM = '。！？'

SKIP_TAGS = {'style', 'script', 'svg', 'head', 'title', 'path', 'circle',
             'rect', 'line', 'polyline', 'defs', 'polygon', 'ellipse', 'mask',
             'clipPath', 'g'}
VOID = {'br', 'img', 'meta', 'link', 'input', 'hr', 'source', 'use'}

BLOCK = {'div', 'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'td', 'th',
         'ul', 'ol', 'section', 'article', 'header', 'footer', 'nav', 'main',
         'blockquote', 'figure', 'figcaption', 'a', 'button', 'label',
         'dl', 'dt', 'dd', 'tr', 'aside', 'summary', 'body'}

SKIP_CLASS = {'ref'}          # 脚注序号
INLINE_CHUNK_CLASS = {'it', 'chip', 'tag'}   # 强制切块的纯标签

BIG_PX = 30.0                 # v16 字阶：fs-h2=30 / fs-h1=48 / fs-d1=d2=176


# --------------------------------------------------------------------------
# CSS：解析 font-size，用于「大字位」判定
# --------------------------------------------------------------------------
def parse_root_vars(css):
    out = {}
    for m in re.finditer(r':root\s*\{([^}]*)\}', css):
        for name, val in re.findall(r'(--fs-[a-z0-9]+)\s*:\s*(\d+)px', m.group(1)):
            out[name] = float(val)
    return out


def parse_class_fontsizes(css, rootvars):
    fonts = {}
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', css):
        sel, body = m.group(1).strip(), m.group(2)
        fm = re.search(r'font-size\s*:\s*(?:var\((--fs-[a-z0-9]+)\)|(\d+(?:\.\d+)?)px)', body)
        if not fm:
            continue
        fs = rootvars.get(fm.group(1)) if fm.group(1) else float(fm.group(2))
        for one in sel.split(','):
            # 只看最后一段（近似：后代选择器以末端元素为准）
            last = re.split(r'\s+|>|\+|~', one.strip())[-1]
            for cls in re.findall(r'\.([a-zA-Z0-9_-]+)', last):
                fonts.setdefault('.' + cls, fs)
            if re.match(r'^[a-zA-Z0-9]+$', last):
                fonts.setdefault('<' + last.lower() + '>', fs)
    return fonts


def resolve_inline(style, rootvars):
    if not style:
        return None
    m = re.search(r'font-size\s*:\s*(?:var\((--fs-[a-z0-9]+)\)|(\d+(?:\.\d+)?)px)', style)
    if not m:
        return None
    return rootvars.get(m.group(1)) if m.group(1) else float(m.group(2))


# --------------------------------------------------------------------------
# DOM 轻量解析
# --------------------------------------------------------------------------
class Extractor(HTMLParser):
    """抽取「可见文案单元」：一段文本 + 起始行号 + 解析后字号 + 所在块。"""

    def __init__(self, css_fonts, rootvars):
        super().__init__(convert_charrefs=True)
        self.css_fonts = css_fonts
        self.rootvars = rootvars
        self.stack = []      # [(tag, attrs, fs, block_id, is_skip)]
        self.skip = 0        # 真正的跳过计数器（按元素入栈/出栈配对）
        self.block_seq = 0
        self.units = []
        self.cur = None

    def _fontsize(self, tag, attrs):
        fs = resolve_inline(attrs.get('style'), self.rootvars)
        if fs is not None:
            return fs
        for c in (attrs.get('class') or '').split():
            if '.' + c in self.css_fonts:
                return self.css_fonts['.' + c]
        for t, a, p, b, sk in reversed(self.stack):
            if p:
                return p
        if '<' + tag.lower() + '>' in self.css_fonts:
            return self.css_fonts['<' + tag.lower() + '>']
        return 0.0

    def _open_unit(self, bid, line, fs, tag):
        if self.cur is not None and self.cur['block'] == bid:
            return
        if self.cur is not None and self.cur['text'].strip():
            self.units.append(self.cur)
        self.cur = {'text': '', 'line': line, 'fs': fs, 'tag': tag,
                    'block': bid if bid is not None else -1}

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = set((a.get('class') or '').split())
        is_skip = (tag.lower() in SKIP_TAGS) or (a.get('aria-hidden') == 'true') or bool(cls & SKIP_CLASS)
        if is_skip:
            self.skip += 1
            self.stack.append((tag, a, 0.0, None, True))
            return
        if tag in VOID:
            if tag == 'br' and self.cur is not None:
                self.cur['text'] += ' '
            return
        if self.skip:
            return
        fs = self._fontsize(tag, a)
        is_block = (tag.lower() in BLOCK) or bool(cls & INLINE_CHUNK_CLASS)
        if is_block:
            self.block_seq += 1
            bid = self.block_seq
        else:
            bid = self.stack[-1][3] if self.stack else None
        self.stack.append((tag, a, fs, bid, False))
        self._open_unit(bid, self.getpos()[0], fs, tag)


    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                if self.stack[i][4]:
                    self.skip = max(0, self.skip - 1)
                del self.stack[i:]
                break

    def handle_data(self, d):
        if self.skip or not d.strip():
            return
        if self.cur is None:
            self.block_seq += 1
            self.cur = {'text': '', 'line': self.getpos()[0], 'fs': 0.0,
                        'tag': '', 'block': self.block_seq}
        if not self.cur['text']:
            self.cur['line'] = self.getpos()[0]
            self.cur['fs'] = self.stack[-1][2] if self.stack else 0.0
        self.cur['text'] += d.strip()
        if self.stack:
            self.cur['fs'] = max(self.cur['fs'], self.stack[-1][2])

    def finalize(self):
        if self.cur is not None and self.cur['text'].strip():
            self.units.append(self.cur)
        return self.units


# --------------------------------------------------------------------------
# 切句
# --------------------------------------------------------------------------
def split_sentences(text):
    """返回 [(句子, 结尾标点或'')]；'' 表示未完句片段。"""
    out, buf = [], ''
    for ch in text:
        buf += ch
        if ch in TERM:
            if buf.strip():
                out.append((buf.strip(), ch))
            buf = ''
    if buf.strip():
        out.append((buf.strip(), ''))
    return out


# --------------------------------------------------------------------------
# 12 条句法签名
# --------------------------------------------------------------------------
FUNC_HEAD = set('不只要都也就先再每应当把这让趋于')
NUM_CLASS = r'[一二三四五六七八九十百半几\d]+[个分秒字条段次档步天周月年杯件倍数层格拍截]'


def hit_couplets(sents):
    """逗号对偶：A，B。 且 A/B 结构对称（长度差<=1 + 对称证据）。"""
    hits = []
    for s, term, fs, line in sents:
        if not term or term not in TERM:
            continue
        parts = re.split(r'[，、]', s.rstrip(TERM))
        if len(parts) != 2:
            continue
        a, b = parts[0].strip(), parts[1].strip()
        la, lb = len(HANZI.findall(a)), len(HANZI.findall(b))
        if not (2 <= la <= 14 and 2 <= lb <= 14) or abs(la - lb) > 1:
            continue
        sym = False
        if a[:1] == b[:1] and a[:1] in '不只要都每这那哪些':
            sym = True                                  # 同头（哪些/不/只）
        if a[-1:] == b[-1:]:
            sym = True                                  # 同尾
        if re.match('^' + NUM_CLASS, a) and re.match('^' + NUM_CLASS, b):
            sym = True                                  # 两边都是数量短语（三步 / 四分钟）
        if a[:1] in '不也都只' and b[:1] == a[:1]:
            sym = True                                  # 否定对举
        if sym:
            hits.append((line, s, fs))
    return hits


def hit_triples(sents):
    """三连排比：三个并列分句同结构同长度。"""
    hits = []
    for s, term, fs, line in sents:
        body = s.rstrip(TERM)
        parts = [p.strip() for p in re.split(r'[，、·]', body) if p.strip()]
        if len(parts) < 3:
            continue
        ln = [len(HANZI.findall(p)) for p in parts]
        if min(ln) < 2 or max(ln) > 12 or max(ln) - min(ln) > 4:
            continue
        same_head = len({p[:1] for p in parts}) == 1
        func_heads = sum(1 for p in parts if p[:1] in FUNC_HEAD)
        if same_head or func_heads >= 3:
            hits.append((line, s, fs))
    return hits


def hit_nosubject(sents):
    """无主语句：>=3 汉字、以句号收尾、全句无施动者代词、句首为动词/副词性成分。"""
    hits = []
    for s, term, fs, line in sents:
        if not term or term not in TERM:
            continue
        n = len(HANZI.findall(s))
        if not (3 <= n <= 30):
            continue
        if re.search(r'我|你|您|他|她|它|咱|大家|我们|你们|他们|她们|它们', s):
            continue
        if re.match(r'(?:呼吸|专注|注意力|记忆|认知|变化|趋势|测量|余额|数据|训练|睡眠|恢复|节奏|状态)', s):
            continue
        if s.strip()[:1] not in set('不只按先从再要把让就都也还越宁做练量换看记算开选写完拿抬稳提跟'):
            continue
        hits.append((line, s, fs))
    return hits


def hit_motto(sents):
    """格言体：<=10 汉字 + 句号 + 大字位（>=30px）。"""
    hits = []
    for s, term, fs, line in sents:
        if term != '。' or fs < BIG_PX:
            continue
        if len(HANZI.findall(s)) <= 10:
            hits.append((line, s, fs))
    return hits


def hit_titleper(sents):
    """句号断句标题体：大字位标题以句号收尾（不限长度）。"""
    hits = []
    for s, term, fs, line in sents:
        if term == '。' and fs >= BIG_PX:
            hits.append((line, s, fs))
    return hits


SIGS = [
    ('S1', '不是X/而是Y 与反向「是X不是Y」',
     r'(?:不是|不只是|不就是|不止|不光|不只)[^。！？]{0,26}?(?:而是|，?是|只是|才是)'
     r'|(?:是|就是|只是)[^。！？]{0,20}?，(?:不是|并不是)[^。！？]{0,18}', 'stream'),
    ('S2', '格言体：≤10 汉字 + 句号 + 大字位（≥30px）', None, 'motto'),
    ('S3', '逗号对偶：A，B。且 A/B 结构对称', None, 'couplet'),
    ('S4', '让每一个/每一次/每天，都…',
     r'(?:让|叫|使得?)[^。！？]{0,10}(?:每一|每个|每次|每天|每一步)[^。！？]{0,20}(?:都|就)', 'stream'),
    ('S5', '把X还给Y / 在X的路上 / 黑名单词',
     r'(?:重新定义|前所未有|赋能|闭环|底层逻辑|底层|心智|颗粒度|沉浸式|无缝|一站式|为你而生'
     r'|把[^。！？]{1,14}还给[^。！？]{1,14}'
     r'|在[^。！？]{1,12}的路上)', 'stream'),
    ('S6', '破折号解释（——后补同义解释）', None, 'dash'),
    ('S7', '三连排比：三个同结构同长度并列分句', None, 'triple'),
    ('S8', '无主语句：整句没有施动者', None, 'nosubject'),
    ('S9', '「这是…」「这就是…」定性句',
     r'(?:这就|那?这)(?:是|就是)[^。！？]{2,20}', 'stream'),
    ('S10', '抽象名词做主语（如「呼吸在这里发生」）',
     r'(?:呼吸|专注|注意力|记忆|认知|变化|趋势|测量|余额|数据|训练|睡眠|恢复|节奏|秩序|状态|心智)'
     r'(?:在这里|在那里|正在|缓缓|悄悄|一直)(?:发生|流动|生长|说话|沉默|出现|抵达)', 'stream'),
    ('S11', '数字后紧跟形容词（一格/一档/半拍）',
     r'(?:只|才|就|也就是|也就|已经|又)(?:了)?(?:一|两|三|半)(?:格|档|拍|截|档位|一点点)'
     r'|(?:一格|一档|半拍|一截)(?=[，。、；])', 'stream'),
    ('S12', '句号断句标题体：大字标题以句号收尾', None, 'titleper'),
]


# --------------------------------------------------------------------------
# 单屏扫描
# --------------------------------------------------------------------------
def scan_file(path):
    src = io.open(path, encoding='utf-8').read()
    css = '\n'.join(re.findall(r'<style[^>]*>(.*?)</style>', src, flags=re.S))
    rootvars = parse_root_vars(css)
    css_fonts = parse_class_fontsizes(css, rootvars)

    ex = Extractor(css_fonts, rootvars)
    ex.feed(src)
    units = [u for u in ex.finalize() if u['text'].strip()]

    sents = []
    for u in units:
        for s, term in split_sentences(u['text']):
            sents.append((s, term, u['fs'], u['line']))

    stream = ''.join(s for s, _, _, _ in sents)
    span = []
    pos = 0
    for s, term, fs, line in sents:
        span.append((pos, pos + len(s), line, fs))
        pos += len(s)

    def attr(off):
        for st, en, line, fs in span:
            if st <= off <= en:
                return line
        return span[-1][2] if span else 0

    sig_hits, sig_count = {}, {}
    for code, name, rx, kind in SIGS:
        hits = []
        if kind == 'stream':
            for m in re.finditer(rx, stream):
                hits.append((attr(m.start()), m.group(0), 0.0))
        elif kind == 'motto':
            hits = hit_motto(sents)
        elif kind == 'titleper':
            hits = hit_titleper(sents)
        elif kind == 'couplet':
            hits = hit_couplets(sents)
        elif kind == 'triple':
            hits = hit_triples(sents)
        elif kind == 'nosubject':
            hits = hit_nosubject(sents)
        elif kind == 'dash':
            for m in re.finditer(r'——', stream):
                s0 = max(0, m.start() - 18)
                hits.append((attr(m.start()), stream[s0:m.start() + 24], 0.0))
        sig_hits[code] = hits
        sig_count[code] = len(hits)

    terminated = [(s, t, fs, ln) for s, t, fs, ln in sents if t and t in TERM]
    lens = [len(HANZI.findall(s)) for s, _, _, _ in terminated]
    # 标题口径：解析字号 >=30px 且含 >=2 汉字（本稿 h1/h2 均落在 fs-h1=48 / fs-h2=30）
    titles = [(s, t, fs, ln) for s, t, fs, ln in sents
              if fs >= BIG_PX and len(HANZI.findall(s)) >= 2]

    nums = []
    for m in re.finditer(r'[0-9]+(?:\.[0-9]+)?', stream):
        s0 = max(0, m.start() - 16)
        nums.append({'v': m.group(0), 'line': attr(m.start()),
                     'ctx': stream[s0:m.end() + 16]})

    return {
        'file': os.path.basename(path),
        'hanzi': len(HANZI.findall(stream)),
        'unit_count': len(units),
        'sentence_count': len(terminated),
        'fragment_count': len([1 for _, t, _, _ in sents if not t]),
        'max_sentence_len': max(lens) if lens else 0,
        'avg_sentence_len': round(sum(lens) / len(lens), 2) if lens else 0.0,
        'title_count': len(titles),
        'title_with_period': len([1 for _, t, _, _ in titles if t == '。']),
        'sig_hits': {k: [{'line': h[0], 'text': h[1], 'fs': h[2]}
                         for h in v] for k, v in sig_hits.items()},
        'sig_count': sig_count,
        'numbers': nums,
    }


def main():
    base = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.join(base, '..', '..', 'v18', 'out'))
    ap.add_argument('--outdir', default=base)
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.src, '*.html')))
    if not files:
        print('ERROR: no html under %s' % args.src)
        return 2

    rows = [scan_file(f) for f in files]
    totals = {'hanzi': 0, 'sentence_count': 0, 'fragment_count': 0,
              'title_count': 0, 'title_with_period': 0, 'sig_total': {}}
    for r in rows:
        for k in ('hanzi', 'sentence_count', 'fragment_count', 'title_count',
                  'title_with_period'):
            totals[k] += r[k]
        for k, v in r['sig_count'].items():
            totals['sig_total'][k] = totals['sig_total'].get(k, 0) + v

    data = {'screens': rows, 'totals': totals,
            'sig_defs': [{'code': c, 'name': n} for c, n, _, _ in SIGS]}
    js = os.path.join(args.outdir, 'copy_scan.json')
    io.open(js, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1))

    L = ['回神 Resnap · v18 可见文案扫描报告', '=' * 70,
         '源：%s' % os.path.abspath(args.src),
         '屏数：%d　可见汉字：%d　整句：%d　未完句片段：%d　标题：%d（句号收尾 %d）'
         % (len(rows), totals['hanzi'], totals['sentence_count'],
            totals['fragment_count'], totals['title_count'], totals['title_with_period']),
         '',
         '一、每屏行数（从左到右：汉字 / 句数 / 片段 / 最长句 / 平均句长 / 标题 / 带句号标题）']
    L.append('%-18s %6s %5s %6s %7s %8s %6s %8s'
             % ('文件', '汉字', '句数', '片段', '最长句', '平均句长', '标题', '句号标题'))
    for r in rows:
        L.append('%-18s %6d %5d %6d %7d %8.2f %6d %8d'
                 % (r['file'], r['hanzi'], r['sentence_count'], r['fragment_count'],
                    r['max_sentence_len'], r['avg_sentence_len'],
                    r['title_count'], r['title_with_period']))
    L.append('')
    L.append('二、12 条句法签名 · 全稿命中数')
    for code, name, _, _ in SIGS:
        L.append('%-4s %-48s %5d' % (code, name, totals['sig_total'].get(code, 0)))
    L.append('')
    L.append('三、每屏命中矩阵')
    L.append('%-18s' % '文件' + ''.join('%5s' % c for c, _, _, _ in SIGS))
    for r in rows:
        L.append('%-18s' % r['file'] + ''.join('%5d' % r['sig_count'].get(c, 0)
                                               for c, _, _, _ in SIGS))
    L.append('')
    L.append('四、命中明细（文件:行号 · 原文）')
    for code, name, _, _ in SIGS:
        L.append('')
        L.append('-- %s %s (%d) --' % (code, name, totals['sig_total'].get(code, 0)))
        for r in rows:
            for h in r['sig_hits'].get(code, []):
                L.append('  %s:%s  %s' % (r['file'], h['line'], h['text'].replace('\n', ' ')))
    L.append('')
    L.append('五、数字清单（行号 · 值 · 上下文）')
    for r in rows:
        L.append('')
        L.append('-- %s --' % r['file'])
        for n in r['numbers']:
            L.append('  L%-6s %-7s %s' % (n['line'], n['v'], n['ctx']))

    tp = os.path.join(args.outdir, 'copy_scan_report.txt')
    io.open(tp, 'w', encoding='utf-8').write('\n'.join(L))

    print('OK screens=%d hanzi=%d sentences=%d fragments=%d titles=%d'
          % (len(rows), totals['hanzi'], totals['sentence_count'],
             totals['fragment_count'], totals['title_count']))
    print('sig: ' + ' '.join('%s=%d' % (c, totals['sig_total'].get(c, 0)
                                       ) for c, _, _, _ in SIGS))
    print('json=%s' % js)
    print('report=%s' % tp)
    return 0


if __name__ == '__main__':
    sys.exit(main())
