#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
云端 GitHub Actions 专用：只抓取 61xm 星铭代售，导出 xm.json（平台信息 + 账号列表）。
本地 Windows 出口被该站高防拦截，云端 Actions 出口可达，故由云端抓星铭，
本地 monitor.py 再从仓库拉取 xm.json 合并进全量结果。
"""
import os, json, traceback

# 云端工作区目录（monitor.py 内部以 MONITOR_BASE_DIR 为准）
os.environ.setdefault("MONITOR_BASE_DIR", os.environ.get("GITHUB_WORKSPACE", "."))

import monitor  # 复用 monitor.py 的抓取 / 解析 / 好号规则

def main():
    info, accounts = monitor.fetch_61xm()
    monitor.write_xm_snapshot(info, accounts)
    monitor.log(f"xm.json 导出：星铭 {len(accounts)} 条 / 好号 {info.get('good_count', 0)}")
    # 云端只回传星铭片段，不触碰 results.json，避免与本地主推送竞争 main

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        monitor.log(f"[FATAL] monitor_xm: {e}")
        traceback.print_exc()
