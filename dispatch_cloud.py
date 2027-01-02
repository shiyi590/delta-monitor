#!/usr/bin/env python3
"""定时触发云端 GitHub Actions（workflow_dispatch），让云端抓星铭并刷新快照。
- 直连、禁用代理（requests.Session.trust_env=False）
- 内置 30 分钟节流：距上次触发不足 INTERVAL 秒则跳过，不重复排队
- token 优先取环境变量 GITHUB_TOKEN（run_loop.ps1 从 token.txt 载入），兜底读 token.txt
- 触发失败只记日志，不阻断本地主循环
"""
import os
import sys
import time
import requests

REPO = "shiyi590/delta-monitor"
WORKFLOW_ID = "394410502"  # delta-monitor
INTERVAL = 1800  # 30 分钟
BASE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(BASE, "dispatch_cloud.log")
STAMP = os.path.join(BASE, "last_dispatch.txt")


def _token() -> str:
    v = os.environ.get("GITHUB_TOKEN", "").strip()
    if v:
        return v
    try:
        return open(os.path.join(BASE, "token.txt"), encoding="utf-8").read().strip()
    except Exception:
        return ""


def log(msg: str) -> None:
    line = f"{time.strftime('%F %T')} {msg}"
    print(msg, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def main() -> int:
    now = time.time()
    try:
        last = float(open(STAMP, encoding="utf-8").read().strip())
    except Exception:
        last = 0.0
    if now - last < INTERVAL:
        log(f"[skip] 距上次触发 {int(now - last)}s < {INTERVAL}s，本轮不触发")
        return 0

    token = _token()
    if not token:
        log("[fail] 未配置 GITHUB_TOKEN")
        return 1

    S = requests.Session()
    S.trust_env = False
    H = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    try:
        r = S.post(
            f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW_ID}/dispatches",
            headers=H, json={"ref": "main"}, timeout=20,
        )
    except Exception as e:
        log(f"[fail] dispatch 异常: {type(e).__name__}: {e}")
        return 1

    if r.status_code == 204:
        with open(STAMP, "w", encoding="utf-8") as f:
            f.write(str(now))
        log("[ok] 已触发云端 Actions 调度（workflow_dispatch）")
        return 0

    log(f"[fail] dispatch HTTP {r.status_code} {r.text[:160]}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
