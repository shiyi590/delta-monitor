#!/usr/bin/env python3
"""把本轮结果回推 GitHub 仓库（GitHub Pages 数据源）。
- 直连，禁用代理（requests.Session.trust_env=False）
- 覆盖上传前先 GET 现有 sha
- token 从环境变量 GITHUB_TOKEN 读取（由 run_loop.ps1 从 token.txt 载入）
"""
import os
import base64
import time
import shutil
import sys

import requests

REPO = "shiyi590/delta-monitor"
BASE = os.path.dirname(os.path.abspath(__file__))
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
API = f"https://api.github.com/repos/{REPO}/contents/"

S = requests.Session()
S.trust_env = False
H = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
}

UPLOAD_FILES = ["results.json", "result.html", "index.html"]
LOG = os.path.join(BASE, "upload.log")


def log(msg: str) -> None:
    line = f"{time.strftime('%F %T')} {msg}"
    print(msg, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def upload(path: str) -> str:
    local = os.path.join(BASE, path)
    if not os.path.exists(local):
        return f"[skip] {path} 本地不存在"
    with open(local, "rb") as f:
        content = base64.b64encode(f.read()).decode()

    last = ""
    for attempt in range(3):  # 409 竞争（云端与本地同时 push main）时重取 sha 重试
        sha = None
        g = S.get(API + path, headers=H, timeout=20)
        if g.status_code == 200:
            sha = g.json().get("sha")
        elif g.status_code not in (404,):
            return f"[fail] {path} 取元数据 {g.status_code}"

        body = {"message": f"update {path} {time.strftime('%F %T')}", "content": content}
        if sha:
            body["sha"] = sha
        r = S.put(API + path, headers=H, json=body, timeout=90)
        if r.status_code in (200, 201):
            return f"[ok] {path} 上传成功"
        last = f"HTTP {r.status_code} {r.text[:160]}"
        if r.status_code == 409 and attempt < 2:
            time.sleep(2)
            continue
        break
    return f"[fail] {path} {last}"


def main() -> int:
    if not TOKEN:
        log("[fail] 未配置 GITHUB_TOKEN")
        return 1
    # result.html -> index.html（Pages 首页）
    shutil.copyfile(os.path.join(BASE, "result.html"),
                    os.path.join(BASE, "index.html"))
    rc = 0
    for p in UPLOAD_FILES:
        msg = upload(p)
        log(msg)
        if msg.startswith("[fail]"):
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
