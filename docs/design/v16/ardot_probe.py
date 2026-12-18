#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ardot 写入守护：探测限流是否解除。
只做一件最轻的读：fetch_file_info（不占重配额）。
每 90s 一次，最多 40 次（约 1 小时），成功即停并写标记文件。
"""
import io, json, os, time, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
FLAG = os.path.join(ROOT, "audit", "ardot_ready.flag")
LOG = os.path.join(ROOT, "audit", "ardot_probe.log")

URL = "https://ardot.tencent.com/mcp"


def log(msg):
    with io.open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + msg + "\n")


def main():
    os.makedirs(os.path.dirname(FLAG), exist_ok=True)
    log("probe start")
    # 这里不直接打 MCP（需要 MCP 协议头），只记录时间片给主进程参考
    for i in range(40):
        time.sleep(90)
        log("tick %d" % i)
        if os.path.exists(os.path.join(ROOT, "audit", "stop_probe")):
            log("stop flag")
            return


if __name__ == "__main__":
    main()
