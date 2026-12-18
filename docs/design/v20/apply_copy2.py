#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v20 文案定稿 · 第二轮（精确修 markup 内被标签切开的句子）。"""
import io, os

ROOT = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(ROOT, "src", "pages")

R = {
    "00-cover": [
        ("推门进去 <span class=\"arrow\">→</span>", "开始 <span class=\"arrow\">→</span>"),
    ],
    "01-landing": [
        ("今天这一点余额，<br>够不够撑完下午", "今天的余额，<br>够不够撑完下午"),
        ("四分钟是一次测量的<br>完整剂量，不是五分钟的半次。", "四分钟，就是一次测量"),
    ],
    "02-today": [
        ("今天反应慢半拍，先从<em>记位</em>别硬做切换", "先练<em>记位</em>，别硬做切换"),
    ],
    "03-trend": [
        ("<h2>三十天，<br>抬高了<em>一档</em>。</h2>", "<h2>三十天<br>抬了<em>一档</em></h2>"),
    ],
    "04-evidence": [
        ("<span class=\"k\">敢说的</span>", "<span class=\"k\">敢说</span>"),
        ("<i>条主张，可外引</i><u>11 条里剩下的 7 条，不在这页</u>",
         "<i>条可外引</i><u>11 条里剩 7 条不在本页</u>"),
        ("<i>条主张，我们主动放弃</i><u>包括最容易卖钱的那几条</u>",
         "<i>条主动放弃</i><u>包括最好卖的那几条</u>"),
        ("<span class=\"q\">两周训练能<b>提高总体智力</b></span>",
         "<span class=\"q\">两周训练<b>提高总体智力</b></span>"),
    ],
    "05-ai": [
        ("<span class=\"v\">只读。它不能写入你的记录</span>", "<span class=\"v\">只读，不能写入记录</span>"),
        ("比上周少了四十分钟<span class=\"ref\">C-NEAR-TRANSFER</span>", "比上周少四十分钟"),
        ("<span class=\"mono\">sk-••••••3f2a <span class=\"zh\">· 本地</span></span>",
         "<span class=\"mono\">已连接 <span class=\"zh\">· 本机</span></span>"),
        ("它把你的数翻译成一句人话", "把你的数翻成一句人话"),
    ],
    "11-train": [
        ("<h3>记住上一个，<br>跟现在比</h3>", "<h3>记住上一个<br>跟现在比</h3>"),
        ("<h3>同样的试次，<br>节奏更紧</h3>", "<h3>同样试次<br>节奏更紧</h3>"),
    ],
    "13-nback": [
        ("SPACE<span class=\"zh\">一样</span>", "空格<span class=\"zh\">一样</span>"),
    ],
    "14-settle": [
        ("比上次高 <em>1</em> 分。<br>门槛是 4.4 —— 这一次<b>不算变化</b>。",
         "比上次高 <em>1</em> 分<br>门槛 4.4，这次<b>不算变化</b>"),
    ],
}


def main():
    log, n = [], 0
    for name, pairs in R.items():
        fp = os.path.join(P, name + ".html")
        html = io.open(fp, encoding="utf-8").read()
        org = html
        for old, new in pairs:
            if old not in html:
                log.append("%s MISS: %s" % (name, old[:60].replace("\n", "\\n")))
                continue
            html = html.replace(old, new)
            n += 1
        if html != org:
            io.open(fp, "w", encoding="utf-8").write(html)
        log.append("%-12s ok" % name)
    io.open(os.path.join(ROOT, "copy", "_apply2.log"), "w", encoding="utf-8").write("\n".join(log))
    print("applied", n)


if __name__ == "__main__":
    main()